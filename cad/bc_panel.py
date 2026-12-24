from body_port import *
from leg_power import panel,perimeter,circle,block,land
from collections import defaultdict
from pathlib import Path
import time


@lru_cache(maxsize=1)
def outline_plane():
    board=rear_laminate()
    face=max((q for q in board.Faces if abs(q.CenterOfMass.x-PDB_BACK)<1.e-5),key=lambda q:q.Area)
    face=face.copy()
    face.translate(V(-PDB_BACK,0,0))
    face.rotate(O,Z,90)
    return face


def orient(q):
    s=q.copy()
    s.rotate(O,Z,-90)
    s.translate(V(PDB_X,0.,0.))
    return s


def slab(d,dy,h):
    frame=outline_plane().copy()
    frame.translate(V(0.,d,0.))
    wires=[frame.OuterWire]+[circle(-y,z,1.20,d) for y,z in PDB_MOUNTS]+h
    q=panel(wires[0],wires[1:],dy)
    if not q.isValid() or len(q.Solids)!=1:raise ArithmeticError(("board face",d,len(h),len(q.Solids)))
    return q


def active(p,l):
    return p.get("lo",0)<=l<p.get("hi",5)


def layer_parts(t,record):
    height=t["thickness"]
    y=-height+.024
    core=[]
    barrels=[]
    order=[]
    for l,w in enumerate(t["layers"]):
        rows=[]
        keys=[]
        for a in t["copper"]:
            if l!=a["layer"]:continue
            group=panel(perimeter(a["boundary"],y),[perimeter(b,y) for b in a["cutouts"]],w)
            if not group.isValid():raise ValueError(("bad island",l,a["net"]))
            rows.append(group)
            keys.append(a["net"])
        record("L"+str(l+1),"第 "+str(l+1)+" 层铜箔",compound(rows),"CU_ED","图形蚀刻，按网络分区",layer=l+1,nets=keys,thickness=w)
        y+=w
        if l==len(t["layers"])-1:break
        delta=t["stack_daylight"][l]
        taps={(q["x"],q["y"]):q for q in t["vias"] if active(q,l)}
        holes=[]
        for (x,z),p in taps.items():
            r=p["drill"]*.5
            holes.append(circle(x,z,r,y))
            barrels.append(cylinder(x,z,r,y,y+delta))
            order.append((l+1,p["net"],x,z,2*r))
        core.append(slab(y,delta,holes))
        y+=delta
    if abs(y+.024)>1.e-6:raise ValueError("stack")
    record("Substrate","六层配电板芯与半固化片",compound(core),"PCB_GLASS","多次层压，三点定位螺钉压紧",
           joint="fastener_bolted",outline=PDB_CONTOUR,mounts=PDB_MOUNTS,core=t["stack_daylight"],height=height)
    record("Blind_Vias","盲埋孔与导通柱",compound(barrels),"CU_ED","激光开孔，镀铜填孔，逐层叠孔",nets=order)
    coats=[]
    for side,d in [(0,-height),(5,-.024)]:
        pads=[perimeter(land(q,.029),d) for q in t["pads"] if q["layer"]==side]
        coats.append(slab(d,.024,pads))
    record("Soldermask","双面炭黑阻焊",compound(coats),"SOLDER_BLACK","感光油墨，焊盘双侧开窗",thickness=.024,relief=.029)


def smt(t,record):
    total=t["thickness"]
    wet=[]
    leads=[]
    gilt=[]
    dat=[]
    tabs=[]
    for p in t["pads"]:
        y=-total if p["layer"]==0 else 0.
        def on(shape):
            if p["layer"]==5:shape=shape.mirror(O,Y)
            shape.translate(V(0.,y,0.))
            return shape
        k=p["ref"]
        if p["kind"] in ("test","terminal") or k.startswith("C_"):
            gilt.append(on(section(land(p),.016,.024)))
            if p["kind"]=="terminal":
                tabs.append(on(section(land(p,-.016),-.095,.016)))
            continue
        wet.append(on(section(land(p,-.009),-.070,.024)))
        dat.append((k,p["pin"],p["net"],p["layer"]))
        if k[0] in "UQ" or k.startswith(("JF","JC","JX")):
            leads.append(on(section(land(p,-.021),-.146,-.070)))
    record("Joints","回流焊锡",compound(wet),"SAC305","钢网与焊盘对正，回流后润湿",pads=dat,height=.094)
    record("Leads","芯片引脚与底部散热盘",compound(leads),"TIN_PLATE","铜基预镀锡，四边引出",pins=len(leads))
    record("External_Pads","测试点与裸露地铜",compound(gilt),"ENIG","露铜区镍金防氧化",pads=len(gilt))
    record("Attachment","插刀脚与功率线焊料",compound(tabs),"SAC305","锡膏回流，线端补焊",pads=len(tabs))


def passive(a,attach):
    x,z,s,h,t=[a[k] for k in ("u","v","du","dv","height")]
    front=-t-.07
    vertical=a["angle"]==90
    w=(h if vertical else s)
    breadth=(s if vertical else h)
    depth=min(.51,w*.194)
    resist=a["ref"].startswith("R")
    gap=.024 if resist else .048
    width=breadth-.042
    core=block(x,z,width if vertical else w-2*depth,w-2*depth if vertical else width,front+gap,-.108)
    core=round_edges(core,min(.048,t*.117),lambda e:abs(e.tangentAt(0).dot(Z if vertical else X))>.9999)
    for sgn in [-1,1]:
        inc=sgn*(w-depth)*.5
        terminal=block(x+(0. if vertical else inc),z+(inc if vertical else 0.),breadth if vertical else depth,depth if vertical else breadth,front,-.07)
        attach.append(round_edges(terminal,min(.043,t*.1),lambda e:abs(e.tangentAt(0).dot(Z if vertical else X))>.9999))
    return core,"METAL_FILM" if resist else "SMD_MLCC"


def polymer(p,emit):
    x,z,w,h,t=[p[k] for k in ("u","v","du","dv","height")]
    foot=block(x,z,w,h,-.72,-.286)
    foot=round_edges(foot,.48,lambda e:abs(e.tangentAt(0).dot(Y))>.999)
    terminals=[block(x+k*3.09,z,1.08,1.30,-.286,-.07) for k in (-1,1)]
    emit("Tabs","压铆端子",compound(terminals),"TIN_PLATE")
    emit("Base","绝缘底座",foot,"LCP_SOCKET")
    can=cylinder(x,z,3.267,-.07-t,-.72)
    can=round_edges(can,.164)
    groove=ring(x,z,3.39,3.073,-1.78,-1.48)
    can=can.cut(groove)
    relief=box(x-2.442,-t-.135,z-.053,x+2.442,-t+.032,z+.053)
    line=box(x-.053,-t-.135,z-2.442,x+.053,-t+.032,z+2.442)
    can=can.cut(relief.fuse(line))
    band=ring(x,z,3.292,3.267,-t+.193,-2.029)
    emit("Film","电容封套",band,"PC_ABS_CHARCOAL")
    return can,"AL_CURRENT"


def socket(p,emit):
    x,z,w,h,t=[p[k] for k in ("u","v","du","dv","height")]
    shape=block(x,z,w,h,-t-.07,-.146)
    access=block(x,z-h*.332,w-1.22,h*.597,-1.227,-.657)
    top=block(x,z-h*.183,w+.222,.876,-t-.34,-t+.241)
    keeper=block(x,z-h*.183,w-.06,.845,-t-.221,-t+.241)
    keeper=round_edges(keeper,.104,lambda e:abs(e.tangentAt(0).dot(X))>.996)
    emit("Clamp","排线翻盖压片",keeper,"BLACK_ALU")
    return shape.cut(access).cut(top),"LCP_SOCKET"


def components(t,record):
    caps=[]
    for p in t["parts"]:
        ref=p["ref"]
        if ref.startswith("J") and p["pkg"] not in ("zif","fpc"):continue
        tag=p["label"]
        def submit(s):
            if p["layer"]==5:return s.mirror(O,Y)
            q=s.copy()
            q.translate(V(0.,-t["thickness"],0.))
            return q
        def emit(k,cn,q,m):
            record(ref+"_"+k,ref+cn,submit(q),m,"器件预装",reference=ref,layer=p["layer"])
        typ=ref[0]
        if typ=="C" and tag=="100u":
            q,m=polymer(p,emit)
        elif typ in "CR":
            buf=[]
            q,m=passive(p,buf)
            caps.extend(submit(s) for s in buf)
        elif typ in "UQ":
            x,z,w,h,a=[p[k] for k in ("u","v","du","dv","height")]
            q=block(x,z,w,h,-a-.07,-.146)
            q=round_edges(q,.105,lambda e:abs(e.tangentAt(0).dot(Y))>.997)
            sign=-1 if p["layer"]==5 or p["pkg"]=="SOT23-5" else 1
            q=q.cut(cylinder(x-w*.5+.366,z+sign*(h*.5-.374),.158,-a-.15,-a+.005))
            m="IC_PACKAGE"
        elif typ=="J":
            q,m=socket(p,emit)
        elif typ=="T":
            x,z,w,h,a=[p[k] for k in ("u","v","du","dv","height")]
            q=block(x,z,w,h,-a-.07,-.283)
            q=round_edges(q,.44,lambda e:abs(e.tangentAt(0).dot(Y))>.997)
            q=round_edges(q,.168,lambda e:e.BoundBox.YMax<-a-.062)
            tabs=[block(x+i*2.483,z,1.93,4.218,-.283,-.07) for i in (-1,1)]
            emit("Lands","屏蔽电感焊脚",compound(tabs),"TIN_PLATE")
            m="FERRITE_MN"
        else:raise ValueError(ref)
        record(ref,tag+" · "+p["pkg"],submit(q),m,"按库封装布件，回流焊",**p)
    record("Terminations","阻容器件端电极",compound(caps),"TIN_PLATE","镍底镀锡",count=len(caps))


def install(b,path):
    board=json.loads(path.read_text("utf8"))
    b.catalog.boards[PDB]=dict(board_id=PDB,plane="YZ",origin_local_mm=[PDB_X,0,0],
        orientation="u=-Y, v=Z, positive depth along X",motion="board",mount=RECEIVER,theme="dark",
        status=BC_SCOPE,sources=BC_SOURCE,**board)
    def record(k,txt,obj,mat,process,**data):
        key=PDB if k=="Substrate" else "PDB_"+k
        if "joint" not in data:data["joint"]="soldered" if "ref" in data else "laminated"
        fixed(b,key,orient(obj),txt,mat,process,[RECEIVER] if key==PDB else [PDB],**data)
        if k in ("Substrate","Soldermask","L1","L6","Blind_Vias","Joints","Terminations"):
            print("BC2",k,len(obj.Solids),flush=True)
    layer_parts(board,record)
    smt(board,record)
    components(board,record)
