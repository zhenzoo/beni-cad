import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["MKL_NUM_THREADS"]="1"
import numpy as np
from pathlib import Path
import ctypes,math,json,sys,hashlib,time
from scipy.optimize import least_squares

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"
SAVE=WORK/"glass01"
SOURCE=ROOT/"scripts/prime_snell.cpp"
KERNELS=Path(os.environ.get("BENI_OPTICS_KERNELS",SAVE))
LIB=ctypes.CDLL(str((KERNELS/"snell.dll").resolve()))
PTR=np.ctypeslib.ndpointer(dtype=np.float64,flags="C_CONTIGUOUS")
LIB.trace.argtypes=[ctypes.c_int,ctypes.c_int,PTR,PTR,PTR]
LIB.trace.restype=None
SENSOR=40.462
PIXEL=.001197
WIDTH=8192*PIXEL
HEIGHT=6144*PIXEL
DIAGONAL=math.hypot(WIDTH,HEIGHT)
TARGET=.5*math.radians(155.)
FNO=2.80
STOP=50.59
SCALE=np.array([5.814,5.445,4.493,3.976,3.287,2.832,3.919])
AP=np.repeat(SCALE,2)
EDGES=np.array([42.209,43.11,43.47,44.45,44.936,46.10,46.64,48.18,48.92,50.13,50.966,51.993,52.38,54.093])
SAG=np.array([-.244,.111,.125,.246,.205,-.107,-.251,.303,-.219,.166,.171,.065,.662,1.214])
IREF=np.array([1.54,1.62,1.54,1.62,1.54,1.605,1.54])
AIR=np.stack([1./IREF,IREF],axis=1).ravel()
ZERO=np.zeros(14)
INIT=np.r_[SAG,ZERO,ZERO,ZERO,-.637,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.]
DOWN=np.tile([.312,.10],7)[:-1]
FLOOR=np.r_[.065,DOWN,.18][:14]
SAMPLES=np.linspace(0,1,85)
U=np.minimum((SCALE.max()*SAMPLES[None,:]/AP[:,None])**2,1.)
TOP=np.stack([U**k*(1.-U) for k in range(4)],axis=0)
GRAD=np.stack([np.maximum(1.e-9,U)**max(0,k-1)*(k-(k+1.)*U) for k in range(4)],axis=0)*2.*np.sqrt(U[None])/AP[None,:,None]
MONO=np.array([[0.,0.],[.968,0.],[-.968,0.],[0.,.968],[.67,.67],[-.67,.67],[.49,0.],[-.49,0.],[0.,.52],[.29,.39],[-.27,.4],[.77,.22],[-.78,.23]])
def shoot(shape,input):
    a=np.ascontiguousarray(shape,dtype=float)
    b=np.ascontiguousarray(input,dtype=float)
    assert a.shape[1]==7 and b.shape[1]==6
    out=np.empty((len(b),len(a),11))
    LIB.trace(len(b),len(a),a,b,out)
    return out

def faces(x):
    return np.stack((EDGES,1./AP**2,*x[:56].reshape(4,14),AIR),axis=1)
def stack(s):
    return np.vstack(([41.114,0,0,0,0,0,1./1.5168],[41.57,0,0,0,0,0,1.5168],s[:10],[STOP,0,0,0,0,0,1.],s[10:]))
def fieldset(steps=7,low=5,frac=1.):
    t=np.repeat(np.linspace(0,frac,steps),low)
    p,q=np.tile(MONO[:low],(steps,1)).T
    return t,p,q
def emitter(x,t,p,q):
    t2=t*t
    az=t*(x[56]+t2*(x[57]+t2*(x[58]+x[59]*t2)))
    uy=.5/FNO*(1.+t2*(x[60]+t2*x[61]))
    uz=.5/FNO*(1.+t2*(x[62]+t2*x[63]))
    vert=p*uy+t*(p*p*x[64]+q*q*x[65])
    side=q*uz+p*q*t*x[66]
    tangential=np.sqrt(np.maximum(.01,1.-vert*vert-side*side))
    dx=np.cos(az)*tangential-np.sin(az)*vert
    dy=np.sin(az)*tangential+np.cos(az)*vert
    r=(DIAGONAL*.5)*t
    return np.stack((np.full_like(t,SENSOR),r,t*0.,dx,dy,side),axis=1)
def plus(x):return np.maximum(0.,x)

def merit(x,field,blur=.015,aim=.027,stop=.055,inc=.035,external=54.53,info=False):
    t,p,q=field
    input=emitter(x,t,p,q)
    a=shoot(stack(faces(x)),input)
    l=a[:,[2,3,4,5,6,7,8,9,10,11,13,14,15,16]]
    r=np.sqrt(np.sum(l[:,:,1:3]**2,axis=2)+1.e-14)
    margin=AP[None]-r
    end=l[:,-1]
    z=a[:,12]
    aperture=z[1,1]/p[1]
    beta=np.arctan2(end[:,4],end[:,3])
    err=np.stack((beta+t*TARGET,end[:,5]),axis=-1)
    weight=np.where((p==0.)&(q==0.),1./aim,1./blur)
    par=err.reshape(len(np.unique(t)),-1,2)
    aberration=par-par[:,:1,:]
    setshape=x[:56].reshape(4,14,1)
    points=np.sum(TOP*setshape,axis=0)+EDGES[:,None]
    grad=np.sum(GRAD*setshape,axis=0)
    layers=np.diff(points,axis=0)
    delta=np.maximum(0.,external-end[:,0])
    ry=end[:,1]+delta*end[:,4]/np.maximum(.14,end[:,3])
    rz=end[:,2]+delta*end[:,5]/np.maximum(.14,end[:,3])
    rim=4.238-np.sqrt(ry*ry+rz*rz+1.e-14)
    if info:
        print("slack",np.round(np.min(margin,axis=0),3),round(np.min(rim),4),"ray",np.round([l[:,:,6].min(),l[:,:,7].min(),np.max(abs(l[:,:,8])),a[:,:,9].min()],3),"theta",np.round(beta[::len(par[0])]*180/np.pi,2))
        print("layers",np.round(layers.min(1),3),"slope",round(np.max(abs(grad)),3),"stop",round(aperture,3),"CRA",abs(x[56:60].sum()*180/math.pi))
        print("rms",np.round(np.sqrt(np.mean(err**2,axis=0))*1.e3,3),"peak",np.round(np.max(abs(err),axis=0)*1.e3,3),"aberrations",np.round(np.max(abs(aberration),axis=(0,1))*1.e3,4),"chief",np.round(np.max(abs(z[(p==0.)&(q==0.),1])),4))
    return np.concatenate([err.ravel()*np.repeat(weight,2),aberration.ravel()/blur,
      (z[:,1]-p*aperture)/stop,(z[:,2]-q*aperture)/stop,
      plus(np.sqrt(z[:,1]**2+z[:,2]**2+1.e-12)-aperture)/(.34*stop),
      plus(.641-aperture).reshape(1)/.04,plus(aperture-1.636).reshape(1)/.04,
      plus(.09-margin).ravel()/.025,plus(.11-rim)/.055,
      plus(.17-l[:,:,6]).ravel()/inc,plus(.068-l[:,:,7]).ravel()/(.15*inc),plus(.04-a[:,:,9]).ravel()/.025,
      plus(.12-end[:,3])/.04,l[:,:,8].ravel()/.03,
      plus(DOWN[:,None]-layers).ravel()/.015,plus(.065-(points[0]-41.57))/.02,
      plus(.086-(STOP-.055-points[9]))/.017,plus(.086-(points[10]-STOP-.055))/.017,
      plus(abs(grad)-1.96).ravel()/.1,
      plus(np.abs(x[56:60].sum())-math.radians(36.15)).reshape(1)/.009,
      x[:14]*.176,x[14:28]*.179,x[28:42]*.211,x[42:56]*.26,x[57:60]*1.2,x[60:64]*.87,x[64:67]*9.,
      plus(.42-(1+t*t*(x[60]+x[61]*t*t)))/.061,plus(.41-(1+t*t*(x[62]+x[63]*t*t)))/.061,
      np.array([x[67]*2.,max(0.,1.09-x[13])/.062])])
def fit(job,x,op,indices):
    for i,(fraction,steps,sides,blur,aim,stop,w,cap) in enumerate(op):
        fields=fieldset(steps,sides,fraction)
        stage=indices[i] if isinstance(indices,list) else indices
        if isinstance(stage,int):stage=np.r_[:stage,56:67]
        start=time.time()
        def fun(update):
            x[stage]=update
            return merit(x,fields,blur,aim,stop,w)
        q=least_squares(fun,x[stage],max_nfev=cap,ftol=.00000025,xtol=1.e-8,x_scale=1.,method="lm")
        x[stage]=q.x
        print(job,i,q.nfev,round(q.cost,4),round(time.time()-start,3),flush=True)
        merit(x,fields,info=True)
        np.save(SAVE/f"{job}_{i}.npy",x)
        np.save(SAVE/f"{job}.npy",x)
    return x

if __name__=="__main__":
    values=INIT.copy() if len(sys.argv)<3 else np.load(SAVE/(sys.argv[2]+".npy"))
    op=[(.68,5,4, .014,.012,.064,.022,70),(.86,6,4,.013,.012,.061,.022,74),(.95,6,4,.014,.012,.061,.01,85),(1.,7,4,.012,.01,.057,.01,150),(1.,9,6,.0024,.003,.041,.021,110),(1.,11,6,.0013,.0011,.046,.017,140)]
    fit(sys.argv[1],values,op,[14,28,28,42,42,56])
