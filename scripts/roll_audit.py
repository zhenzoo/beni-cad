from pathlib import Path
import sys
import math
import hashlib
import json
from itertools import combinations
import numpy as np
from drive_fit import WORK,read
from cable_travel import obstacles,guides,SIGNALS
from rig_motion import cast,xyz,motion_frames
from kinematics import L1,STAND_HIP,STAND_KNEE
from roll_path import section_at,solve,RI,RO,BASE,THICKNESS,WIDTH,HIGH,LOW,LENGTH,COPPER,TRACKS,HEAD,TAIL,ENTRIES,TAPS
from scipy.spatial import cKDTree
from scipy.integrate import simpson
from pin_routing import validate
import igl


def make_leads(bundle):
    base={}
    for key in ["Knee_Pass_","Shin_Tail_"]:
        row=[]
        for n in SIGNALS:
            p=bundle[key+n]["detail"]
            pts,span=guides(p["guide"],2.15,step=.128)
            if abs(p["length_mm"]-span)>.003:raise ValueError((key,n,span))
            if key.startswith("Knee"):pts=pts[pts[:,0]<-28]
            row.append((n,pts,p["insulation_od_mm"]*.5))
        base[key]=row
    return base


def term_clearance(points,k,reinforcement=.157):
    a=BASE+k+np.linspace(0,TAIL/RI,71)
    h=np.c_[np.full(53,RO),np.linspace(-HEAD,0.,53)]
    foot=np.c_[RI*np.cos(a),RI*np.sin(a)]
    n=len(points)//7
    return [float(cKDTree(points[n:]).query(h)[0].min()-THICKNESS-reinforcement),
            float(cKDTree(points[:-n]).query(foot)[0].min()-THICKNESS)]


def check_angles(job,step=1):
    items=obstacles(job)
    bundle={p["id"].removesuffix("_Left"):p for p in json.loads((WORK/job/"assembly.json").read_text("utf8"))["parts"] if not p["id"].endswith("_Right")}
    leads=make_leads(bundle)
    held={}
    for p,v,i,_ in read(job):
        key=p["id"].removesuffix("_Left")
        if p["id"].endswith("_Right") or not key.startswith(("Knee_Terminal_","Knee_Pass_","Shin_Tail_")):continue
        if key.startswith("Knee_Terminal_") and key.endswith(("_Support","_Bond","_Pad")):
            tree=igl.AABB()
            v=np.ascontiguousarray(v,dtype=np.float64)
            i=np.ascontiguousarray(i,dtype=np.int64)
            tree.init(v,i)
            held[key]=(p['motion'],tree,v,i,v.min(0),v.max(0))
    angles=[]
    gaps={}
    contacts={}
    span_error=0.
    for deg in list(range(-45,66,step))+[math.degrees(STAND_KNEE)]:
        k=math.radians(deg)
        f=motion_frames(STAND_HIP,k)
        tr=np.linalg.inv(f["thigh"])@f["shin"]
        pose=solve(k,901)
        rail=pose["xz"]
        terminal=term_clearance(rail,k)
        u=np.linspace(0.,1.,907)
        _,_,curvature,speed=section_at(u,k)
        actual=simpson(speed,x=u)*(BASE+k)
        span_error=max(span_error,abs(actual-LENGTH))
        ends=np.array([[RO-L1,LOW,0.],xyz(tr,[RI*math.cos(BASE),LOW-24.,RI*math.sin(BASE)])])
        neutral=rail[[0,-1]]-np.array([L1,0])
        closure=float(np.linalg.norm(ends[:,[0,2]]-neutral,axis=1).max())
        if closure>1.e-6:raise ValueError("terminal alignment")
        stations=np.linspace(LOW,HIGH,17)
        n=len(rail)
        material=np.column_stack([np.tile(rail[:,0]-L1,len(stations)),np.repeat(stations,n),np.tile(rail[:,1],len(stations))])
        h=float(np.max(np.linalg.norm(np.diff(rail,axis=0),axis=1)))
        sweep=math.hypot(h,(HIGH-LOW)/16)*.5
        tests=[("spool","thigh",material,THICKNESS/2)]
        for name,parts in leads.items():
            tag="thigh" if name.startswith("Knee") else "shin"
            for signal,v,r in parts:tests.append((name+signal,tag,v,r))
        for source,tag,ps,r in tests:
            coil=source=="spool"
            records=items if coil else {**items,**held}
            trans={}
            obstacle_groups=("Knee_Hinge","Knee_Control","Knee_Rocker","Knee_Coil","Knee_Slider","Knee_Guide","Knee_Spring","Knee_Drive_Link","Knee_Terminal","Thigh_","Shin_Metal","Knee_Small_End","Knee_Bearing","Knee_Inner","Knee_Recessed")
            for key,(tag2,tree,v,i,lo,hi) in records.items():
                if not key.startswith(obstacle_groups):continue
                if not coil and deg!=-45 and tag2==tag:continue
                if source.startswith("Knee_Pass") and key.startswith("Knee_Terminal_A"):continue
                if source.startswith("Shin_Tail") and key.startswith("Knee_Terminal_B"):continue
                if tag2 not in trans:
                    q=ps if tag==tag2 else cast(np.linalg.inv(f[tag2])@f[tag],ps)
                    trans[tag2]=(q,q.min(0),q.max(0))
                q,m1,m2=trans[tag2]
                if np.any((m1>hi+r+.66)|(m2<lo-r-.66)):continue
                mask=np.ones(len(q),bool)
                for ix in range(3):
                    mask&=(q[:,ix]>lo[ix]-r-.66)&(q[:,ix]<hi[ix]+r+.66)
                if coil and key.startswith(("Knee_Terminal_A","Knee_Terminal_B")):
                    end=0 if key.startswith("Knee_Terminal_A") else n-1
                    if closure>1.e-6:raise ValueError("Detached end")
                    mask[end::n]=False
                if not mask.any():continue
                d=tree.squared_distance(v,i,q[mask])[0]
                j=d.argmin()
                gap=math.sqrt(d[j])-r
                label=source+" / "+key
                rec=dict(deg=round(deg,3),gap_mm=round(gap,5),position=np.round(ps[mask][j],3).tolist())
                if label not in gaps or gap<gaps[label]["gap_mm"]:gaps[label]=rec
                if gap<0:contacts[label]=rec
        angles.append(dict(deg=round(deg,4),roll_length=actual,min_radius=pose["radius"],pitch_clear=pose["self_gap_lower_bound"],
            fixed_gap=terminal[0],rotating_gap=terminal[1],end_error=closure,spatial_sampling_radius=sweep))
        if deg%20==0:print("swept",deg,len(contacts),flush=True)
    return dict(samples=angles,clearances=gaps,contacts=contacts,maximum_length_error=span_error)


def copper():
    length=(LENGTH+HEAD+TAIL)/1000
    area=dict(TRACKS)["VM"]*COPPER
    rho=1.7241e-8
    mass_kg=8960.*length*area*1.e-6
    resistance=rho*length/(area*1.e-6)
    def draw(i,t):
        coeff=rho*length*i*i/(area*1.e-6*mass_kg*385.)
        rise=math.expm1(coeff*t*.00393)/.00393
        return dict(current_A=i,duration_s=t,loop_drop_at_20C_V=round(2*i*resistance,5),
            pair_loss_at_20C_W=round(2*i*i*resistance,5),copper_only_adiabatic_rise_K=round(rise,3))
    return dict(material="annealed copper assumption",loop_length_m=length*2,cross_section_mm2=area,
        resistance_roundtrip_20C=2*resistance,cases=[draw(1,1),draw(3,1),draw(5,.25),draw(8,.125),draw(8,1)],
        exclusions="DC bus scenarios. Excludes contact and cable losses, cooling and measured duty cycle.")


def main(job):
    path=WORK/job
    doc=json.loads((path/"assembly.json").read_text("utf8"))
    assert doc["sha256"]==hashlib.sha256((path/"assembly.FCStd").read_bytes()).hexdigest()
    errors,edges=validate(doc)
    report=check_angles(job)
    report["mated_sections"]="The first and final coil sections coincide with the fixed and rotating pads and are checked for closure. The clearance query excludes those two zero-gap cross sections only at their own terminals."
    theta=report["samples"]
    radius=min(x["min_radius"] for x in theta)-THICKNESS*.5
    pitch=min(x["pitch_clear"] for x in theta)
    terminal=min(min(x["fixed_gap"],x["rotating_gap"]) for x in theta)
    clearance=min(x["gap_mm"] for key,x in report["clearances"].items() if key.startswith("spool"))
    report.update(sha256=doc["sha256"],issues=errors,section=copper(),min_bend_mm=radius,bend_ratio=radius/THICKNESS,
                  closest_shaft_part_mm=clearance,pitch_mm=pitch,termination_mm=terminal,
                  sampling_assumptions="Discrete one-degree poses and nominal centerlines. The kinematically possible coil is not a fatigue simulation or a physical endurance test.")
    bad_k=math.radians(-45.)
    bad_points=solve(bad_k,901)["xz"]
    bad_head=term_clearance(bad_points,bad_k,.92)
    assert bad_head[0]!=term_clearance(bad_points,bad_k)[0]
    proof_angle=math.radians(65.)
    trial=90.
    report["counterexamples"]=dict(double_thickness_ratio=(radius-THICKNESS*.5)/(THICKNESS*2),oversize_support_clearance_mm=bad_head[0],
        shortage_even_at_minimum_radius_mm=(BASE+proof_angle)*RI-trial)
    assert report["counterexamples"]["double_thickness_ratio"]<150 and bad_head[0]<0 and trial<(BASE+proof_angle)*RI
    (path/"roll_audit.json").write_text(json.dumps(report,indent=1,ensure_ascii=False),"utf8")
    print(len(theta),radius,pitch,terminal,clearance,report["maximum_length_error"],errors,report["contacts"])
    if radius/THICKNESS<=150 or min(terminal,pitch,clearance)<=0 or report["contacts"] or errors:raise SystemExit(2)


if __name__=="__main__":
    main(sys.argv[1])
