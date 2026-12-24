import math
import numpy as np
from functools import lru_cache

RI=9.34
RO=13.34
COPPER=.035
COVER=.0125
THICKNESS=COPPER+2*COVER
TRACKS=[("VM",1.35),("B",.22),("A",.22),("GND",1.35)]
PITCH=.128
LOW=7.12
WIDTH=sum(t[1] for t in TRACKS)+PITCH*3+.30
HIGH=LOW+WIDTH
BASE=4*math.pi-math.radians(128.0)
LENGTH=120.4


HEAD=3.90
TAIL=4.84
CENTERS={}
w=LOW+.15
for label,width in TRACKS:
    CENTERS[label]=w+width*.5
    w+=width+PITCH
TAPS={"GND":(.74,1.13),"A":(1.95,.55),"B":(2.89,.54),"VM":(4.1,1.14)}
ENTRIES={"GND":-2.32,"A":-1.08,"B":-2.69,"VM":-1.48}
NODES,WEIGHTS=np.polynomial.legendre.leggauss(64)
NX=(NODES+1.)*.5


def value(x,angle,f):
    s=math.exp(f)
    b=x*x+s*(1.-x)**2
    t=x*x/b
    dt=2.*s*x*(1.-x)/b**2
    ddt=2.*s*(1.-2.*x)/b**2-4.*s*x*(1.-x)*(2.*x-2.*s*(1.-x))/b**3
    return RO+(RI-RO)*t,(RI-RO)*dt/angle,(RI-RO)*ddt/(angle*angle)


@lru_cache(768)
def fit(k):
    rot=BASE+k
    def residual(f):
        r,p,_=value(NX,rot,f)
        return (.5*rot)*(WEIGHTS@np.hypot(r,p))-LENGTH
    lo,hi=-9.,9.
    if residual(lo)>0 or residual(hi)<0:raise ValueError("Impossible winding length")
    for _ in range(40):
        mid=(lo+hi)*.5
        if residual(mid)<0:lo=mid
        else:hi=mid
    return .5*(lo+hi)


def section_at(x,k):
    rot=BASE+k
    r,dr,ddr=value(x,rot,fit(k))
    theta=rot*x
    a,b=np.cos(theta),np.sin(theta)
    speed=np.hypot(r,dr)
    normal=np.stack(((r*a+dr*b)/speed,(r*b-dr*a)/speed),axis=-1)
    xy=np.stack((r*a,r*b),axis=-1)
    kappa=(r*r+2*dr**2-r*ddr)/speed**3
    return xy,normal,kappa,speed


def solve(k,n=701):
    from scipy.spatial import cKDTree
    x=np.linspace(0.,1.,n)
    points,normals,curvature,speed=section_at(x,k)
    kmin=float(1./np.max(np.abs(curvature)))
    length=float(np.sum((speed[1:]+speed[:-1])*.5*np.diff(x)))*(BASE+k)
    pairs=cKDTree(points).query_pairs(.72,output_type="ndarray")
    far=pairs[np.abs(pairs[:,0]-pairs[:,1])>n*.15]
    lower=np.min(np.linalg.norm(points[far[:,0]]-points[far[:,1]],axis=1)) if len(far) else .72
    return dict(xz=points,normal=normals,radius=kmin,length=length,fit=fit(k),self_gap_lower_bound=lower-THICKNESS)
