from pitch_model import *
import time,argparse
from scipy.interpolate import CubicHermiteSpline,PchipInterpolator
from dataclasses import dataclass,asdict

@dataclass(frozen=True)
class Setup:
    modelled:str="coil01"
    field:float=.75
    temp:float=80.
    voltage:float=15.95
    cell:float=.021
    load:float=10.
    bus_temp:float=50.
    limit:float=15.
    flux_factor:float=1.
    mu:float=.655
    def options(self):
        return dict(field=self.field,temp=self.temp,ocv=self.voltage,cell=self.cell,aux=self.load,bus_temp=self.bus_temp)
    def summary(self):
        return [motor(self.modelled,k,self.field,self.temp) for k in MOTOR_NAMES]

def supply(opt):
    tau=ca.SX.sym("torque",3)
    omega=ca.SX.sym("velocity",3)
    parts=opt.summary()
    def field(k):return ca.DM([d[k] for d in parts])
    ratio=field("ratio")
    eff=field("efficiency")
    shaft=omega*ratio
    electric=shaft*field("pairs")
    iq=tau/field("output_kt")*(1.-.5*(1.-eff**2)*(1.-ca.tanh(tau*omega/.55)))
    vq=electric*field("lambda_Wb")+iq*field("path_ohm")
    vd=-electric*field("inductance")*iq
    volts=ca.sqrt(vq*vq+vd*vd+.0001)
    pv=1.5*vq*iq+.0378*ca.sqrt(iq*iq+.01)+.31
    diss=1.5*iq*iq*field("winding_ohm")
    power=ca.sum1(pv)*2.+opt.load
    hw=hardware(opt.modelled)
    r=hw["pack"]+4.*opt.cell
    protect=opt.limit*(opt.voltage-opt.limit*r)
    eta=1.+.00393*(opt.bus_temp-20.)
    reach=ca.DM([max(a[k] for a in hw["feeders"].values())*eta for k in MOTOR_NAMES])
    line=opt.voltage-r*opt.limit
    amps=pv/(line-1.1)
    shared=amps[1]+amps[2]
    drop=reach[0]*amps[0]**2+reach[1]*shared**2+reach[2]*amps[2]**2
    vdc=ca.vertcat(line-reach[0]*amps[0],line-reach[1]*shared,line-reach[1]*shared-reach[2]*amps[2])
    margin=vdc*.953/math.sqrt(3.)-volts
    return ca.Function("supply",[tau,omega],[power+2.*drop,iq,volts,margin,diss,pv],["tau","rate"],["watts","iq","volts","margin","heat","branch"]),protect
class Route:
    def __init__(self,rig,nominal=None,tire="standard",hmax=.25,speed=1.30,level=1):
        self.setup=rig
        self.sim,self.r,self.machine=model(tire,nominal)
        self.circuit,self.maxpower=supply(rig)
        self.tire=tire
        self.origin,self.speed,self.steady=start(tire,nominal,speed,height=.218+self.r-.04)
        self.height=hmax
        self.stride=speed
        self.level=level
        self.during=self.durations()
        self.n=len(self.during)+1
        self.seed=.393
    def durations(self):
        steps=lambda dt,n:[dt/max(2,round(n*self.level))]*max(2,round(n*self.level))
        up=steps(.24,9)+steps(.080,8)+steps(.055,12)
        edge=steps(.09,9)+steps(.41,11)
        air=edge+edge[::-1]
        down=steps(.055,12)+steps(.075,8)+steps(.28,9)
        self.last=len(up)
        self.touch=len(up)+len(air)
        self.key=len(up)+len(air)//2
        return np.r_[up,air,down]
    def clock(self,dt):
        span=self.during.copy()
        span[self.last:self.touch]*=dt
        return np.r_[0.,np.cumsum(span)]
    def guess(self):
        t=self.clock(self.seed)
        y=t-t[self.last]
        a=self.seed
        q=self.origin[:,None]+self.speed[:,None]*t[None,:]
        r=self.r
        knots=np.array([min(y),-.24,-.113,-.061,0.,.035,a/2,a-.035,a,a+.064,a+.109,a+.226,max(y)])
        k=PchipInterpolator(knots,[self.origin[4],.8,1.025,.895,-.36,-.61,1.028,-.59,-.36,.91,1.02,.72,self.origin[4]])(y)
        q[4]=k
        q[3]=self.origin[3]+(self.origin[4]-k)*.59
        q[2]=PchipInterpolator(knots,[0.,-.03,-.022,.033,.075,.082,.09,-.078,-.103,-.031,.035,.041,0.])(y)
        flight=(y>0)&(y<a)
        q[1,flight]=r+self.height*4.*y[flight]*(a-y[flight])/a**2
        v=np.gradient(q,t,axis=1,edge_order=2)
        v[1,~flight]=0.
        acc=np.gradient(v,t,axis=1,edge_order=2)
        acc[1,~flight]=0.
        acc[1,flight]=-G
        v[:,0]=v[:,-1]=self.speed
        acc[:,0]=acc[:,-1]=0.
        return q,v,acc
    def build(self,strengthen=0.,electrical=False,target=True,landing_m=0.):
        if not 0. <= landing_m < self.height:
            raise ValueError("landing elevation")
        o=ca.Opti()
        self.o=o
        n=self.n
        allvars=o.variable(18,n)
        Q=allvars[:6,:]
        V=allvars[6:12,:]
        A=allvars[12:,:]
        V0=ca.DM([3.,3.,8.,20.,33.,80.])
        A0=ca.DM([21.,55.,143.,320.,610.,530.])
        scale=ca.DM([1.,.2,.23,.63,1.,35.])
        q=Q*ca.repmat(scale,1,n)
        v=V*ca.repmat(V0,1,n)
        a=A*ca.repmat(A0,1,n)
        air=o.variable()
        o.subject_to(o.bounded(.223,air,.432))
        o.set_initial(air,self.seed)
        peak=o.variable()
        o.subject_to(o.bounded(.001,peak,1. if electrical else 5.5))
        o.set_initial(peak,1.5)
        self.var=(q,v,a,air,peak)
        r=self.r
        c=self.key
        x=self.last
        y=self.touch
        guess=self.guess()
        for mat,values,sc in zip([Q,V,A],guess,[scale,V0,A0]):o.set_initial(mat,values/np.array(sc))
        d=ca.horzcat(*[air*float(t) if x<=i<y else float(t) for i,t in enumerate(self.during)])
        step=ca.repmat(d,6,1)
        o.subject_to(q[:,0]==self.origin)
        o.subject_to(V[:,0]==ca.DM(self.speed)/V0)
        o.subject_to(A[:,0]==0.)
        o.subject_to(q[2:5,-1]==self.origin[2:5])
        o.subject_to(v[[0,2,3,4],-1]==self.speed[[0,2,3,4]])
        o.subject_to(A[:,-1]==0.)
        sim=self.sim.map(n)(q=q,v=v,a=a)
        def balance(q1,v1,a1,dt):
            pos=q1[:,1:]-q1[:,:-1]-dt*v1[:,:-1]-dt**2*(a1[:,:-1]/3.+a1[:,1:]/6.)
            vel=v1[:,1:]-v1[:,:-1]-dt*.5*(a1[:,:-1]+a1[:,1:])
            return pos,vel
        eq=balance(q,v,a,step)
        centre=balance(*[sim[k][:,x:y+1] for k in ("cog","cg_v","cg_a")],step[:2,x:y])
        eq[1][2,x:y]=(sim["Hc"][:,x+1:y+1]-sim["Hc"][:,x:y])/.0075
        for e,cc,gain,alpha in zip(eq,centre,(30.,5.),(scale,V0)):
            e[:2,x:y]=cc
            o.subject_to(e*gain/ca.repmat(alpha,1,n-1)==0.)
        stance=list(range(1,x+1))+list(range(y,n-1))
        o.subject_to(A[1,stance]==0)
        o.subject_to((a[0,stance]+r*a[5,stance])/30.==0.)
        o.subject_to(q[1,y]==r+landing_m)
        if landing_m:
            o.subject_to(q[1,c:y]>=r+landing_m)
            o.subject_to(sim["knee"][1,c:]>=landing_m+.022)
        o.subject_to(V[1,y]==0.)
        o.subject_to(v[0,y]+r*v[5,y]==0.)
        o.subject_to(q[1,x+1:y]>=r)
        if target:
            o.subject_to(q[1,c]==r+self.height)
            o.subject_to(q[1,x+1:c]<=r+self.height)
            o.subject_to(q[1,c+1:y]<=r+self.height)
            o.subject_to(v[1,c]==0.)
        else:
            o.subject_to(q[1,c]<=r+self.height)
            o.subject_to(v[1,c]==0.)
        o.subject_to(o.bounded(-.193,q[2,:],.193))
        o.subject_to(o.bounded(-102.,v[5,:],27.))
        o.subject_to(o.bounded(-.636,q[3,:],1.49))
        o.subject_to(o.bounded(KNEE_LIMITS[0]+.014,q[4,:],KNEE_LIMITS[1]-.02))
        o.subject_to(o.bounded(-3.,ca.vec(V),3.))
        o.subject_to(o.bounded(-6.5,ca.vec(A),6.5))
        o.subject_to(q[4,c]>=.92)
        o.subject_to(q[4,x]>=-.66)
        o.subject_to(q[4,y]>=-.66)
        o.subject_to(q[4,x]<=.58)
        o.subject_to(q[4,y]<=.58)
        fx,fz,res=ca.vertsplit(sim["wrench"])
        o.subject_to(res[1:-1]==0.)
        o.subject_to(fx[x:y+1]/30.==0.)
        o.subject_to(fz[x:y+1]/30.==0.)
        loaded=list(range(1,x))+list(range(y+1,n-1))
        o.subject_to(o.bounded(.0001,fz[loaded]/35.,6.6))
        o.subject_to((fx[loaded]-fz[loaded]*self.setup.mu)/25.<=0.)
        o.subject_to((-fx[loaded]-fz[loaded]*self.setup.mu)/25.<=0.)
        for u,l in [(-.090,-.041),(-.050,-.0445),(.030,-.044),(.067,-.034)]:
            z=sim["root"][1,:]+ca.sin(q[2,:])*u+ca.cos(q[2,:])*l
            o.subject_to(z>=.003)
        o.subject_to(sim["knee"][1,:]>.022)
        o.subject_to(o.bounded(.028,sim["root"][1,c]-q[1,c],.075))
        o.subject_to(o.bounded(-.08,sim["root"][0,:]-q[0,:],.083))
        o.subject_to(o.bounded(-.026,q[3,c],.55))
        o.subject_to(q[4,x-round(12*self.level)]>.79)
        o.subject_to(q[4,y+round(12*self.level)]>.64)
        tau=sim["tau"]
        rate=sim["rate"]
        el=self.circuit.map(n)(tau=tau,rate=rate)
        o.subject_to(ca.vec((1.018*tau)**2-ca.repmat(ca.DM(THR**2),1,n))<=0.)
        power=el["watts"]
        o.subject_to(power/self.maxpower<=peak)
        o.subject_to(ca.vec(el["margin"]+3.*(peak-1.))>=.075)
        o.subject_to(ca.vec(el["iq"]**2/31.**2)<=1.)
        if electrical:
            o.subject_to(power>=10.25)
            edges=list(range(x-5,x+7))+list(range(y-6,y+6))
            o.subject_to(power[edges]>=20.)
            active=np.r_[np.arange(max(0,x-round(18*self.level)),x+6),np.arange(y-5,min(n-1,y+round(18*self.level)))].astype(int).tolist()
            for ratio in (.5,.245,.755):
                if ratio!=.5:active=edges
                gap=step[:,active]*ratio
                p=q[:,active]
                u=v[:,active]
                u0=a[:,active]
                u1=(1.-ratio)*u0+ratio*a[:,[i+1 for i in active]]
                qm=p+gap*u+gap**2*(u0/3.+u1/6.)
                vm=u+gap*.5*(u0+u1)
                pre=self.sim.map(len(active))(q=qm,v=vm,a=u1)
                mid=self.circuit.map(len(active))(tau=pre["tau"],rate=pre["rate"])
                o.subject_to(mid["watts"]>=10. if ratio==.5 else mid["watts"]>=18.)
                focus=[j for j,k in enumerate(active) if k in edges and x<=k<y]
                sub=[j for j,k in enumerate(active) if k in edges and (k<x or k>=y)]
                o.subject_to(mid["watts"][sub]>=16.)
                control=qm[:,focus]
                change=vm[:,focus]
                acc=ca.vertcat(u1[:2,focus]-pre["wrench"][:2,focus]/self.machine["total_kg"],u1[2:,focus])
                graph=self.sim.map(len(focus))
                free=graph(q=control,v=change,a=acc)
                phi=acc[2,:]-free["wrench"][2,:]/free["spin_row"][2,:]
                proper=ca.vertcat(acc[:2,:],phi,acc[3:,:])
                shift=graph(q=control,v=change,a=proper)
                out=graph(q=control,v=change,a=ca.vertcat(proper[:2,:]-shift["wrench"][:2,:]/self.machine["total_kg"],proper[2:,:]))
                airborne=self.circuit.map(len(focus))(tau=out["tau"],rate=out["rate"])
                o.subject_to(airborne["watts"]>=21.)
                stance_i=[j for j,k in enumerate(active) if k<x or k>=y]
                o.subject_to(o.bounded(-.031,pre["wrench"][2,stance_i],.031))
                o.subject_to(mid["watts"]<=self.maxpower*peak)
        objective=.0031*ca.sumsqr(A[:,1:]-A[:,:-1])+.006*ca.sumsqr(q[2,:]/.12)+.0002*ca.sumsqr(V)
        objective+=.0001*ca.sumsqr(tau/.55)+.005*ca.sumsqr((v[0,:]-self.stride)/1.65)
        objective+=.006*ca.sumsqr(tau[:,1:]-tau[:,:-1])+.00006*ca.sumsqr(power/100.)
        objective+=.012*ca.sumsqr((sim["cg_v"][0,:]-self.stride)/.6)+.029*((air-.391)/.05)**2
        objective+=.014*((q[4,c]-1.04)/.1)**2
        o.minimize(peak*8.+objective/self.level if target else peak*.06+objective/self.level-1800.*(q[1,c]-r))
        o.solver("ipopt",{"print_time":False,"expand":True,"detect_simple_bounds":True},{"linear_solver":"mumps","max_iter":535,"hessian_approximation":"limited-memory","tol":1e-5,"acceptable_tol":1.e-4,"print_level":5,"mu_strategy":"monotone","sb":"yes"})
    def solve(self,name,seed=None):
        if seed:
            p=np.load(TAPE/(seed+".npz"))
            tt=self.clock(float(p["air"]))
            z=CubicHermiteSpline(p["t"],p["q"],p["v"],axis=1)
            for a,b in zip(self.var,[z(tt),z(tt,1),z(tt,2),p["air"],p["peak"]]):self.o.set_initial(a,b)
        stage=time.monotonic()
        try:
            s=self.o.solve()
            valid=True
        except RuntimeError as e:
            print(str(e)[-380:],flush=True)
            s=self.o.debug
            valid=False
        q,v,a,t,peak=[s.value(x) for x in self.var]
        h=q[1,self.key]-self.r
        print(name,"wall",round(time.monotonic()-stage,3),"converged",valid,"peak",round(peak,5),"air",round(t,5),"height",round(h,6),flush=True)
        ts=self.clock(t)
        np.savez(TAPE/(name+".npz"),q=q,v=v,a=a,air=t,peak=peak,t=ts,liftoff=self.last,landing=self.touch,apex=self.key,r=self.r,valid=valid)
        dump(TAPE/(name+".json"),dict(tire=self.tire,kg=self.machine["total_kg"],spec=asdict(self.setup),initial=self.stride,goal=self.height,source=self.machine["source"],status=self.o.stats()["return_status"]))
        y=self.sim.map(self.n)(q=q,v=v,a=a)
        z=self.circuit.map(self.n)(tau=y["tau"],rate=y["rate"])
        print("power",np.array(z["watts"]).min(),np.array(z["watts"]).max(),"tau",np.max(abs(np.array(y["tau"])),1),"force",np.array(y["wrench"])[1].max(),flush=True)
        print("knee range",np.min(q[4]),np.max(q[4]),"speed",np.max(abs(np.array(y["rate"])),1),"worst V",np.array(z["margin"]).min(),flush=True)
        return valid
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--seed")
    ap.add_argument("--target",type=float,default=.25)
    ap.add_argument("--speed",type=float,default=1.3)
    ap.add_argument("--mass",type=float)
    ap.add_argument("--level",type=float,default=1)
    ap.add_argument("--electrical",action="store_true")
    ap.add_argument("--free",action="store_true")
    ap.add_argument("--tire",default="standard")
    ap.add_argument("--temperature",type=float,default=80.)
    ap.add_argument("--field",type=float,default=.75)
    ap.add_argument("--supply",type=float,default=15.95)
    ap.add_argument("--limit",type=float,default=15.)
    ap.add_argument("--cell",type=float,default=.021)
    p=ap.parse_args()
    task=Route(Setup(temp=p.temperature,field=p.field,voltage=p.supply,limit=p.limit,cell=p.cell),p.mass,p.tire,p.target,p.speed,p.level)
    task.build(electrical=p.electrical,target=not p.free)
    if not task.solve(p.name,p.seed):raise SystemExit(1)
