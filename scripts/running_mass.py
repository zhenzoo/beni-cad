from drive_fit import WORK,sys
from assembly_sources import *
from scipy.spatial import ConvexHull,QhullError
import time

A="knee_feed pulley thigh coupler coil rod slider crank_cage hip_balls".split()
B="shin knee_balls hub_balls rocker".split()
C="wheel hub".split()
H="knee_motor knee_motor_cage".split()
def family(t):
    if t in C:return "tread"
    if t in B:return "shin"
    if t in A:return "arm"
    if t in H:return "sun"
    if t.startswith("planet"):return t
    if t=="crank":return "crank"
    if t in ("driver","driver_cage"):return "pinion"
    return "core"
def calc(v,i):
    shift=.5*(v.min(0)+v.max(0))
    volume=0.
    cog=np.zeros(3)
    polar=0.
    for a in range(0,len(i),88000):
        p=v[i[a:a+88000]]-shift
        w=np.einsum("ij,ij->i",p[:,0],np.cross(p[:,1],p[:,2]))/6.
        s=p[:,0]+p[:,1]+p[:,2]
        volume+=w.sum()
        cog+=np.einsum("i,ij->j",w,s)*.25
        polar+=np.sum(w*(s[:,0]**2+s[:,2]**2+np.sum(p[:,:,0]**2+p[:,:,2]**2,axis=1)))*.05
    if abs(volume)<1.e-10:return None
    cog/=volume
    r2=polar/volume-cog[0]**2-cog[2]**2
    if r2<0. or (cog+shift-v.min(0)<-1.e-4).any() or (v.max(0)-cog-shift<-1.e-4).any():return None
    return volume,cog+shift,r2
def outline(v):
    try:return v[ConvexHull(v).vertices]
    except QhullError:return v
def scan(update=False,provider=catalog,folder=TAPE,prior=None):
    folder.mkdir(exist_ok=True,parents=True)
    t0=time.monotonic()
    rows,docs,old=provider()
    base=frames()
    allparts={}
    hulls={}
    errors=[]
    j=None
    if update:
        prev=prior or folder
        oldscan=get(prev/"pieces.json")
        if not prior and oldscan["parts"].keys()!=rows.keys():raise AssertionError("changed membership")
        with np.load(prev/"loops.npz") as packed:
            for k,r in oldscan["parts"].items():
                if k not in rows:continue
                source,row=rows[k]
                if r["job"]==source and oldscan["inputs"].get(source)==docs[source]["sha256"] and r["role"]==row["motion"] and r["g"]==row["mass_g"]:
                    allparts[k]=r
                    hulls[k]=packed[k]
                    if k in oldscan["estimated_mesh"]:errors.append(k)
        if hulls.keys()!=allparts.keys():raise AssertionError("outline")
    for job,r,v,i,b in meshes(rows,"both",keep=lambda k,j,r:k not in allparts):
        k,t=r["id"],r["motion"]
        if j!=job:
            j=job
            print(job,len(allparts),round(time.monotonic()-t0,2),flush=True)
        m=r["mass_g"]
        ref=r["volume_mm3"]
        M=base[side(k)].get(t)
        v=v.astype(float)
        if M is not None:v=cast(M,v)
        check=calc(v,i)
        if check is None:
            errors.append(k)
            c=(v.min(0)+v.max(0))*.5
            a=np.ptp(v,axis=0)
            r2=(a[0]**2+a[2]**2)/12.
            volume=None
        else:
            volume,c,r2=check
        result=dict(family=family(t),job=j,role=t,side=side(k),g=m,raw_mm3=volume,cad_mm3=ref,mid_mm=c,rad2_mm2=r2)
        allparts[k]=result
        points=v[:,[0,2]]
        hulls[k]=outline(points)
        result["bound"]=np.r_[v.min(0),v.max(0)]
        if m<0.:raise ValueError((k,m))
    if allparts.keys()!=rows.keys():raise AssertionError("catalog")
    np.savez(folder/"loops.npz",**hulls)
    dump(folder/"pieces.json",dict(inputs={k:r["sha256"] for k,r in docs.items()},superseded=old,parts=allparts,estimated_mesh=errors))
    print("est",len(errors),sum(allparts[k]["g"] for k in errors),errors[:7],flush=True)
    inaccurate=[k for k,r in allparts.items() if r["raw_mm3"] is not None and abs(r["cad_mm3"]-r["raw_mm3"])>max(.05*r["cad_mm3"],.0001)]
    print("changed",len(inaccurate),sorted([(allparts[k]["g"],k) for k in inaccurate],reverse=True)[:8])
if __name__=="__main__":scan("--refresh" in sys.argv)
