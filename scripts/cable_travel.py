import sys
import json
from pathlib import Path
import itertools
import numpy as np
import math
from drive_fit import read,WORK
from rig_motion import move,cast,motion_frames,xyz
from kinematics import STAND_HIP,STAND_KNEE,turn,L1
from scipy.spatial import cKDTree
import igl

SIGNALS=("A","B","GND","VM")


def guides(path,r=2.15,step=.21):
    points=[]
    length=0.
    b=path[0]
    q=np.array(path,dtype=float)
    def straight(x,y):
        d=np.linalg.norm(y-x)
        n=max(1,int(np.ceil(d/step)))
        points.extend(np.linspace(x,y,n,endpoint=False))
        return d
    u0=q[0]
    for i in range(1,len(q)-1):
        u=q[i]-q[i-1]
        v=q[i+1]-q[i]
        a=np.linalg.norm(u)
        b=np.linalg.norm(v)
        u/=a
        v/=b
        alpha=math.acos(np.clip(u@v,-1.,1.))
        if alpha<1.e-5:continue
        t=min(r*math.tan(alpha/2),.487*a,.487*b)
        radius=t/math.tan(alpha/2.)
        p=q[i]-t*u
        length+=straight(u0,p)+radius*alpha
        u0=q[i]+t*v
        normal=v-(v@u)*u
        normal/=np.linalg.norm(normal)
        theta=np.linspace(0.,alpha,max(1,int(np.ceil(radius*alpha/step))),endpoint=False)
        points.extend(p+radius*(np.sin(theta[:,None])*u+(1-np.cos(theta[:,None]))*normal))
    length+=straight(u0,q[-1])
    points.append(q[-1])
    return np.array(points),length


def obstacles(job):
    items={}
    for part,v,i,b in read(job):
        name=part["id"].removesuffix("_Left")
        if part["id"].endswith("_Right") or not name.startswith(("Knee_","Shin_","Thigh_","Hip_")):continue
        if name.startswith(("Knee_Pass","Knee_Transfer","Knee_ESC","Hip_ESC","Hip_Phase","Hip_Drop","Knee_Drop","Shin_Harness","Knee_Phase")):continue
        if part["motion"] in ("belt","driver","driver_cage","base","coil","hub","hub_balls"):continue
        v=np.ascontiguousarray(v,dtype=np.float64)
        i=np.ascontiguousarray(i,dtype=np.int64)
        tree=igl.AABB()
        tree.init(v,i)
        items[name]=(part["motion"],tree,v,i,v.min(axis=0),v.max(axis=0))
    return items


def feed_guides(bundle,k,net):
    base=bundle["Knee_Pass_"+net]["detail"]
    path=np.array(base["guide"])
    x,y,z=bundle["Shin_Harness_"+net]["detail"]["end"]
    dx,dz=turn((x,z),k)
    path[-3:,0]+=dx-L1-path[-1,0]
    path[-3:,2]+=dz-path[-1,2]
    return path,base["insulation_od_mm"]/2


def view_follow(ps,rs,k,objects):
    frames=motion_frames(STAND_HIP,k)
    allpts=np.vstack(ps)
    rout=np.concatenate([np.full(len(p),r) for p,r in zip(ps,rs)])
    labels=np.concatenate([np.full(len(p),n) for n,p in zip(SIGNALS,ps)])
    transformed={}
    hits=[]
    for obj,(tag,tree,v,i,lo,hi) in objects.items():
        if tag not in transformed:
            transformed[tag]=cast(np.linalg.inv(frames[tag])@frames["thigh"],allpts)
        p=transformed[tag]
        keep=((lo-.83<p)&(p<hi+.83)).all(axis=1)
        if not keep.any():continue
        sqd,face,closest=tree.squared_distance(v,i,p[keep])
        sep=np.sqrt(sqd).reshape(-1)-rout[keep]
        n=np.argmin(sep)
        if sep[n]<.043:
            hits.append([str(labels[keep][n]),obj,round(float(sep[n]),3),np.round(allpts[keep][n],2).tolist()])
    return hits


def analyze(job):
    data=json.loads((WORK/job/"assembly.json").read_text("utf8"))
    bundle={p["id"].removesuffix("_Left"):p for p in data["parts"] if not p["id"].endswith("_Right")}
    objects=obstacles(job)
    tests=[]
    for k in [STAND_KNEE]+[math.radians(d) for d in range(-45,66,5)]:
        points=[]
        radii=[]
        length=[]
        geom=[]
        for net in SIGNALS:
            p,r=feed_guides(bundle,k,net)
            pts,l=guides(p)
            length.append(round(l-bundle["Knee_Pass_"+net]["detail"]["length_mm"],3))
            radii.append(r)
            points.append(pts)
        if k==STAND_KNEE:
            assert max(abs(i) for i in length)<.003
        for a,b in itertools.combinations(range(4),2):
            d=cKDTree(points[a]).query(points[b])[0].min()-radii[a]-radii[b]
            if d<.025:geom.append((SIGNALS[a],SIGNALS[b],round(float(d),3)))
        touch=view_follow(points,radii,k,objects)
        tests.append(dict(knee_deg=round(math.degrees(k),3),extra_mm=length,cover=geom,hits=touch))
        if k==STAND_KNEE or round(math.degrees(k))%15==0 or round(math.degrees(k))==65:
            print(round(math.degrees(k),2),length,geom,[(n,obj,d) for n,obj,d,pos in touch])
    report=dict(source=data["sha256"],method="Tubular path versus triangulated surfaces at discrete poses. Equal-length slack not solved.",radii=radii,signals=SIGNALS,poses=tests)
    (WORK/job/"cable_travel.json").write_text(json.dumps(report,indent=2),"utf8")


if __name__=="__main__":
    analyze(sys.argv[1])
