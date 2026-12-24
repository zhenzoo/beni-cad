import sys
import math
import argparse
import time
import json
from pathlib import Path
import bpy
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from drive_cycles import make_scene,load_geometry,pose,matrix,WORK,U
from slate_studio import leg_view,signcheck,rig,seamless,store_file
from shot_design import View
from wheel_motion import seam,TIRES,PLATE
from rig_motion import motion_frames,move,rotate,cast
from kinematics import STAND_HIP,STAND_KNEE,closure


def install(objects,frame,off,pinch=0.,offset=0.,roll=0.):
    for obj,tag,v,track in objects:
        name=obj.name
        if name.startswith(TIRES):
            if not name.startswith(TIRES[off]):
                obj.hide_render=obj.hide_viewport=True
                continue
            obj.matrix_world=matrix(frame.frames["wheel"]@seam(TIRES[off],name,pinch,offset,roll))


def composition(mode):
    f=leg_view("hero")
    off=mode in ("trail","release","lug","letters","wheel","rear","folded","slide","exchange")
    plate=mode=="plate"
    show_leg=mode in ("wheel","rear","folded","slide","plate","assembly","exchange")
    angle=math.radians(-45.) if mode in ("trail","street") else 0.
    f.hip=.04
    knee=-.32
    if mode in ("folded","exchange"):
        f.hip=.26
        knee=.65
    f.state=closure(knee)
    f.frames=motion_frames(f.hip,knee,spin=angle-STAND_HIP-STAND_KNEE)
    use=f.visible
    def visible(name,tag):
        if name.startswith(TIRES):
            return not plate and name.startswith(TIRES[off])
        if name.startswith(PLATE):
            return show_leg
        return show_leg and use(name,tag)
    f.visible=visible
    target=f.frames["wheel"][:3,3].copy()
    target[1]+=17.
    az,el,h,lens=90.,0.,112.,200.
    if mode=="latched":
        f.frames=motion_frames(f.hip,knee,spin=math.radians(19)-STAND_HIP-STAND_KNEE)
        az,el,h,lens=70.,4.,91.,130.
    if mode=="street":
        h=92.
    if mode=="plate":
        target[1]-=10.
        h=70.
        az,el,lens=77.,5.,97.
    elif mode in ("wheel","rear","assembly","folded"):
        target[0]+=30.
        target[1]-=16.
        target[2]+=31.
        az,el,h,lens=59.,15.,169.,58.
        if mode=="rear":
            az,el=-82.,-8.
        if mode=="folded":
            az,el=109.,9.
    elif mode in ("lug","letters"):
        az,el,h,lens=143.,27.,81.,91.
        target[2]+=17.
        if mode=="letters":
            az,el,h,lens=84.,13.,38.,93.
            target[2]+=34.
    elif mode in ("slide","exchange"):
        az,el,h,lens=23.,13.,146.,64.
        target[1]+=28.
        target[2]+=12.
    elif mode in ("lock","release"):
        h=73. if mode=="lock" else 108.
        target[1]+=6.
    f.view=View(az,el,tuple(target),h,960.,540.,lens)
    return f,off,float(mode in ("release","slide","exchange")),68. if mode in ("slide","exchange") else 0.


def execute():
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--width",type=int,default=1120)
    p.add_argument("--samples",type=int,default=12)
    p.add_argument("--out",default="wheel")
    p.add_argument("--device",default="CUDA")
    p.add_argument("--denoise",default="OPTIX")
    p.add_argument("--shots",nargs="+",default=["trail","street","lock","release","plate","wheel","rear","lug","slide"])
    p.add_argument("--exposure",type=float,default=-.44)
    p.add_argument("--engine",default="CYCLES")
    p.add_argument("--save",action="store_true")
    p.add_argument("--watts",type=float,default=1.)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.studio=True
    scene=make_scene(args)
    scene.render.engine=args.engine
    scene.eevee.taa_render_samples=args.samples
    path=WORK/args.job
    signcheck(path)
    t=time.time()
    objects=load_geometry(scene,path)
    rig(scene,center=(-.71,.866,-.621),radius=.91,az=87.,watts=args.watts)
    scene.view_settings.exposure=args.exposure
    print("Prepared",len(objects),time.time()-t,flush=True)
    read={}
    for mode in args.shots:
        f,off,pinch,offset=composition(mode)
        begin=time.time()
        pose(scene,objects,f)
        install(objects,f,off,pinch,offset)
        scene.render.filepath=str(path/(args.out+"_"+mode+".png"))
        bpy.ops.render.render(write_still=True)
        read[mode]=dict(view=f.view.__dict__,seconds=time.time()-begin,unlocked=bool(pinch),travel_mm=offset,
                         visible=[o.name for o,_,_,_ in objects if not o.hide_render])
        print("Completed",mode,round(time.time()-begin,2),round(time.time()-t,2),flush=True)
    (path/(args.out+"_reads.json")).write_text(json.dumps(read,indent=1),encoding="utf8")
    if args.save:
        f,off,pinch,offset=composition("wheel")
        pose(scene,objects,f)
        install(objects,f,off,pinch,offset)
        scene["focus_m"]=[x*.001 for x in f.view.target]
        bpy.context.view_layer.update()
        store_file(scene,path/(args.out+".blend"))


if __name__=="__main__":
    execute()
