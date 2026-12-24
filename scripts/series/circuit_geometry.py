from __future__ import annotations
from collections import defaultdict
import base64
import json
import math
import zlib

import numpy as np
import shapely as shape
from shapely.geometry import Point, LineString, box

from exhibits import HERE, ROOT, Inserts, digest, ensure, read
from studio_render import tr, axis_angle
import revision_geometry as rev

ASSETS=ROOT/"docs/assets/engineering"
SOURCE=ROOT/"deliveries/prototype"
SUB=SOURCE/"compute"
X=SUB/"platform"
IFACE=SOURCE/"interfaces"
SOLIDS=ASSETS/"A13/solids.json"
ART=ASSETS/"A13/artwork.json"
JF=ASSETS/"jf27"
CENTER={"JF27":(12.,40.,78.),"Map18":(-110.,-79.,1.),"SenseC":(-110.,-141.,1.),"X5Bench":(-110.,-230.,1.)}
METAL={
    "carbon":("303e46",.12,.39),"housing":("494647",.12,.44),"shell":("cad6dd",.8,.3),
    "contact":("ecc084",.8,.31),"ceramic":("a48566",.15,.38),"tin":("b8c6c8",.78,.31),
    "ink":("deeae0",.06,.49),"wire":("3c9990",.4,.38),"land":("efbc72",.72,.33),
    "mask":("126354",.18,.37),"taper":("c09358",.58,.26),"old":("c09358",.58,.26)
}


def js(path,prefix):
    name,eq,raw=path.read_text("utf8").partition("=")
    ensure(eq and name.strip()==prefix,path)
    return json.loads(raw.strip().rstrip(";"))


def sources():
    extra=[ROOT/k for k in sorted(set(read(SOLIDS)["sources"])|set(read(ART)["sources"]))]
    return list(dict.fromkeys([*rev.references(),*extra,SOLIDS,ART,HERE/"circuit_geometry.py",
        HERE/"circuit_records.py",HERE/"circuit_graphics.py",ROOT/"cad/pilot_circuits.py",
        JF/"diagnostics.json",JF/"kicad.pdf",JF/"librepcb.pdf",X/"device/pins.csv",
        X/"verification/power.json",X/"verification/copper.json",X/"verification/baseline.json",
        X/"verification/board.json",IFACE/"SenseC/SenseC.pdf",IFACE/"SenseC/simulation/simulation.json",
        IFACE/"Map18/Map18.pdf",
        ASSETS/"compute/links.js",SUB/"peripherals/graph.json",SUB/"peripherals/simulation.json",
        SUB/"peripherals/model-bom.csv",rev.FIELD/"handoff-data.js",
        *(ROOT/"scripts/eda"/(n+".py") for n in ("film_artwork","x5_layout","x5_artwork","copper","port_design",
           "kicad","libre","compare","peripheral_review","peripheral_signal","port_solve","x5_balance","handoff"))]))


def chip(c):
    return (np.array(list(bytes.fromhex(c)),float)/255)**2.2


def verify_source(rows):
    for rel,key in rows["sources"].items():
        file=ROOT/rel
        ensure(file.resolve().is_relative_to(ROOT) and digest(file)==key,"board input "+rel)


def coupon():
    c=js(JF/"data.js","window.jf27")["cases"]["reference"]
    return dict(size=c["box"][:2],top=c["box"][2],ink=[],before=[],
                pads=[dict(ref=k,pin=str(i),net=n,x=x,y=y,w=w,h=h,ratio=0,kind="smd",shape="rect",hole=None)
                      for x,y,k,i,n,_,w,h in c["pads"]],
                tracks=[["F.Cu",net,[x,y,u,v,w]] for x,y,u,v,net,_,w,_ in c["lines"]])


def frame(o,name,q):
    a,b=q["size"]
    direction=1 if name=="JF27" else -1
    return tr(*(o+np.array(CENTER[name])))@axis_angle((0,0,1),direction*math.pi/2)@tr(-a/2,-b/2,-q["top"])


def copper(trace,res=7):
    x,y,u,v,w=trace
    return (Point(x,y) if x==u and y==v else LineString([(x,y),(u,v)])).buffer(w/2,quad_segs=res)


def pad(p):
    x,y,w,h=[p[k] for k in ("x","y","w","h")]
    r=min(w,h)*(.5 if p["shape"] in ("oval","circle") else p["ratio"])
    a,b=w*.5-r,h*.5-r
    if r==0:
        region=box(x-a,y-b,x+a,y+b)
    elif min(a,b)<1.e-6:
        region=copper([x-a,y-b,x+a,y+b,2*r],10)
    else:
        region=box(x-a,y-b,x+a,y+b).buffer(r,quad_segs=5)
    if p["hole"]:
        region=region.difference(copper(p["hole"],12))
    return region


def faces(items,z,reverse=False):
    region=shape.union_all(items,grid_size=.0001)
    triangles=shape.constrained_delaunay_triangles(region)
    ensure(not triangles.is_empty and abs(triangles.area-region.area)<.00001,"trace fill")
    a=shape.get_coordinates(triangles).reshape(-1,4,2)[:,:3]
    v=np.column_stack((a.reshape(-1,2),np.full(a.shape[0]*3,z)))
    f=np.arange(len(v),dtype=np.int32).reshape(-1,3)
    n=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])[:,2]
    turn=n>0 if reverse else n<0
    f[turn]=f[turn,::-1]
    return v,f,np.broadcast_to((0.,0.,-1. if reverse else 1.),v.shape)


def etch(board,q):
    patches=defaultdict(list)
    drills=[copper(p["hole"],12) for p in q["pads"] if p["hole"]]
    void=shape.union_all(drills)
    def group(net):
        if board=="X5Bench" and not net.startswith("P"):
            return net if net in ("GND","VBUS","UART_RX","UART_TX") else "io"
        return net if len(net)<11 else "io"
    for p in q["pads"]:
        if p["kind"]=="np_thru_hole":
            continue
        tag=group(p["net"])
        patches["pad."+tag,"land",.035].append(pad(p))
        if p["hole"]:
            patches["under."+tag,"land",-.035].append(pad(p))
    for mode in ("tracks","before"):
        for side,net,row in q[mode]:
            top=side=="F.Cu"
            ensure(top or side=="B.Cu",side)
            typ="wire"
            if board=="X5Bench" and net.startswith("P") and net[1:].isdigit():
                typ="taper" if mode=="tracks" else "old"
            if board=="JF27" and net=="T14":
                ensure(row[:4]==[10.,4.,10.,12.],"test line")
            d=copper(row)
            if drills:
                d=d.difference(void)
            patches[("route." if top else "back.")+group(net),typ,.028 if top else -.028].append(d)
    if q["ink"]:
        patches["print","ink",.055]=[copper(r,3) for r in q["ink"]]
    for (name,material,h),items in sorted(patches.items()):
        yield name,material,faces(items,(q["top"] if h>0 else 0.)+h,h<0)


def attach(g):
    rev.attach(g)
    solids=read(SOLIDS)
    foil=read(ART)
    for section in (solids,foil):
        verify_source(section)
    g.art13=boards=foil["boards"]
    boards["JF27"]=coupon()
    ensure(set(CENTER)==set(boards)=={r["board"] for r in solids["groups"]},"board coverage")
    o=g.origin12[:3,3]
    g.poses13=poses={k:frame(o,k,v) for k,v in boards.items()}
    g.ledger13=register={}
    add=Inserts(g)
    def place(board,ref,mat,points,tri,normals=None):
        key="Film."+board+"."+ref+"."+mat
        register[key]=(board,ref,mat)
        add.add(key,"Battery_Bay_Housing",points,tri,poses[board],chip(METAL[mat][0]),normals)
    for row in solids["groups"]:
        raw=zlib.decompress(base64.b64decode(row["data"],validate=True))
        n=row["n"]
        points=np.frombuffer(raw,"<f4",3*n).reshape(-1,3)
        f=np.frombuffer(raw,"<u4",offset=12*n).reshape(-1,3)
        ensure(len(f)==row["m"] and f.max()<n and np.isfinite(points).all(),row["ref"])
        place(row["board"],row["ref"],row["surface"],points,f)
    for name,art in boards.items():
        for ref,mat,mesh in etch(name,art):
            place(name,ref,mat,*mesh)
    add.apply()
    for key,(board,ref,mat) in register.items():
        idx=g.lookup[key]
        g.coats[idx]=[*METAL[mat][1:],.32 if mat=="mask" else .08,0.]
        g.rows[idx]["material_key"]="FILM_"+mat
        if ref=="Base":
            v=g.local[idx]
            q=boards[board]
            ensure(np.allclose(v,[[0.,0.,0.],[*q["size"],q["top"]]],atol=.003),key)
