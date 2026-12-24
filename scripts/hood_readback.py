import sys
import json
import hashlib
import math
import numpy as np
import FreeCAD as App
import Part
from candidate_mesh import read_module,WORK,ROOT
from industrial import rounded_profile
from leg_shell import HOOD,SERVICE,DRAFT,START,FRONT,WALL
from shop import Y,Z,X,V


def junctions(wire):
    tangency=[]
    curves=[]
    edges=wire.OrderedEdges
    for e,f in zip(edges,edges[1:]+edges[:1]):
        a=e.tangentAt(e.LastParameter)
        b=f.tangentAt(f.FirstParameter)
        if e.valueAt(e.LastParameter).distanceToPoint(f.valueAt(f.FirstParameter))>.00005:
            raise ValueError("Broken profile")
        tangency.append(math.degrees(a.getAngle(b)))
        curves.append(abs(e.curvatureAt(e.LastParameter)-f.curvatureAt(f.FirstParameter)))
    return dict(closed=wire.isClosed(),vertices=len(edges),max_turn_deg=max(tangency),peak_curvature_step_per_mm=max(curves))


def bounds(s):
    b=s.optimalBoundingBox(False,False)
    return [b.XLength,b.YLength,b.ZLength]


def test(job):
    doc,meta=read_module(job)
    def part(name):
        return doc.getObject(name+"_Left").Shape
    skin=part("Thigh_Outer_Shell")
    lid=part("Thigh_Service_Hatch")
    all_parts=[p["id"] for p in meta["parts"] if p["id"].startswith(("Thigh_","Shin_"))]
    checks={}
    for n in all_parts:
        s=doc.getObject(n).Shape
        checks[n]=dict(valid=s.isValid(),closed_shells=all(m.isClosed() for m in s.Shells),solids=len(s.Solids))
    if not all(row["valid"] and row["closed_shells"] and row["solids"]>0 for row in checks.values()):
        raise ValueError(checks)
    spans=[]
    for y in (14.,19.,24.,29.):
        a=V(-38.,y,20.)
        b=V(-38.,y,36.)
        ln=Part.makeLine(a,b)
        q=skin.common(ln)
        points=sorted([v.Point.z for v in q.Vertexes])
        if len(points)!=2:
            raise RuntimeError((points,q.ShapeType))
        spans.append([y,*points,points[1]-points[0]])
    slope=abs(math.degrees(math.atan(np.polyfit(np.array(spans)[:,0],np.array(spans)[:,2],1)[0])))
    if abs(slope-DRAFT)>.02 or any(abs(x[-1]-WALL)>.01 for x in spans):
        raise RuntimeError(("Draft",slope,spans))
    profiles=[junctions(rounded_profile(HOOD,START)),junctions(rounded_profile(SERVICE,FRONT))]
    if max(p["max_turn_deg"] for p in profiles)>.001 or not all(p["closed"] for p in profiles):
        raise ValueError(profiles)
    old=json.loads((WORK/"pre_leg"/"assembly.json").read_text("utf8"))
    key=next(p for p in old["parts"] if p["id"]=="Thigh_Outer_Shell_Left")
    source=np.load(WORK/"pre_leg"/"assembly.npz")
    oldbounds=np.ptp(source[key["prefix"]+"v"],axis=0)
    report={"assembly":meta["sha256"],"prior":old["sha256"],"thigh_bounds_mm":bounds(skin),"original_thigh_bounds_mm":oldbounds.tolist(),
            "thigh_and_hatch_g1":profiles,"profiles_scope":"Tangent continuity of the two base paths. Curvature changes at line to arc transitions.",
            "native_solids":checks,"outer_wall_yz_mm":spans,"draft_at_x_minus38_deg":slope,
            "lid_plane_error_mm":abs(skin.BoundBox.YMax-lid.BoundBox.YMax)}
    print({k:v for k,v in report.items() if k!="native_solids"},flush=True)
    (WORK/job/"outer_skin.json").write_text(json.dumps(report,indent=1),encoding="utf8")


if __name__=="__main__":
    test(sys.argv[1])
