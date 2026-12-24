import sys
from pathlib import Path
import math
import numpy as np
from types import SimpleNamespace
from dataclasses import replace

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender"),str(ROOT/"cad")]
from kinematics import STAND_HIP,STAND_KNEE,closure,DRIVE,L1,L2
from shot_design import View,ease,mix,cut,camera_path
from rig_motion import motion_frames,xyz,rotate,move
from wheel_motion import TIRES,PLATE,seam,group

FPS=24
LENGTH=19
FRAMES=FPS*LENGTH
CUTS=[0,2.50,5.42,7.96,10.69,13.75,15.52,17.33,19.]
TEST=[.29,1.54,2.36,2.71,4.17,5.19,5.59,6.94,8.13,9.08,10.22,10.85,11.69,12.83,13.54,14.04,15.17,15.83,16.88,18.1,18.93]
ACTIVE=[
 (.0,.21,.36),(.59,.21,.36),(1.82,.03,-.32),(2.5,.03,-.32),
 (2.84,.03,-.32),(3.71,.48,-.22),(4.91,-.047,-.31),
 (5.77,.07,-.43),(6.29,.285,.55),(6.73,.24,.314),
 (7.38,.045,-.365),(7.92,.04,-.04),(17.33,.04,-.04),
 (17.92,.04,-.04),(18.27,.24,.41),(18.53,.14,.19),(18.83,.22,.26),(19.,.20,.24)]


def moment(t):
    h,k=cut(t,ACTIVE)
    shot=sum(t>=x for x in CUTS)-1
    tire=int(shot>=7)
    rotation=(h+k-STAND_HIP-STAND_KNEE)
    flex=0.
    pull=0.
    if shot==4:
        rotation+=2*math.pi*ease(t,11.54,13.59)
    if shot==5:
        flex=ease(t,14.36,15.02)
    if shot==6:
        tire=int(t>=16.37)
        flex=1.
        pull=261.*ease(t,15.54,16.35) if not tire else 261.*(1.-ease(t,16.37,17.24))
    if shot==7:
        flex=1.-ease(t,17.43,17.95)
        rotation-=4.1*ease(t,18.07,18.98)
    state=closure(k)
    f=motion_frames(h,k,state.compression,rotation)
    h0=xyz(f["wheel"],(0.,0.,0.))
    shift=0.
    if shot==0:
        shift=90.*ease(t,.68,1.79)
    elif shot==7:
        shift=90.*(1.-ease(t,18.14,18.81))
        h0[1]+=shift
    def board(n):return "_ESC_" in n or "_Power_" in n or "_Phase_" in n or n.startswith(("Shin_Harness","Wheel_Star_"))
    def mechanics(n):return n.startswith(("Thigh_Outer_","Thigh_Service_","Thigh_Hip_","Thigh_Return_"))
    def visible(name,tag):
        if name.startswith(TIRES):
            return name.startswith(TIRES[tire]) and shot in (0,5,6,7)
        if shot in (0,5,6,7):
            if board(name):return False
            if name.startswith(("Wheel_Hub_","Shin_Harness")):return name.startswith(("Wheel_Hub_Back","Wheel_Hub_Cowl","Wheel_Hub_Rotor_Cup"))
            if shot in (5,6) and name.startswith(("Hip_","Knee_","Thigh_","Central_")):return False
            return True
        if shot==1:
            if name.startswith(("Shin_","Wheel_")) or board(name):return False
            if t>3.16 and name.startswith(("Thigh_","Hip_Crown","Hip_Belt_Tensioner","Knee_","Central_")):return False
            if t>3.16 and name.startswith(("Hip_Rotor_Cup","Hip_Rotor_Magnets","Hip_Drive_Motor")):return False
            return True
        if shot==2:
            if name.startswith(("Wheel_","Knee_Spring_Suspension","Knee_Guide_Collar","Knee_Guide_Seal")) or board(name) or tag in ("driver","belt","driver_cage","base"):return False
            return not mechanics(name)
        if shot==3:
            if name.startswith(("Shin_","Wheel_ESC_","Wheel_Power_","Wheel_Star_")):return True
            if "Wheel_Hub_Back_Cap" in name:return t<8.93
            return group(name) in ("lid","stator","coils","rotor","cup","seal","shaft")
        if shot==4:
            if name.startswith(("Wheel_Power_","Wheel_Star_","Shin_")):return True
            return group(name) in ("release","beam","stator","coils","rotor","cup","seal","shaft","front","rear","clip","lid")
        return False
    def place(name,tag):
        orig=f[tag]
        if name.startswith(TIRES):
            orig=orig@seam(TIRES[tire],name,flex,pull)
        if shot in (0,7):
            if name.startswith("Central_"):return orig
            return move(y=shift)@orig
        if shot==1 and t<3.17 and name.startswith(("Thigh_","Hip_Crown","Knee_","Central_")):
            a=ease(t,2.57,3.17)
            return move(-114*a,-32*a,80*a)@orig
        if shot==3 and name.startswith("Wheel_Hub_Back_Cap"):
            a=ease(t,8.,8.91)
            return move(55.*a,-24.*a,-11.*a)@orig
        if shot==4:
            slide=ease(t,10.77,11.62)
            push=1.-ease(t,12.83,13.68)
            d=slide*push
            offsets=dict(cup=57.,rotor=30.,release=78.,front=0.,rear=0.,clip=0.,shaft=0.)
            return move(y=offsets.get(group(name),0.)*d)@orig
        return orig
    if shot==0:
        a=ease(t,.61,2.01)
        cam=View(19,13,(-20.,18.,-48.),212.,1128.,548.,74.).blend(View(62.,9.,(-28.,163.,-42.),212.,1236.,544.,77.),a)
    elif shot==1:
        cam=camera_path(t,[(2.50,View(-108.,17.,(9.,29.,3.),107.,1148.,517.,91.)),(3.24,View(-97.,7.,(10.,27.,4.),87.,1160.,527.,121.)),
                           (4.65,View(-89.,4.,(13.,27.,4.),83.,1146.,525.,138.)),(5.42,View(-66.,17.,(40.,23.,7.),54.,1138.,515.,91.))])
    elif shot==2:
        cam=View(77.,12.,(-35.,68.,-6.),87.,1176.,537.,102.)
    elif shot==3:
        c=h0.copy()
        c[1]-=17.
        cam=View(-53.,-4.,c,66.,1202.,575.,76.).blend(View(-77.,7.,c,40.,1235.,539.,104.),ease(t,8.33,9.32))
    elif shot==4:
        c=h0.copy()
        c[1]+=32.*ease(t,10.8,11.62)*(1.-ease(t,12.83,13.68))
        cam=View(65.,9.,c,71.,1192.,537.,90.).blend(View(23.,13.,c,95.,1176.,522.,100.),ease(t,10.93,11.69)*(1.-ease(t,12.78,13.74)))
    elif shot==5:
        cam=View(90.,.4,h0+np.array([0.,21.,0.]),106.,1232.,540.,185.)
    elif shot==6:
        cam=View(24.,8.,h0+np.array([0.,20.+pull*.08,2.]),143.,1170.,537.,83.)
    else:
        cam=View(88.,2.,h0+np.array([0.,19.,0.]),119.,1212.,545.,112.).blend(
                 View(54.,13.,(-38.,81.+shift,-47.),207.,1187.,525.,63.),ease(t,17.94,18.88))
    return SimpleNamespace(t=t,hip=h,knee=k,state=state,shot=shot,frames=f,view=cam,visible=visible,place=place,move=shift,offset=pull,tire=tire,pinch=flex)

def main():
    import time
    import shutil
    import argparse
    import bpy
    from esc_studio import decorate,pose_labels,mask_relief
    from slate_studio import rig,signcheck
    from drive_cycles import make_scene,matrix,load_geometry,pose,WORK,U
    cli=argparse.ArgumentParser()
    cli.add_argument("job")
    cli.add_argument("--out",default="rush")
    cli.add_argument("--test",action="store_true")
    cli.add_argument("--width",type=int,default=1280)
    cli.add_argument("--samples",type=int,default=8)
    cli.add_argument("--start",type=int,default=0)
    cli.add_argument("--stop",type=int,default=FRAMES)
    args=cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    path=WORK/args.job
    out=path/args.out
    out.mkdir(exist_ok=True)
    scene=make_scene(SimpleNamespace(device="CUDA",denoise="OPTIX",width=args.width,samples=args.samples,studio=True))
    scene.render.engine="BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples=args.samples
    scene.eevee.use_raytracing=False
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.compression=6
    scene.render.image_settings.color_mode="RGB"
    meta=signcheck(path)
    objects=load_geometry(scene,path)
    labels=decorate(scene,objects,meta)
    mask_relief(scene,objects,path)
    rig(scene,center=(-.52,.68,-.48),radius=1.26,az=65.,watts=.997)
    scene.view_settings.exposure=-.53
    scene.render.film_transparent=False
    copies=[]
    pairs=[moment(.5),moment(18.5)]
    for obj,tag,*_ in objects:
        if obj.name.startswith("Central_") or not any(v.visible(obj.name,tag) for v in pairs):continue
        twin=obj.copy()
        scene.collection.objects.link(twin)
        copies.append((twin,obj.name,tag))
    mirror=np.diag([1.,-1.,1.,1.])
    start=time.time()
    indices=[round(t*FPS) for t in TEST] if args.test else range(args.start,args.stop)
    prev=None
    for i in indices:
        target=out/f"{i:04}.png"
        f=moment(i/FPS)
        sig=(f.shot,f.hip,f.knee,str(f.state),str(f.view),f.move,f.offset,f.pinch,f.tire,tuple(f.frames["wheel"].ravel()))
        if prev==sig and not 7.93<f.t<9.35 and not 2.49<f.t<3.2:
            shutil.copyfile(last,target)
            continue
        last=target
        prev=sig
        pose(scene,objects,f)
        for obj,tag,*_ in objects:
            if not obj.hide_render:obj.matrix_world=matrix(f.place(obj.name,tag))
        for twin,name,tag in copies:
            twin.hide_viewport=twin.hide_render=f.shot not in (0,7) or not f.visible(name,tag)
            if not twin.hide_render:twin.matrix_world=matrix(mirror@f.frames[tag])
        pose_labels(objects,labels)
        scene.render.filepath=str(target)
        now=time.time()
        bpy.ops.render.render(write_still=True)
        print("Completed",i,f.shot,round(time.time()-now,2),round(time.time()-start,2),flush=True)


if __name__=="__main__":
    main()
