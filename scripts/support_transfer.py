from contact_hulls import *
from fold_pose import motion
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline
def eased(x):
    t=np.clip(x,0.,1.)
    return t**3*(10.-15.*t+6.*t*t)
def track(t,nodes):
    x,y=np.array(nodes,dtype=float).T
    return PchipInterpolator(x,y)(np.clip(t,x[0],x[-1]))
def support(q,tire):
    contact=reach(q,tire)
    levels=heights(contact)
    return levels.min(0),np.argmin(levels,axis=0)
def close_to_ground(q,tire="standard",air=None):
    ground,_=support(q,tire)
    change=ground*.001 if air is None else np.where(air,np.minimum(0.,ground),ground)*.001
    q[1]-=change
    return change

def start_up(t,tire):
    q0,_,_=start(tire,height=.218 if tire=="standard" else .228)
    h=track(t,[(0,-2.53),(.095,-2.53),(.19,-2.03),(.281,-1.39),(.465,-.835),(.578,-.793),(.865,-.796),(1.02,-.60),(1.21,.018),(1.348,.268),(1.446,.206),(1.58,q0[3]),(1.72,q0[3])])
    k=track(t,[(0,RETRACT[1]),(.6,RETRACT[1]),(.94,1.12),(1.158,.866),(1.359,.522),(1.45,.619),(1.602,q0[4]),(1.72,q0[4])])
    low,high=-.64+np.zeros(len(t)),np.zeros(len(t))
    profile=shapes(tire)["core"]
    a,u=knobs(h,k)
    r=40. if tire=="standard" else 50.
    for _ in range(25):
        theta=(low+high)*.5
        belly=(normal(theta)@profile.T).min(1)
        air=turn_xz(theta,u)[:,1]-r-belly
        low=np.where(air>0,theta,low)
        high=np.where(air>0,high,theta)
    tilt=.5*(low+high)
    blend=eased((t-.867)/.426)
    tilt=(1.-blend)*tilt+blend*track(t,[(0,-.253),(.864,-.253),(1.048,-.183),(1.342,.051),(1.477,-.018),(1.614,0.),(1.72,0.)])
    tilt=gaussian_filter1d(tilt,2.2)
    return tilt,h,k
@lru_cache(None)
def rear_rest():
    with np.load(TAPE/"loops.npz") as f:
        skids=f["Battery_Pack_Housing"]
        fins=np.vstack([f["Head_FinL"],f["Head_FinR"]])
    def balance(theta):return float((fins@normal(theta)).min()-(skids@normal(theta)).min())
    pitch=brentq(balance,2.0,2.35)
    common=min(fins@normal(pitch))
    err=common-(shapes()["core"]@normal(pitch)).min()
    if abs(err)>1.e-4:raise ValueError("rear support")
    def toe(points):return float(points[(points@normal(pitch)).argmin()]@xline(pitch))
    return dict(pitch=pitch,battery=toe(skids),ears=toe(fins),height=-common)
def roll_back(t,tire):
    q0,_,_=start(tire,height=.218 if tire=="standard" else .228)
    home=rear_rest()["pitch"]
    tilt=track(t,[(0.,0.),(.091,0.),(.213,.094),(.343,.413),(.497,1.124),(.601,1.823),(.67,home),(.723,home-.087),(.775,home),(.812,home-.018),(.853,home),
        (1.032,home),(1.111,home),(1.183,2.011),(1.283,1.593),(1.410,.956),(1.548,.244),(1.639,-.103),(1.758,.039),(1.88,-.017),(2.038,0.),(2.18,0.)])
    phi=track(t,[(0,q0[3]),(.09,q0[3]),(.238,.597),(.381,.893),(.469,1.054),(.57,1.73),(.695,2.603),(.868,2.903),(.982,2.917),(1.115,2.241),(1.238,1.172),(1.344,.659),(1.427,.55),
      (1.59,.273),(1.698,.19),(1.815,.337),(1.923,.193),(2.05,q0[3]),(2.18,q0[3])])
    b=track(t,[(0,q0[4]),(.091,q0[4]),(.249,.667),(.367,.731),(.543,.855),(.715,.807),(.885,.673),(1.014,.594),
      (1.105,.582),(1.271,.373),(1.387,.412),(1.55,.766),(1.643,.985),(1.739,.753),(1.901,.518),(2.03,q0[4]),(2.18,q0[4])])
    return tilt,phi-tilt,b
def passage(tag,kind,tire="standard",hz=600):
    duration={"unfold":1.72,"right":2.18}[kind]
    t=np.linspace(0.,duration,int(hz*duration)+1)
    r=.04 if tire=="standard" else .05
    theta,h,b=(start_up if kind=="unfold" else roll_back)(t,tire)
    k,u=knobs(h,b)
    w=turn_xz(theta,u)*.001
    q=np.vstack([w[:,0],w[:,1],theta,h,b,np.zeros_like(t)])
    rough,index=support(q,tire)
    z=-rough*.001
    grip=index==3
    fixed=index==0
    phi=theta+h
    def derivative(x):return np.gradient(x,t,edge_order=2)
    def ramp(x):return cumulative_trapezoid(x,t,initial=0.)
    vx=np.where(fixed,-z*derivative(theta),np.where(index==1,-z*derivative(phi),0.))
    if kind=="unfold":
        vx=np.where(t<.929,vx,derivative(track(t,[(0.,0.),(.928,0.),(1.22,.028),(1.48,.038),(1.61,.032),(1.72,.032)])))
    else:
        coast=derivative(track(t,[(0.,0.),(.08,0.),(.285,-.014),(.469,-.023),(.716,-.116),(.918,-.116),(1.06,-.115),(1.21,-.086),(1.282,-.058),(1.428,-.001),(1.66,.034),(1.845,.029),(2.05,.03),(2.18,.03)]))
        vx=np.where(grip,coast,vx)
    q[0]+=ramp(gaussian_filter1d(vx,.016*hz))
    wheel_v=derivative(q[0])
    ratio=np.clip(gaussian_filter1d(grip.astype(float),.009*hz)*2.16,0.,1.)
    ratio[grip]=1.
    free=derivative(phi+b)
    q[5]=ramp(-wheel_v*ratio/r+(1.-ratio)*free)
    q[1]+=z
    changes=close_to_ground(q,tire)
    result=reach(q,tire)
    shape=heights(result)
    if abs(shape.min(0)).max()>5.e-6:raise AssertionError("ground")
    carrier=q[1]-w[:,1]
    envelope=np.stack([j[:,2] for key,j in result.items() if not key.startswith("wire")]).max(0)
    silhouette=np.stack([j[:,4] for j in result.values()]).max(0)-np.stack([j[:,3] for j in result.values()]).min(0)
    info=[]
    raw=gaussian_filter1d(q,.015*hz,axis=1)
    curve=CubicSpline(t,raw,axis=1)
    v=curve(t,1)
    a=curve(t,2)
    fn,_,ms=model(tire)
    y=fn.map(len(t))(q=raw,v=v,a=a)
    accel=np.array(y["accel"])
    rate=np.array(y["rate"])
    cog=np.array(y["cog"])
    vel=np.array(y["cg_v"])
    m=ms["total_kg"]
    marks=np.flatnonzero(np.diff(index)!=0)
    for n in np.r_[0,marks+1,len(t)-1]:
        info.append(dict(time=t[n],support=["body","upper","shin","wheel"][index[n]],cg_z=cog[1,n],cg_vz=vel[1,n],theta=theta[n]))
    touch=grip&(np.roll(grip,1))&np.roll(grip,-1)
    closure_mm=max(abs(closure(x).length+closure(x).compression-PIN_SPAN) for x in b)
    world=np.array([np.max(np.abs(derivative(s))) for s in [h,b, q[5]-phi-b]])
    ground_slip=np.max(abs((derivative(q[0])+r*derivative(q[5]))[touch]))
    proof=dict(kind=kind,tire=tire,mass_kg=m,source=ms["source"],duration=duration,samples=len(t),events=info,clearance_min_mm=shape.min(1),
        max_contact_error_mm=abs(shape.min(0)).max(),min_wire_clearance_mm={k:float(v[:,0].min()) for k,v in result.items() if k.startswith("wire_")},
        height_begin_end_mm=envelope[[0,-1]],length_begin_end_mm=silhouette[[0,-1]],joint_speed=world,rms_contact_slip_bound=ground_slip,
        filtered_peak_acceleration=np.max(abs(accel),1),peak_abs_rate=np.max(abs(rate),1),minimum_height=cog[1].min(),peak_down_m_s=vel[1].min(),
        stroke_error_mm=closure_mm,min_angle=np.min(q[2:5],axis=1),max_angle=np.max(q[2:5],axis=1),
        scope="Pose reconstruction guided by EP4 and projected rigid contact hulls. Derivative screen with 15 ms smoothing. No fall strength, chassis reaction or autonomous stability claim.")
    if kind=="right":
        settle=(t>=.856)&(t<=1.100)
        rest=rear_rest()
        gx=1000.*(cog[0,settle]-q[0,settle]+w[settle,0])
        ends=np.array(sorted((rest["battery"],rest["ears"])))
        proof["seat"]=dict(rest,projected_cg_mm=[gx.min(),gx.max()],stable_margin_mm=min(gx.min()-ends[0],ends[1]-gx.max()))
        print("rear",proof["seat"],flush=True)
    dump(TAPE/(tag+".json"),proof)
    np.savez_compressed(TAPE/(tag+".npz"),q=q,t=t,v=v,a=a,index=index,root=np.vstack([q[0]-w[:,0],carrier]),cog=cog)
    print(tag,len(info),"min",shape.min(1),"wire",proof["min_wire_clearance_mm"],"slip",ground_slip,"angles",np.round(np.c_[proof['min_angle'],proof['max_angle']],2),flush=True)
    print("events",[(round(float(ev["time"]),3),ev["support"]) for ev in info[:15]],"dims",proof["height_begin_end_mm"],proof["length_begin_end_mm"],flush=True)
    if not all((q[i].min()>=lo-1e-6 and q[i].max()<=hi+1e-6) for i,(lo,hi) in [(3,(-2.5307,6.894)),(4,KNEE_LIMITS)]):raise ValueError("travel")
    if not np.all(world<VEL):raise ValueError("velocity")
    return proof
if __name__=="__main__":
    ref=sys.argv[1]
    passage(ref+"u","unfold")
    passage(ref+"b","right")
    passage(ref+"c","right","offroad")
