from pathlib import Path
import sys,math,subprocess,base64,json
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
import assembly_service as service
import assembly_take as take
from assembly_sources import AS_BUILT,sha,get,dump,np
from collections import Counter
STAGE=AS_BUILT/"assembly_film"
X=np.array([[1.,0.,0.],[0.,0.,1.],[0.,-1.,0.]])
D=AS_BUILT/"web_tool"
def encoded(v):
    return base64.b64encode(np.asarray(v,dtype="<f4").tobytes()).decode("ascii")

def groups(parts,pose):
    layout=get(STAGE/"layout.json")
    audit=get(STAGE/"release_audit.json")
    if (audit["take"]!=sha(Path(take.__file__)) or layout["source"]!=sha(take.PANEL) or audit["source"]!=layout["source"] or audit["schedule"]!=sha(STAGE/"layout.json")):raise ValueError("schedule")
    moves,byid=take.tags(parts,pose,tuple(layout["spacing"]))
    names={r:list(keys) for r,keys in moves.items()}
    for k in sorted(set(parts)-set(byid)):
        if not k.startswith("Wheel_OffRoad_"):raise ValueError(("unassigned",k))
        side=k.split("_")[-1]
        grip=next((arm for arm in ("A","B") if "_Grip_"+arm+"_" in k),None)
        stem="Grip_"+grip if grip else "Tread"
        matching="Wheel_Standard_"+stem+"_"+side
        r=byid[matching]
        if r.peg!=pose["pegs"][k]:raise ValueError(("tire seat",matching,k))
        names[r].append(k)
    if Counter(k for ks in names.values() for k in ks)!=Counter(parts.keys()):raise ValueError("part coverage")
    result={}
    current=service.tracks()
    for old,keys in names.items():
        for k in keys:
            r=service.rule_for(k,old,parts[k])
            if k in current and r!=current[k]:raise ValueError(("track",k))
            result.setdefault(r,[]).append(k)
    if set(current)-parts.keys():raise ValueError("service coverage")
    return result

def revision():
    return {p.relative_to(ROOT).as_posix():sha(p) for p in [Path(take.__file__),Path(service.__file__),Path(__file__),STAGE/"layout.json"]}

def samples(poses,rows=None):
    channels={}
    objects={}
    bends={}
    for k,(r,keys) in enumerate(poses.items()):
        name="M"+str(k)
        ref=np.asarray(rows["global_mm"][r.peg])
        values=[]
        weights=[]
        ring=any(k.startswith(service.CLIP) for k in keys)
        if ring and r.shape:raise ValueError("clip attached to cable")
        for frame in range(101):
            t=frame/100.
            m=take.local(r,t,ref)
            x=np.eye(4)
            x[:3,:3]=X@m[:3,:3]@X.T
            x[:3,3]=(X@m[:3,3])*.001
            if frame==0 and np.max(abs(x-np.eye(4)))>1e-8:raise ValueError(("origin",name))
            values.append(x.T.ravel())
            if r.shape:weights.append(np.linalg.norm(take.target(r,t))/np.linalg.norm(take.target(r,take.key_time(r))))
            if ring:weights.append(take.ease(t,.436,.456))
        channels[name]=dict(peg=r.peg,matrices=encoded(values),weight=weights or None)
        for s in keys:
            objects[s]=name
            if r.shape or s.startswith(service.CLIP):bends[s]=r
    return dict(drive_release=revision(),take=sha(Path(take.__file__)),schedule=sha(STAGE/"layout.json"),source=sha(take.PANEL),paths=channels,objects=objects),bends
def compile_take(parts,pose):
    return samples(groups(parts,pose),pose)[0]
def attach(rig,glb,parts,pose):
    packet,bends=samples(groups(parts,pose),pose)
    cmd=["node",str(ROOT/"scripts/read_flexible_mesh.cjs"),str(glb)]
    result=json.loads(subprocess.check_output(cmd,input=json.dumps(list(bends)).encode()))
    buffers={}
    for k,r in bends.items():
        record=result[k]
        v=np.frombuffer(base64.b64decode(record["position"]),"<i2").reshape((-1,3))
        if record["min"]!=v.min(0).tolist() or record["max"]!=v.max(0).tolist():raise ValueError(("GLB bounds",k))
        scale=np.array(record["scale"])
        t=np.array(record["translation"])
        p=1000.*((v*scale+t)@X)
        if k.startswith(service.CLIP):
            u=service.deformed(k,p,1.)-p
            values=packet["paths"][packet["objects"][k]]["weight"]
            residual=max(float(np.linalg.norm(p+w*u-service.deformed(k,p,i/100.),axis=1).max()) for i,w in enumerate(values))
            if residual>.02:raise ValueError(("clip travel",k,residual))
        else:u=take.offset(r,p,take.key_time(r))
        delta=(u@X.T)*.001/scale
        if np.max(np.abs(delta))<=1.e-6:raise ValueError(("closed",k))
        buffers[k]=dict(n=len(v),delta=encoded(delta),extent=np.max(abs(u),axis=0).tolist())
    packet["bends"]=buffers
    packet["model"]=sha(glb)
    rig["exploded"]=packet
    print("Trajectory",len(packet["objects"]),len(packet["paths"]),len(buffers),flush=True)
    return packet

def rebind():
    book=get(take.PANEL)
    parts={r["id"]:r for r in book["parts"]}
    poses=get(take.SEATS)["pose"]
    rig=get(D/"rig.json")
    data=attach(rig,D/"beni_full.glb",parts,poses)
    dump(D/"projection.json",data)
    print(len(data["objects"]),data["take"],flush=True)
if __name__=="__main__":rebind()
