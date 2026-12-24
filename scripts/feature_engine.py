from pathlib import Path
import sys,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_linkage import *
from feature_road import stroke
from feature_timeline import SHOTS,RATE
from assembly_sources import dump
from shot_design import ease,ramp

TIME={"switch":(0.,.186),"belt":(.186,.935),"gear":(.935,1.36),"spring":(1.36,1.485),"hub":(1.485,1.618)}

def follow(seq,name,start,end,m):
    t=np.linspace(start,end,2101)
    if name!="belt":return np.linspace(start,end,m)
    u=np.array([DRIVE.travel(seq.raw(a)[2][3]) for a in t])
    arc=np.r_[0.,np.cumsum(np.abs(np.diff(u)))]
    target=np.linspace(0.,1.,m)
    pitch=DRIVE.loop/DRIVE.teeth
    for blend in (.28,.2,.15,.1,.05,0.):
        path=blend*(t-t[0])/(t[-1]-t[0])+(1.-blend)*arc/arc[-1]
        times=np.interp(target,path,t)
        advance=np.max(np.abs(np.diff(np.interp(times,t,u))))
        if advance<pitch*.485:
            print("belt",arc[-1],advance,blend,np.diff(times).min(),np.diff(times).max(),flush=True)
            return times
    raise ValueError(("too much travel at this rate",arc[-1],m))
def proof():
    doc,parts=base_geometry()
    film=get(LAB/"road.json")
    table=film["shots"]
    seq=stroke("flight")
    support=table["dash"]["sequence"][0]
    home,ref=support["q"],support["base"]
    pose=get(AS_BUILT/"studio02/catalog.json")["pose"]
    data,files=fixture(parts,home)
    mtx=matrices("belt",home,ref,home)
    qualify=[]
    for k,r in parts.items():
        if k.endswith("_Right") and r["motion"] in mtx and r["variant"]!="offroad":
            basis=np.array(pose["global_mm"][pose["pegs"][k]])
            err=np.max(np.abs(basis-mtx[r["motion"]]))
            qualify.append((k,float(err)))
    print("seats",len(qualify),sorted(qualify,key=lambda k:k[1])[-3:],flush=True)
    assert max(e for k,e in qualify)<.0001
    elastic=data[ELASTIC]["track"]
    toothed=data[TEETH]["track"]
    pitch=parts[TEETH]["detail"]["pitch_mm"]
    assert abs(pitch*DRIVE.teeth-DRIVE.loop)<1.e-6
    failed=[]
    for mode in ("belt","coil"):
        try:
            if mode=="belt":RollingBelt(data[TEETH]["v"],data[TEETH]["breaks"])
            else:Helix(data[ELASTIC]["v"],REST.spring_length)
        except ValueError as error:
            if not any(c in str(error) for c in ("Nonuniform tooth pitch or order","coil mapping")):raise
            failed.append(mode)
    print("boundary",failed,flush=True)
    records={}
    peaks=[]
    checks=[]
    for name,(start,end) in TIME.items():
        m=SHOTS[name].frames
        prior=None
        offsets=data[TEETH]["breaks"][:-1]
        for f,t in enumerate(follow(seq,name,start,end,m)):
            segment,z,q,v,a=seq.raw(float(t))
            h,k=q[3],q[4]
            local=closure(k)
            world=matrices(name,q,ref,home)
            shifts=errors(q,world)
            if max(shifts)>1.e-7:raise ValueError((name,f,shifts))
            dx=DRIVE.travel(h)
            p=toothed.moved(h)
            xb=elastic.points(local.spring_length)
            tip=np.array(REST.proximal)[None,:]
            axis=np.array([math.cos(REST.angle),math.sin(REST.angle)])
            span=(xb[:,[0,2]]-tip)@axis
            clearance=abs(float(np.ptp(span))-local.spring_length)
            if clearance>.009:raise ValueError((name,f,"spring span",clearance))
            compact=(local.spring_length-SPRING_WIRE)/SPRING_TOTAL-SPRING_WIRE
            coords=toothed.arc+dx-toothed.phase
            centers=.5*(np.maximum.reduceat(coords,offsets)+np.minimum.reduceat(coords,offsets))
            intervals=np.diff(np.r_[centers,centers[0]+DRIVE.loop])
            if len(intervals)!=DRIVE.teeth or np.max(np.abs(intervals-pitch))>.0002 or not np.isfinite(p).all() or compact<=0.:raise ValueError((name,f,"pitch"))
            if prior is not None:
                move_step=abs(dx-prior)
                if name=="belt" and move_step>=pitch*.5:raise ValueError(("tooth speed",f,move_step))
            prior=dx
            checks.append([*shifts,clearance,compact])
            values=dict(group=name,local=f,source=segment["name"],time=t,local_s=z,q=q.tolist(),v=v.tolist(),acc=a,compression=local.compression,span=local.spring_length,force_N=local.force,travel=dx,
                        motor_hip=(h-STAND_HIP)*DRIVE.ratio,motor_knee=(k-STAND_KNEE)*RATIO,spin=q[5]-q[2]-h-k+STAND_HIP+STAND_KNEE)
            records.setdefault(name,[]).append(values)
            peaks.append(np.abs(v))
    print("residual",np.max(checks,0),"minimum wire gap",np.min(checks,0)[-1],flush=True)
    for name,series in records.items():
        print(name,len(series),[(round(min(r[k] for r in series),3),round(max(r[k] for r in series),3)) for k in ("compression","travel","motor_knee","spin")],flush=True)
    test=records["gear"][16]["q"]
    for i,name in enumerate(["hinge","sun","driver"]):
        w=matrices("gear",test,ref,home)
        if i==0:w["coupler"][0,3]+=.51
        else:
            key="driver" if i==2 else "knee_motor"
            w[key]=w[key]@rotate(.005)
        if errors(test,w)[i]<.0005:raise ValueError(("negative",i))
        failed.append(name)
    if len(failed)!=5:raise ValueError(failed)
    docs=list(dict.fromkeys(files+[ROOT/"cad"/f for f in ["rig_motion.py","axis_ratio.py","belt_motion.py","feature_linkage.py","kinematics.py","feature_timeline.py"]]+[Path(__file__),LAB/"road.json",AS_BUILT/"installed_fv.json",ROOT/"scripts/feature_road.py",HARDWARE]))
    record=dict(engine="flight",home=home,base=ref,sources={str(k.relative_to(ROOT)):sha(k) for k in docs},seats=len(qualify),err=np.max(checks,0).tolist(),gap_mm=float(np.min(checks,0)[-1]),coil_error=elastic.residual,peak_rad=np.max(peaks,0).tolist(),negatives=failed,sequence=records)
    dump(LAB/"drive.json",record)

if __name__=="__main__":proof()
