import sys
import math
import json
import numpy as np
from itertools import product
from candidate_mesh import WORK,read_module
from pack_shell import *


def surface_error(s,u,v):
    p=s.getD0(u,v)
    n=s.normal(u,v)
    d=np.array([tuple(s.getDN(u,v,*i)) for i in [(1,0),(0,1)]],float).T
    h=np.array([n.dot(s.getDN(u,v,*i)) for i in [(2,0),(1,1),(0,2)]])
    j=np.linalg.pinv(d)
    q=j.T@h[[0,1,1,2]].reshape(2,2)@j
    return np.array(tuple(p)),np.array(tuple(n)),q


def panel(q):
    surface_groups=[[],[]]
    stations=[outline(*b) for b in q]
    for bank,net in zip(surface_groups,[stations[:-1],stations[-2:]]):
        for strip in zip(*net):bank.append(surface(strip).Surface)
    def gap(a,b):
        p,n,r=a
        u,v,q=b
        flip=1. if np.dot(n,v)>0 else -1.
        return [np.linalg.norm(p-u),np.linalg.norm(n-v*flip),np.linalg.norm(r-q*flip,2)]
    samples=[]
    for i in range(8):
        for w in np.linspace(0,1,43):
            a,b=surface_groups[0][i],surface_groups[1][i]
            p,n,r=surface_error(a,0.,w)
            samples.append(gap((p,n,r),(np.array([q[0][0],p[1],p[2]]),np.array([1.,0,0]),np.zeros((3,3)))))
            samples.append(gap(surface_error(a,1.,w),surface_error(b,0.,w)))
            for group in surface_groups:
                samples.append(gap(surface_error(group[i],w,1.),surface_error(group[(i+1)%8],w,0.)))
    pos,tan,curv=np.max(samples,axis=0)
    return dict(position_mm=pos,normal_error=tan,curvature_jump_per_mm=curv,checks=len(samples))


def run(job):
    doc,meta=read_module(job)
    s=doc.getObject("Battery_Pack_Housing").Shape
    loc=[]
    for f in s.Faces:
        if type(f.Surface).__name__!="BSplineSurface":continue
        if f.Surface.UDegree==5 and f.Surface.getD0(0.,0.).x<ORIGIN.x+.0001:
            loc.append(f.Surface)
    shells=[blank(),samples(51.,JOIN+SPLIT*.5-51.,-3.74,TUB,74.86,5.05,3.27,-.0166)]
    result=[panel(q) for q in shells]
    if len(loc)!=8:raise ValueError(("missing skin patches",len(loc)))
    ideal=[outline(*v) for v in blank()][:-1]
    native=[]
    for table in zip(*ideal):
        surf=surface(table).Surface
        close=min(max((f.getD0(u,v)-ORIGIN-surf.getD0(u,v)).Length for u,v in product((.02,.3,.66,.97),(.04,.41,.78))) for f in loc)
        native.append(close)
    mutant=blank()
    x,a,b,r=mutant[2]
    mutant[2]=(x+.17,a,b,r)
    neg=panel(mutant)
    if max(native)>.00005 or max(max(v["curvature_jump_per_mm"],v["normal_error"],v["position_mm"]) for v in result)>1.e-6 or neg["curvature_jump_per_mm"]<1.e-4:
        print(result,native,neg)
        raise ValueError("curvature or negative example")
    r=dict(source=meta["sha256"],outer_patch_meridians=result,reopened_cover_error_mm=native,mutant=neg,
           reference_projection=compare(),intentional_parting_seam_mm=SPLIT,
           scope="Outer Bezier blend to crown and side walls. Draft, parting seams, button pocket, openings and intersections are separate.")
    file=WORK/job/"shell_curvature.json"
    file.write_text(json.dumps(r,ensure_ascii=False,indent=1),encoding="utf-8")
    print(result,native,neg,flush=True)
    App.closeDocument(doc.Name)


if __name__=="__main__":
    run(sys.argv[1])
