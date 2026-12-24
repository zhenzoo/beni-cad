from pathlib import Path
import sys,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"scripts"),str(ROOT/"blender")]
from assembly_layout import Plan,frame,project,STAGE
import assembly_service as service
from feature_timeline import *
from shot_design import View,camera_path,ramp,ease
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
import numpy as np

def shot(n):
    t=n/(SHOTS["whole"].frames-1.)
    q=1.-.16*t-.84*ramp(t,.019,.981)
    angle=-49.+19.*ramp(t,.072,1.)
    tilt=10.+14.*(1.-ease(t,.24,.88))
    lens=74.+32.*(1.-t)
    return max(0.,q),angle,tilt,lens

def plan():
    layout=get(STAGE/"layout.json")
    report=get(STAGE/"release_audit.json")
    if report["schedule"]!=sha(STAGE/"layout.json"):raise ArithmeticError("model")
    obj=service.adapt(Plan(layout["spacing"]))
    rows=[]
    keys=[]
    n=SHOTS["whole"].frames
    for i in range(n):
        q,angle,tilt,lens=shot(i)
        points=obj.apply(q)
        v=frame(points,angle,tilt,lens,.15,.048,1167.,540.)
        keys.append([*v.target,v.height_mm])
        rows.append(dict(az=angle,el=tilt,lens=lens,phase=q))
    center=gaussian_filter1d(np.asarray(keys)[:,:3],2.32,axis=0,mode="nearest")
    for i in range(n):
        s=ramp(i,n-20,n-1)
        center[i]=center[i]*(1.-s)+np.array([3.,0.,109.])*s
    limits=[]
    for i,x in enumerate(rows):
        p=np.concatenate(list(obj.apply(x["phase"]).values()))
        r=np.array(View(x["az"],x["el"],(0.,)*3,200.).basis())
        d=(p-center[i])@r.T
        h=max(np.max(abs(d[:,1])/.459+d[:,2]*20.25/x["lens"]),np.max(abs(d[:,0])*9./16./.362+d[:,2]*20.25/x["lens"]))
        limits.append(h)
        x["target"]=center[i].tolist()
    headroom=np.maximum.accumulate(np.array(limits)[::-1])[::-1]
    size=gaussian_filter1d(maximum_filter1d(headroom,size=3,mode="nearest"),2.26,mode="nearest")
    size=np.maximum.accumulate(np.maximum(size,headroom)[::-1])[::-1]
    master=[]
    for i,x in enumerate(rows):
        p=np.concatenate(list(obj.apply(x["phase"]).values()))
        v=View(x["az"],x["el"],tuple(x["target"]),float(max(size[i],limits[i])),1167.,540.,x["lens"])
        xy,d=project(v,p)
        left,top=xy.min(0)
        right,bottom=xy.max(0)
        if top<40. or bottom>1040. or left<460. or right>1890.:raise ValueError((i,top,bottom,left,right))
        master.append(dict(view=v.__dict__,phase=x["phase"],bounds=[left,top,right,bottom]))
    h=[z["view"]["height_mm"] for z in master]
    print("projection",len(h),np.round(h[::5],1),master[-1],flush=True)
    dump(DATA/"return.json",dict(inputs=sha(STAGE/"layout.json"),release=sha(service.CERT),script=sha(Path(__file__)),program=sha(DATA/"program.json"),frames=master))

if __name__=="__main__":plan()
