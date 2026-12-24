from course_audit import *
from mount_results import quantile
from mount_mesh import STUDY
from kinematics import COIL_D,SPRING_TOTAL,SPRING_ACTIVE
from flight_path import Setup
from collections import Counter
from roll_path import TRACKS
from pathlib import Path
def read_record(tag):
    r=get(STUDY/(tag+".json"))
    if sha(STUDY/(tag+".dat"))!=r["solver_sha"] or sha(STUDY/(tag+".inp"))!=r["input_sha"] or sha(STUDY/(r["part"]+".brep"))!=r["native_brep_sha"]:raise ValueError("source "+tag)
    return r
def gate(load,tag):
    row=read_record(tag)
    ratio=float(load/np.linalg.norm(row["load_N"]))
    return dict(case=tag,probe_mm=row["axial_projection_mm"]*ratio,
            p99_MPa=row["stress_p99_MPa"]*ratio,p999_MPa=row["stress_p999_MPa"]*ratio,local_MPa=row["stress_peak_MPa"]*ratio,
            away_from_fixed_MPa=row["stress_clear_of_clamp_MPa"]*ratio,max_mm=row["maximum_local_mm"]*ratio,
            peak_ratio=row["stress_peak_MPa"]*ratio/row["yield_MPa"],volume_err=row["volume_rel_error"],equilibrium_N=row["imbalance_N"])
def joint(f,stem):
    inside=stem=="Input"
    key="m"+stem+"St74n2brace03q"
    ref="mKneeCr74n2free" if inside else "mKneeCo74n2base"
    active=[gate(f,key.replace("74",str(size))+"piloted") for size in (74,59,48)]
    values=np.array([[r[k] for k in ("probe_mm","p999_MPa","local_MPa")] for r in active])
    spread=np.ptp(values,axis=0)/values.mean(0)
    loose=gate(f,key+"loose")
    case={name:np.load(STUDY/(key+name+".npz")) for name in ("loose","piloted")}
    a,b=case.values()
    if not np.array_equal(a["cells"],b["cells"]) or np.max(abs(a["vert"]-b["vert"]))>1.e-9 or np.max(abs(a["load"]-b["load"]))>1.e-8:raise ValueError("different meshes")
    ids=np.setdiff1d(b["hold"],a["hold"])
    p=a["vert"][ids][:,[0,2]]-np.array(REST.input_pin if inside else REST.output_pin)
    proj=np.sum(a["disp"][ids][:,[0,2]]*p,axis=1)/np.linalg.norm(p,axis=1)
    if len(ids)<10 or proj.max()<=0.:raise ValueError("support")
    start=200./proj.max()
    trials=[]
    for gap in (0.,.002,.004,.008,.012,.024):
        transition=min(f,start*gap)
        vm=(a["stress"]*transition+b["stress"]*(f-transition))/200.
        trials.append(dict(radial_gap_mm=gap,first_contact_load_N=start*gap,load_before_contact_N=transition,
            p999_MPa=quantile(vm.ravel(),a["volume"].ravel(),.999),vM_upper_MPa=vm.max(),
            probe_mm=(loose["probe_mm"]*transition+active[0]["probe_mm"]*(f-transition))/f))
    if not (trials[0]["probe_mm"]<trials[-1]["probe_mm"] and trials[1]["first_contact_load_N"]<200.):raise ValueError("contact")
    return dict(reaction_N=f,clearance_closed_at_2um=bool(trials[1]["first_contact_load_N"]<f),unseated_baseline=gate(f,ref),piloted=active,unseated_new=loose,
            gap_sensitivity=trials,mesh_fractional_range=spread,arm_press_MPa=f/(3.72*(23.742-20.52)),
            bush_projected_MPa=f/(3.988*4.64),diametral_assembly_gap_mm=.004,
            scope="C3D10 elastic single-part screens. Fully seated and loss of register are limiting fixtures. Two-slope gap sensitivity combines the free motion to first contact with a constrained motion increment. Scalar stress upper estimates apply only to this trial superposition. No thread root, fit, plasticity or preload test.")
def section_matrix(section,axes):
    i,j=axes
    mm=np.array(section["moment"])
    dy,dz=np.array(section["bounds"])[list(axes)]-np.array(section["centroid"])[list(axes),None]
    pts=np.array([(y,z) for y in dy for z in dz])
    inertia=np.array([[mm[j,j],-mm[i,j]],[-mm[j,i],mm[i,i]]])
    if np.linalg.det(inertia)<=0.:raise ValueError("section")
    return pts@np.linalg.inv(inertia)
def shin_stress(seq,share):
    p=get(STUDY/"slices.json")["Shin_Metal_Link_Left"]
    q=seq["q"]
    wh=seq["wrench"]
    angle=q[2]+q[3]+q[4]
    Fx=share*(np.cos(angle)*wh[0]+np.sin(angle)*wh[1])
    Fz=share*(np.cos(angle)*wh[1]-np.sin(angle)*wh[0])
    results=[]
    for section in p:
        x,y,z=section["centroid"]
        dx=-x
        dy=29.-y
        dz=-75.-z
        Mx=dy*Fz
        My=dz*Fx-dx*Fz
        Mz=-dy*Fx
        shape=section_matrix(section,[0,1])
        A=section["area"]
        direct=Fz/A
        sigma=direct+shape@np.vstack([-My,Mx])
        k,j=np.unravel_index(np.argmax(abs(sigma)),sigma.shape)
        results.append(dict(level_mm=z,area_mm2=A,bending_axial_MPa=abs(sigma[k,j]),at=seq["t"][j],direct_shear_MPa=max(abs(Fx/A)),torsion_Nmm=max(abs(Mz)),regions=section["islands"]))
    return results
def battery(seq,parts):
    old=get(WORK/"pack09"/"assembly.json")
    names=[p["id"] for p in old["parts"] if p["parent_group"]=="Mod_02_Battery_Pack"]
    if set(names)-parts.keys():raise ValueError("pack")
    weights=np.array([parts[k]["g"] for k in names])*.001
    m=weights.sum()
    cg=np.average(np.array([parts[k]["mid_mm"] for k in names])[:,[0,2]],axis=0,weights=weights)*.001
    t,q,v,a=[seq[k] for k in ("t","q","v","a")]
    base,k,spin,change=mounting(q,v,a)
    acc=base+rotated(q[2],spin[0],change[0],*cg)+np.array([[0.],[G]])
    weight=m*acc
    fore=weight[0]*np.cos(q[2])+weight[1]*np.sin(q[2])
    up=weight[1]*np.cos(q[2])-weight[0]*np.sin(q[2])
    force=max(0.,max(fore))
    worst=int(np.argmax(fore))
    cuts=get(STUDY/"slices.json")["Battery_QuickRelease_Latch"]
    rows=[]
    for section in cuts:
        if not 24.3<=section["plane"]+93.35<29.11:continue
        span=section_matrix(section,[1,2])
        dy=26.195-section["centroid"][1]
        dz=-2.05-section["centroid"][2]
        ax=force/section["area"]
        sigma=ax+span@np.array([dy,dz])*force
        rows.append(dict(x=section["plane"],area=section["area"],single_hook_MPa=abs(sigma).max(),double_hook_MPa=abs(sigma).max()*.5))
    if not rows:raise ValueError("hook")
    lock=get(WORK/"pack09"/"lock.json")
    return dict(kg=m,com_mm=cg*1.e3,outward_N=force,inward_N=-min(fore),at=t[worst],guide_N=max(abs(up)),blade_release_mm=lock["min_release_clearance_mm"],extraction_faces=rows,
                blocked_checks=lock["checks"],both_held_contact_MPa=force/(2.*25.10*(1.47-.12)),side_loss_MPa=force/(25.1*(1.47-.12)),
                release_pullthrough_N=0.,scope="Axial extraction through grip sections. Guide inertia carried separately by rails. Excludes local plastic creep, peel, impact on the lid, molding defects and screw preload.")
def feed(seq,voltage,temp,cell,field):
    checks=[]
    for ix in range(0,len(seq["t"]),3):
        cmd=dict(zip(MOTOR_NAMES,zip(seq["rate"][:,ix],seq["tau"][:,ix])))
        checks.append(operating("coil01",cmd,ocv=voltage,temp=temp,cell=cell,field=field,aux=10.,bus_temp=50.))
    failure=Counter(tag for row in checks for tag in row["faults"])
    valid=[row["pack_A"] for row in checks if row["channels"]]
    return dict(V_oc=voltage,temp=temp,cell_mohm=cell*1000,field=field,evaluated=len(checks),solved=len(valid),max_current_A=max(valid) if valid else None,faults=failure)
def pulse(seq):
    current=seq["I"]
    t=seq["t"]
    i2=np.trapezoid(current**2,t)
    pack=get(WORK/"pack09"/"dc_timing.json")["power"]
    power=pack["milliohm"]
    losses={k:r*.001*i2 for k,r in power.items()}
    bad=current>15.
    bounds=np.flatnonzero(np.diff(np.r_[0,bad.astype(int),0]))
    gate=[dict(start=t[i],end=t[j-1],peak_A=max(current[i:j])) for i,j in bounds.reshape(-1,2)]
    index=np.argmax(current)
    return dict(pack_loss_J=losses,pulses=gate,reading_A=current[index],time=t[index],i2t_A2s=i2,
        over15_ms=np.trapezoid(bad.astype(float),t)*1000.,
        lead_pair_nominal_A=current[index]*.5,lost_parallel_A=current[index],sensitivity=[feed(seq,*s) for s in [(16.22,35.,.017,.85),(15.95,45.,.017,.82),(14.4,80.,.022,.75)]],
        support=["https://www.molicel.com/wp-content/uploads/Product-Data-Sheet-of-INR-18650-P30B-80111-1.pdf","https://www.littelfuse.com/assetdocs/littelfuse_itv4030_12a_15a_datasheet.pdf?assetguid=395a7ef1-7753-4b9f-ab36-cd3d0ea00512"],
        limits="15 A continuous comparison. A P30B type resistance is a design scenario, not a battery identification. No inferred trip time from fuse rating, no connector, contact thermal or discharge approval.")
def lower(seq,stat,run):
    R=run["reaction"]
    M=run["motor"]
    maximum=R["radial_peak_N"]*.65
    bearing=maximum*(29.+1.18)/9.04
    shear=maximum/(math.pi*2.20**2*.25*3)
    screw_load=maximum*(29.-11.1)*2./(3.*10.31)
    tie=M["tie_rod_N"]
    fastener=get(WORK/"trunk02"/"assembly.json")
    bolt=next(r for r in fastener["parts"] if r["id"]=="Wheel_Drive_Screws_Left")
    if bolt["detail"]["count"]!=3 or bolt["detail"]["thread_envelope_mm"]!=2.2:raise ValueError("bolt circle")
    ss=read_record("mWheelHu74n2base")
    axle=gate(maximum,ss["case"])
    link=gate(tie,"mKneeDr96n2qbase")
    steel=ss["yield_MPa"]
    k=COIL_D/SPRING_WIRE
    Wahl=(4*k-1)/(4*k-4)+.615/k
    spring_shear=8*M["spring_N"]*COIL_D/(math.pi*SPRING_WIRE**3)*Wahl
    energy=np.trapezoid(seq["wrench"][1],seq["t"])
    torque=M["torque_Nm"]
    area=math.pi*2.2**2/4.
    n=np.arange(1.,4.)
    normal=maximum*(29.-11.1)*2./(n*10.31)
    transverse=(maximum+torque[2]*1000./10.31)/n
    vmeq=np.hypot(normal,np.sqrt(3.)*transverse)/area
    ts=shin_stress(seq,.65)
    stress=max(row["bending_axial_MPa"] for row in ts)
    cases={}
    if run["flight"]:
        travel=run["flight"]["compression_after_impact_mm"]
        h=run["flight"]["effective_drop_mm"]*.001
        for label,share,ecc in [("both",.50,29.),("biased",.65,29.),("one",1.,29.),("standard_edge",.65,34.57)]:
            cases[label]=radial_screen(run["mass"],share,travel,ecc,drop=h)
    return dict(central_load_share=.65,sagittal_force_N=maximum,outer_N=bearing,static_factor=C0/bearing,hypotheses=cases,
        pin_support={k:joint(tie,k) for k in ("Input","Output")},output_link=link,hub_shaft=axle,
        nominal_m2p2_shear_MPa=shear,maximum_tension_due_to_pair_N=screw_load,nominal_bolt_group=[dict(remaining=int(c),axial_N=f,direct_shear_N=v,combined_MPa=z) for c,f,v,z in zip(n,normal,transverse,vmeq)],
        screw_limit_scope="Solid diameter, idealized even group pressure. One screw does not constrain the face. No friction, thread strip, preload or bearing compliance credit.",
        radial_gap_undeformed_mm=.4,shaft_only_shift_mm=axle["max_mm"],axle_clearance_est_mm=.4-axle["max_mm"],
        link_peak_shear_spring_MPa=spring_shear,belt_min_initial_tension_N=M["belt_delta_N"]*.5,pinion_wrap_teeth=DRIVE.short_arc/DRIVE.pitch,
        skin_sections=ts,section_bending_max_MPa=stress,
        scope="Quasistatic sagittal reaction through CAD slices, no sharp cutout concentration or transient tire deformation. Bearing, screw and spindle capacities are independent screens. The small-wheel tilting direction is reprojected; friction, wire fatigue, wear and material curves require specimens.")
def power_loss(seq,run):
    v=seq["cg_v"]
    ground=seq["wrench"][1]
    air=seq["air"] if "air" in seq else np.zeros(len(ground),dtype=bool)
    drive=np.max(abs(seq["tau"]),axis=0)
    rp=np.argmax(ground)
    yp=np.argmax(np.where(~air,drive,0.))
    spring=seq["spring"][1]
    remaining=seq["tau"][1]-spring
    return dict(peak_demand_t=seq["t"][yp],no_motor_torque_deficit_Nm=abs(seq["tau"][:,yp]),peak_support_N=ground[rp],
         spring_at_contact_Nm=spring[rp],left_plus_right_max_drive_deficit_Nm=2*abs(remaining[yp]),max_kinetic_J=float(np.max(seq["T"])),
         scope="Removes motor contribution at the intact trajectory state, no continued powered pose or braking assumed. Does not predict fall time or impact survivability.")
def report_cases(tags,file):
    table=get(TAPE/"motion_audit.json")
    parts=get(TAPE/"pieces.json")["parts"]
    results={}
    for name in tags:
        a,p=tseries(name)
        data=table["run"].get(name) if table["sha256"]==p["source"] else None
        if data is None:data=sample(name)
        v=lower(a,p,data)
        b=battery(a,parts)
        result=dict(power=pulse(a),loss=power_loss(a,data),mechanism=v,pack=b)
        results[name]=result
        print(name,"shaft",round(v["shaft_only_shift_mm"],6),"bearing",round(v["static_factor"],2),"link",round(v["output_link"]["p999_MPa"],2),"shin",round(v["section_bending_max_MPa"],2),"spring",round(v["link_peak_shear_spring_MPa"],1),"F_pack",round(b["outward_N"],3),"I",round(result["power"]["reading_A"],3),flush=True)
        print("joint",[(k,round(x["gap_sensitivity"][1]["vM_upper_MPa"],1),round(x["gap_sensitivity"][1]["probe_mm"],5),round(x["unseated_new"]["peak_ratio"],3)) for k,x in v["pin_support"].items()],flush=True)
    dump(TAPE/file,dict(basis=sha(TAPE/"pieces.json"),runs=results,risks=[
          "Rear impact touches the pack and both fins. Nominal clearance or a static recovery pose gives no drop rating.",
          "Battery rails and gate retain axial load only while engaged. Test latch release, leakage paths through connector, dust on microSD seal, vents and microphone inlet.",
          "Solar heating, copper work hardening, connector creep, adhesive aging, water and corrosion qualification are not available. No waterproof claim.",
          "Residual bearing motion, spring stress, belt preload, thread loss and cutoff timing remain test items."
          ]))
if __name__=="__main__":report_cases(sys.argv[2:],sys.argv[1])
