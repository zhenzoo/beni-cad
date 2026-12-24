from prime_fit import *
import itertools
from collections import Counter
from functools import lru_cache

C=ROOT/"cad/mfg_parts/optics/Prime.json"
def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
def load(i):
    return json.loads(i.read_text("utf8"))

def deck(job):
    saved=load(WORK/job/"details.json")["optics"]["prescription"]
    from prime_shift import shift
    shift(saved.get("extension_mm",0.))
    if load(WORK/job/"Prime.json" if (WORK/job/"Prime.json").is_file() else C)!=saved:raise ValueError("lens variant mismatch")
    s=stack(faces(np.array(saved["parameters"])))
    for i,(a,b,r,c,d) in enumerate(saved["elements"]):
        if [a,b,r,c,d]!=[EDGES[2*i],EDGES[2*i+1],SCALE[i],list(s[2+2*i+(i>=5),2:6]),list(s[3+2*i+(i>=5),2:6])]:raise AssertionError("shape")
    if "front_land" in saved:
        f=saved["front_land"]
        s[-1,:6]=[f["edge_mm"],1./f["clear_mm"]**2,*f["coefficients"]]
    return saved,s

def aim(s,archive,t,p,q):
    x=np.asarray(archive["parameters"])
    seed=emitter(x,t,p,q)
    height=np.full_like(t,SENSOR)
    target=np.c_[p*archive["aperture"],q*archive["aperture"],-t*TARGET,np.zeros_like(t)]
    guess=seed[:,[1,2,4,5]]
    def shoot_one(g):
        a=np.column_stack((height,g[:,:2],np.sqrt(np.maximum(.001,1.-g[:,2]**2-g[:,3]**2)),g[:,2:]))
        lines=shoot(s,a)
        last=lines[:,-1]
        value=np.stack((lines[:,12,1],lines[:,12,2],np.arctan2(last[:,4],last[:,3]),last[:,5]),axis=1)
        return value-target,lines,a
    for _ in range(10):
        old,_,_=shoot_one(guess)
        if np.max(abs(old))<1.e-10:break
        jac=np.stack([(shoot_one(guess+eps*1.e-7)[0]-old)*1.e7 for eps in np.eye(4)],axis=2)
        corr=np.linalg.pinv(jac)@old[:,:,None]
        guess-=np.clip(corr[:,:,0],[-.11,-.11,-.046,-.046],[.11,.11,.046,.046])
    error,a,u=shoot_one(guess)
    stop=a[:,12]
    v=stop[:,1:3]-.017*a[:,11,4:6]/np.maximum(.01,a[:,11,3:4])
    w=stop[:,1:3]+.017*a[:,12,4:6]/np.maximum(.01,a[:,12,3:4])
    gap=archive["aperture"]-np.maximum(np.linalg.norm(v,axis=1),np.linalg.norm(w,axis=1))
    fwd=a[:,-1,:3]+(64.-a[:,-1,0:1])*a[:,-1,3:6]/np.maximum(.01,a[:,-1,3:4])
    coords=np.concatenate([u[:,None,:3],a[:,:,:3],fwd[:,None]],axis=1)
    residual=np.max(abs(error),axis=1)
    finite=(np.min(a[:,:,6],axis=1)>0)&(np.min(a[:,:,7],axis=1)>0)&(np.min(a[:,:,9],axis=1)>0)&(np.max(abs(a[:,:,8]),axis=1)<1.e-6)&(residual<1.e-6)
    return coords,a,u,finite,residual,gap

def depart(coords):
    return np.ascontiguousarray(np.stack((coords[:,:-1,:],coords[:,1:,:]),axis=2),dtype=float)
def cast(tri,p):
    lib=ctypes.CDLL(str((KERNELS/"sight.dll").resolve()))
    pi=np.ctypeslib.ndpointer(dtype=np.int32,flags="C_CONTIGUOUS")
    lib.hit.argtypes=[ctypes.c_int,PTR,ctypes.c_int,PTR,pi,PTR]
    lib.hit.restype=None
    tri=np.ascontiguousarray(tri,dtype=float)
    p=np.ascontiguousarray(p,dtype=float)
    if tri.shape[1:]!=(3,3) or p.shape[-2:]!=(2,3):raise ValueError((tri.shape,p.shape))
    tag=np.empty(p.shape[:-2],dtype=np.int32)
    dist=np.empty(p.shape[:-2],dtype=float)
    lib.hit(len(tri),tri,tag.size,p,tag,dist)
    return tag,dist

def mechanics(job,others=("cap02","visor01","nest02"),selected=None):
    parts={}
    indexed=[]
    out=[]
    idx=[]
    sha256={}
    for name in (job,*others):
        d=WORK/name
        a=load(d/"assembly.json")
        sha256[name]=sha(d/"assembly.FCStd")
        if sha256[name]!=a["sha256"]:raise ValueError("stale key")
        with np.load(d/"assembly.npz") as obj:
            for row in a["parts"]:
                k=row["id"]
                if name.startswith("nest") and not k.startswith("PCB_Sensor"):continue
                if selected is not None and selected[k]!=name:continue
                pre=row["prefix"]
                v=obj[pre+"v"].astype(float)
                if k=="PCB_Sensor_U1_Pixel":
                    actual=v.max(0)
                    if abs(actual[0]-SENSOR)>.00001 or np.max(np.abs(.5*(actual+v.min(0))[1:]-[0.,68.75]))>.0001:raise ValueError(actual)
                    if np.min(np.ptp(v,axis=0)[1:]-[WIDTH,HEIGHT])<0.:raise ValueError("active area")
                    continue
                if v[:,0].max()<=SENSOR:continue
                v[:,2]-=68.75
                tri=v[obj[pre+"i"]]
                if len(tri)!=row["polygons"]:raise ArithmeticError(k)
                if k=="Head_Prime_IR" or "Head_Prime_Glass_" in k:parts[k]=tri;continue
                indexed.append(k)
                out.append(tri)
                idx.append(np.full(len(tri),k,dtype=object))
    return np.vstack(out),np.concatenate(idx),parts,sha256

def probe(job,others=None,target=None,selected=None):
    target=target or WORK/job
    archive,s=deck(job)
    mesh,ref,lenses,hashes=mechanics(job) if others is None else mechanics(job,others,selected)
    pts=[[0.,0.]]
    for n,r in [(8,.314),(14,.579),(18,.764),(22,.905),(26,.971)]:
        pts.extend([[r*math.cos(a),r*math.sin(a)] for a in np.arange(n)*math.tau/n])
    pts=np.asarray(pts)
    fields=np.linspace(0,1,23)
    t=np.repeat(fields,len(pts))
    p,q=np.tile(pts,(len(fields),1)).T
    coords,a,u,finite,err,gap=aim(s,archive,t,p,q)
    print("finite",finite.sum(),len(finite),"aim",np.round(np.percentile(err,[75,97,100]),7),"stop",gap.min(),flush=True)
    outer=coords[:,-2]
    clearance=np.repeat((1./np.sqrt(s[s[:,1]>0.,1]))[None,:],len(outer),axis=0)-np.linalg.norm(a[:,[2,3,4,5,6,7,8,9,10,11,13,14,15,16],1:3],axis=2)
    good=finite&(gap>0.)&(np.min(clearance,axis=1)>0.)
    pupil=t.reshape((-1,len(pts)))
    rings=np.array([len(pts)])
    baseline=np.arctan2(3.,4.)
    choices=[0.,baseline,-baseline,math.pi-baseline,math.pi+baseline,.5*math.pi,math.pi,1.5*math.pi]
    areas=[]
    neg=None
    rowset={}
    block_counts={}
    for rot in choices:
        R=np.array([[1.,0.,0.],[0.,math.cos(rot),math.sin(rot)],[0.,-math.sin(rot),math.cos(rot)]])
        pts3=coords@R
        hit,dist=cast(mesh,depart(pts3))
        edge=np.abs(pts3[:,1:3,1:])-[5.408,4.2465]
        masked=np.any(hit>=0,axis=1)
        b=np.all(edge<0.,axis=(1,2))&(~masked)&good
        extent=min(1.,WIDTH/DIAGONAL/max(1.e-8,abs(math.cos(rot))),HEIGHT/DIAGONAL/max(1.e-8,abs(math.sin(rot))))
        valid=t<=extent+1.e-6
        hits=hit[valid&good]
        report=dict(Counter(ref[hits[hits>=0]]))
        block_counts[str(round(math.degrees(rot),4))]=report
        if abs(rot-baseline)<1.e-5:
            neg=pts3
            rowset["blocked"]=masked
            rowset["inside"]=b
            rowset["objects"]=report
        ok=(b&valid).reshape(pupil.shape)
        total=np.sum(ok,axis=1)
        active=(fields<=extent+1.e-6)
        area=total[active]/len(pts)
        chief=ok[active,0]
        areas.append(dict(azimuth_deg=math.degrees(rot),extent=float(fields[active][-1]),frequencies=total[active].tolist(),clear_chief=bool(np.all(chief))))
        print(round(math.degrees(rot),1),np.round(area[-4:],4),chief.sum(),len(chief),report,flush=True)
    good=rowset["inside"]
    ideal=np.c_[t*DIAGONAL*.5,0.*t]
    offsets=u[:,1:3]-ideal
    minus=offsets.reshape((-1,len(pts),2))
    ok=good.reshape(pupil.shape)
    stats=[]
    for i,z in enumerate(minus):
        r=z[ok[i]]
        cen=r.mean(0)
        dif=np.linalg.norm(r-cen,axis=1)
        stats.append(dict(deg=fields[i]*math.degrees(TARGET),sample_count=len(r),centroid_mm=cen.tolist(),rms_um=1000.*np.sqrt(np.mean(dif**2)),max_um=1000.*np.max(dif)))
    print("spots",[(round(z["deg"]),round(z["rms_um"],2),round(z["max_um"],2)) for z in stats[::3]+stats[-1:]],flush=True)
    selected=neg[good]
    test=selected.copy()
    test[:,:,1]+=.48
    fail=cast(mesh,depart(test))[0]
    impact=int(np.any(fail>=0,axis=1).sum())
    print("off-axis",impact,len(selected),dict(Counter(ref[fail[fail>=0]])))
    mask=cast(mesh[ref!="Head_Prime_Iris"],depart(selected[:12]))[0]
    if np.any(mask>=0):raise ValueError("control")
    film=np.array([[[50.59,-4.,-4.],[50.59,-4.,4.],[50.59,4.,4.]],[[50.59,-4.,-4.],[50.59,4.,4.],[50.59,4.,-4.]]])
    closed=cast(film,depart(selected))[0]
    if not np.all(np.any(closed>=0,axis=1)) or impact==0:raise ValueError("unresponsive sightline")
    lensr=coords[good]
    reverse=a[good]
    left=reverse[:,-1,3:6]
    forward=s[::-1].copy()
    forward[:,6]=1./forward[:,6]
    check=shoot(forward,np.c_[lensr[:,-2]+.013*left,-left])
    reconstructed=check[:,-1,:3]+(SENSOR-check[:,-1,:1])*check[:,-1,3:6]/check[:,-1,3:4]
    recovered=np.linalg.norm(reconstructed-lensr[:,0],axis=1)
    print("reversal",np.round(np.percentile(recovered,[25,75,95,100]),8))
    scope="Candidate 588 nm indices and full active diagonal assumed. Equal sector pupil sampling on a notional distant subject, no wavelength weighting. RMS ray intercept error only. Not distortion, sensor SNR, MTF or photographic validation."
    result=dict(hashes=hashes,mechanical_blockers=block_counts,aperture_stations=len(pts),coverage=areas,spots=stats,mode=scope,diagonal_fov_deg=155.,nominal_f_number=archive["first_order_f_number"],
        lens_clearance_mm=clearance[good].min(0).tolist(),matched_aim_rms=float(np.sqrt(np.mean(err[good]**2))),reverse_max_mm=max(recovered),
        reversals_over_1um=int(np.sum(recovered>.001)),offset_case_mm=.48,offset_obstructed=impact,source_points=len(selected),occluded_all=bool(np.all(np.any(closed>=0,axis=1))))
    np.savez(target/"rays.npz",t=t,p=p,q=q,path=coords,admit=good,recovered=recovered)
    (target/"rays.json").write_text(json.dumps(result,indent=1),"utf8")

if __name__=="__main__":probe(sys.argv[1])
