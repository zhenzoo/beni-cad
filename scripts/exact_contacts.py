import json
import sys
import time
import argparse
import math
from pathlib import Path
import numpy as np
import FreeCAD as App
import Part

from candidate_mesh import read_module,WORK,V
from rig_motion import motion_frames,cast
from kinematics import STAND_HIP,STAND_KNEE,SAG


def matrix_of(placement):
    return np.array(placement.toMatrix().A,dtype=float).reshape(4,4)


def world(doc,items):
    shapes={}
    maximum=0.
    poses={s:motion_frames(STAND_HIP,STAND_KNEE,SAG,side=s) for s in (-1,1)}
    for item in items:
        name=item["id"]
        obj=doc.getObject(name)
        body=obj.Shape.copy(False)
        global_pose=obj.getGlobalPlacement()
        if item.get("motion"):
            side=-1 if name.endswith("_Right") else 1
            expected=poses[side][item["motion"]]@matrix_of(obj.Placement)
            deviation=np.max(np.abs(expected-matrix_of(global_pose)))
            maximum=max(maximum,deviation)
            if deviation>1.e-6:
                raise ValueError((name,deviation,expected,matrix_of(global_pose)))
        body.Placement=global_pose
        shapes[name]=body
    return shapes,float(maximum)


def exact(a,b):
    result=a.common(b)
    if result.isNull():
        raise ValueError("Unresolved boolean")
    return sum(abs(s.Volume) for s in result.Solids)


def locate(context,meta):
    with open(context,encoding="utf8") as f:
        hits=json.load(f)
    faults=[p for branch in ["frame","drive","pair"] for p in hits.get(branch,{}).get("hits",[])]
    for branch in ["frame","drive","pair"]:
        if hits.get(branch,{}).get("unknown"):
            raise ValueError("Unresolved pairs "+branch)
    return faults


def run():
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--support")
    p.add_argument("--file",default="intersections")
    p.add_argument("--out",default="exact")
    p.add_argument("--prior")
    p.add_argument("--pairs",nargs="+")
    args=p.parse_args()
    curr=WORK/args.job
    out=curr/(args.out+".json")
    start=time.time()
    doc,md=read_module(args.job)
    shapes,err=world(doc,md["parts"])
    report={"job":args.job,"hash":md["sha256"],"placement_error":err,"actual":[],"unresolved":[]}
    if args.support:
        other,ref=read_module(args.support)
        supports,_=world(other,[r for r in ref["parts"] if "motion" not in r])
        shapes.update(supports)
        report.update(support_hash=ref["sha256"])
    rows=locate(curr/(args.file+".json"),md) if not args.pairs else [(a,b,None) for a,b in zip(args.pairs[::2],args.pairs[1::2])]
    if args.prior:
        rows+=locate(WORK/args.prior/"intersections.json",md)
    distinct={}
    for a,b,*values in rows:
        if a not in shapes or b not in shapes:
            report["unresolved"].append([a,b])
        else:
            distinct.setdefault((a,b),values[0])
    for (a,b),raw in distinct.items():
        begun=time.time()
        try:
            score=exact(shapes[a],shapes[b])
            report["actual"].append({"id":[a,b],"mesh_estimate_mm3":raw,"volume_mm3":score})
            print(a,b,f"{score:.7f}",round(time.time()-begun,1),flush=True)
        except Exception as e:
            print("Unresolved",a,b,repr(e),flush=True)
            report["unresolved"].append([a,b,repr(e)])
        out.write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding="utf8")
    failures=[v for v in report["actual"] if v["volume_mm3"]>1.e-5]
    report.update(seconds=round(time.time()-start,1),overlaps=failures)
    out.write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding="utf8")
    print(len(failures),"penetrations",len(report["unresolved"]),"unresolved",len(distinct),"pairs",report["seconds"],"s",flush=True)
    if failures or report["unresolved"]:
        sys.exit(1)


if __name__=="__main__":
    run()
