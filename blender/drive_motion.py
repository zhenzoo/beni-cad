import bpy
import sys
import math
import time
import argparse
import hashlib
import numpy as np
import json
from pathlib import Path
from mathutils import Matrix,Vector
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from drive_cycles import make_scene,load_geometry,matrix,U,WORK
from drive_camera import frame_at,DURATION,POSE_SAMPLES
from kinematics import DRIVE,REST,THROW,SPRING_LENGTH
from dataclasses import replace
from rig_motion import carrier_offset


def camera_keys(cam,f,n,prev):
    view=f.view
    (x,y,z),cx,cy=view.camera()
    cam.data.lens=view.lens
    cam.data.shift_x=cx
    cam.data.shift_y=cy
    for k in ("lens","shift_x","shift_y"):
        cam.data.keyframe_insert(k,frame=n)
    q=Matrix(view.basis()).transposed().to_quaternion()
    if prev is not None:
        q.make_compatible(prev)
    cam.location=Vector((x*U,y*U,z*U))
    cam.rotation_quaternion=q
    cam.keyframe_insert("location",frame=n)
    cam.keyframe_insert("rotation_quaternion",frame=n)
    return q


def deform_keys(obj,tag,points,track,frames):
    obj.shape_key_add(name="CAD",from_mix=False)
    if tag=="coil":
        vals={}
        for i,q in enumerate((0.,THROW)):
            name="Extended" if i==0 else "Compressed"
            target=replace(REST,spring_length=SPRING_LENGTH-q)
            pts=points+carrier_offset(points,target)
            key=obj.shape_key_add(name=name,from_mix=False)
            key.data.foreach_set("co",(pts*U).astype("f4").ravel())
            vals[i]=key
        for n,f in enumerate(frames):
            k=f.state.compression/THROW
            for i,key in vals.items():
                key.value=1.-k if i==0 else k
                key.keyframe_insert("value",frame=n+1)
    elif track is not None:
        arcs=np.asarray([DRIVE.travel(f.hip) for f in frames])
        ticks,active=np.unique(arcs,return_inverse=True)
        for k,travel in enumerate(ticks):
            name=f"s {travel:+.3f} mm"
            key=obj.shape_key_add(name=name,from_mix=False)
            v=track.bent(travel)
            key.data.foreach_set("co",(v*U).astype("f4").ravel())
            weights=(active==k).astype(float)
            touched=np.convolve((weights>1.e-8).astype(int),np.ones(3),mode="same")
            for i in np.flatnonzero(touched):
                key.value=float(weights[i])
                key.keyframe_insert("value",frame=int(i)+1)
    obj.data.update()


def build_rig(scene,objects,frames):
    cam=scene.camera
    cam.rotation_mode="QUATERNION"
    rig=bpy.data.collections.new("01 · Joint frames")
    scene.collection.children.link(rig)
    groups={}
    for obj,tag,points,track in objects:
        if tag not in groups:
            item=bpy.data.objects.new("Axis · "+tag,None)
            item.empty_display_size=.028
            item.empty_display_type="ARROWS"
            item.rotation_mode="QUATERNION"
            rig.objects.link(item)
            groups[tag]=item
        obj.parent=groups[tag]
        if tag=="coil" or track is not None:
            deform_keys(obj,tag,points,track,frames)
        state=None
        for index,frame in enumerate(frames):
            hide=frame.visible(obj.name,tag)<.5
            if hide==state:
                continue
            obj.hide_render=hide
            obj.hide_viewport=hide
            obj.keyframe_insert("hide_render",frame=index+1)
            obj.keyframe_insert("hide_viewport",frame=index+1)
            state=hide
    previous={}
    camq=None
    for index,frame in enumerate(frames):
        n=index+1
        camq=camera_keys(cam,frame,n,camq)
        for tag,anchor in groups.items():
            m=matrix(frame.frames[tag])
            rot=m.to_quaternion()
            if tag in previous:
                rot.make_compatible(previous[tag])
            previous[tag]=rot.copy()
            anchor.location=m.to_translation()
            anchor.rotation_quaternion=rot
            anchor.keyframe_insert("location",frame=n)
            anchor.keyframe_insert("rotation_quaternion",frame=n)
    for rot in bpy.data.actions:
        for layer in rot.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        if curve.data_path in ("hide_viewport","hide_render"):
                            continue
                        for key in curve.keyframe_points:
                            key.interpolation="LINEAR"


def main(job,output,fps=30):
    start=time.perf_counter()
    scene=make_scene(SimpleNamespace(device="CUDA",denoise="OPENIMAGEDENOISE",width=1920,samples=32))
    path=WORK/job
    objects=load_geometry(scene,path)
    intervals=round(DURATION*fps)
    frames=[frame_at(i/fps) for i in range(intervals)]
    scene.frame_start=1
    scene.frame_end=intervals
    scene.render.fps=fps
    scene["source_file"]="assembly.FCStd"
    scene["rig_units"]="CAD mm · 1 unit = 100 mm"
    scene["nominal_center_mm"]=DRIVE.center
    scene["model_only"]="driven pulley count, belt width, spring preload and rate"
    for timecode,tag in [(0.,"Assembly"),(1.95,"Timing"),(5.68,"Pitch"),(8.74,"Rotor"),(12.9,"Stance"),(14.76,"Apex · linkage"),(15.73,"Compression"),(19.92,"Return")]:
        scene.timeline_markers.new(tag,frame=round(timecode*fps)+1)
    build_rig(scene,objects,frames)
    scene.render.filepath="//transmission_"
    scene.frame_set(1)
    bpy.context.view_layer.update()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                space=area.spaces.active
                space.region_3d.view_perspective="CAMERA"
                space.region_3d.view_camera_zoom=10
                space.region_3d.view_distance=2.1
                space.shading.type="SOLID"
                space.shading.color_type="MATERIAL"
                space.shading.light="STUDIO"
                space.shading.show_cavity=True
                space.shading.cavity_type="BOTH"
                space.overlay.show_overlays=False
                space.clip_start=.001
    record={obj.name:(tag,pts,track) for obj,tag,pts,track in objects}
    source_hash=scene["freecad_sha256"]
    data_file=path/"assembly.FCStd"
    if hashlib.sha256(data_file.read_bytes()).hexdigest()!=source_hash:
        raise RuntimeError("Source checksum")
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    print("Saved",time.perf_counter()-start,flush=True)
    bpy.ops.wm.open_mainfile(filepath=str(output),load_ui=False)
    scene=bpy.context.scene
    checks=[]
    for n in sorted({0,1,60,96,137,155,163,175,184,196,225,268,306,325,341,358,401,434,465,489,555,599}|{round(t*fps) for t in POSE_SAMPLES}):
        t=n/fps
        f=frame_at(t)
        scene.frame_set(n+1)
        bpy.context.view_layer.update()
        dep=bpy.context.evaluated_depsgraph_get()
        errors={}
        hidden=[]
        if scene["freecad_sha256"]!=source_hash:
            raise RuntimeError("Stale scene")
        for name,(tag,points,belt) in record.items():
            obj=bpy.data.objects[name]
            alpha=f.visible(name,tag)
            if obj.hide_render!=(alpha<.5) or obj.hide_viewport!=obj.hide_render:
                raise RuntimeError(("Inconsistent visibility",n,name,obj.hide_render,alpha))
            if obj.hide_render:
                hidden.append(name)
                continue
            actual=np.asarray(obj.matrix_world)
            actual[:3,3]/=U
            expected=f.frames[tag]
            err=float(np.max(abs(actual-expected)))
            if err>2e-4:
                raise RuntimeError(("Transform",name,t,actual,expected))
            errors[name]=err
            if belt is not None or tag=="coil":
                posed=obj.evaluated_get(dep)
                v=np.empty(points.size,"f4")
                posed.data.vertices.foreach_get("co",v)
                v=v.reshape(-1,3)/U
                ref=belt.moved(f.hip) if belt is not None else points+carrier_offset(points,f.state)
                dist=float(np.max(np.linalg.norm(ref-v,axis=1)))
                if dist>.004:
                    raise RuntimeError(("Motion",name,t,dist))
                errors[name+"/deform_mm"]=dist
        cam=scene.camera
        camera_error=float(np.max(abs(np.asarray(cam.location)/U-np.array(f.view.camera()[0]))))
        if camera_error>.0003:
            raise RuntimeError(("Camera",n,camera_error))
        checks.append(dict(frame=n+1,t=t,hidden=len(hidden),active=len(record)-len(hidden),camera_mm=camera_error,
                    max_error=max(errors.values()),deformed={k:v for k,v in errors.items() if "/" in k}))
    audit=dict(file=output.name,sha256=hashlib.sha256(output.read_bytes()).hexdigest(),cad_source=source_hash,
               count=len(record),fps=fps,frames=intervals,readback=checks)
    (path/"blender_motion.json").write_text(json.dumps(audit,ensure_ascii=False,indent=1),encoding="utf8")
    print("Reopened",len(checks),max(c["max_error"] for c in checks),time.perf_counter()-start,flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("job")
    cli.add_argument("name",default="transmission.blend",nargs="?")
    args=cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    main(args.job,WORK/args.job/args.name)
