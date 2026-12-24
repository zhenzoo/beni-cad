import argparse
import hashlib
import json
import sys
from pathlib import Path
import time
from itertools import combinations
from candidate_mesh import read_module,WORK,App,V
from build_module import check_loaded
from pack_shell import *


def bbound(s):
    b=s.optimalBoundingBox(False,False)
    return (b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax)


def overlap(a,b):
    return min(min(a[k+3],b[k+3])-max(a[k],b[k]) for k in range(3))


def shift(src,x=0.,y=0.,z=0.):
    obj=src.copy()
    obj.translate(V(x,y,z))
    return obj


def intrusion(a,b):
    cut=a.common(b)
    if not cut.isValid():raise ValueError("OCC common invalid")
    n=len(cut.Solids)
    return (abs(cut.Volume),bbound(cut)) if n else (0.,None)


def sweep(doc,meta,mode):
    bodies={}
    bounds={}
    record={}
    first={}
    for p in meta["parts"]:
        label=p["id"]
        obj=doc.getObject(label).Shape
        bodies[label]=obj
        record[label]=p
        bounds[label]=bbound(obj)
        first[label]=p["motion"]
    seen=[]
    findings=[]
    count=0
    start=time.time()
    def cover(k):return first[k] in {"bay","tab_Left","tab_Right","return_Left","return_Right","button"} or k.startswith(("Battery_Pack_","Battery_Data_Plate","Conn_Battery_9Pin","Battery_9Pin_Female","Battery_Key_Diaphragm","Battery_Indicator_Mask","Battery_SOC_LED_Bars"))
    for a,b in combinations(bodies,2):
        if mode=="outer" and not (cover(a) and cover(b)):continue
        if mode=="inside" and cover(a) and cover(b):continue
        if mode in {"circuit","contact"} and not (a.startswith("BMS_") or b.startswith("BMS_")):continue
        if mode=="contact" and a.startswith("BMS_") and b.startswith("BMS_"):continue
        if mode=="inside" and (a.startswith("BMS_") or b.startswith("BMS_")):continue
        if overlap(bounds[a],bounds[b])<1.e-5:continue
        count+=1
        if count%50==0:print("Checked",count,a,b,round(time.time()-start,2),flush=True)
        v,bb=intrusion(bodies[a],bodies[b])
        if v>1.e-5:
            findings.append((a,b,v,bb))
            print("HIT",a,b,round(v,6),bb,flush=True)
    print("Volumes",count,len(findings),round(time.time()-start,2),flush=True)
    main=[k for k in bodies if first[k]!="bay"]
    mass=sum(record[k]["mass_g"] for k in main)
    span=[max(bounds[k][i+3] for k in main)-min(bounds[k][i] for k in main) for i in range(3)]
    print("Pack",mass,span,flush=True)
    tests={}
    if mode in {"outer","all"}:
        housing=bodies["Battery_Bay_Housing"]
        tab=bodies["Battery_QuickRelease_Latch"]
        shroud=bodies["Conn_Battery_9Pin_Receptacle"]
        pins=bodies["Battery_9Pin_Blade_Contacts"]
        plug=bodies["PDB_Blade_Housing"]
        leaves=bodies["Battery_9Pin_Female_Contacts"]
        tests["locked_interference"]=intrusion(shift(tab,-.74),housing)[0]
        tests["half_pressed_interference"]=intrusion(shift(tab,-.74,-LATCH_TRAVEL/2),housing)[0]
        tests["pressed_interference"]=intrusion(shift(tab,-.74,-LATCH_TRAVEL),housing)[0]
        bad=bodies["Battery_Pack_Nose"].copy()
        bad.rotate(ORIGIN,X,180.)
        tests["wrong_key_interference"]=intrusion(shift(bad,-11.),housing)[0]
        tests["lateral_error_interference"]=intrusion(shift(bodies["Battery_Pack_Nose"],-.45,.46),housing)[0]
        tests["bad_plug_interference"]=intrusion(shift(pins,y=.98),shroud)[0]
        tests["blade_touch_mm"]=[a.distToShape(b)[0] for a,b in zip(sorted(leaves.Solids,key=lambda v:v.CenterOfMass.y),sorted(pins.Solids,key=lambda v:v.CenterOfMass.y))]
        tests["tolerance_cross_gap_mm"]=leaves.Solids[0].distToShape(sorted(pins.Solids,key=lambda v:v.CenterOfMass.y)[1])[0]
        for n in range(1,6):
            h=LATCH_TRAVEL*n/5
            grip=shift(tab,0,-h)
            for k in ("Battery_Pack_Nose","Battery_Pack_Housing","Battery_Bay_Housing"):
                v,bb=intrusion(grip,bodies[k])
                if v>.00001:findings.append(("press"+str(n),k,v,bb))
        for u in [0.,.18,.36,.86,2.1,4.,6.5,8.8,12.,16.,24.,39.,50.,55.]:
            stroke=LATCH_TRAVEL if u<12. else 0.
            trip=shift(tab,-u,-stroke)
            for k,obj,other in [("tab",trip,housing),("nose",shift(bodies["Battery_Pack_Nose"],-u),housing),
                 ("plug",shift(shroud,-u),plug),("copper",shift(leaves,-u),pins),("shroud",shift(shroud,-u),pins)]:
                v,bb=intrusion(obj,other) if overlap(bbound(obj),bbound(other))>1.e-5 else (0.,None)
                if v>1.e-5:
                    print("Path",u,k,v,bb,flush=True)
                    findings.append(("extraction",u,k,v,bb))
            seen.append((u,stroke))
        print(tests,flush=True)
        if min(tests[k] for k in ["locked_interference","half_pressed_interference","wrong_key_interference","lateral_error_interference","bad_plug_interference"])<.0001:findings.append("undetected fault")
        if tests["pressed_interference"]>.00001 or len(tests["blade_touch_mm"])!=9 or max(tests["blade_touch_mm"])>.0001:findings.append("travel or contact")
    return dict(scope=mode,dimensions_mm=span,mass_g=mass,pairs=count,tests=tests,withdrawal_mm=seen,hits=findings,source=meta["sha256"])


def main():
    opts=argparse.ArgumentParser()
    opts.add_argument("job")
    opts.add_argument("--mode",choices=["outer","inside","circuit","contact","all"],default="outer")
    args=opts.parse_args()
    doc,meta=read_module(args.job)
    check_loaded(doc,meta["parts"])
    report=sweep(doc,meta,args.mode)
    (WORK/args.job/f"fit_{args.mode}.json").write_text(json.dumps(report,indent=1),encoding="utf8")
    App.closeDocument(doc.Name)
    print("Hits",len(report["hits"]),report["hits"][:9],flush=True)
    if report["hits"]:raise SystemExit(2)


if __name__=="__main__":
    main()
