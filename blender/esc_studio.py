import sys
import os
import math
import argparse
from pathlib import Path
from mathutils import Matrix
import bpy
import time
import numpy as np
import json

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender"),str(ROOT/"cad")]
from wheel_studio import composition
from slate_studio import rig,signcheck,store_file
from drive_cycles import make_scene,matrix,load_geometry,pose,WORK,U,paint
from rig_motion import move,motion_frames
from shot_design import View


def legend(scene,board,key,tag):
    result=[]
    glyphs=bpy.data.collections.new(key+"DM")
    scene.collection.children.link(glyphs)
    mono=Path(os.environ.get("WINDIR",""))/"Fonts/consolab.ttf"
    font=bpy.data.fonts.load(str(mono)) if mono.is_file() else bpy.data.fonts.get("Bfont")
    if font and mono.is_file():font.pack()
    x,y,z=board["origin_local_mm"]
    def put(text,u,v,alt,size,angle=0,bright=True):
        data=bpy.data.curves.new(key+text,"FONT")
        data.body=text
        if font:data.font=font
        data.align_x="CENTER"
        data.align_y="CENTER"
        data.size=U*size
        data.extrude=U*.0024
        data.resolution_u=3
        o=bpy.data.objects.new(key+text,data)
        glyphs.objects.link(o)
        base=matrix(move(x+u,y-alt,z+v))@Matrix.Rotation(math.radians(90.),4,"X")@Matrix.Rotation(math.radians(angle),4,"Z")
        mat="Stencil" if bright else "Etch"
        m=bpy.data.materials.get(mat)
        if not m:
            m=bpy.data.materials.new(mat)
            m.use_nodes=True
            p=m.node_tree.nodes.get("Principled BSDF")
            p.inputs["Base Color"].default_value=(.96,.935,.855,1) if bright else (.358,.348,.318,1)
            p.inputs["Roughness"].default_value=.56
        data.materials.append(m)
        result.append((o,tag,base))
    for p in board["components"]:
        u,v=p["u"],p["v"]
        ref=p['ref']
        if ref=="R7" and not key.startswith("Wheel"):continue
        if ref in ("U1","U2","U3"):
            top=.834+p['height']
            a=p["angle"]
            lines={"U1":["TI","DRV8316R","RGF  40"],"U2":["ST","STM32","G431KBU"],"U3":["1450"]}[ref]
            for i,s in enumerate(lines):
                put(s,u,v+((len(lines)-1)*.5-i)*(.67 if ref=="U2" else .85)*(-1 if a else 1),top,
                    .94 if ref=="U1" else .80,a,False)
        elif ref=="L1":
            put("470",u,v,.84+p["height"],1.1,0,False)
    for s,u,v,size,angle in [
        ("B E N I",1.,-9.60,1.43,0),("FOC  /  "+board["controller_address"][2:],1.,-11.12,.862,0),
        ("U",2.4,13.45,.86,0),("V",.2,13.45,.86,0),("W",-2.,13.45,.86,0),
        ("+",4.72,12.80,1.,0),("-", -4.55,12.83,1.,0),
        ("A",-7.48,11.63,.72,0),("B",-6.2,12.04,.72,0),
        ("U2",-6.,5.58,.78,0),("U1",5.61,8.11,.77,90),("U3",-5.9,-8.58,.84,0),
        ("C11",12.33,4.5,.75,90),("C19",8.86,-7.51,.74,0),("L1",9.4,-3.84,.82,0),
        ("SWD",-12.2,-.3,.95,90),("C12",2.,-2.3,.59,0),("R7",-2.22,-7.72,.71,0),
        ("6L",5.23,-9.64,.82,0),("R3",-3.53,5.98,.55,90)]:
        put(s,u,v,.764,size,angle)
    return result


def decorate(scene,objects,manifest):
    names=manifest["pcbs"]["boards"]
    labels=[]
    for key,b in names.items():
        if key.endswith("_Right") or not key.startswith(("Wheel_ESC","Knee_ESC","Hip_ESC")):continue
        labels.extend(legend(scene,b,key.split('Substrate')[0],b["motion"]))
    for mat in list(bpy.data.materials):
        if mat.name.startswith("SOLDER_GREEN_"):
            nodes=mat.node_tree.nodes
            links=mat.node_tree.links
            o=nodes.get("Material Output")
            p=nodes.get("Principled BSDF")
            m=nodes.new("ShaderNodeMixShader")
            trans=nodes.new("ShaderNodeBsdfTransparent")
            trans.inputs[0].default_value=(.023,.40,.23,1.)
            m.inputs[0].default_value=.115
            links.new(p.outputs[0],m.inputs[1])
            links.new(trans.outputs[0],m.inputs[2])
            links.new(m.outputs[0],o.inputs["Surface"])
    return labels


def pose_labels(objects,labels):
    tables={o.name:o for o,_,_,_ in objects}
    for o,tag,base in labels:
        key=o.name.split("ESC_")[0]+"ESC_Substrate_Left"
        p=tables[key]
        o.hide_viewport=o.hide_render=p.hide_render
        o.matrix_world=p.matrix_world@base


def mask_relief(scene,objects,path):
    filename=path/"satin_mask.png"
    img=bpy.data.images.load(str(filename))
    img.colorspace_settings.name="Non-Color"
    img.pack()
    seen=set()
    for obj,tag,_,_ in objects:
        if "_ESC_" not in obj.name:continue
        key=obj.name.split("_")[2]
        if key in ("End","Joints","Interfaces","IC") or key.startswith(("C","R","U")):
            mod=obj.modifiers.new("Reflow edge","BEVEL")
            mod.width=U*(.032 if key.startswith(("C","R","U")) else .016)
            mod.segments=3
            mod.limit_method="ANGLE"
            mod.harden_normals=True
        if key!="Mask":continue
        mat=obj.data.materials[0]
        if mat in seen:continue
        seen.add(mat)
        n=mat.node_tree.nodes
        link=mat.node_tree.links.new
        tex=n.new("ShaderNodeTexCoord")
        split=n.new("ShaderNodeSeparateXYZ")
        join=n.new("ShaderNodeCombineXYZ")
        link(tex.outputs["Generated"],split.inputs[0])
        link(split.outputs["X"],join.inputs["X"])
        link(split.outputs["Z"],join.inputs["Y"])
        height=n.new("ShaderNodeTexImage")
        height.image=img
        link(join.outputs[0],height.inputs[0])
        ramp=n.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color=(.003,.049,.031,1)
        ramp.color_ramp.elements[1].position=.735
        ramp.color_ramp.elements[1].color=(.017,.167,.099,1)
        link(height.outputs["Color"],ramp.inputs[0])
        p=n.get("Principled BSDF")
        link(ramp.outputs[0],p.inputs["Base Color"])
        relief=n.new("ShaderNodeBump")
        relief.inputs["Strength"].default_value=.62
        relief.inputs["Distance"].default_value=.027*U
        normal=p.inputs["Normal"]
        if normal.is_linked:link(normal.links[0].from_socket,relief.inputs["Normal"])
        link(height.outputs[0],relief.inputs["Height"])
        link(relief.outputs[0],normal)
        p.inputs["Coat Weight"].default_value=.32
        p.inputs["Coat Roughness"].default_value=.166
        tex.location=(-1590,-540)
        split.location=(-1400,-540)
        join.location=(-1210,-540)
        height.location=(-1010,-540)
        ramp.location=(-658,-540)
        relief.location=(-305,-529)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--shots",nargs="+",default=["angle","mounted","planes"])
    p.add_argument("--width",type=int,default=1232)
    p.add_argument("--samples",type=int,default=14)
    p.add_argument("--out",default="esc")
    p.add_argument("--engine",default="CYCLES")
    p.add_argument("--save",action="store_true")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.device="CUDA"
    args.denoise="OPTIX"
    args.studio=True
    scene=make_scene(args)
    scene.render.engine=args.engine
    scene.eevee.taa_render_samples=args.samples
    path=WORK/args.job
    meta=signcheck(path)
    t=time.time()
    objects=load_geometry(scene,path)
    labels=decorate(scene,objects,meta)
    mask_relief(scene,objects,path)
    rig(scene,center=(-.52,.61,-.625),radius=.676,az=-63.,watts=1.1)
    scene.view_settings.exposure=-.03
    print("Prepared",len(objects),time.time()-t,flush=True)
    def stage(mode):
        fr=composition("plate")[0]
        fr.frames=motion_frames(fr.hip,-fr.hip)
        center=fr.frames["shin"][:3,3].copy()
        center+=np.array([0.,-8.85,-75.])
        cfg={"angle":(-53.,19.,33.,99.),"mounted":(-72.,8.,59.,79.),"planes":(-28.,12.,42.,96.),
             "flat":(-90.,0.,34.5,146.),"chip":(-64.,29.,15.6,94.)}
        az,el,h,lens=cfg[mode]
        if mode=="chip":center+=np.array([.14,-.68,2.3])
        if mode=="planes":center[1]-=7.7
        fr.view=View(az,el,tuple(center),h,960.,540.,lens)
        def visible(name,tag):
            if name.startswith("Wheel_ESC_"):return True
            return mode in ("mounted","chip") and name.startswith(("Shin_","Wheel_Hub_","Wheel_Quick_Plate","Wheel_Drive_")) and "Back_Cap" not in name
        fr.visible=visible
        pose(scene,objects,fr)
        if mode=="planes":
            for obj,tag,v,tr in objects:
                if obj.hide_render:continue
                k=obj.name.split("_")[2]
                d={"L1":16.,"L2":13.,"L3":10.,"L4":7.,"L5":4.,"L6":1.,"Bond":0.}.get(k,16.)
                if k in ("Mask","Substrate","Posts"):obj.hide_render=obj.hide_viewport=True
                obj.matrix_world=matrix(fr.frames[tag]@move(y=-d))
        pose_labels(objects,labels)
        return fr
    for mode in args.shots:
        begin=time.time()
        fr=stage(mode)
        scene.render.filepath=str(path/(args.out+"_"+mode+".png"))
        bpy.ops.render.render(write_still=True)
        print("Completed",mode,round(time.time()-begin,2),round(time.time()-t,2),flush=True)
    if args.save:
        f=stage("mounted")
        scene["focus_m"]=[x*.001 for x in f.view.target]
        bpy.context.view_layer.update()
        store_file(scene,path/(args.out+".blend"),f.view.lens)


if __name__=="__main__":
    main()
