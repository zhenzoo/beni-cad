from functools import lru_cache
from dataclasses import replace
import numpy as np
from feature_timeline import DATA,get
from shot_design import View,ease
import assembly_service as svc

PART="Front_Torso_Shell"
LAST=96
BEGIN=77
IN=(78,90)
OUT=(6,16)

@lru_cache(1)
def sheet():
    doc=get(DATA/"knoll.json")
    row=doc["groups"]["shell"]
    start=np.subtract(doc["grid"]["shell"],row["center"])
    if not np.allclose(row["basis"],np.eye(3),atol=1.e-7):raise ValueError("panel orientation")
    if set(row["keys"])!={PART,"Mondo_Brand_Badge","Mondo_White_Ink"}:raise ValueError("front cover")
    return row["keys"],start

@lru_cache(1)
def joint():
    keys,layout=sheet()
    refs=svc.m.rack()
    center=svc.m.xyz(refs[1][PART],refs[2][PART])
    track=svc.tracks()[PART]
    if any(svc.tracks()[k]!=track for k in keys):raise ValueError("shell group")
    if track.moving or track.shape or track.fastener:raise ValueError("panel motion")
    return np.array(center),svc.events.shift(track,1.)

def shift(i):
    u=ease(i,87.,LAST)
    v=ease(i,77.,94.)
    return sheet()[1]+(joint()[1]-sheet()[1])*np.array([u,u,v])

def focus(i):
    origin=joint()[0]
    a=ease(i,BEGIN,LAST)
    b=ease(i,BEGIN+3,LAST)
    look=origin+shift(i)
    d=np.array([0.,0.,15.5])-origin-sheet()[1]
    target=tuple(look+(1.-a)*d)
    h=696.*(1.-.031*ease(i,48.,96.))
    return View(-90.+32.*b,89.7-45.7*b,target,h+(310.-h)*a,1154.+13.*a,540.,332.-214.*b)

def wide(view,i):
    if i>=16:return view
    p=focus(LAST)
    return p.blend(view,ease(i,0.,16.))

def mix(name,f):
    return ease(f,*IN) if name=="inventory" else 1.-ease(f,*OUT)

def proof(view,v):
    return {k:view.project(svc.m.xyz(svc.m.rack()[1][k],svc.m.rack()[2][k])+v) for k in sheet()[0]}
