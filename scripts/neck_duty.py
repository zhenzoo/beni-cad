from pathlib import Path
import json,math,hashlib
import numpy as np
from head_range import SAVE,WORK

def draw(d,I,k,load):
    last=0.
    limit=.963
    ts=0.
    history=[]
    if limit*k<=load:return None
    ceiling=min(d["peak_accel"],(limit*k-load)/I)
    for target in (90.,-90.,0.,270.,-270.,0.):
        w=math.radians(target-last)
        duration=max(abs(w)*1.875/5.,math.sqrt(10.*abs(w)/(math.sqrt(3.)*ceiling)))
        u=np.linspace(0.,1.,math.ceil(duration*500)+1)[1:]
        x=last+np.rad2deg(w*u**3*(10.-15.*u+6.*u*u))
        v=30.*w*u**2*(1.-u)**2/duration
        a=60.*w*u*(1.-u)*(1.-2.*u)/duration**2
        current=(I*a+math.copysign(load,w))/k
        history.append(np.c_[ts+duration*u,x,v,a,current])
        ts+=duration
        last=target
    return np.concatenate(history)

def cycle():
    path=[SAVE/"angle.json",SAVE/"commutation.json",WORK/"clock01"/"review.json"]
    d,c,w=[json.loads(f.read_text("utf8")) for f in path]
    r=c["demand"]["worst_line_20C_ohm"]*(1.+.00393*65.)
    l=w["roll"]["flex_moment_mNm"]*.001
    source=dict(inputs={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in path},roll_Nm=l,runs=[])
    tracks={}
    I=d["motor_kgm2"]*1.08
    for j,trial in enumerate(c["demand"]["trial"]):
        k=trial["kt_Nm_A"]
        drag=trial["bearing_and_flex_Nm"]+l
        t=draw(d,I,k,drag)
        if t is None:
            source["runs"].append(dict(field_T=trial["airgap_fundamental_peak_T"],drag=drag,outcome="cannot sustain"))
            continue
        v=np.abs(t[:,2])
        a=np.abs(t[:,3])
        i=np.abs(t[:,4])
        volts=i*(r+.88)+k*v
        source["runs"].append(dict(field_T=trial["airgap_fundamental_peak_T"],drag=drag,V=float(max(volts)),A=float(max(i)),
           rms_A=np.sqrt(float(np.trapezoid(i*i,t[:,0])/t[-1,0])),duration=float(t[-1,0]),peak_rads=float(max(v)),peak_rads2=float(max(a)),
           copper_J=float(np.trapezoid(i*i*r,t[:,0]))))
        if max(volts)>10. or max(i)>.97 or max(v)>5.00001:raise ArithmeticError(j)
        tracks["case"+str(j)]=t
        if draw(d,I,k,k*1.01) is not None:raise AssertionError("impossible load")
    if not any(j["phase_A"]>1. for j in c["demand"]["trial"]):raise AssertionError("weak field test")
    source.update(inertia_kgm2=I,scenario="Rigid head with 8 percent inertia allowance and calculated extra roll moment under assumed drag. Quintic sweep, 500 Hz nominal feedforward, positive and braking magnitudes. Command capped at 0.963 A. No closed-loop proof or thermal, fatigue, speed or OEM validation.")
    np.savez(SAVE/"duty.npz",**tracks)
    (SAVE/"duty.json").write_text(json.dumps(source,indent=1),"utf8")
    print(source["roll_Nm"],source["runs"])
if __name__=="__main__":cycle()
