import math
from collections import defaultdict
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
import numpy as np
import assembly_continuous as origin
from assembly_continuous import events,m

CUT=.403
SEPARATE=.417
TRAVEL=4.5
OPEN=.78
PITCH=.45
CLIP="Hip_Journal_Clip_"
BOLTS="Hip_Flange_Screws_"
RINGS=("Hip_Bearing_Clamp_","Hip_Main_Bearing_","Hip_Bearing_","Hip_Race_Shim_","Hip_Entry_Wiper_","Hip_Dust_Cowl_",CLIP)
ROOT=Path(__file__).resolve().parents[1]
CERT=origin.PROOF.parents[1]/"serviceRig01"/"audit.json"

def retained(k,rule,part):
    if k.startswith(RINGS):return False
    if rule.name=="06":return True
    if part["motion"] in ("loom_R_HIP","loom_L_HIP","loom_R_KNEE","loom_L_KNEE","tail_R_HIP","tail_L_HIP","tail_R_KNEE","tail_L_KNEE"):return True
    if rule.name not in ("07","08"):return False
    if k.startswith("Hip_"):return not k.startswith(("Hip_Flange_","Hip_Pulley_Shear_Dowels_"))
    return k.startswith(("Knee_ESC_","Knee_Phase_","Knee_Pilot_","Knee_Transfer_","Knee_Motor_","Knee_Sun_","Knee_Stator_","Knee_Carrier_","Knee_Rotor_","Knee_Coaxial_","Knee_Annulus_","Knee_Bond_","Knee_Planet","Knee_Thrust_","Knee_Gear_","Knee_Follower_","Knee_Key_Pins_"))

def rule_for(k,t,part):
    y=1. if k.endswith("_Left") else -1.
    if k.startswith(RINGS):
        if not k.endswith(("_Left","_Right")):raise ValueError(k)
        return replace(t,steps=((.458,.496,0.,y*12.,0.),(.537,.828,0.,y*127.,0.)))
    if retained(k,t,part):return replace(t,steps=tuple(q for q in t.steps if q[1]<=CUT))
    if t.name in ("07","08"):
        moves=tuple((SEPARATE,*s[1:]) if s[0]==CUT else s for s in t.steps)
        if k.startswith(BOLTS):moves=((CUT,SEPARATE,0.,y*TRAVEL,0.),)+moves
        return replace(t,steps=moves)
    return t

def adapt(p):
    items={k:rule_for(k,t,p.parts[k]) for k,t in p.ids.items()}
    table=defaultdict(list)
    for k,t in items.items():table[t].append(k)
    p.ids=items
    p.table=dict(table)
    return p

@lru_cache(None)
def tracks():
    parts=m.rack()[0]
    return {k:rule_for(k,t,parts[k]) for k,t in origin.hardware().items()}

def progress(q):return events.ease(q,CUT,SEPARATE)

def open_clip(v,q):
    p=events.ease(q,.436,.456)
    if p==0.:return v
    out=v.copy()
    x,z=v[:,0],v[:,2]
    r=np.hypot(x,z)
    a=np.mod(np.arctan2(z,x)+.83,math.tau)-math.pi
    mid=(19.29+21.48)*.5
    rad=OPEN*p
    t=a*mid/(mid+rad)+math.pi-.83
    out[:,0]=(r+rad)*np.cos(t)
    out[:,2]=(r+rad)*np.sin(t)
    return out

def turn_fasteners(k,v,q):
    h="Hip_Flange_"+k.split("_")[-1]
    ref=np.array(m.rack()[0][h]["detail"]["bolt_centers_mm"])
    pos=v[:,[0,2]]
    dist=np.linalg.norm(pos[:,None,:]-ref[None,:,:],axis=2)
    if dist.min(axis=1).max()>2.121 or len(set(np.argmin(dist,1)))!=4:raise ValueError(("axis",k))
    centers=ref[np.argmin(dist,axis=1)]
    a=math.tau*(1. if k.endswith("_Right") else -1.)*progress(q)*TRAVEL/PITCH
    c,s=math.cos(a),math.sin(a)
    ret=v.copy()
    ret[:,[0,2]]=(pos-centers)@np.array([[c,s],[-s,c]])+centers
    return ret

def deformed(k,v,q):
    if k.startswith(CLIP):return open_clip(v,q)
    if k.startswith(BOLTS):return turn_fasteners(k,v,q)
    return v

def moved(k,q):
    ref=m.rack()[1][k]
    return ref@events.local(tracks()[k],q,ref)

def measure(state):
    result=origin.measure(state)
    if state["q"]<=CUT:return result
    for k in result["locations"]:
        tip=k in result["pixels"]
        x=origin.tips()[k] if tip else m.rack()[2][k]
        p=tuple(m.xyz(moved(k,state["q"]),x))
        result["locations"][k]=p
        if tip:result["pixels"][k]=state["camera"].project(p)
    return result

def affected():
    return {i for i in range(origin.SAMPLES) if origin.profile(i)["q"]>CUT}
