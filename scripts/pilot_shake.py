import argparse
import json
import copy
import math
from pathlib import Path
from collections import Counter
import tempfile

import numpy as np

from pilot_assembly import MODEL, packaged
from pilot_drive import ORDER, ELECTRONICS, archive, electrical, read, restore_chain, revise_assembly, setup, sha, separate
from pilot_motion import inputs
import kinematics as kin

G = 9.80665
POM = "https://www.ensinger-online.com/modules/public/sheet/createsheet.php?SID=1344&FL=0&FILENAME=TECAFORM_AH_natural_0.PDF&ZOOM=1.2"
AXES = ("+X", "+Y", "+Z", "-X", "-Y", "-Z")


def piece(grams, point, count=1):
    return dict(g=float(grams), mm=np.asarray(point).tolist(), n=count)


def combine(parts):
    mass = [p["g"] for p in parts]
    if min(mass) <= 0 or not np.all(np.isfinite(mass)):
        raise ValueError("bad mass")
    return piece(math.fsum(mass),np.average([p["mm"] for p in parts],axis=0,weights=mass),sum(p["n"] for p in parts))


def loaded_components(root, folder, data, r, model, hw, native):
    stack = read(root / "stack.json")
    fixture = read(folder / "fixture.json")
    check = sha(root / "BeniStudy.FCStd")
    if any(tag != check for tag in (data["assembly"], native["assembly"], hw["geometry"]["source"], fixture["assembly"])):
        raise ValueError("wrong mass study")
    if data["pose"]!=stack["pose_rad"] or not np.allclose(np.reshape(data["transform"],(4,4)), stack["body_to_world"], atol=1.e-8, rtol=0):
        raise ValueError("wrong root transform")
    prior = read(archive()/"assembly02/pieces.json")
    if prior["estimated_mesh"]:
        raise ValueError("missing mesh")
    recipe = r["assembly_update"]
    revise_assembly(prior, recipe)
    entries = recipe["entries"]
    by_name = {entries[k]["instance"] if k in entries else k:row for k,row in prior["parts"].items()}
    visible = data["components"]
    extra = sorted(set(by_name)-set(visible))
    if (set(visible) != set(fixture["bounds"]) or not set(visible).issubset(by_name)
            or len(visible)!=stack["visible"] or not all(k.startswith("Wheel_OffRoad_") for k in extra)):
        raise ValueError("incorrect installed set")
    drift, mesh, cloud = [], [], {}
    for k,entry in visible.items():
        v = by_name[k]
        delta = abs(entry["volume_mm3"]/v["cad_mm3"]-1)
        if not 0 <= delta < .001 or not entry.get("closed",True):
            raise ValueError(("volume or open mesh",k))
        drift.append((delta,k))
        if "faces" in entry:
            mesh.append((abs(entry["volume_diff_mm3"]),k))
        low,high = np.asarray(fixture["bounds"][k])
        if not np.all(np.minimum(np.subtract(entry["mm"],low), np.subtract(high,entry["mm"]))>=-.0001):
            raise ValueError(("outside",k))
        cloud[k]=piece(v["g"],entry["mm"])
    def group(keys):
        return combine([cloud[k] for k in sorted(keys)])
    b = group(visible)
    if abs(b["g"]-stack["mass_g"]["proposed"])>.00001:
        raise ValueError("double mass")
    hip,knee = stack["pose_rad"]
    body = model.center(hip,knee)
    fun,_,total = model.model()
    aligned = model.numeric(fun,np.r_[body,0.,hip,knee,0.])
    centre = aligned["cog"]*1000.
    distance = centre-np.asarray(b["mm"])[[0,2]]
    if np.linalg.norm(distance)>.05 or np.linalg.norm(aligned["root"])>1.e-8:
        raise ValueError("different poses")
    ws = np.array(stack["body_to_world"])
    def report(rec):
        return {**rec, "world_mm":(ws@np.r_[rec["mm"],1.])[:3].tolist()}
    alt = hw["attachment"]
    seats = alt["measured_model"]
    masses = {k:group(v["removed"]) for k,v in seats.items()}
    gone = [k for entry in seats.values() for k in entry["removed"]]
    if (len(set(gone))!=6 or any(abs(masses[k]["g"]-v["removed_model_g"])>.00001 for k,v in seats.items())):
        raise ValueError("ear removal")
    headless = group(set(cloud)-set(gone))
    bracket = piece(alt["mass_g"],native["roof"]["volume_centre_mm"])
    camera = piece(alt["candidate_camera_g"],np.add(native["roof"]["camera_line_mm"],[0.,0.,30.]))
    attached = combine([bracket,camera])
    fitted = combine([headless,attached])
    budget = alt["upper_exclusive_g"]
    if not attached["g"] < budget or sum(m["mass_g"] for m in alt["snapped_guards"])!=94.:
        raise ValueError("accessory limit")
    pack_list = {k for k,v in fixture["objects"].items() if v["parent"]=="Mod_02_Battery_Pack"}
    tray_list = {k for k,v in stack["parts"].items() if v["motion"]=="tray"}
    if pack_list!={k for k in visible if by_name[k]["role"] in
                    {"pack","tab_Left","tab_Right","button","return_Left","return_Right"}}:
        raise ValueError("pack membership")
    return dict(standard=report(b), tyres_excluded=extra, tyre_mass_g=math.fsum(by_name[k]["g"] for k in extra),
                mesh_count=len(mesh), worst_volume_fraction=max(drift), mesh_vs_tool_volume_mm3=max(mesh),
                basis="FreeCAD solid centroids and closed oriented facet volumes compared with source volumes. CAD volume controls the mass. Geometric centre of vertices and mesh engine volume are diagnostic only.",
                matched_pose_rad=[hip,knee], reference_pose_rad=recipe["pose_rad"], solver_xz_mm=centre.tolist(),
                unposed_xz_mm=total["center_mm"][[0,2]].tolist(), error_xz_mm=distance.tolist(),
                ears=masses, without_ears=report(headless), bracket=bracket, camera=camera, attachment=attached,
                mounted=report(fitted), camera_above_pin_mm=30., allowed_total_lt_g=budget, extra_camera_case_g=180.+bracket["g"],
                manufacturer_test=False, isolation="Bracket mass distributed by candidate volume. Assumed camera centre, pitch fixed, no cable. Replacement guards screened separately and never stacked on the 3D chest guard.",
                pack=group(pack_list), tray=group(tray_list|{"BayGuard"}), chest_proxy=cloud["Chest_Protection_Plate"],
                screws_mm=[np.mean(fixture["bounds"][f"BayScrew{i}"],axis=0).tolist() for i in range(1,5)])


def directions(size=2048):
    i = np.arange(size)+.5
    z = 1.-2*i/size
    radius = np.sqrt(1.-z*z)
    theta = math.pi*(3.-math.sqrt(5.))*i
    return np.vstack([np.eye(3),-np.eye(3),np.column_stack([radius*np.cos(theta),radius*np.sin(theta),z])])


def maximum(values, directions):
    val = np.asarray(values)
    if not np.all(np.isfinite(val)):
        raise ValueError("nonfinite reaction")
    j = int(np.argmax(val))
    return dict(value=float(val[j]), direction=directions[j].tolist())


def torque_balance(side_vectors, local, demand):
    f = side_vectors.sum(axis=1)
    m = np.cross(local,side_vectors).sum(axis=1)
    return float(np.max(np.abs(f-demand))),m


def pad_demand(seats,forces,moments,ring,mu):
    dx = seats[0]-seats[1]
    if not abs(dx[1])>80. or abs(dx[2])+abs(dx[0])>1.e-7:
        raise ValueError("side seats")
    w = dx[1]*.5
    reactions = np.repeat(forces[:,None,:],2,axis=1)*.5
    for col,sign in enumerate((1.,-1.)):
        reactions[:,col,0] -= sign*moments[:,2]/(2.*w)
        reactions[:,col,2] += sign*moments[:,0]/(2.*w)
    residual,couple = torque_balance(reactions,seats-seats.mean(axis=0),forces)
    couple[:,1] += moments[:,1]
    moment_error = float(np.max(np.abs(couple-moments)))
    if max(residual,moment_error)>1.e-7:
        raise ValueError("unsolved reactions")
    radii = ring["pad_radii_mm"]
    ri,ro = radii
    arm = (2./3.)*(ro**3-ri**3)/(ro**2-ri**2)
    if abs(math.pi*(ro**2-ri**2)-ring["largest_pad_flat_mm2"])>.01:
        raise ValueError("not an annulus")
    shear = np.linalg.norm(reactions[:,:,[0,2]],axis=2)
    twist = abs(moments[:,1])*.5
    peel = abs(reactions[:,:,1])
    required = (shear+twist[:,None]/arm)/mu + peel
    return dict(radius_mm=arm, force_error_N=residual, moment_error_Nmm=moment_error,
                pull=peel.max(axis=1), tangent=shear.max(axis=1), twist=twist,
                required=required.max(axis=1), slip_only=(shear/mu+peel).max(axis=1))


def attachment_screen(balance,hw,native,arm_variation):
    a = hw["attachment"]
    seats = np.array([a["measured_model"][v]["mount_mm"] for v in ("L","R")])
    u = directions()
    rows = []
    for age,desc in ((1., "weight"),(3., "weight + 2g"),(5.,"weight + 4g"),(8.,"weight + 7g")):
        parts = [balance["bracket"],balance["camera"]]
        masses = np.array([m["g"] for m in parts])*.001
        cogs = np.array([m["mm"] for m in parts])
        cogs[1,2]+=arm_variation
        f = u*G*age*masses.sum()
        m = np.cross(np.average(cogs,axis=0,weights=masses)-seats.mean(axis=0),f)
        for mu in (.12,.25,.4):
            results = pad_demand(seats,f,m,native["roof"],mu)
            required = results["required"]
            axes = {name:float(required[j]) for j,name in enumerate(AXES)}
            rows.append(dict(effective_g=age,name=desc,mu=mu,all_directions=len(u), axes_required_N=axes,
                minimum_residual_per_pad_N=maximum(required,u), peak_axial_N=float(results["pull"].max()),
                peak_shear_N=float(results["tangent"].max()), peak_twist_Nmm=float(results["twist"].max()),
                without_twist_N=float(results["slip_only"].max()), r_mm=results["radius_mm"],
                contact_MPa=float(required.max()/native["roof"]["largest_pad_flat_mm2"]),
                residual_force_N=results["force_error_N"], residual_moment_Nmm=results["moment_error_Nmm"]))
    return rows


def stop_screen(model, native, stack):
    torque = model.LIMITS["L1"]["effort"]
    if torque!=model.LIMITS["R1"]["effort"] or native["range_rad"]!=[model.LIMITS["L1"][k] for k in ("lower","upper")]:
        raise ValueError("unpaired stops")
    setups = native["stop"]
    if abs(setups[0]["volume_mm3"]-stack["parts"]["TravelRing_Left"]["volume_mm3"])>1.e-5:
        raise ValueError("wrong installed geometry")
    records = []
    for geometry in setups:
        if {c["angle"] for c in geometry["windows"]}!={-274.,-272.,-270.,270.,272.,274.}:
            raise ValueError("angular samples")
        for c in geometry["windows"]:
            stop_ok = c["stationary"]["overlap_mm3"]<=1.e-6
            driven_ok = c["moving"]["overlap_mm3"]<=1.e-6
            if not stop_ok or driven_ok!=c["accepted"] or c["accepted"]!=(abs(c["angle"])<=272.):
                raise ValueError("invalid sweep")
            if abs(c["angle"])==270 and (c["moving"]["clearance_mm"]>.0001 or c["stationary"]["clearance_mm"]<.7):
                raise ValueError("lost free angle")
        stop = {r["angle"]:r for r in geometry["windows"] if abs(r["angle"])==272}
        approach = [r["stationary"]["clearance_mm"] for r in geometry["windows"] if abs(r["angle"])==270.]
        dimensions = []
        for tag,base in zip(("stationary","moving"),geometry["base_r_mm"],strict=True):
            surface = stop[272][tag]
            r,h,a = (surface[j] for j in ("radius_mm","height_mm","area_mm2"))
            if abs(stop[-272][tag]["area_mm2"]-a)>1.e-6:
                raise ValueError("unequal stops")
            width = a/h
            arm = abs(r-base)
            root = 2.*base*math.sin(math.radians(geometry["dog_deg"])*.5)
            force = torque*1000./r
            w = width-.10
            hh = h-.10
            critical = 1000.*torque/(r-.05)
            edge = critical/(w*hh)
            dimensions.append(dict(side=tag, radius_mm=r, area_mm2=a, nominal_force_N=force, pressure_MPa=force/a,
                root_chord_mm=root, root_lever_mm=arm, bending_MPa=6.*force*arm/(h*root**2), shear_mean_MPa=force/(h*root),
                adverse_MPa=edge, width_mm=width, height_mm=h))
        overlap = max(geometry["overlap_race_mm3"], geometry["overlap_driver_mm3"],
                      max(v["overlap_mm3"] for v in geometry["neighbours"].values()))
        gap = min(geometry["radial_gap_mm"])
        checks = dict(radial_budget=(.15-gap)/.15, overlap_mm3=overlap)
        ratio = max(t["adverse_MPa"] for t in dimensions)/20.
        def loss(value):
            return sum(max(x,0.)**2 for x in [*checks.values(),ratio*value/torque-1.])
        cuts = [dict(torque_Nm=round(float(a),5), loss=loss(a)) for a in [torque,1.,.8,.6,.5,.4,.35,.3]]
        limits = [q/1000. for q in range(1,round(torque*1000.)+1) if loss(q/1000.)<1.e-14]
        permitted = max(limits,default=None)
        records.append(dict(geometry=geometry, normals=dimensions, max_overlap_mm3=overlap,
                            min_neighbour_mm=min(t["clearance_mm"] for t in geometry["neighbours"].values()),
                            stationary_at_270_mm=min(approach), excess=checks, full_loss=loss(torque), sweep=cuts,
                            effective_limit_Nm=permitted, trial_loss=loss(permitted) if permitted else None,
                            next_tick_loss=loss(permitted+.001) if permitted else None))
    return dict(source=POM, reference_PC="Bayblend T65 XF tensile yield 54 MPa. No compressive or life criterion inferred.",
                reference_POM="TECAFORM AH natural compression 20, 35 and 68 MPa at 1, 2 and 5 percent. Study uses the 1 percent point, not a strength or wear limit.",
                method="F = T/r. Uniform patch p = F/A. Rectangular cantilever root 6Fl/(bt²), mean shear F/(bt). No fillet, impact dynamics, creep or load distribution.",
                assumptions="Adverse footprint loses 0.10 mm on each span and 0.05 mm on arm. Require 0.15 mm nominal radial space, comprising 0.10 mm free and 0.05 mm assumed closing error. Squared excesses relative to 20 MPa, 0.15 mm and 1 mm³.",
                torque_Nm=torque, trials=records, travel_deg=native["stop_span_deg"], impact_capacity_Nm=None, issued=False)


def pack_test(balance, native, proof, hw):
    m = balance["pack"]
    a,b = [native["latch"][k]["samples"][0] for k in ("Left","Right")]
    seats = np.array([a["midpoint_mm"],b["midpoint_mm"]])
    x,y,z = m["mm"]
    h = seats[0,1]
    eq = [(.5*(1.+y/h)),(.5*(1.-y/h))]
    if min(eq)<0 or abs(seats[1,1]+h)>1.e-5:
        raise ValueError("unequal latch spacing")
    u = directions()
    cases = []
    for load in (1.,3.,5.,8.):
        f = m["g"]*.001*G*load*u
        peak = np.maximum(0.,-f[:,0])
        cross = np.cross(np.array(m["mm"])-seats.mean(axis=0), f)
        single = np.cross(np.array(m["mm"])-seats[1], f)
        cases.append(dict(effective_g=load, max_axial_N=maximum(peak,u),
                          axial_each_N=[float(peak.max()*w) for w in eq],
                          lateral_guide_N=maximum(np.linalg.norm(f[:,1:],axis=1),u),
                          inverted_load_N=f[2,2], inverted_pitch_Nmm=cross[2,1],
                          net_moment_Nmm=maximum(np.linalg.norm(cross,axis=1),u),
                          lost_left=dict(remaining_N=float(peak.max()),single_right_yaw_Nmm=float(single[3,2]),
                                         peak_guide_Nmm=maximum(np.linalg.norm(single,axis=1),u),
                                         unsupported_rotation=True, instruction="Stop and secure pack externally before removal")))
    trace=[]
    exact = proof["exact"]["latch"]
    for index, p in enumerate(native["latch"]["Left"]["samples"]):
        other = native["latch"]["Right"]["samples"][index]
        area = p["flat_mm2"]
        depth = p["press_mm"]
        if abs(other["flat_mm2"]-area)>.001 or other["press_mm"]!=depth:
            raise ValueError("hook mismatch")
        overlaps = [exact.get(f"lock_{k}_{depth:g}") for k in ("Left","Right")]
        trace.append(dict(displacement_mm=depth, area_mm2=area, axial_overlap_mm3=overlaps,
                          pressure_at_8g_MPa=max(cases[-1]["axial_each_N"])/area if area>0 else None))
    return dict(body=m, seats_mm=seats.tolist(), clearance_to_bearing_mm=native["latch"]["Left"]["end_float_mm"],
                axial_share=eq, displacement=trace, demand=cases, nominal_capacity_N=None, single_approved=False,
                scope="Pure -X extraction after axial float. Equal stiffness and parallel bearings. For oblique force the guide must also carry side load and a couple. Pressure uses contacting flats only. One hook leaves unverified twisting restraint. No latch rating inferred.")


def tray_test(balance,hw):
    seats=np.array(balance["screws_mm"])
    arms=seats-seats.mean(axis=0)
    y,z=arms[:,1],arms[:,2]
    centre=balance["tray"]
    preload=hw["preload"]["window_four"]["best"]["retained_min_N"]
    d=directions()
    rows=[]
    for acc in (1.,3.,5.,8.):
        f=d*centre["g"]*.001*G*acc
        moment=np.cross(np.subtract(centre["mm"],seats.mean(axis=0)),f)
        normal=(f[:,0,None]/4.+moment[:,1,None]*z/np.dot(z,z)-moment[:,2,None]*y/np.dot(y,y))
        shear_y=f[:,1,None]*.25-moment[:,0,None]*z/(np.dot(z,z)+np.dot(y,y))
        shear_z=f[:,2,None]*.25+moment[:,0,None]*y/(np.dot(z,z)+np.dot(y,y))
        grouped=np.stack((normal,shear_y,shear_z),axis=2)
        error,m=torque_balance(grouped,arms*np.array([0.,1.,1.]),f)
        if max(error,np.abs(m-moment).max())>1.e-7:
            raise ValueError("screw reaction")
        shear=np.hypot(shear_y,shear_z)
        rows.append(dict(effective_g=acc, peak_tension_N=maximum(abs(normal).max(axis=1),d),
                        peak_shear_N=maximum(shear.max(axis=1),d), worst_excess_retention_N=float((preload-np.abs(normal)-shear/.12).min())))
    return dict(body=centre, screws_mm=seats.tolist(), assumed_N=preload, mu=.12, cases=rows, issued=False,
                scope="Equivalent coplanar four-screw group for inertial loads of the closed tray alone. Retained preload from coupon model. No upstream pull, cable wrench, connector force or relaxation measured.",
                missing_fastener="Fewer than four seats fail the assembly requirement even if gravity alone would hold.")


def guards(hw):
    return [{**item, "gravity_N":item["mass_g"]*G*.001, "at5g_N":item["mass_g"]*G*.005, "at8g_N":item["mass_g"]*G*.008,
             "override_N":0., "release_if_unclipped":True, "measured_N":None} for item in hw["attachment"]["snapped_guards"]]


def top_test(balance,hw,native):
    sets=[dict(camera_offset_mm=d+30., trace=attachment_screen(balance,hw,native,d)) for d in (-15.,0.,15.)]
    nominal=sets[1]["trace"]
    compare=[]
    for case in nominal:
        if case["mu"]==.25:
            val=case["minimum_residual_per_pad_N"]["value"]
            for residual in (0.,40.,80.,120.,180.):
                compare.append(dict(g=case["effective_g"], residual_N=residual, required_N=val, margin_N=residual-val,
                                    loss=max(1.-residual/val,0.)**2))
    return dict(geometry=native["roof"], trials=sets, comparison=compare, measured_N=None, release=False,
                metric="Coulomb, uniform pressure on annular pads. Sum tangential force and equivalent twist force before dividing by friction. Subtract peel per pad. Fixed camera pitch. Peak sampled over the unit sphere, not a continuous worst-case guarantee.",
                alternative="Index or support the bracket against a hard locating surface. Verify available residual clamp, thread pull-out, anti-rotation and wet friction before increasing preload.",
                failures=dict(one_missing="Remaining side sees an unverified bending load. Reject.",
                              unlocked="No retaining capacity assumed for the negative case. Inversion releases the accessory.",
                              sources=[8,9], excluded=[10], identified_part=None, causal_screw=None))


def apparent_force(q,v,a,root_point,grams):
    def rot(th, x,z):
        s,c=np.sin(th),np.cos(th)
        return np.array([c*x-s*z,s*x+c*z])
    def accel(i,j,x,z):
        angle=q[i:j].sum(axis=0)
        w=v[i:j].sum(axis=0)
        alpha=a[i:j].sum(axis=0)
        u=rot(angle,x,z)
        return alpha*np.array([-u[1],u[0]])-w**2*u
    fixed=np.array(root_point)*.001
    root=a[:2]-accel(2,5,0.,-.075)-accel(2,4,-.070,0.)
    motion=root+accel(2,3,fixed[0],fixed[2])
    external=rot(-q[2],-motion[0],-G-motion[1])
    return np.column_stack([external[0],np.zeros(q.shape[1]),external[1]])*(grams*.001)


def trajectory_loads(q,v,a,t,b,hw,native):
    parts=[b["bracket"],b["camera"]]
    top=[apparent_force(q,v,a,p["mm"],p["g"]) for p in parts]
    seats=np.array([hw["attachment"]["measured_model"][k]["mount_mm"] for k in ("L","R")])
    moments=sum(np.cross(np.subtract(p["mm"],seats.mean(axis=0)),f) for p,f in zip(parts,top,strict=True))
    demands=pad_demand(seats,sum(top),moments,native["roof"],.25)
    pack=b["pack"]
    reaction=apparent_force(q,v,a,pack["mm"],pack["g"])
    mag=np.linalg.norm(reaction,axis=1)
    extract=np.maximum(0.,-reaction[:,0])
    pivot=np.zeros((6,1))
    static=apparent_force(pivot,pivot,pivot,pack["mm"],pack["g"])
    if np.linalg.norm(static-[0.,0.,-pack["g"]*.001*G])>1.e-7:
        raise ValueError("gravity sign")
    def peak(vec):
        ix=int(np.argmax(vec))
        return dict(value=float(vec[ix]), at_s=float(t[ix]))
    return dict(pack_force_N=peak(mag), pack_load_in_g=peak(mag/(pack["g"]*.001*G)),
                pack_axial_N=peak(extract), roof_pad_N=peak(demands["required"]), roof_mu=.25,
                basis="20 cm standard trajectory without added mass. Conditional inertial demand imposed on bracket and camera. Two point masses, fixed pitch. No compensation for changed inertia, independent gimbal motion or touchdown impulse.")


def isolated_loss(power, device, torque, rate, spring, params, ts, side, fraction):
    reasons=Counter()
    samples=[]
    for j in range(len(ts)):
        cmd=dict(zip(ORDER, zip(rate[:,j].tolist(), torque[:,j].tolist()), strict=True))
        w,base=cmd.pop("Knee")
        deficit=fraction*spring[j]
        cmd[side+"_Knee"]=(w,base-deficit)
        other="Right" if side=="Left" else "Left"
        cmd[other+"_Knee"]=(w,base)
        p=power.operating(device,cmd,**params)
        ch=p["channels"]
        if len(ch)!=6 or p["iterations"]>=99:
            raise ValueError("interrupted asymmetric DC solve")
        estimate=sum(z["dc_W"]+z["dc_A"]*(p["bus_V"]-z["dc_V"]) for z in ch.values())+params["aux"]
        err=abs(p["pack_A"]*params["ocv"]-estimate-p["pack_loss_W"])
        residual=min(v["phase_margin"] for v in ch.values())
        reasons.update(p["faults"])
        samples.append([p["pack_A"],p["bus_V"],residual,ch[side+"_Knee"]["iq"],base-deficit,err,bool(p["faults"])])
    logs=np.array(samples)
    if not np.isfinite(logs).all() or logs[:,5].max()>.0001:
        raise ValueError("power does not balance")
    peak=int(logs[:,0].argmax())
    low=int(logs[:,2].argmin())
    failed=np.flatnonzero(logs[:,6])
    return dict(side=side, lost_fraction=fraction, peak_A=float(logs[peak,0]), peak_time_s=float(ts[peak]),
                signed_min_margin_V=float(logs[low,2]), minimum_time_s=float(ts[low]), max_axis_Nm=float(np.abs(logs[:,4]).max()),
                phase_peak_A=float(abs(logs[:,3]).max()), faults=dict(reasons), outside_samples=len(failed),
                first_fault_s=float(ts[failed[0]]) if len(failed) else None, balance_W=float(logs[:,5].max())),logs


def spring_case(directory,trial,root,b,hw,native,hz,events):
    from pilot_motion import extra_times
    model,power,device,_=trial
    path=root/"motion"
    key="air"
    decision,cfg,_=inputs(path,key,directory)
    tc=separate("trajectory_check")
    tc.model,tc.TAPE=model.model,path/key
    q,v,a,t,flight,_,_,solver,_,mass=tc.sample("motion",hz=hz)
    if abs(mass["base_kg"]-.001*b["standard"]["g"])>1.e-8 or not decision["converged"]:
        raise ValueError("unsolved trajectory")
    added=0
    if events:
        with np.load(path/key/"motion.npz") as raw:
            off,spline,_=extra_times(raw,t,v,flight)
        added=len(off)
        idx=np.argsort(np.r_[t,off])
        q,v,a=[np.hstack([arr,spline(off,j)])[:,idx] for j,arr in enumerate((q,v,a))]
        t=np.r_[t,off][idx]
    states=tc.batch(solver,q,v,a)
    spec=cfg["spec"]
    normal,log,params=electrical(power,device,dict(t=t),spec,states)
    if not events and abs(normal["pack_A"]-decision["power"]["pack_A"])>1.e-7:
        raise ValueError("wrong baseline")
    closures=[kin.closure(angle) for angle in q[4]]
    spring=states["spring"][1]
    work=states["spring"][0]
    mismatch=float(np.abs(spring-np.array([item.spring_torque for item in closures])).max())
    energy_error=float(np.abs(work-np.array([item.spring_Nmm*.001 for item in closures])).max())
    if max(mismatch,energy_error)>1.e-7:
        raise ValueError("spring derivative disagreement")
    cases={}
    for name,side,loss in ([("left","Left",1.),("right","Right",1.),("weaker","Left",.5)] if events else [("left","Left",1.)]):
        vals,fault=isolated_loss(power,device,states["tau"],states["rate"],spring,params,t,side,loss)
        cases[name]=vals
        if name=="left":
            current=fault.copy()
    ref=cases["left"]
    if events:
        baseline,_=isolated_loss(power,device,states["tau"],states["rate"],spring,params,t,"Left",0.)
        if max(abs(baseline["peak_A"]-normal["pack_A"]),abs(baseline["signed_min_margin_V"]-normal["six_channel_voltage_reserve_V"]))>1.e-6:
            raise ValueError("split drive")
    idx=sorted({*range(0,len(t),max(1,len(t)//360)),int(current[:,0].argmax()),int(current[:,2].argmin()),
                int(log[:,0].argmax()), int(abs(spring).argmax()),len(t)-1})
    profile=[[float(t[j]),float(log[j,0]),float(current[j,0]),float(current[j,2]),float(spring[j]),
              float(states["tau"][1,j]),float(current[j,4])] for j in idx] if events else []
    normal.update(peak_abs_shaft_Nm=float(abs(states["tau"][1]).max()))
    return dict(samples=len(t),hz=hz,extra_events=added,baseline=normal,tests=cases,profile=profile,
                load=trajectory_loads(q,v,a,t,b,hw,native), spec=spec,
                peak_hip_Nm=float(abs(states["tau"][0]).max()), knee_ceiling_Nm=float(tc.THR[1]),
                spring_torque_residual_Nm=mismatch, coil_energy_error_J=energy_error,
                max_uncompensated_Nm=float(abs(spring).max()), without_compensation_allowed=False,
                compression_mm=[min(v.compression for v in closures), max(v.compression for v in closures)],
                peak_force_N=max(v.force for v in closures), torque_headroom_Nm=float(tc.THR[1]-ref["max_axis_Nm"]))


def spring_test(directory,trial,root,b,hw,native):
    coarse=spring_case(directory,trial,root,b,hw,native,1800,False)
    exact=spring_case(directory,trial,root,b,hw,native,7200,True)
    return dict(case="air",body="one coil on each knee damper, no change to battery return springs",
                method="Follow exactly the saved motion. Remove the failed leg’s derivative of elastic energy from that drive command. Retain mass, solve all six channels. No jam or damping model. An infeasible command is a rejection, not a prediction of actual motion.",
                curves=["seconds","intact_A","left_loss_A","left_min_voltage_margin_V","dE_dq_Nm","normal_Nm","left_loss_Nm"],
                coarse=coarse, fine=exact, grams_modelled=b["standard"]["g"], measured=None,
                delta_A=exact["tests"]["left"]["peak_A"]-coarse["tests"]["left"]["peak_A"])


def whole_body(balance):
    direction=directions()
    cases=[]
    for key in ("standard","mounted"):
        s=balance[key]
        for g in (1.,3.,5.,8.):
            demand=G*g*s["g"]*.001*direction
            around_hip=np.cross(s["mm"],demand)
            moments=np.linalg.norm(around_hip,axis=1)*.001
            cases.append(dict(assembly=key, effective_g=g, peak_force_N=float(np.linalg.norm(demand[0])),
                              inverted_N=demand[2].tolist(), body_moment_Nm=maximum(moments,direction),
                              vertical_arm_mm=abs(s["mm"][2])))
    return dict(directions=len(direction), axes=AXES, sweep=cases, worst_is_sampled=True,
                support="Rigid support at body origin midway between hip axes. 1 g gravity and proposed superposed 2, 4, 7 g aligned. No resonance or impact duration inferred.",
                rise_mm=balance["mounted"]["world_mm"][2]-balance["standard"]["world_mm"][2])


def validate(data):
    b=data["balance"]
    if any(data[k] is not False for k in ("release","physical_test","waterproof_claim")):
        raise ValueError("premature hardware release")
    if abs(b["standard"]["g"]-sum(t["g"] for t in b["ears"].values())+b["attachment"]["g"]-b["mounted"]["g"])>.00001:
        raise ValueError("mass mismatch")
    if np.linalg.norm(b["error_xz_mm"])>.05 or np.linalg.norm(np.subtract(b["unposed_xz_mm"],b["solver_xz_mm"]))<.9:
        raise ValueError("pose ignored")
    if (not b["attachment"]["g"]<b["allowed_total_lt_g"]<=b["extra_camera_case_g"]
            or abs(b["attachment"]["g"]-b["bracket"]["g"]-b["camera"]["g"])>.001):
        raise ValueError("bracket omitted")
    if (data["whole"]["directions"]<2000 or len(data["whole"]["sweep"])!=8
            or any(r["inverted_N"][2]<=0 for r in data["whole"]["sweep"])):
        raise ValueError("inversion missing")
    d=data["pack"]
    if (d["single_approved"] is not False or d["nominal_capacity_N"] is not None or
        any(abs(sum(row["axial_each_N"])-row["max_axial_N"]["value"])>1.e-6 or not row["lost_left"]["unsupported_rotation"]
            or row["lost_left"]["remaining_N"]<1.99*max(row["axial_each_N"]) for row in d["demand"])):
        raise ValueError("missing latch failure")
    path=d["displacement"]
    if (not all(b["area_mm2"]<a["area_mm2"] for a,b in zip(path,path[1:5]))
            or path[-1]["area_mm2"]!=0 or path[-1]["axial_overlap_mm3"]!=[0,0] or min(path[2]["axial_overlap_mm3"])<=0):
        raise ValueError("hook lost")
    t=data["tray"]
    if len(t["screws_mm"])!=4 or min(row["worst_excess_retention_N"] for row in t["cases"])<=0 or t["issued"] is not False:
        raise ValueError("tray clamp")
    stop=data["stop"]["trials"]
    if (not stop[0]["full_loss"]>stop[1]["full_loss"]>0 or stop[2]["effective_limit_Nm"] is not None
            or max(stop[0]["max_overlap_mm3"],stop[1]["max_overlap_mm3"])>1.e-6 or stop[2]["max_overlap_mm3"]<1.
            or not 0<stop[0]["effective_limit_Nm"]<stop[1]["effective_limit_Nm"]<data["stop"]["torque_Nm"]
            or any(row["trial_loss"]>1.e-14 or row["next_tick_loss"]<=1.e-14 for row in stop[:2])):
        raise ValueError("stop pressure or interference")
    g=data["guards"]
    top=data["top"]
    if (sum(t["mass_g"] for t in g)!=94 or {t["region"] for t in g}!={"bottom","head","back_of_head","back","leg_L","leg_R"}
            or any(not r["release_if_unclipped"] or r["override_N"]!=0. or r["measured_N"] is not None for r in g)):
        raise ValueError("guard clips")
    if (top["failures"]["identified_part"] is not None or top["failures"]["causal_screw"] is not None
            or top["failures"]["sources"]!=[8,9] or top["failures"]["excluded"]!=[10] or top["measured_N"] is not None):
        raise ValueError("unfounded video cause")
    if any(z["residual_force_N"]>1.e-7 or z["residual_moment_Nmm"]>1.e-7 or
           z["minimum_residual_per_pad_N"]["value"]<=z["without_twist_N"]
           for study in top["trials"] for z in study["trace"]):
        raise ValueError("twisting demand")
    s=data["knee"]
    for k in ("coarse","fine"):
        result=s[k]
        if result["baseline"]["issues"] or result["baseline"]["pack_A"]>=result["spec"]["limit"] or result["baseline"]["six_channel_voltage_reserve_V"]<=0:
            raise ValueError("invalid baseline")
        for test in result["tests"].values():
            if (test["peak_A"]<=15. or test["signed_min_margin_V"]>=0. or "above_15A_design_envelope" not in test["faults"]
               or test["max_axis_Nm"]>=result["knee_ceiling_Nm"] or test["balance_W"]>.0001):
                raise ValueError("unseen spring fault")
    fine=s["fine"]
    if set(fine["tests"])!={"left","right","weaker"} or abs(s["delta_A"])>.02 or not fine["extra_events"]:
        raise ValueError("under-resolved spring check")
    if abs(max(x[2] for x in fine["profile"])-fine["tests"]["left"]["peak_A"])>1.e-7:
        raise ValueError("profile dropped peak")
    if (max(row["effective_g"] for row in d["demand"])<fine["load"]["pack_load_in_g"]["value"]
            or fine["load"]["pack_load_in_g"]["value"]<=5.):
        raise ValueError("load not covered")
    old=data["fixed_track"]
    if old["reuse_jump"] or len(old["records"])!=3 or any(item["unmatched_air_force_N"]<1. or item["before_in_air_N"]>1.e-6 or item["peak_pack_A"]<=15. for item in old["records"]):
        raise ValueError("reuse with payload")


def controls(data):
    tests=[
        (["release"],True,"premature hardware release"),
        (["balance","mounted","g"],data["balance"]["standard"]["g"]+data["balance"]["attachment"]["g"],"mass mismatch"),
        (["balance","error_xz_mm"],[0.,-1.37],"pose ignored"),
        (["balance","extra_camera_case_g"],180.,"bracket omitted"),
        (["whole","sweep",0,"inverted_N",2],-18.8,"inversion missing"),
        (["pack","demand",2,"lost_left","remaining_N"],5.73,"missing latch failure"),
        (["pack","displacement",-1,"area_mm2"],11.3452,"hook lost"),
        (["tray","screws_mm"],data["tray"]["screws_mm"][:3],"tray clamp"),
        (["stop","trials",2,"effective_limit_Nm"],1.375,"stop pressure or interference"),
        (["guards",3,"release_if_unclipped"],False,"guard clips"),
        (["top","failures","causal_screw"],"M4","unfounded video cause"),
        (["top","trials",1,"trace",1,"minimum_residual_per_pad_N","value"],0.,"twisting demand"),
        (["knee","fine","tests","left","peak_A"],14.58,"unseen spring fault"),
        (["knee","fine","tests","right","signed_min_margin_V"],.12,"unseen spring fault"),
        (["knee","fine","profile"],[[0.,0.,0.]],"profile dropped peak"),
        (["pack","demand",-1,"effective_g"],5.,"load not covered"),
        (["fixed_track","reuse_jump"],True,"reuse with payload")]
    for path,value,reason in tests:
        other=copy.deepcopy(data)
        sub=other
        for key in path[:-1]:
            sub=sub[key]
        if sub[path[-1]]==value:
            raise ValueError("empty challenge")
        sub[path[-1]]=value
        try:
            validate(other)
        except ValueError as exc:
            if str(exc)==reason:
                continue
            raise
        raise ValueError(("escaped check",path))
    return [dict(path=path,reason=reason) for path,_,reason in tests]


def assemble(folder,data,native,root=MODEL):
    from pilot_payload import compare_payload
    sources=["BeniStudy.FCStd","stack.json","assembly/access.json","assembly/retention.json","motion/air/motion.npz",
             "motion/sources.json","checks/inertia.json","HipLimit/assembly.json"]
    hw=read(root/"assembly/retention.json")
    proof=read(root/"assembly/access.json")
    r=restore_chain(root,root/"checks/inertia.json")
    with tempfile.TemporaryDirectory(prefix="beni-reactions-") as f:
        work=Path(f)
        trial=setup(work,r)
        b=loaded_components(root,folder,data,r,trial[0],hw,native)
        spring=spring_test(work,trial,root,b,hw,native)
        old=compare_payload(work,root,b,trial,hw)
        out=dict(inputs={name:sha(root/name) for name in sources}, hardware=sha(ELECTRONICS),
                 guards=guards(hw),whole=whole_body(b),top=top_test(b,hw,native),
                 pack=pack_test(b,native,proof,hw),tray=tray_test(b,hw),
                 stop=stop_screen(trial[0],native,read(root/"stack.json")), balance=b, knee=spring, fixed_track=old,
                 release=False, physical_test=False, waterproof_claim=False)
    validate(out)
    out["controls"]=controls(out)
    return out


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("access", type=Path)
    cli.add_argument("centres", type=Path)
    cli.add_argument("contacts", type=Path)
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--target",type=Path,default=MODEL/"assembly/reactions.json")
    opts=cli.parse_args()
    result=assemble(opts.access, read(opts.centres), read(opts.contacts))
    if opts.write:
        packaged(opts.target,result)
    actual=read(opts.target)
    validate(actual)
    if json.loads(json.dumps(result,allow_nan=False))!=actual:
        raise ValueError("replay mismatch")
    print(result["whole"]["rise_mm"], result["knee"]["fine"]["tests"]["left"]["peak_A"],len(result["controls"]))


if __name__=="__main__":
    main()
