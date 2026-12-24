import json
import math
import sys
from pathlib import Path
import numpy as np
import FreeCAD as App
from candidate_mesh import read_module,WORK
from exact_contacts import exact
from rig_motion import motion_frames
from kinematics import STAND_HIP,KNEE_LIMITS,L1,L2
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]


def urdf_gap(k):
    tree=ET.parse(ROOT/"reference/repos/Open-Beni/assets/beni_base/urdf/beni.urdf")
    def nums(node,key):
        return np.fromstring(node.get(key),sep=" ")*1000
    thigh=tree.find(".//link[@name='L1_Link']/collision")
    shaft=next(j for j in tree.findall(".//link[@name='L2_Link']/collision") if j.find("geometry/cylinder") is not None)
    lo=nums(thigh.find("origin"),"xyz")
    radius=nums(thigh.find("geometry/box"),"size")/2.
    hinge=nums(tree.find(".//joint[@name='L2']/origin"),"xyz")
    origin=nums(shaft.find("origin"),"xyz")
    c,s=math.cos(k),math.sin(k)
    hub=hinge+np.array([[c,0,-s],[0,1.,0.],[s,0,c]])@origin
    cyl=shaft.find("geometry/cylinder")
    gaps=np.abs(hub-lo)-radius
    radial=float(np.linalg.norm(gaps[[0,2]].clip(0))-float(cyl.get("radius"))*1000)
    axial=float(gaps[1]-float(cyl.get("length"))*500)
    if radial<0. and axial<0.:
        return dict(interior=True,radial_gap_mm=radial,axial_gap_mm=axial)
    return dict(interior=False,radial_gap_mm=radial,axial_gap_mm=axial)


def pair_test(job,a,b,start,end,step):
    doc,md=read_module(job)
    name={p["id"]:p.get("motion","base") for p in md["parts"]}
    def move(key,frames):
        native=doc.getObject(key).Shape.copy()
        m=App.Matrix(*frames[name[key]].flatten().tolist())
        native.Placement=App.Placement(m).multiply(native.Placement)
        return native
    cache={}
    def probe(d):
        if d in cache:
            return cache[d]
        angle=math.radians(d)
        frames=motion_frames(STAND_HIP,angle)
        target,limit=move(a,frames),move(b,frames)
        gap=target.distToShape(limit)[0]
        overlap=exact(target,limit) if gap<1.e-5 else 0.
        row=dict(angle_deg=d,clearance_mm=gap,overlap_mm3=overlap)
        cache[d]=row
        print(d,round(gap,6),round(overlap,6),flush=True)
        return row
    previous=None
    same=[]
    for d in list(np.arange(start,end,step))+[end]:
        row=probe(float(d))
        if row["overlap_mm3"]>1.e-5:
            if previous is None:
                raise ValueError("Start pose collides")
            lo,hi=previous,d
            for i in range(10):
                m=.5*(lo+hi)
                if probe(float(m))["overlap_mm3"]>1.e-5:
                    hi=m
                else:
                    lo=m
            same=[float(lo),float(hi)]
            break
        previous=d
    probe(float(end))
    report=dict(hash=md["sha256"],parts=[a,b],rows=list(cache.values()),onset_deg=same,
        urdf_proxy_at_joint_cap=urdf_gap(KNEE_LIMITS[1]),urdf_proxy_at_40deg=urdf_gap(math.radians(40.)),
        scope="First bracket with more than 1e-5 cubic millimetre penetration for this pair in a knee sweep. No wheel, cable or tolerance clearance implied.")
    print("First bracket",same,report["urdf_proxy_at_joint_cap"],flush=True)
    dest=WORK/job/("gap_"+a+"_"+b+".json")
    dest.write_text(json.dumps(report,indent=1),encoding="utf8")
    App.closeDocument(doc.Name)


if __name__=="__main__":
    pair_test(sys.argv[1],sys.argv[2],sys.argv[3],*[float(v) for v in sys.argv[4:]])
