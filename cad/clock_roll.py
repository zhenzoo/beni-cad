import numpy as np
import math
from pathlib import Path
import json

TOP=60
P=.164
WIRE=.096
MASK=.019
THICK=.012
OUTER=7.988
INNER=2.951
BEND=5.795
LEVEL=57.29
ENTRY=math.pi
EXIT=math.tau*8.
ZERO=EXIT-ENTRY-BEND/INNER-BEND/OUTER
SHAFT=8.61
C=Path(__file__).resolve().parent/"mfg_parts"
BUSBAR=tuple(p["net"] for p in sorted((p for p in json.loads((C/"bc2.json").read_text("utf8"))["pads"] if p["ref"]=="JX" and str(p["pin"]).isdigit()),key=lambda p:int(p["pin"])))
if len(BUSBAR)!=60:raise ValueError(BUSBAR)
NORM=np.arange(TOP)-29.5
GOLD=.416
WIDTH=P*60+.184
COL=np.array([-WIDTH*.5]+[(i*P+j*WIRE*.5) for i in NORM for j in [-1.,1.]]+[WIDTH*.5])

def unit(t):
    n=np.linalg.norm(t,axis=-1)
    if np.any(n<1.e-8):raise ValueError(("zero",np.where(n<1.e-8)))
    return t/n[...,None]

def ease(t):return t*t*(3.-2.*t)
def path(s):
    ramp=.024
    r=np.minimum(1.,np.minimum(s,1-s)/ramp)
    v=.5*r*ramp*r
    q=np.where(r==1,s-ramp*.5,np.where(s<.5,v,1.-ramp-v))
    return q/(1.-ramp),r/(1.-ramp)
def spiral(a,t,h):
    u,ds=path(t)
    theta=ENTRY+BEND/OUTER+(ZERO+a)*t
    r=OUTER+(INNER-OUTER)*u+h*np.sin(math.pi*u)**2
    d=(INNER-OUTER+h*math.pi*np.sin(math.tau*u))*ds
    return theta,r,d

Q,W=np.polynomial.legendre.leggauss(120)
Q=.5*(Q+1.)
def length(a,h):
    _,r,d=spiral(a,Q,h)
    return float(W@np.hypot(r*(ZERO+a),d)*.5)
BASE_LENGTH=length(0.,0.)
def tune(a):
    h=-(OUTER+INNER)*a/(ZERO+a)
    for _ in range(4):
        value=length(a,h)
        h-=(value-BASE_LENGTH)/((length(a,h+.001)-value)*1000.)
    return h
def scan(a,n=2201):
    h=tune(a)
    t=np.linspace(0.,1.,n)
    q,r,dr=spiral(a,t,h)
    u=1./(ZERO+a)
    rate=dr*u
    acc=np.gradient(rate,q)
    radius=(r*r+rate*rate)**1.5/(r*r+2.*rate*rate-r*acc)
    _,prior,_=spiral(a,np.maximum(0.,t-math.tau*u),h)
    _,next_,_=spiral(a,np.minimum(1.,t+math.tau*u),h)
    before=(q-q[0])>math.tau-2*BEND/OUTER
    after=(q[-1]-q)>math.tau-2*BEND/INNER
    gap=float(min(np.min(prior[before]-r[before]),np.min(r[after]-next_[after]))) if before.any() else 0.
    return [a,h,length(a,h),float(min(-rate[1:-1])),gap,float(np.min(radius)),float(max(r)),float(min(r))]
def vectors(x,y,z):
    return np.stack(np.broadcast_arrays(x,y,z),axis=-1)
def circle(radius,t,z):
    return vectors(radius*np.cos(t),radius*np.sin(t),z)
def gap(t0,t1,n):return np.linspace(t0,t1,n+1)[1:]
def channels(section,d=COL):
    frames=[]
    low=LEVEL-BEND
    upper=LEVEL+BEND
    stations=[]
    def add(p):
        if frames and np.min(np.linalg.norm(p-frames[-1],axis=1))<1.e-6:raise ValueError((len(frames),p[:2]))
        frames.append(p)
    def lc(x,z,pitch=P):
        return vectors(x,-d*pitch/P,z)
    if section=="Root":
        x0=-31.812
        r0=1.769
        z0=17.662
        add(lc(x0,20.17,GOLD))
        add(lc(x0,19.026,GOLD))
        add(lc(x0,z0,GOLD))
        for t in gap(0.,math.pi,14):add(lc(x0+r0*(1.-math.cos(t)),z0-r0*math.sin(t),GOLD))
        x=x0+2*r0
        for t in gap(0.,1.,12):add(lc(x,z0+(32.66-z0)*t,GOLD+(P-GOLD)*ease(t)))
        for t in gap(0.,math.pi/2,9):add(lc(x+1.94*(1-math.cos(t)),32.66+1.94*math.sin(t)))
        add(lc(-6.48,34.60))
        for t in gap(0.,math.pi/2,9):add(lc(-6.48+2.33*math.sin(t),34.60+2.33*(1-math.cos(t))))
        add(lc(-4.15,46.06))
        for t in gap(0.,1.,12):
            f=lc(-4.15,46.06+(low-46.06)*t)
            g=circle(OUTER,ENTRY+d/OUTER,low)
            f[:,:2]+=ease(t)*(g[:,:2]-f[:,:2])
            add(f)
        for t in gap(0.,math.pi/2,21):
            u=BEND-(BEND-d)*np.cos(t)
            z=low+(BEND-d)*np.sin(t)
            add(circle(OUTER,ENTRY+u/OUTER,z))
    elif section=="Roll":
        return twist(0.,d)
    elif section in ("Port","Starboard"):
        for t in np.linspace(0.,math.pi/2,23):
            u=-BEND+(BEND+d)*np.sin(t)
            z=upper-(BEND+d)*np.cos(t)
            add(circle(INNER,EXIT+u/INNER,z))
        for t in gap(0.,1.,12):
            f=circle(INNER,EXIT+d/INNER,upper+(66.705-upper)*t)
            f[:,:2]+=ease(t)*(vectors(INNER,d,0.)[:,:2]-f[:,:2])
            add(f)
        for t in gap(0.,math.pi/2,10):
            add(vectors(INNER+1.547*(1.-math.cos(t)),d,66.705+1.547*math.sin(t)))
        sign=1 if section=="Starboard" else -1
        y=sign*6.04+d*1.276
        for t in gap(0.,1.,17):add(vectors(INNER+1.547+(18.141-INNER-1.547)*t,d+(y-d)*ease(t),68.252))
        for t in gap(0.,math.pi/2,10):add(vectors(18.141+1.536*math.sin(t),y,68.252+1.536*(1.-math.cos(t))))
        add(vectors(19.677,y,72.13))
        for t in gap(0.,1.,17):add(vectors(19.677,y+(d*GOLD/P-y)*ease(t),72.13+(83.51-72.13)*t))
        for t in gap(0.,math.pi/2,12):add(vectors(19.677-1.691*(1.-math.cos(t)),d*GOLD/P,83.51+1.691*math.sin(t)))
        add(vectors(15.942,d*GOLD/P,85.201))
    else:raise KeyError(section)
    return np.stack(frames)
def twist(a,d=COL,n=385):
    h=tune(a)
    q,r,_=spiral(a,np.linspace(0.,1.,n),h)
    return circle(r[:,None],q[:,None],LEVEL-d[None,:])
def cols(name):
    if name=="Port":return np.r_[COL[:61],-.015]
    if name=="Starboard":return np.r_[.015,COL[61:]]
    return COL
def guide(name,q):
    du=np.gradient(q,axis=0)
    dv=np.gradient(q,axis=1)
    normal=unit(np.cross(du,dv))
    d=cols(name)
    down=circle(1.,ENTRY+BEND/OUTER,0.)
    top=circle(1.,EXIT-BEND/INNER,0.)
    if name=="Root":normal[-1]=-down;normal[:2]=np.array([-1.,0.,0.])
    if name=="Roll":normal[0]=-down;normal[-1]=-top
    if name in ("Port","Starboard"):normal[0]=-top;normal[-2:]=np.array([0.,0.,-1.])
    return normal
def web(q,normal,z0,z1,separate):
    n,m=q.shape[:2]
    coords=q[:,:,None,:]+normal[:,:,None,:]*np.array([z0,z1])[None,None,:,None]
    grid=np.arange(n*m*2).reshape((n,m,2))
    faces=[]
    def quad(a,b,c,d,rev):
        if rev:b,d=d,b
        faces.extend([np.stack([a,b,c],-1).reshape(-1,3),np.stack([a,c,d],-1).reshape(-1,3)])
    left=np.arange(1,m-1,2) if separate else np.arange(m-1)
    for side in [0,1]:
        a=grid[:,:,side]
        quad(a[:-1,left],a[1:,left],a[1:,left+1],a[:-1,left+1],side==0)
        x=grid[:,left+side] if separate else grid[:,[0 if side==0 else m-1]]
        quad(x[:-1,:,0],x[1:,:,0],x[1:,:,1],x[:-1,:,1],side==1)
        x=grid[0 if side==0 else n-1]
        quad(x[left,0],x[left+1,0],x[left+1,1],x[left,1],side==0)
    f=np.vstack(faces)
    use,inv=np.unique(f,return_inverse=True)
    return coords.reshape(-1,3)[use].astype(np.float32),inv.reshape(-1,3).astype(np.int32),int(len(left)) if separate else 1

def bundle(tag,fast=False):
    d=cols(tag)
    if tag=="Roll" and fast:d=d[[0,-1]]
    q=channels(tag,d)
    normal=guide(tag,q)
    if fast:return {"Wrap":web(q,normal,-.025,.025,False)}
    sections={"Lanes":web(q,normal,-.006,.006,True)}
    for suffix,lo,hi in [("Base",-.025,-.006),("Seal",.006,.025)]:
        vals=slice(None)
        if tag=="Root" and suffix=="Seal":vals=slice(1,None)
        if tag in ("Port","Starboard") and suffix=="Base":vals=slice(None,-1)
        a,b=q[vals],normal[vals]
        if tag=="Roll":a=a[:,[0,-1]];b=b[:,[0,-1]]
        sections[suffix]=web(a,b,lo,hi,False)
    return sections

SECT=["Root","Roll","Port","Starboard"]
if __name__=="__main__":
    for a in [-270.,0.,270.]:print(a,scan(math.radians(a)),flush=True)
    for name in SECT:
        for k,(v,f,n) in bundle(name).items():
            print(name,k,v.shape,f.shape,n,round(np.einsum("ij,ij->",v[f[:,0]].astype(float),np.cross(v[f[:,1]].astype(float),v[f[:,2]].astype(float)))/6.,4))
