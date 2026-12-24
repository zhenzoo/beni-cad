import sys,json,math,hashlib
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"
STORY=WORK/"ears03/story"
RIG=WORK/"yw03"
FPS=24.
def load(p):
    return json.loads(p.read_text("utf8"))
def hash_file(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def motion(n):
    return [(7.,36.,-38.),(40.,58.,6.9)] if n<72 else [(722.,754.,78.),(755.,790.,-82.2),(792.,818.,28.1),(819.,834.,-3.6)]
def analytic(start,stop,scale=1.,sr=1200.):
    a=8. if start<72 else -10.
    t=np.arange(start*sr/FPS,stop*sr/FPS+.1)/sr
    t=t*FPS
    q=np.zeros((len(t),3))
    q[:,0]=a
    for i,j,theta in motion(start):
        u=np.clip((t-i)/(j-i),0.,1.)
        v=FPS/(j-i)*scale
        q[:,0]+=theta*(10.-15.*u+6.*u*u)*u**3
        q[:,1]+=theta*30.*u**2*(1.-u)**2*v
        q[:,2]+=theta*60.*u*(1.-u)*(1.-2.*u)*v*v
    return t,np.deg2rad(q)
def audit(stills=False):
    angle=load(RIG/"angle.json")
    drive=load(RIG/"commutation.json")
    motor=load(RIG/"duty.json")
    for f in ["angle.json","commutation.json"]:
        if motor["inputs"][f]!=hash_file(RIG/f):raise RuntimeError(f)
    for tag,guess in angle["hashes"].items():
        if hash_file(WORK/tag/"assembly.FCStd")!=guess:raise RuntimeError(tag)
    inertia=motor["inertia_kgm2"]
    drag=motor["roll_Nm"]
    data=[]
    time=[]
    shots=STORY/"shots"
    for first,last in [(0,71),(721,863)]:
        t,z=analytic(first,last)
        data.append(z)
        time.append(t)
        if stills:
            frames=[load((STORY/"rotor" if 721<=f<791 else shots)/f"{f:04}.json")["yaw"] for f in range(first,last+1)]
            if max(abs(np.rad2deg(z[::50,0])-frames))>.0001:raise ValueError("camera and motor pose")
    state=np.vstack(data)
    peak=np.abs(state).max(0)
    off=np.abs(analytic(721,863,scale=3.)[1]).max(0)
    if peak[0]>np.deg2rad(angle["manual"]) or peak[1]>5. or peak[2]>6.5 or off[1]<=5. or off[2]<=6.5:raise ValueError((peak,off))
    trials=[]
    for ref in drive["demand"]["trial"]:
        field=ref["airgap_fundamental_peak_T"]
        load_t=ref["bearing_and_flex_Nm"]+drag
        speed=state[:,1]
        req=inertia*state[:,2]+load_t*np.sign(speed)
        i=req/ref["kt_Nm_A"]
        duty=abs(i)*(drive["demand"]["worst_line_20C_ohm"]*(1.+.00393*65.)+.88)+ref["kt_Nm_A"]*np.abs(speed)
        trials.append(dict(field_T=field,bearing_and_flex_Nm=load_t,torque_Nm=max(abs(req)),current_A=max(abs(i)),mains_V=max(duty),
            within_assumed_driver=bool(max(abs(i))<=.963 and max(duty)<10.)))
    if not any(abs(x["field_T"]-.35)<.001 and x["within_assumed_driver"] for x in trials):raise ArithmeticError(trials)
    limit=.963
    histories={}
    fixed=[]
    for ix,r in enumerate(trials):
        kt=drive["demand"]["trial"][ix]["kt_Nm_A"]
        load_t=r["bearing_and_flex_Nm"]
        room=kt*limit-load_t
        if room<=0:
            fixed.append(dict(mode="cannot hold"))
            continue
        scale=min(1.,math.sqrt(.97*room/(inertia*peak[2])))
        fits=[]
        for first,last in [(0,71),(721,863)]:
            t,m=analytic(first,last,scale)
            amps=(m[:,2]*inertia+load_t*np.sign(m[:,1]))/kt
            volts=np.abs(amps)*(drive["demand"]["worst_line_20C_ohm"]*(1.+.00393*65.)+.88)+kt*np.abs(m[:,1])
            track=np.column_stack([(t-first)/FPS/scale,m,amps,volts])
            histories["case_%s_at_%s"%(ix,first)]=track
            fits.append(track)
        modified=np.concatenate(fits)
        if np.max(np.abs(modified[:,4]))>limit or max(modified[:,5])>10. or max(abs(modified[:,2]))>5.:raise ArithmeticError("current schedule")
        fixed.append(dict(mode="rescaled" if scale<1. else "original",speed_factor=scale,
           original_A=float(r["current_A"]),derated_A=float(np.abs(modified[:,4]).max()),
           peak_rad_s=float(abs(modified[:,2]).max()),accel_rad_s2=float(abs(modified[:,3]).max())))
    if not any(not x["within_assumed_driver"] and y["mode"]=="rescaled" for x,y in zip(trials,fixed)):raise ValueError("sensitivity")
    np.savez_compressed(STORY/"yaw_profiles.npz",**histories)
    print("sensitivity",[x for x in fixed if x["mode"]!="original"],flush=True)
    report=dict(profiles=fixed,peak_yaw_deg=np.rad2deg(peak[0]),peak_velocity_rad_s=peak[1],peak_acceleration_rad_s2=peak[2],overcrank_3x=off.tolist(),
       samples=len(state),hz=1200.,demand=trials,frame_readback=stills,source=hash_file(RIG/"duty.json"),renders=hash_file(ROOT/"blender/field_studio.py"),
       scope="12.8 head tracking beats only, including the separate stator cut. Rigid yaw with resistive torque, not a physical test. Cuts excluded.")
    print(peak,"T,A",[(v["field_T"],round(float(v["current_A"]),3)) for v in trials],flush=True)
    (STORY/"yaw_film.json").write_text(json.dumps(report,indent=1),"utf8")
if __name__=="__main__":audit("--frames" in sys.argv)
