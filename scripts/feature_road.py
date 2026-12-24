from pathlib import Path
import json,sys,math
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"scripts"),str(ROOT/"blender")]
from drive_fit import WORK
import assembly_sources as assembly
assembly.TAPE=assembly.AS_BUILT
from assembly_sources import TAPE,get,sha,dump,active,side
from course_audit import tseries
from contact_hulls import reach,heights,turn_xz
from kinematics import wheel_center
from shot_design import View,ease,ramp,mix,camera_path
from rig_motion import rotate,move,cast,motion_frames
from scipy.interpolate import CubicHermiteSpline
from dataclasses import asdict
from collections import OrderedDict
import numpy as np

DATA=TAPE/"feature"
MODEL=ROOT/"web/assets/models/parts_manifest.json"
LOOPS=OrderedDict(stand=("contact03u",),dash=("launch14","sprint02","brake08"),flight=("launch14","take20_trace","brake01"),trail=("sprint51","brake05"),recover=("contact03c",))
FPS=24
@lru_cache(None)
def load_run(tag):
    data,meta=tseries(tag)
    d={k:data[k] for k in ("t","q","v","a","air","cog","I","tau","spring") if k in data}
    d["tire"]=meta["tire"]
    d["name"]=tag
    d["time"]=float(d["t"][-1])
    d["spline"]=CubicHermiteSpline(d["t"],d["q"].T,d["v"].T)
    d["hash"]=sha(TAPE/(tag+".npz"))
    return d

class Stroke:
    def __init__(self,name):
        self.name=name
        self.slices=[]
        self.clear_start=self.air_on=self.apex=self.air_off=None
        self.seconds=0.
        self.last=None
        self.joins=[]
        for tag in LOOPS[name]:
            src=load_run(tag)
            offset=np.zeros(6)
            if self.last is not None:
                offset[[0,5]]=(self.last-src["q"][:,0])[[0,5]]
                gap=np.abs(self.last-src["q"][:,0]-offset)
                dv=np.abs(self.tail-src["v"][:,0])
                self.joins.append([tag,gap.tolist(),dv.tolist()])
                if max(gap)>1.e-5:raise ValueError((name,tag,gap))
            self.slices.append((self.seconds,src,offset))
            self.tire=src["tire"]
            self.radius=50. if self.tire=="offroad" else 40.
            self.last=src["q"][:,-1]+offset
            self.tail=src["v"][:,-1]
            if "air" in src:
                top=reach(src["q"],self.tire)["tread"][:,0]
                ids=np.flatnonzero(src["air"])
                self.apex=float(src["t"][np.argmax(top)]+self.seconds)
                self.air_on=float(src["t"][ids[0]]+self.seconds)
                self.air_off=float(src["t"][ids[-1]]+self.seconds)
                self.peak_mm=float(top.max())
            self.seconds+=src["time"]
        self.phase=0.
        if name in ("flight","trail","recover"):
            previous=stroke({"flight":"dash","trail":"flight","recover":"trail"}[name])
            self.phase=math.remainder(float(previous.last[5]+previous.phase),math.tau)
        self.dense=np.unique(np.concatenate([s["t"]+b for b,s,_ in self.slices]))
        self.vmax=max(float(np.max(s["v"][0])) for b,s,_ in self.slices)
        self.limit=self.slices[-1][0]

    def raw(self,t):
        start,s,offset=next(y for y in reversed(self.slices) if y[0]<=max(0.,t))
        z=max(0.,min(t-start,s["time"]))
        q=s["spline"](z)+offset
        q[5]+=self.phase
        h=s["spline"](z,1)
        a=[np.interp(z,s["t"],x) for x in s["a"]]
        return s,z,q,h,a
    def contact(self,t):
        s,z,q,h,a=self.raw(t)
        p=reach(q[:,None],self.tire)
        c=heights(p).ravel()
        airborne=self.air_on!=None and self.air_on<=t<=self.air_off
        dz=min(c)
        if not airborne or dz<0.:
            q[1]-=.001*dz
            c-=dz
        return q,c,h,a,s,z,airborne

    def clock(self,j):
        if self.name=="stand":return (j-6.)/FPS
        if self.name=="dash":
            x=j-round(self.limit*FPS)
            if x<=-3:return j/FPS
            if x<3:
                a=(x+3.)/6.
                return self.limit+(-3.+6.*a-2.88*a*a)/FPS
            if x<=45:return self.limit+(.12+.04*(x-3))/FPS
            if x<51:
                a=(x-45.)/6.
                return self.limit+(1.8+.24*a+2.88*a*a)/FPS
            return self.limit+(4.92+x-51.)/FPS
        if self.name=="flight":
            return self.apex+(min(0.,j-39.)+max(0.,j-86.))/FPS
        if self.name=="recover":return (j-6.)/FPS
        return j/FPS

    def sample(self,j):
        t=float(min(self.seconds,max(0.,self.clock(j))))
        q,c,h,a,s,z,air=self.contact(t)
        r=self.radius
        x,_,theta,hip,knee,spin=q
        ball=np.array(wheel_center(hip,knee))
        local=turn_xz(theta,ball)
        xw=1000.*(x-self.slices[0][1]["q"][0,0]) if self.name in ("stand","recover") else 0.
        center=1000.*q[1]-local[1]
        wheelz=1000.*q[1]
        top=1000.*x
        row=dict(group=self.name,source=s["name"],clock_s=t,local_s=float(z),q=q.tolist(),wheel=[xw,0.,wheelz],
             base=[xw-local[0],0.,center],spin=[float(spin)]*2,xy=[top,0.],yaw=0.,rpm=abs(h[5])*30./math.pi,
             speed=float(h[0]),accel=float(a[0]),tire=self.tire,radius=r,air=bool(air),bottom=[float(c[-1])]*2,contact=c.tolist(),vel=h.tolist(),acceleration=[float(p) for p in a])
        row["phase"]=self.phase
        if s.get("I") is not None:row["current"]=float(np.interp(z,s["t"],s["I"]))
        if self.air_on!=None:
            row["flight"]=[self.air_on,self.apex,self.air_off,self.peak_mm]
            before,end=[self.raw(moment)[2] for moment in (self.air_on,self.air_off)]
            row["gap"]=[1000.*before[0],1000.*end[0],end[5]+1000.*end[0]/r]
        return row

LENGTHS=dict(stand=73,dash=220,flight=133,trail=129,recover=75)
@lru_cache(None)
def stroke(name):return Stroke(name)

def shot(az,el,x,z,ht,mm=79.,u=1172.,v=534.,y=0.):
    return View(az,el,(x,y,z),ht,u,v,mm)

def direct(name,f):
    segment=stroke(name)
    row=segment.sample(f)
    az=0.
    if name=="stand":
        v=camera_path(f,[
            (0,shot(-78.,9.,25.,79.,233.,89.,1168.)),
            (7,shot(-77.,9.,23.,78.,233.,89.,1168.)),
            (27,shot(-62.,13.,15.,93.,281.,77.,1170.)),
            (45,shot(-41.,11.,49.,108.,309.,71.,1172.)),
            (72,shot(-28.,9.,51.,111.,291.,70.,1173.))])
        az=-14.*ease(f,42.,60.)+8.*ease(f,59.,73.)
    elif name=="dash":
        v=camera_path(f,[
            (0,shot(-74.,6.,7.,56.,173.,76.,1188.)),
            (19,shot(-79.,4.,7.,74.,231.,75.,1186.)),
            (40,shot(-85.,8.,13.,103.,338.,82.,1179.)),
            (66,shot(-100.,4.,32.,89.,296.,71.,1161.)),
            (95,shot(-82.,3.,41.,96.,309.,76.,1172.)),
            (102,shot(-80.,3.,42.,96.,319.,74.,1174.)),
            (140,shot(-26.,7.,26.,106.,321.,75.,1170.)),
            (146,shot(-24.,7.,25.,106.,323.,74.,1173.)),
            (180,shot(-53.,12.,-22.,105.,354.,74.,1198.)),
            (219,shot(-65.,9.,3.,111.,318.,83.,1178.))])
    elif name=="flight":
        v=camera_path(f,[
            (0,shot(-66.,9.,3.,111.,318.,83.,1178.)),
            (25,shot(-102.,8.,8.,119.,328.,82.,1160.)),
            (29,shot(-108.,6.,8.,128.,347.,88.,1146.)),
            (39,shot(-98.,3.,4.,208.,544.,102.,1188.)),
            (86,shot(-22.,8.,7.,208.,565.,93.,1173.)),
            (94,shot(-19.,11.,10.,131.,389.,79.,1188.)),
            (104,shot(-24.,11.,6.,102.,313.,74.,1177.)),
            (132,shot(-53.,8.,5.,88.,274.,77.,1173.))])
    elif name=="trail":
        v=camera_path(f,[
            (0,shot(-50.,14.,-1.,117.,319.,76.,1180.)),
            (35,shot(-76.,8.,15.,99.,322.,71.,1175.)),
            (65,shot(-137.,26.,-24.,75.,361.,75.,1178.)),
            (94,shot(-109.,9.,-8.,96.,345.,77.,1194.)),
            (128,shot(-82.,11.,2.,111.,342.,80.,1178.))])
    elif name=="recover":
        x,y,z=row["base"]
        p=camera_path(f,[
            (0,shot(-82.,11.,0.,111.,342.,80.,1178.)),
            (16,shot(-84.,11.,0.,98.,359.,92.,1174.)),
            (36,shot(-78.,11.,0.,98.,354.,91.,1171.)),
            (58,shot(-53.,11.,0.,113.,348.,82.,1176.)),
            (74,shot(-34.,8.,0.,116.,314.,71.,1178.))])
        center=.67*x+.33*row["wheel"][0]-22.*ease(row["q"][2],.38,1.95)
        v=View(p.az,p.elevation,(center,0.,p.target[2]),p.height_mm,p.u,p.v,p.lens)
        az=-14.*ease(f,56,69)+6.*ease(f,67,74)
    row.update(local=f,view=asdict(v),head=math.radians(az))
    return row

def main_frames(row):
    x,z,tilt,hip,knee,spin=row["q"]
    base=move(*row["base"])@rotate(tilt)
    return base,{s:motion_frames(hip,knee,side=s,spin=spin-tilt,base=base) for s in (1,-1)}
def camera_limits(name,seq,parts,bounds):
    from itertools import product
    from scipy.ndimage import gaussian_filter1d
    from scipy.spatial import ConvexHull
    groups={}
    tire=seq[0]["tire"]
    for k,r in parts.items():
        if not active(k,tire):continue
        m=r["motion"]
        head=m.startswith("yaw_") or r["top_module"].startswith("Mod_05")
        pts=np.array(list(product(*np.array(bounds[k]).T)))
        groups.setdefault((m,side(k),head),[]).append(pts)
    def reduce(xs):
        pts=np.vstack(xs)
        return pts[ConvexHull(pts).vertices] if len(pts)>30 else pts
    groups={k:reduce(xs) for k,xs in groups.items()}
    points=[]
    demands=[]
    def projection(a,v):
        b=np.array(v.basis())
        p=(a-np.array(v.target))@b.T
        allowed=np.array([min(v.u-54.,1866.-v.u),min(v.v-52.,1028.-v.v)])
        req=np.max(np.abs(p[:,:2])*1080./allowed+p[:,2:]*20.25/v.lens)
        uv=p[:,:2]*[1080.,-1080.]/(v.height_mm-p[:,2:]*20.25/v.lens)+[v.u,v.v]
        return float(req),np.r_[uv.min(0),uv.max(0)]
    for row in seq:
        base,pairs=main_frames(row)
        yaw=row["head"]
        a=move()
        c,s=math.cos(yaw),math.sin(yaw)
        a[:2,:2]=[[c,-s],[s,c]]
        where=[]
        for (k,hand,head),x in groups.items():
            m=pairs[hand].get(k,base)
            where.append(cast(m@a if head else m,x))
        p=np.vstack(where)
        v=View(**row["view"])
        need,r=projection(p,v)
        allow=name=="dash" and row["local"]<26 or name=="trail" and 46<row["local"]<79 or name=="flight" and row["local"]>=113
        demands.append(max(v.height_mm,need if not allow else 0.))
        points.append((p,allow))
    r=np.array(demands)
    for a,d in enumerate(demands):
        for j in range(max(a-9,0),min(a+10,len(r))):
            r[j]=max(r[j],d*(1.-.27*((j-a)/9.)**2))
    r=gaussian_filter1d(r,1.65,mode="nearest")
    for j,(row,(p,allow)) in enumerate(zip(seq,points)):
        row["view"]["height_mm"]=float(r[j])
        _,box=projection(p,View(**row["view"]))
        row.update(limits=box.tolist(),detail=allow)
        if not allow and np.min(np.r_[box[:2],[1920.,1080.]-box[2:]])<20.:raise ValueError((name,j,box))
def build():
    DATA.mkdir(exist_ok=True)
    parts={a["id"]:a for a in get(MODEL)["parts"]}
    bounds=get(TAPE/"studio04/local_bounds.json")["bounds"]
    result={}
    for key,n in LENGTHS.items():
        gs=stroke(key)
        seq=[direct(key,i) for i in range(n)]
        camera_limits(key,seq,parts,bounds)
        print(key,n,gs.seconds,round(gs.vmax,3),[(k,round(seq[k]["view"]["height_mm"]),round(seq[k]["bottom"][0],1)) for k in range(0,n,25)],flush=True)
        freeze=[r for r in seq if key=="flight" and 39<=r["local"]<=86]
        if freeze:
            if not .2499<freeze[0]["bottom"][0]*.001<.2502:raise ValueError("apex")
            if np.ptp([q["q"] for q in freeze],axis=0).max()!=0. or np.ptp([q["view"]["az"] for q in freeze])<70.:raise ValueError("freeze")
            t=[q["clock_s"] for q in seq]
            if np.max(np.abs(np.diff(t[2:40])-1./FPS))>1.e-9 or np.max(np.abs(np.diff(t[86:110])-1./FPS))>1.e-9:raise ValueError("launch")
        if np.min([q["contact"] for q in seq])<-.0001:raise ValueError("floor")
        if gs.joins and max(abs(e) for job,a,b in gs.joins for e in a+b)>.0002:raise ValueError(gs.joins)
        result[key]=dict(seconds=gs.seconds,max_speed=gs.vmax,works=gs.joins,sequence=seq)
    for first,second in (("dash","flight"),("flight","trail"),("trail","recover")):
        a=result[first]["sequence"][-1]
        b=result[second]["sequence"][0]
        if abs(math.remainder(a["q"][5]-b["q"][5],math.tau))>1.e-8:raise ValueError("wheel clock")
        if max(abs(a["q"][j]-b["q"][j]) for j in (2,3,4))>1.e-5:raise ValueError("joint")
        print("match",first,second,round(b["phase"],5),flush=True)
    doc=dict(sources={k:load_run(k)["hash"] for keys in LOOPS.values() for k in keys},manifest=sha(MODEL),program=sha(Path(__file__)),fps=FPS,shots=result)
    dump(DATA/"road.json",doc)
if __name__=="__main__":build()
