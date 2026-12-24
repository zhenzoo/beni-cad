import json
from pathlib import Path
import sys

import numpy as np
import FreeCAD as App
import Part
from archive_leg import DATA,ROOT,sha
from solve_leg import restore

sys.path.insert(0,str(ROOT/"cad"))
from pack_cells import CELLS,ORIGIN,V,Z,X
from pack_profile import LATCH_TRAVEL as S


def solve(dest):
    src=DATA/"series/battery-study.npz"
    raw=np.load(src)
    meta=json.loads(str(raw["meta"]))
    shapes={k[:-6]:restore(raw,k[:-6]) for k in raw.files if k.endswith("_solid")}
    report={"sha256":sha(src),"freecad":App.Version()[:3]}
    bits={}
    def keep(tag,obj):
        pts,faces=obj.tessellate(.015)
        assert len(faces)>0
        bits[tag+"_v"]=np.asarray([tuple(v) for v in pts],np.float32)
        bits[tag+"_i"]=np.asarray(faces,np.int32)
    def move(obj,x,y,z=0.):
        other=obj.copy()
        other.translate(V(x,y,z))
        return other
    def hit(first,second,tag=None):
        cut=first.common(second)
        assert cut.isValid()
        if not cut.Solids:
            return 0.
        if tag:
            keep(tag,cut)
        return abs(cut.Volume)
    tab=shapes["9_Battery_QuickRelease_Latch"]
    housing=shapes["9_Battery_Bay_Housing"]
    nose=shapes["9_Battery_Pack_Nose"]
    proof=meta["9"]["fit_outer"]
    r=[]
    for j,s in enumerate(np.linspace(0.,S,21)):
        v=hit(move(tab,-.74,-s),housing,"press"+str(j) if j in (0,10) else None)
        r.append([float(s),v])
    expected=[proof["tests"][name+"_interference"] for name in ("locked","half_pressed","pressed")]
    assert np.allclose(np.array(r)[::10,1],expected,atol=.00001)
    report["latch"]=r
    key=nose.copy()
    key.rotate(ORIGIN,X,180.)
    report["turned_mm3"]=hit(move(key,-11.,0.),housing,"inverted")
    assert abs(report["turned_mm3"]-proof["tests"]["wrong_key_interference"])<1.e-5
    blades=shapes["9_Battery_9Pin_Blade_Contacts"]
    leaves=shapes["9_Battery_9Pin_Female_Contacts"]
    def order(obj):
        return sorted(obj.Solids,key=lambda a:a.CenterOfMass.y)
    contact=[a.distToShape(b)[0] for a,b in zip(order(blades),order(leaves),strict=True)]
    assert len(contact)==9 and max(contact)<1.e-6
    report["terminal_mm"]=contact
    report["reversed_clearance_mm"]=move(key,-11.,0.).distToShape(blades)[0]
    flipped=leaves.copy()
    flipped.rotate(ORIGIN,X,180.)
    report["reverse_leaves_mm"]=move(flipped,-11.,0.).distToShape(blades)[0]
    report["misplug_mm3"]=hit(move(blades,0.,.98),shapes["9_Conn_Battery_9Pin_Receptacle"],"misplug")
    assert abs(report["misplug_mm3"]-proof["tests"]["bad_plug_interference"])<1.e-5
    print("lock, keying and blades",r[0],r[10],r[-1],report["turned_mm3"],report["misplug_mm3"],flush=True)
    import math
    probes=[]
    for i,(cx,cy,sign) in enumerate(CELLS):
        for j in range(4):
            theta=math.radians(45+90*j)
            v=ORIGIN+V(cx+5.46*math.cos(theta),cy+5.46*math.sin(theta),sign*31.22)
            probe=Part.makeCylinder(.38,2.43,v,Z*sign)
            keep("probe"+str(len(probes)),probe)
            probes.append(probe)
    report["tests"]={}
    for n in (6,9):
        failures=[]
        for m,probe in enumerate(probes):
            for item in ("Pack_Tap_B1","Pack_Tap_KT","Pack_Bridge_B1","Pack_Bridge_B2","Pack_Bridge_B3"):
                obj=shapes[str(n)+"_"+item]
                if not obj.BoundBox.intersect(probe.BoundBox):
                    continue
                v=hit(obj,probe,f"overlap{n}_{m}")
                if v>1.e-5:
                    failures.append([m//4,m%4,item,v])
        assert [q[:3] for q in failures]==meta[str(n)]["protection"]["window_obstacles"]
        report["tests"][str(n)]=failures
    report["probe_centers"]=np.asarray([list(p.CenterOfMass) for p in probes]).tolist()
    report["probe_count"]=len(probes)
    report["foam"]={}
    for n in (6,8,9):
        foam=shapes[str(n)+"_Pack_End_Foam"]
        reference=shapes["9_Battery_Pack_Housing"]
        distance,pairs,kind=foam.distToShape(reference)
        report["foam"][str(n)]=dict(gap=distance,points=[list(p) for p in pairs[0]])
    assert abs(report["foam"]["8"]["gap"]-.8208)<.0001 and report["foam"]["9"]["gap"]<.0001
    print("vent and support",report["tests"],report["foam"],flush=True)
    report["withdrawn"]=[]
    for x,stroke in proof["withdrawal_mm"]:
        cases=[hit(move(tab,-x,-stroke),housing),hit(move(nose,-x,0.),housing),
               hit(move(leaves,-x,0.),blades)]
        assert max(cases)<1.e-5
        report["withdrawn"].append([x,stroke,cases])
    bits["summary"]=np.array(json.dumps(report))
    with dest.open("xb") as fp:
        np.savez_compressed(fp,**bits)
    print(dest.name,dest.stat().st_size,flush=True)


if __name__=="__main__":
    solve(Path(sys.argv[1]))
