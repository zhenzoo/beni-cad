import sys
import math
import argparse
import time
import shutil
from pathlib import Path
from dataclasses import replace
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender"),str(ROOT/"cad")]
from pack_studio import *

FPS=24
N=348
PROOFS=[0,28,45,56,67,79,90,100,117,132,148,162,183,204,211,226,242,258,274,294,310,323,347]
K=[
    (0,View(202.,13.,(-53.,0.,38.),113.,1193.,510.,62.)),
    (1.03,View(223.,12.,(-53.,0.,38.),106.,1193.,513.,67.)),
    (1.67,View(232.,7.,(-65.,-27.,38.),48.,1427.,514.,94.)),
    (2.26,View(232.,7.,(-65.,-27.,38.),48.,1427.,514.,94.)),
    (2.93,View(254.,12.,(-37.,0.,39.),106.,1083.,532.,87.)),
    (3.28,View(261.,12.,(-26.,0.,39.),113.,1102.,535.,81.)),
    (3.62,View(266.,14.,(-28.,0.,39.),113.,1112.,533.,81.)),
    (4.44,View(321.,16.,(-48.,0.,46.),100.,1157.,537.,79.)),
    (4.98,View(352.,11.,(-31.,-3.,63.5),48.,1198.,475.,90.)),
    (6.05,View(352.,11.,(-31.,-3.,63.5),48.,1198.,475.,90.)),
    (6.87,View(399.,16.,(-55.,0.,38.),108.,1182.,538.,86.)),
    (7.48,View(403.,17.,(-55.,0.,38.),106.,1188.,538.,86.)),
    (8.48,View(413.,24.,(-55.,0.,38.),109.,1192.,534.,85.)),
    (9.38,View(500.,27.,(-56.,0.,38.),105.,1171.,525.,83.)),
    (10.05,View(534.,12.,(-68.,0.,38.),85.,1190.,535.,83.)),
    (10.72,View(534.,12.,(-68.,0.,38.),85.,1190.,535.,83.)),
    (11.34,View(551.,8.,(-78.,0.,33.),37.,1180.,522.,88.)),
    (12.48,View(551.,8.,(-78.,0.,33.),37.,1180.,522.,88.)),
    (13.37,View(570.,14.,(-56.,0.,38.),108.,1198.,520.,62.)),
    (14.5,View(576.,15.,(-56.,0.,38.),109.,1191.,519.,58.))]


def frame_at(t):
    withdrawal=cut(t,[(0,0.),(2.24,0.),(3.33,67.),(3.69,67.),(4.50,90.)])[0]
    stroke=LATCH_TRAVEL*(ease(t,1.67,2.03)-ease(t,2.75,3.09))
    view=camera_path(t,K)
    view=replace(view,target=(view.target[0]-withdrawal,*view.target[1:]))
    f=pose_for(view,withdrawal,stroke,t<4.11)
    f.t=t
    f.casing=1.-.895*(ease(t,6.44,7.19)-ease(t,12.92,13.52))
    f.trim=1.-.994*(ease(t,6.48,6.98)-ease(t,13.08,13.42))
    f.bay=1.-ease(t,3.48,4.1)
    f.detail=ease(t,10.7,11.26)-ease(t,12.47,13.09)
    f.casing*=1.-f.detail
    return f


def material_bank(objects):
    from board_art import gauge
    styles={}
    for obj,tag,v,track in objects:
        gauge(obj,v,ROOT)
        if obj.name=="Battery_Bay_Housing":
            m=obj.active_material.copy()
            obj.data.materials[0]=m
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(.36,.39,.434,1.)
            base=m.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
            for link in list(base.links):m.node_tree.links.remove(link)
        name=obj.name
        if tag=="bay":group="bay"
        elif name in ("Battery_Pack_Housing","Battery_Pack_Nose"):group="casing"
        elif obj.get("pack_cover") or tag.startswith(("tab_","return_")):group="trim"
        else:continue
        key=(group,obj.active_material.name)
        if key not in styles:
            m=obj.active_material.copy()
            m.name=f"Enclosure / {group} • "+m.name
            m.surface_render_method="BLENDED"
            if hasattr(m,"use_transparency_overlap"):m.use_transparency_overlap=False
            p=m.node_tree.nodes.get("Principled BSDF")
            styles[key]=(m,p.inputs["Alpha"])
        obj.data.materials[0]=styles[key][0]
        obj["fade_set"]=group
    return styles


def apply(scene,objects,styles,f):
    from drive_cycles import pose
    pose(scene,objects,f)
    for (label,k),(m,socket) in styles.items():
        socket.default_value=getattr(f,label)
    for obj,tag,_,_ in objects:
        label=obj.get("fade_set")
        if label:
            obj.hide_render=obj.hide_viewport=(getattr(f,label)<.009)


def select_keys(data):
    vals=np.asarray(data)
    jumps=np.flatnonzero(np.any(np.diff(vals.reshape(len(data),-1),axis=0)!=0,axis=1))
    return np.unique(np.r_[0,jumps,jumps+1,len(data)-1]).tolist()


def animate(scene,objects,styles):
    import bpy
    from drive_motion import camera_keys
    from drive_cycles import matrix
    scene.camera.rotation_mode="QUATERNION"
    frames=[frame_at(i/FPS) for i in range(N)]
    prev=None
    for i,f in enumerate(frames):
        prev=camera_keys(scene.camera,f,i+1,prev)
    motion={}
    for tag in frames[0].frames:
        poses=[f.frames[tag] for f in frames]
        motion[tag]=[(i+1,matrix(poses[i])) for i in select_keys(poses)]
    for obj,tag,_,_ in objects:
        obj.rotation_mode="QUATERNION"
        for i,m in motion[tag]:
            obj.location, obj.rotation_quaternion, obj.scale=m.decompose()
            for attr in ("location","rotation_quaternion","scale"):
                obj.keyframe_insert(attr,frame=i)
        label=obj.get("fade_set")
        mask=[getattr(f,label)<.009 if label else not f.visible(obj.name,tag) for f in frames]
        for i in select_keys(mask):
            obj.hide_render=obj.hide_viewport=bool(mask[i])
            obj.keyframe_insert("hide_render",frame=i+1)
            obj.keyframe_insert("hide_viewport",frame=i+1)
    for (label,k),(m,socket) in styles.items():
        vals=[getattr(f,label) for f in frames]
        for i in select_keys(vals):
            socket.default_value=vals[i]
            socket.keyframe_insert("default_value",frame=i+1)
    for act in bpy.data.actions:
        if act.name.startswith("Fill"):continue
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for point in fc.keyframe_points:point.interpolation="CONSTANT" if "hide_" in fc.data_path else "LINEAR"
    for i,title in [(0,"Pack / I0982A"),(43,"Release"),(71,"Withdraw"),(120,"9-pin interface"),(178,"4S / concept"),(244,"Light pipes"),(279,"Gauge / concept"),(343,"Enclosure")]:
        scene.timeline_markers.new(title,frame=i+1)
    scene.frame_set(1)


def verify_scene(scene,job,out):
    import json
    from drive_cycles import matrix
    mask={row["id"]:row["motion"] for row in json.loads((out.parent/"assembly.json").read_text("utf8"))["parts"]}
    result=[]
    for i in [0,42,53,81,125,195,246,279,332,347]:
        f=frame_at(i/FPS)
        scene.frame_set(i+1)
        if abs(f.view.lens-scene.camera.data.lens)>1.e-4:raise ValueError("Lens mismatch")
        shown=[]
        for obj in (o for o in scene.objects if o.get("cad_id")):
            tag=mask[obj["cad_id"]]
            label=obj.get("fade_set")
            expected=getattr(f,label)<.009 if label else not f.visible(obj.name,tag)
            if expected!=obj.hide_render or expected!=obj.hide_viewport:raise ValueError((i,obj.name,"visibility"))
            if not expected:shown.append(obj.name)
            if label:
                a=obj.active_material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value
                if abs(a-getattr(f,label))>1.e-5:raise ValueError((i,label,"alpha",a))
            if not np.allclose(obj.matrix_world,matrix(f.frames[tag]),atol=1.e-5):raise ValueError((i,obj.name,"transform"))
        result.append(dict(frame=i+1,lens_mm=f.view.lens,withdrawal_mm=f.withdraw,compression_mm=f.stroke,visible=len(shown)))
    scene.frame_set(1)
    (out.parent/"playback.json").write_text(json.dumps(result,indent=1),encoding="utf8")


def shoot(job,folder,width,samples,proof,save,first,last,offline,keys):
    import bpy
    from slate_studio import store_file
    scene,objects,_,out=newscene(job,width,samples,not offline,folder,floor=True)
    styles=material_bank(objects)
    for obj in scene.objects:
        if obj.name.startswith("Studio • floor"):
            p=obj.active_material.node_tree.nodes["Principled BSDF"]
            p.inputs["Metallic"].default_value=.018
            p.inputs["Roughness"].default_value=.668
            p.inputs["Specular IOR Level"].default_value=.10
            p.inputs["Coat Weight"].default_value=.006
            p.inputs["Coat Roughness"].default_value=.52
        if obj.type=="LIGHT" and obj.name.startswith("Rim"):
            obj.data.energy*=.84
    fill=next(obj for obj in scene.objects if obj.type=="LIGHT" and obj.name.startswith("Fill"))
    old=(fill.location.z,fill.data.size_y)
    for frame,height,length in [(146,*old),(155,.84,1.14),(220,.84,1.14),(230,*old)]:
        fill.location.z=height
        fill.data.size_y=length
        fill.keyframe_insert("location",frame=frame)
        fill.data.keyframe_insert("size_y",frame=frame)
    scene.frame_set(1)
    scene.view_settings.exposure=-.623
    scene.render.fps=FPS
    scene.frame_start=1
    scene.frame_end=N
    start=time.time()
    if keys:frames=keys
    else:frames=PROOFS if proof else range(first,last)
    cache=None
    for i in frames:
        f=frame_at(i/FPS)
        scene.frame_set(i+1)
        target=out/f"{i:04}.png"
        key=(f.view,f.withdraw,f.stroke,f.casing,f.trim,f.bay,fill.location.z,fill.data.size_y)
        if key==cache:
            shutil.copyfile(old,target)
            continue
        old=target
        cache=key
        apply(scene,objects,styles,f)
        scene.render.filepath=str(target)
        bpy.ops.render.render(write_still=True)
        print("Completed",i,round(time.time()-start,2),flush=True)
    if save:
        animate(scene,objects,styles)
        scene["focus_m"]=[v*.001 for v in frame_at(0).view.target]
        bpy.context.view_layer.update()
        verify_scene(store_file(scene,out.parent/"pack_assembly.blend",frame_at(0).view.lens),job,out)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--folder",default="film")
    p.add_argument("--width",type=int,default=1440)
    p.add_argument("--samples",type=int,default=10)
    p.add_argument("--proof",action="store_true")
    p.add_argument("--save",action="store_true")
    p.add_argument("--offline",action="store_true")
    p.add_argument("--first",type=int,default=0)
    p.add_argument("--last",type=int,default=N)
    p.add_argument("--keys",type=int,nargs="+")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    shoot(**vars(args))
