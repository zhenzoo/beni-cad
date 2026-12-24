from cranial_fit import *
from kinematics import wheel_center
from scipy.spatial import ConvexHull
from axis_envelope import select,ROLES
from hashlib import sha256
import z3 as z
from collections import defaultdict

ROOT_ANGLE=5.
STOPANGLE=270.
D=math.pi/180.
GROUPS=["cap02","nest02","visor01","swivel02","roof03","lens05","ears03","voice04"]
PLATFORM=["trunk02","planet01","coil01","tails01","esc03L","esc02R"]
LAND="Head_Yaw_Limiter"
PEG="Head_Yaw_Dog"
FIX="Head_Yaw_Anchor"
SAVE=WORK/"yw03"
ACCEL=6.50

def unwrap(v):
    return np.rad2deg(np.arctan2(v[:,1].astype(float),v[:,0].astype(float)))

def play(prev,command,slack):
    if abs(command)>slack*2+1.e-7:raise ValueError("beyond stop")
    return max(command-slack,min(prev,command+slack))

def plan_move(a,b,t):
    t=np.clip(t,0.,1.)
    return a+(b-a)*t**3*(10.-15.*t+6.*t*t)

def proof(x,y,d):
    angle=z.Real("angle")
    beta=z.Real("follower")
    X=z.RealVal("%.5f"%x)
    Y=z.RealVal("%.5f"%y)
    gap=z.RealVal("%.5f"%d)
    joint=z.And(z.Abs(beta)<=gap-X,z.Abs(angle-beta)<=gap-Y)
    states={}
    for label,goal,want in [
        ("nominal",z.And(angle==STOPANGLE,joint),z.sat),
        ("follower_centered",z.And(z.Abs(angle)<=STOPANGLE,beta==angle/2,z.Not(joint)),z.unsat),
        ("beyond_physical",z.And(z.Abs(angle)>2*gap-X-Y,joint),z.unsat),
        ("seized",z.And(angle==STOPANGLE,beta==0,joint),z.unsat),
        ("beyond_manual",z.And(angle==298,joint),z.unsat)]:
        v=z.Solver()
        v.add(goal)
        observed=v.check()
        if observed!=want:raise ValueError((label,observed))
        states[label]=str(observed)
        (SAVE/("stop_"+label+".smt2")).write_text(v.to_smt2(),"utf8")
    return states

def turn_moment(v,i,g):
    t=v[i].astype(float)
    ref=v.mean(0)
    a=t-ref
    dv=np.einsum("ij,ij->i",a[:,0],np.cross(a[:,1],a[:,2]))/6.
    p=np.concatenate((np.broadcast_to(ref,(len(i),1,3)),t),axis=1)[:,:,:2]
    s=(np.sum(p**2,axis=(1,2))+np.sum(np.sum(p,axis=1)**2,axis=1))*.05
    return float(np.sum(s*dv)/np.sum(dv)*g*1.e-9)

def motor():
    bank,raw,owners,rows,sha=take(GROUPS)
    err=flood(bank,raw,[LAND,FIX,PEG])
    if err:raise RuntimeError(err)
    first=max(abs(unwrap(raw[FIX][0])))
    second=max(abs(unwrap(raw[PEG][0])))
    ap=raw[LAND][0]
    r=np.linalg.norm(ap[:,:2],axis=1)
    cuts=[float(max(abs(unwrap(ap[(r>lo)&(r<hi)])))) for lo,hi in [(17.11,18.47),(18.59,19.99)]]
    if abs(cuts[0]-cuts[1])>.001:raise ValueError(cuts)
    stop=min(cuts)-max(first,second)
    if abs(stop-135.5)>.001:raise AssertionError(stop)
    law=proof(first,second,min(cuts))
    travel=[]
    t0=0.
    pos=0.
    slide=0.
    for trg in (90.,-90.,0.,270.,-270.,0.):
        delta=abs(trg-pos)*D
        T=max(delta*1.875/ROOT_ANGLE,math.sqrt(10.*delta/(math.sqrt(3)*ACCEL)))
        for t in np.linspace(0.,1.,int(math.ceil(T*500.))+1)[1:]:
            cmd=plan_move(pos,trg,t)
            slide=play(slide,cmd,stop)
            travel.append([t0+t*T,cmd,slide])
        pos=trg
        t0+=T
    travel=np.array([[0,0,0]]+travel)
    omega=np.gradient(travel[:,1]*D,travel[:,0])
    alpha=np.gradient(omega,travel[:,0])
    if np.abs(alpha).max()>ACCEL+1.e-4:raise ArithmeticError("angular acceleration")
    if np.abs(omega).max()>ROOT_ANGLE+1.e-5 or np.abs(travel[:,1]).max()>STOPANGLE+1.e-6:raise ArithmeticError("trajectory")
    def overlap_and_clear(fixed,angle):
        peg=bank[fixed][0].rotate((0.,0.,float(angle)))
        g=bank[LAND][0]
        return abs((g^peg).volume()),g.min_gap(peg,.33)
    geom=[]
    for key in (FIX,PEG):
        test=[(a,*overlap_and_clear(key,a)) for a in [-136.55,-135.43,-90.,-2.,0.,72.,135.43,136.55]]
        if min(test[0][1],test[-1][1])<.04 or max(z[1] for z in test[1:-1])>.00001:raise AssertionError((key,test))
        geom.append(test)
    rk=[k for k in rows if rows[k].get("motion") not in ("yaw_stator","yaw_follower")]
    mass=sum(rows[k]["mass_g"] for k in rk)
    inertia=sum(turn_moment(*raw[k],rows[k]["mass_g"]) for k in rk)
    if not (0.<inertia<.002):raise ArithmeticError(inertia)
    rotor=raw["Head_Yaw_Magnets"][0]
    stator=raw["Head_Yaw_Stator"][0]
    air=float(np.min(np.linalg.norm(rotor[:,:2],axis=1))-np.max(np.linalg.norm(stator[:,:2],axis=1)))
    if air<.34:raise RuntimeError(air)
    np.savez(SAVE/"scan.npz",track=travel,omega=omega,alpha=alpha)
    result=dict(hashes=sha,openings_deg=cuts,lugs_deg=[first,second],angular_half=stop,manual=STOPANGLE,
      traveller_extremes=[travel[:,2].min(),travel[:,2].max()],states=law,peak_speed=float(abs(omega).max()),
      peak_accel=float(abs(alpha).max()),steps=len(omega),angular_gap_mm=air,motor_kgm2=inertia,moving_grams=mass,
      moment_inertia_Nm=inertia*abs(alpha).max(),contact_cases=geom,scope="Nominal rigid model with optical barrel, before sound hardware, no service loop, drag, imbalance or fatigue. Angular proof assumes coaxial sectors and a freely sliding follower. Only indicated extreme contacts sampled on mesh.")
    (SAVE/"angle.json").write_text(json.dumps(result,indent=1,default=float),"utf8")
    print({k:v for k,v in result.items() if k not in ("hashes","contact_cases","scope")},flush=True)

def envelopes():
    items,refs,_=select(PLATFORM)
    groups=defaultdict(list)
    for key,(r,v,i) in items.items():
        tag=ROLES.get(key.removesuffix("_Left"),r["motion"])
        if not key.endswith("_Left") or tag not in motion_frames(.3,.5) or tag in ("base","input","upper_frame"):continue
        groups[tag].append(v)
    shape={}
    for tag,rows in groups.items():
        pts=np.vstack(rows)
        shape[tag]=pts[ConvexHull(pts).vertices]
    return shape,refs

def clear(hip,knee,shape):
    mat=motion_frames(hip,knee)
    cloud=np.vstack([cast(mat[k],v) for k,v in shape.items()])
    x,y,z=cloud.T
    return np.array([hip,knee,*wheel_center(hip,knee),x.min(),x.max(),z.min(),z.max(),z[np.abs(y)<56.38].max()])

def folded():
    shape,sha=envelopes()
    candidates=[]
    for h in np.arange(-2.53,3.752,.012):
        for k in [.812,.91,.978,1.056,1.1,1.13446]:
            if wheel_center(h,k)[1]<-4.:continue
            a=clear(h,k,shape)
            if a[6]<-43.55 or a[4]<-93.35 or a[8]>=55.:continue
            candidates.append(a)
    if not candidates:raise RuntimeError("No storage pose")
    trial=np.array(candidates)
    score=np.maximum(.0,trial[:,5]-72.65)+.38*np.abs(trial[:,3]-16.)+.121*np.abs(trial[:,2]+14.)
    picks=trial[np.argsort(score)]
    for s in [picks[:3],picks[picks[:,0]<0][:3],picks[picks[:,0]>0][:3]]:
        print("pose",np.round(s,3),flush=True)
    np.savez(SAVE/"packed.npz",poses=picks)
    return picks

if __name__=="__main__":
    if "fold" in sys.argv:folded()
    else:motor()
