from build_module import *
from candidate_mesh import read_module
from torso_port_flex import revised_rail
from itertools import combinations


def geometry(job):
    d,j=read_module(job)
    cable={p["id"]:d.getObject(p["id"]).Shape for p in j["parts"] if p["id"].startswith("Gimbal_In_Sheath")}
    parts=revised_rail()
    for k in ["screw","gold_brass","guide","optics","tray"]:
        parts[k]=Part.read(str(WORK/"body11"/(k+".brep")))
    for k in ("C8","C10","T1","U1","JX","C13","C20","JC"):
        parts[k]=Part.read(str(WORK/"plate01"/(k+".brep")))
    for p in (WORK/"wire06").glob("R*.brep"):parts[p.stem]=Part.read(str(p))
    total=0
    found=[]
    for x,a in cable.items():
        for y,b in list(parts.items())+[(n,v) for n,v in cable.items() if n>x]:
            if not a.BoundBox.intersect(b.BoundBox):continue
            total+=1
            m=a.common(b)
            if not m.Solids or m.Volume<.00001:continue
            rec=(x,y,round(m.Volume,6),str(m.optimalBoundingBox(False,False)))
            found.append(rec)
            print(rec,flush=True)
    print("total",total,len(found))
    (WORK/job/"wire_interference.json").write_text(json.dumps(dict(pairs=total,collisions=found)))
    for k,v in revised_rail().items():v.exportBrep(str(WORK/job/(k+".brep")))
    if found:sys.exit(1)


if __name__=="__main__":geometry(sys.argv[1])
