from __future__ import annotations
from pathlib import Path
import json
import math
import numpy as np
from scipy.interpolate import PchipInterpolator
from archive_course import PACK as TRACK,JUMP
from archive_turn import PACK as ROTATE,FILM
from archive_jump import CHECK
from stage_mesh import WORK,ROOT,digest,ensure,read
from exhibits import DATA,HERE
from lettering import gate,ramp,clip
from episode import solve
from fold_pose import TRAVEL,setpoint,folded_pose
from stunt import anchor
from trail_contact import lawn

PLAY=WORK/"scene-course-c.npz"
CHECKS=WORK/"scene-turn-b.npz"


def files():
    return [TRACK,ROTATE,JUMP,PLAY,CHECKS,DATA/"supports.json",FILM,
        *(HERE/(k+".py") for k in ("archive_leg","archive_jump","archive_course","archive_turn","solve_course","solve_turn",
            "stunt","course_data","course_studio","course_graph","course_pose","leap_framing")),
        *(CHECK/(k+".json") for k in ("film_program","feature_screen","swing")),
        *(ROOT/"scripts"/(k+".py") for k in ("trail_contact","trail_survey","trail_drive","trail_finish","pitch_model",
            "contact_hulls","engineering_cases","frame_shock","drive_fit","folding_arc","film_screen")),
        *(ROOT/"cad"/(k+".py") for k in ("wheel_motion","assembly_sources","fold_pose","film_paths")),
        ROOT/"blender/film_brake.py",ROOT/"blender/shot_design.py"]


def pchip(*pairs):
    return PchipInterpolator(*np.asarray(pairs).T)


def val(curve,t):
    return curve(np.clip(t,curve.x[0],curve.x[-1]))


def xz(theta,p):
    c=math.cos(theta)
    s=math.sin(theta)
    x,z=p
    return np.array((c*x-s*z,s*x+c*z))


def ring(phase,xy):
    c=math.cos(phase)
    s=math.sin(phase)
    return xy@np.array([[c,s],[-s,c]])


class Ride:
    def __init__(self,ref):
        with np.load(PLAY) as z:
            self.a=a={k:z[k] for k in z.files if k!="meta"}
            self.result=d=json.loads(str(z["meta"]))
        with np.load(CHECKS) as z:
            self.join=turn=json.loads(str(z["meta"]))
            self.angles=z["penetration"]
            self.clean=z["centred"]
        ensure(digest(TRACK)==d["evidence"] and digest(ROTATE)==turn["proof"],"road evidence")
        self.straight=d["straight"]["sprint02"]
        self.braking=d["straight"]["brake08"]
        self.grade=d["grade"]
        self.margin=d["curb"]
        self.fold=turn["fold"]
        self.camera=turn["camera"]
        self.impact=ref["impact"]["measured"]
        self.legacy=ref["impact"]["negative"]
        self.lip=self.margin["lip_mm"]
        self.wall=self.margin["wall_mm"]
        measured=ref["terrain"]["measured"]
        self.curve=a["terrain"]
        self.spans=np.ptp(self.curve[:,1:],axis=0)
        self.gain=1.-self.spans[2]/self.spans[3]
        ensure(abs(self.gain-measured["reduction"])<1.e-8 and len(self.curve)==measured["samples"]==87,"curve")
        ensure(d["negative"]==["wall","floor","recovery"] and max(d["field_error"].values())<.00001,"field regression")
        self.changed=d["changed_measurements"]
        ensure(self.changed["clearance"]["count"]==15 and abs(self.changed["clearance"]["max_mm"]-np.max(abs(a["prior_clearance"]-a["clearance"])))<1.e-8,"join recheck")
        ensure(self.impact["current"][0]["exceeds"]=="sat" and self.impact["current"][1]["exceeds"]=="unsat","3-point load")
        self.sky=a["q"]
        self.stats=np.array([[v["factor"],v["span_mm"],v["rate"],v["torque_residual_Nm"]] for v in d["sweep"] if "at" not in v])
        self.breaks=[v for v in d["sweep"] if "at" in v]
        self.trial=self.stats[np.argmin(self.stats[:,1])]
        self.nominal=self.stats[np.nonzero(self.stats[:,0]==.81)[0].item()]
        ensure(abs(self.nominal[1]-self.spans[2])<1.e-6 and len(self.breaks)>0,"hip study")
        self.rise=pchip((4.1,0.),(5.3,0.),(11.5,.52),(17.2,1.2),(23.75,1.93),(29.6,2.91),(38.7,2.91))
        self.decel=pchip((37.,0.),(39.4,0.),(43.,.694),(48.4,1.865),(52.4,2.96),(54.,3.22),(55.,3.22))
        self.path=pchip((67.,0.),(70.2,0.),(73.2,11.),(77.8,33.),(84.,64.),(90.,88.),
            (95.8,109.),(101.,120.),(107.8,130.),(114.,140.),(118.8,144.),(125.4,158.),
            (132.,176.),(139.,195.),(145.,206.),(173.,206.),(177.,215.),(182.8,238.),
            (186.95,249.),(190.5,254.),(194.35,259.),(197.6,268.),(200.5,275.),(202.,275.),
            (205.15,286.),(207.,292.),(209.2,300.),(213.5,315.),(217.8,330.),(218.93,330.),
            (221.9,341.),(225.5,350.),(229.3,363.),(231.55,369.),(232.3,369.),(237.,386.),
            (240.,400.),(243.,420.),(247.4,455.),(249.,457.),(254.,457.))
        self.qfn=PchipInterpolator(np.arange(len(self.sky)),self.sky)
        self.cf=PchipInterpolator(np.arange(len(a["cog"])),a["cog"])
        self.fixed=PchipInterpolator(np.arange(len(a["fixed"])),a["fixed"])
        self.stand=PchipInterpolator(np.arange(len(a["angle"])),a["angle"])
        self.runs=[PchipInterpolator(a[k][:,0],a[k]) for k in ("sprint02","brake08")]
        self.spinfix=-((self.runs[1](3.22)[6]-self.sky[0,5])%math.tau)
        self.outlines=[a["base_"+p] for p in ("core","arm","shin","tread","wire_arm","wire_shin")]
        self.receipt=dict(speed=self.straight,brake=self.braking,field_rows=len(self.sky),reference_mm=self.spans.tolist(),
            reduction=self.gain,survey=d["grade"],original=d["original"],sweep=d["sweep"],rejected=d["negative"],lip=self.margin,
            swing=turn["fold"],join=turn["camera"],head=self.impact,source=turn["proof"],motion=d["evidence"],changes=self.changed)
        self.validations()

    def validations(self):
        deltas=[]
        deviations=[]
        for j,q in enumerate(self.sky):
            joined,wall,gap,guide=self.FIELD(float(j))
            deltas.append(abs(joined-q))
            deviations.append(abs(wall-self.a["clearance"][j]))
        err=np.max(deltas,axis=0)
        ensure(err[0]<2.e-6 and err[1]<1.e-6 and max(deviations)<.001,(err,max(deviations)))
        self.receipt["keyframe_error"]=err.tolist()
        self.receipt["edge_difference_mm"]=max(deviations)
        ensure(self.straight["samples"]==len(self.a["sprint02"]) and abs(self.straight["energy_J"]-self.a["sprint02"][-1,9])<1.e-6,"speed endpoint")
        ensure(self.margin["strike_frame"]==self.result["contact"]==330,"touch")

    def field_index(self,t):
        return float(val(self.path,t))

    def clock(self,t):
        return float(val(self.rise if t<38.7 else self.decel,t))

    def road(self,t):
        return val(self.runs[int(t>=38.7)],self.clock(t))

    def bounds(self,q):
        x,z,p,h,b,w=q
        knee=xz(p+h,(-70.,0.))
        ankle=knee+xz(p+h+b,(0.,-75.))
        origin=1000.*np.array([x,z])-ankle
        front=-np.inf
        low=1.e6
        for i,(angle,v,shift) in enumerate(zip((p,p+h,p+h+b,w,p+h,p+h+b),self.outlines,(0.,0.,knee,ankle,0.,knee),strict=True)):
            points=ring(angle,v)+origin+shift
            front=max(front,points[:,0].max())
            if i<4:
                low=min(low,points[:,1].min())
        return float(front),float(low)

    def FIELD(self,j):
        q=val(self.qfn,j).copy()
        front,bottom=self.bounds(q)
        x=1000.*q[0]
        delta=0.
        if j<240.:
            point=[]
            for side in ("left","right"):
                trace=ring(q[-1],self.a[side])
                point.append(np.max(lawn(x+trace[:,0])-trace[:,1]))
            delta=max(point)-q[1]*1000.
        elif j<=self.result["takeoff"] or j>=self.result["land"]:
            delta=(80. if x>self.lip else 0.)-bottom
        wall=self.wall-front
        if wall<0.:
            q[0]+=wall*.001
        q[1]+=delta*.001
        return q,wall,bottom+delta,x

    def contact(self,t):
        j=self.field_index(t)
        q,gap,z,guide=self.FIELD(j)
        floor=lawn(q[0]*1.e3) if j<=240. else (80. if q[0]*1.e3>=self.lip else 0.)
        ensure(gap>=-.31,("wall",t,j,gap))
        return q,j,float(floor),float(max(0.,gap)),float(z),float(guide)

    def example(self,t):
        angle=14.*gate(t,284.4,295.,3.8)
        swing=gate(t,279.5,299.8,4.35)
        return angle,swing

    def park(self,t):
        command=gate(t,299.4,303.7,1.2)
        sequence=solve(t,(0.,0.),(301.,0.),(303.9,self.fold["wait_s"]),(310.,self.fold["wait_s"]+TRAVEL))
        q=setpoint(sequence,math.radians(14.),False)
        delta=ramp(t,311.2,316.5)
        pose=folded_pose(1.-delta) if t>=311.2 else q[:2]
        return pose,math.degrees(q[2])*command

    def turn(self,t):
        f=self.fold
        q=self.sky[420].copy()
        q[0]=0.
        q[1]=.05
        q[5]=math.remainder(q[5],math.tau)
        if t<299.4:
            a,k=self.example(t)
            q[3:5]+=k*(np.array([f["hip"],f["knee"]])-q[3:5])
        else:
            pose,a=self.park(t)
            q[3:5]+=gate(t,299.4,319.,1.81)*(np.array(pose)-q[3:5])
            if t<299.8:
                q[3:5]+=self.example(t)[1]*(np.array([f["hip"],f["knee"]])-q[3:5])
        return q,a

    def swap(self,t):
        v=ramp(t,61.5,65.7)*(1.-ramp(t,338.4,342.1))
        pinch=gate(t,55.4,69.4,2.42)+gate(t,334.6,346.4,2.05)
        away=68.*(gate(t,58.,67.5,2.84)+gate(t,336.9,344.6,2.36))
        rise=gate(t,53.92,70.,2.19)+gate(t,333.65,347.7,2.57)
        return v,pinch,away,rise

    def state(self,t,rig):
        if t<60.:
            q=self.road(t)[1:7].copy()
            if t<4.1:
                q=rig.idle+(q-rig.idle)*ramp(t,.01,4.1)
            if t>54.:
                spin=self.spinfix*ramp(t,54.,57.7)
                q[0]-=.04*spin
                q[5]+=spin
            return q,0.,0.,None
        if t<250.3:
            state=self.contact(t)
            q,j,floor=state[:3]
            yaw=float(np.rad2deg(val(self.stand,j)))
            if t>247.:
                shift=.08*ramp(t,247.,250.3)
                q[1]-=shift
                floor-=shift*1.e3
            return q,yaw,floor,state
        q,a=self.turn(t)
        a+=float(np.rad2deg(self.stand(457.)))*(1.-ramp(t,250.3,255.))
        if t>=332.:
            q[5]*=1.-ramp(t,332.,336.5)
            q[3:5]+=(rig.idle[3:5]-q[3:5])*ramp(t,346.3,350.)
        return q,a,0.,None
