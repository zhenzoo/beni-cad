from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
import assembly_service as rev
from mathutils.bvhtree import BVHTree
from functools import lru_cache
import numpy as np
import assembly_continuous as r
from assembly_continuous import m
from assembly_sources import WORK
refs=m.rack()[1]
parts=m.rack()[0]
rules=r.hardware()
@lru_cache(None)
def data(k):
 row=parts[k]
 with np.load(WORK/row["document"]/"assembly.npz") as src:
  p=row["prefix"]
  return src[p+"v"].astype("f8"),src[p+"i"].tolist()

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

@lru_cache(None)
def solid(k):
    v,t=data(k)
    p=refs[k]
    v=v@p[:3,:3].T+p[:3,3]
    return v,t,v.min(0),v.max(0)

def surface(k,d):
    v,t,*_=solid(k)
    return BVHTree.FromPolygons((v+d).tolist(),t,all_triangles=True)

@lru_cache(None)
def static(k):return surface(k,np.zeros(3))

def check(side):
    base=["Hip_"+k+"_"+side for k in ("Timing_Belt","Timing_Belt_Teeth","Driven_Pulley","Pinion","Crown")]
    stops=["Front_Torso_Shell","Rear_Service_Cover","Main_Structural_Frame","Panel_Backing_Strip"]+["Hip_"+k+"_"+side for k in ("Bearing_Clamp","Entry_Wiper","Dust_Cowl")]
    ids=rev.tracks()
    poses={i:r.profile(i)["q"] for i in sorted(rev.affected())}
    count=0
    for k in base:
        if ids[k].steps or ids[k].fastener or ids[k].shape or ids[k].moving:raise ValueError(("moving",k))
        if any(np.linalg.norm(rev.moved(k,q)-refs[k])>1.e-6 for q in poses.values()):raise ValueError(("drift",k))
    cache=set()
    for j in stops:
        v,t,lo,hi=solid(j)
        if ids[j].fastener or ids[j].shape or ids[j].moving:raise ValueError(("rigid",j))
        for i,q in poses.items():
            d=rev.moved(j,q)@np.linalg.inv(refs[j])
            if np.linalg.norm(d[:3,:3]-np.eye(3))>1.e-7:raise ValueError(("rotation",j))
            d=d[:3,3]
            key=(j,tuple(d))
            if key in cache:continue
            cache.add(key)
            shell=None
            for k in base:
                a,b=solid(k)[2:]
                if np.any(hi+d<a-1.e-6) or np.any(lo+d>b+1.e-6):continue
                if shell is None:shell=surface(j,d)
                hit=static(k).overlap(shell)
                count+=1
                if hit:raise ValueError(("crossing",i,j,k,len(hit)))
    fail={}
    for k,stop,spans in ((base[0],stops[0],((246,251),(563,565))),(base[0],stops[4],((244,251),(563,566))),(base[2],stops[4],((243,251),(563,566)))):
        clash=[]
        for i in list(range(240,254))+list(range(561,569)):
            q=poses[i]
            delta=r.events.shift(rules[k],q)-r.events.shift(rules[stop],q)
            if np.any(delta):
                got=surface(k,delta).overlap(static(stop))
                if got:clash.append(i)
        if clash!=[n for a,b in spans for n in range(a,b+1)]:raise ValueError(("missed negative",k,stop,clash))
        fail[k+"/"+stop]=clash
    return dict(inside=base,outside=stops,pair_frames=len(base)*len(stops)*len(poses),trees=count,translations=len(cache),old_intersections=fail)

def run():
    report={s:check(s) for s in ("Left","Right")}
    files=[Path(__file__),Path(rev.__file__),Path(r.__file__),r.STAGE/"layout.json",r.PROOF]
    paths={str(p.relative_to(ROOT)).replace(chr(92),"/"):digest(p) for p in files}
    payload=dict(sources=paths,frames=sorted(rev.affected()),sides=report)
    rev.CERT.parent.mkdir(exist_ok=True,parents=True)
    rev.CERT.write_text(json.dumps(payload,indent=2,allow_nan=False),"utf-8")
    print([(s,c["pair_frames"],c["trees"],c["translations"]) for s,c in report.items()])
    print(digest(rev.CERT))

if __name__=="__main__":run()
