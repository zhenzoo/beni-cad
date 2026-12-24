import sys
import os
from pathlib import Path
import json
import math
from collections import defaultdict
import numpy as np
import FreeCAD as App
import Part
from candidate_mesh import WORK,read_module
from kinematics import REST,STAND_HIP,STAND_KNEE,SAG,SEAT,PIN_Y,L1,THROW,DRIVE
from rig_motion import motion_frames,cast,xyz

PINS={
    "Knee_Drive_Crank":1.522,
    "Knee_Crank_Pin":1.994,
    "Knee_Control_Pin":1.994,
    "Knee_Spring_Pin":1.994,
    "Knee_Link_Input_Bush":2.008,
    "Knee_Link_Output_Bush":2.008,
    "Thigh_Carrier":1.519,
    "Knee_Big_End_Bush":2.008,
    "Knee_Spring_Suspension":2.514,
    "Knee_Slider":2.514,
    "Knee_Small_End_Bush":2.008,
    "Knee_Rocker_Pin":1.994,
    "Knee_Rocker":1.513,
    "Knee_Drive_Link":2.514,
    "Knee_Hinge_Shaft":3.996,
    "Knee_Bearing_Races":8.,
    "Knee_Inner_Race":4.,
    "Knee_Hollow_Spindle":2.44,
    "Hip_Main_Bearing":26.,
    "Hip_Drive_Shaft":2.496
}


def cylinders(obj):
    for f in obj.Shape.Faces:
        surface=f.Surface
        if isinstance(surface,Part.Cylinder):
            yield surface,f


def bore(obj,r,axis=2,which=0):
    matches=[(s,f) for s,f in cylinders(obj) if abs(s.Radius-r)<1.e-5 and abs(s.Axis.y)>.99999]
    if which:
        matches=[(s,f) for s,f in matches if (tuple(s.Center)[axis]+(L1*.5 if axis==0 else 0.))*which>0.]
    if not matches:
        raise ValueError(("Missing alternate eye",obj.Name,r,which))
    if not matches:
        raise ValueError(("Missing cylinder",obj.Name,r,sorted(set(round(s.Radius,4) for s,f in cylinders(obj)))))
    best=max(matches,key=lambda pair:pair[1].Area)
    bb=best[1].optimalBoundingBox(False,False)
    return {"motion":obj.KinematicGroup,"x":best[0].Center.x,"z":best[0].Center.z,
            "y":[bb.YMin,bb.YMax],"radius":best[0].Radius,"matches":len(matches)}


def s_pos(v):
    return (v.x-REST.proximal[0])*math.cos(REST.angle)+(v.z-REST.proximal[1])*math.sin(REST.angle)


def section(obj,r):
    edges=[]
    for c,f in cylinders(obj):
        if abs(c.Radius-r)<1.e-5 and abs(c.Axis.y)<1.e-7:
            edges.extend(s_pos(p.Point) for p in f.Vertexes)
    if not edges:
        raise ValueError(("Missing longitudinal section",obj.Name,r))
    return [min(edges),max(edges)]


def inspect_side(doc,side):
    f=lambda n:doc.getObject(n+"_"+side)
    motors={k:bore(f(k),radius) for k,radius in PINS.items() if k not in ("Knee_Rocker","Knee_Drive_Link")}
    for label,axis in (("Knee_Rocker",2),("Knee_Drive_Link",0)):
        for s in (-1,1):
            motors[label+("_A" if s>0 else "_B")]=bore(f(label),PINS[label],axis,s)
    a,b=section(f("Knee_Spring_Suspension"),5.38)
    c,d=section(f("Knee_Guide_Collar"),4.531)
    p,q=section(f("Knee_Slider"),5.31)
    cap=section(f("Knee_Slider"),4.475)
    return_cup=section(f("Knee_Slider"),3.82)
    faces=[]
    for face in f("Knee_Slider").Shape.Faces:
        if not isinstance(face.Surface,Part.Plane):
            continue
        u=[s_pos(v.Point) for v in face.Vertexes]
        if not u or max(u)-min(u)>1.e-6:
            continue
        faces.append(min(u))
    piston_top=max(v for v in faces if v<=p+1.e-5 and v>p-.60)
    piston_back=min(v for v in faces if v>=q-1.e-5)
    shoulder=min(v for v in faces if v>=cap[1]-1.e-4)
    clips=sorted([[s.optimalBoundingBox(False,False).YMin,s.optimalBoundingBox(False,False).YMax]
                  for s in f("Knee_Shaft_Clips").Shape.Solids])
    grooves=[]
    for journal,face in cylinders(f("Knee_Hollow_Spindle")):
        if abs(journal.Radius-3.315)<1.e-6:
            bbox=face.optimalBoundingBox(False,False)
            grooves.append([bbox.YMin,bbox.YMax])
    stops={"seat":a,"end":d,"compression":shoulder-d+SAG,"return":c-piston_back,
           "stroke":c-piston_back+shoulder-d,"coil_length":return_cup[1]-a,
           "piston_face":piston_top,"spring_face":return_cup[1],"piston_back":piston_back,"guide":c,
           "shaft_end":cap[1],"shoulder":shoulder}
    return {"bores":motors,"axial":stops,"clips":clips,"grooves":sorted(grooves)}


def run(job):
    doc,data=read_module(job)
    out={"sha256":data["sha256"],"sides":{}}
    for side in ("Left","Right"):
        if doc.getObject("Knee_Rocker_"+side) is not None:
            r=inspect_side(doc,side)
            print(side,r["axial"],r["clips"],r["grooves"],flush=True)
            out["sides"][side]=r
    if not out["sides"]:
        raise RuntimeError("No transmission in project")
    (WORK/job/"pins.json").write_text(json.dumps(out,indent=1),encoding="utf8")


if __name__=="__main__":
    run(sys.argv[1])
