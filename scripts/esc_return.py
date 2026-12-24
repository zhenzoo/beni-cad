from layout_8323 import *
from laminate import pad
from check_8323 import targets
from pack_solver import estimate
import shapely as sh
import numpy as np
from copy import deepcopy

def prune(b):
    from shapely.geometry import Polygon
    data=[]
    discarded=[]
    for row in b["copper"]:
        poly=Polygon(row["boundary"],row["cutouts"])
        layer,n=row["layer"],row["net"]
        contacts=b["vias"]+([] if layer else b["pads"])
        if any(p["net"]==n and poly.covers(Point(p["x"],p["y"])) for p in contacts):
            data.append(row)
        else:
            discarded.append(dict(layer=layer,net=n,area_mm2=poly.area))
    b["copper"]=data
    b["isolated_fills_removed"]=discarded
    if make_graph(recover(data),b):raise ValueError("broken copper")
    return discarded

def spread(b):
    m=recover(b["copper"])
    limit=Point(0,0).buffer(b["radius"]-.253,quad_segs=36).difference(unary_union([Point(x,11.84).buffer(.48) for x in (1.98,.20,-1.94)]))
    avoid=unary_union([s for (l,n),s in m.items() if n!="GND"])
    limit_via=limit.buffer(-.2).difference(avoid.buffer(.251,quad_segs=4))
    sh.prepare(limit_via)
    before=len(b["vias"])
    for r in ["J1","R20","R21","R22"]:
        p=next(t for t in b["pads"] if t["ref"]==r and t["net"]=="GND")
        a=pad(p).buffer(-.152)
        l,d,u,v=a.bounds
        new=[]
        for x in np.arange(l,u,.10):
            for y in np.arange(d,v,.10):
                x1=round(x,3)
                y1=round(y,3)
                if not limit_via.contains(Point(x1,y1)):continue
                if any((q["x"]-x1)**2+(q["y"]-y1)**2<.47**2 for q in b["vias"]):continue
                via=dict(x=x1,y=y1,d=.245,drill=.13,net="GND")
                b["vias"].append(via)
                new.append(Point(x1,y1).buffer(.122,quad_segs=5))
        for l in range(len(b["layers"])):
            m[l,"GND"]=unary_union(new+[m.get((l,"GND"),Point(0,0).buffer(0))])
    for l in (5,1,4,2,3):
        neighbors=unary_union([a for (k,n),a in m.items() if k==l and n!="GND"]).buffer(.126,quad_segs=3)
        plane=limit.difference(neighbors)
        covered=m[l,"GND"]
        anchor=covered.buffer(-.012)
        keep=[s for s in shapes(plane) if s.area>.32 and s.intersects(anchor)]
        m[l,"GND"]=unary_union([covered]+keep)
    b["copper"]=serialize(m)
    prune(b)
    m=recover(b["copper"])
    faults=make_graph(m,b)
    if faults:raise ArithmeticError(faults[:3])
    return m,len(b["vias"])-before

def test(side):
    name="foc_8323_"+side.lower()+".json"
    b=json.loads((OUTPUT/name).read_text("utf8"))
    b["width"]=b["height"]=2*b["radius"]
    m,n=spread(b)
    print(side,n,len(b["copper"]),flush=True)
    (WORK/"drive_check01"/name).write_text(json.dumps(b,ensure_ascii=False,separators=(",",":")),"utf8")
    print(side,[round(estimate(b,m,"GND",.100,targets(i)["GND"])["milliohm"],3) for i in range(3)],flush=True)
if __name__=="__main__":
    for k in ("Left","Right"):test(k)
