from pitch_model import *
from scipy.spatial import ConvexHull
from scipy.optimize import brentq
from scipy.interpolate import PchipInterpolator
from scipy.integrate import cumulative_trapezoid
from functools import lru_cache
from fold_pose import RETRACT
import sys

def hull(a):
    b=np.asarray(a)
    return b[ConvexHull(b).vertices]

def pos(t):return np.stack([np.cos(t),np.sin(t)],-1)
def normal(t):return np.stack([np.sin(t),np.cos(t)],-1)
def xline(t):return np.stack([np.cos(t),-np.sin(t)],-1)
def turn_xz(a,x):
    c=np.cos(a)
    s=np.sin(a)
    return np.stack((c*x[...,0]-s*x[...,1],s*x[...,0]+c*x[...,1]),axis=-1)
def knobs(h,b):
    k=-L1*pos(h)
    u=k+L2*np.stack([np.sin(h+b),-np.cos(h+b)],-1)
    return k,u

@lru_cache(None)
def shapes(tire="standard"):
    d=get(TAPE/"pieces.json")["parts"]
    sets=defaultdict(list)
    wires=defaultdict(list)
    ref=frames()
    with np.load(TAPE/"loops.npz") as f:
        for k,r in d.items():
            if not active(k,tire):continue
            tag=r["role"]
            a=f[k]
            if tag in ("hub","wheel"):mode="tread"
            elif tag in ("shin","lower_frame","hub_balls"):mode="shin"
            elif tag in ("thigh","pulley"):mode="arm"
            elif tag in ("rod","coil","slider","crank","coupler","rocker","knee_motor","knee_motor_cage","hip_balls","knee_balls","crank_cage") or tag.startswith("planet"):continue
            else:mode="core"
            if tag in ("hub_balls","lower_frame"):continue
            sets[mode].append(a)
            if k.startswith(("Shin_Harness_","Knee_Pass_","Knee_Transfer_","Hip_Feed_","Shin_Tail_")):wires[mode].append(a)
    k,u=knobs(H,K)
    out={}
    for label,pts in [("",sets),("wire_",wires)]:
        for g,rows in pts.items():
            q=hull(np.vstack(rows))
            if g=="tread":q-=u
            elif g=="shin":q=turn_xz(-H-K,q-k)
            elif g=="arm":q=turn_xz(-H,q)
            out[label+g]=q
    return out
def reach(q,tire="standard"):
    x,y,t,h,b,w=np.broadcast_arrays(*q)
    k,u=knobs(h,b)
    kn=turn_xz(t,k)
    wc=turn_xz(t,u)
    z=np.stack([x,y],-1)*1.e3-wc
    result={}
    outlines=shapes(tire)
    for label,v in outlines.items():
        g=label.removeprefix("wire_")
        angle={"tread":w,"arm":t+h,"shin":t+h+b,"core":t}[g]
        shift={"tread":wc,"arm":0.,"shin":kn,"core":0.}[g]
        base=z+shift
        stacks=[]
        for idx in range(0,len(x),1200):
            s=slice(idx,idx+1200)
            yy=(normal(angle[s])@v.T)
            xx=(xline(angle[s])@v.T)
            corners=np.argmin(yy,axis=1)
            stacks.append(np.column_stack([yy.min(1)+base[s,1],xx[np.arange(len(corners)),corners]+base[s,0],yy.max(1)+base[s,1],xx.min(1)+base[s,0],xx.max(1)+base[s,0]]))
        result[label]=np.vstack(stacks)
    return result
def fixed(h,b,tilt=0.,spin=0.,tire="standard"):
    q=np.broadcast_arrays(0.,0.,tilt,h,b,spin)
    q=np.array([np.atleast_1d(s) for s in q])
    return reach(q,tire)
def heights(r):
    return np.vstack([r[g][:,0] for g in ("core","arm","shin","tread")])
def compare(name,tire="standard"):
    tape=np.load(TAPE/(name+".npz"))
    q=tape["q"].copy()
    out=reach(q,tire)
    y=heights(out)
    err=np.minimum(y[3],0.)
    body=np.minimum.reduce(y[:3],axis=0)
    j=int(body.argmin())
    print(name,"frame n",len(body),"silhouette min",np.round(y.min(1),3),"non-wheel at",np.round(q[:,j],3),round(tape["t"][j],3),flush=True)
    print("wire",[(k,round(float(p[:,0].min()),4)) for k,p in out.items() if k.startswith("wire")])
    return y
if __name__=="__main__":
    if len(sys.argv)>1:
        for k in sys.argv[1:]:compare(k,"offroad" if k=="sprint50" else "standard")
    else:
        print({k:len(s) for k,s in shapes().items()})
        a=np.linspace(-2.53,.236,20)
        h=1.134-.56*np.clip((a+.5)/.74,0.,1.)
        for tt in [0.,-.2,-.39]:
            r=fixed(a,h,tt)
            print(np.round(np.c_[a,heights(r).T],1))
