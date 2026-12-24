import math
import json
import shapely as sh
from shapely.geometry import Point,box
import head_copper as hf
from head_route import nt,land_shape,OUT

def reinforce(b):
    g=hf.group(b)
    pins={nt(p):p for p in b["pads"]}
    added=[]
    conductors={"PACK","GND","PH_A","PH_B","PH_C","SHUNT"}
    for ref,n,r,d,span in [("JG.4",4,.091,.348,(3,7)),("JV.1",4,.091,.348,(0,4)),
        ("JG.3",4,.091,.348,(6,7)),("JV.2",4,.091,.348,(0,1)),
        ("C117.1",2,.084,.312,(0,3)),("C109.1",2,.084,.312,(0,3)),("C108.1",2,.084,.312,(0,3)),
        ("C114.1",3,.084,.312,(0,4)),("C114.2",3,.084,.312,(0,1)),("R15.2",4,.084,.312,(0,1)),
        ("U2.10",2,.054,.199,(0,2)),("U2.13",2,.054,.199,(0,2)),("U2.15",2,.054,.199,(0,2)),
        ("JP.1",3,.086,.315,(0,2)),("JP.2",3,.086,.315,(0,2)),("JP.3",3,.086,.315,(0,2))]:
        p=pins[ref]
        net=p["net"]
        assert net in conductors
        land=land_shape(p)
        lo,hi=span
        avoid=sh.union_all([q for (k,a),q in g.items() if lo<=k<=hi and a!=net])
        choices=[]
        for ix in range(-6,7):
            for iy in range(-8,9):
                x=round(p["x"]+ix*.089,5)
                y=round(p["y"]+iy*.089,5)
                pt=Point(x,y)
                if not land.contains(pt) or pt.distance(land.boundary)<r+.016:continue
                if pt.distance(avoid)<d*.5+.088:continue
                choices.append((x,y,pt.distance(land.boundary)))
        if not choices:continue
        for _ in range(n):
            def score(t):
                x,y,edge=t
                return min(min(math.hypot(x-z["x"],y-z["y"])-z["d"]*.5-d*.5 for z in b["vias"] if lo<=z["hi"] and hi>=z["lo"]),edge*.7)
            best=max(choices,key=score)
            if score(best)<.015:break
            x,y,_=best
            v=dict(net=net,x=x,y=y,lo=lo,hi=hi,role="redundant",d=d,drill=round(2*r,4),technology="filled stacked",pin=ref)
            b["vias"].append(v)
            added.append(ref)
            poly=Point(x,y).buffer(d*.5,quad_segs=6)
            for j in range(lo,hi+1):g[j,net]=sh.union(g.get((j,net),Point()),poly)
    from collections import Counter
    print("redundant",dict(Counter(added)))
    b["process"]["redundant"]=dict(Counter(added))
    b["process"]["power_pours"]=[4,5]
    b["evidence"]="TI MSP430G2353IPW20, DRV8313 SLVSBA5D RHH, THVD1450 DRB, TPSM365R6V3 RDN. TIDA-00827 topology reference. Inferred design."
    require=["JG.4","JV.1","JG.3","JV.2"]
    if any(added.count(p)<2 for p in require):raise ValueError(("missing barrels",added))

def pour(b):
    g=hf.recover(b["copper"])
    edge=hf.layer_edge(b,.295,True)
    for j in [3,4]:
        ref=j,"PACK"
        q=sh.union_all([s.buffer(.142,quad_segs=4) for (k,m),s in g.items() if k==j and m!="PACK"])
        new=edge.difference(q)
        main=g[ref]
        g[ref]=sh.union_all([main]+[p for p in hf.shapes(new) if p.intersects(main)])
    b["copper"]=hf.pack(g)
    data,issues=hf.enforce(b,hf.recover(b["copper"]),"power_pours")
    if issues:raise ValueError(issues[:3])
    data.update(min_drill_gap_mm=b["copper_report"]["min_drill_gap_mm"])
    b["copper_report"]=data
    (OUT/(b["id"]+".json")).write_text(json.dumps(b,ensure_ascii=False,separators=(",",":")),encoding="utf8")
