from drive_fit import read,WORK
from rig_motion import motion_frames,xyz
from kinematics import STAND_HIP,STAND_KNEE,L2
import argparse
import math
import json
import hashlib
import z3
import numpy as np
import trimesh

C0=710.
S0=1.5
GRAVITY=9.80665
MASS=1.80
DROP=.25
SOURCE="https://www.nsk.com/engineering/688avv-esm-md.html"
GUIDE="https://www.nsk.com/content/dam/nsk/common/catalogs/ctrgPdf/bearings/e125g.pdf#page=10"


def solve_support(inside,outside,transfer,stroke_mm=55.,edge_mm=0.,drop=DROP):
    w,share,s,h=z3.Reals("axial_mm share stroke_mm fall_m")
    sol=z3.Solver()
    sol.add(w>=24.6-edge_mm,w<=27.+edge_mm,s>=stroke_mm,s<=105.,share>=0.,share<=transfer,h>=0.,h<=drop)
    sol.add(S0*2*MASS*GRAVITY*share*(s+1000*h)*(w-inside)>C0*s*(outside-inside))
    status=sol.check()
    if status==z3.unknown:
        raise RuntimeError(sol.reason_unknown())
    return {"status":str(status),"upper_wheel_share":transfer,"min_stroke_mm":stroke_mm,"lateral_offset_mm":edge_mm,
            "example":str(sol.model()) if status==z3.sat else None}


def load_case(inside,outside,contact,share,stroke_mm=55.):
    f=2*MASS*GRAVITY*(1.+1000*DROP/stroke_mm)*share
    front=f*(contact-inside)/(outside-inside)
    rear=f-front
    root=-4.01
    I=math.pi*(8.**4-3.82**4)/64.
    E=2.e5
    L=outside-root
    deflection=sum(p*(x-root)**2*(3*L-(x-root)) for x,p in [(inside,rear),(outside,front)])/(6*E*I)
    slope=sum(p*(x-root)**2 for x,p in [(inside,rear),(outside,front)])/(2.*E*I)
    stress=4*f*(contact-root)/I
    seat_shear=4*f/(math.pi*3*2.2**2)
    screw_couple=f*(contact-11.1)*2./(3*10.31)
    lower_pin=4*f/(math.pi*8**2)
    return {"wheel_fraction":share,"stroke_mm":stroke_mm,"contact_y_mm":contact,"peak_vertical_N":f,
        "bearing_N":[rear,front],"front_static_factor":C0/front,"beam_sigma_MPa":stress,"hub_tip_deflection_mm":deflection,
        "journal_slope_rad":slope,"M2p2_nominal_shear_MPa":seat_shear,"max_fastener_couple_N":screw_couple,
        "knee_8mm_single_shear_MPa":lower_pin,"assumed_linear_vertical_force":True}


def inertia(meta,meshes,choice):
    total=0.
    wheel_I=0.
    rotating=0.
    off=choice=="Wheel_OffRoad_"
    radius=.050 if off else .040
    cap=72. if off else None
    for key,(v,i) in meshes.items():
        if not (key.startswith(choice) or key.startswith(("Wheel_Index","Wheel_Quick","Wheel_Drive_Screws")) or meta[key]["motion"]=="hub"):
            continue
        q=trimesh.Trimesh(vertices=v,faces=i,process=False)
        if meta[key]["motion"]=="hub":
            q.apply_translation((0,0,L2))
        if not q.is_volume or not q.is_watertight:
            raise ValueError((key,"volume"))
        props=q.mass_properties
        mass=meta[key]["volume_mm3"]*meta[key]["density_g_cm3"]*.001
        com=props.center_mass
        r2=props.inertia[1,1]/props.mass+com[0]**2+com[2]**2
        if key.startswith(choice):
            total+=mass
            wheel_I+=mass*r2*1.e-9
        else:
            rotating+=mass*r2*1.e-9
    band=[wheel_I+rotating]
    if cap:
        band.extend([wheel_I*cap/total+rotating,wheel_I+rotating+max(0.,cap-total)*.001*radius**2])
    a=4.
    return {"derived_mass_g":total,"catalog_g":cap,"wheel_kgm2":wheel_I,"rotor_kgm2":rotating,
            "inertia_cases_kgm2":band,"tread_m_s":8.,"rolling_rpm_at_8":8.*60/(math.tau*radius),
            "sample_acceleration_mps2":a,"inertia_torque_Nm":[v*a/radius for v in band],
            "shaft_torque_Nm_split_50":[(v/radius+MASS*radius/2)*a for v in band]}


def main(job):
    p=WORK/job
    package=json.loads((p/"assembly.json").read_text("utf8"))
    if hashlib.sha256((p/"assembly.FCStd").read_bytes()).hexdigest()!=package["sha256"]:
        raise ValueError("CAD mismatch")
    meta={}
    meshes={}
    for row,v,i,_ in read(job):
        k=row["id"]
        if k.endswith("_Left") and k.startswith(("Shin_","Wheel_")):
            meshes[k]=v,i
            meta[k]=row
    def hub(leaf):
        return "Wheel_Hub_"+leaf+"_Left"
    def meas(leaf):
        return meta[hub(leaf)]["detail"]
    def coords(leaf):
        return meshes[hub(leaf)][0]
    def radius(leaf):
        points=coords(leaf)
        return np.hypot(points[:,0],points[:,2]+L2)
    inner,outer=[meas(k+"_Outer_Race")["center"][1] for k in ["Rear","Front"]]
    results={}
    for k in ["Rear","Front"]:
        for ring in ("Inner_Race","Outer_Race","Balls","Cage"):
            name=k+"_"+ring
            line=coords(name)
            if abs((line[:,1].min()+line[:,1].max())*.5-meas(name)["center"][1])>.003:
                raise ValueError(name)
    def lose_sync(outer_key):
        fr=motion_frames(STAND_HIP,STAND_KNEE,spin=.73)
        a=xyz(fr["shin"],(8.,.99,-L2))
        b=xyz(fr[outer_key],(8.,.99,-L2))
        c=xyz(fr["wheel"],(8.,.99-8.,0.))
        return max(np.linalg.norm(b-c),abs(np.linalg.norm(a-b)-16.*math.sin(.365)))
    def groove(name,offset=0.):
        y=coords(name)[:,1]+offset
        a,b=meas(name)["groove_y"]
        return max(a-float(y.min()),float(y.max())-b)
    def lever(d):
        k="Wheel_OffRoad_Tread_Left"
        a=meshes[k][0]
        return float(a[:,1].min())-d-(37.77-32.)
    gap=float(radius("Rotor_Magnets").min()-radius("Stator_Core").max())
    results["fit_mm"]={"shaft_clip":-groove("Shaft_Clip"),"cup_clip":-groove("Cup_Clip"),"radial_gap":gap,
            "thigh_lateral_clearance":lever(0.)}
    for role in ["Front","Rear"]:
        if meta[hub(role+"_Inner_Race")]["motion"]!="shin" or meta[hub(role+"_Outer_Race")]["motion"]!="hub":
            raise ValueError("Bearing assignment")
    results["rotor_mismatch_mm"]=float(lose_sync(meta[hub("Rotor_Cup")]["motion"]))
    negatives={"both_races_pinned_mm":float(lose_sync("shin")),"popped_clip_mm":groove("Shaft_Clip",.33),
        "offset_tire_mm":-lever(1.25)}
    results["negative_controls"]=negatives
    results["bearing_selection"]={"source":SOURCE,"static_guideline":GUIDE,"static_limit_N":C0,"shock_factor":S0,"center_y_mm":[inner,outer]}
    results["conditions"]={"g_mps2":GRAVITY,"body_kg":MASS,"COM_drop_scenario_m":DROP,"peak_model":"triangular force vs displacement",
        "limits":"Quasistatic bending, nominal bearing reaction and direct shear only. D-flat notch, load spectrum, fatigue, fit, actual COM travel and material tests unknown."}
    results["stress_cases"]={k:load_case(*a) for k,a in [
        ("short_span",(.99,6.22,27.,1.)),("single",(inner,outer,27.,1.)),("shared",(inner,outer,27.,.65)),
        ("equal",(inner,outer,27.,.5)),("single_deep",(inner,outer,27.,1.,90.))]}
    results["proofs"]=[solve_support(.99,6.22,1.),solve_support(inner,outer,1.),
        solve_support(inner,outer,.65,55.,2.),solve_support(inner,outer,1.,90.,2.)]
    results["inertia"]={k:inertia(meta,meshes,k) for k in ["Wheel_Standard_","Wheel_OffRoad_"]}
    (p/"radial_load.json").write_text(json.dumps(results,indent=2),encoding="utf8")
    print(results["fit_mm"],negatives)
    print(results["proofs"])
    print(results["stress_cases"]["shared"])
    print(results["inertia"])
    if min(results["fit_mm"].values())<=0. or min(negatives.values())<=0. or results["rotor_mismatch_mm"]>1.e-6:
        raise RuntimeError("Bad fit or undetected fault")
    if [q["status"] for q in results["proofs"]]!=["sat","sat","unsat","unsat"]:
        raise RuntimeError("Bound changed")


if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("job")
    main(a.parse_args().job)
