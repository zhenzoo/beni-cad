from functools import lru_cache
import math
import numpy as np
from kinematics import STAND_KNEE,L1
from roll_path import section_at,BASE,LENGTH


@lru_cache(260)
def arclength(k):
    t=np.linspace(0.,1.,6101)
    v=section_at(t,k)[3]
    length=np.r_[0.,np.cumsum((v[:-1]+v[1:])*.5*np.diff(t)*(BASE+k))]
    if abs(length[-1]-LENGTH)>.0001:raise ValueError("arclength mismatch")
    return t,length


class Ribbon:
    def __init__(self,v,k=STAND_KNEE):
        self.source=v.copy()
        pts=np.array(v[:,[0,2]],dtype=float)
        pts[:,0]+=L1
        p=np.arctan2(pts[:,1],pts[:,0])
        initial=np.full(len(v),np.inf)
        x=np.zeros(len(v))
        for n in range(4):
            t=np.clip((p+math.tau*n)/(BASE+k),0.,1.)
            a,b,c,e=section_at(t,k)
            err=np.linalg.norm(pts-a,axis=1)
            x[err<initial]=t[err<initial]
            initial=np.minimum(initial,err)
        for _ in range(3):
            a,b,c,e=section_at(x,k)
            d=pts-a
            x=np.clip(x+(b[:,0]*d[:,1]-b[:,1]*d[:,0])/(BASE+k)/e,0.,1.)
        a,b,_,_=section_at(x,k)
        self.normal=((pts-a)*b).sum(1)
        self.s=np.interp(x,*arclength(k))
        if np.max(np.abs(self.normal))>.03025:raise ValueError(("Bad section",np.max(np.abs(self.normal))))
        if np.max(np.abs(self.pose(k)-v))>.001:raise ValueError("Bending changed reference mesh")

    def pose(self,k):
        v=self.source.copy()
        x,l=arclength(k)
        h=np.interp(self.s,l,x)
        q,w,_,_=section_at(h,k)
        p=q+w*self.normal[:,None]
        v[:,0]=p[:,0]-L1
        v[:,2]=p[:,1]
        return v
