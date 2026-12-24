from collections import Counter
from pathlib import Path
import itertools
import math
import json
import subprocess
from shapely import affinity
from shapely.geometry import box,Point,LineString,Polygon
from shapely.ops import unary_union
from laminate import make_graph,network,serialize,recover,pad,shapes
from layout_esc import WORK,OUTPUT


def blank(width,height,rounding=2.,depth=1.):
    foil=[.070,.035,.018,.018,.035,.070]
    gap=[.108,.126,round(depth-sum(foil)-.048-.468,5),.126,.108]
    if min(gap)<.062:raise ValueError(depth)
    return dict(pads=[],parts=[],thickness=depth,width=width,height=height,corner=rounding,
                layers=foil,stack_daylight=gap,routing_step_mm=.1)


class Components:
    def __init__(self,b):
        self.b=b
        self.refs=set()

    def land(self,ref,pin,net,x,y,w,h,kind="land"):
        if not net:raise ValueError(ref)
        self.b["pads"].append(dict(ref=ref,pin=pin,net=net,x=round(x,5),y=round(y,5),w=w,h=h,kind=kind))

    def body(self,ref,label,pkg,x,y,w,h,t,angle=0.,**kwargs):
        if ref in self.refs:raise ValueError(ref)
        self.refs.add(ref)
        self.b["parts"].append(dict(ref=ref,label=label,pkg=pkg,u=x,v=y,du=w,dv=h,height=t,angle=angle,**kwargs))

    def quad(self,ref,label,pkg,x,y,w,h,t,n,m,xs,ys,land_len,land_width,pitch,pins,thermal=None,halfturn=False):
        self.body(ref,label,pkg,x,y,w,h,t,180 if halfturn else 0)
        z=-1 if halfturn else 1
        i=0
        for (dx,dy),count in zip([(-1,0),(0,-1),(1,0),(0,1)],[n,m,n,m]):
            for j in range(count):
                u=(j-(count-1)/2)*pitch
                sx=x+z*(dx*xs-dy*u)
                sy=y+z*(dy*ys+dx*u)
                self.land(ref,i+1,pins[i],sx,sy,*((land_len,land_width) if dx else (land_width,land_len)))
                i+=1
        if thermal:
            self.land(ref,i+1,pins[i],x,y,*thermal,"thermal")
            i+=1
        if i!=len(pins):raise ValueError(ref)

    def pair(self,ref,label,x,y,p,n,pkg="0603",vertical=False):
        dims={"0402":(1.,.5,.49,.5,.53,.54),"0603":(1.6,.8,.72,.775,.80,.88),
              "0805":(2.,1.25,.93,.925,.90,1.34),"1206":(3.2,1.6,.58,1.465,1.,1.63),
              "2512":(6.3,3.2,.62,2.84,1.55,3.36),"LED":(2.,1.25,.8,.845,.72,1.28),
              "SOD323":(1.78,1.25,.9,1.16,.74,.69)}
        a,b,h,s,w,l=dims[pkg]
        if ref[0]=="R":h=min(.45,h)
        self.body(ref,label,pkg,x,y,b if vertical else a,a if vertical else b,h,90 if vertical else 0)
        for j,net in enumerate([p,n]):
            u=(2*j-1)*s
            self.land(ref,j+1,net,x+(0 if vertical else u),y+(u if vertical else 0),l if vertical else w,w if vertical else l)


def border(b,loss=0.):
    if b.get("outline"):
        edge=Polygon(b["outline"])
        for x,y,r in b.get("holes",[]):
            edge=edge.difference(Point(x,y).buffer(r,quad_segs=22))
        return edge.buffer(-loss)
    x,y,r=b["width"]*.5,b["height"]*.5,b["corner"]
    return box(-x+r,-y+r,x-r,y-r).buffer(r-loss)


def check(b):
    def nm(q):return q["ref"]+"."+str(q["pin"])+":"+q["net"]
    def pack(p):return box(p["u"]-p["du"]/2,p["v"]-p["dv"]/2,p["u"]+p["du"]/2,p["v"]+p["dv"]/2)
    out=[]
    edge=border(b,.21)
    lands=[pad(p) for p in b["pads"]]
    groups=Counter((q["ref"],q["pin"]) for q in b['pads'])
    if any(g>1 for g in groups.values()):raise ValueError([k for k,v in groups.items() if v>1])
    for p,g in zip(b["pads"],lands):
        if not edge.contains(g):out.append(("edge",nm(p)))
    for a,c in itertools.combinations(b["parts"],2):
        if a.get("layer",0)!=c.get("layer",0):continue
        if pack(a).distance(pack(c))<.14:out.append(("body",a["ref"],c["ref"]))
    for p in b["parts"]:
        if not p.get("overhang") and not edge.contains(pack(p)):out.append(("part edge",p["ref"]))
        for q,g in zip(b["pads"],lands):
            if p.get("layer",0)!=q.get("layer",0):continue
            if p["ref"]!=q["ref"] and pack(p).distance(g)<.108:out.append(("land",p["ref"],nm(q)))
    for i,j in itertools.combinations(range(len(lands)),2):
        if b["pads"][i].get("layer",0)!=b["pads"][j].get("layer",0):continue
        d=lands[i].distance(lands[j])
        if d<.108:out.append(("pins",nm(b["pads"][i]),nm(b["pads"][j]),round(d,3)))
    if out:raise ValueError(out)


def route_grid(b,path,grid=701):
    import cv2
    import numpy as np
    s=(grid-1)//2
    field=np.zeros((grid,grid),np.uint8)
    def paint(loop,color):
        xy=np.rint(np.array(loop.coords)*100.+s*10).astype(np.int32)
        xy=np.rint(xy*.1).astype(np.int32)
        cv2.fillPoly(field,[xy],color)
    for poly in shapes(border(b,.245)):
        paint(poly.exterior,255)
        for cut in poly.interiors:paint(cut,0)
    if np.any(field[[0,-1],:]) or np.any(field[:,[0,-1]]):raise ValueError("routing field")
    dist=cv2.distanceTransform(field,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)*.1-.092
    dist.astype("<f4").tofile(str(path))


def connect(b,tracks,first=(),extension=None,router="rectrouter.exe",grid_path=None):
    check(b)
    nets=list(dict.fromkeys(list(first)+list(tracks)+sorted({p['net'] for p in b['pads']})))
    pads=[]
    guides=[]
    for p in b["pads"]:
        spec=b.get("escape",{}).get(p["ref"])
        if spec and p["kind"]!="thermal":
            axis="x" if p["w"]>p["h"] else "y"
            tx,tz=spec[:2]
            delta=p[axis]-(tx if axis=="x" else tz)
            radius=spec[2][(p["pin"]-1)%len(spec[2])]
            pads.append(p)
            r=p.copy()
            r[axis]=round((tx if axis=="x" else tz)+math.copysign(radius,delta),4)
            guides.append(r)
        else:
            pads.append(p)
            guides.append(p)
    fixed=[]
    keep=[]
    if b.get("fanout"):
        counts=Counter(p["net"] for p in pads)
        for j,p in enumerate(pads):
            l=p.get("layer",0)
            if p["ref"] not in b["fanout"] or p["kind"]=="thermal" or counts[p["net"]]<2:continue
            x=round(p["x"],1)
            y=round(p["y"],1)
            m=1 if l==0 else 4
            fixed.append(dict(net=p["net"],x=x,y=y,lo=min(l,m),hi=max(l,m)))
            guides[j]=dict(p,x=x,y=y,layer=m)
            for z in (l,m):keep.append(dict(p,x=x,y=y,w=.227,h=.227,layer=z))
    lines=[str(len(pads)+len(keep))]
    for p in keep:
        lines.append(" ".join(map(str,[nets.index(p["net"]),p["layer"],p["x"],p["y"],p["w"],p["h"]])))
    for p in pads:
        lines.append(" ".join(map(str,[nets.index(p["net"]),p.get("layer",0),p["x"],p["y"],p["w"],p["h"]])))
    def layers(a,c):
        return [a,c] if grid_path else []
    for p,r in zip(pads,guides):
        if p is r or p.get("layer",0)!=r.get("layer",0):continue
        lines.append(" ".join(map(str,[nets.index(p["net"]),p["x"],p["y"],r["x"],r["y"],-.124,*layers(p.get("layer",0),0)])))
        fixed.append(dict(net=p["net"],x=r["x"],y=r["y"],d=.36,drill=.18))
    for i,n in enumerate(nets):
        group=[p for p in guides if p["net"]==n]
        a=[(p["x"],p["y"],p.get("layer",0)) for p in group]
        if not a:raise ValueError(("empty net",n))
        taken=[a.pop(0)]
        while a:
            d,x,y=min((math.dist(x[:2],y[:2])+1.95*(x[2]!=y[2]),x,y) for x in taken for y in a)
            a.remove(y)
            taken.append(y)
            width=tracks.get(n,.124)
            if isinstance(width,tuple):width=width[0] if d>=1.42 else width[1]
            lines.append(" ".join(map(str,[i,*x[:2],*y[:2],width,*layers(x[2],y[2])])))
    flags=[str(WORK/router),"0","0",str(.5*b["width"]-.25),str(.5*b["height"]-.25),str(max(0.,b["corner"]-.25))]
    if grid_path:
        route_grid(b,grid_path)
        flags.append(str(grid_path))
    job=subprocess.run(flags,input="\n".join(lines),text=True,capture_output=True,check=True)
    traces=[dict(net=p['net'],w=.124,pts=[[p['x'],p['y']],[s['x'],s['y']]],layer=p.get("layer",0))
            for p,s in zip(b['pads'],guides) if s is not p and s.get("layer",0)==p.get("layer",0)]
    vias=fixed.copy()
    for line in job.stdout.splitlines():
        i,w,*coords=line.split()
        net=nets[int(i)]
        path=[]
        for row in coords:
            u,v,j=row.split(",")
            j=int(j)
            if path and j!=k:
                if len(path)>1:traces.append(dict(net=net,w=float(w),pts=path,layer=k))
                via=dict(net=net,x=float(u),y=float(v),d=.36,drill=.18)
                if grid_path:via.update(lo=min(k,j),hi=max(k,j))
                vias.append(via)
                path=[]
            k=j
            path.append([float(u),float(v)])
        if len(path)>1:traces.append(dict(net=net,w=float(w),pts=path,layer=k))
    for line in job.stderr.splitlines():
        print(nets[int(line.split()[1])],line)
    if job.stderr.strip():raise ArithmeticError("Incomplete escape")
    vias=list({(v["x"],v["y"],v["net"],v.get("lo",0),v.get("hi",5)):v for v in vias}.values())
    if grid_path:
        for q in vias:q.update(d=.234,drill=.10,style="stacked filled microvias")
    b.update(routes=traces,vias=vias)
    print(len(b["parts"]),"components",len(pads),"lands",len(nets),"nets",len(traces),"routes",len(vias),"vias",flush=True)
    m=network(b)
    if extension:extension(b,m)
    edge=border(b,.195)
    for key,q in m.items():
        if not edge.contains(q):raise ValueError(key)
    if make_graph(m,b,True):raise ValueError("Copper")
    b['copper']=serialize(m)
    m=recover(b['copper'])
    if make_graph(m,b,True):raise ValueError("Export")
    return m


def reinforce(b,m,widths):
    for net,w in widths.items():
        for layer in sorted({k[0] for k in m if k[1]==net}):
            limit=unary_union([g for (l,n),g in m.items() if l==layer and n!=net]).buffer(.141,quad_segs=4)
            full=m[layer,net]
            x=border(b,.256)
            for r in b['routes']:
                if r['net']==net and r['layer']==layer:
                    tr=LineString(r["pts"]).buffer(w*.5,quad_segs=4).difference(limit).intersection(x)
                    for q in shapes(tr):
                        if full.intersects(q):full=full.union(q)
            m[layer,net]=full


def persist(b,path):
    path.write_text(json.dumps(b,ensure_ascii=False,separators=(",",":")),encoding="utf8")
