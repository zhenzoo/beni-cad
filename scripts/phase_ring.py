import math
from math import cos,sin,pi
import json
import subprocess
from functools import reduce
from pathlib import Path
from wheel_em import CONNECTION,winding
from layout_esc import OUTPUT,WORK
from laminate import recover,network,make_graph,serialize,sh


def node(i,t):
    x,z=((14.98,-.73),(17.259,.73))[t]
    a=i*math.pi/6
    return (x*cos(a)-z*sin(a),x*sin(a)+z*cos(a))


def layout(order):
    pads=[]
    paths=[]
    for i,net in enumerate("UVW"):
        pads.append(dict(ref="J",pin=1+i,net=net,x=1.61*(1-i),y=16.205,w=.88,h=.894,kind="phase"))
        seq=order[i]
        feed=net
        for j,c in enumerate(seq):
            out=net+str(j+1) if j<3 else "N"
            for d,s in enumerate([feed,out] if CONNECTION[c].isupper() else [out,feed]):
                x,y=node(c,d)
                pads.append(dict(ref=f"M{1+c}",pin=d+1,net=s,x=round(x,5),y=round(y,5),w=.86,h=.86,kind="winding"))
            feed=out
    return dict(pads=pads,order=order,polarity=CONNECTION,radius=21.28,hole=13.998)


def solve(b,width=.69):
    leads=b["pads"]
    nets=sorted(set(t["net"] for t in leads),key=lambda n:(n=="N",len(n),n))
    lines=[str(len(leads))]
    for t in leads:
        lines.append(" ".join(map(str,[nets.index(t["net"]),0,t["x"],t["y"],t["w"],t["h"]])))
    for i,net in enumerate(nets):
        pts=[(p["x"],p["y"]) for p in leads if p["net"]==net]
        if len(pts) not in [2,3]:raise ValueError((net,pts))
        for u,v in zip(pts,pts[1:]):
            lines.append(" ".join(map(str,[i,*u,*v,width])))
    out=subprocess.run([str(WORK/"router.exe"),"21.05","14.19"],input="\n".join(lines),check=True,capture_output=True,text=True)
    if out.stderr:
        return False
    routes=[]
    vias={}
    for l in out.stdout.splitlines():
        i,w,*coords=l.split()
        net=nets[int(i)]
        pts=[]
        for q in coords:
            u,v,k=q.split(",")
            x=float(u);y=float(v);j=int(k)
            if pts and j!=layer:
                if len(pts)>1:routes.append(dict(net=net,layer=layer,w=float(w),pts=pts))
                vias[(x,y)]=dict(net=net,x=x,y=y,d=.356,drill=.222)
                pts=[]
            layer=j
            pts.append([x,y])
        if len(pts)>1:routes.append(dict(net=net,layer=layer,w=float(w),pts=pts))
    b.update(routes=routes,vias=list(vias.values()),trace_width_mm=width)
    return True


def test(b):
    polys=network(b)
    for k,poly in polys.items():
        d=poly.distance(sh.Point(0,0))
        if d<b["hole"]+.1 or not sh.Point(0,0).buffer(b["radius"]-.09).covers(poly):raise ValueError((k,d))
    b["copper"]=serialize(polys)
    verified=recover(b["copper"])
    if make_graph(verified,b,True):raise ValueError("Electrical")
    for phase,j in zip("UVW",range(3)):
        x=phase
        used=set()
        while x!="N" and len(used)<4:
            q=next(t for t in b["pads"] if t["net"]==x and t["ref"].startswith("M") and t["ref"] not in used)
            c=int(q["ref"][1:])-1
            if "ABC".index(CONNECTION[c].upper())!=j or (q["pin"]==1)!=CONNECTION[c].isupper():
                raise ValueError("Wrong direction for tooth "+str(c))
            used.add(q["ref"])
            x=next(t["net"] for t in b["pads"] if t["ref"]==q["ref"] and t["pin"]!=q["pin"])
        if x!="N" or len(used)!=4:raise ValueError("Not four windings")
    b["winding_factor"],b["electrical_phase_deg"]=winding()
    b["total_mm"]=sum(math.dist(a,c) for p in b["routes"] for a,c in zip(p["pts"],p["pts"][1:]))
    return b


def run():
    order=[(1,0,7,6),(3,2,9,8),(4,5,10,11)]
    for q in [.84,.74,.64,.55,.45]:
        b=layout(order)
        if not solve(b,q):continue
        print(q,len(b["vias"]))
        try:b=test(b)
        except ValueError as err:
            if str(err)=='Electrical':continue
            raise
        print(b["total_mm"],[sum(1 for t in b["copper"] if t["layer"]==i) for i in range(6)])
        bad=json.loads(json.dumps(b))
        bad["pads"][1]["pin"],bad['pads'][2]["pin"]=bad["pads"][2]["pin"],bad["pads"][1]["pin"]
        try:test(bad)
        except ValueError as e:
            if "Wrong direction" not in str(e):raise
        else:raise ValueError("Polarity check not live")
        (OUTPUT/"phase_star.json").write_text(json.dumps(b,separators=(",",":")),encoding="utf8")
        return
    raise ValueError("No complete path")


if __name__=="__main__":
    run()
