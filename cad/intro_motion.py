from pathlib import Path
import sys
import numpy as np
from functools import lru_cache
from dataclasses import replace

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from shot_design import View,ease,ramp,mix
from assembly_sources import AS_BUILT,WORK,get,sha
import pack_sequence as pack

RATE=24
PACK=72
BASE=WORK/"pack09"
FULL=AS_BUILT/"studio02"
POINTS=["Battery_Pack_Housing","Battery_Pack_Nose","Battery_QuickRelease_Latch","Battery_QuickRelease_Latch_Right",
        "Battery_SOC_LED_Bars","Battery_Power_Button","Battery_9Pin_Blade_Contacts","Battery_Bay_Housing"]

@lru_cache(None)
def alignment():
    model=get(FULL/"catalog.json")
    pose=model["pose"]
    dims=get(AS_BUILT/"studio04/local_bounds.json")["bounds"]
    nominal=get(BASE/"assembly.json")["parts"]
    indices={p["id"]:i for i,p in enumerate(nominal)}
    fitted={}
    with np.load(BASE/"assembly.npz") as arrays:
        for k in POINTS:
            pos=np.asarray(pose["global_mm"][pose["pegs"][k]])
            if not np.allclose(pos[:3,:3],np.eye(3)):raise ValueError((k,"rotation"))
            v=arrays["m"+str(indices[k])+"v"].astype(float)
            bounds=np.asarray(dims[k])+pos[:3,3]
            fitted[k]=bounds-np.array([v.min(0),v.max(0)])-(0.,0.,pack.FLOOR)
    delta=np.median(np.vstack(list(fitted.values())),axis=0)
    errors={k:float(np.max(abs(d-delta))) for k,d in fitted.items()}
    if max(errors.values())>.025:raise ValueError(errors)
    return tuple(float(x) for x in delta),errors

def shift(view,vector):
    return replace(view,target=tuple(float(a+b) for a,b in zip(view.target,vector)))

def battery(i,isolated):
    if not 0<=i<=PACK:raise IndexError(i)
    delta,errors=alignment()
    start=View(192.,9.,(0.,0.,114.),247.,1234.,508.,49.)
    finish=shift(pack.frame_at(0.).view,delta)
    progress=ease(i,12.,PACK)
    camera=start.blend(finish,progress)
    camera=replace(camera,az=mix(start.az,finish.az,.58*ramp(i,-3.,PACK)+.42*progress))
    opacity=.40*(1.-ease(i,21.,51.))
    floor=-delta[2]*(1.-ease(i,31.,68.))
    if isolated:camera=shift(camera,-np.asarray(delta))
    return dict(view=camera.__dict__,world_delta=delta,max_fit_mm=max(errors.values()),opacity=opacity,floor_mm=floor)

def projection():
    delta,fit=alignment()
    points=np.array([[-81.5,-26.,.5],[-81.5,26.,75.],[-79.2,-16.47,54.74],[-74.65,-31.41,37.9],[-45.,29.,33.76]])
    result=[]
    for i in range(PACK+1):
        a,b=(View(**battery(i,q)["view"]) for q in (False,True))
        result.extend(np.max(np.abs(np.subtract(a.project(v+delta),b.project(v)))) for v in points)
    end=View(**battery(PACK,True)["view"])
    first=pack.frame_at(0.).view
    error=max(np.max(np.abs(np.subtract(first.project(v),end.project(v)))) for v in points)
    if error>1.e-4 or max(result)>1.e-4:raise ValueError("alignment")
    print("residual mm",fit,"world",delta,"pixel",max(result),"edit",error)

if __name__=="__main__":projection()
