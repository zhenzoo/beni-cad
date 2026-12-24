from functools import lru_cache
from dataclasses import replace
import math
import numpy as np
from feature_timeline import SHOTS,DATA,get
from shot_design import View,ease
import module_transmission as m
import feature_train as drive
import assembly_take as events

FIRST=SHOTS["pack"].start
COUNT=SHOTS["switch"].start-FIRST
START=25
LAYERS=[(26,36,"pack"),(45,57,"ready"),(57,67,"loaded"),(68,80,"loom"),(81,92,"board"),(102,114,"loom"),(135,153,"machine")]

@lru_cache(None)
def reference():
    frames=get(DATA/"supply03/shots.json")["frames"]
    return {SHOTS[n].start-FIRST+int(f):r["readback"] for k,r in frames.items() for n,f in [k.split("_")] if n in ("pack","supply","socket")}

def recorded(i):
    if i==COUNT:return drive.profile(0)["camera"]
    v=reference()[i]["view"]
    return View(**dict(v,target=tuple(v["target"])))

def stop(i,wrap=0.):
    v=recorded(i)
    return (i,v.az+wrap,v.elevation,*v.target,v.height_mm,v.lens,v.u,v.v)

@lru_cache(None)
def control():
    return [stop(42),stop(44),
        (48,140.,15.,-174.,0.,106.,129.,96.,1192.,537.),
        (54,115.,18.,-111.,0.,107.,183.,91.,1067.,542.),
        (60,132.,13.,-45.,0.,110.,155.,99.,1165.,552.),
        (65,134.,11.,-34.,0.,111.,137.,110.,1192.,556.),
        (71,120.,12.,-29.,0.,109.,119.,114.,1107.,558.),
        (78,136.,10.,-22.,0.,107.,100.,115.,1171.,531.),
        (85,86.,9.,-21.,0.,108.,92.,106.,1183.,538.),
        (93,21.,9.,-19.,0.,109.,73.,102.,1207.,543.),
        (99,10.,5.,-18.62,0.,114.88,45.,111.,1200.,539.),
        (104,8.,3.,-18.62,0.,114.88,34.,113.,1197.,534.),
        (110,39.,9.,-18.86,9.,111.,41.,110.,1176.,540.),
        (117,99.,15.,-21.,21.,110.,43.,110.,1167.,538.),
        (124,141.,11.,-22.,25.,110.,33.,101.,1186.,537.),
        (132,157.,6.,-24.,26.7,109.5,28.,102.,1200.,541.),
        (137,173.,7.,-25.4,26.,109.4,35.,102.,1189.,545.),
        (143,225.,14.,-23.,21.,109.,66.,104.,1173.,544.),
        (150,292.,22.,-1.,-16.,105.,117.,99.,1183.,532.),
        stop(COUNT,360.),(158,337.,17.,16.,-54.,105.3,127.,95.,1201.,543.)]

def profile(i):
    if not 0<=i<COUNT:raise IndexError(i)
    n=next(k for k in ("pack","supply","socket") if SHOTS[k].start<=FIRST+i<SHOTS[k].end)
    local=FIRST+i-SHOTS[n].start
    primary,second,alpha=m.layer(i,LAYERS,"ready")
    v=recorded(i) if i<=44 else m.glide(i,control())
    if v.az>180.:v=replace(v,az=v.az-360.)
    q=reference()[i]["time"] if i<=57 else min(.392,.217+.008*max(0,i-58))
    wire=min(q,.264+.128*ease(i,121.,143.))
    clear=ease(i,31.,43.)-ease(i,48.,61.)
    return dict(scene=n,index=local,camera=v,primary=primary,overlay=second,alpha=alpha,time=q,cable=wire,stroke=events.pull(q),
        connector=events.UNPLUG*events.ease(wire,.272,.398),shell=clear)

def rerender():return range(START,COUNT)

def verify():
    states=[profile(i) for i in range(COUNT)]
    views=[x["camera"] for x in states]+[recorded(COUNT)]
    part=views[44:]
    limits=(np.max(abs(np.diff(np.unwrap(np.deg2rad([c.az for c in part])))))*180./math.pi,
            np.max(abs(np.diff([c.elevation for c in part]))),
            np.max(abs(np.diff(np.log([c.height_mm for c in part])))),
            np.max(np.linalg.norm(np.diff([c.target for c in part],axis=0),axis=1)))
    if not all(x<y for x,y in zip(limits,(12.,4.,.14,15.))):raise ValueError(("move",limits))
    for k in ("time","cable","connector"):
        if np.min(np.diff([s[k] for s in states]))< -1.e-7:raise ValueError(("backwards",k))
    for i,s in enumerate(states):
        if i<START and (s["camera"]!=recorded(i) or s["overlay"]):raise ValueError(("unchanged",i))
        if i and s["primary"]!=states[i-1]["primary"] and (states[i-1]["overlay"]!=s["primary"] or states[i-1]["alpha"]<.965):raise ValueError(("mask",i))
    if states[-1]["time"]!=states[-1]["cable"] or states[-1]["time"]!=drive.phase(0):raise ValueError("drive phase")
    if not 2.<states[135]["connector"]<events.UNPLUG:raise ValueError("release")
    print("path",limits,COUNT-START,sum(bool(p["overlay"]) for p in states))

if __name__=="__main__":verify()
