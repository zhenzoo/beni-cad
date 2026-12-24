from head_fixture import Fixture
from head_yaw import *
from build_module import group
from bc_panel import orient,socket
import clock_roll as cr
import numpy as np
import json

CASE="PDB_JX"
FINGERS="PDB_JX_Contacts"
TARGET="PCB_CPU_JB_Fingers"
def foot(b):
    p=next(p for p in json.loads((cr.C/"bc2.json").read_text("utf8"))["parts"] if p["ref"]=="JX")
    mold,_=socket(p,lambda *args:None)
    mold=orient(mold.mirror(O,Y))
    x=mold.BoundBox.XMin
    if abs(x+32.614)>.0001:raise ValueError(x)
    recess=box(x-.2,-12.461,20.117,-31.84,12.461,21.707)
    mold=mold.cut(recess)
    b.put(CASE,mold,"跨轴排线座","LCP_SOCKET","内腔注塑，端子预装，底面进线",["PDB_Carrier_Board","PDB_JX_Clamp"],"yaw_stator","soldered",
        layer=5,pitch=.416,reference="JX",count=60)
    fingers=[]
    path=[(x,21.558),(-32.095,21.558),(-32.025,21.472),(-32.025,20.07),(-31.941,19.733),(-31.939,19.689),
        (-32.011,19.482),(-31.923,19.443),(-31.818,19.702),(-31.818,19.764),(-31.915,20.092),
        (-31.915,21.509),(-32.047,21.662),(x,21.662)]
    for j in range(60):
        y=(29.5-j)*cr.GOLD
        a=[V(u,y-.068,z) for u,z in path]
        fingers.append(Part.Face(Part.makePolygon(a+a[:1])).extrude(Y*.136))
    b.put(FINGERS,fingers,"跨轴排线簧片","ENIG","冲压折弯，接触面选择性镀金",[CASE,"PDB_Leads"],"yaw_stator","soldered",
        pins=list(cr.BUSBAR),pitch_mm=cr.GOLD,gold_side="negative X")
    b.r.items[-2]["detail"].update(p)

def build(b):
    b.trace="BC.JX 60 terminals, CPU.JB ordered lanes. Beni ZH V1.1 E.1, +/-270 deg."
    b.assumption="Clock spring routing study. Copper and flex film drawn. ZIF contact force, installed twist, durability and high speed signalling need test."
    b.scope="Head_Yaw_Roll"
    foot(b)
    f=Fixture(b.d,b.r,group(b.d,"Head_Rotary_Ribbon",b.root))
    for seg,title,motion in [("Root","机身引入段",F),("Roll","卷绕补偿段","yaw_spiral"),("Port","出轴负侧",R),("Starboard","出轴正侧",R)]:
        f.motion=motion
        wires=cr.BUSBAR[30:] if seg=="Starboard" else cr.BUSBAR[:30] if seg=="Port" else cr.BUSBAR
        root="Flex_Roller"+seg
        for suffix,(v,i,pieces) in cr.bundle(seg).items():
            role,mat,thick,process={"Lanes":("信号导线","CU_ED",.012,"压延铜箔，中性面蚀刻"),"Base":("衬底","FPC_POLYIMIDE",.019,"定形压合"),"Seal":("覆膜","PI_ROLL_FILM",.019,"覆膜，端头让位")}[suffix]
            short=root+"_"+suffix
            if suffix=="Base":targets=[FINGERS,TARGET] if seg=="Root" else ["Head_Flex_RollerRoot_Base"]
            else:targets=["Head_"+root+"_Base"]
            f.web(short,title+" · "+role,mat,(v,i,pieces),process,targets,circuit_count=len(wires),order=list(wires),thickness_mm=thick,span=seg,
                reference="F1",kind="rotary_FPC",deformation="free length center spiral" if seg=="Roll" else "rigidized")
            ob=b.d.getObject("Head_"+short)
            ob.EvidenceScope=b.assumption
            b.r.items[-1].update(confidence=b.assumption,evidence=b.trace)
        print(seg,flush=True)
    b.checks["spiral"]=dict(length_mm=cr.BASE_LENGTH,stroke_deg=270.,pitch_mm=cr.P,width_mm=cr.WIDTH,lane_mm=cr.WIRE,
        thickness_mm=cr.THICK,turns=cr.ZERO/math.tau,ID=2*cr.INNER,OD=2*cr.OUTER)
