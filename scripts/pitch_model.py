from drive_fit import WORK
from assembly_sources import *
from kinematics import DRIVE,closure,L1,L2,ARM_R,LOWER_TRIM,SPRING_PIVOT,SPRING_PRELOAD,SPRING_RATE,PIN_SPAN,wheel_center,KNEE_LIMITS
from axis_ratio import RATIO,ZR,ZP,pin_pos,ROLES
from drive_limits import motor,hardware,operating
import casadi as ca
import math
from functools import lru_cache
from scipy.optimize import root
from xml.etree import ElementTree as ET

G=9.80665
MOTOR_NAMES=["Hip","Knee","Wheel"]
H=STAND_HIP
K=STAND_KNEE
ROOT_ASSET=ROOT/"reference/repos/Open-Beni/assets/beni_base"
LIMITS={r.get("name"):{k:float(v) for k,v in r.find("limit").attrib.items()} for r in ET.parse(ROOT_ASSET/"urdf/beni.urdf").iter("joint") if r.find("limit") is not None}
LOSS={r.get("name"):float(r.get("frictionloss",0.)) for r in ET.parse(ROOT_ASSET/"mjcf/beni.xml").iter("joint")}
THR=np.array([LIMITS[x]["effort"] for x in ("L1","L2","LW")])
VEL=np.array([LIMITS[x]["velocity"] for x in ("L1","L2","LW")])
DRAG=np.array([LOSS[x] for x in ("L1","L2","LW")])
CROLL=.013
RHO=1.204
CDA=.026
def pose(t):
    return ca.vertcat(ca.horzcat(ca.cos(t),-ca.sin(t)),ca.horzcat(ca.sin(t),ca.cos(t)))
def rot(t):
    c,s=math.cos(t),math.sin(t)
    return np.array([[c,-s],[s,c]])
def center(h,k):return np.array(wheel_center(h,k))*.001

def reduce_parts(tire="standard",nominal=None):
    raw=get(TAPE/"pieces.json")
    parts={k:r for k,r in raw["parts"].items() if active(k,tire)}
    if any(parts[k+"_"+s]["role"]!=v for k,v in ROLES.items() for s in MIRROR):
        raise RuntimeError("assembly joint map")
    mass=sum(r["g"] for r in parts.values())*.001
    scale=1. if nominal is None else nominal/mass
    clusters={}
    for g in sorted({r["family"] for r in parts.values()}):
        pick=[r for r in parts.values() if r["family"]==g]
        m=np.array([r["g"] for r in pick])*.001*scale
        pos=np.array([r["mid_mm"] for r in pick])[:,[0,2]]*.001
        c=np.average(pos,axis=0,weights=m)
        p=c.copy()
        if g=="tread":p=center(H,K)
        if g=="pinion":p=np.array(DRIVE.axis)*.001
        if g=="sun":p=np.zeros(2)
        if g.startswith("planet"):p=rot(H)@np.array(pin_pos(int(g[-1])-1))*.001
        J=m@(np.sum((pos-p)**2,axis=1)+np.array([r["rad2_mm2"] for r in pick])*1.e-6)
        clusters[g]=dict(kg=m.sum(),center_m=p,com_m=c,I_kgm2=J)
    if abs(sum(v["kg"] for v in clusters.values())-mass*scale)>1.e-9:raise ArithmeticError("links")
    box=np.array([r["bound"] for r in parts.values()])
    cg=sum(np.array(r["mid_mm"])*r["g"] for r in parts.values())/mass*1.e-3
    return dict(groups=clusters,count=len(parts),total_kg=mass*scale,base_kg=mass,density_scale=scale,center_mm=cg,
                extent_mm=box[:,3:].max(0)-box[:,:3].min(0),high_mm=box[:,5].max(),
                tire=tire,source=sha(TAPE/"pieces.json"))
def layout(u,tire="standard"):
    pitch,h,b=u[:3]
    y=rot(pitch+h)@np.array([-.070,0.])
    w=y+rot(pitch+h+b)@np.array([0.,-.075])
    return y,w
def elastic(b):
    arm=pose(b+LOWER_TRIM)@ca.DM([0.,-ARM_R])
    sep=arm+ca.DM([-L1-SPRING_PIVOT[0],-SPRING_PIVOT[1]])
    length=ca.norm_2(sep)
    energy=.5*SPRING_RATE*(SPRING_PRELOAD+PIN_SPAN-length)**2*.001
    return energy

@lru_cache(maxsize=18)
def model(tire="standard",nominal=None):
    data=reduce_parts(tire,nominal)
    r=.04 if tire=="standard" else .05
    q=ca.SX.sym("q",6)
    v=ca.SX.sym("v",6)
    a=ca.SX.sym("a",6)
    x,z,y,h,b,w=ca.vertsplit(q)
    dx,dz,dy,dh,db,dw=ca.vertsplit(v)
    wheel=q[0:2]
    knuckle=wheel-pose(y+h+b)@ca.DM([0.,-.075])
    torso=knuckle-pose(y+h)@ca.DM([-.070,0.])
    energy=0.
    vertical=0.
    cg=ca.SX.zeros(2)
    terms={}
    link={}
    for k,row in data["groups"].items():
        c=ca.DM(row["center_m"])
        start=ca.DM.zeros(2)
        mass=row["kg"]
        off=torso
        if k=="core":angle=y
        elif k=="tread":
            angle=w
            start=c
            off=wheel
        elif k=="pinion":
            off=torso+pose(y)@c
            start=c
            angle=y+DRIVE.ratio*(h-H)
        elif k=="arm":angle=y+h-H
        elif k=="crank":angle=y+h-H+b-K
        elif k=="sun":angle=y+h-H+RATIO*(b-K)
        elif k=="shin":
            angle=y+h+b-H-K
            off=knuckle
            start=ca.DM(rot(H)@np.array([-.070,0.]))
        elif k.startswith("planet"):
            angle=y+h-H+(b-K)*(1.-ZR/ZP)
            off=torso+pose(y+h-H+b-K)@c
            start=c
        else:raise KeyError(k)
        p=off+pose(angle)@(c-start)
        speed=ca.jtimes(p,q,v)
        spin=ca.jtimes(angle,q,v)
        energy+=.5*(mass*ca.dot(speed,speed)+row["I_kgm2"]*spin**2)
        vertical+=mass*G*p[1]
        cg+=mass*p
        link[k]=ca.vertcat(p,speed,ca.jtimes(speed,q,v)+ca.jtimes(speed,v,a),spin,ca.jtimes(spin,v,a))
    cg=cg/data["total_kg"]
    gravity=ca.gradient(vertical,q)
    mv=ca.gradient(energy,v)
    M=ca.jacobian(mv,v)
    convect=ca.jtimes(mv,q,v)-ca.gradient(energy,q)
    E=elastic(b)
    loss=ca.gradient(E,q)[4]
    tau=M@a+convect+gravity
    cvel=ca.jtimes(cg,q,v)
    cacc=ca.jtimes(cvel,q,v)+ca.jtimes(cvel,v,a)
    wind=.5*RHO*CDA*cvel[0]*ca.sqrt(cvel[0]*cvel[0]+.01)
    demand=tau+ca.gradient(cg[0],q)*wind
    fx,fz=demand[0],demand[1]
    rpm=ca.vertcat(dh,db,dw-dy-dh-db)
    resistance=DRAG*ca.tanh(rpm/ca.DM([.82,.82,2.]))
    roll=CROLL*fz*r*ca.tanh(dw/2.)
    wheel_net=(demand[5]-r*fx+roll)*.5
    drive=ca.vertcat(demand[3]*.5+wheel_net,demand[4]*.5+wheel_net+loss,wheel_net)+resistance
    residual=demand[2]+2.*wheel_net
    Hc=mv[2]+mv[5]-(cg[0]-x)*mv[1]+(cg[1]-z)*mv[0]
    row=ca.gradient(Hc,v)
    outputs={"root":torso,"knee":knuckle,"cog":cg,"cg_v":cvel,"cg_a":cacc,"wrench":ca.vertcat(fx,fz,residual),
      "tau":drive,"rate":rpm,"accel":ca.vertcat(a[3],a[4],a[5]-a[2]-a[3]-a[4]),"wind":wind,
      "demand":demand,"U":vertical+2.*E,"T":energy,"spring":ca.vertcat(E,loss),"roll":roll,
      "M":M,"Hc":Hc,"spin_row":row,"link":ca.horzcat(*link.values()),"contact_v":dx+r*dw}
    f=ca.Function("model",[q,v,a],list(outputs.values()),["q","v","a"],list(outputs.keys()))
    return f,r,data
def numeric(f,q,v=None,a=None):
    return {k:np.array(j).squeeze() for k,j in f(q=q,v=np.zeros(6) if v is None else v,a=np.zeros(6) if a is None else a).items()}
def start(tire="standard",nominal=None,speed=0.,angle=0.,height=.218):
    f,r,d=model(tire,nominal)
    v=np.r_[speed,0.,0.,0.,0.,-speed/r]
    def at(h,b):
        q=np.r_[0.,r,angle,h,b,0.]
        y=numeric(f,q,v)
        z=y["root"][1]+d["high_mm"]*.001
        return q,y,z
    def err(u):
        q,y,z=at(*u)
        return [y["wrench"][2],(z-height)*10.]
    s=root(err,[H,K])
    q,y,z=at(*s.x)
    if np.linalg.norm(s.fun)>1.e-7:raise ArithmeticError(("stand",s.message))
    return q,v,y
if __name__=="__main__":
    TAPE.mkdir(exist_ok=True,parents=True)
    analysis=[]
    for tire in ("standard","offroad"):
        for nominal in (None,1.8):
            f,r,d=model(tire,nominal)
            q,v,y=start(tire,nominal,height=.218+r-.04)
            if abs(y["spring"][1]-closure(q[4]).spring_torque)>1.e-6:raise ArithmeticError("spring")
            print(tire,d["total_kg"],q,y["tau"],y["root"],np.linalg.eigvalsh(y["M"]).min())
            analysis.append(dict(data=d,q=q,com=y["cog"],wheel=r,torque=y["tau"],stability=y["wrench"]))
    dump(TAPE/"upright.json",analysis)
