import sys
import json
import hashlib
import math
from pathlib import Path
import numpy as np
from z3 import SolverFor, Real, RealVal, sat

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
import kinematics as K
from belt_motion import RollingBelt
from rig_motion import race_ratio
from drive_camera import frame_at,DURATION
WORK=ROOT/"deliveries/video1_frames/engineering"


def proof():
    q=RealVal
    c,dist,stroke,crank=map(Real,["cos_rel","dist","stroke","upper_lever"])
    px,pz=(q(str(v)) for v in K.SPRING_PIVOT)
    r,a,L=q(str(K.CRANK_R)),q(str(K.ARM_R)),q(str(K.L1))
    theta=max(abs(k+K.ARM_TRIM) for k in K.KNEE_LIMITS)
    offset=K.LOWER_TRIM-math.pi/2-math.atan2(K.SPRING_PIVOT[1],K.L1+K.SPRING_PIVOT[0])
    phi=max(abs(k+offset) for k in K.KNEE_LIMITS)
    assert theta<math.pi/2 and phi<math.pi
    cmin=q(math.floor(math.cos(phi)*10000)/10000)
    lever=q(math.floor(math.cos(theta)*10000)/10000)
    limits=[crank>=r*lever,crank<=r]
    rod=q(str(K.PIN_SPAN))-stroke
    commands=[dist>0,dist*dist==(L+px)**2+pz**2,c>=cmin,c<=1,rod>0,
              rod*rod==dist*dist+a*a-2*dist*a*c]
    slack=rod-q(str(K.SEAT))-q(str(K.PISTON_OFFSET))-q(str(K.SPRING_WIRE))*(K.SPRING_TOTAL+1)
    def counterexample(domain,test):
        solver=SolverFor("QF_NRA")
        solver.set(timeout=9000)
        solver.add(*domain,test)
        result=solver.check()
        return str(result),str(solver.model()) if result==sat else ""
    checks={
        "upper_arm_below_9.5mm":counterexample(limits,crank<q("9.5")),
        "spring_sign_constant_negative":counterexample(commands,c==1),
        "spring_margin_under_9mm":counterexample(commands,slack<q("9")),
        "extension_reserve_below_0.75mm":counterexample(commands,stroke<q(".75")),
        "compression_reserve_below_1.2mm":counterexample(commands,stroke>q(str(K.THROW))-q("1.2")),
        "old_stop_negative":counterexample(commands,stroke>q("5.6")),
        "thicker_wire_negative":counterexample(commands,slack<(q("1.55")-q(str(K.SPRING_WIRE)))*(K.SPRING_TOTAL+1)),
        "upper_arm_under_10mm_negative":counterexample(limits,crank<10)}
    for label,(value,_) in checks.items():
        if value!=("sat" if label.endswith("negative") else "unsat"):
            raise ValueError((label,value))
    return dict(knee_rad=K.KNEE_LIMITS,min_cos_relative=str(cmin),min_cos_upper=str(lever),throw_mm=K.THROW,
                scope="Planar rigid axles, equal upper arms, lower spring fixed to thigh. No load rating implied.",counterexamples=checks)


def count_slots(v,center,r,phase,n):
    x,z=(v[:,[0,2]].astype(float)-center).T
    d=np.hypot(x,z)
    mask=(d>r-.985)&(d<r-.952)
    phi=np.arctan2(z[mask],x[mask])-phase
    offset=(phi*r)%K.PITCH
    if not len(phi):
        raise ValueError("No valleys in native pulley")
    slots=np.rint(phi*r/K.PITCH).astype(int)%n
    residual=np.minimum(offset,K.PITCH-offset)
    count=len(set(slots))
    err=float(max(float(np.min(residual[slots==i])) for i in range(n) if np.any(slots==i)))
    if count!=n or err>.085:
        raise ValueError(("Teeth",count,n,err,d.min(),d.max()))
    return {"groups":count,"max_nearest_valley_mm":err,"min_root_mm":float(np.min(d[mask]))}


def order(arcs,shift,teeth):
    err=np.diff(np.r_[arcs,arcs[0]+K.DRIVE.loop])-K.PITCH
    if len(arcs)!=teeth or max(abs(err))>.012:
        return False
    residual=[abs(r) for arc in arcs if (r:=K.DRIVE.mesh_error(arc+shift,K.STAND_HIP)) is not None]
    return bool(residual) and max(residual)<.012


def drive_proof(root):
    d=K.DRIVE
    info=json.loads((root/"assembly.json").read_text("utf8"))
    pins=json.loads((root/"pins.json").read_text("utf8"))
    sha=hashlib.sha256((root/"assembly.FCStd").read_bytes()).hexdigest()
    if not sha==pins["sha256"]==info["sha256"]:
        raise ValueError("Reopen current CAD before proving")
    bank=np.load(root/"assembly.npz")
    rows={i["id"]:i["prefix"] for i in info["parts"]}
    report=dict(sha256=sha,linkage=proof(),sides={})
    print(report["linkage"],flush=True)
    for side,measure in pins["sides"].items():
        shaft=measure["bores"]["Hip_Drive_Shaft"]
        axis=(shaft["x"],shaft["z"])
        center=math.hypot(*axis)
        def field(name,attr="v"):
            return bank[rows["Hip_"+name+"_"+side]+attr]
        large=count_slots(field("Driven_Pulley"),(0.,0.),d.large,d.entry-K.STAND_HIP,d.N)
        small=count_slots(field("Pinion"),axis,d.small,d.pinion_phase,d.n)
        sections=field("Timing_Belt_Teeth","b")
        vertices=field("Timing_Belt_Teeth")
        rubber=field("Timing_Belt")
        belt=RollingBelt(vertices,sections)
        s=(np.minimum.reduceat(belt.arc,sections[:-1])+np.maximum.reduceat(belt.arc,sections[:-1]))*.5
        looperr=abs(K.pitch_perimeter(center,d.large,d.small)-d.loop)
        if looperr>1.e-5 or not order(s,0,d.teeth):
            raise ValueError(("Open loop",looperr,max(abs(s-np.arange(d.teeth)*K.PITCH))))
        tests={"missing_tooth":order(np.delete(s,11),0,d.teeth),
               "half_pitch":order(s,.5*K.PITCH,d.teeth)}
        for travel in [-.05,K.THROW+.03]:
            try:
                K.closure(K.STAND_KNEE,travel)
            except ValueError as error:
                tests["outside_"+str(travel)]="Independent travel overconstrains the knee" not in str(error)
            else:
                tests["outside_"+str(travel)]=True
        if any(tests.values()):
            raise ValueError(("Accepted invalid input",tests))
        compare=[]
        for h in np.linspace(K.STAND_HIP,K.STAND_HIP+d.loop/d.large,211):
            e=[abs(r) for p in s if (r:=d.mesh_error(p+d.travel(h),h)) is not None]
            compare.append([len(e),max(e)])
        round_trip=float(np.max(np.abs(belt.bent(d.loop)-vertices)))
        length={str(dx):K.pitch_perimeter(math.hypot(axis[0]+dx,axis[1]),d.large,d.small)-d.loop for dx in (-.6,0.,.6)}
        if round_trip>1.e-4 or max(r[1] for r in compare)>.012:
            raise RuntimeError(("Belt rephasing",round_trip,max(compare)))
        report["sides"][side]=dict(center_mm=center,driver=small,driven=large,ratio=d.ratio,teeth=len(s),
            loop_error_mm=looperr,neutral_belt_width_mm=float(np.ptp(rubber[:,1])),
            actual_tooth_span_mm=float(np.ptp(vertices[:,1])),small_wrap_deg=math.degrees(d.short_arc/d.small),
            small_engagement_pitches=d.short_arc/K.PITCH,large_engagement_pitches=d.big_arc/K.PITCH,
            pitch_change_for_slot_dx_mm=length,phase_residual_max_mm=max(q[1] for q in compare),
            minimum_stations_on_arcs=min(q[0] for q in compare),mesh_return_error_mm=round_trip,negative_accepted=tests)
        print(side,report["sides"][side],flush=True)
    n=np.arange(0,DURATION,1/120.)
    samples=[frame_at(t) for t in n]
    motions={k:np.asarray([getattr(f.state,k) for f in samples]) for k in ("knee","theta","force","spring_torque","crank_mm","compression")}
    motions["hip"]=np.array([f.hip for f in samples])
    motions["pinion"]=d.ratio*motions["hip"]
    rates={"pinion":race_ratio(.60,3.5),"hip":race_ratio(1.9845,23.),"theta":race_ratio(1.1905,6.),"knee":race_ratio(1.1905,6.,False)}
    report["film"]={"scope":"Presentation time. Not a jump performance measurement.","cage_to_ring":rates}
    for name,x in motions.items():
        row={"min":float(x.min()),"max":float(x.max())}
        if name in rates:
            rate=np.gradient(x,n)
            accel=np.gradient(rate,n)
            row.update(rad_s_peak=float(abs(rate).max()),rad_s2_peak=float(abs(accel).max()),
                cage_rad_s_peak=float(rates[name]*abs(rate).max()))
        report["film"][name]=row
    report["unknown"]=["Production output tooth count and belt width","Actual spring and belt preload","Bearing ratings and rated drive output"]
    (root/"transmission.json").write_text(json.dumps(report,indent=1),encoding="utf8")
    print(report["film"],flush=True)


if __name__=="__main__":
    drive_proof(WORK/sys.argv[1])
