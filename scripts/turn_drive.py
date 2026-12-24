from course_audit import *
from flight_path import Setup
def steer(label="bend01",speed=1.3,target_deg=23.,span=1.16,hz=600):
    t=np.linspace(0.,span,round(span*hz)+1)
    u=t/span
    goal=math.radians(target_deg)
    psi=goal*(u-np.sin(2.*np.pi*u)/(2.*np.pi))
    omega=goal/span*(1.-np.cos(2.*np.pi*u))
    alpha=2.*np.pi*goal/span**2*np.sin(2.*np.pi*u)
    xy=cumulative_trapezoid(speed*pos(psi),t,axis=0,initial=0.).T
    f,r,d=model()
    q0,v0,raw=start(speed=speed)
    q=np.tile(q0[:,None],(1,len(t)))
    q[0]+=speed*t
    q[5]-=speed*t/r
    zc=raw["cog"][1]
    xc=raw["cog"][0]-q0[0]
    mass=d["total_kg"]
    parts=get(TAPE/"pieces.json")["parts"]
    half=(parts["Wheel_Standard_Tread_Left"]["mid_mm"][1]-parts["Wheel_Standard_Tread_Right"]["mid_mm"][1])*.0005
    def extent(r):
        x,y,_,xd,yd,_=np.array(r["bound"])*.001
        return max(abs(x-q0[0]),abs(xd-q0[0]))**2+max(abs(y),abs(yd))**2
    yaw=sum(r["g"]*.001*extent(r) for k,r in parts.items() if active(k,"standard"))
    offset=np.array([1.,-1.])[:,None]*half
    road=speed-offset*omega
    w=-road/r
    angles=(-speed*t+offset*psi)/r
    spin=offset*alpha/r
    accel=speed*omega+xc*alpha
    Fz=mass*G*.5-mass*zc*accel/(2.*offset)
    Fy=Fz*accel/G
    forward=raw["wrench"][0]-mass*xc*omega**2
    moment=yaw*alpha+mass*accel*xc
    Fx=forward*.5-moment/(2.*offset)
    J=d["groups"]["tread"]["I_kgm2"]*.5
    wheel=-r*Fx-Fz*CROLL*r+J*spin+DRAG[2]*np.tanh(w/2.)
    slip=road+r*w
    mu=np.hypot(Fx,Fy)/Fz
    checks=[]
    for i in range(len(t)):
        request={}
        for j,s in enumerate(MIRROR):
            demand=raw["tau"][:2]*(2.*Fz[j,i]/(mass*G))
            for axis,v in zip(MOTOR_NAMES,demand):request[s+"_"+axis]=(0.,float(v))
            request[s+"_Wheel"]=(float(w[j,i]),float(wheel[j,i]))
        check=operating("coil01",request,**Setup().options())
        checks.append(check)
    fail=sorted(set(y for item in checks for y in item["faults"]))
    stat=dict(speed_m_s=speed,goal_deg=target_deg,track_m=2*half,nominal_turn_radius_m=speed/omega.max(),yaw_inertia_envelope=yaw,peak_yaw_rate=omega.max(),
              min_normal_N=Fz.min(),peak_lateral_m_s2=max(abs(accel)),peak_wheel_torque=max(abs(wheel).max(1)),tire_friction_mu=mu.max(),
              peak_current_A=max(x["pack_A"] for x in checks if "pack_A" in x),faults=fail,spin_m_s=abs(slip).max(),
              mass=mass,source=d["source"],wheel_frame=["Left","Right"],tire="standard",duration_s=span,
              scope="Finite planar differential arc and conservative yaw inertia estimate with static radial load redistribution. Vertical motion, roll compliance and lateral tire transients are not solved.")
    if min(Fz.min(),.60-mu.max())<=0. or abs(slip).max()>1.e-10 or abs(wheel).max()>THR[-1] or fail:raise RuntimeError(stat)
    dump(TAPE/(label+".json"),stat)
    np.savez_compressed(TAPE/(label+".npz"),t=t,q=q,xy=xy,psi=psi,w=w,wheel=angles,mu=mu,Fx=Fx,Fy=Fy,Fz=Fz,torque=wheel)
    print(label,stat)
if __name__=="__main__":steer()
