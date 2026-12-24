import json,math,sys,hashlib
from pathlib import Path
import numpy as np
import z3
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/"cad")]
from params import PERF,MATERIALS

WORK=Path(__file__).resolve().parents[1]/"deliveries"/"video1_frames"/"engineering"
G=9.80665


def draft(v,idx,angle):
    q=v[idx].astype(float)
    normals=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
    size=np.linalg.norm(normals,axis=1)
    good=size>1.e-8
    area=size[good]*.5
    n=np.abs(normals[good])/size[good,None]
    tri=q[good].mean(axis=1)
    k=np.sin(np.deg2rad(angle))
    one=n[:,2]<k
    best=n.max(axis=1)<k
    return dict(faces=int(good.sum()),triangulated_mm2=float(sum(area)),
        pull_z_below_spec_mm2=float(sum(area[one])),pull_z_fraction=float(area[one].sum()/area.sum()),
        half_mold_axis_selection_mm2={c:float(area[n.argmax(axis=1)==i].sum()) for i,c in enumerate("XYZ")},
        best_axis_still_low_mm2=float(sum(area[best])),side_probe=tri[np.argmin(n[:,2])].tolist())


def pad_condition(z,vol,pulse,share,skid_area):
    approach=math.sqrt(2*G*z)
    required=G+approach**2/(2*vol)
    load=PERF["total_mass_kg"]*(G+pulse*(required-G))
    return dict(drop_m=z,travel_mm=vol*1.e3,approach_mps=approach,shock_peak_N=load,
        peak_dynamic_g=load/(PERF["total_mass_kg"]*G),foot_MPa=load/(share*skid_area),
        rigid_impact_energy_J=PERF["total_mass_kg"]*z*G)


def neck_check(bolts,safe_min,high,travel,height,arm,shape):
    h=float(height)
    x=[s["seat"][0] for s in bolts]
    slope=max(map(abs,x))/sum(q*q for q in x)
    stress_area=math.pi*(2.0-.9382*.4)**2/4
    support=(math.pi*((bolts[0]["head_d"]*.5-.09)**2-(bolts[0]["diameter"]*.5+.165)**2))
    ratio=min(b["seat_fraction"] for b in bolts)
    thread_face=.5*math.pi*1.74*min(b["nominal_engagement"] for b in bolts)
    pitch=math.pi*(2.744**2-1.11**2)
    limits={"post":MATERIALS["PC_ABS_WHITE"]["yield_MPa"]*pitch,
        "seat":MATERIALS["ALU_6061"]["yield_MPa"]*support*ratio,
        "female_thread":MATERIALS["ALU_6061"]["yield_MPa"]/math.sqrt(3)*thread_face}
    factor=1.8
    allowable=min(limits.values())/factor
    s=z3.Solver()
    m=z3.Real("mass")
    d=z3.Real("stop")
    e=z3.Real("offset")
    k=z3.Real("pulse")
    s.add(m>=safe_min,m<=high,d>=travel,d<=travel+.050,e>=0,e<=arm,k>=1,k<=shape)
    s.add(m*G*(d+k*h)*(1./len(x)+slope*e)>allowable*d)
    verdict=s.check()
    if verdict==z3.unknown:raise ArithmeticError(str(s.reason_unknown()))
    upper=high*G*(1+shape*h/travel)*(1./len(x)+slope*arm)
    if (upper>allowable)!=(verdict==z3.sat):raise ArithmeticError("closed form")
    return dict(envelope={"head_mass_kg":[safe_min,high],"stop_m":[travel,travel+.05],
        "eccentricity_mm":[0.,arm],"pulse_peak_mean":[1,shape],"drop_m":h},
        constraints="Rigid plate, axial/one-axis moment, no screw preload, threads at nominal diameter. Seat compression and thread shear screened independently. No creep, fatigue or bolt material qualification.",
        max_external_increment_N=upper,estimated_bolt_MPa=upper/stress_area,
        raw_yield_N=limits,assumed_margin=factor,assumed_load_limit_N=allowable,
        solver_exceeds=str(verdict),screw_lever_per_mm=slope,
        minimum_effective_stop_mm=1000*shape*h/(allowable/(high*G*(1/len(x)+slope*arm))-1.),
        witness={} if verdict==z3.unsat else {str(a):str(s.model()[a]) for a in (m,d,e,k)})


def process(job):
    p=WORK/job
    data=json.loads((p/"assembly.json").read_text("utf8"))
    if hashlib.sha256((p/"assembly.FCStd").read_bytes()).hexdigest()!=data["sha256"]:raise ValueError("source")
    records={r["id"]:r for r in data["parts"]}
    mesh=np.load(p/"assembly.npz")
    def read(k):
        b=records[k]["prefix"]
        return mesh[b+"v"],mesh[b+"i"]
    molding={k:{str(d):draft(*read(k),d) for d in (3.,5.)} for k in ("Front_Torso_Shell","Rear_Service_Cover","USB_Port_Cover","Guide_Liner_Left")}
    if molding["Front_Torso_Shell"]["5.0"]["pull_z_fraction"]<.021:raise ValueError("sidewall")
    patch=np.array([[0.,0.,0.],[0.,1.,0.],[0.,0.,1.]])
    check=np.array([[0,1,2]])
    if draft(patch,check,5.)["pull_z_fraction"]!=1. or draft(patch[:,[2,1,0]],check,5.)["pull_z_fraction"]!=0.:raise ValueError("draft probe")
    pad,i=read("Base_Cushion_1")
    z=pad[i][:,:,2]
    foot=pad[i][np.all(z<z.min()+.003,axis=1)]
    if not len(foot):raise ArithmeticError("pad")
    projected=float(.5*sum(abs(np.cross(foot[:,1]-foot[:,0],foot[:,2]-foot[:,0])[:,2])))
    cases=[pad_condition(h,v,2.,n,projected) for h,v,n in [(.25,.055,2),(.25,.003,2),(.065,.0007,1),(.065,.0028,4)]]
    knobs=dict(revision=data["sha256"],roughness={"rule":"Protolabs PM-T1 / PM-T2 as tooling proxies only",
        "url":"https://www.protolabs.com/en-gb/resources/guides-and-trend-reports/designing-for-mouldability-volume-1/",
        "scope":"area at low absolute draft includes interior and holes. Requires split, actions and post-coating; no tooling clearance certification",
        "sample":molding},pad_plane_mm2=projected,
        impact={"scope":"Prescribed drop and constant deceleration energy, triangular peak, equivalent area. First two cases represent a wheel landing and blocked stroke; disregard pad pressures for those two.", "what_if":cases},
        protection="Manufacturer states not waterproof. Aperture guards and local compression seals modelled as hypotheses only.",
        process={"fastener":"A2 replacement candidate, spot threadlocker only on metal receiver",
                 "electronics":"masked selective coating, no fill on ports, optics, MEMS or thermal pads",
                 "corrosion":"anodize machined aluminum, tin or Ni/Au pads, isolate dissimilar materials, exclude contact surface from sealer"})
    for item in cases[:2]:item.pop("foot_MPa")
    if (p/"protection.json").exists():
        info=json.loads((p/"protection.json").read_text("utf8"))
        if info["model"]!=data["sha256"]:raise ValueError("stale")
        bolts=list(info["neck"].values())
        cases=[neck_check(bolts,.12,.44,d,PERF["max_jump_m"],32.,2.) for d in (.045,.003)]
        if [s["solver_exceeds"] for s in cases]!=["unsat","sat"]:raise ValueError(cases)
        knobs["neck"]=cases
        print("neck",[(r["solver_exceeds"],r["max_external_increment_N"],r["assumed_load_limit_N"],r["minimum_effective_stop_mm"]) for r in cases])
    print("molding",[(k,round(v["5.0"]["pull_z_fraction"],4)) for k,v in molding.items()])
    print("pads",projected)
    (p/"molding_impact.json").write_text(json.dumps(knobs,indent=1),"utf8")


if __name__=="__main__":process(sys.argv[1])
