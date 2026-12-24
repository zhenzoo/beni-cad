import sys,json,math
import numpy as np
from itertools import combinations
from pathlib import Path
from pack_cut import FPS,N,lettering,frame_at
from leg_cut import WORK


TARGETS={
    "PINCH RELEASE":("Battery_QuickRelease_Latch_Right","Battery_Grip_Texture_Right"),
    "CONTACTS":("Battery_9Pin_Female_Contacts",),
    "SERIES PACK":("Cell_2_Wrap",),
    "CHARGE LEVEL":("BMS_L1_Chip",),
    "FUEL GAUGE":("BMS_U1",)
}


def hit(v,i,origin,direction,lim=1.e5):
    inv=1./np.where(abs(direction)<1.e-12,1.e-12,direction)
    scale=(v[i]-origin)*inv
    front=np.max(np.min(scale,axis=1),axis=1)
    back=np.min(np.max(scale,axis=1),axis=1)
    indices=i[(front<=back+1.e-4)&(back>0)&(front<lim)]
    if not len(indices):return math.inf
    tri=v[indices]
    q=origin-tri[:,0]
    e=tri[:,1]-tri[:,0]
    h=tri[:,2]-tri[:,0]
    p=np.cross(direction,h)
    det=(e*p).sum(axis=1)
    keep=abs(det)>1.e-11
    den=np.where(keep,det,1.)
    s=np.cross(q,e)
    u=(q*p).sum(axis=1)/den
    w=(direction*s).sum(axis=1)/den
    t=(h*s).sum(axis=1)/den
    mask=keep&(u>=-1.e-6)&(w>=-1.e-6)&(u+w<=1.000001)&(t>0.)
    return np.min(t[mask],initial=math.inf)


def main(job):
    root=WORK/job
    meta=json.loads((root/"assembly.json").read_text("utf8"))
    with np.load(root/"assembly.npz") as z:
        records=[]
        for p in meta["parts"]:
            name=p["id"]
            v=z[p["prefix"]+"v"].astype("f8")
            i=z[p["prefix"]+"i"].reshape(-1,3)
            records.append((name,p["motion"],p['is_outer_shell'],v,i,np.array([v.min(0),v.max(0)])))
    probes=[]
    invalid=[]
    negatives={}
    for n in range(N):
        f=frame_at(n/FPS)
        def test(label,values,opacity,offset=False):
            if label=="text":
                for a,b,c,d in values:
                    if a<12 or b<10 or c>1908 or d>1070:invalid.append([n,"bounds",a,b,c,d])
                for a,b in combinations(values,2):
                    if min(a[2],b[2])-max(a[0],b[0])>1 and min(a[3],b[3])-max(a[1],b[1])>1:invalid.append([n,"overlap",a,b])
                return
            view=f.view
            pt=np.array(view.camera()[0])
            axis=np.array(view.basis())
            vec=np.array([(values[0]-view.u)*20.25/(view.lens*1080),(view.v-values[1])*20.25/(view.lens*1080),-1.])@axis
            direction=vec/np.linalg.norm(vec)
            rays={}
            for k,r in f.frames.items():
                rt=np.linalg.inv(r)
                o=(rt@np.r_[pt,1.])[:3]
                d=rt[:3,:3]@direction
                rays[k]=(o,d,np.where(abs(d)<1.e-12,1.e12,1./np.where(d==0,1.,d)))
            work=[]
            for name,tag,outer,v,i,bb in records:
                if not f.visible(name,tag):continue
                if tag=="bay" and f.bay<.48:continue
                if tag.startswith(("return_","tab_")) and f.trim<.48:continue
                if outer and f.casing<.48:continue
                o,d,inv=rays[tag]
                t=(bb-o)*inv
                a=t.min(axis=0).max()
                if a<=t.max(axis=0).min() and a>0:work.append((a,name,v,i,o,d))
            nearest=None
            length=math.inf
            for a,name,v,i,o,d in sorted(work,key=lambda z:z[0]):
                if a>length:break
                dist=hit(v,i,o,d,length)
                if dist<length:nearest,length=name,dist
            match=nearest in TARGETS[label]
            if offset:
                negatives[label]=dict(frame=n,moved_to=values,hit=nearest,rejected=not match)
                return
            if opacity>.96 and label not in negatives:
                test(label,(values[0]-538.,values[1]-53.),opacity,True)
            probes.append(dict(frame=n,tip=values,target=label,first=nearest,opacity=opacity,visible=match))
            if not match:invalid.append((n,label,nearest,round(opacity,3)))
        lettering(f,False,test)
    samples={k:sum(p["target"]==k for p in probes) for k in TARGETS}
    if min(samples.values())<1:raise ValueError(samples)
    if set(negatives)!=set(TARGETS) or any(not row['rejected'] for row in negatives.values()):raise ValueError(negatives)
    profile=dict(negatives=negatives,source=meta["sha256"],scope="First triangle hit in FreeCAD render mesh at leader center, shell and trim omitted under 48% opacity. Title and label image bounds.",frames=N,by_label=samples,issues=invalid,results=probes)
    (root/"projected_labels.json").write_text(json.dumps(profile,indent=1),encoding="utf8")
    print(samples,len(invalid),invalid[:8],invalid[-8:])
    if invalid:raise SystemExit(1)


if __name__=="__main__":
    main(sys.argv[1])
