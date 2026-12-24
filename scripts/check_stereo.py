from build_module import *
from candidate_mesh import read_module
from frame_measure import report
from itertools import combinations
import sys


def test(keys):
    pack={}
    for key in keys:
        d,j=read_module(key)
        for q in j["parts"]:
            a=d.getObject(q["id"]).Shape.copy()
            pack[q["id"]]=a
        App.closeDocument(d.Name)
    refs={q:Part.read(str(WORK/"body11"/(q+".brep"))) for q in ("tray","optics","Plate_Profile","RibBlock","Rail","screw","gold_brass","lens_ring","guide","DockContact")}
    hits=[]
    tested=0
    def check(x,y,a,b):
        nonlocal tested
        if not a.BoundBox.intersect(b.BoundBox):return
        tested+=1
        if not a.optimalBoundingBox(False,False).intersect(b.optimalBoundingBox(False,False)):return
        g=a.common(b)
        if not g.isNull() and g.Volume>.00002:
            hit=(x,y,round(g.Volume,6),str(g.optimalBoundingBox(False,False)))
            print(hit,flush=True);hits.append(hit)
    for (x,a),(y,b) in combinations(pack.items(),2):check(x,y,a,b)
    for x,a in pack.items():
        for y,b in refs.items():check(x,y,a,b)
    print("count",tested,"hits",len(hits))
    (WORK/keys[-1]/"3d_test.json").write_text(json.dumps(dict(keys=keys,hits=hits,tested=tested)),"utf8")
    return int(bool(hits))


if __name__=="__main__":sys.exit(test(sys.argv[1:]))
