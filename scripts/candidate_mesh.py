import sys
import os
from pathlib import Path
import json
import argparse
import math
import time
import numpy as np
import FreeCAD as App
import Part
import MeshPart

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"
sys.path[:0]=[str(ROOT/"cad")]
from kinematics import DRIVE,REST
from rig_motion import motion_frames
from shop import X,Y,Z,O,V


def polygons(shape,name,fine=False):
    tooth=name.startswith("Hip_Timing_Belt_Teeth")
    bodies=shape.Solids if tooth else [shape]
    detail=name.startswith(("Hip_Pinion","Hip_Driven","Hip_Timing"))
    delicate=any(s in name for s in ["Winding","Copper","Magnet","Spring","_Balls","Race","Shields","Retainer","Cage","Laminations","Fastener","Clip"])
    angle=(.39 if delicate else .27) * (.72 if fine else 1.)
    dist=(.024 if delicate else .036) * (.5 if fine else 1.)
    if detail:
        dist=.009 if fine else .017
        angle=.18 if fine else .25
    if name.startswith(("Knee_Spool_", "Knee_Terminal_", "Knee_Transfer_")):
        dist,angle=.00024,.021
    if name.startswith(("Head_Cowl","Head_Fin","Head_Diffuser","Head_Eye","Head_MicroSD","Head_Barrel","Head_Optic","Head_Seal","Head_Yaw","Head_Crown")):
        dist,angle=.006,.094
    if name.startswith(("Battery_Pack_Housing","Battery_Pack_Nose","Battery_QuickRelease_Latch")):
        dist,angle=.006,.108
    verts,indices,breaks=[],[],[0]
    for body in bodies:
        m=MeshPart.meshFromShape(Shape=body.cleaned(),LinearDeflection=dist,AngularDeflection=angle,Relative=False)
        v,i=m.Topology
        if not len(v) or not len(i):
            raise RuntimeError(name)
        verts.append(np.array([tuple(p) for p in v],np.float32))
        indices.append(np.array(i,np.int32)+breaks[-1])
        breaks.append(breaks[-1]+len(v))
    return np.vstack(verts),np.vstack(indices),np.array(breaks,np.int32) if tooth else None


def save_mesh(doc,rows,path,fine=False):
    banks={}
    for n,rec in enumerate(rows):
        key=rec["id"]
        shape=doc.getObject(key).Shape
        prefix=f"m{n}"
        rec["prefix"]=prefix
        v,i,b=polygons(shape,key,fine)
        rec["polygons"]=int(len(i))
        banks[prefix+"v"]=v
        banks[prefix+"i"]=i
        if b is not None:
            banks[prefix+"b"]=b
        if n%15==0:
            print(key,len(v),len(i),flush=True)
    np.savez(str(path),**banks)


def read_module(name):
    import hashlib
    root=WORK/name
    j=json.loads((root/"assembly.json").read_text(encoding="utf8"))
    src=root/"assembly.FCStd"
    if hashlib.sha256(src.read_bytes()).hexdigest()!=j["sha256"]:
        raise RuntimeError(f"Stale source {name}")
    doc=App.openDocument(str(src))
    return doc,j


def main():
    p=argparse.ArgumentParser()
    p.add_argument("name")
    p.add_argument("--fine",action="store_true")
    p.add_argument("--frame",action="store_true")
    args=p.parse_args()
    t=time.time()
    doc,j=read_module(args.name)
    rows=j["parts"]
    if args.frame:
        j["parts"]=rows=[r for r in rows if r["id"]!="Central_Hip_Motor_Bracket" and r.get("motion") is None]
    stem=WORK/args.name/("support" if args.frame else "assembly")
    save_mesh(doc,rows,stem.with_suffix(".npz"),args.fine)
    print("Mesh",len(rows),sum(r["polygons"] for r in rows),round(time.time()-t,1),flush=True)
    stem.with_suffix(".json").write_text(json.dumps(j,ensure_ascii=False,indent=1),encoding="utf8")
    App.closeDocument(doc.Name)


if __name__=="__main__":
    main()
