import json
from layout_esc import DATA,ROOT
from shapely.geometry import box,Point,LineString,Polygon
from shapely.ops import unary_union
import shapely as sh
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import math


def pad(q):
    x,y,w,h=q["x"],q["y"],q["w"]/2,q["h"]/2
    return box(x-w,y-h,x+w,y+h)


def shapes(g):
    if g.geom_type=="Polygon":
        yield g
    else:
        for p in g.geoms:
            if p.geom_type=="Polygon" and not p.is_empty:yield p


def network(b):
    m=defaultdict(list)
    for p in b['pads']:m[p.get("layer",0),p["net"]].append(pad(p))
    for tr in b["routes"]:
        m[tr["layer"],tr["net"]].append(LineString(tr["pts"]).buffer(tr["w"]/2,quad_segs=2))
    for v in b["vias"]:
        for l in range(v.get("lo",0),v.get("hi",5)+1):
            m[l,v["net"]].append(Point(v["x"],v["y"]).buffer(v.get("d",.36)*.5-.002,quad_segs=3))
    return {k:unary_union(g) for k,g in m.items()}


def route_fill(b,m):
    for l,net,w in [(0,"U",.533),(0,"V",.533),(0,"W",.533),(0,"VM",.472),(0,"GND",.229)]:
        limit=unary_union([g for (layer,n),g in m.items() if layer==l and n!=net]).buffer(.132,quad_segs=2)
        full=m[l,net]
        for r in b['routes']:
            if r['net']==net and r['layer']==l:
                tr=LineString(r["pts"]).buffer(w,quad_segs=3).difference(limit)
                for q in shapes(tr):
                    if full.intersects(q):full=full.union(q)
        m[l,net]=full
    return m


def make_graph(m,b,report=False):
    touch={}
    locations={}
    allpolys={}
    for key,geom in m.items():
        for i,p in enumerate(shapes(geom)):
            k=key+(i,)
            touch[k]=set()
            allpolys[k]=p
    problems=[]
    for a,c in combinations(m,2):
        if a[0]==c[0] and m[a].distance(m[c])<.091:
            problems.append(("clearance",a,c,round(m[a].distance(m[c]),4)))
    for q in b["pads"]:
        c=Point(q["x"],q["y"])
        keys=[k for k,g in allpolys.items() if k[0]==q.get("layer",0) and g.covers(c)]
        if len(keys)!=1 or keys[0][1]!=q["net"]:
            problems.append(("land",q["ref"],q["pin"],keys))
        else:locations[q["ref"]+"."+str(q["pin"])]=keys[0]
    for v in b["vias"]:
        pt=Point(v['x'],v['y'])
        lo,hi=v.get("lo",0),v.get("hi",5)
        keys=[k for k,p in allpolys.items() if lo<=k[0]<=hi and p.covers(pt)]
        if len(keys)!=hi-lo+1 or any(k[1]!=v['net'] for k in keys):
            problems.append(("via",v,keys))
        for k in keys:touch[k].update(keys)
    seen=set()
    for net in set(q["net"] for q in b["pads"]):
        refs=[k for k in locations if locations[k][1]==net]
        if not refs:
            problems.append(("no source",net))
            continue
        start=locations[refs[0]]
        todo={start}
        while todo:
            pt=todo.pop()
            seen.add(pt)
            todo.update(touch[pt]-seen)
        missed=[r for r in refs if locations[r] not in seen]
        if missed:problems.append(("open",net,missed))
    if report:print(len(entities:=allpolys),"islands;",len(touch)-len(seen),"floating;",len(locations),"pads",len(problems),"failures",problems[:8])
    return problems


def serialize(m):
    def coords(r):return [[round(x,5),round(y,5)] for x,y in list(r.coords)[:-1]]
    out=[]
    for (l,n),g in m.items():
        for p in shapes(g):
            z=sh.set_precision(p,.001).simplify(.002)
            for src in shapes(z):
                if src.area<.0001:continue
                out.append({"layer":l,"net":n,"boundary":coords(src.exterior),
                            "cutouts":[coords(r) for r in src.interiors if Polygon(r).area>.00045]})
    return out


def recover(c):
    a=defaultdict(list)
    for p in c:
        g=Polygon(p["boundary"],p["cutouts"])
        if not g.is_valid:raise ValueError("Copper contour")
        a[p["layer"],p["net"]].append(g)
    return {k:unary_union(g) for k,g in a.items()}


def build():
    b=json.loads(DATA.read_text(encoding="utf8"))
    m=route_fill(b,network(b))
    if make_graph(m,b,True):raise ValueError("Copper")
    b['copper']=serialize(m)
    m=recover(b['copper'])
    if make_graph(m,b,True):raise ValueError("Export")
    print("phase widths",[(n,round(2*max([t*.01 for t in range(60) if any(g.buffer(t*.01+.015).covers(Point(x,11.52)) and g.buffer(t*.01+.015).covers(Point(u,6.75)) for g in shapes(m[0,n].buffer(-t*.01)))]),3)) for n,x,u in [('U',2.4,3.9),('V',.2,2.4),('W',-2.,.9)]])
    DATA.write_text(json.dumps(b,ensure_ascii=False,separators=(",",":")),encoding="utf8")


if __name__=="__main__":
    build()
