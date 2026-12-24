import argparse
import math
import sys
import time
import numpy as np
import json
from itertools import combinations
from drive_fit import WORK,read,manifold,installed
from kinematics import KNEE_LIMITS,STAND_HIP,SAG,STAND_KNEE,THROW,closure,REST
from rig_motion import motion_frames,cast,carrier_offset


def sweep(job,series=11,side=1,stop=KNEE_LIMITS[1],tire='standard'):
    parts={}
    suffix="_Left" if side>0 else "_Right"
    for row,v,i,breaks in installed(read(job),tire):
        if not row["id"].endswith(suffix):
            continue
        key=row["id"].removesuffix(suffix)
        tag=row.get("motion","base")
        if key.startswith(("Knee_Coaxial","Knee_Stator","Knee_Motor","Knee_Rotor","Knee_Pilot","Knee_Aft")):
            continue
        if not key.startswith(("Knee_","Hip_Flange","Hip_Pulley_Shear","Thigh_","Shin_","Hub_","Wheel_")):
            continue
        shape=manifold(v,i)
        if shape.status().name!="NoError" or shape.volume()<=0:
            raise ValueError(key)
        parts[key]=tag,shape,v,i
    if not KNEE_LIMITS[0]<stop<=KNEE_LIMITS[1] or series<2:
        raise ValueError((stop,series))
    cases=[(k,closure(k).compression) for k in list(np.linspace(KNEE_LIMITS[0],stop,series))+[STAND_KNEE,-.06375747278632336,-.3727272962550831] if k<=stop]
    tested=0
    pairs=0
    results={}
    for knee,travel in cases:
        frames=motion_frames(STAND_HIP,knee,travel,side=side)
        state=closure(knee,travel)
        dynamic={}
        for key,(tag,body,v,i) in parts.items():
            if tag=="coil":
                body=manifold(v+carrier_offset(v,state),i)
                if body.status().name!="NoError":
                    raise ValueError((key,knee,travel))
            q=body.transform(frames[tag][:3].copy())
            bounds=np.array(q.bounding_box())
            dynamic[key]=tag,q,bounds[:3],bounds[3:]
        for (a,(ta,sa,la,ha)),(b,(tb,sb,lb,hb)) in combinations(dynamic.items(),2):
            if ta==tb or {ta,tb}<={"rocker","shin"}:
                continue
            if ta in ("knee_balls",) or tb in ("knee_balls",):
                continue
            pairs+=1
            if np.min(np.minimum(ha,hb)-np.maximum(la,lb))<.0001:
                continue
            tested+=1
            inter=sa^sb
            if inter.status().name!="NoError":
                raise RuntimeError((a,b,knee,travel))
            q=abs(inter.volume())
            if q<1e-5:
                continue
            key=a+"/"+b
            if key not in results or results[key][0]<q:
                results[key]=[round(q,6),float(knee),travel]
    return dict(tested=tested,pairs=pairs,side=side,poses=len(cases),parts=len(parts),knee_rad=[KNEE_LIMITS[0],stop],peak_mesh_overlap=results)


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("job")
    args.add_argument("--count",type=int,default=9)
    args.add_argument("--both",action="store_true")
    args.add_argument("--limit",type=float)
    args.add_argument("--label",choices=["operating","bench","endstop","release"])
    args.add_argument("--tire",choices=["standard","offroad"],default="standard")
    args=args.parse_args()
    if args.limit is not None and args.label is None:
        raise ValueError("Retain unrestricted sweep separately")
    begin=time.time()
    out=[]
    for side in ([1,-1] if args.both else [1]):
        q=sweep(args.job,args.count,side,KNEE_LIMITS[1] if args.limit is None else math.radians(args.limit),args.tire)
        q['tire']=args.tire
        q["elapsed"]=time.time()-begin
        print(q,flush=True)
        out.append(q)
    name="sweep"+("_"+args.label if args.label else "")+("_offroad" if args.tire=="offroad" else "")+".json"
    (WORK/args.job/name).write_text(json.dumps(out,indent=1),encoding="utf8")
