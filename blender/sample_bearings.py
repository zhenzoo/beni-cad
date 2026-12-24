from pathlib import Path
import sys,json,os
import mathutils
from mathutils.bvhtree import BVHTree
from itertools import combinations
import numpy as np
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"
sys.path.insert(0,str(ROOT/"cad"))
from rig_motion import cast,motion_frames,STAND_HIP,STAND_KNEE


def audit(sources):
    boxes={}
    bodies={}
    idx={}
    for src in sources:
        banks=np.load(WORK/src/"assembly.npz")
        data=json.loads((WORK/src/"assembly.json").read_text("utf8"))
        for row in data["parts"]:
            key=row["id"]
            if row.get("optional") or "_OffRoad_" in key:continue
            r=row["prefix"]
            pts=banks[r+"v"]
            tg=row.get("motion","base")
            a=motion_frames(STAND_HIP,STAND_KNEE,side=-1 if key.endswith("_Right") else 1)
            if tg in a:pts=cast(a[tg],pts)
            bodies[key]=(pts,banks,r)
            idx[key]=src
            boxes[key]=(pts.min(0),pts.max(0))
    @lru_cache(88)
    def bvh(k):
        v,m,p=bodies[k]
        return BVHTree.FromPolygons(v.tolist(),m[p+"i"].tolist(),all_triangles=True)
    issues=[]
    def subject(k):
        return ("_Drop_" in k and "Cover" in k) if len(sources)==1 else idx[k]==sources[-1]
    for x in [n for n in bodies if subject(n)]:
        l,h=boxes[x]
        for y in bodies:
            if subject(y) and y<=x:continue
            l1,h1=boxes[y]
            if np.min(np.minimum(h,h1)-np.maximum(l,l1))<.00011:continue
            pairs=bvh(x).overlap(bvh(y))
            if not pairs:continue
            issues.append([x,y,len(pairs)])
            print(x,y,len(pairs),flush=True)
    print("crossings",len(issues))
    (WORK/sources[-1]/"sections.json").write_text(json.dumps(issues),"utf8")


if __name__=="__main__":audit(sys.argv[sys.argv.index("--")+1:])
