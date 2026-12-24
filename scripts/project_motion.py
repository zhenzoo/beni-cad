from running_camera import *
from assembly_sources import side
from rig_motion import motion_frames
from collections import defaultdict
from scipy.spatial import ConvexHull
import math
def turn_z(a):
    c,s=math.cos(a),math.sin(a)
    return np.array([[c,-s,0.,0.],[s,c,0.,0.],[0.,0.,1.,0.],[0.,0.,0.,1.]])
def outline(proxy=True):
    groups=defaultdict(list)
    cache=dict(np.load(TAPE/"studio.npz")) if proxy else {}
    include=("Wheel_Standard_","Wheel_Index_Dot","Wheel_Quick_Plate","Thigh_Service_Screw","Knee_Hinge_Shaft","Knee_Recessed_Nut","Knee_Rocker","Thigh_Carrier","Knee_Shields","Hip_Crown","Hip_Main_Bearing","Hip_Flange","Battery_Grip","Battery_Quick","Stereo_Window","Head_Exhaust","Panel_")
    for j,r,v,i,b in meshes(catalog()[0],keep=lambda k,j,r:r.get("is_outer_shell") or k.startswith(include)):
        key=r["id"]
        sign=side(key)
        role=r["motion"]
        if j in ("cap03","visor03","roof04","lens05","ears05","voice04","recess01") or (j=="swivel02" and role=="yaw_rotor"):
            role="face"
        elif role not in ("thigh","shin","rocker","hip_case","pulley","wheel","hub"):role="body"
        if role in ("face","body"):sign=1
        tag="fin" if key in ("Head_FinL","Head_FinR") else "pack" if key=="Battery_Pack_Housing" else "tread" if key.startswith("Wheel_Standard_Tread") else role
        groups[role,sign,tag].append(cache.get(key+"v",v))
    out={}
    for k,verts in groups.items():
        v=np.vstack(verts).astype("f8")
        out[k]=v[ConvexHull(v).vertices]
    return out
def assemble(row):
    q=row["q"]
    rot=rotate(q[2])
    x,z=wheel_center(*q[3:5])
    loc=cast(rot,np.array([x,0.,z]))
    base=move(*row["wheel"])@turn_z(row["yaw"])@move(*(-loc))@rot
    out={}
    for s,angle in zip((1,-1),row["spin"]):
        t=motion_frames(q[3],q[4],spin=angle-q[2],side=s,base=base)
        t.update(face=base@turn_z(row["head"]),body=base)
        out[s]=t
    return out
def project(v,xyz):
    local=(xyz-np.asarray(v.target))@np.asarray(v.basis()).T
    return local[:,:2]*[1080.,-1080.]/(v.height_mm-local[:,2:3]*20.25/v.lens)+[v.u,v.v]
def box(uv):
    u,v=uv.min(0)
    x,y=uv.max(0)
    return np.array([u,v,x,y])
def extents(row,points):
    transforms=assemble(row)
    v=View(**row["view"])
    bins=defaultdict(list)
    minima={}
    tips={}
    for (motion,s,tag),p in points.items():
        world=cast(transforms[s][motion],p)
        if tag=="tread":
            radial=world[np.argmin(world[:,2])]
            tips[s]=dict(mm=radial,px=project(v,radial[None,:])[0])
        group="leg" if tag in ("thigh","shin","rocker","hip_case","pulley","wheel","hub","tread") else "head" if tag in ("fin","face") else "body"
        corners=box(project(v,world)).reshape(2,2)
        bins[group].append(corners)
        minima[tag]=min(minima.get(tag,math.inf),float(world[:,2].min()))
    low=min(minima.values())
    bounds={k:box(np.concatenate(r)) for k,r in bins.items()}
    bounds["frame"]=box(np.vstack(list(bounds.values())).reshape(-1,2))
    return dict(box=bounds,ground=low,ends=tips,z=minima)
def check(seq,data):
    problems=dict(clock=[],floor=[],edges=[],rotation=[],physics=[],incomplete=[])
    peak={group:get(TAPE/(STARTS[group]+".json"))["electrical"]["peak_A"] for group in ["soft","high"]}
    for f,(row,out) in enumerate(zip(seq,data)):
        key=row["group"]
        if abs(row["clock_s"]-track_time(f,key))>1.e-7:problems["clock"].append(f)
        if row["source"]!=STARTS[key]:problems["incomplete"].append(f)
        v=row["q"]
        if not row["air"] and abs(out["ground"])>.016 or abs(out["z"]["tread"]-min(row["bottom"]))>.016:problems["floor"].append(f)
        if key in peak and (abs(row["current"]-peak[key])>1e-4 or row["air"] and row["bottom"][0]<-1.e-6):problems["physics"].append(f)
        x,y,u,w=out["box"]["frame"]
        if x<16 or y<16 and not 64<=f<=86 or u>1904 or w>1064:problems["edges"].append(f)
        if key=="run" and abs(row["speed"]*1000.-8.e3)<1. and f<317:
            prev=seq[f-1]
            slip=(v[5]-prev["q"][5])*RADIUS*.001+v[0]-prev["q"][0]
            if abs(slip)>.001:problems["rotation"].append(f)
        if 176<=f<=227 and (not row["air"] or row["q"]!=seq[176]["q"] or abs(out["z"]["tread"]-250.)>.08):problems["physics"].append(f)
    if len(data)!=END or len(seq)!=END:problems["incomplete"].append(END)
    return problems
def main():
    import copy
    doc=get(TAPE/"timeline.json")
    points=outline()
    rows=doc["rows"]
    geometry=[extents(r,points) for r in rows]
    for a,b in zip(CUTS,CUTS[1:]):
        x=np.array([z["box"]["frame"] for z in geometry[a:b]])
        print(a,b,"box",np.rint(box(x.reshape(-1,2))),"wheel",np.rint(box(np.array([z["box"]["leg"] for z in geometry[a:b]]).reshape(-1,2))),flush=True)
    failures=check(rows,geometry)
    for i in [0,78,83,85,168,176,212,301,390,398,411]:
        print(i,np.rint(geometry[i]["box"]["frame"]),{k:round(geometry[i]["z"][k],4) for k in ("fin","pack","tread")})
    wrong=copy.deepcopy(rows)
    bad=copy.deepcopy(geometry)
    wrong[135]["clock_s"]+=1./RATE
    wrong[290]["source"]="sprint01"
    wrong[141]["current"]=0.
    wrong[316]["q"][5]+=1.
    bad[54]["ground"]=-.6
    bad[185]["box"]["frame"][3]=1141.
    probe=check(wrong,bad)
    tests={k:(i in probe[k] and i not in failures[k]) for k,i in dict(clock=135,physics=141,floor=54,edges=185,rotation=316,incomplete=290).items()}
    report=dict(timeline=sha(TAPE/"timeline.json"),thresholds=dict(floor_mm=.016,clock_s=1.e-7),fail=failures,negative=tests,frames=geometry)
    print("exceptions",failures,tests,flush=True)
    dump(TAPE/"field_of_view.json",report)
    if any(failures.values()) or not all(tests.values()):raise RuntimeError("screening")
if __name__=="__main__":main()
