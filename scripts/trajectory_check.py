from flight_path import *
from scipy.integrate import cumulative_simpson,simpson
from scipy.interpolate import CubicSpline
import sys
from collections import Counter

def batch(f,q,v,a):
    def process(idx):
        out=f.map(len(idx))(q=q[:,idx],v=v[:,idx],a=a[:,idx])
        return {k:np.array(z) for k,z in out.items() if k not in ("M","link")}
    L=[process(idx) for idx in np.array_split(np.arange(q.shape[1]),max(1,math.ceil(q.shape[1]/600)))]
    return {k:np.hstack([d[k] for d in L]) for k in L[0]}
def falling(f,m,t,q,v,a):
    init=batch(f,q,v,a)
    basis=init["spin_row"]
    H0=init["Hc"][0,0]
    w=(H0-np.sum(basis[3:]*v[3:],axis=0))/basis[2]
    u=t/t[-1]
    w[0]=v[2,0]
    w[-1]=v[2,-1]
    tilt=cumulative_simpson(w,x=t,initial=0.)+q[2,0]
    err=q[2,-1]-tilt[-1]
    q[2]=tilt+err*u**3*(10.+u*(-15.+6.*u))
    v[2]=w+err/t[-1]*30.*u**2*(1.-u)**2
    a[2]=CubicSpline(t,v[2])(t,1)
    raw=batch(f,q,v,a)
    cx,h=raw["cog"][:,0]
    dx,dh=raw["cg_v"][:,0]
    k=.5*RHO*CDA/m
    sign=1 if dx>0 else -1
    val=np.arcsinh(.1/max(abs(dx),1e-10))
    cur=val+k*.1*t
    vx=sign*.1/np.sinh(cur)
    target=np.vstack([cx+sign*np.log(np.tanh(cur*.5)/np.tanh(val*.5))/k,h+t*(dh-.5*G*t)])
    speed=np.vstack([vx,dh-G*t])
    acc=np.vstack([-k*vx*np.hypot(vx,.1),np.full(len(t),-G)])
    changes=[]
    for m1,key,goal in zip((q,v,a),("cog","cg_v","cg_a"),(target,speed,acc)):
        delta=goal-raw[key]
        changes.append(np.max(abs(delta),axis=1))
        m1[:2]+=delta
    cur=batch(f,q,v,a)
    Hdot=CubicSpline(t,cur["Hc"][0])(t,1)
    a[2]+=(Hdot-cur["wrench"][2])/cur["spin_row"][2]
    adjusted=batch(f,q,v,a)
    a[:2]+=acc-adjusted["cg_a"]
    return q,v,a,dict(correction_tilt_rad=err,adjust=changes,momentum=H0)
def sample(name,hz=1800):
    d=np.load(TAPE/(name+".npz"))
    spec=get(TAPE/(name+".json"))
    f,r,mc=model(spec["tire"],spec["kg"])
    t0=d["t"]
    i,j=[int(d[x]) for x in ("liftoff","landing")]
    duration=t0[[0,i,j,-1]]
    grids=[np.linspace(x,y,2*int(math.ceil((y-x)*hz/2.))+1) for x,y in zip(duration,duration[1:])]
    t=np.r_[grids[0][:-1],grids[1],grids[2][1:]]
    sl=slice(len(grids[0])-1,len(grids[0])+len(grids[1])-1)
    seg=CubicHermiteSpline(t0,d["q"],d["v"],axis=1)
    q,v,a=[seg(t,i) for i in (0,1,2)]
    mismatch=np.max(abs(seg(t0,2)-d["a"]),axis=1)
    start=q[:,sl.start].copy()
    end=q[:,sl.stop-1].copy()
    q[:,sl],v[:,sl],a[:,sl],track=falling(f,spec["kg"],t[sl]-t[sl.start],q[:,sl],v[:,sl],a[:,sl])
    track.update(closing=q[:,sl.stop-1]-end,opening=q[:,sl.start]-start,original_node_accel_mismatch=mismatch)
    return q,v,a,t,sl,track,spec,f,r,mc

def pack(w,tau,spec):
    setup=Setup(**spec["spec"])
    out=[]
    failure=Counter()
    for speed,moment in zip(w.T,tau.T):
        motor_load=dict(zip(MOTOR_NAMES,zip(speed.tolist(),moment.tolist())))
        t=operating(setup.modelled,motor_load,**setup.options())
        failure.update(t["faults"])
        out.append(t)
    if any(not p["channels"] for p in out):
        return dict(known=False,faults=failure),{}
    def each(k):return np.array([[p["channels"]["Left_"+m][k] for p in out] for m in MOTOR_NAMES])
    dc=np.array([p["pack_A"] for p in out])
    return dict(known=True,design_A=setup.limit,peak_A=dc.max(),min_A=dc.min(),bus_V=min(p["bus_V"] for p in out),
        faults=failure,margin_V=np.min(each("phase_margin"),axis=1),phase_A=np.max(abs(each("iq")),axis=1),
        flex_W=np.max(each("flex_W")),above_15A=int((dc>15.).sum()),above_trial=int((dc>setup.limit).sum()),
        unverified_charging=int((dc<-.01).sum())),dict(I=dc,dc_V=each("dc_V"),iq=each("iq"),rise=each("rise_rate_K_s"),flex=each("flex_W"),margin=each("phase_margin"))
def integral(x,t):
    return np.trapezoid(x,t,axis=-1)
def inspect(name,hz=1800):
    q,v,a,t,sl,track,spec,f,r,mc=sample(name,hz)
    air=np.zeros(len(t),dtype=bool)
    air[sl]=True
    dt=t[sl]-t[sl.start]
    data=batch(f,q,v,a)
    tau=data["tau"]
    w=data["rate"]
    W=data["wrench"]
    drive,curr=pack(w,tau,spec)
    if curr:
        amps=curr["I"]
        drive.update(adiabatic_K=integral(curr["rise"],t),pulse_A2s=integral(amps**2,t),rms_A=math.sqrt(integral(amps**2,t)/t[-1]),
            above15_ms=1000*integral((amps>15.).astype(float),t),bus_energy_J=integral(amps*(spec["spec"]["voltage"]-amps*(4*spec["spec"]["cell"]+hardware("coil01")["pack"])),t))
    d=data["cog"][1,sl]
    height=q[1]-r
    ref=d[0]+data["cg_v"][1,sl.start]*dt-G*.5*dt*dt
    z_max=int(np.argmax(height))
    cg_max=int(np.argmax(data["cog"][1]))
    body_max=int(np.argmax(data["root"][1]))
    loaded=(~air)&(W[1]>1.)
    z=data["root"][1]+np.sin(q[2])*(-.09)+np.cos(q[2])*(-.041)
    peak=np.max(abs(tau),axis=1)
    changem=np.max(abs(data["Hc"][0,sl]-data["Hc"][0,sl.start]))
    report=dict(case=name,source=spec["source"],mesh=mc["source"],tire=spec["tire"],mass=spec["kg"],hz=hz,
        time_s=dict(lift=t[sl.start],land=t[sl.stop-1],wheel_apex=t[z_max],torso_apex=t[body_max],cg_apex=t[cg_max],flight=dt[-1]),
        motion=dict(roll_m_s=np.max(abs(data["contact_v"][0,~air])),height_m=height.max(),com_gain_m=d.max()-d[0],v_launch=data["cg_v"][:,sl.start],
          v_hit=data["cg_v"][:,sl.stop-1],air_trajectory_error_m=np.max(abs(d-ref)),air_horizontal_vertical_N=np.max(abs(W[:2,air]),axis=1),
          air_H_change=changem,residual_ground_Nm=np.max(abs(W[2,~air])),residual_air_Nm=np.max(abs(W[2,air])),
          peak_ground_N=np.max(W[1,~air]),minimum_ground_N=np.min(W[1,~air]),tangential_N=np.max(abs(W[0,~air])),
          friction_required=np.max(abs(W[0,loaded]/W[1,loaded])),slip_deficit_N=np.max(abs(W[0,~air])-W[1,~air]*spec["spec"]["mu"]),
          front_z=z.min(),knee_rad=[q[4].min(),q[4].max()],angular_speed=np.max(abs(w),axis=1),
          angular_accel=np.max(abs(data["accel"]),axis=1),torque=peak,torque_limit=THR,torque_margin=THR-peak,
          swing_rad=[q[2].min(),q[2].max()],joint_velocity_margin=VEL-np.max(abs(w),axis=1)),electrical=drive,track=track)
    dump(TAPE/(name+"_trace.json"),report)
    np.savez_compressed(TAPE/(name+"_trace.npz"),t=t,q=q,v=v,a=a,air=air,**data,**curr)
    print(name,"source",spec["source"]==mc["source"],"t",report["time_s"])
    for key in ("motion","electrical","track"):print(key,report[key],flush=True)
    return report
if __name__=="__main__":inspect(sys.argv[1])
