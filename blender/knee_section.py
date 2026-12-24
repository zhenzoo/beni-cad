import math
import sys
from types import SimpleNamespace
from pathlib import Path
import numpy as np
from dataclasses import replace

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from kinematics import STAND_KNEE,L1,closure
from rig_motion import motion_frames,move,xyz,rotate
from shot_design import ease,cut,View,camera_path
from roll_path import section_at,RO,RI,LENGTH,BASE

FPS=24
N=192
TIMES=[.1,.58,1.19,1.76,2.0,2.74,3.42,3.99,4.54,4.99,5.5,6.12,6.66,7.67]
AXLE=("Knee_Hinge","Knee_Recessed","Knee_Inner","Knee_Bearing","Knee_Cage","Knee_Shields","Knee_Circlip","Knee_Spacers")
RODS=("Knee_Drive_Link","Knee_Rocker","Knee_Spring_","Knee_Control_","Knee_Big_","Knee_Small_","Knee_Slider","Knee_Coil","Knee_Link_Output","Knee_Guide")
PASS=("Knee_Pass","Shin_Tail","Knee_Terminal","Knee_Spool_","Shin_Harness")
VIEWS=[
 (0.,View(-69.,17.,(7.,16.,-8.),65.,1176.,538.,83.)),
 (.75,View(-71.,16.,(7.,16.,-8.),64.,1182.,542.,86.)),
 (1.69,View(-116.,27.,(.8,10.,-.5),43.,1209.,530.,97.)),
 (2.2,View(-119.,28.,(.8,10.,-.5),42.,1209.,530.,97.)),
 (2.87,View(-109.,18.,(0.,9.,0.),41.,1218.,534.,112.)),
 (4.97,View(-108.,18.,(0.,9.,0.),41.,1218.,534.,112.)),
 (5.83,View(-63.,30.,(-.8,9.,-3.5),36.,1182.,539.,104.)),
 (6.43,View(-62.,30.,(-.8,9.,-3.5),36.,1182.,539.,104.)),
 (7.62,View(-111.,24.,(.8,10.,-.5),43.,1209.,530.,96.)),
 (8.,View(-115.,25.,(.8,10.,-.5),43.,1209.,530.,96.))]


def frame_at(t):
    k=cut(t,[(0,STAND_KNEE),(1.84,STAND_KNEE),(2.92,-math.pi/4),(3.71,-math.pi/4),
             (4.83,math.radians(65.)),(6.42,math.radians(65.)),(7.49,STAND_KNEE),(8.,STAND_KNEE)])[0]
    hip=.0
    f=motion_frames(hip,k)
    base=move(L1,0,0)@np.linalg.inv(f["thigh"])
    f={key:base@m for key,m in f.items()}
    cam=camera_path(t,VIEWS)
    def visible(name,tag):
        if name.startswith(("Thigh_Hip","Wheel_","Hip_","Central_","Knee_Drop_","Shin_Hub_")):return False
        if name.startswith(("Knee_Spool_Outer_","Knee_Terminal_A_Mask","Knee_Terminal_B_Mask")):return t<1.01
        if name.startswith(("Thigh_Carrier_","Thigh_Return_Shell")):return t<1.12
        if name.startswith("Thigh_Outer_Shell"):return t<.89
        if name.startswith(("Knee_Spring_Suspension","Knee_Guide")):return t<1.09
        return name.startswith(AXLE+RODS+PASS+("Shin_Metal_","Shin_Wire_"))
    def place(name,tag):
        if name.startswith(("Thigh_Carrier_","Thigh_Return_Shell","Thigh_Outer")):
            p=ease(t,.70,1.12)
            return move(45.*p,-36.*p,33.*p)@f[tag]
        return f[tag]
    return SimpleNamespace(hip=hip,knee=k,visible=visible,view=cam,state=closure(k),place=place,frames=f)


def animate(scene,objects,active):
    import bpy
    from drive_motion import camera_keys,deform_keys
    from drive_cycles import matrix,U
    frames=[frame_at(n/FPS) for n in range(N)]
    scene.render.fps=FPS
    scene.frame_start=1
    scene.frame_end=N
    scene.camera.rotation_mode="QUATERNION"
    prev=None
    for i,f in enumerate(frames):
        prev=camera_keys(scene.camera,f,i+1,prev)
    knees=np.array([f.knee for f in frames])
    for obj,tag,v,track in objects:
        if not any(f.visible(obj.name,tag) for f in frames):
            obj.hide_render=obj.hide_viewport=True
            continue
        obj.rotation_mode="QUATERNION"
        obj.data.vertices.foreach_set("co",(v*U).ravel().astype("f4"))
        if tag=="coil":deform_keys(obj,tag,v,track,frames)
        if obj.name in active:
            obj.shape_key_add(name="FreeCAD",from_mix=False)
            angles,weights=np.unique(knees,return_inverse=True)
            for ix,k in enumerate(angles):
                if abs(k-STAND_KNEE)<1.e-7:continue
                key=obj.shape_key_add(name=f"Knee {math.degrees(k):+.4f}°",from_mix=False)
                q=active[obj.name].pose(float(k))
                key.data.foreach_set("co",(q*U).ravel().astype("f4"))
                valid=(weights==ix).astype(float)
                for j in np.flatnonzero(np.convolve(valid,np.ones(3),mode="same")):
                    key.value=float(valid[j])
                    key.keyframe_insert("value",frame=int(j)+1)
        prev=None
        hidden=None
        for i,f in enumerate(frames):
            hide=not f.visible(obj.name,tag)
            if hide!=hidden:
                obj.hide_render=obj.hide_viewport=hide
                hidden=hide
                obj.keyframe_insert("hide_render",frame=i+1)
                obj.keyframe_insert("hide_viewport",frame=i+1)
            m=matrix(f.place(obj.name,tag))
            q=m.to_quaternion()
            if prev is not None:q.make_compatible(prev)
            prev=q.copy()
            obj.location=m.to_translation()
            obj.rotation_quaternion=q
            obj.keyframe_insert("location",frame=i+1)
            obj.keyframe_insert("rotation_quaternion",frame=i+1)
    for act in bpy.data.actions:
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for point in fc.keyframe_points:point.interpolation="CONSTANT" if "hide_" in fc.data_path else "LINEAR"
    for i,title in [(0,"Inner face"),(43,"Cable path"),(76,"Extended"),(118,"Retracted"),(185,"Neutral")]:
        scene.timeline_markers.new(title,frame=i+1)
    scene.frame_set(44)
    return frames[43].view.lens


def audit_rig(sc,active,path):
    import bpy,json
    from drive_cycles import U,matrix
    ms=[]
    for i in [0,27,43,65,80,99,118,148,182,191]:
        sc.frame_set(i+1)
        f=frame_at(i/FPS)
        for name in active:
            a=sc.objects[name]
            if a.hide_render==f.visible(name,"thigh"):raise ValueError(("Layer visibility",name,i))
            if a.hide_viewport:a.hide_viewport=False
        bpy.context.view_layer.update()
        graph=bpy.context.evaluated_depsgraph_get()
        v=0.
        for name,profile in active.items():
            obj=sc.objects[name].evaluated_get(graph)
            actual=np.empty((len(obj.data.vertices),3),"f4")
            obj.data.vertices.foreach_get("co",actual.ravel())
            diff=float(np.max(np.abs(actual/U-profile.pose(f.knee))))
            if diff>.001:raise ValueError((name,i,diff))
            v=max(v,diff)
        joint=sc.objects["Shin_Tail_VM_Left"].evaluated_get(graph)
        err=np.max(np.abs(np.array(joint.matrix_world)-np.array(matrix(f.frames["shin"]))))
        if err>4.e-5:raise ValueError(("output",i,err))
        ms.append(dict(frame=i+1,knee_degrees=math.degrees(f.knee),error_mm=v,transform_error=err))
    (path/"motion_receipt.json").write_text(json.dumps(ms,indent=1),"utf8")
    print("Motion readback",len(ms),max(x["error_mm"] for x in ms),flush=True)



def shoot(job,folder,proof,width,samples,save,rig_only=False):
    import time
    import bpy
    import json
    import shutil
    from drive_cycles import make_scene,load_geometry,pose,matrix,U,WORK
    from slate_studio import rig,signcheck,store_file
    from roll_motion import Ribbon
    path=WORK/job
    out=path/folder
    out.mkdir(exist_ok=True)
    meta=signcheck(path)
    scene=make_scene(SimpleNamespace(device="CUDA",denoise="OPTIX",width=width,samples=samples,studio=True))
    scene.render.engine="BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples=samples
    scene.eevee.use_raytracing=False
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.compression=14
    scene.render.image_settings.color_mode="RGB"
    scene.render.film_transparent=False
    objects=load_geometry(scene,path)
    active={}
    for obj,tag,vertices,track in objects:
        if obj.name.startswith("Knee_Spool_"):active[obj.name]=Ribbon(vertices)
        if obj.name.startswith(("Knee_Terminal","Knee_Spool")) and obj.get("material_key")=="CU_ED":
            m=obj.active_material.copy()
            p=m.node_tree.nodes.get("Principled BSDF")
            p.inputs["Roughness"].default_value=.307
            p.inputs["Metallic"].default_value=.77
            obj.data.materials[0]=m
    assert len(active)==6
    rig(scene,center=(.12,.1,-.04),radius=.68,az=-68.,watts=.905)
    scene.view_settings.exposure=-.535
    def show(f):
        pose(scene,objects,f)
        for obj,tag,vertices,track in objects:
            if obj.name in active:
                q=active[obj.name].pose(f.knee)
                obj.data.vertices.foreach_set("co",(q*U).ravel().astype("f4"))
                obj.data.update()
            obj.matrix_world=matrix(f.place(obj.name,tag))
    start=time.time()
    prev=None
    for i in [] if rig_only else [round(t*FPS) for t in TIMES] if proof else range(N):
        f=frame_at(i/FPS)
        state=(str(f.view),f.knee)
        target=out/f"{i:04}.png"
        if prev==state:
            shutil.copyfile(last,target)
            continue
        show(f)
        scene.render.filepath=str(target)
        bpy.ops.render.render(write_still=True)
        print("Completed",i,round(time.time()-start,2),flush=True)
        prev=state
        last=target
    if save:
        lens=animate(scene,objects,active)
        scene["focus_m"]=[v*.001 for v in frame_at(43/FPS).view.target]
        bpy.context.view_layer.update()
        sc=store_file(scene,path/"knee_section.blend",lens)
        audit_rig(sc,active,path)
        parts=[o for o in sc.objects if o.get("cad_id","").startswith("Knee_Spool_")]
        if len(parts)!=6 or sum(o.hide_render for o in parts)!=1:raise ValueError("Layer readback")
        print("Registered",len(parts))


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--folder",default="film")
    p.add_argument("--width",type=int,default=1440)
    p.add_argument("--samples",type=int,default=10)
    p.add_argument("--proof",action="store_true")
    p.add_argument("--rig-only",action="store_true")
    p.add_argument("--save",action="store_true")
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    shoot(**vars(args))
