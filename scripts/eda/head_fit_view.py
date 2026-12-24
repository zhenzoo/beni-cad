import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from coupon import require, write
from head_flex import manifold, split, continuity, verified_ends
from head_review import read


def trace(mesh,token,y):
    shape=manifold(mesh,token)
    edges=shape.rotate((-90.,0.,0.)).slice(-y).simplify(.0005).to_polygons()
    require(len(edges)>0,"empty section "+token)
    return [np.round(p,5).tolist() for p in edges]


def build(folder,surface):
    report=read(folder/"head-fit/fit.json")
    require(not report["ready_to_fabricate"] and not report["scope"]["measured"],"scope changed")
    with np.load(surface) as geo:
        for k,b in report["review_bounds"].items():
            v=geo[k+"_v"]
            require(np.max(np.abs(geo[k+"_bounds"]-b))<.00003,"source placement changed "+k)
            exact=geo[k+"_exact"] if k+"_exact" in geo else b
            require(np.max(np.abs(np.r_[v.min(axis=0),v.max(axis=0)]-exact))<.005,"CAD preview changed "+k)
        screw=report["drill"][0]["axis"][1]
        section={k:trace(geo,k,screw) for k in ("CPU_BareStep","ISP_BareStep","Head_Post1_M2","Head_Post1",
                                                 "Head_Post1_Foot","Head_Bed1_Upper")}
        y=report["pairs"][14]["ISP"]
        cut=(y[1]+y[4])/2
        port={k:trace(geo,k,cut) for k in ("PCB_ISP_JS_Case","PCB_ISP_JS_Cover","PCB_ISP_JX_Latch",
                                           "PCB_ISP_JX_Fingers","PCB_ISP_JX_Case","Study_Copper","Study_Core","Study_Seal")}
        ends={}
        copper=split(manifold(geo,"Study_Copper"))
        for side,what in (("CPU","JI"),("ISP","JX")):
            tips=split(manifold(geo,f"PCB_{side}_{what}_Fingers"))
            ends[side]=continuity(copper,tips,list(range(len(tips))))
        verified_ends(ends,len(report["pairs"]))
    with np.load(folder/"work/feed.npz") as shape:
        for q in report["guide"]["feed_states"]:
            q["sections"]=[trace(shape,q["label"]+k,cut) for k in ("","_seal")]
    with np.load(folder/"work/native/native.npz") as old:
        port["before"]=[trace(old,"Head_Flex_Bridge"+k,cut) for k in ("","_Lanes","_Seal")]
    report.update(section=section,port=port,slice_y=cut)
    report["pairs"]=[{k:r[k] for k in ("index","net","JI","JX")} for r in report["pairs"]]
    for k in list(report["cards"]):
        q=report["cards"][k]
        del q["connectors"]
    report["record"]=sha256((folder/"head-fit/fit.json").read_bytes()).hexdigest()
    return report


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--run",type=Path,required=True)
    cli.add_argument("--mesh",type=Path,required=True)
    cli.add_argument("--out",type=Path,required=True)
    args=cli.parse_args()
    data=build(args.run,args.mesh)
    write(args.out,"window.beniFit="+json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False)+";")
