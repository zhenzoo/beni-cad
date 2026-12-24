from pathlib import Path
import sys,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad")]
from kinematics import REST,SEAT,SPRING_TOTAL,SPRING_WIRE,COIL_D,PIN_Y,DRIVE,STAND_HIP,STAND_KNEE,closure
from rig_motion import rotate,move,motion_frames,cast,punched_centers
from axis_ratio import ZS,ZP,ZR,RATIO,register
from belt_motion import RollingBelt
from assembly_sources import get,sha,AS_BUILT,WORK
import numpy as np

HARDWARE=ROOT/"web/assets/models/parts_manifest.json"
PINION="Hip_Pinion_Right"
TARGET="Hip_Driven_Pulley_Right"
ELASTIC="Knee_Coil_Right"
TEETH="Hip_Timing_Belt_Teeth_Right"
METAL="Knee_Planet1_Right"
MAGNET="Wheel_Hub_Rotor_Magnets_Right"
AXLE="Wheel_Hub_Motor_Core_Right"
LAB=AS_BUILT/"feature"

class Helix:
    def __init__(self,vertices,span):
        self.v=np.asarray(vertices,dtype=np.float64)
        self.base=np.array([REST.proximal[0],0.,REST.proximal[1]])
        self.ax=np.array([math.cos(REST.angle),0.,math.sin(REST.angle)])
        self.dz=np.array([-self.ax[2],0.,self.ax[0]])
        delta=self.v-self.base
        self.sign=np.sign(delta[:,1])
        x=delta@self.ax-SEAT-SPRING_WIRE*.5
        if abs(np.ptp(x)-span)>.009:raise ValueError(("coil mapping",span,float(np.ptp(x))))
        y=np.abs(delta[:,1])-PIN_Y
        z=-delta@self.dz
        self.r=COIL_D*.5
        self.turns=SPRING_TOTAL*math.tau
        a=(span-SPRING_WIRE)/self.turns
        g=np.arctan2(y,z)
        g+=math.tau*np.round((x/a-g)/math.tau)
        for step in range(6):
            dt=a*(x-g*a)+self.r*(y*np.cos(g)-z*np.sin(g))
            dd=a*a+self.r*(y*np.sin(g)+z*np.cos(g))
            g+=dt/dd
        self.t=g.clip(0.,self.turns)
        self.cs=np.cos(self.t)
        self.sn=np.sin(self.t)
        self.radius=z*self.cs+y*self.sn
        self.depth=(self.r*(x-a*self.t)-a*(y*self.cs-z*self.sn))/math.hypot(a,self.r)
        self.pitch=(span-SPRING_WIRE)/SPRING_TOTAL
        self.residual=float(np.linalg.norm(self.points(span)-self.v,axis=1).max())
        if self.residual>.003:raise ValueError(("coil mapping",self.residual))
    def points(self,length):
        a=(length-SPRING_WIRE)/self.turns
        den=math.hypot(a,self.r)
        x=self.t*a+self.depth*self.r/den+SEAT+SPRING_WIRE*.5
        u=-self.depth*a/den
        z=-(self.radius*self.cs-u*self.sn)
        y=self.sign*(self.radius*self.sn+u*self.cs+PIN_Y)
        p=self.base+np.outer(x,self.ax)+np.outer(z,self.dz)
        p[:,1]=y
        return p

def base_geometry():
    doc=get(HARDWARE)
    parts={q["id"]:q for q in doc["parts"]}
    if len(parts)!=doc["part_count"]:raise ValueError("identifiers")
    return doc,parts
def fixture(parts,rest):
    files=[]
    items={}
    for key in [TEETH,ELASTIC]:
        item=parts[key]
        report=WORK/item["document"]
        index=get(report/"assembly.json")
        if sha(report/"assembly.FCStd")!=index["sha256"]:raise ValueError("machine")
        f=report/"assembly.npz"
        a=item["prefix"]
        with np.load(f) as mesh:
            v=mesh[a+"v"].astype("f8")
            faces=mesh[a+"i"].astype("i4")
            offsets=mesh[a+"b"].copy() if a+"b" in mesh.files else None
        local={"v":v,"i":faces,"breaks":offsets,"doc":item["document"]}
        if key==TEETH:
            track=RollingBelt(v,offsets,initial_hip=rest[3])
            error=np.linalg.norm(track.moved(rest[3])-v,axis=1)
            if error.max()>.00005 or abs(track.phase-item["detail"]["travel_mm"])>.00001:raise ValueError("installed belt")
        else:
            span=closure(rest[4]).spring_length
            if abs(span-item["detail"]["span_mm"])>.00001:raise ValueError("coil span")
            track=Helix(v,span)
        items[key]=dict(local,track=track)
        files.extend([f,report/"assembly.json",report/"assembly.FCStd"])
    return items,list(dict.fromkeys(files))

def matrices(name,q,base,home,transit=0.):
    h,b=q[3],q[4]
    basis=move(*base)
    if name in ("gear","spring"):basis=basis@rotate(home[3]-h)
    core=motion_frames(h,b,spin=q[5]-q[2],side=-1,base=basis)
    if name=="hub":
        match=motion_frames(home[3],home[4],side=-1,base=move(*base))
        reference=match["shin"]@np.linalg.inv(core["shin"])
        core={k:reference@v for k,v in core.items()}
    if transit:
        m=move(0.,-transit,0.)
        core={k:m@v for k,v in core.items()}
    return core

def errors(q,frames):
    pins=punched_centers(frames,-1)
    pairs=[("crank","connector"),("output","output_seat"),("anchor","socket"),("tip","lug"),("hinge","knuckle")]
    gap=max(float(np.linalg.norm(pins[i]-pins[j])) for i,j in pairs)
    angle=q[4]-STAND_KNEE
    reg=register(angle)
    out=np.linalg.inv(frames["thigh"])@frames["crank"]
    pose=np.arctan2(out[2,0],out[0,0])
    planet=np.linalg.inv(frames["thigh"])@frames["planet1"]
    pp=np.arctan2(planet[2,0],planet[0,0])
    motor=np.linalg.inv(frames["thigh"])@frames["knee_motor"]
    sun=np.arctan2(motor[2,0],motor[0,0])
    def phase(x):return abs(math.remainder(float(x),math.tau))
    tooth=max(phase((pp-pose)*ZP+(sun-pose)*ZS),phase((pp-pose)*ZP+ZR*pose),phase(sun-reg["knee_motor"]))
    turn=frames["driver"][:3,:3].T@frames["base"][:3,:3]
    shaft=math.atan2(turn[0,2],turn[0,0])
    belt=phase(shaft-DRIVE.travel(q[3])/DRIVE.small)
    return gap,tooth,belt
