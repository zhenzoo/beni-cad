from drive_fit import mf,manifold
from assembly_sources import *
from fold_pose import *
from roll_path import solve,LOW,HIGH,LENGTH,THICKNESS,COPPER,RI,RO
from scipy.spatial import ConvexHull
from kinematics import wheel_center
import math
def park(provider=catalog,folder=TAPE):
    rows,docs,_=provider()
    a=frames()
    moving={k for k,(j,r) in rows.items() if k.endswith(("_Left","_Right")) and r['motion'] in a[1] and r["motion"] not in ("base","input","upper_frame","hip_case","belt","driver","driver_cage")}
    air={k for k,(j,r) in rows.items() if j in ("cap03","visor03","lens05","roof04","ears05","voice04","nest03","pocket01") or (j in FINAL_JOBS and r["parent_group"].startswith("Head_"))}
    head={}
    body={}
    origin={}
    for j,r,p,i,_ in meshes(rows,"both",True,lambda k,j,r:k in air|moving):
        k=r["id"]
        if k in air:
            head[k]=[float(p[:,2].min()),float((abs(p[:,1])+abs(p[:,0])*np.sin(RELEASE)).max())]
            if k.startswith("Head_Cowl_"):origin[k]=p,i
        else:
            t=r["motion"]
            s=side(k)
            v=cast(a[s][t],p)
            if abs(v[:,1]).min()<52.5:origin[k]=p,i
            if abs(v[:,1]).min()>52.5:body[k]=(t,s,None,abs(v[:,1]).min());continue
            if v[:,1].min()*v[:,1].max()<=0.:raise ValueError(k)
            body[k]=(t,s,p[ConvexHull(p).vertices],abs(v[:,1]).min())
    if head.keys()!=air or body.keys()!=moving:raise KeyError((moving-body.keys(),air-head.keys()))
    zlow=min(u[0] for u in head.values())
    edge=max(u[1] for u in head.values())
    print("body",len(body),"head",len(head),"z",zlow,"edge",edge,flush=True)
    near={}
    for k,(t,s,p,ym) in body.items():
        if p is None or ym>=edge+.30:near[k]=ym-edge
        elif t in ("thigh","pulley"):
            v=cast(a[s][t],p)
            if abs(v[:,1]).min()>edge+.30:near[k]=ym-edge;continue
            if np.hypot(v[:,0],v[:,2]).max()<=zlow-.35:near[k]=zlow-np.hypot(v[:,0],v[:,2]).max();continue
            w,f=origin[k]
            v=cast(a[s][t],w)
            r=np.hypot(v[:,0],v[:,2])
            span=np.maximum(zlow-r[f].max(1),abs(v[f,1]).min(1)-edge)
            near[k]=float(span.min())
        else:
            near[k]=min(max(ym-edge,zlow-np.linalg.norm(cast(frames(0.,float(b))[s][t],p)[:,(0,2)],axis=1).max()) for b in np.linspace(*KNEE_LIMITS,157))
    print("critical",sorted(near.items(),key=lambda x:x[1])[:8],flush=True)
    old=get(WORK/"swivel01/rejected.json")
    def at(yaw,s,h,b):
        name="Thigh_Return_Shell_"+("Left" if s>0 else "Right")
        v,i=origin[name]
        arm=manifold(cast(frames(h,b)[s]["thigh"],v),i)
        out={}
        for k in ("Head_Cowl_Dorsal","Head_Cowl_Ventral"):
            solid=manifold(*origin[k]).rotate((0.,0.,yaw))
            c=solid^arm
            if c.status()!=mf.Error.NoError:raise ValueError(k)
            out[k]=float(c.volume())
        return out
    logs=[]
    for s in (-1,1):
        for yaw in (-.18,0.,.18,s*14.):
            common=at(yaw,s,-1.446640625,.89158)
            logs.append(dict(s=s,yaw=yaw,volume=common))
            print(s,yaw,common,flush=True)
    fitted=[solve(float(k)) for k in np.linspace(*KNEE_LIMITS,224)]
    radius=min(p["radius"] for p in fitted)
    fit=dict(poses=len(fitted),length_mm=LENGTH,max_quadrature_error_mm=max(abs(p["length"]-LENGTH) for p in fitted),bend_radius_mm=radius,
        self_gap_bound_mm=min(p["self_gap_lower_bound"] for p in fitted),peak_outer_fiber_strain=(COPPER*.5)/radius,
        symmetric_axial_mm=[48+LOW,48+HIGH],outer_edge_to_yaw_mm=48+LOW-edge)
    trip=[]
    for deg,rps,hold in [(.21,0.,True),(0.,1.,True),(0.,0.,False),(float("nan"),0.,True)]:
        if authorize(radians(deg),radians(rps),hold):raise AssertionError(deg)
        trip.append([str(deg),rps,hold])
    out=dict(assembly={k:v["sha256"] for k,v in docs.items()},sweep=dict(count=len(body),clearances_mm=near,head_lateral_mm=edge,head_bottom_mm=zlow,
        yaw_gate_deg=degrees(RELEASE),minimum_mm=min(near.values())),check=logs,before=old,flex=fit,rejected=trip,
        scope="Triangle bounds for arbitrary swing of the upper link. Distal Y separation or 157 joint samples. Centred yaw under stated interlock. Component tolerances and cable fatigue unmeasured.")
    dump(folder/"swing.json",out)
    if min(near.values())<=0. or any(sum(r["volume"].values())>1e-5 for r in logs if abs(r["yaw"])<=.18):raise ValueError("nominal swing")
    if not any(sum(r["volume"].values())>1. for r in logs if abs(r["yaw"])>.18):raise ValueError("unexercised yaw")
if __name__=="__main__":park()
