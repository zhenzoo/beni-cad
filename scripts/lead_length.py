from drive_fit import WORK
from assembly_sources import *
from cable_travel import guides
from scipy.interpolate import BSpline
from scipy.spatial import cKDTree
from scipy.optimize import minimize
from numpy.polynomial.legendre import leggauss
from itertools import combinations
from functools import lru_cache
from rig_motion import rotate
import math,sys,time
from kinematics import STAND_HIP

NETS=["A","B","GND","VM"]
DEG=3
N=15
T=np.r_[[0]*DEG,np.linspace(0.,1.,N-DEG+1),[1]*DEG]
B=BSpline(T,np.eye(N),DEG)
FREE=[(j,k) for j in range(1,N-4) for k in range(3) if j!=1 or k==0]
ID=np.array([a*3+b for a,b in FREE])
S=np.linspace(0.,1.,97)
GRID=B(S)
D=GRID[:,None,:]
W=np.array([.316,.316,.502,.502])
CROSS=np.repeat(np.arange(4),len(S))
WALL=np.array([4.206]*4)
def quadrature(n):
    u,w=leggauss(n)
    q=N-DEG
    x=((u[None,:]+1.)*.5+np.arange(q)[:,None])/q
    return B(x.ravel(),1),np.tile(w*.5/q,q)

def basis(q):
    return B(q)
V,SCALE=quadrature(6)
P=B(np.linspace(0.,1.,80),1)
Q=B(np.linspace(0.,1.,80),2)
def norm(x):
    return np.sqrt(np.sum(x*x,axis=-1)+1.e-15)
def arc(points):
    m=norm(V@points)
    return m@SCALE
def expand(ctrl,n=401):
    return B(np.linspace(0.,1.,n))@ctrl

def parameters(records,side):
    initial=[]
    lengths=[]
    guideset=[]
    for net in NETS:
        r=records["Knee_Drop_"+net+"_"+side]["detail"]
        path=np.asarray(r["guide"],float)*[1,1 if side=="Left" else -1,1]
        p=path[-5:].copy()
        step=path[-4]-path[-5]
        start=path[-5]+step*.5
        samples,total=guides(p,r=2.53,step=.041)
        if np.linalg.norm(samples[-1]-path[-1])>.0001:raise AssertionError()
        lengths.append(total-.5*step[0])
        ticks=np.r_[0.,np.cumsum(norm(np.diff(samples,axis=0)))]
        pts=np.column_stack([np.interp(np.linspace(step[0]*.5,ticks[-1],201),ticks,coord) for coord in samples.T])
        curves=BSpline(T,np.eye(N),DEG)(np.linspace(0.,1.,201))
        c=np.linalg.lstsq(curves,pts,rcond=None)[0]
        c[0]=start
        c[1,1:]=start[1:]
        c[-1]=path[-1]
        u=(path[-1]-path[-2])/norm(path[-1]-path[-2])
        c[-4:-1]=c[-1]-np.asarray([1.88,.916,.303])[:,None]*u
        initial.append(c)
        guideset.append(path)
    return np.array(initial),np.asarray(lengths)+np.asarray([4.5,4.7,4.2,2.]),guideset

def constraints(v):
    return np.sqrt((v*v).sum(axis=2,keepdims=True)+1e-13)

def fit(points,goal,start,target,strength,previous=None,bending=1.55):
    base=points.copy()
    base[:,-1]=target
    axis=target[0]-target[1]
    a0=start[0,-1]-start[1,-1]
    turn=np.arctan2(axis[2],axis[0])-np.arctan2(a0[2],a0[0])+.3
    vertical=np.array([-np.sin(turn),0.,np.cos(turn)])
    base[:,-4:-1]=target[:,None,:]+(start[:,-4:-1]-start[:,[-1]])@rotate(turn-STAND_HIP)[:3,:3].T
    def score(x):
        c=base.copy()
        c.reshape(4,-1)[:,ID]=x.reshape(4,-1)
        ref=start if previous is None else previous
        d=c-ref
        weights=np.linspace(.30,.055,N)[None,:,None]
        grad=d*weights
        cost=(grad*d).sum()
        velocity=V@c
        speed=constraints(velocity)
        error=(speed[:,:,0]@SCALE-goal)[:,None,None]
        g=(velocity/speed)*SCALE[None,:,None]
        grad+=V.T@(g*error*(strength*5.))
        cost+=strength*5.*(error**2).sum()
        vel=P@c
        acc=Q@c
        speed=constraints(vel)
        ratio=speed/goal[:,None,None]-1.
        cost+=1.4*(ratio**2).sum()
        gv=1.4*ratio*vel/(speed*goal[:,None,None])
        unit=vel/speed
        along=(unit*acc).sum(axis=2,keepdims=True)
        normal=acc-unit*along
        curvature=constraints(normal)/speed**2
        excess=np.maximum(curvature-1./bending,0.)
        mult=.075*curvature+strength*.39*excess
        cost+=.075*(curvature**2).sum()+strength*.39*(excess**2).sum()
        ga=(normal/constraints(normal))*(mult/speed**2)
        gv-=ga*along/speed+2.*mult*unit*curvature/speed
        grad+=P.T@gv+Q.T@ga
        z=GRID@c
        gz=np.zeros_like(z)
        ymin=np.maximum(3.657+W[:,None]-z[:,:,1],0.)
        ymin[z[:,:,0]<3.80]=np.maximum(3.45-z[:,:,1],0.)[z[:,:,0]<3.8]
        dz=(z@vertical-9.054)*1.82
        lim=6.238+np.clip(dz,0.,1.84)
        ymax=np.maximum(z[:,:,1]+W[:,None]-lim,0.)
        dm=np.where((dz>0.)&(dz<1.84),-strength*ymax*1.82,0.)
        gz+=dm[:,:,None]*vertical
        gz[:,:,1]+=(ymax-ymin)*strength
        cost+=strength*(np.sum(ymax**2)+np.sum(ymin**2))
        box=z-np.clip(z,[-27.43,0.,-14.9],[15.5,10.,24.1])
        box[:,:7,0]=np.maximum(box[:,:7,0],0.)
        gz+=strength*box
        cost+=strength*np.sum(box**2)
        p=z.reshape(-1,3)
        neighbors=cKDTree(p).query_pairs(1.35,output_type="ndarray")
        a,b=neighbors.T
        keep=(CROSS[a]!=CROSS[b])|((b-a)>8)
        a,b=a[keep],b[keep]
        dy=p[a]-p[b]
        ds=norm(dy)
        outside=np.minimum(ds-(W[CROSS[a]]+W[CROSS[b]]+.197),0.)
        cost+=strength*np.sum(outside**2)
        push=(strength*outside/ds)[:,None]*dy
        g=gz.reshape(-1,3)
        np.add.at(g,a,push)
        np.add.at(g,b,-push)
        grad+=GRID.T@gz
        return cost,2.*grad.reshape(4,-1)[:,ID].ravel()
    x=base.reshape(4,-1)[:,ID].ravel()
    result=minimize(score,x,jac=True,method="L-BFGS-B",options=dict(maxiter=148,maxcor=22,ftol=1.e-11))
    base.reshape(4,-1)[:,ID]=result.x.reshape(4,-1)
    return base
def gap(c):
    z=expand(c,541)
    return min((cKDTree(z[a]).query(z[b])[0].min()-W[a]-W[b],a,b) for a,b in combinations(range(4),2))
def verify(c,g):
    u=np.linspace(0.,1.,281)
    v=B(u,1)@c
    a=B(u,2)@c
    length=(norm(quadrature(14)[0]@c)@quadrature(14)[1])
    curve=norm(np.cross(v,a))/norm(v)**3
    return np.array([max(abs(length-g)),1/curve.max(),gap(c)[0]])
def solve(index,side,angles):
    start,goal,path=parameters(index,side)
    prev=start
    last=STAND_HIP
    table=[]
    for h in angles:
        delta=rotate(h-STAND_HIP)[:3,:3]
        p=start[:,-1]@delta.T
        shift=p-prev[:,-1]
        c=prev+np.linspace(0.,1.,N)[None,:,None]**2*shift[:,None,:]
        c[:,1,1:]=start[:,1,1:]
        for f in [2.,55.,1900.]:c=fit(c,goal,start,p,f,prev)
        e=verify(c,goal)
        if e[0]>.004 or e[1]<.78 or e[2]<.025:
            c=fit(c,goal,start,p,8500.,prev)
            e=verify(c,goal)
        print(round(float(h),5),np.round(e,5),flush=True)
        table.append(c)
        prev=c
        last=h
    return goal,np.array(table)
def main(side,k,tag):
    t=time.monotonic()
    g=[q for q in get(WORK/"trunk02"/"assembly.json")["parts"] if q["id"].startswith("Knee_Drop_")]
    rows={q["id"]:q for q in g}
    result={}
    for n,b in [("lower",-2.55),("upper",1.25)]:
        x=np.linspace(.3,b,int(np.ceil(abs(b-.3)/float(k)))+1)
        lengths,result[n]=solve(rows,side,x)
        result[n+"_hip"]=x
        print(n,round(time.monotonic()-t,2),flush=True)
    np.savez(AS_BUILT/(tag+".npz"),lengths=lengths,**result)
if __name__=="__main__":main(*sys.argv[1:])
