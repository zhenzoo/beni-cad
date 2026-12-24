import sys
import json
import os
import math
import cv2
import numpy as np
from pathlib import Path
from itertools import combinations
import shapely as sh
from shapely.geometry import Point,box,LineString,Polygon
from shapely.ops import unary_union
from collections import defaultdict,Counter
import hashlib
import subprocess
import argparse
import time
from head_floorplan import SOURCE,CIRCUITS,V3,V,G,IO,OUTPUT,fit,envelope
from board_router import border
from laminate import shapes

OUT=SOURCE/"routed"
RAW=SOURCE/"head_floorplan.json"
GRID=20
CLEAR=.070
WIDTH=.075
VIA=.159
HOLE=.075
ISLAND=.080
GND="GND"
CAP={"GND":.45,"PACK":1.04,"HEAD_5V":.864,"HEAD_3V3":.673,"3V3":.34,"V5":.489,"IO_1V8":.471,
     "DDR_1V1":.554,"SOC_0V8":.623,"BPU_0V8":.623,"CORE_0V8":.623,"A3_CORE":.605,"A3_DSP":.532,
     "LP5H":.457,"LP5L":.414,"LP5Q":.425,"LP5A":.308,"ISP_IO":.281,"AV_2V8":.256,"DV_1V2":.31,"A3_AUX":.28,
     "SP_A":.325,"SP_B":.325,"PA_B":.43,"PA_LX":.57,"V_CORE":.32,"AVDD13":.32,"U1V2":.32,"SW_RF":.42,"SW_CORE":.42}
CAP.update({"LX"+str(i):.733 for i in range(1,6)})
CAP.update({"SW"+str(i):.465 for i in range(1,8)})

def stack(c):
    k=c["id"]
    if k in ("CPU","ISP"):planes=[1,4,7,10];n=12
    elif k in ("Sensor","Yaw"):planes=[1,6];n=8
    elif k in ("UWB","Encoder"):planes=[1,4];n=6
    else:planes=[1,2];n=4
    t=c["thickness"]
    mask=.017
    copper=[.026]+[.014]*(n-2)+[.026]
    if k=="Yaw":copper=[.035,.018,.035,.018,.018,.035,.018,.035]
    if k=="Encoder":copper=[.035,.018,.035,.035,.018,.035]
    pitch=.059 if n>=8 else (.056 if t<.6 else .079)
    center=t-2*mask-sum(copper)-pitch*(n-2)
    die=[pitch]*(n-1)
    die[n//2-1]=round(center,6)
    if min(die)<.05:raise ValueError((k,die))
    start=t*.5-mask
    zz=[]
    for i,z in enumerate(copper):
        zz.append(round(start-z*.5,6))
        start-=z+(die[i] if i+1<n else 0.)
    if abs(start+t*.5-mask)>1.e-5:raise ValueError("thickness")
    c.update(layers=copper,stack_daylight=die,foil_z=zz,planes=planes,channels=[i for i in range(n) if i not in planes],
             process={"mask":mask,"mask_expansion":.03,"foil":"ED copper, filled planarized vias","prep":"FR4 high Tg prepreg, nominal",
                      "surface":"ENIG","Ni":.004,"Au":.00008,"BGA":"reflow, modelled standoff","stencil":.08,
                      "paste":"SAC305 type 5, windowed exposed pad","backing":"adhesive restraint for wire connections",
                      "scope":"Candidate stack. HDI sequential lamination, aspect ratio, yield, impedance and thermal qualification require fabricator review."})
    for p in c["pads"]+c["parts"]:
        if p["layer"] not in (0,5):raise ValueError("unexpected face")
        if p["layer"]==5:p["layer"]=n-1

def nt(q):return q["ref"]+"."+str(q["pin"])
def gr(x):return round(x*GRID)
def mm(x):return round(x/GRID,5)
def anchor(p):
    x,y=p['x'],p["y"]
    if p['kind']=='acoustic':x-=.65
    if p["ref"].startswith("AN") and p["ref"]!="ANTB":y-=math.copysign(.98,y)
    return gr(x),gr(y)

def special(p):
    return p['kind'] in ('round','test','acoustic')

def land_shape(p):
    x,y=p["x"],p["y"]
    if p.get("diamond"):
        a=p["w"]*math.sqrt(.5)
        return Polygon([(x+a,y),(x,y+a),(x-a,y),(x,y-a)])
    if p.get("corner_clip"):
        u,v=p["corner_clip"]
        return Polygon([(x+.18*u,y+.105*v),(x-.18*u,y+.105*v),(x-.18*u,y+.075*v),(x,y-.105*v),(x+.18*u,y-.105*v)])
    if p.get("notches"):return envelope(p,False).difference(unary_union([box(*a) for a in p["notches"]]))
    if p["kind"]=="cross":return unary_union([envelope(p,False),box(x-.75,y-2.3,x+.75,y+2.3)])
    if p["kind"]=="acoustic":return Point(x,y).buffer(.8125,quad_segs=20).difference(Point(x,y).buffer(.5125,quad_segs=20))
    if p["ref"].startswith("AN") and p["ref"]!="ANTB":return Point(x,y).buffer(1.34,quad_segs=20).difference(Point(x,y).buffer(.56,quad_segs=20))
    return envelope(p,False)

def stubs(b):
    a=defaultdict(list)
    for p in b["pads"]:
        if p["net"]==GND:continue
        x,y=anchor(p)
        a[p["net"]].append((x,y,0 if p['layer']==0 else len(b["channels"])-1,nt(p)))
    return a

def segments(pts):
    if len(pts)<2:return []
    v=np.array([p[:3] for p in pts],dtype=float)
    v[:,2]*=8.6
    d=np.linalg.norm(v[:,None,:]-v[None,:,:],axis=-1)
    used=[0]
    todo=set(range(1,len(v)))
    out=[]
    while todo:
        avail=sorted(todo)
        cost=d[np.ix_(used,avail)]
        i,j=np.unravel_index(cost.argmin(),cost.shape)
        a,r=used[i],avail[j]
        out.append((pts[a],pts[r],float(cost[i,j])))
        todo.remove(r)
        used.append(r)
    return out

def order(n):
    if n.startswith(("RF_","WF0","WF1","BT_F","ANT","CLK+","CLK-","D0+","D0-","D1+","D1-","D2+","D2-","D3+","D3-","XUSB")) or n in ("LC+","LC-","RC+","RC-","RD+","RD-","LD+","LD-","MCLK"):return 0
    if n.startswith(("D4_","D5_","MMC_","SD_","IM_","FCLK","REF","X32","X38","SW","LX")):return 1
    if n in CAP:return 3
    return 2

def problem(b,front,protect_returns=False):
    k=b["id"]
    net_names=[None]+list(dict.fromkeys(p["net"] for p in b["pads"]))
    ids={n:i for i,n in enumerate(net_names)}
    width,height=[int(math.ceil(b[t]*10.))*2+31 for t in ("width","height")]
    field=np.zeros((height,width),dtype='uint8')
    def paint(loop,v=0):
        coords=np.array(loop.coords)
        scale=10
        pts=np.rint((coords*GRID+np.array((width//2,height//2)))*scale).astype('int32')
        pts=np.rint(pts/scale).astype('int32')
        cv2.fillPoly(field,[pts],v)
    edge=border(b,.362)
    for q in shapes(edge):
        paint(q.exterior,255)
        for cut in q.interiors:paint(cut)
    for a in b.get("keepout",[]):
        u,v,r,t=a["bounds"]
        paint(box(u-.142,v+.822,r+.142,t+.121).exterior)
    for x,y,r in b.get("acoustic",[]):paint(Point(x,y).buffer(r+.202).exterior)
    for x,y,r in b.get("radio_holes",[]):paint(Point(x,y).buffer(r+.174).exterior)
    file=k+".grid"
    field.tofile(str(OUT/file))
    blocks=[]
    zlen=len(b["channels"])
    ground=[]
    for p in b["pads"]:
        n=p["net"]
        layer=0 if p["layer"]==0 else zlen-1
        x,y=anchor(p)
        blocks.append([ids[n],layer,layer,p["x"],p["y"],p["w"],p["h"],int(special(p))])
        if p["kind"]=="cross":blocks.append([ids[n],layer,layer,p["x"],p["y"],1.5,4.6,0])
        if n==GND:
            l=p["layer"]
            positions=[(mm(x),mm(y))]
            if p['ref']=="ANTB":
                positions=[(p["x"],21.01)]
                blocks.append([ids[GND],0,0,p["x"],21.47,.398,1.13,0])
            if p["kind"]=="cross":
                positions=[(p["x"]+s,p["y"]+t) for t in (-1.,0.,1.) for s in (-1.,0.,1.)]+[(p["x"],p["y"]+s*2.) for s in [-1,1]]
            if p["kind"]=="thermal":
                m=math.floor(min(p['w'],p["h"])*.48)
                positions=[(p["x"]+s*.792,p["y"]+t*.792) for t in range(-m,m+1) for s in range(-m,m+1)]
            for u,v in positions:
                other=b["planes"][0 if not l else -1]
                ground.append(dict(net=GND,x=round(u,5),y=round(v,5),lo=min(l,other),hi=max(l,other),role="return"))
        elif not n.startswith("OPEN_"):
            blocks.append([ids[n],1,zlen-2,mm(x),mm(y),VIA,VIA,1])
    locations=[(x,y) for x,y,r in b["holes"] if r>.72]
    for u,v in locations:
        for angle in np.linspace(0.,2.*math.pi,8,endpoint=False):
            x,y=mm(gr(u+1.747*math.cos(angle))),mm(gr(v+1.747*math.sin(angle)))
            if b.get("stitch_clear") and min(Point(x,y).distance(land_shape(p)) for p in b["pads"])<b["stitch_clear"]:continue
            if k=="Encoder":
                x,y=mm(gr(14.38*math.cos(angle))),mm(gr(14.38*math.sin(angle)))
                if min(Point(x,y).distance(land_shape(p)) for p in b["pads"])<.333:continue
            if border(b,.413).contains(Point(x,y)) and not any(box(*a["bounds"]).buffer(.15).contains(Point(x,y)) for a in b.get("keepout",[])):
                blocks.append([ids[GND],0,zlen-1,x,y,.328,.328,1])
                ground.append(dict(net=GND,x=x,y=y,lo=0,hi=len(b["layers"])-1,role="stitch",d=.328,drill=.166))
    if not ground or not any(p["role"]=="stitch" for p in ground):
        pts=[]
        for x in b.get("stitch_x",[-3.712,3.712]):
            for y in b.get("stitch_y",[-2.876,2.876]):
                q=Point(x,y)
                if not border(b,.258).contains(q):continue
                if min(q.distance(land_shape(p)) for p in b["pads"])<.361:continue
                pts.append((x,y))
        if not pts:raise ValueError("no stitch")
        for x,y in pts:
            blocks.append([ids[GND],0,zlen-1,x,y,.276,.276,1])
            ground.append(dict(net=GND,x=x,y=y,lo=0,hi=len(b['layers'])-1,role="stitch",d=.276,drill=.138))
    if protect_returns:
        for v in ground:
            if v["role"]=="return":
                face=zlen-1 if v["lo"] else 0
                blocks.append([ids[GND],face,face,v["x"],v["y"],VIA,VIA,1])
    pairs=[]
    for n,pts in stubs(b).items():
        for a,r,d in segments(pts):pairs.append([order(n),d,n,a,r])
    def rank(q):
        z,d,n,a,r=q
        if n in front:return (-1,front.index(n),d)
        return (z,d,n)
    pairs.sort(key=rank)
    rows=[[width,height,zlen,WIDTH,CLEAR,VIA],[file],[len(blocks)],*blocks,[len(pairs)]]
    for z,d,n,a,r in pairs:rows.append([ids[n],*a[:3],*r[:3],min(z,2)])
    code='\n'.join(' '.join(map(str,row)) for row in rows)
    return code,net_names,pairs,ground

def copper_paths(b,front,protect_returns=False):
    data,names,seq,ground=problem(b,front,protect_returns)
    engine=SOURCE/"head_escape.exe"
    t=time.time()
    job=subprocess.run([str(engine)],input=data,text=True,capture_output=True,cwd=OUT)
    elapsed=round(time.time()-t,2)
    print(b["id"],len(seq),"connections",elapsed,"s",job.returncode,flush=True)
    if job.returncode:raise RuntimeError(job.stderr[:500])
    faults=[]
    for msg in job.stderr.splitlines():
        if msg.startswith("miss "):
            i=int(msg.split()[1])
            z,d,n,a,r=seq[i]
            faults.append(dict(i=i,net=n,source=a,dest=r))
    if faults:
        print("misses",len(faults),[(q["net"],q["source"][3],q["dest"][3]) for q in faults[:14]],flush=True)
        (OUT/(b["id"]+".fails")).write_text(json.dumps(faults,indent=1),encoding="utf8")
        return faults
    if len(seq)!=len(job.stdout.splitlines()):raise ValueError(("rows",b['id']))
    b["routes"]=[]
    spans=defaultdict(list)
    def add(n,x,y,l0,l1):
        spans[n,x,y].append([min(l0,l1),max(l0,l1)])
    for s,pair in zip(job.stdout.splitlines(),seq):
        idx,*path=s.split()
        n=names[int(idx)]
        if n!=pair[2]:raise ValueError("net order")
        vertices=[]
        k=-1
        for point in path:
            x,y,z=map(int,point.split(","))
            x,y=mm(x),mm(y)
            l=b["channels"][z]
            if vertices and k!=l:
                if vertices[-1]!=[x,y]:raise ValueError("via origin")
                if len(vertices)>1:b["routes"].append(dict(net=n,w=WIDTH,pts=vertices,layer=k))
                add(n,x,y,k,l)
                vertices=[]
            k=l
            vertices.append([x,y])
        if len(vertices)>1:b["routes"].append(dict(net=n,w=WIDTH,pts=vertices,layer=k))
    vias=ground
    for (n,x,y),a in spans.items():
        q=[]
        for i,j in sorted(a):
            if q and q[-1][1]>=i:q[-1][1]=max(q[-1][1],j)
            else:q.append([i,j])
        for lo,hi in q:vias.append(dict(net=n,x=x,y=y,lo=lo,hi=hi,role="fanout"))
    for v in vias:
        if "d" not in v:v.update(d=VIA,drill=HOLE)
        v["technology"]="plated through" if v['role']=="stitch" else "filled stacked"
    b["vias"]=vias
    b["front"]=front
    b["elapsed"]=elapsed
    return []

def target(k):return OUT/(k+".geometry.json")
def run(k,refresh=False):
    OUT.mkdir(exist_ok=True,parents=True)
    b=json.loads(RAW.read_text("utf8"))[k]
    errors=fit(b)
    if errors:raise ValueError(errors[:4])
    tag=hashlib.sha256(json.dumps(b,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    if target(k).exists() and not refresh:
        a=json.loads(target(k).read_text("utf8"))
        if a.get("sha")==tag:return a
    b["sha"]=tag
    stack(b)
    front=["D5_WCK0_c_B","D5_RDQS1_t_B"] if k=="ISP" else []
    seen=set()
    for turn in range(4):
        errors=copper_paths(b,front)
        if not errors:break
        latest=list(dict.fromkeys(q["net"] for q in errors))
        if tuple(latest) in seen:raise RuntimeError((k,latest[:8]))
        seen.add(tuple(latest))
        front=list(dict.fromkeys(latest+front))
    if errors:raise RuntimeError("incomplete")
    print(k,len(b["routes"]),"routes",len(b["vias"]),"vias")
    target(k).write_text(json.dumps(b,ensure_ascii=False,separators=(",",":")),encoding="utf8")
    return b

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument("cards",nargs="*")
    p.add_argument("--refresh",action="store_true")
    a=p.parse_args()
    for k in a.cards or list(json.loads(RAW.read_text("utf8"))):run(k,a.refresh)
