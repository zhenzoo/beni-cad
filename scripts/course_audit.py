from support_transfer import *
from trajectory_check import pack
from kinematics import REST,SPRING_WIRE,SPRING_TOTAL,THROW
from hub_load import C0,S0
from roll_path import COPPER,THICKNESS,RI,RO,LENGTH,WIDTH,solve as flex_position
from rig_motion import punched_centers
import z3
import argparse
def tseries(tag):
    a=np.load(TAPE/(tag+".npz"))
    p=get(TAPE/(tag+".json"))
    if p["source"]!=sha(TAPE/"pieces.json"):raise AssertionError(tag)
    if "mesh" in p and p["source"]!=p["mesh"]:raise AssertionError("rebuild "+tag)
    if tag.endswith("_trace"):
        origin=get(TAPE/(tag.removesuffix("_trace")+".json"))
        if not np.load(TAPE/(tag.removesuffix("_trace")+".npz"))["valid"]:raise ValueError(tag+" convergence")
    return a,p
def radial_screen(kg,share,mm,tread_y,inner=-1.18,outer=7.86,drop=.25):
    a,b,s,h,c,m=z3.Reals("peak_share center_y stroke_mm fall_m bound_mass actual_mass")
    proof=z3.SolverFor("QF_NRA")
    v=lambda x:z3.RealVal(str(float(x)))
    proof.add(c==v(kg),m<=c,m>0,a>=0,a<=v(share),b>=v(20.),b<=v(tread_y),s>=v(mm),s<=v(105.),h>=0,h<=v(drop))
    if proof.check()!=z3.sat:raise ValueError("empty scenario")
    proof.add(v(S0)*2*m*v(G)*a*(s+1000*h)*(b-v(inner))>v(C0)*s*(v(outer)-v(inner)))
    status=proof.check()
    if status==z3.unknown:raise RuntimeError(proof.reason_unknown())
    F=2*kg*G*share*(1.+1000.*drop/mm)
    outside=F*(tread_y-inner)/(outer-inner)
    forbidden=S0*outside>C0
    if forbidden!=(status==z3.sat):raise AssertionError("mixed proof")
    return dict(mass_kg=kg,share_limit=share,min_stroke_mm=mm,contact_limit_mm=tread_y,mount_mm=[inner,outer],drop_m=drop,force_N=F,bearings_N=[F-outside,outside],static_factor=C0/outside,overload=str(status),witness=str(proof.model()) if status==z3.sat else None)
def geometry():
    data=get(TAPE/"pieces.json")["parts"]
    standard,wide=(data["Wheel_"+j+"_Tread_Left"] for j in ("Standard","OffRoad"))
    a=get(WORK/"hub03"/"radial_load.json")
    names=["Rear","Front"]
    centers=[data["Wheel_Hub_"+w+"_Inner_Race_Left"]["mid_mm"][1]-72. for w in names]
    if not np.allclose(centers,a["bearing_selection"]["center_y_mm"],atol=.001):raise ValueError(("bearing geometry",centers))
    for key,left in zip(("Standard","OffRoad"),(standard,wide)):
        right=data["Wheel_"+key+"_Tread_Right"]
        if not np.allclose(np.array(left["bound"])[[1,4]],-np.array(right["bound"])[[4,1]],atol=.005):raise ValueError("mirrored tread")
        if abs(left["mid_mm"][1]+right["mid_mm"][1])>.005:raise ValueError("mirror mass")
    edge=wide["bound"][4]-72.
    result={}
    for key,m in [("nominal",1.8),("standard",reduce_parts("standard")["total_kg"]),("offroad",reduce_parts("offroad")["total_kg"])]:
        result[key]={
           "short":radial_screen(m,.65,55.,29.,.99,6.22),
           "shared":radial_screen(m,.65,55.,29.),
           "one_side":radial_screen(m,1.,55.,29.),
           "recovery":radial_screen(m,1.,90.,29.),
           "limited":radial_screen(m,.60,65.,29.),
           "recentered":radial_screen(m,.54,72.,edge if key=="offroad" else standard["bound"][4]-72.),
           "deep_recovery":radial_screen(m,1.,95.,29.),
           "outer_edge":radial_screen(m,.65,55.,edge if key=="offroad" else standard["bound"][4]-72.)}
    sanity=[result["nominal"][k]["overload"] for k in ("short","shared","one_side","recovery")]
    if sanity!=["sat","unsat","sat","unsat"]:raise AssertionError(sanity)
    return dict(catalog=a["bearing_selection"],center_measured_mm=centers,cases=result,
        scope="Triangular vertical reaction with zero residual unloading speed, level ground, pure radial on one plane, no gyroscopic or axial impulses. sat identifies an overload witness, unsat excludes that overload only over the entered bounds.")
def rotated(t,omega,dot,x,z):
    p=np.array([np.cos(t)*x-np.sin(t)*z,np.sin(t)*x+np.cos(t)*z])
    return np.vstack([-p[1],p[0]])*dot-p*(omega**2)
def mounting(q,v,a):
    arm,lower=(np.sum(q[2:j],axis=0) for j in (4,5))
    spin=np.cumsum(v[2:5],axis=0)
    change=np.cumsum(a[2:5],axis=0)
    knee=a[:2]+rotated(lower,spin[2],change[2],0.,.075)
    base=knee+rotated(arm,spin[1],change[1],.070,0.)
    return base,knee,spin,change
def cables(q,v,a,parts):
    base,knee,spin,change=mounting(q,v,a)
    out={}
    for hand in MIRROR:
        loads={}
        for group,stem,reference,support,j in [
            ("pass","Knee_Pass_",np.zeros(2),base,1),
            ("tail","Shin_Tail_",rot(H)@np.array([-70.,0.]),knee,2),
            ("lead","Shin_Harness_",rot(H)@np.array([-70.,0.]),knee,2)]:
            run={k:r for k,r in parts.items() if k.startswith(stem) and k.endswith("_"+hand) and "Clamp" not in k}
            if not run:raise ValueError(group)
            outer=np.array([r["bound"] for r in run.values()])[:,[0,2,3,5]].reshape(-1,2,2)
            radius=float(np.linalg.norm(np.max(abs(outer-reference),axis=(0,1))))*.001
            mass=sum(r["g"] for r in run.values())*.001
            acc=np.linalg.norm(support+np.array([[0.],[G]]),axis=0)+radius*np.hypot(change[j],spin[j]**2)
            loads[group]=dict(parts=len(run),grams=mass*1000.,max_radius_mm=radius*1000.,inertia_N=mass*acc.max())
        out[hand]=loads
    return out
def linked(q):
    max_link=0.
    for j in np.linspace(0,q.shape[1]-1,47).astype(int):
        h,k,w=q[3,j],q[4,j],q[5,j]-q[2,j]
        s=closure(k)
        assert 0.<=s.compression<=THROW and s.spring_length>SPRING_WIRE*(SPRING_TOTAL+1)
        for hand,frame in frames(h,k,w).items():
            cp=punched_centers(frame,hand)
            for i,u in [("crank","connector"),("output","output_seat"),("anchor","socket"),("tip","lug"),("hinge","knuckle")]:
                max_link=max(max_link,float(np.linalg.norm(cp[i]-cp[u])))
    return max_link
def wire_pose(b):
    data=get(WORK/"flex02"/"roll_audit.json")
    legs=get(TAPE/"swing.json")["flex"]
    if data["issues"] or data["contacts"]:raise ValueError("flex interference")
    controls=np.linspace(b.min(),b.max(),39)
    z=[flex_position(float(k),801) for k in controls]
    return dict(radius_mm=min(p["radius"] for p in z),self_gap_mm=min(p["self_gap_lower_bound"] for p in z),
        length_err_mm=max(abs(p["length"]-LENGTH) for p in z),envelope=legs,termination_mm=data["termination_mm"],shaft_mm=data["closest_shaft_part_mm"])
def sample(tag):
    stream,stat=tseries(tag)
    t,q,v,a=[stream[k] for k in ("t","q","v","a")]
    tire=stat.get("tire","standard")
    m=stat.get("mass",stat.get("mass_kg"))
    base=get(TAPE/"pieces.json")
    air=stream["air"] if "air" in stream else np.zeros(len(t),dtype=bool)
    band=reach(q,tire)
    wire={k:float(j[:,0].min()) for k,j in band.items() if k.startswith("wire")}
    d=heights(band)
    path=q.copy()
    changes=close_to_ground(path,tire,air)
    post=heights(reach(path,tire))
    rigid=linked(q)
    if rigid>1.e-5 or abs(post.min(0)[~air]).max()>1.e-4 or min(wire.values())<=0:raise ValueError((tag,rigid,wire))
    parts=base["parts"]
    flex=wire_pose(q[4])
    result=dict(name=tag,source=stat["source"],mass=m,samples=len(t),tire=tire,duration_s=t[-1],dof_min=np.min(q,1),dof_max=np.max(q,1),
        joint_closure_mm=rigid,minimum_mm=d.min(1),tread_adjustment_mm=abs(changes).max()*1000,ground_after_mm=post.min(),wire_low_mm=wire,
        leads_and_jacket=cables(q,v,a,parts),flex=flex)
    if "wrench" not in stream:
        result.update(scope=stat["scope"],support=stat.get("seat"),events=stat["events"],rates=stat["joint_speed"],acceleration=stat["filtered_peak_acceleration"])
        return result
    if d[:3].min()<=0:raise ValueError("shell")
    current=stat.get("electrical",stat.get("current"))
    W=stream["wrench"]
    Fx,Fz=W[:2]
    idx=Fz.argmax()
    shaft=np.hypot(Fx,Fz)
    wire_power=np.max(stream["flex"],axis=0)
    h=hardware("coil01")
    V=stream["margin"]
    tau=stream["tau"]
    theta=stream["rate"]
    alpha=stream["accel"]
    spring=stream["spring"][1]
    pull=np.array([1./closure(k).crank_mm for k in q[4]])*1000.*abs(tau[1])
    timing=1000.*abs(tau[0])/DRIVE.large
    bend=stream["cog"]
    voltage=float(current["bus_V"])
    foil=get(WORK/"flex02"/"roll_audit.json")["section"]
    foil_capacity=foil["loop_length_m"]*foil["cross_section_mm2"]*8.96*.385
    heating=np.trapezoid(wire_power,t)
    r0=h["foil"]*(1.+.00393*30.)
    dt=(1.+.00393*30.)*math.expm1(.00393*heating/(foil_capacity*(1.+.00393*30.)))/.00393
    motor_dt=np.trapezoid(stream["rise"],t,axis=1)
    angles=np.array([closure(k).spring_torque for k in q[4]])
    if abs(angles-spring).max()>1.e-6:raise ValueError("spring preload")
    if (np.max(abs(theta),1)>VEL).any() or (np.max(abs(tau),1)>THR).any():raise ValueError("axis")
    phi=stream['I']
    result.update(reaction=dict(peak_t=t[idx],vertical_N=Fz[idx],fore_aft_N=Fx[idx],radial_peak_N=shaft.max(),share_50_N=Fz[idx]*.50,share_65_N=Fz[idx]*.65,
            min_normal_N=Fz[~air].min(),friction=float((abs(Fx)/np.maximum(Fz,1.))[~air].max()),slip_m_s=abs(stream["contact_v"][0,~air]).max(),
            pitch_residual_Nm=max(abs(W[2])),min_moment_Nm=float(np.min(THR-np.max(abs(tau),1)))),
        motor=dict(order=MOTOR_NAMES,torque_Nm=np.max(abs(tau),1),angular_speed_rad_s=np.max(abs(theta),1),alpha_rad_s2=np.max(abs(alpha),1),
            torque_reserve_Nm=THR-np.max(abs(tau),1),speed_reserve_rad_s=VEL-np.max(abs(theta),1),tie_rod_N=max(pull),spring_N=max(closure(k).force for k in q[4]),
            belt_delta_N=max(timing),hip_delta_N_m=max(abs(tau[0])),pinion_rad_s=max(abs(theta[0]))*DRIVE.ratio),
        energy=dict(peak_A=phi.max(),min_A=phi.min(),min_bus_V=voltage,inverter_margin_V=np.min(V,axis=1),winding_K=motor_dt,pack_i2t_A2s=np.trapezoid(phi**2,t),above_15A_ms=1000.*np.trapezoid((phi>15.).astype(float),t),
            faults=current["faults"],copper_strip_peak_A=math.sqrt(wire_power.max()/r0),strip_adiabatic_delta_K=dt,strip_loss_J=heating),
        flight=stat.get("time_s"),max_wheel_bottom_mm=max(post[3]),cg_excursion_mm=np.ptp(bend[1])*1000,
        scope="Inverse dynamics in the sagittal plane. Reaction equally divided, plus a separate 65 percent redistribution scenario. Wire tension entry bounds only rigid bundle inertia, not bending, snag or peel. Adiabatic copper-only, no repeated duty claim.")
    if np.any(air):
        i=np.flatnonzero(air)
        frame=int(i[-1])
        j=frame+np.argmin(bend[1,frame:])
        result["flight"].update(com_gain_m=stat["motion"]["com_gain_m"],touch_speed_m_s=stream["cg_v"][1,frame],
            effective_drop_mm=stream["cg_v"][1,frame]**2*500./G,compression_after_impact_mm=(bend[1,frame]-bend[1,j])*1000.,land_to_low_ms=(t[j]-t[frame])*1000.,
            ballistic_max_error_mm=stat["motion"]["air_trajectory_error_m"]*1000,
            peak_air_force_N=max(shaft[i]),peak_air_moment=max(abs(W[2,i])))
    return result
def report(tags):
    loads=geometry()
    print("radial",[(k,[(j,round(v["static_factor"],3)) for j,v in r.items()]) for k,r in loads["cases"].items()],flush=True)
    attempts={}
    for tag in tags:
        if not tag.endswith("_trace"):continue
        a,m=tseries(tag)
        knee=a["q"][4]
        lo,hi=KNEE_LIMITS
        outside=(knee<lo-1.e-7)|(knee>hi+1.e-7)
        if np.any(outside):
            attempts[tag]=dict(code="knee_travel",measured=[knee.min(),knee.max()],allowed=KNEE_LIMITS,samples=int(outside.sum()),first_time_s=a["t"][np.flatnonzero(outside)[0]],peak_A=float(max(a["I"])))
    cases={}
    for tag in tags:
        if tag in attempts:
            print(tag,"rejected",attempts[tag],flush=True)
            continue
        r=sample(tag)
        cases[tag]=r
        print(tag,"min",np.round(r["minimum_mm"],3),"rod",round(r.get("motor",{}).get("tie_rod_N",0.),1),"I",r.get("energy",{}).get("peak_A"),"strain",round(r["flex"]["radius_mm"],2),"fault",r.get("energy",{}).get("faults"),flush=True)
    dump(TAPE/"motion_audit.json",dict(sha256=sha(TAPE/"pieces.json"),scenarios=loads,run=cases,excluded=attempts,upper_lateral_limit=get(TAPE/"swing.json")["sweep"]["minimum_mm"]))
if __name__=="__main__":report(sys.argv[1:] or "contact03u contact03b contact03c rollin02 sprint02 sprint19 follow07 sprint51 take20_trace take21_trace eco05_trace".split())
