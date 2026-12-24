from build_module import WORK,check_loaded,App,Part
from candidate_mesh import read_module
from torso_reference import shift
from datum_board import *
import json,sys
from shop import V,Y,O
import math


def closer(doc,name):
    o=doc.getObject(name)
    q=o.Shape.copy()
    q.Placement=o.getGlobalPlacement()
    return q


def separation(a,b):
    if not a.BoundBox.intersect(b.BoundBox):
        return 0.
    return a.common(b).Volume


def run(folder):
    pack,r=read_module("pack09")
    flex,q=read_module("flex02")
    print("Both inputs opened",flush=True)
    old=[closer(pack,name) for name in ["Battery_Bay_Housing","Battery_Pack_Nose","PDB_Blade_Housing","Battery_9Pin_Blade_Contacts"]]
    v=V(*shift())
    new=[s.copy() for s in old]
    for s in new:s.translate(v)
    pcb=rear_laminate()
    if not pcb.isValid():raise ValueError("PCB profile")
    board=pcb.copy()
    d=V(-29.83-PDB_X,0,0)
    board.translate(d)
    drop=pcb.copy()
    drop.translate(V(9.86,0,0))
    body=Part.makeCompound([closer(flex,k+"_"+s) for s in ("Left","Right") for k in ("Hip_Timing_Belt","Hip_Crown","Hip_Journal","Hip_Driven_Pulley")])
    fits=dict(dock_before=separation(board,old[0]),inside_before=separation(board,old[1]),
        move_board_only=separation(drop,body),new_bay=separation(pcb,new[0]),
        new_power=separation(pcb,new[2]),new_drive=separation(pcb,body),
        bay_drive=separation(new[0],body))
    distances=dict(shaft_x=body.BoundBox.XMin-PDB_X,dock_x=PDB_BACK-new[0].BoundBox.XMax,
        contact_x=PDB_BACK-new[-1].BoundBox.XMax,blade_order=[s.CenterOfMass.y for s in new[-1].Solids])
    errors=[min(math.hypot(s.CenterOfMass.y-y,s.CenterOfMass.z-z) for s in new[-1].Solids) for y,z in PDB_PIN_YZ]
    print(fits,distances,errors,flush=True)
    if max(fits["new_bay"],fits["new_power"],fits["new_drive"],fits["bay_drive"])>1.e-6:raise ValueError("New conflict")
    if fits["move_board_only"]<=0 or fits["dock_before"]<=0:raise ValueError("Did not detect incorrect mount")
    if len(set(round(s.CenterOfMass.y,4) for s in new[-1].Solids))!=9 or max(errors)>.05:raise ValueError("distorted pin map")
    t=WORK/folder
    t.mkdir(exist_ok=True,parents=True)
    (t/"bay_pose.json").write_text(json.dumps(dict(x_PDB=PDB_X,yz=PDB_PIN_YZ,delta=tuple(v),
        inputs=[r["sha256"],q["sha256"]],trial_at_previous_x_using_new_outline=True,
        volumes_mm3=fits,axial_spans_mm=distances,pin_errors_mm=errors),indent=2),"utf-8")
    App.closeDocument(pack.Name)
    App.closeDocument(flex.Name)


if __name__=="__main__":run(sys.argv[1])
