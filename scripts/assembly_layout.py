import sys,math,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
import numpy as np
import cv2
from assembly_take import *
from assembly_sources import dump
from shot_design import View
from itertools import product

STAGE=AS_BUILT/"assembly_film"
CLIPS=list(product([0,1],repeat=3))
FAMILY_COLOR=[(187,190,200),(200,182,139),(166,197,211),(114,149,158),(189,203,222),(108,157,181),(182,205,229),(211,192,191)]

def transformed(mesh,m):
    return mesh@m[:3,:3].T+m[:3,3]

class Plan:
    def __init__(self,spacing=END):
        self.parts={r["id"]:r for r in get(PANEL)["parts"] if active(r["id"],"standard")}
        q=get(SEATS)["pose"]
        self.ref={k:np.array(a) for k,a in q["global_mm"].items()}
        bounds=get(BBOX)["bounds"]
        self.table,self.ids=tags(self.parts,q,spacing)
        self.corners={k:np.array(list(product(*np.array(bounds[k]).T))) for k in self.ids}
    def apply(self,t,limit=None):
        points={}
        for rule,ks in self.table.items():
            base=self.ref[rule.peg]
            m=base@local(rule,t,base)
            for k in ks:
                if limit and not limit(k):continue
                vp=self.corners[k]
                if rule.shape:vp=vp+offset(rule,vp,t)
                points[k]=transformed(vp,m)
        return points

def frame(points,az,el,mm,padx=.056,pady=.064,u=960.,v=540.):
    r=np.array(View(az,el,(0.,)*3,200.).basis())
    q=np.concatenate(list(points.values()))@r.T
    pivot=(q.min(0)+q.max(0))*.5
    for i in range(8):
        d=q-pivot
        h=max(np.max(np.abs(d[:,1])/(.5-pady)+d[:,2]*20.25/mm),np.max(np.abs(d[:,0])*9./16./(.5-padx)+d[:,2]*20.25/mm))
        vq=d[:,:2]/(h-d[:,2:]*20.25/mm)
        pivot[:2]+=(vq.max(0)+vq.min(0))*.5*h
    return View(az,el,tuple((r.T@pivot).tolist()),float(h),u,v,mm)

def project(v,p):
    basis=np.array(v.basis())
    rel=(p-np.array(v.target))@basis.T
    return np.array([v.u,v.v])+rel[...,:2]*np.array([1080.,-1080.])/(v.height_mm-rel[...,2:]*20.25/v.lens),rel[...,2].mean(-1)

def chart(plan,pts,v,scale=1.):
    ids=list(pts)
    scr,d=project(v,np.array(list(pts.values())))
    h,w=int(1080*scale),int(1920*scale)
    image=np.empty((h,w,3),np.uint8)
    image[:]=(34,27,19)
    groups=np.array([int(plan.ids[k].name) for k in ids],np.uint8)
    index=np.zeros((h,w),np.uint8)
    indiv=np.zeros((9,h,w),np.uint8)
    for j in np.argsort(d):
        i=int(groups[j])
        hull=cv2.convexHull(np.int32(scr[j]*scale))
        cv2.fillConvexPoly(index,hull,i)
        cv2.fillConvexPoly(indiv[i],hull,1)
        cv2.fillConvexPoly(image,hull,FAMILY_COLOR[i-1])
        cv2.polylines(image,[hull],True,(68,63,49),1)
    return image,[round(float(np.mean(index[i0>0]==i)),3) for i,i0 in enumerate(indiv) if np.any(i0)]

def proof(plan):
    STAGE.mkdir(exist_ok=True,parents=True)
    img=[]
    data={}
    pts=plan.apply(1.)
    for a,e,f in [(-39.,11.,74.),(-39.,18.,110.),(-46.,14.,93.),(-45.,19.,121.),(-50.,14.,79.),(-54.,19.,114.),(-130.,16.,105.),(-138.,21.,102.),(-145.,19.,91.)]:
        view=frame(pts,a,e,f,.047,.061)
        shot,score=chart(plan,pts,view,.25)
        data[str(len(img))]=dict(visibility=score,view=view.__dict__)
        img.append(shot)
    out=np.vstack([np.hstack(img[i:i+3]) for i in range(0,len(img),3)])
    cv2.imwrite(str(ROOT/"deliveries/video1_preview/filmplan.jpg"),out)
    dump(STAGE/"views.json",data)
    print(list((k,v["visibility"]) for k,v in data.items()))

def layouts():
    spacing=(356.,203.,132.,296.,167.)
    p=Plan(spacing)
    table={}
    for name,t,a,e,l in [("front",1.,-38.,13.6,84.),("oblique",1.,-42.,18.4,104.),("rear",1.,-142.5,19.2,113.),
        ("high",1.,-32.,23.,91.),("detail",.51,-145.,13.5,102.),("remove",.228,-136.,14.,79.),("wide",.727,-57.,14.,84.)]:
        pts=p.apply(t)
        v=frame(pts,a,e,l,.052,.063)
        table[name]=dict(progress=t,view=v.__dict__)
    dump(STAGE/"layout.json",dict(spacing=spacing,rows=table,source=sha(PANEL)))
if __name__=="__main__":
    if "layouts" in sys.argv:layouts()
    else:proof(Plan())
