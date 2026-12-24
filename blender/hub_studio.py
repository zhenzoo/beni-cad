import sys
import math
import argparse
from pathlib import Path
from types import SimpleNamespace
from dataclasses import replace
import bpy
import time
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender"),str(ROOT/"cad")]
from wheel_studio import composition
from wheel_motion import TIRES,PLATE,group
from slate_studio import rig,signcheck,store_file
from drive_cycles import make_scene,matrix,load_geometry,pose,WORK,U
from rig_motion import move,motion_frames
from shot_design import View


def stage(mode):
    fr=composition("plate")[0]
    offsets={"lid":-24.,"beam":-5.,"stator":12.,"coils":21.,"rotor":49.,"cup":77.,"release":101.,"shaft":21.,
             "seal":-5.,"front":21.,"rear":21.,"clip":21.}
    center=fr.frames["wheel"][:3,3].copy()
    if mode=="spread":
        cfg=26.,13.,103.,84.,46.5
        offsets.pop("lid")
    elif mode=="motor":
        cfg=66.,10.,61.,82.,.0
        offsets={k:0. for k in ["stator","coils","rotor","shaft","clip","rear","front","beam","lid","seal"]}
    elif mode=="detail":
        cfg=48.,19.,36.,97.,13.
        center[2]+=9.
        offsets={k:0. for k in ["stator","coils","shaft","rear","front","beam","lid","seal"]}
        offsets.update({"rotor":34.,"coils":12.,"front":12.,"rear":12.,"shaft":12.})
    elif mode=="bearing":
        cfg=58.,16.,26.,103.,8.
        offsets={k:0. for k in ["shaft","rear","front","clip","stator","coils","beam"]}
    elif mode=="back":
        cfg=-56.,-9.,75.,78.,1.
        offsets={k:0. for k in ["rotor","shaft","rear","front","clip","stator","coils","beam","lid","seal","cup","release"]}
    elif mode=="rear":
        cfg=-80.,4.,122.,110.,1.
        center[2]+=26.
        center[0]+=8.
        offsets={k:0. for k in ["rotor","shaft","rear","front","clip","stator","coils","beam","lid","seal","cup","release"]}
    else:
        raise KeyError(mode)
    az,elev,h,lens,dy=cfg
    center[1]+=dy
    def showing(name,tag):
        if name.startswith(TIRES) or group(name) not in offsets:
            return False
        if mode in ("bearing","detail","motor") and "Front_Shields" in name:
            return False
        return True
    fr.visible=showing
    fr.view=View(az,elev,tuple(center),h,960.,540.,lens)
    return fr,offsets


def arrange(scene,objects,mode):
    fr,offsets=stage(mode)
    pose(scene,objects,fr)
    for obj,tag,_,_ in objects:
        if obj.hide_render:
            continue
        dy=offsets[group(obj.name)]
        obj.matrix_world=matrix(move(y=dy)@fr.frames[tag])
    return fr


def main():
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--shots",nargs="+",default=["motor","spread","back","detail","bearing"])
    p.add_argument("--width",type=int,default=1192)
    p.add_argument("--samples",type=int,default=12)
    p.add_argument("--out",default="hub")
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
    signcheck(path)
    t=time.time()
    objects=load_geometry(scene,path)
    rig(scene,center=(-.52,.910,-.625),radius=.796,az=77.,watts=1.04)
    scene.view_settings.exposure=-.25
    print("Prepared",len(objects),time.time()-t,flush=True)
    for mode in args.shots:
        begin=time.time()
        fr=arrange(scene,objects,mode)
        scene.render.filepath=str(path/(args.out+"_"+mode+".png"))
        bpy.ops.render.render(write_still=True)
        print("Completed",mode,round(time.time()-begin,2),round(time.time()-t,2),flush=True)
    if args.save:
        f=arrange(scene,objects,"spread")
        scene["focus_m"]=[x*.001 for x in f.view.target]
        bpy.context.view_layer.update()
        store_file(scene,path/(args.out+".blend"),f.view.lens)


if __name__=="__main__":
    main()
