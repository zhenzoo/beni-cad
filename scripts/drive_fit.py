import argparse
import sys
import json
import pathlib
import time
import math
from itertools import combinations
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"
sys.path.insert(0,str(ROOT/"cad"))
if str(WORK/"deps") not in sys.path:
    sys.path.append(str(WORK/"deps"))
import manifold3d as mf
from rig_motion import motion_frames,cast
from kinematics import REST,SAG,STAND_HIP,STAND_KNEE


def installed(items,tire="standard"):
    if tire not in ("standard","offroad"):
        raise ValueError(tire)
    omit="Wheel_OffRoad_" if tire=="standard" else "Wheel_Standard_"
    return (q for q in items if not q[0]["id"].startswith(omit))


def read(name,stem="assembly"):
    path=WORK/name
    meta=json.loads((path/(stem+".json")).read_text(encoding="utf8"))
    package=np.load(path/(stem+".npz"))
    for item in meta["parts"]:
        q=item["prefix"]
        yield item,package[q+"v"],package[q+"i"],package.get(q+"b")


def manifold(x,i):
    points=np.ascontiguousarray(x,dtype=np.float64)
    indices=np.ascontiguousarray(i,dtype=np.uint64)
    mesh=mf.Mesh64(points,indices)
    shape=mf.Manifold(mesh)
    if shape.status()!=mf.Error.NoError:
        mesh.merge()
        shape=mf.Manifold(mesh)
    return shape


def overlap_test(obj,first,second,floor=.003,emit=True,same=False):
    names=set()
    pairs=0
    narrow=0
    failures=[]
    contacts=[]
    for a in first:
        for b in second:
            key=tuple(sorted([a,b]))
            if a==b or key in names:
                continue
            names.add(key)
            pairs+=1
            am,al,ah=obj[a]
            bm,bl,bh=obj[b]
            if (np.minimum(ah,bh)-np.maximum(al,bl)<1.e-4).any():
                continue
            if am is None or bm is None:
                failures.append([a,b])
                continue
            narrow+=1
            meet=am^bm
            if meet.status()!=mf.Error.NoError:
                failures.append([a,b])
                continue
            volume=abs(meet.volume())
            if volume>floor:
                item=(a,b,round(volume,6),[round(float(k),3) for k in meet.bounding_box()])
                if emit:
                    print(item,flush=True)
                contacts.append(item)
    return {"pairs":pairs,"boolean_pairs":narrow,"unknown":failures,"hits":contacts}


def bank(iterator,hip=STAND_HIP,knee=STAND_KNEE,sag=None):
    matrices={side:motion_frames(hip,knee,sag,0.,side) for side in (-1,1)}
    arr={}
    metrics={}
    for item,v,i,b in iterator:
        key=item["id"]
        side=-1 if key.endswith("_Right") else 1
        movement=item.get("motion","base")
        transformed=cast(matrices[side][movement],v)
        body=manifold(transformed,i)
        if body.status()!=mf.Error.NoError or body.volume()<=0:
            print("mesh failed",key,body.status(),flush=True)
            metrics[key]=None
            shape=None
        else:
            vol=body.volume()
            ref=item.get("volume_mm3")
            metrics[key]={"mesh_mm3":round(vol,6),"cad_mm3":ref,"relative":round(vol/ref-1,5) if ref else None}
            shape=body
        arr[key]=shape,transformed.min(axis=0),transformed.max(axis=0)
    return arr,metrics


def main():
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--support")
    p.add_argument("--floor",type=float,default=.003)
    p.add_argument("--cross-only",action="store_true")
    p.add_argument("--pair",nargs=2)
    p.add_argument("--tire",choices=("standard","offroad"),default="standard")
    args=p.parse_args()
    start=time.time()
    objs,stats=bank(installed(read(args.job),args.tire))
    ids=list(objs)
    data={"tire":args.tire,"volume":stats,"floor_mm3":args.floor,"job":args.job}
    if args.support:
        supports,m=bank(read(args.support,"support"))
        objs.update(supports)
        data["support"]=args.support
        data["volume"].update(m)
        print("Frame to drive",len(supports),"x",len(ids),flush=True)
        data["frame"]=overlap_test(objs,supports,ids,args.floor)
    if args.pair:
        data["pair"]=overlap_test(objs,[args.pair[0]],[args.pair[1]],args.floor)
    elif not args.cross_only:
        print("Drive internals",len(ids),flush=True)
        data["drive"]=overlap_test(objs,ids,ids,args.floor)
    for k in ["frame","drive","pair"]:
        if k in data:
            r=data[k]
            print(k,r["pairs"],r["boolean_pairs"],len(r["unknown"]),len(r["hits"]),flush=True)
    data["seconds"]=round(time.time()-start,2)
    print("Elapsed",data["seconds"],flush=True)
    out=WORK/args.job/("adjacent.json" if args.cross_only else "intersections.json")
    if args.tire=="offroad":
        out=out.with_stem(out.stem+"_offroad")
    out.write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding="utf8")


if __name__=="__main__":
    main()
