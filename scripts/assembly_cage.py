from assembly_flex import *

def shape(v,k):
    a=(v[:,0]-11.5)/62.
    b=v[:,1]/43.1
    c=(v[:,2]+41.73)/54.
    h=np.clip(1.-c,0.,1.)**2
    def curve(n,q):return np.asarray([math.comb(n,i)*(q**i)*(1.-q)**(n-i) for i in range(n+1)]).T
    return (h[:,None,None,None]*curve(k,a)[:,:,None,None]*curve(k,b*b)[:,None,:,None]*curve(k-1,c)[:,None,None,:]).reshape(len(v),-1)

def fit(v,a,k,height,reg,iters,coefficient=.18):
    n=len(v)
    v=v.copy()
    x,y,z=v.T
    shapes=shape(v,k)
    p=shapes.shape[1]
    dx,dy,dz=shapes,shapes*(y[:,None]/43.1),shapes
    pin=(z<-39.)&(x<32.)&(np.abs(y)<25.)&(np.abs(y)>14.8)
    pin0=(x>57.)|(z>-13.)
    parts=[dx,dy,dz]
    d0=v[a[:,1]]-v[a[:,0]]
    edge=np.linalg.norm(d0,axis=1)
    valid=edge>.008
    d0,edge,a=d0[valid],edge[valid],a[valid]
    change=[(b[a[:,1]]-b[a[:,0]])/edge[:,None] for b in parts]
    sub=np.zeros((p*3,p*3))
    origin=np.zeros(p*3)
    b0=np.array([.32,0.,-height])
    for m,s in enumerate(parts):
        toe=s[pin]
        constraint=s[pin0|((np.abs(y)>35.) if m==1 else (x>42.) if m==0 else ((z>-21.)&(np.abs(y)>33.)))]
        anchor=s
        cut=slice(p*m,p*(m+1))
        sub[cut,cut]=reg*np.eye(p)+.037*toe.T@toe+coefficient*constraint.T@constraint+.000002*anchor.T@anchor+.001*(change[m].T@change[m])
        origin[cut]=.037*toe.T@np.full(len(toe),b0[m])
    u=np.zeros((n,3))
    c=np.zeros(3*p)
    for idx in range(iters):
        f=d0+u[a[:,1]]-u[a[:,0]]
        cur=np.linalg.norm(f,axis=1)
        J=np.hstack([b*(f[:,i]/cur)[:,None] for i,b in enumerate(change)])
        eps=cur/edge-1.
        w=(1.+np.minimum(40.,(eps/.015)**2))**.5
        target=(J@c-eps)*w
        J*=w[:,None]
        c=np.linalg.solve(J.T@J+sub,J.T@target+origin)
        u=np.column_stack([s@q for s,q in zip(parts,c.reshape((3,p)))])
        delta=d0+u[a[:,1]]-u[a[:,0]]
        new=np.linalg.norm(delta,axis=1)/edge-1.
        if idx in [0,iters-1]:print(k,round(height,2),reg,idx,100*np.round(np.percentile(abs(new),[90,99,99.9,100]),5),np.round(u[pin,2].max(),2),np.round(u[pin,0].max(),2),np.round(u.min(0),2),np.round(u.max(0),2),flush=True)
    return c,u
def experiment(args):
    t=time.perf_counter()
    v,j,a=prepare()
    for word in args:
        k,h,g,z,*extra=map(float,word.split("-"))
        c,u=fit(v,a,int(k),h,g,int(z),*extra)
        output=STAGE/("jacket_"+word+".json")
        dump(output,dict(k=int(k),control=c.reshape(3,-1),mesh=P.parts[KEY]["drawing"]["sha"],input=word))
        print(word,validate(v,j,u),round(time.perf_counter()-t,3),flush=True)
if __name__=="__main__":experiment(sys.argv[1:])
