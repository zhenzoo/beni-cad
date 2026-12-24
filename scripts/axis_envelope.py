from drive_fit import *
from hashlib import sha256
from axis_ratio import register,RATIO,ROLES
from kinematics import DRIVE
from xml.etree import ElementTree as ET

def yaw_inertia(v,i,grams,center):
    offset=np.r_[center[0],0,center[1]]
    a=v.astype(np.float64)-offset
    a[:,1]-=a[:,1].mean()
    f=a[i]
    vol=np.einsum("ij,ij->i",f[:,0,:],np.cross(f[:,1,:],f[:,2,:]))/6.
    p=f[:,:,(0,2)]
    r2=(np.sum(p*p,axis=(1,2))+np.sum(np.sum(p,axis=1)**2,axis=1))*.05
    return float(np.sum(vol*r2)/np.sum(vol)*grams*1.e-9)

def select(sets):
    buckets={}
    identities={}
    focus=set()
    for tag in sets:
        p=WORK/tag
        log=json.loads((p/"assembly.json").read_text("utf8"))
        if sha256((p/"assembly.FCStd").read_bytes()).hexdigest()!=log["sha256"]:raise ValueError(tag)
        identities[tag]=log["sha256"]
        data=np.load(p/"assembly.npz")
        for row in log['parts']:
            key=row['id']
            if key.startswith("Wheel_OffRoad"):continue
            if tag!=sets[0]:focus.add(key)
            prefix=row['prefix']
            buckets[key]=row,data[prefix+"v"],data[prefix+"i"]
    return buckets,identities,focus

def audit(sets):
    b,source,focus=select(sets)
    coord={}
    rot={}
    mat={sgn:motion_frames(STAND_HIP,STAND_KNEE,None,0.,sgn) for sgn in (-1,1)}
    for k,(r,v,i) in b.items():
        side=-1 if k.endswith("_Right") else 1
        key=k.removesuffix("_Left").removesuffix("_Right")
        tag=ROLES.get(key,r["motion"])
        if tag in ("driver","knee_motor") and side>0:
            rot[key]=dict(axis=tag,mass_g=r["mass_g"],I=yaw_inertia(v,i,r["mass_g"],DRIVE.axis if tag=="driver" else (0,0)))
        vx=cast(mat[side].get(tag,np.eye(4)),v)
        coord[k]=None,vx.min(axis=0),vx.max(axis=0)
        b[k]=r,vx,i
    scan=set(focus)
    for k in focus:
        _,base,top=coord[k]
        for j,(_,lo,hi) in coord.items():
            if (np.minimum(top,hi)-np.maximum(base,lo)>.0001).all():scan.add(j)
    for k in sorted(scan):
        row,p,i=b[k]
        obj=manifold(p,i)
        if obj.status()!=mf.Error.NoError or obj.volume()<=0.:
            print("geometry fault",k,obj.status(),obj.volume())
            continue
        coord[k]=obj,*coord[k][1:]
    state=overlap_test(coord,sorted(focus),sorted(scan),.0004,False)
    xml=ET.parse(ROOT/"reference/repos/Open-Beni/assets/beni_base/mjcf/beni.xml")
    state["armature"]={}
    for role,model,ratio in [("driver","L1",DRIVE.ratio),("knee_motor","L2",RATIO)]:
        rot_i=sum(r["I"] for r in rot.values() if r["axis"]==role)
        sys_i=float(xml.find(".//joint[@name='"+model+"']").get("armature"))
        state["armature"][role]=dict(partial_rotor_kgm2=rot_i,ratio=ratio,reflected=rot_i*ratio**2,open_beni=sys_i)
    state.update(rotor_parts=rot,files=source,
      scope="Standard tire, nominal pose. Includes modified parts against both sides. Rotor inertia excludes wheels, bearings, planets and carriers. No gear load rating.")
    print(state["armature"],flush=True)
    print(state["pairs"],state["boolean_pairs"],len(state["unknown"]),len(state["hits"]),flush=True)
    print(state['unknown'][:3])
    for q in state["hits"][:14]:print(q)
    (WORK/sets[-1]/"motion_fit.json").write_text(json.dumps(state,indent=1),"utf8")
    return state
if __name__=="__main__":
    a=audit(sys.argv[1:])
    if a["hits"] or a["unknown"]:sys.exit(1)
