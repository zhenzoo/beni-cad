from build_module import PartRegistry
from body_feed import *
from candidate_mesh import WORK
import json,sys,math,traceback
from frame_measure import report
from itertools import combinations
from scipy.spatial import cKDTree
import numpy as np


def check(job,pairs=True):
    folder=WORK/job
    folder.mkdir(exist_ok=True)
    p=WORK/"body10"
    solids={}
    rails={k:Part.read(str(p/(k+".brep"))) for k in ("Rail","gold_brass","RibBlock","guide","Plate_Profile","screw","Sleeve")}
    for name in ("C7","C8","U1","T1","U3","Q1","C10","C20","C4","C5"):
        loc=WORK/"plate01"/(name+".brep")
        if loc.exists():rails[name]=Part.read(str(loc))
    rails["Plate_Profile"]=channel(rails["Plate_Profile"])
    ns={}
    sample={}
    errors=[]
    for (k,role),pts in harness().items():
        wire,radii=spine(pts,2.53)
        key=k+"_"+role
        ns[key]=dict(path=pts,length=wire.Length,radius=OUTSIDE[role],curvature_min=min(radii))
        sample[key]=np.array([tuple(p) for p in wire.discretize(Deflection=.007)])
        if min(radii)<.61:print(key,"kink",min(radii))
    def interpolate(segs,step=.045):
        return np.vstack([np.linspace(a,b,2+int(np.linalg.norm(a-b)/step)) for a,b in zip(segs,segs[1:])])
    trees={k:cKDTree(interpolate(t)) for k,t in sample.items()}
    tight=[]
    for k,q in combinations(ns,2):
        a=trees[k];g=trees[q]
        ds,ids=a.query(g.data)
        j=ds.argmin()
        gap=ds[j]-ns[k]['radius']-ns[q]['radius']
        if gap<.11:
            tight.append([k,q,round(float(gap),3),np.round(g.data[j],3).tolist()])
            if gap<0:errors.append(tight[-1])
    print("pairs",tight[:17],len(tight),flush=True)
    for (n,role),pts in harness().items():
        key=n+"_"+role
        try:
            wire,radii=spine(pts,2.53)
            tube=wire.makePipeShell([Part.Wire(Part.makeCircle(OUTSIDE[role],V(*pts[0]),V(*pts[1])-V(*pts[0])))],True,False)
            if not tube.isValid():raise ValueError("pipe "+key)
            solids[key]=tube
            tube.exportBrep(str(folder/(key+".brep")))
            for v,w in rails.items():
                if not tube.BoundBox.intersect(w.BoundBox):continue
                a=report(tube,w,key,v)
                if a:print(a,flush=True);errors.append(a)
        except Exception as e:print(str(e));errors.append(str(e))
    (folder/"sample.json").write_text(json.dumps(dict(ns=ns,errors=errors,near=tight),indent=1),"utf8")
    print("end",len(errors),min(s["curvature_min"] for s in ns.values()))
    if errors:sys.exit(1)


if __name__=="__main__":check(sys.argv[1])
