from pathlib import Path
import json,math,time,sys,shutil,hashlib
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"cad"))
from assembly_sources import AS_BUILT,sha,get,dump,side
from assembly_playback import compile_take as paths
from rig_motion import motion_frames
from kinematics import STAND_HIP,STAND_KNEE,KNEE_LIMITS,DRIVE
DIRECTORY=AS_BUILT/"web_tool"
MODELS=ROOT/"web/assets/models"
DATA=AS_BUILT/"studio04"
CATALOG=AS_BUILT/"studio02/catalog.json"
PARTS=MODELS/"parts_manifest.json"
X=np.array([[1.,0.,0.],[0.,0.,1.],[0.,-1.,0.]])
def triplet(m):
    q=X@m[:3,:3]@X.T
    if max(abs(q[:2,2]))>1e-7 or abs(q[2,2]-1.)>1e-7:raise ValueError("joint basis")
    return (*(X@m[:3,3]*.001),math.atan2(q[1,0],q[0,0]))

def place(m):
    x,y,z,t=triplet(np.asarray(m))
    return dict(translation=[round(v,11) for v in (x,y,z)],rotation=[0,0,math.sin(t*.5),math.cos(t*.5)])

def sheet(images,cache,key):
    if not images:return None
    token=tuple(images)
    if token in cache:return cache[token]
    if key.startswith("PCB_CPU_Mask") or key.startswith("PCB_ISP_Mask"):width=1536
    elif "Mask" in key or key=="PDB_Soldermask":width=1024 if len(images)==1 else 936
    elif key=="Battery_Data_Plate":width=1024
    elif key.endswith("_Wrap"):width=512
    else:width=368 if "_U1" in key else 228
    textures=[]
    for rel in images:
        with Image.open(ROOT/rel) as im:
            t=im.convert("RGB")
            t.thumbnail((width,width),Image.Resampling.LANCZOS)
            textures.append(t)
    w=max(t.width for t in textures)
    h=max(t.height for t in textures)
    atlas=Image.new("RGB",(w,h*len(textures)))
    for i,t in enumerate(textures):
        if t.size!=(w,h):t=t.resize((w,h),Image.Resampling.LANCZOS)
        atlas.paste(t,(0,i*h))
    file="materials/"+str(len(cache))+".jpg"
    atlas.save(DIRECTORY/file,quality=92 if w>700 else 89,subsampling=0,optimize=True)
    cache[token]=file
    return file

def mechanics(parts,pose):
    g=pose["groups"]
    parents={}
    for k,r in parts.items():
        tag=pose["pegs"][k]
        if tag.startswith(("Mod_","Head_")):continue
        parents.setdefault(tag,(r["motion"],side(k)))
    base=np.eye(4)
    def sample(h,b,s):
        x={t:motion_frames(h,b,spin=s,side=t) for t in (1,-1)}
        world={k:x[d][m] for k,(m,d) in parents.items()}
        return {k:triplet(np.linalg.inv(world.get(g[k],base))@m) for k,m in world.items()}
    h,k=pose["attitude"]["joints_rad"]
    x0=sample(h,k,0.)
    for name,data in x0.items():
        y=triplet(np.array(pose["matrices"][name]))
        if np.max(np.abs(np.array(y)-np.asarray(data)))>1e-6:raise ValueError((name,data,y))
    q=np.linspace(*KNEE_LIMITS,513)
    samples=[sample(h,b,0.) for b in q]
    hr=sample(h+.021,k,0.)
    sr=sample(h,k,.027)
    coeff={}
    for name in x0:
        slope=(np.array(hr[name])-x0[name])/.021
        s2=(np.array(sr[name])-x0[name])/.027
        raw=np.array([a[name] for a in samples])
        raw[:,3]=np.unwrap(raw[:,3])
        if np.max(np.ptp(raw,axis=0))<1e-9:raw=raw[:1,:]
        data=dict(hip=slope.round(9).tolist(),spin=s2.round(9).tolist(),knee=raw.round(9).tolist())
        if name.startswith("Mechanism_driver"):
            data["pivot"]=[float(v)*.001 for v in DRIVE.axis]
        if parents[name][0] in ("hub","hub_balls"):
            from kinematics import L2
            if "_Shin_" not in g[name]:raise ValueError(("hub parent",name))
            data["pivot"]=[0.,-L2*.001]
        coeff[name]=data
    return dict(lo=q[0],hi=q[-1],hip=h,knee=k,groups=coeff)

def main():
    d=get(PARTS)
    atlas=get(CATALOG)
    corners=get(DATA/"corners.json")
    if sha(PARTS)!=corners["manifest"] or sha(CATALOG)!=corners["geometry"] or sha(DATA/"corners.bin")!=corners["buffer"]:raise RuntimeError("geometry mismatch")
    parts={r["id"]:r for r in d["parts"]}
    pose=atlas["pose"]
    if parts.keys()!=corners["items"].keys() or parts.keys()!=pose["pegs"].keys():raise ValueError("inventory")
    (DIRECTORY/"materials").mkdir(exist_ok=True,parents=True)
    cache={}
    rig=mechanics(parts,pose)
    tracks=paths(parts,pose)
    source=dict(items={},groups={},manifest=sha(PARTS),cad=d["sources"]["cad"],binary=corners["buffer"])
    for k,t in pose["matrices"].items():
        source["groups"][k]=dict(parent=pose["groups"].get(k),**place(t))
    source["groups"]["Head_Yaw_Group"]=dict(parent="Mod_05_Head_Gimbal_Module")
    weights={}
    for k,g in pose["pegs"].items():weights.setdefault(g,set()).add(corners["items"][k]["yaw"])
    for k,r in parts.items():
        rec=corners["items"][k]
        group=pose["pegs"][k]
        f=rec["yaw"]
        parent=group
        if f==1. and group.startswith("Head_"):
            if len(weights[group])>1:
                parent=group+"_Rotor"
                source["groups"][parent]=dict(parent="Head_Yaw_Group")
            else:source["groups"][group]["parent"]="Head_Yaw_Group"
        elif f:
            name=group+"_"+str(round(f*10000))
            source["groups"][name]=dict(parent=group,extras=dict(follow=f))
            parent=name
        if r["drawing"]["triangles"]!=rec["triangles"]:raise ValueError(k)
        source["items"][k]=dict(parent=parent,texture=sheet(rec["images"],cache,k),material=r["material_key"],cmf=r["cmf"],
           outside=rec["outside"],display=rec["display"],offset=rec["offset"],size=rec["size"],vertices=rec["vertices"],triangles=rec["triangles"])
    dump(DIRECTORY/"mesh.json",source)
    dump(DIRECTORY/"rig.json",dict(drive=rig,exploded=tracks))
    dump(DIRECTORY/"pcb_layers.json",dict(boards=d["boards"],sections=d["copper_sections"],count=d["board_count"],manifest=sha(PARTS)))
    print("web scene",len(source["groups"]),len(source["items"]),len(cache),len(rig["groups"]),len(tracks["paths"]))
if __name__=="__main__":main()
