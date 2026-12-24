from pathlib import Path
import sys,os,json,time,math,shutil,hashlib,argparse
import bpy
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from body_camera import *
from drive_cycles import make_scene,body,position,WORK,U,matrix,Matrix,Vector
from slate_studio import rig,signcheck,store_file
from pack_studio import emission
from board_art import art
from microfinish import granular
from surface_finishes import CMF,Finish
D=ROOT/"cad/mfg_parts"
CMF.update(SOLDER_BLACK=Finish("282929",.282,.12,.037,.002,.143,.391),
    POTTING_GEL=Finish("686676",.346,.076,.237,.0037,.168,.113),
    FPC_POLYIMIDE=Finish("252527",.37,.32,.169,.0027,.287,.163),
    OPTICAL_GLASS=Finish("191e31",.071,.323,0.,0.,0.,.61))


def accents(obj,item,v):
    n=obj.name
    mat=obj.active_material
    p=mat.node_tree.nodes.get("Principled BSDF")
    if item["material_key"]=="PC_ABS_WHITE" and not mat.get("satin"):
        granular(mat)
        mat["satin"]=True
    if n=="Battery_SOC_LED_Bars":emission(obj)
    if n=="PDB_Fabric" or n=="PDB_Epoxy":
        obj.active_material=obj.active_material.copy()
        mb=obj.active_material
        pr=mb.node_tree.nodes["Principled BSDF"]
        for link in list(pr.inputs["Base Color"].links):mb.node_tree.links.remove(link)
        pr.inputs["Base Color"].default_value=(.018,.016,.018,1.)
        pr.inputs["Coat Weight"].default_value=.725 if n=="PDB_Epoxy" else .093
    if n.startswith("Fastener_PDB"):
        obj.active_material=obj.active_material.copy()
        pb=obj.active_material.node_tree.nodes["Principled BSDF"]
        for link in list(pb.inputs["Base Color"].links):obj.active_material.node_tree.links.remove(link)
        pb.inputs["Base Color"].default_value=(.235,.222,.213,1.)
        pb.inputs["Metallic"].default_value=.69
    if n=="PDB_Soldermask":
        use=v[:,0]<-33.34
        x=np.where(use,-v[:,1],v[:,1])/68.+.5
        a=art(obj,x,v[:,2]/68.+.5,D/"bc2_0.png",intensity=.365)
        b=art(obj,x,v[:,2]/68.+.5,D/"bc2_5.png")
        a.name="BC2 • resist over tracks, rear"
        b.name="BC2 • motor face"
        obj.data.materials[0]=a
        obj.data.materials.append(b)
        i=np.empty(len(obj.data.loops),np.int32)
        obj.data.loops.foreach_get("vertex_index",i)
        group=(~use[i].reshape(-1,3)[:,0]).astype(np.int32)
        obj.data.polygons.foreach_set("material_index",group)
    if n in ("PDB_U1","PDB_U2","PDB_U3","PDB_T1"):
        def normalize(t):return (t-t.min())/np.ptp(t)
        art(obj,normalize(v[:,1] if n in ("PDB_U1","PDB_T1") else -v[:,1]),normalize(v[:,2]),D/("bc2_"+n[4:]+".png"))
    if n.startswith("Stereo_Window_"):
        p.inputs["Specular IOR Level"].default_value=.178
        p.inputs["Coat Weight"].default_value=.147
        tree=mat.node_tree
        uv=obj.data.uv_layers.new(name="Coating")
        xy=(v[:,1:]-np.array([30.035 if n.endswith("Left") else -30.035,-16.]))/13.122+.5
        i=np.empty(len(obj.data.loops),np.int32)
        obj.data.loops.foreach_get("vertex_index",i)
        uv.data.foreach_set("uv",xy[i,:].ravel().astype("f4"))
        coord=tree.nodes.new("ShaderNodeTexCoord")
        r=tree.nodes.new("ShaderNodeVectorMath")
        r.operation='DISTANCE'
        r.inputs[1].default_value=(.5,.5,0.)
        tree.links.new(coord.outputs["UV"],r.inputs[0])
        ramp=tree.nodes.new("ShaderNodeValToRGB")
        tree.links.new(r.outputs["Value"],ramp.inputs["Fac"])
        cr=ramp.color_ramp
        cr.elements[0].color=(.002,.002,.004,1)
        cr.elements[1].position=.5
        cr.elements[1].color=(.008,.008,.01,1)
        for rad,color in [(.041,(.002,.003,.006)),(.062,(.026,.04,.058)),(.075,(.09,.075,.124)),(.091,(.014,.021,.031)),(.133,(.025,.038,.052)),(.144,(.064,.08,.086)),(.154,(.011,.011,.014)),(.292,(.009,.011,.013)),(.305,(.025,.026,.029)),(.323,(.011,.011,.013))]:
            e=cr.elements.new(rad)
            e.color=(*color,1.)
        tree.links.new(ramp.outputs[0],p.inputs["Base Color"])


def setup(inputs,width,samples):
    scene=make_scene(SimpleNamespace(device="CUDA",denoise="OPTIX",width=width,samples=samples,studio=True))
    scene.name="Beni   /   Core"
    scene.render.engine="BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples=samples
    scene.eevee.use_raytracing=False
    rig(scene,center=(-.209,0.,.014),radius=1.524,az=188.,watts=.84)
    scene.view_settings.exposure=-.42
    for o in scene.objects:
        if o.type=="LIGHT" and o.name.startswith("Rim"):
            o.data.energy*=.873
            o.data.size_y*=.68
        if o.type=="LIGHT" and o.name.startswith("Key"):o.data.size*=.855
    scene.render.image_settings.color_mode="RGB"
    scene.render.image_settings.compression=12
    scene.render.fps=FPS
    banks={}
    objs=[]
    def group(k):
        if k not in banks:
            banks[k]=bpy.data.collections.new(k)
            scene.collection.children.link(banks[k])
        return banks[k]
    for source in inputs:
        folder=WORK/source
        doc=signcheck(folder)
        scene["CAD "+source]=doc["sha256"]
        with np.load(folder/"assembly.npz") as bank:
            for row in doc["parts"]:
                n=row["id"]
                label=row.get("motion","base")
                if row.get("optional"):continue
                if label in ("base","driver","driver_cage","belt"):
                    pass
                elif row["parent_group"] in ("Left_Shin_L2","Right_Shin_R2","Left_Wheel_LW","Right_Wheel_RW",
                        "Right_Thigh_R1","Left_Thigh_L1","Mod_07_Left_Leg_Assembly","Mod_08_Right_Leg_Assembly"):continue
                if label=="pack" and not row["is_outer_shell"] and n not in ("Battery_Indicator_Mask","Battery_SOC_LED_Bars","Battery_Data_Plate","Battery_Pack_Nose","Battery_Key_Diaphragm","Battery_Pack_ORing_Seal"):continue
                if n.startswith(("BMS_","Cell_","Battery_Data_Plate")):continue
                pk=row["prefix"]
                v=bank[pk+"v"]
                tri=bank[pk+"i"]
                local=v-np.float32(shift()) if "body_offset" in row else v
                obj=body(local,tri,row)
                if "body_offset" in row:obj.data.vertices.foreach_set("co",(v*U).ravel().astype("f4"))
                if n in ("PDB_Soldermask","PDB_Attachment","PDB_Joints","PDB_External_Pads","PDB_Blade_Tabs"):
                    obj.data.polygons.foreach_set("use_smooth",np.zeros(len(tri),np.bool_))
                group(label).objects.link(obj)
                accents(obj,row,v)
                objs.append((obj,row))
        print("Prepared",source,len(objs),flush=True)
    return scene,objs


def expose(scene,objs,q):
    cam=scene.camera
    v=q.view
    (x,y,z),cx,cy=v.camera()
    cam.data.lens=v.lens
    cam.data.shift_x=cx
    cam.data.shift_y=cy
    cam.matrix_world=Matrix.Translation(Vector((x*U,y*U,z*U))) @ Matrix(v.basis()).transposed().to_4x4()
    for obj,row in objs:
        enabled=fixture(row,q)
        obj.hide_render=obj.hide_viewport=not enabled
        if enabled:obj.matrix_world=matrix(placement(row,q))
    scene.view_settings.exposure=(-.18 if q.sub=="board" else (-.246 if (q.f>=124 and q.f<=205) else -.756))
    if q.underside:scene.view_settings.exposure=-.12
    if q.copper and q.open>.63:scene.view_settings.exposure=-.996
    for o in bpy.data.lights:
        if "Fill" in o.name:o.energy=160. if q.underside else 68.
    fill=next(o for o in scene.objects if o.name.startswith("Fill"))
    position(fill,(-1.,-1.,-2.24) if q.underside else (-1.54,-2.64,.45),(-.15,0.,0.))


def main(args):
    start=time.time()
    scene,objs=setup(args.inputs,args.width,args.samples)
    folder=WORK/args.inputs[0]/args.folder
    folder.mkdir(exist_ok=True)
    scene.frame_start=1
    scene.frame_end=N
    cache=None
    for i in args.keys if args.keys else range(args.start,args.end):
        q=at(i)
        target=folder/f"{i:04}.png"
        k=(q.view,q.stroke,q.out,q.dock,q.tray,q.bay,q.screw,q.open,q.sub,q.copper,q.underside)
        if cache==k:
            shutil.copyfile(last,target)
            continue
        expose(scene,objs,q)
        scene.render.filepath=str(target)
        bpy.ops.render.render(write_still=True)
        print("Completed",i,round(time.time()-start,2),flush=True)
        cache=k
        last=target


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("inputs",nargs="+")
    p.add_argument("--keys",type=int,nargs="+")
    p.add_argument("--folder",default="tests")
    p.add_argument("--samples",type=int,default=8)
    p.add_argument("--width",type=int,default=1440)
    p.add_argument("--start",type=int,default=0)
    p.add_argument("--end",type=int,default=N)
    main(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
