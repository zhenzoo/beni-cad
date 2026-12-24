from pathlib import Path
import math
import numpy as np
import sys
import json
import FreeCAD as App
import Part
from candidate_mesh import WORK,read_module,polygons
from shop import box,V,O,X,Y,Z,orient_xz
from kinematics import REST,PIN_Y,SEAT


def slice_rod(job):
    doc,data=read_module(job)
    cache={}
    volumes={}
    cut=box(SEAT+.21,-.32,-9.0,49.5,8.99,9.)
    cut=orient_xz(cut,REST.proximal,REST.angle)
    cut.translate(V(0.,PIN_Y,0))
    for name in ("Knee_Spring_Suspension_Left","Knee_Guide_Collar_Left","Knee_Guide_Seal_Left","Hip_Drive_Shaft_Left"):
        tool=box(30.,-1.,-19.,61.,24.97,22.) if name.startswith("Hip_Drive_Shaft") else cut
        body=doc.getObject(name).Shape.copy()
        closed=body.cut(tool)
        lifted=body.common(tool)
        q=[body.Volume,closed.Volume,lifted.Volume]
        print(name,q,flush=True)
        if not all(s.isValid() for s in [closed,lifted]) or abs(q[0]-q[1]-q[2])>.001 or min(q)<=0:
            raise RuntimeError(name)
        for key,shape in [("inside",closed),("screen",lifted)]:
            v,i,b=polygons(shape,name,True)
            cache[name+key+"v"]=v
            cache[name+key+"i"]=i
        volumes[name]=q
    np.savez(WORK/job/"section.npz",**cache)
    (WORK/job/"section.json").write_text(json.dumps({"sha256":data["sha256"],"volume_mm3":volumes},indent=1),encoding="utf8")


if __name__=="__main__":
    slice_rod(sys.argv[1])
