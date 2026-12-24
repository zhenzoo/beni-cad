from assembly_projection_check import *
from scipy import sparse as sp
from scipy.sparse.linalg import spsolve
import time
KEY="Chest_Protection_Plate"
def prepare():
    v,i=read(KEY)
    a=np.unique(np.sort(i[:,[0,1,1,2,2,0]].reshape(-1,2),axis=1),axis=0).astype(int)
    return v,i,a
def displacement(v,a,h=4.33,g=.0025,steps=3,tag="clamp"):
    x,y,z=v.T
    f=np.abs(y)
    clamp=(z>-16.)|(x>66.)
    toe=(z<-39.4)&(x<32.7)&(f<25.5)&(f>14.)
    if tag=="roll":
        clamp=(z>-10.)|(x>65.)
    if tag=="lip":
        clamp=(z>-9.)|(x>65.)
        toe=(z<-39.65)&(x<31.75)&(f<24.3)&(f>15.7)
    free=np.flatnonzero(np.repeat(~(clamp|toe),3))
    u=np.zeros_like(v)
    u[toe,2]=-h
    pinned=u.copy()
    m=len(a)
    n=len(v)
    def delta(y):return y[a[:,0]]-y[a[:,1]]
    rest=np.linalg.norm(delta(v),axis=1)
    c=sp.coo_matrix((np.tile([1.,-1.],m),(np.repeat(np.arange(m),2),a.ravel())),shape=(m,n)).tocsr()
    w=np.maximum(.15,np.minimum(1.,rest/.83))
    L=sp.diags(w/np.maximum(.025,rest))@c
    L=sp.kron(L,sp.eye(3),format="csr")
    base=np.repeat(np.arange(m),3)
    target=pinned.ravel()
    smooth=L[:,free]
    A=g*(smooth.T@smooth)+sp.eye(len(free))*2.e-6
    B=-g*(smooth.T@(L@target))
    penalty=np.ones(m)
    for j in range(steps):
        dv=delta(v+u)
        d=np.linalg.norm(dv,axis=1)
        normal=dv/np.maximum(d[:,None],.00001)
        J=sp.coo_matrix(((normal*penalty[:,None]).ravel(),(base,np.arange(3*m))),shape=(m,3*m)).tocsr()@L
        T=J[:,free]
        b=B+T.T@(J@(u.ravel()-target)+penalty*w*(rest-d)/np.maximum(.025,rest))
        w1=spsolve((A+T.T@T).tocsc(),b,permc_spec="MMD_AT_PLUS_A")
        u.ravel()[free]=w1
        err=np.abs(np.linalg.norm(delta(v+u),axis=1)/np.maximum(rest,1e-12)-1.)
        print(j,np.round(np.percentile(err[rest>.025],[90,99,99.9,100])*100,3),u.min(0),u.max(0),flush=True)
        penalty=np.sqrt(np.clip(1.+(err/.009)**1.3,1.,14.))
    return u
def validate(v,j,u):
    others={}
    for obj in ["Front_Torso_Shell","Rear_Service_Cover","Base_Cushion_1","Base_Cushion_2","Mondo_Brand_Badge","Stereo_Barrel_Left"]:
        others[obj]=manifold(*read(obj)).transform(np.ascontiguousarray(P.ref[P.ids[obj].peg][:3]))
    hits={}
    for w in [.2,.4,.6,.8,1.]:
        p=transformed(v+w*u,P.ref[P.ids[KEY].peg])
        m=manifold(p,j)
        if m.status()!=mf.Error.NoError:raise ValueError((KEY,w,m.status()))
        for d in ([0.,.16,.4,.8,1.,1.5,2.,4.,7.,10.,12.,15.,19.,24.,30.,36.,45.,56.] if w==1. else [0.]):
            for name,obj in others.items():
                h=m.translate((d,0.,0.))^obj
                if h.volume()>.003 and h.volume()>hits.get(name,[0.])[0]:
                    hits[name]=(h.volume(),w,d,np.round(h.bounding_box(),2))
    return hits
def run(tag,h,g,n):
    t=time.monotonic()
    v,i,a=prepare()
    u=displacement(v,a,h,g,n,tag)
    p=STAGE/("flex_"+tag+".npz")
    np.savez_compressed(p,v=v.astype("f4"),u=u.astype("f4"),clearance=h,reg=g,n=n)
    print("elapsed",time.monotonic()-t,flush=True)
    print(validate(v,i,u))
if __name__=="__main__":run(sys.argv[1],float(sys.argv[2]),float(sys.argv[3]),int(sys.argv[4]))
