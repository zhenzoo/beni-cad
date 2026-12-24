from board_proof import *
from shapely.ops import unary_union
from itertools import combinations
from assembly_sources import get,dump,sha,AS_BUILT
from esc_return import prune

TAPS={"A":(-7.4,10.08),"B":(-6.16,10.61),"GND":(7.5,-1.9),"VM":(4.75,10.95)}
def design(side):
    parent=OUTPUT/("foc_8323_"+side.lower()+".json")
    src=load(parent)
    b=deepcopy(src)
    m=laminate.recover(b["copper"])
    name="Knee_ESC_Substrate_"+side
    chassis=get(WORK/"trunk02"/"assembly.json")["pcbs"]["boards"][name]
    feed=chassis["spindle_feed"]
    lines={}
    for n,xy in TAPS.items():
        x,y=xy
        p=Point(x,y)
        if n!="GND":
            pad=next(q for q in b["pads"] if q["ref"]=="J1" and q["net"]==n)
            if (x,y)!=(pad["x"],pad["y"]):raise ValueError(n)
            r=.235 if n!="VM" else .39
            annulus=p.buffer(r,quad_segs=9)
            antipad=p.buffer(r+.14,quad_segs=12)
            for l in range(len(b["layers"])):
                for (i,net),shape in list(m.items()):
                    if i!=l or net==n:continue
                    if net=="GND":m[i,net]=shape.difference(antipad)
                    elif shape.distance(annulus)<.122:raise ValueError(("foreign net",i,net,n))
                if l==0 and not m[l,n].covers(annulus):raise ValueError(n)
                if l:m[l,n]=annulus.union(m.get((l,n),Point().buffer(0)))
            b["vias"].append(dict(net=n,x=x,y=y,d=2*r,drill=.22 if n!="VM" else .48))
        else:
            if not any(t["net"]==n and t["x"]==x and t["y"]==y for t in b["vias"]):raise ValueError(n)
        feed[n]["via"]=[x,y]
        lines[n]=LineString([xy,feed[n]["target"][::2]]).buffer(.115+.5*feed[n]["width_mm"])
    gaps=[(lines[i].distance(lines[j]),i,j) for i,j in combinations(lines,2)]
    bonds=[Point(x,y).buffer(1.14) for x,y in [(8.45,0.),(-8.45,0.),(0.,-8.45)]]
    hardware=[(l.distance(p),n) for n,l in lines.items() for p in bonds+[Point(x,y).buffer(.327) for x,y in chassis["plated_feedthrough"]]]
    if min(gaps)[0]<.12 or min(hardware)[0]<.05:raise ValueError((min(gaps),min(hardware)))
    b["copper"]=laminate.serialize(m)
    removed=prune(b)
    m=laminate.recover(b["copper"])
    if q:=laminate.make_graph(m,b,True):raise ValueError(q[:3])
    if q:=pin_check(b):raise ValueError(q[:3])
    check(b)
    gap=metric(b,m)
    for n,(x,y) in TAPS.items():
        if not m[5,n].covers(Point(x,y).buffer(.15)):raise ValueError(("wetting",n,m[5,n].boundary.distance(Point(x,y))))
    b["spindle_feed"]=feed
    b["plated_feedthrough"]=chassis["plated_feedthrough"]
    b["winding_interconnect"]=chassis.get("winding_interconnect")
    b["source_foc"]=sha(parent)
    b["tap_verification"]=dict(route_gap=min(gaps),seat_clearance=min(hardware),inter_net=gap,removed=removed)
    b["layout"]="Knee only. Filled and capped vias for VM, A and B at J1. Reuse plated ground return. Independent engineering reconstruction."
    out=OUTPUT/("foc_knee_"+side.lower()+".json")
    out.write_text(json.dumps(b,separators=(",",":"),ensure_ascii=False),"utf8")
    print(out,len(b["vias"]),min(gaps),min(hardware),gap,bool(b["winding_interconnect"]),flush=True)
if __name__=="__main__":
    for side in ("Left","Right"):design(side)
