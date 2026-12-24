import math
from functools import lru_cache
from dataclasses import replace
import module_transmission as m
from feature_timeline import DATA,SHOTS,get
from shot_design import View,ease

FIRST=SHOTS["isp"].start
COUNT=SHOTS["pack"].start-FIRST
SPAN=((29,61),(79,111),(130,186))
LAYERS=[(42,53,"x5"),(96,105,"keep"),(138,149,"yaw"),(176,185,"pack")]

@lru_cache(None)
def reference():
    a,b=[get(DATA/s/"shots.json") for s in ("logic02","supply03")]
    if a["drawing"]!=b["drawing"] or a["model"]!=b["model"]:raise ValueError("board source")
    return {SHOTS[n].start-FIRST+int(f):r["readback"] for k,r in (a["frames"]|b["frames"]).items() for n,f in [k.split("_")] if n in ("isp","x5","keep","yaw","pack")}

def recorded(i):
    v=reference()[i]["view"]
    return View(**dict(v,target=tuple(v["target"])))

def stop(i,wrap=0.):
    v=recorded(i)
    return (i,v.az+wrap,v.elevation,*v.target,v.height_mm,v.lens,v.u,v.v)

@lru_cache(None)
def spans():
    return (
        [stop(29),(36,-67.,64.,2.,0.,179.,29.,94.,1204.,537.),
        (43,-107.,38.,-1.,1.,180.,39.,105.,1190.,546.),
        (49,-145.,15.,-9.,3.,185.,48.,118.,1169.,565.),stop(61)],
        [stop(79),(86,-94.,67.,6.,1.31,194.7,36.,110.,1210.,542.),
        (90,-94.,66.,6.,1.31,194.7,35.,111.,1210.,539.),
        (96,-132.,38.,1.,1.,191.,58.,108.,1196.,533.),
        (102,-180.,9.,-11.,1.,182.,99.,106.,1111.,539.),stop(111,-360.)],
        [stop(130),(134,136.,-22.,-39.,1.5,179.4,40.,133.,1119.,539.),
        (142,132.,-3.,-25.,.75,174.,79.,116.,1158.,556.),
        (150,123.,36.,13.66,0.,159.,66.,106.,1198.,540.),
        (160,105.,61.,13.66,0.,161.,49.,119.,1203.,533.),
        (171,141.,65.,13.66,0.,161.,47.,124.,1198.,537.),
        (177,151.,39.,3.,0.,148.,86.,105.,1180.,545.),stop(186)])

def profile(i):
    if not 0<=i<COUNT:raise IndexError(i)
    n=next(k for k,v in SHOTS.items() if v.start<=FIRST+i<v.end)
    j=i+FIRST-SHOTS[n].start
    primary,other,alpha=m.layer(i,LAYERS,"isp")
    camera=recorded(i)
    for a in spans():
        if a[0][0]<i<a[-1][0]:
            camera=m.glide(i,a)
            if camera.az< -180.:camera=replace(camera,az=camera.az+360.)
            break
    pan=math.radians(43.*ease(i,144,157)-87.*ease(i,157,169)+44.*ease(i,169,176))
    fan=math.pi*(i-48)/14.
    lift=reference()[max(48,min(101,i))]["lift"]*(1.-ease(i,110,128))
    slip=reference()[max(102,min(143,i))]["slip"]-59.*ease(i,149,175)
    return dict(scene=n,index=j,primary=primary,overlay=other,alpha=alpha,camera=camera,azimuth=pan,fan=fan,lift=lift,slip=slip)

def rerender():
    return [i for a,b in SPAN for i in range(a+1,b)]

def verify():
    import numpy as np
    seq=[profile(i) for i in range(COUNT)]
    poses=[q["camera"] for q in seq]+[recorded(COUNT)]
    limits=(np.max(abs(np.diff(np.unwrap(np.deg2rad([c.az for c in poses])))))*180./math.pi,
        np.max(abs(np.diff([c.elevation for c in poses]))),
        np.max(abs(np.diff(np.log([c.height_mm for c in poses])))),
        np.max(np.linalg.norm(np.diff([c.target for c in poses],axis=0),axis=1)))
    if not all(x<y for x,y in zip(limits,(11.,8.,.14,9.))):raise ValueError(("move",limits))
    for i,row in enumerate(seq):
        if i not in rerender() and (row["overlay"] or row["primary"]!=row["scene"] or row["camera"]!=recorded(i)):raise ValueError(("seam",i))
        if row["scene"]=="keep" and row["slip"]!=reference()[i]["slip"]:raise ValueError(("card",i))
        if row["scene"]=="x5" and abs(row["fan"]-reference()[i]["fan"])>1.e-6:raise ValueError(("fan",i))
        if i and row["primary"]!=seq[i-1]["primary"] and (row["primary"]!=seq[i-1]["overlay"] or seq[i-1]["alpha"]<.97):raise ValueError(("mask",i))
    print("path",limits,len(rerender()),sum(bool(p["overlay"]) for p in seq))

if __name__=="__main__":verify()
