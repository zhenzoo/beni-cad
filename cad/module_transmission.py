import sys,math
from pathlib import Path
from functools import lru_cache
from dataclasses import replace
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
import assembly_take as release
from assembly_sources import AS_BUILT,get,sha
from feature_linkage import HARDWARE,LAB,matrices,errors,TEETH,AXLE,ELASTIC
from kinematics import DRIVE,DRIVER,DRIVEN,STAND_HIP,STAND_KNEE,PITCH,PIN_Y,SEAT,closure
from rig_motion import move,rotate,xyz,motion_frames,punched_centers
from shot_design import View,ease,ramp,mix
from wheel_motion import seam,TIRES

RATE=24
FAST="Thigh_Service_Screw_Right"
PANEL="Thigh_Service_Hatch_Right"
SHELL="Thigh_Outer_Shell_Right"
SHOULDER="Thigh_Hip_Shoulder_Right"
SPROCKET="Hip_Pinion_Right"
DRIVEN_KEY="Hip_Driven_Pulley_Right"
MOTOR="Knee_Motor_Copper_Stator_Right"
HINGE="Knee_Hinge_Shaft_Right"
SHAFT="Knee_Hollow_Spindle_Right"
PLANET="Knee_Planet1_Right"
BRACE="Knee_Drive_Link_Right"
BUMPER="Knee_Slider_Right"
VIEWER="Wheel_ESC_U1_Right"
TREAD="Wheel_Standard_Tread_Right"
WHEEL="Wheel_Hub_Rotor_Magnets_Right"
PIVOT="Wheel_Standard_Pivot_Right"
SAMPLES=608
INTRO=[
 (0,-39.,11.,-2.,0.,114.,265.,64.,1215.,490.),
 (19,-43.,10.,-1.,-1.,114.,264.,66.,1213.,486.),
 (44,-58.,10.,-5.,-59.,100.,149.,83.,1212.,509.),
 (69,-61.,13.,8.,-79.,121.,66.,101.,1224.,525.),
 (86,-54.,14.,8.,-71.,119.,80.,101.,1211.,524.),
 (111,-46.,13.,12.,-58.,110.,134.,93.,1189.,528.),
 (135,-64.,8.,31.,-25.,109.,91.,102.,1182.,539.),
 (158,-82.,5.,35.,-27.,110.,81.,103.,1187.,536.),
 (186,-85.,8.,58.,-29.,116.,26.,120.,1190.,535.),
 (205,-97.,5.,59.,-29.,116.,23.,118.,1193.,533.),
 (239,-103.,8.,27.,-27.,108.,77.,112.,1191.,531.),
 (258,-96.,9.,14.,-29.,108.,70.,108.,1189.,531.),
 (284,-88.,4.,13.66,-38.,107.9,39.5,114.,1198.,536.),
 (317,-82.,8.,13.66,-38.,107.9,38.,118.,1195.,531.),
 (344,-74.,8.,11.,-51.,108.,85.,118.,1195.,520.),
 (376,-87.,4.,-13.,-65.,102.,97.,118.,1189.,514.),
 (399,-94.,3.,-17.,-66.,99.,90.,123.,1195.,518.),
 (424,-96.,2.,-15.,-63.,92.,67.,121.,1191.,535.),
 (459,-81.,7.,-18.,-64.,92.,79.,115.,1197.,533.),
 (485,-76.,4.,-25.,-63.,97.,102.,106.,1194.,521.),
 (508,-55.,12.,-8.,-64.,99.,139.,95.,1187.,531.),
 (536,-48.,12.,-5.,-57.,104.,164.,88.,1190.,529.),
 (558,-52.,8.,-7.,-53.,96.,184.,80.,1180.,528.),
 (591,-39.,11.,-1.,0.,114.,279.,64.,1215.,485.),
 (607,-36.,11.,-1.,0.,114.,281.,64.,1215.,485.)]

def monotone(z,keys):
    if z<=keys[0][0]:return np.asarray(keys[0][1:],float)
    if z>=keys[-1][0]:return np.asarray(keys[-1][1:],float)
    d=np.asarray(keys,float)
    t=d[:,0]
    n=int(np.searchsorted(t,z,side="right")-1)
    steps=np.diff(t)
    rates=np.diff(d[:,1:],axis=0)/steps[:,None]
    def tangent(j):
        if not 0<j<len(d)-1:return np.zeros(len(d[0])-1)
        a,b=rates[j-1],rates[j]
        h=2.*steps[j]+steps[j-1]
        k=2.*steps[j-1]+steps[j]
        return np.divide((h+k)*a*b,h*b+k*a,out=np.zeros_like(a),where=a*b>0.)
    u=(z-t[n])/steps[n]
    a=d[n,1:]
    b=d[n+1,1:]
    return a+(b-a)*u*u*(3.-2.*u)+steps[n]*u*(1.-u)*((1.-u)*tangent(n)-u*tangent(n+1))

def glide(z,keys):
    a,b,x,y,w,h,f,u,v=map(float,monotone(z,keys))
    return View(a,b,(x,y,w),h,u,v,f)

@lru_cache(None)
def rack():
    doc=get(LAB/"drive.json")
    if any(sha(ROOT/p)!=h for p,h in doc["sources"].items()):raise ValueError("source revision")
    m=get(HARDWARE)
    parts={r["id"]:r for r in m["parts"]}
    if not parts[FAST]["mount"].startswith("M2 × 5"):raise ValueError(FAST)
    pose=get(release.SEATS)["pose"]
    box=get(release.BBOX)["bounds"]
    ref={k:np.array(pose["global_mm"][peg]) for k,peg in pose["pegs"].items()}
    center={k:np.array(ab).mean(axis=0) for k,ab in box.items()}
    rules=release.tags(parts,pose)[1]
    fast=rules[FAST]
    rule=release.Track(fast.name,fast.peg,(),fast.fastener,"","")
    if fast.fastener[-2:]!=(.4,5.):raise ValueError("access screw")
    return parts,ref,center,rule,doc["home"],doc["base"]

@lru_cache(None)
def track(name):
    with np.load(AS_BUILT/(name+".npz")) as z:
        t=z["t"].ravel()
        q=z["q"]
    if q.shape!=(6,len(t)) or np.min(np.diff(t))<=0.:raise ValueError(("clock",name))
    return t,q

def sample(name,s):
    t,q=track(name)
    if not t[0]-1.e-7<=s<=t[-1]+1.e-7:raise ValueError((name,s))
    return np.array([np.interp(s,t,row) for row in q])

def access(steps):
    a,b,dist,axis,center,pitch,length=rack()[3].fastener
    phase,cover,outer=steps
    theta=a+(b-a)*phase
    tr=release.local(rack()[3],theta,np.eye(4))
    run=np.dot(np.asarray(axis),(tr@np.array([*center,1.]))[:3]-center)
    if cover>0. and run<length+17.*cover-1.e-6:raise ValueError("lid retained")
    return tr,float(run),min(length,run)/pitch

def gate(i,rise,fall):
    return ease(i,*rise)-ease(i,*fall)

def layer(i,transitions,base):
    here=base
    for start,end,to in transitions:
        if i<=start:break
        if i<end:return here,to,ease(i,start,end)
        here=to
    return here,None,0.

def profile(i):
    if not 0<=i<SAMPLES:raise IndexError(i)
    camera=glide(i,INTRO)
    home=np.asarray(rack()[4])
    launch=track("launch14")[0][-1]
    if i<=328:
        label="launch14"
        t=float(monotone(i,[(0,0.),(118,0.),(159,.134),(195,.274),(241,.633),(271,.808),(306,.938),(328,launch)])[0])
        q=sample(label,t)
    else:
        label="take20_trace"
        t=float(monotone(i,[(328,0.),(374,.189),(405,.307),(445,.374),(465,.434),(487,.539),(510,.603)])[0])
        q=sample(label,t)
    u=ease(i,487.,521.)
    q=(1.-u)*q+u*home
    q[5]=q[2]
    hold=gate(i,(304.,356.),(484.,522.))
    screw=ramp(i,45.,77.)-ramp(i,528.,559.)
    hatch=gate(i,(67.,89.),(512.,536.))
    arm=gate(i,(82.,115.),(492.,518.))
    first,other,factor=layer(i,[(82,99,"opened"),(104,135,"drive"),(237,255,"covered"),
        (264,281,"gears"),(319,341,"covered"),(341,369,"crank"),(388,409,"coil"),
        (462,483,"crank"),(483,506,"opened"),(507,520,"shell")],"shell")
    if i<=41:first,other,factor="shell","wide",.40*(1.-ease(i,13.,41.))
    if i>=560:first,other,factor="shell","wide",ease(i,560.,591.)
    if factor<.00001:other=None;factor=0.
    if factor>.99999:first,other,factor=other,None,0.
    return dict(camera=camera,primary=first,overlay=other,alpha=float(factor),q=q,lock=hold,
        release=(screw,hatch,arm),clock=t,trace=label,light=gate(i,(37.,128.),(486.,566.)),floor=1.-gate(i,(24.,49.),(547.,582.)))

SHELLS=("Thigh_Outer_Shell","Thigh_Hip_Cup","Thigh_Hip_Inlay","Thigh_Service_","Thigh_Hip_Dust_Seal","Thigh_Hip_Shoulder")
def solution(row):
    q=row["q"]
    parts,ref,center,rule,home,base=rack()
    spin=q[5]-q[2]
    angle=(home[3]-q[3])*row["lock"]
    basis=move(*base)@rotate(angle)
    world=motion_frames(q[3],q[4],spin=spin,side=-1,base=basis)
    e=errors(q,world)
    if max(e)>1.e-6:raise ValueError(("joint mismatch",e))
    tr,run,turns=access(row["release"])
    return world,tr,run,turns,e

def mounted(k,data,pose):
    parts,ref,center,rule,home,base=rack()
    world,tr,run,turns,e=pose
    h=world.get(parts[k]["motion"],ref[k])
    _,hatch,outer=data["release"]
    if k==FAST:return move(0.,-31.*outer,0.)@h@tr
    if k==PANEL:return move(0.,-17.*hatch-31.*outer,0.)@h
    if k.startswith(SHELLS) and "Insert" not in k:return move(0.,-31.*outer,0.)@h
    return h

def sightline(row,sol):
    world,_,distance,turns,gaps=sol
    v=row["camera"]
    samples={}
    for k in [FAST,PANEL,SHELL,DRIVEN_KEY,SPROCKET,PLANET,HINGE,MOTOR,SHAFT,BRACE,BUMPER,AXLE,VIEWER,TREAD]:
        samples[k]=v.project(xyz(mounted(k,row,sol),rack()[2][k]))
    q=row["q"]
    state=closure(q[4])
    a=SEAT+state.spring_length*.31
    local=(state.proximal[0]+math.cos(state.angle)*a,-PIN_Y-3.,state.proximal[1]+math.sin(state.angle)*a)
    samples[ELASTIC]=v.project(xyz(world["thigh"],local))
    samples["tooth"]=v.project(xyz(world["base"],(DRIVE.axis[0]+DRIVE.small,-30.8,DRIVE.axis[1])))
    p=DRIVE.point(DRIVE.big_arc+DRIVE.straight*.48,.4)
    samples["belt"]=v.project(xyz(world["base"],(p[0],-31.22,p[1])))
    return dict(pixels=samples,err=gaps,thread_mm=distance,rotations=turns,span_mm=state.spring_length,stroke_mm=state.compression,
        force=state.force,trace=row["trace"],clock=row["clock"],lock=row["lock"],q=q,hip_motion=DRIVE.travel(q[3]),gears=DRIVE.ratio,
        center=xyz(world["thigh"],(0.,0.,0.)),solid=row["primary"],second=row["overlay"],mix=row["alpha"])

def layer_clock(i):
    row=profile(i)
    return sightline(row,solution(row))

def inspect(path=profile,n=SAMPLES):
    body=[path(i) for i in range(n)]
    entries=[sightline(r,solution(r)) for r in body]
    root=rack()
    frames=solution(body[0])[0]
    base=motion_frames(root[4][3],root[4][4],side=-1,base=move(*root[5]))
    if any(np.max(abs(frames[k]-base[k]))>1.e-6 for k in base):raise ValueError("first frame")
    if not np.allclose(body[0]["q"],body[-1]["q"],atol=.0001):raise ValueError("last frame")
    for j,(a,b) in enumerate(zip(entries,entries[1:])):
        if a["solid"]!=b["solid"] and (a["second"]!=b["solid"] or a["mix"]<.96):raise ValueError(("splice",j))
        if a["trace"]==b["trace"] and b["clock"]<a["clock"]:raise ValueError(("clock",j))
    m=np.array([x["err"] for x in entries])
    stroke=np.array([x["thread_mm"] for x in entries])
    angle=np.array([x["rotations"] for x in entries])
    if np.max(abs(.4*angle-np.minimum(stroke,5.)))>.00001:raise ValueError("lead")
    if abs(np.max(stroke)-25.)>.00001:raise ValueError("no disengagement")
    q=np.array([r["q"] for r in body])
    angles=np.max(abs(np.diff(q[:,3:5],axis=0)),axis=0)
    print("max",m.max(0),"angular increments",angles,"layers",sum(bool(r["overlay"]) for r in body),flush=True)
    for name,start,end in [(FAST,39,70),(PANEL,70,89),(SPROCKET,135,164),("tooth",175,207),("belt",212,239),(PLANET,276,318),(BRACE,364,393),(ELASTIC,415,469),(HINGE,470,490)]:
        pts=np.array([e["pixels"][name] for e in entries[start:end]])
        print(name,np.rint(np.r_[pts.min(0),pts.max(0)]).astype(int))
    return entries

if __name__=="__main__":inspect()
