from assembly_layout import *
from assembly_director import SETS,view
from drive_fit import manifold,mf
from scipy.spatial import ConvexHull
from functools import lru_cache

PAIRS=[
    ("Battery_Pack_Housing","Battery_Bay_Housing"),
    ("Chest_Protection_Plate","Front_Torso_Shell"),
    ("Chest_Protection_Plate","Rear_Service_Cover"),
    ("Chest_Protection_Plate","Main_Structural_Frame"),
    ("Front_Torso_Shell","Rear_Service_Cover"),
    ("Front_Torso_Shell","Main_Structural_Frame"),
    ("Rear_Service_Cover","Main_Structural_Frame"),
    ("Chest_Protection_Plate","Base_Cushion_1"),
    ("Chest_Protection_Plate","Base_Cushion_2"),
    ("Chest_Protection_Plate","Mondo_Brand_Badge"),
    ("Chest_Protection_Plate","Stereo_Barrel_Left"),
    ("Front_Torso_Shell","Head_Yaw_Cup"),
    ("Front_Torso_Shell","Head_Cowl_Ventral"),
    ("Front_Torso_Shell","Stereo_Barrel_Left"),
    ("Rear_Service_Cover","Stereo_Barrel_Left"),
    ("Rear_Service_Cover","Stereo_Bridge"),
    ("Front_Torso_Shell","Hip_Drive_Motor_Right"),
    ("Rear_Service_Cover","Hip_Drive_Motor_Right"),
    ("Head_Cowl_Dorsal","Head_Cowl_Ventral"),
    ("Thigh_Hip_Cup_Right","Hip_Dust_Cowl_Right"),
    ("Thigh_Hip_Cup_Left","Hip_Dust_Cowl_Left")]
P=Plan(tuple(get(STAGE/"layout.json")["spacing"]))

@lru_cache(None)
def read(k):
    d=P.parts[k]["drawing"]
    path=SEATS.parent/d["file"]
    if sha(path)!=d["sha"]:raise ValueError(k)
    with np.load(path) as f:
        return f["v"].astype("float64"),f["i"]

def model(r,f):
    base=P.ref[r.peg]
    return base@local(r,f.progress,base)

def borders(f,points):
    uv,d=project(f.view,points[None,:,:])
    low=uv[0].min(0)
    high=uv[0].max(0)
    return np.array([low[0],low[1],1920.-high[0],1080.-high[1]])

def group_bounds():
    q={}
    for r,ks in P.table.items():
        ps=[]
        for k in ks:
            if r.shape or "Wheel_Standard_Tread_" in k:ps.append(read(k)[0])
            else:ps.append(P.corners[k])
        a=np.concatenate(ps,axis=0)
        if not r.shape and len(a)>8:
            a=a[ConvexHull(a).vertices]
        q[r]=a
    return q

def aperture():
    frames={}
    q=group_bounds()
    for name,a,b,_ in SETS:
        if name not in ("body","pack","drive","spread","refit","home"):continue
        w=[]
        for i in range(a,b):
            f=view(i)
            z=[]
            for r,pts in q.items():
                g=model(r,f)
                v=pts+offset(r,pts,f.progress) if r.shape else pts
                z.append(transformed(v,g))
            margin=borders(f,np.concatenate(z))
            if np.min(margin)<8.:
                m=[]
                for r,pts in q.items():
                    g=model(r,f)
                    v=pts+offset(r,pts,f.progress) if r.shape else pts
                    bb=borders(f,transformed(v,g))
                    if not r.shape and np.min(bb)<8.:
                        for k in P.table[r]:
                            if np.min(borders(f,transformed(P.corners[k],g)))<8.:
                                m.append(borders(f,transformed(read(k)[0],g)))
                            else:m.append(borders(f,transformed(P.corners[k],g)))
                    else:m.append(bb)
                margin=np.array(m).min(0)
            w.append(margin)
        mat=np.array(w)
        frames[name]=dict(first=a,last=b-1,min_px=mat.min(0).round(3).tolist(),at=(mat.argmin(0)+a).tolist())
        print(name,frames[name],flush=True)
    rejected=[k for k,m in frames.items() if min(m["min_px"])<=0.]
    test=view(0)
    from dataclasses import replace
    test.view=replace(test.view,u=0.)
    neg=borders(test,np.concatenate(list(P.apply(0.).values())))
    if neg[0]>=0.:raise RuntimeError(("negative aperture",neg))
    dump(STAGE/"camera_check.json",dict(model=sha(PANEL),frames=frames,border_order=["left","top","right","bottom"],negative_shift_px=neg.tolist(),rejected=rejected))
    if rejected:raise ValueError(rejected)

def inter():
    readings=[]
    allposes=sorted(set([view(i).progress for name,a,b,t in SETS if t=="release" for i in range(a,b)]))
    proxies={}
    for k in {s for pair in PAIRS for s in pair}:
        v,j=read(k)
        m=manifold(v,j)
        if m.status()!=mf.Error.NoError or m.volume()<=0.:raise ValueError((k,m.status(),m.volume()))
        proxies[k]=m
    @lru_cache(None)
    def bent(k,t):
        v,j=read(k)
        moved=v+offset(P.ids[k],v,t)
        part=manifold(moved,j)
        if part.status()!=mf.Error.NoError:raise ValueError((k,t,"deformed shape"))
        return part,moved.min(0),moved.max(0)
    for x,y in PAIRS:
        r,s=P.ids[x],P.ids[y]
        touched={}
        a,b=proxies[x],proxies[y]
        out=[]
        vol=(a^a).volume()
        if vol<=1. or abs(vol-a.volume())>1e-3:raise ValueError(("overlap control",x,vol,a.volume()))
        if s.shape:raise ValueError(("unhandled deformer",y))
        for t in allposes:
            f=view(0)
            f.progress=t
            M=np.linalg.inv(model(r,f))@model(s,f)
            sig=tuple(np.round(M[:3,:].ravel(),9).tolist()+target(r,t).tolist())
            if sig in touched:continue
            bounds=transformed(P.corners[y],M)
            if r.shape:left,lo,hi=bent(x,t)
            else:left,lo,hi=a,P.corners[x].min(0),P.corners[x].max(0)
            gap=np.minimum(bounds.max(0),hi)-np.maximum(bounds.min(0),lo)
            touched[sig]=True
            if min(gap)<1.e-5:continue
            b0=b.transform(np.ascontiguousarray(M[:3,:]))
            h=left^b0
            if h.status()!=mf.Error.NoError:raise ValueError((x,y,t,h.status()))
            out.append([float(max(0.,h.volume())),t])
        hit=max(out) if out else [0.,None]
        e=dict(objects=[x,y],poses=len(touched),narrow=len(out),max_intersection_mm3=hit[0],progress=hit[1],positive_control_mm3=vol,overlaps=[q for q in out if q[0]>.003])
        print(x,y,len(touched),len(out),hit,flush=True)
        readings.append(e)
        dump(STAGE/("swept_contacts"+("_"+sys.argv[2] if len(sys.argv)>2 else "")+".json"),dict(model=sha(PANEL),take=sha(ROOT/"cad/assembly_take.py"),progress_count=len(allposes),sampled=readings))
    if any(row["overlaps"] for row in readings):raise ValueError("intersecting surfaces")

if __name__=="__main__":
    if "inter" in sys.argv:inter()
    else:aperture()
