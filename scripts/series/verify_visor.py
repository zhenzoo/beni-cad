from archive_ear import HISTORY,EAR,sha,read,DATA,CHECK
from pathlib import Path
from importlib.metadata import version
import sys,json,io
import numpy as np


def run(out):
    sys.path.insert(0,str(out.parent/"cadkernel"))
    from OCP.BRepGProp import BRepGProp as G
    from OCP.BRep import BRep_Builder as B
    from OCP.BRepTools import BRepTools as T
    from OCP.TopoDS import TopoDS_Shape as Shape
    from OCP.GProp import GProp_GProps as Measure
    from OCP.BRepCheck import BRepCheck_Analyzer as Validator
    k=np.load(out.parent/"native-visor.npz")
    station=json.loads(str(k["meta"]))
    ext=np.load(EAR)
    reference=json.loads(str(ext["meta"]))
    assert reference["archive"]==station["source"]==sha(HISTORY)
    assert reference["revision"]==read(CHECK/"rays.json")["hashes"]["iris01"]
    mech=[]
    for b in [np.load(HISTORY)["native"],k["finished"],k["removed"],ext["iris01"]]:
        s=Shape()
        T.Read_s(s,io.BytesIO(b.tobytes()),B())
        assert not s.IsNull() and Validator(s).IsValid()
        mech.append(s)
    history=[]
    for eps in (1.e-4,1.e-6,1.e-8,1.e-10):
        values=[]
        for s in mech:
            a=Measure()
            G.VolumeProperties_s(s,a,eps,True,False)
            values.append(a.Mass())
        print(eps,values,values[0]-values[1]-values[2],flush=True)
        history.append(dict(eps=eps,volumes=values,closure=values[0]-values[1]-values[2]))
    old,new,removed,reference=values
    assert abs(old-new-removed)<.03 and abs(new-reference)<.01
    assert np.max(np.abs(np.subtract(history[-2]["volumes"],values)))<1.e-5
    assert abs(old-new-removed)<abs(station["direct_residual"])*.01
    assert abs(old-new-.9*removed)>.03
    summary=dict(kernel=version("cadquery-ocp-novtk"),native=sha(out.parent/"native-visor.npz"),frozen=sha(EAR),
                 history=history,conservative=abs(old-new-removed),missing_tenth=abs(old-new-.9*removed))
    with out.open("x",encoding="utf8") as f:
        json.dump(summary,f,indent=1)


if __name__=="__main__":
    run(Path(sys.argv[1]))
