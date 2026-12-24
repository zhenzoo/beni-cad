import math
import argparse
import sys
import time
import json
import numpy as np
import FreeCAD as App
import Part
from exact_contacts import world,read_module,WORK,exact
from datum_board import PDB_MOUNTS,REAR_REFERENCE,PDB_T,PDB_X,PDB_CONTOUR,yz,SCALE,rear_laminate
from mod_electronics import stereo_carrier
from dfm_lib import make_gusseted_boss
from params import HIP_MOTOR_X,HIP_MOTOR_Z
from shop import V,X,Y,O,Z
from kinematics import DRIVE
from timing_drive import BACK


def test(job):
    t=time.time()
    report={"scale_px_mm":SCALE,"assumption":"Pitch 2 mm, subject to image foreshortening","source":REAR_REFERENCE,
            "mounts_mm":PDB_MOUNTS,"perimeter_mm":PDB_CONTOUR}
    doc,data=read_module(job)
    obj,error=world(doc,data["parts"])
    report.update(sha256=data["sha256"],placement=error)
    board=rear_laminate()
    stereo=stereo_carrier()
    if any(not s.isValid() or len(s.Solids)!=1 for s in (board,stereo)):
        raise ValueError("Disconnected interface")
    fixture=[]
    for y,z in PDB_MOUNTS:
        support=make_gusseted_boss((-24.0,y,z),(-1,0,0),6.2,-24.-PDB_X,gusset_reach=2.5,
                                   gusset_h_ratio=.85,gusset_t=1.2,n_gussets=3)
        support=support.cut(Part.makeCylinder(1.5,4.,V(PDB_X,y,z),X))
        fixture.append(support)
    rear=Part.makeCompound(fixture)
    report["board_mm3"]=board.Volume
    report["interfaces"]={}
    for key,part in [("rear",board),("posts",rear),("stereo",stereo)]:
        results={}
        for name,other in obj.items():
            if not part.BoundBox.intersect(other.BoundBox):
                continue
            overlap=exact(part,other)
            results[name]=overlap
            if overlap>1.e-6:
                print(key,name,overlap,flush=True)
        report["interfaces"][key]=results
        print(key,len(results),"exact intersect checks",flush=True)
    pins=[(face.Surface.Center.y,face.Surface.Center.z) for face in board.Faces
          if isinstance(face.Surface,Part.Cylinder) and abs(face.Surface.Radius-1.20)<1e-6]
    report["holes"]=pins
    report["max_radial_error"]=max(min(math.dist(q,u) for u in pins) for q in PDB_MOUNTS)
    report["tooth_clearance"]=abs(board.optimalBoundingBox(False,False).XMax)-DRIVE.large-BACK
    report["shift_margin"]={}
    for shift in (-.60,0.,.60):
        cradle=obj["Central_Hip_Motor_Bracket"].copy()
        cradle.translate(V(shift,0.,0.))
        report["shift_margin"][str(shift)]=cradle.distToShape(stereo)[0]
    report["wall_s"]=time.time()-t
    print(len(pins),report["max_radial_error"],report["tooth_clearance"],report["shift_margin"],flush=True)
    (WORK/job/"datum.json").write_text(json.dumps(report,indent=1),encoding="utf8")
    assert all(v<1.e-5 for q in report["interfaces"].values() for v in q.values())
    assert report["max_radial_error"]<1.e-5 and len(pins)==3 and min(report["shift_margin"].values())>.25


if __name__=="__main__":
    test(sys.argv[1])
