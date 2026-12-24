from functools import lru_cache
from dataclasses import replace
import numpy as np
import math
from pathlib import Path
import module_transmission as m
import assembly_sources as src
import body_camera,card_camera
from opening_balance import adjust,correction
from intro_motion import shift
from assembly_sources import WORK,ROOT,AS_BUILT,get,sha
from shot_design import View,ease,ramp
from rig_motion import cast,xyz,move,rotate,motion_frames
from kinematics import wheel_center

MARKS={
    4:(614,785.9779640585964,9,43),
    5:(502,784.9373287060208,10,42),
    6:(424,767.6234354871892,9,42),
    7:(394,761.899705941009,7,34)}
BEGIN={
    4:View(27.,10.,(-1.,0.,112.),269.,1225.,506.,66.),
    5:View(-35.,16.,(0.,0.,114.),272.,1223.,505.,65.),
    6:View(-26.,11.,(0.,0.,112.),267.,1222.,506.,65.)}
LABELS={4:"04-body",5:"05-boards",6:"06-head",7:"07-motion"}
PREFIX={4:60,5:59,6:54,7:0}
SOURCE={4:0,5:45,6:72,7:48}
KEYFRAME={4:0,5:199,6:72,7:48}
ACTIVE={n:PREFIX[n]+SOURCE[n] for n in PREFIX}
SHOTS=WORK/"ears03/story/shots"
ROAD=WORK/"running01/timeline.json"
STEREO="Stereo_Window_Right"
DIODE="Head_DiffuserR"
SENSOR="PCB_Sensor_Core"
CPU="PCB_CPU_Core"
ISP="PCB_ISP_Core"
COWL="Head_Cowl_Dorsal"
LEG="Thigh_Outer_Shell_Right"
TIP="Head_FinR"
BAT="Battery_Pack_Housing"
TRIGGER={4:[STEREO,"Stereo_Window_Left","Mondo_Brand_Badge"],5:[SENSOR,CPU,ISP],6:[DIODE,TIP,"Head_Prime_Window"],7:[LEG,m.TREAD,m.HINGE]}

@lru_cache(None)
def timeline():
    film=get(ROAD)
    audit=get(ROAD.parent/"field_of_view.json")
    if sha(ROAD)!=audit["timeline"] or any(audit["fail"].values()) or film["fps"]!=24:raise ValueError("movement")
    return film["rows"]

@lru_cache(None)
def offset():
    matrices=[m.rack()[1][k] for k in (STEREO,DIODE,SENSOR,CPU,ISP,COWL,TIP,BAT)]
    if any(np.max(abs(x-matrices[0]))>1.e-6 for x in matrices[1:]) or abs(matrices[0][:3,:3]-np.eye(3)).max()>1.e-6:raise ValueError("dissimilar datums")
    return tuple(matrices[0][:3,3])

@lru_cache(None)
def head(f):
    doc=get(SHOTS/f"{f:04}.json")
    return View(**doc["view"]),float(doc["yaw"])

def reference(n,f):
    if n==4:return body_camera.at(f).view
    if n==5:return card_camera.at(f).view
    if n==6:return head(f)[0]
    if n==7:return View(**timeline()[f]["view"])
    raise KeyError(n)

def motion(n,i):
    frame=max(0,i-PREFIX[n])
    view=reference(n,frame)
    if n==7:return view
    goal=shift(view,offset())
    if i>=PREFIX[n]:return goal
    stop=PREFIX[n]-(8 if n==4 else 0)
    if i>=stop:return goal
    progress=ease(i,12,stop)
    cam=BEGIN[n].blend(goal,progress)
    az=cam.az+({4:8.,5:-3.8,6:-1.75}[n]*math.sin(math.pi*ramp(i,5,stop)))
    return replace(cam,az=az)

def package(n,i):
    if n==7:
        t=.40+.60*ease(i,6,29)
        return ("leg","body",t) if i<29 else ("body",None,0.)
    module={4:"trunk",5:"stack",6:"head"}[n]
    if n==5:
        if i>=85:return "sensor",None,0.
        if i>73:return "stack","sensor",ease(i,73,85)
    end={4:49,5:47,6:42}[n]
    if i>=end:return module,None,0.
    return module,"body",.40*(1.-ease(i,18,end))

def profile(n,i):
    if i<0 or i>=ACTIVE[n]:raise ValueError((n,i))
    f=max(0,i-PREFIX[n])
    degrees=head(f)[1] if n==6 else 0.
    primary,overlay,t=package(n,i)
    view=adjust(motion(n,i),i,MARKS[n])
    return dict(unit=n,clock=i,previous=f,camera=view,primary=primary,overlay=overlay,mix=t,
        floor=1. if n==7 else 1.-ease(i,18,43),yaw=degrees,shift=correction(i,MARKS[n]))

@lru_cache(None)
def pose(i):
    row=timeline()[i]
    _,_,theta,h,b,s=row["q"]
    cx,cz=wheel_center(h,b)
    d=cast(rotate(theta),np.array([cx,0.,cz]))
    phi=row["yaw"]
    a=np.eye(4)
    a[:2,:2]=((math.cos(phi),-math.sin(phi)),(math.sin(phi),math.cos(phi)))
    base=move(*row["wheel"])@a@move(*(-d))@rotate(theta)
    pairs={side:motion_frames(h,b,spin=angle-theta,side=side) for side,angle in zip([1,-1],row["spin"])}
    return base,pairs

def matrix(k,state):
    item=m.rack()[0][k]
    if state["unit"]==7:
        base,pairs=pose(state["clock"])
        return base@pairs[src.side(k)].get(item["motion"],np.eye(4))
    ref=m.rack()[1][k]
    if state["unit"]!=6 or not item["top_module"].startswith("Mod_05_"):return ref
    phi=math.radians(state["yaw"])
    if item["motion"].startswith("yaw_"):
        phi*=dict(yaw_rotor=1.,yaw_cage=.5*(1.+.794/11.75),yaw_spiral=.5,yaw_pigtail=.5).get(item["motion"],0.)
    turn=np.eye(4)
    turn[:2,:2]=((math.cos(phi),-math.sin(phi)),(math.sin(phi),math.cos(phi)))
    return ref@turn

def marks(state):
    n=state["unit"]
    points={}
    for k in TRIGGER[n]:
        t=matrix(k,state)
        anchor=xyz(t,m.rack()[2][k])
        points[k]=state["camera"].project(anchor)
    return points

def verify(n):
    rows=[profile(n,i) for i in range(ACTIVE[n])]
    steps=np.diff(np.array([(t["camera"].az,math.log(t["camera"].height_mm),t["camera"].u) for t in rows]),axis=0)
    for a,b in zip(rows,rows[1:]):
        if a["primary"]!=b["primary"] and (a["overlay"]!=b["primary"] or a["mix"]<.975):raise ValueError("transition")
    for s in rows:
        if s["clock"]>=MARKS[n][3] and s["camera"]!=motion(n,s["clock"]):raise ValueError("reframe overrun")
        if not np.isfinite(np.array(list(marks(s).values()))).all():raise ValueError("marker")
    first=rows[0]
    if abs(first["shift"]-.5*(MARKS[n][1]-MARKS[n][0]))>.501 or first["mix"]!=.4:raise ValueError("cover")
    return dict(count=len(rows),overlay=sum(bool(t["overlay"]) for t in rows),max_step=abs(steps).max(0),gap=MARKS[n][1]-MARKS[n][0]-first["shift"],dx=first["shift"])

if __name__=="__main__":
    for ident in MARKS:print(ident,verify(ident))
