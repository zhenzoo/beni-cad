from yaw_clearance import *
from scipy.spatial import ConvexHull
from head_interference import reject

def swept_check(park_deg=2.):
    items,sha,_=select(PLATFORM)
    _,v,t,r,h=take(GROUPS+["seat01"])
    shell=[k for k in r if r[k]["is_outer_shell"] and t[k] not in ("seat01","swivel02")]
    head=np.vstack([v[k][0] for k in shell])
    zmin=float(head[:,2].min())
    rho=np.linalg.norm(head[:,:2],axis=1)
    ztop=69.
    limit=max(float(np.linalg.norm(points[faces[np.any(points[faces,2]<=ztop,axis=1)].ravel(),:2],axis=1).max()) for points,faces in [v[k] for k in shell] if points[:,2].min()<=ztop)
    max_r=float(rho.max())
    if park_deg is not None:limit=max_r=float(np.max(abs(head[:,1])+abs(head[:,0])*np.sin(np.deg2rad(park_deg))))
    print("rotating",len(shell),zmin,limit,max_r,flush=True)
    bodies={}
    for key,(meta,a,faces) in items.items():
        tag=ROLES.get(key.removesuffix("_Left"),meta["motion"])
        if not key.endswith("_Left") or tag not in motion_frames(.3,.5) or tag in ("base","input","upper_frame"):continue
        bodies[key]=tag,a[ConvexHull(a).vertices]
    samples={}
    proof={}
    for route,source in [("lift",PACKED),("reverse",PARK)]:
        stages=[]
        nearest={}
        for t0 in np.linspace(0.,1.,385):
            q=tuple(np.array(source)*(1.-t0)+np.asarray(HOME)*t0)
            s=motion_frames(*q)
            one=[]
            for k,(tag,vv) in bodies.items():
                w=cast(s[tag],vv)
                z=float(w[:,2].max())
                y=float(abs(w[:,1]).min())
                d=max(zmin-z,y-max_r,min(y-limit,ztop-z))
                if d<nearest.get(k,[10000])[0]:nearest[k]=[d,t0,z,y]
                if d<=.37:one.append(k)
            if one:stages.append([t0,q,one])
        print(route, len(stages),sorted(nearest.items(),key=lambda a:a[1][0])[:5],flush=True)
        proof[route]=dict(minima=nearest,check_count=385,uncertain=len(stages))
        if stages:
            for t0,q,one in (stages[0],stages[len(stages)//2],stages[-1]):
                samples[route+str(round(t0,4))]=q
    d=dict(cad=sha,head=h,proof=proof,limit_mm=limit,zmax_mm=ztop,zmin_mm=zmin,max_r_mm=max_r,park_deg=park_deg,scope="Triangulated outer skin in yaw vs left leg hull bounds at discrete poses, no FPC, compliance or internal limb crossing.")
    (SAVE/("lift_park.json" if park_deg is not None else "lift.json")).write_text(json.dumps(d,indent=1),"utf8")
    if samples and park_deg is None:reject()

if __name__=="__main__":swept_check(None if "free" in sys.argv else 2.)
