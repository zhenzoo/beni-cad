from __future__ import annotations
import math,sys,json
from pathlib import Path
import cv2
import numpy as np
from archive_turn import ROOT,CHECK,E,PACK,BODIES,FILM,read,sha

sys.path[:0]=[str(ROOT/d) for d in ("scripts","cad","blender")]
sys.path.append(str(E/"deps"))
from drive_fit import manifold,mf
from assembly_sources import cast,frames
from fold_pose import folded_pose,setpoint,authorize,RELEASE,TRAVEL,recenter
from shot_design import View


def camera(meta):
    stop=read(CHECK/"feature_screen.json")["stop"]
    assert sha(ROOT/"blender/film_brake.py")==meta["camera"]
    assert sha(FILM)==meta["film"] and meta["join"]==2620
    uv=np.array([View(**pose["view"]).project(pose["wheel"]) for pose in meta["poses"]])
    before,after=np.linalg.norm(uv[1:]-uv[:1],axis=1)
    assert before>.75>after and abs(before-stop["original_px"])<1.e-6 and abs(after-stop["revised_px"])<1.e-6
    cap=cv2.VideoCapture(str(FILM))
    i=meta["join"]-1
    assert cap.isOpened() and round(cap.get(7))==3108
    cap.set(1,i)
    assert round(cap.get(1))==i
    a,prior=cap.read()
    b,current=cap.read()
    cap.release()
    assert a and b and prior.shape==current.shape==(1080,1920,3)
    def fit(a,b):
        def tile(v):
            return cv2.cvtColor(v[360:960,900:1500],cv2.COLOR_BGR2GRAY).astype("f4")
        u,v=tile(a),tile(b)
        xy,r=cv2.phaseCorrelate(u,v)
        return float(np.linalg.norm(xy)),r
    ref,score=fit(prior,prior)
    delta,strength=fit(prior,current)
    changed,_=fit(prior,np.roll(current,round(before),axis=1))
    area=np.s_[730:945,240:900]
    track=float(cv2.absdiff(prior[area],current[area]).mean())
    assert ref<.01 and score>.99 and strength>.94 and track<1. and delta<.75<changed
    assert abs(delta-np.linalg.norm(stop["decoded"]["shift_px"]))<.01
    return dict(old_px=before,projected_px=after,decoded_px=delta,same_px=ref,altered_px=changed,confidence=strength,
        texture_mae=track,join=meta["join"],uv=uv.tolist(),aim=[r["view"]["target"][0] for r in meta["poses"]])


def overlap(z,meta,store):
    check=read(CHECK/"swing.json")
    assert sha(CHECK/"swing.json")==meta["swing"] and sha(ROOT/"scripts/folding_arc.py")==meta["reject"]
    mesh={k:(z[k],z[k+"_tri"]) for k in BODIES}
    heads=[manifold(*mesh[k]) for k in BODIES[:2]]
    h,b=-1.446640625,.89158
    def surfaces(side,h,b):
        name=BODIES[2 if side==1 else 3]
        v,f=mesh[name]
        part=manifold(cast(frames(float(h),float(b))[side]["thigh"],v),f)
        assert part.status()==mf.Error.NoError
        return part
    def volumes(part,angle):
        samples=[]
        for head in heads:
            v=head.rotate((0.,0.,float(angle)))^part
            assert v.status()==mf.Error.NoError
            samples.append(float(v.volume()))
        return np.array(samples)
    ref=surfaces(1,h,b)
    for item in check["check"]:
        got=volumes(surfaces(item["s"],h,b),item["yaw"])
        assert np.max(abs(got-[item["volume"][k] for k in BODIES[:2]]))<1.e-4
    v=np.array([[a,*volumes(ref,a)] for a in np.linspace(0.,14.,57)])
    assert v[-1,1:].sum()>100. and v[0,1:].sum()<1.e-6
    store["penetration"]=v
    bounds=[]
    for i,head in enumerate(heads):
        intersection=head.rotate((0.,0.,14.))^ref
        basis=intersection.to_mesh64()
        assert abs(intersection.volume()-v[-1,i+1])<1.e-6
        store[f"v{i}"]=basis.vert_properties[:,:3].copy()
        store[f"f{i}"]=basis.tri_verts.copy()
        bounds.append(intersection.bounding_box())
    point=np.mean(np.asarray(bounds).reshape(-1,3),axis=0).tolist()
    wait=recenter(math.radians(14.))
    sequence=[]
    for t in np.linspace(0.,wait+TRAVEL,217):
        hip,knee,yaw,action=setpoint(t,math.radians(14.),False)
        if t<wait:
            assert action=="home" and abs(hip-folded_pose(0.)[0])<1.e-8
        else:
            assert abs(yaw)<=RELEASE
        sequence.append([t,hip,knee,yaw])
    store["fold"]=np.array(sequence)
    caught=[]
    for deg,rate,lock in ((.21,0.,True),(0.,1.,True),(0.,0.,False),(14.,0.,True)):
        try:
            setpoint(wait+.04,math.radians(14.),False,math.radians(deg),math.radians(rate),lock)
        except ValueError as exc:
            assert str(exc)=="hold joints"
            caught.append([deg,rate,lock])
        else:
            raise ValueError("missing fold constraint")
    assert len(caught)==4 and authorize(RELEASE,0.,True)
    sample=[]
    for u in np.linspace(0.,1.,17):
        hip,knee=folded_pose(u)
        sample.append([u,*volumes(surfaces(1,hip,knee),0.)])
    store["centred"]=np.array(sample)
    assert np.max(store["centred"][:,1:])<1.e-5
    return dict(hip=h,knee=b,angle=14.,release_deg=math.degrees(RELEASE),wait_s=wait,
        volume_mm3=v[-1,1:].sum(),centred_mm3=v[0,1:].sum(),joint_mm=point,negatives=caught,reference=check["sweep"]["minimum_mm"])


if __name__=="__main__":
    store={}
    with np.load(PACK) as z:
        info=json.loads(str(z["meta"]))
        cam=camera(info)
        print(cam,flush=True)
        collision=overlap(z,info,store)
        print(collision,flush=True)
        store["meta"]=np.array(json.dumps(dict(camera=cam,fold=collision,proof=sha(PACK)),allow_nan=False))
    with Path(sys.argv[1]).open("xb") as f:
        np.savez_compressed(f,**store)
