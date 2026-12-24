from trajectory_check import *
from scipy.interpolate import CubicHermiteSpline
def coast(f,r,d,target,lean,height,tire,nominal):
    return start(tire,nominal,target,lean,height+r-.04)[:2]
def stretch(name,speed=8.,initial=1.30,tire="standard",nominal=None,duration=2.91,step=62,continuation=None,handoff=None):
    f,r,d=model(tire,nominal)
    q0,v0,_=start(tire,nominal,initial,height=.218+r-.04)
    braking=speed<initial
    if continuation:
        prev=np.load(TAPE/(continuation+".npz"))
        q0,v0=prev["q"][:,-1].copy(),prev["v"][:,-1].copy()
        q0[[0,5]]=0.
        if abs(v0[0]-initial)>1.e-5 or abs(q0[1]-r)>1.e-6:raise ValueError(continuation)
    lean=-.114*speed/8.
    q1,v1=coast(f,r,d,speed,lean,.218-.023*speed/8.,tire,nominal)
    if handoff:
        target=np.load(TAPE/(handoff+".npz"))
        q1,v1=target["q"][:,0].copy(),target["v"][:,0].copy()
        if abs(v1[0]-speed)>1.e-5 or abs(q1[1]-r)>1.e-6:raise ValueError(handoff)
        lean=q1[2]
    n=step+1
    size=duration/step
    T=np.linspace(0.,duration,n)
    xi=T/duration
    gain=.5*(1.-np.cos(np.pi*xi))
    stride=initial+gain*(speed-initial)
    distance=initial*T+.5*(speed-initial)*(T-duration*np.sin(xi*np.pi)/np.pi)
    leanp=gain*lean-.097*np.sin(np.pi*xi)**2
    if braking:leanp=gain*lean+(1.-gain)*q0[2]+.12*np.sin(np.pi*xi)**2
    seed=np.outer(q0,(1.-gain))+np.outer(q1,gain)
    seed[0]=distance
    seed[2]=leanp
    seed[3]-=.28*np.sin(np.pi*xi)**2
    C=ca.Opti()
    x=C.variable(12,n)
    idx=[0,2,3,4]
    norm=ca.DM([8.,.19,.29,.69,6.,2.,3.,3.,6.,18.,29.,31.])
    states=x*ca.repmat(norm,1,n)
    o,p,b=states[:4,:],states[4:8,:],states[8:12,:]
    C.subject_to(o[:,0]==q0[idx])
    C.subject_to(p[:,0]==v0[idx])
    C.subject_to(b[:,0]==0.)
    C.subject_to(o[1:,-1]==q1[idx[1:]])
    C.subject_to(p[:,-1]==v1[idx])
    C.subject_to(b[:,-1]==0.)
    C.subject_to((o[:,1:]-o[:,:-1]-size*p[:,:-1]-size**2*(b[:,:-1]/3.+b[:,1:]/6.))*20.==0.)
    C.subject_to((p[:,1:]-p[:,:-1]-size*.5*(b[:,:-1]+b[:,1:]))*6.==0.)
    def extend(u,a):
        return ca.vertcat(u[0,:],ca.DM.ones(1,n)*a,u[1:,:],-u[0,:]/r)
    q=extend(o,r);v=extend(p,0.);a=extend(b,0.)
    y=f.map(n)(q=q,v=v,a=a)
    fx,fz,res=ca.vertsplit(y["wrench"])
    C.subject_to(res[:,1:-1]==0.)
    C.subject_to(C.bounded(-.224,o[1,:],.207 if braking else .108))
    C.subject_to(C.bounded(-.482,o[2,:],.63))
    C.subject_to(C.bounded(.164,o[3,:],1.08))
    C.subject_to(C.bounded(7.,fz,33.))
    C.subject_to(C.bounded(-.51,fx/fz,.51))
    C.subject_to(C.bounded(-5.4,b[0,1:-1],0.) if braking else C.bounded(0.,b[0,1:-1],5.4))
    C.subject_to(y["root"][1,:]>=.065+r-.04)
    C.subject_to(y["knee"][1,:]>=.033)
    C.subject_to(ca.vec(y["tau"]**2)<ca.vec(ca.repmat(ca.DM((THR*.93)**2),1,n)))
    cost=ca.sumsqr(p[0,:]-ca.DM(stride).T)*5.+.005*ca.sumsqr(b)
    cost+=.033*ca.sumsqr(b[:,1:]-b[:,:-1])+.01*ca.sumsqr(p[1:,:])
    cost+=ca.sumsqr((o[1,:]-ca.DM(leanp).T)/.066)+ca.sumsqr((o[3,:]-ca.DM(seed[4]).T)/.22)*.18
    height=.108-.023*gain+r-.04
    if braking:height=.108-.023*(1.-gain)*initial/8.+r-.04
    cost+=.8*ca.sumsqr((y["root"][1,:]-ca.DM(height).T)/.014)
    C.minimize(cost)
    guess=[seed[idx]]
    for i in (1,2):guess.append(np.gradient(guess[-1],T,axis=1,edge_order=2))
    C.set_initial(x,np.vstack(guess)/np.array(norm))
    C.solver("ipopt",{"print_time":False,"expand":True,"detect_simple_bounds":True},{"linear_solver":"mumps","max_iter":325,"hessian_approximation":"limited-memory","print_level":4,"tol":3.e-6,"sb":"yes"})
    sol=C.solve()
    refined=np.linspace(0.,duration,int(900*duration)+1)
    interp=CubicHermiteSpline(T,sol.value(q),sol.value(v),axis=1)
    q,v,a=[interp(refined,i) for i in (0,1,2)]
    data=batch(f,q,v,a)
    spec=asdict(Setup())
    electrical,current=pack(data["rate"],data["tau"],dict(spec=spec))
    alt=asdict(Setup(temp=40.,voltage=15.35,cell=.017,field=.85))
    other,mode=pack(data["rate"],data["tau"],dict(spec=alt))
    rx,rz,rp=data["wrench"]
    stat=dict(final_m_s=v[0,-1],range_m=q[0,-1],speed_m_s=v[0].max(),duration_s=duration,peak_m_s2=a[0].max(),minimum_m_s2=a[0].min(),lean_deg=math.degrees(q[2].min()),
        actual_cg_m_s=data["cg_v"][0,-1],mass=d["total_kg"],source=d["source"],omega_peak=np.max(abs(data["rate"]),axis=1),rpm=max(speed,initial)/r*60./(2.*math.pi),
        slip_error_m_s=np.max(abs(data["contact_v"])),residual_moment_Nm=np.max(abs(rp)),support_N=[min(rz),max(rz)],peak_tangential_N=np.max(abs(rx)),
        friction=np.max(abs(rx/rz)),torque=np.max(abs(data["tau"]),axis=1),current=electrical,sensitivity=other,inputs=spec,alternate=alt,tire=tire)
    print(name,"speed",stat["speed_m_s"],"travel",stat["range_m"],"res",stat["residual_moment_Nm"],"lean",stat["lean_deg"],"mu",stat["friction"],"torque",stat["torque"])
    for item in [electrical,other]:print(item["faults"],item.get("peak_A"),item.get("margin_V"),flush=True)
    if abs(v[0,-1]-speed)>1.e-5 or abs(v[0,0]-initial)>1.e-5 or stat["slip_error_m_s"]>1.e-5 or min(rz)<=0:raise ValueError("run")
    if continuation:stat.update(continuation=continuation,peak_pitch_deg=math.degrees(q[2].max()))
    dump(TAPE/(name+".json"),stat)
    np.savez_compressed(TAPE/(name+".npz"),t=refined,q=q,v=v,a=a,**data,**current)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("name")
    p.add_argument("--target",type=float,default=8.)
    p.add_argument("--duration",type=float,default=2.91)
    p.add_argument("--initial",type=float,default=1.30)
    p.add_argument("--mass",type=float)
    p.add_argument("--tire",default="standard")
    p.add_argument("--step",type=int,default=62)
    args=p.parse_args()
    stretch(args.name,args.target,args.initial,args.tire,args.mass,args.duration,args.step)
