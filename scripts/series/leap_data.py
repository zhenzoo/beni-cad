from __future__ import annotations
import json
from scipy.interpolate import CubicHermiteSpline,PchipInterpolator
from archive_jump import PACK,TRIALS,DATA,OPEN,CHECK
from stage_mesh import ensure,digest,ROOT,read,WORK,np
from exhibits import HERE,payload
from stunt import anchor

STATE=WORK/"scene-jump-b.npz"
SUPPLY=WORK/"scene-supply.npz"


def files():
    return [STATE,SUPPLY,PACK,payload("jump","current.npz"),CHECK/"supply_window.json",CHECK/"motion_audit.json",
        DATA/"drive.json",*(DATA/(k+".npz") for k in TRIALS[:2]),OPEN/"urdf/beni.urdf",OPEN/"mjcf/beni.xml",
        *(HERE/(k+".py") for k in ("stunt","archive_leg","archive_jump","solve_jump","solve_supply","leap_data","leap_framing")),
        *(ROOT/"scripts"/(k+".py") for k in ("motion_reference","pitch_model","flight_path","trajectory_check",
            "feature_load_path","drive_limits","engineering_cases","assembled_dynamics")),ROOT/"cad/assembly_sources.py"]


class Trace:
    def __init__(self,name,source,replay,dc,log,current,expected):
        self.key=name
        with np.load(DATA/(name+".npz")) as z:
            self.q,self.t,self.v,self.a,self.air,self.cm,self.root,self.joint,self.contact,self.rate,self.torque,self.energy,self.initial=[
                z[k] for k in ("q","t","v","a","air","cog","root","knee","wrench","rate","tau","T","I")]
        self.spec=source[name]["spec"]
        self.search=replay[name]["search"]
        self.ref=expected[name]
        self.power=log[name]
        self.supply=dc[name]
        self.amps=self.power[:,0]
        self.failures=replay[name]["faults"]
        self.qfn=CubicHermiteSpline(self.t,self.q,self.v,axis=1)
        self.cmfn=PchipInterpolator(self.t,self.cm,axis=1)
        self.low,self.high=np.flatnonzero(self.air)[[0,-1]]
        self.top=int(self.q[1].argmax())
        self.start=self.t[self.low]
        self.end=self.t[self.high]
        self.apex=self.t[self.top]
        self.crouch=self.t[:self.low][self.root[1,:self.low].argmin()]
        self.peak=self.t[self.amps.argmax()]
        self.impact=self.t[self.contact[1].argmax()]
        self.finish=self.t[-1]
        self.since=(self.t-self.start)*1000
        self.wheel=100.*(self.q[1]-.04)
        self.lift=100.*(self.cm[1]-self.cm[1,self.low])
        self.weight=self.spec["kg"]
        self.limits=np.where(self.amps>15.)[0]
        self.corrected=source[name]["track"]["track"]
        ensure((self.crouch<self.peak<self.start<self.apex<self.end<self.impact<self.finish),name+" chronology")
        ensure(np.max(abs(current[name+"_common"]-self.amps))<1.e-6 and len(self.amps)==self.ref["samples"],"same power run")
        ensure(abs(self.amps.max()-self.ref["peak_A"])<1.e-6 and int(self.amps.argmax())==self.supply["index"],"power peak")
        ensure(abs(self.initial.max()-replay[name]["replay"]["peak_A"])<1.e-6,"historical peak")
        ensure(abs(self.ref["vertical_J"]-.5*self.weight*self.ref["lift_mps"]**2)<1.e-6,"lift")
        ensure(abs(self.lift.max()-self.ref["rise_m"]*100)<.0001,"centre")
        ensure(abs(self.wheel.max()-self.spec["goal"]*100)<.001,"wheel")
        ensure(self.search["recheck"]["samples"]==len(self.t) and self.search["max_node_delta"]<.001,"solver replay")
        ensure(digest(DATA/(name+".npz"))==source[name]["trace"],"series")
        self.rig_error=0.
        for j in range(len(self.t)):
            base=anchor(*self.q[2:5,j],[self.q[0,j]*1000.,0.,self.q[1,j]*1000.])
            delta=abs(base[[0,2],3]-self.root[:,j]*1000.)
            self.rig_error=max(self.rig_error,float(max(delta)))
        ensure(self.rig_error<.00001,"root frame")

    def value(self,time):
        return self.qfn(np.clip(time,0.,self.finish))

    def clock(self,target):
        return np.clip((target-self.t[0])/(self.t[-1]-self.t[0]),0.,1.)

    def at(self,time):
        return min(len(self.t)-1,int(np.searchsorted(self.t,time)))


class Rejected(Trace):
    def __init__(self,state,ref):
        self.key="retime01"
        self.t,_,self.amps,*_=state["rejected"].T
        self.q,self.v,self.cm,self.contact,self.air=[state[self.key+"_"+k] for k in ("q","v","cog","wrench","air")]
        self.qfn=CubicHermiteSpline(self.t,self.q,self.v,axis=1)
        self.cmfn=PchipInterpolator(self.t,self.cm,axis=1)
        self.low,self.high=np.flatnonzero(self.air)[[0,-1]]
        self.top=int(self.q[1].argmax())
        self.start=self.t[self.low]
        self.end=self.t[self.high]
        self.apex=self.t[self.top]
        self.finish=self.t[-1]
        self.since=(self.t-self.start)*1000.
        ensure(abs(self.q[1,self.top]-.04-ref["actual"])<1.e-7,"rejected clearance")
        ensure(abs(self.amps.max()-ref["peak_A"])<1.e-7,"current replay")


def connect(g,measured):
    archive=np.load(PACK)
    state=np.load(STATE)
    power=np.load(SUPPLY)
    current=payload("jump","current.npz")
    g.grid=dict(power)
    g.events=dict(state)
    g.currents=dict(np.load(current))
    source,g.replay,g.supply=[json.loads(str(z["meta"])) for z in (archive,state,power)]
    ensure(g.replay["archive"]==g.supply["source"]==digest(PACK) and digest(current)==g.supply["current"],"actuation data")
    ensure(source["model"]==read(CHECK/"motion_audit.json")["sha256"],"mass version")
    ensure(abs(g.manifest["cad_mass_std_wheels_g"]*.001-g.replay["mass"])<.000001,"assembly weight")
    g.high,g.low=[Trace(k,source,g.replay,g.supply,power,g.currents,measured) for k in TRIALS[:2]]
    g.timing=source["timing"]
    g.prior=[archive[k] for k in ("eco01","eco02")]
    g.land=np.array([[r["frame"],r["tire_bottom_y"],r["lens_y"]] for r in g.timing["landmarks"]])
    g.fps=g.timing["fps"]
    g.trial=source["retime01"]
    g.hold=source["review"]
    g.failure=Rejected(state,g.hold)
    g.old=source["historical"]
    ensure(abs(g.fps-60000./1001.)<1.e-7 and g.land[:,0][g.land[:,1].argmin()]==4556 and g.land[:,0][g.land[:,2].argmin()]==4558,"takeoff landmarks")
    ensure(g.replay["retime01"]["faults"]==["traction","moment","height","discharge","bus","trial_cap","channels"],"failed replay")
    ensure(g.old["eco01"]["mesh"]!=source["model"] and g.old["eco02"]["mesh"]!=source["model"],"historical mass")
    ensure(np.count_nonzero(g.grid["amps"]>15.)==g.supply["outside"] and g.supply["outside"]>0,"joint sensitivity")
    ensure(g.high.peak<g.high.start and g.low.peak<g.low.start and g.low.amps.max()<15.<g.high.amps.max(),"supply decision")
    return dict(dynamics=g.replay,dc=g.supply,timing=g.timing["jump"],fps=g.fps,older=g.old,
         earlier_review=g.hold["violations"],mass_model=source["model"],video=g.timing["sha256"],
         root_error_mm=[s.rig_error for s in (g.high,g.low)],heatmap=g.grid["amps"].tolist())
