from loom_motion import *
from scipy.interpolate import CubicSpline
from rig_motion import cast
import igl
from functools import lru_cache
from collections import defaultdict
def read(file):
    p=AS_BUILT/(file+".npz")
    with np.load(p) as data:
        if "angles" in data:
            from cable_bend import Terminal
            return Terminal(data),data["length"],data["angles"],sha(p)
        if not np.allclose(data["lower"][0],data["upper"][0]):raise ValueError("branch")
        xs=np.r_[data["lower_hip"][::-1],data["upper_hip"][1:]]
        samples=np.concatenate([data["lower"][::-1],data["upper"][1:]])
        return CubicSpline(xs,samples),data["lengths"],xs,sha(p)
def evaluate(side,file,extra):
    t0=time.monotonic()
    curves,L,angles,digest=read(file)
    params=np.unique(np.r_[angles,*[(1.-u)*angles[:-1]+u*angles[1:] for u in np.arange(1,int(extra)+1)/(int(extra)+1.)]])
    sign=1 if side=="Left" else -1
    g=[q for q in get(WORK/"trunk02"/"assembly.json")["parts"] if q["id"].startswith("Knee_Drop_")]
    rows={q["id"]:q for q in g}
    c0,L0,raw=parameters(rows,side)
    if np.max(abs(L-L0))>.00001:raise ValueError("replaced lead")
    fixed=[]
    for j,path in enumerate(raw):
        p,l=guides(path,r=2.53,step=.052)
        begin=np.argmin(norm(p-c0[j,0]))
        if norm(p[begin]-c0[j,0])>.052:raise ValueError("anchor")
        fixed.append(p[:begin])
        if abs(l-rows["Knee_Drop_"+NETS[j]+"_"+side]["detail"]["length_mm"])>.00002:raise ValueError(("length",j,l))
    records=[]
    group=defaultdict(list)
    with np.load(AS_BUILT/"corridor.npz") as bank:
        for path in bank.files:
            k,s=path.split("#")
            if s!=str(sign) or k.startswith("Knee_Drop_"):continue
            category="rotating" if k.startswith(("Knee_ESC_","Knee_Transfer_","Knee_Phase_")) else "static"
            group[category].append((k,bank[path]))
    stops=[cKDTree(u) for u in fixed]
    raw_direction=np.tile([0.,1.,0.],(len(raw),1))
    samples=[]
    for h in params:
        c=curves(h)
        points=expand(c,1021)
        samples.append(expand(c,861))
        cmat=rotate(.3-h)
        mate=norm(points[:,-1]-c0[:,-1]@cmat[:3,:3]).max()
        target=raw_direction@cmat[:3,:3]
        tail=c[:,-1]-c[:,-2]
        d=tail/norm(tail)[:,None]
        residual=norm(np.cross(target,d)).max()
        if (d*target).sum(1).min()<0:raise ValueError("reversed terminal")
        clearance=[]
        for j,pts in enumerate(points):
            arc_lengths=np.r_[0.,norm(np.diff(pts,axis=0)).cumsum()]
            for k,tree in enumerate(stops):
                trial=pts if j!=k else pts[arc_lengths>=2.]
                clearance.append(tree.query(trial)[0].min()-W[j]-W[k])
            ii,jj=cKDTree(pts).query_pairs(1.42,output_type="ndarray").T
            idx=(arc_lengths[jj]-arc_lengths[ii])>=2.
            if idx.any():clearance.append(norm(pts[ii[idx]]-pts[jj[idx]]).min()-W[j]*2)
        s=verify(c,L)
        q=dict(hip=h,length_mm=s[0],bend_mm=s[1],lead_gap_mm=s[2],terminal_mm=mate,tangent_sine=residual,stub_self_mm=min(clearance),delta_mm=dict())
        records.append(q)
    for category,targets in group.items():
        for k,p in targets:
            vertices=p.reshape(-1,3)
            ids=np.arange(len(vertices),dtype=np.int64).reshape(-1,3)
            tree=igl.AABB()
            tree.init(vertices,ids)
            lo,hi=vertices.min(0),vertices.max(0)
            for r,points in zip(records,samples):
                h=r["hip"]
                v=points.reshape(-1,3)
                if category=="rotating":v=cast(rotate(.3-h),v)
                mask=((lo-.85<v)&(v<hi+.85)).all(1)
                if not mask.any():continue
                dist,face,x=tree.squared_distance(vertices,ids,np.ascontiguousarray(v[mask],dtype=np.float64))
                tags=np.flatnonzero(mask)
                z=np.sqrt(np.maximum(dist,0.))-W[tags//861]
                j=np.argmin(z)
                idx,step=divmod(int(tags[j]),861)
                r["delta_mm"][k]=[round(float(z[j]),6),NETS[idx],step,points[idx,step].round(5).tolist()]
    bounds={}
    for k in set().union(*(r["delta_mm"] for r in records)):
        r=min((q for q in records if k in q["delta_mm"]),key=lambda x:x["delta_mm"][k][0])
        bounds[k]=[r["hip"],*r["delta_mm"][k]]
    limits=[len(params),max(float(r["length_mm"]) for r in records),min(float(r["bend_mm"]) for r in records),min(float(r["lead_gap_mm"]) for r in records),max(float(r["terminal_mm"]) for r in records)]
    limits.extend([max(float(r["tangent_sine"]) for r in records),min(float(r["stub_self_mm"]) for r in records)])
    print(limits,flush=True)
    for k in sorted(bounds,key=lambda k:bounds[k][1])[:12]:print(k,bounds[k],flush=True)
    dump(AS_BUILT/(file+"_obstacles.json"),dict(hash=digest,side=side,corridor=sha(AS_BUILT/"corridor.npz"),samples=records,closest=bounds,summary=limits))
    print("done",time.monotonic()-t0)
if __name__=="__main__":evaluate(*sys.argv[1:])
