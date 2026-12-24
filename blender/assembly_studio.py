from pathlib import Path
import sys,math,time,json,argparse,hashlib
from types import SimpleNamespace
import bpy,numpy as np
from mathutils import Matrix,Vector
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from drive_cycles import body,position,make_scene,matrix,U
from assembly_sources import AS_BUILT,sha,get,dump,active,side,WORK
from product_studio import exterior,lens
from shot_design import View
import slate_studio as studio
from head_studio import configure,lenses,read_cards
from body_studio import accents
from board_art import art,gauge
from params import BAT_Z_CENTER

SCENE=AS_BUILT/"studio02"
DOC=ROOT/"web/assets/models/parts_manifest.json"
CAD=ROOT/"cad/beni_assembly.FCStd"
CAMERAS={
    "key":(-30.5,11.5,(2.,0.,110.),302.,58.),
    "alt":(-22.5,8.2,(-4.,0.,113.),286.,72.),
    "back":(-151.,15.5,(0.,0.,113.),304.,68.),
    "sheet":(-30.5,13.1,(2.,0.,114.),287.,62.),
    "front":(0.,3.,(0.,0.,112.),282.,120.),
    "side":(-90.,1.,(0.,0.,113.),279.,128.),
    "left":(90.,1.,(0.,0.,113.),279.,128.),
    "rear":(180.,3.,(0.,0.,112.),282.,120.),
    "below":(-32.,-25.,(0.,0.,91.),284.,81.),
    "top":(-4.,77.,(0.,0.,116.),268.,94.),
    "glass":(-19.,8.8,(36.,0.,176.),111.,103.),
    "arms":(-77.,9.5,(-4.,-69.,77.),177.,105.),
    "lock":(-156.,11.,(-52.,-10.,109.),122.,113.),
    "tread":(-52.,6.,(-5.,-85.,40.),96.,90.),
    "pack":(-137.,14.,(-48.,0.,109.),140.,108.),
    "fin":(-143.,13.,(-7.,0.,188.),99.,105.)
}

def setup(width,n,mode="screen",az=-27.,radius=1.89,span=11.,exposure=-.87):
    sc=make_scene(SimpleNamespace(device="CUDA",denoise="OPTIX",width=width,samples=n,studio=True))
    sc.name="Beni  •  08   Assembly"
    if mode!="cycles":
        sc.render.engine="BLENDER_EEVEE" if bpy.app.version>=(5,0,0) else "BLENDER_EEVEE_NEXT"
        sc.eevee.taa_render_samples=n
        sc.eevee.taa_samples=16
        sc.eevee.use_raytracing=mode=="screen"
        if hasattr(sc.eevee,"use_gtao"):sc.eevee.use_gtao=True
        if hasattr(sc.eevee,"use_fast_gi"):sc.eevee.use_fast_gi=mode=="screen"
        if hasattr(sc.eevee,"fast_gi_distance"):sc.eevee.fast_gi_distance=.49
    sc.render.image_settings.compression=5
    sc.render.image_settings.color_mode="RGB"
    sc.render.fps=24
    sc.camera.name="Beni   /   Product   58 mm"
    sc.camera.data.name="Beni   /   36 mm gate"
    sc.camera.data.lens=58.
    sc["focus_m"]=[.002,0.,.113]
    studio.rig(sc,center=(0.,0.,1.06),radius=radius,az=az,watts=.99)
    floor=studio.seamless(sc,span=span)
    p=floor.active_material.node_tree.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value=.406
    p.inputs["Coat Weight"].default_value=.064
    p.inputs["Coat Roughness"].default_value=.397
    p.inputs["Specular IOR Level"].default_value=.209
    p.inputs["Base Color"].default_value=(.032,.039,.055,1.)
    p.inputs["Metallic"].default_value=.051
    for o in sc.objects:
        if o.type!="LIGHT":continue
        l=o.data
        if o.name.startswith("Key"):
            l.size*=1.12
            l.size_y*=1.14
            l.energy*=1.15
            l.color=(1.,.969,.941)
        if o.name.startswith("Fill"):
            o.location.z=1.67
            position(o,o.location,(.5,.42,.93))
            l.size_y=2.99
            l.energy*=.72
        if o.name.startswith("Rim"):
            phi=math.radians(az+180.-8.5)
            position(o,(5.98*math.cos(phi),5.98*math.sin(phi),1.262),(0.,0.,.715))
            l.energy*=1.23
            l.shape='ELLIPSE'
            l.size=3.87
            l.size_y=1.97
            l.color=(.787,.882,1.)
            l.specular_factor=.455
        if o.name.startswith("Top"):
            l.energy*=1.21
            l.size_y*=.58
        o["power_W"]=l.energy
    sc.view_settings.exposure=exposure
    sc.view_settings.view_transform="AgX"
    sc.view_settings.look="AgX - Medium High Contrast"
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value=.92
    return sc,floor

def poseview(sc,values):
    az,el,p,h,mm=values
    lens(sc,View(az,el,p,h,960.,540.,mm))
    sc.camera.data.dof.use_dof=False
    sc["focus_m"]=[v/1000. for v in p]

def sources():
    doc=get(DOC)
    if doc["sources"]["cad"]!=sha(CAD) or sha(SCENE/"catalog.json")!=doc["sources"]["scene"]:raise ValueError("materials revision")
    g=get(SCENE/"catalog.json")
    parts={p["id"]:p for p in doc["parts"]}
    if len(parts)!=doc["part_count"] or parts.keys()!=g["parts"].keys():raise ValueError("inventory")
    return doc,g,parts

def read_geo(k,r):
    file=SCENE/r["drawing"]["file"]
    if sha(file)!=r["drawing"]["sha"]:raise ValueError(k)
    with np.load(file) as blob:
        return blob["v"],blob["i"]

def composed(k,r):
    if k.startswith(("Stereo_Bridge","Stereo_Sensor_","Stereo_Pad","Stereo_Tap","Stereo_Mask","Stereo_Flex","Stereo_BGA","PCB_EyeCam","PCB_Pair","PCB_IMU")):return False
    if k.startswith(("Knee_ESC_","Hip_ESC_","Wheel_ESC_","Head_Yaw_Winding")):return False
    if r["is_outer_shell"]:return True
    if exterior(k,r["document"],r):return True
    if k.startswith(("PCB_","BMS_","PDB_","Cell_")):return False
    return k.startswith(("Head_Diffuser","Head_Side","Head_CupLap","Head_FanImpeller","Head_Rear","Head_Bed","Head_FanClamp","Head_Speaker_Grille","Head_Speaker_Foam","Head_Speaker_Tray","Head_RF","Head_Crown","Fastener_","Main_Structural_Frame","Thigh_","Shin_","Wheel_Hub_","Wheel_Index","Hip_","Knee_","Panel_","Battery_","Mondo_","USB_","Neck_","Conn_")) and r["material_key"] not in ("WINDING","CU_ED","SAC305","CU_RA","CU_VIA")

def fade_eye(o,cold=0.):
    m=o.active_material
    p=m.node_tree.nodes["Principled BSDF"]
    ramp=next(n.color_ramp for n in m.node_tree.nodes if n.type=="VALTORGB")
    for el in ramp.elements:
        t=el.position
        a=(.564+.48*math.exp(-2.7*t*t))*(1.-.42*max(0.,(t-.78)/.22)**1.35)
        el.color=(a*.931,a, a*(1.09+cold),1.)
    p.inputs["Emission Strength"].default_value=1.24
    p.inputs["Roughness"].default_value=.37
    p.inputs["Specular IOR Level"].default_value=.212
    p.inputs["Coat Weight"].default_value=.115

PRINT=ROOT/"cad/mfg_parts/interfaces/art"

def printed():
    files=get(PRINT/"print_map.json")
    for p in files["plates"].values():
        if sha(PRINT.parents[1]/p["source"])!=p["signature"]:raise ValueError(p["source"])
    for img in list(files["markers"].values())+[s for b in files["plates"].values() for s in b["faces"]]:
        if sha(PRINT/img["image"])!=img["sha"]:raise ValueError(img["image"])
    return files

def uv(v,normal):
    x,y,z=v.T
    if normal=="Y":return x,z
    if normal=="Z":return y,-x
    if normal=="X":return y,z
    raise ValueError(normal)

def transfer(o,v,files):
    k=o.name
    if k in files["cases"]:
        data=files["cases"][k]
        source=files["markers"][data["finish"]]
        def center(x):return (x-(x.max()+x.min())*.5)/np.ptp(x)
        x,y=uv(v,data["orient"])
        a=math.radians(data["angle"])
        sn,cs=math.sin(a),math.cos(a)
        x,y=center(x),center(y)
        if data["normal"]!=(1 if data["orient"]!="Y" else -1):x=-x
        m=art(o,x*cs+y*sn+.5,y*cs-x*sn+.5,PRINT/source["image"],intensity=.205)
        m.name=k+"   /   Etch"
        m["marking"]=" ".join(source["legend"])
        o["legend_derived"]=True
        return
    if k not in files["plates"]:return
    data=files["plates"][k]
    x,y=uv(v-np.array(data["origin"]),data["orient"])
    orig=o.active_material
    u=x/data["width"]+.5
    t=y/data["height"]+.5
    if min(u.min(),t.min(),1.-t.max(),1.-u.max())<-.001:raise ValueError((k,"registration"))
    paint=[]
    for face in data["faces"]:
        o.data.materials[0]=orig
        m=art(o,u,t,PRINT/face["image"],intensity=.39)
        m.name=k+"   /   L"+str(face["layer"])
        m["source_sha256"]=data["signature"]
        m["layer"]=face["layer"]
        p=m.node_tree.nodes["Principled BSDF"]
        p.inputs["Specular IOR Level"].default_value=.175
        p.inputs["Coat Weight"].default_value=.09
        p.inputs["Coat Roughness"].default_value=.28
        paint.append(m)
    o.data.materials[0]=paint[0]
    if len(paint)==2:
        o.data.materials.append(paint[1])
        vi=np.empty(len(o.data.loops),"i4")
        o.data.loops.foreach_get("vertex_index",vi)
        span=v[:,1]*data["faces"][0]["normal"]
        middle=(span.min()+span.max())*.5
        indices=(span[vi.reshape(-1,3)].mean(1)<middle).astype("i4")
        if not (indices.min()==0 and indices.max()==1):raise ValueError((k,"back face"))
        o.data.polygons.foreach_set("material_index",indices)
    o.data.polygons.foreach_set("use_smooth",np.zeros(len(o.data.polygons),np.bool_))

def detail(o,r,v,cards,proofs=None):
    k=r["id"]
    material=r["material_key"]
    accents(o,r,v)
    configure(o,r,v,cards)
    if proofs:transfer(o,v,proofs)
    if k.startswith("Head_Diffuser"):fade_eye(o)
    if k.startswith("Stereo_L1_"):lenses(o)
    if k=="Head_Prime_Window":
        p=o.active_material.node_tree.nodes["Principled BSDF"]
        p.inputs["Base Color"].default_value=(.006,.006,.008,1.)
        p.inputs["Coat Roughness"].default_value=.087
        p.inputs["Specular IOR Level"].default_value=.305
    if k.startswith(("Head_Prime_Glass","Stereo_L1_")):
        p=o.active_material.node_tree.nodes["Principled BSDF"]
        p.inputs["Coat Weight"].default_value=.285
        p.inputs["Coat Roughness"].default_value=.049
        p.inputs["Specular IOR Level"].default_value=.227
    if k.startswith("BMS_") or k.startswith("Cell_"):
        gauge(o,v-np.asarray(r.get("body_offset",(0.,0.,0.))),ROOT)
    if k=="Battery_Data_Plate":
        q=v-np.asarray(r.get("body_offset",(0.,0.,0.)))
        art(o,(q[:,1]+17.22)/34.44,(q[:,2]-BAT_Z_CENTER+31.33)/52.98,ROOT/"cad/mfg_parts/I0982A.png",intensity=.079)
    if material=="PC_ABS_WHITE":
        m=o.active_material
        tree=m.node_tree
        p=tree.nodes["Principled BSDF"]
        bump=next(n for n in tree.nodes if n.type=="BUMP")
        bump.inputs["Strength"].default_value=r["cmf"]["strength"]
        bump.inputs["Distance"].default_value=U*r["cmf"]["height_mm"]
        grain=next(n for n in tree.nodes if n.type=="TEX_NOISE")
        grain.inputs["Scale"].default_value=1./(U*r["cmf"]["texture_mm"])
        p.inputs["Coat Weight"].default_value=.151
        p.inputs["Coat Roughness"].default_value=.274
    if material in ("IC_PACKAGE","METAL_FILM","SMD_MLCC","FERRITE_MN","THERMISTOR","LCP_SOCKET","ZIF_CAM","NI_SCREW") and len(o.data.polygons)<5500:
        modifier=o.modifiers.new("Package edge","BEVEL")
        modifier.width=U*min(.042,.086*min(r["dims_mm"]))
        modifier.segments=2
        modifier.limit_method="ANGLE"
        modifier.harden_normals=True
    if material in ("ACOUSTIC_MESH","VENT_MESH","INSULATION_CLOTH"):
        m=o.active_material
        if not m.get("woven"):
            p=m.node_tree.nodes.get("Principled BSDF")
            tree=m.node_tree
            a=tree.nodes.new("ShaderNodeTexCoord")
            a.location=(-972,717)
            mix=tree.nodes.new("ShaderNodeMath")
            mix.operation="MULTIPLY"
            mix.location=(-334,670)
            for n,axis in enumerate(("Y","Z")):
                t=tree.nodes.new("ShaderNodeTexWave")
                t.bands_direction=axis
                t.location=(-668,717+n*245)
                t.inputs["Scale"].default_value=140.
                tree.links.new(a.outputs["Object"],t.inputs["Vector"])
                tree.links.new(t.outputs[0],mix.inputs[n])
            bump=tree.nodes.new("ShaderNodeBump")
            bump.location=(-54,666)
            bump.inputs["Distance"].default_value=.022*U
            bump.inputs["Strength"].default_value=.6
            tree.links.new(mix.outputs[0],bump.inputs["Height"])
            tree.links.new(bump.outputs[0],p.inputs["Normal"])
            m["woven"]=True
    for m in o.data.materials:
        m["finish_id"]=material
        m["finish"]=r["surface_finish"]
    for name in ("part","package","designator"):
        if value:=r["identification"].get(name):o[name]=str(value)
    for name in ("document","revision","assembly_phase","assembly_order","surface_finish","protection","mfg_process","material_std","joint_type","top_module","seat","variant","pcb"):
        if name in r:o[name]=r[name]
    o["mount_to"]=" / ".join(r["mating_targets"])

def ancestors(port):
    nodes=set()
    todo=[l.from_node for l in port.links]
    while todo:
        n=todo.pop()
        if n in nodes:continue
        nodes.add(n)
        todo.extend([l.from_node for t in n.inputs for l in t.links])
    return nodes

def restore_contact(m):
    nodes=m.node_tree.nodes
    links=m.node_tree.links
    p=nodes["Principled BSDF"]
    port=p.inputs["Base Color"]
    bounce=nodes.get("Cavity return")
    if bounce is None:raise ValueError(m.name)
    contact=next(l.to_node for l in bounce.outputs["Result"].links if l.to_node.type=="MIX_RGB")
    if contact in ancestors(port):return
    if port.links:links.new(port.links[0].from_socket,contact.inputs[1])
    else:
        for edge in list(contact.inputs[1].links):links.remove(edge)
        contact.inputs[1].default_value=port.default_value
    links.new(contact.outputs[0],port)

def new_collection(parent,tag):
    col=bpy.data.collections.new(tag)
    parent.children.link(col)
    return col

def hierarchy(sc,pose):
    group=new_collection(sc.collection,"00   /   Placement")
    rig={}
    for k in pose["matrices"]:
        obj=bpy.data.objects.new(k,None)
        group.objects.link(obj)
        obj.empty_display_type="PLAIN_AXES"
        obj.empty_display_size=8*U
        obj["cad_id_group"]=k
        rig[k]=obj
    for k,o in rig.items():
        if parent:=pose["groups"].get(k):o.parent=rig[parent]
        o.matrix_basis=matrix(pose["matrices"][k])
    return rig

def world_z(o):
    v=np.empty((len(o.data.vertices),3),np.float32)
    o.data.vertices.foreach_get("co",v.ravel())
    m=np.asarray(o.matrix_world)
    return float(((v@m[2,:3]).min()+m[2,3])/U)

def ground(assets,tire):
    word="Wheel_"+("Standard" if tire=="standard" else "OffRoad")+"_Tread_"
    z={k:world_z(assets[k]) for k in (word+"Left",word+"Right")}
    if max(abs(h) for h in z.values())>.0001:raise ValueError(z)
    return z

def populate(sc,tire="standard",full=False,keep=None):
    doc,g,parts=sources()
    pose=g["pose"]
    rig=hierarchy(sc,pose)
    cards=read_cards()
    proofs=printed()
    groups={}
    subs={}
    assets={}
    sc["freecad_sha256"]=doc["sources"]["cad"]
    sc["manifest_sha256"]=sha(DOC)
    sc["mesh_sha256"]=doc["sources"]["scene"]
    sc["standard"]=tire
    sc["millimetres_per_unit"]=1./U
    for k,r in parts.items():
        if not full and (not active(k,tire) or not (keep or composed)(k,r)):continue
        top=r["top_module"]
        if top not in groups:groups[top]=new_collection(sc.collection,top[4:].replace("_"," "))
        tag=r["seat"]
        variant=r["variant"]
        groupname=tag if variant=="common" else variant.title()+"   /   "+top.split("_")[2]+" tyre"
        key=top,groupname
        if key not in subs:
            sub=new_collection(groups[top],groupname.replace("_"," "))
            subs[key]=sub
            if variant!="common":
                sub["tyre"]=variant
                sub.hide_viewport=variant!=tire
                sub.hide_render=variant!=tire
        v,i=read_geo(k,r)
        o=body(v,i,r)
        detail(o,r,v,cards,proofs)
        if k!=o.name:raise ValueError((k,o.name))
        o.parent=rig[pose["pegs"][k]]
        subs[key].objects.link(o)
        assets[k]=o
    for m in {m for o in assets.values() for m in o.data.materials}:
        restore_contact(m)
    bpy.context.view_layer.update()
    if tire=="offroad":
        rig["Beni_Root"].location.z-=U*world_z(assets["Wheel_OffRoad_Tread_Left"])
        bpy.context.view_layer.update()
    if tire=="standard":
        delta=max(float(np.abs(np.asarray(rig[key].matrix_world)-np.asarray(matrix(target))).max()) for key,target in pose["global_mm"].items())
        if delta>.00001:raise ValueError(delta)
    z=ground(assets,tire)
    print("Assembly read",len(assets),len(subs),z,flush=True)
    return assets,parts,rig

def render(sc,file):
    sc.render.filepath=str(file)
    t=time.monotonic()
    bpy.ops.render.render(write_still=True)
    print("Shot",file.name,round(time.monotonic()-t,2),flush=True)

def run(a):
    out=AS_BUILT/a.job
    out.mkdir(parents=True,exist_ok=True)
    sc,floor=setup(a.width,a.samples,a.mode,a.light,exposure=a.exposure)
    assets,parts,rig=populate(sc,a.tire,a.full)
    for k in a.shots:
        poseview(sc,CAMERAS[k])
        floor.hide_render=k=="below"
        render(sc,out/(k+".png"))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--width",type=int,default=1600)
    p.add_argument("--samples",type=int,default=24)
    p.add_argument("--mode",choices=["screen","fast","cycles"],default="screen")
    p.add_argument("--exposure",type=float,default=-.87)
    p.add_argument("--light",type=float,default=-27.)
    p.add_argument("--tire",choices=["standard","offroad"],default="standard")
    p.add_argument("--full",action="store_true")
    p.add_argument("--job",required=True)
    p.add_argument("--shots",nargs="+",default=["key"])
    run(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
