import argparse
import copy
import math
from pathlib import Path
import shutil
import tempfile

import numpy as np

from pilot_assembly import MODEL, packaged
from pilot_drive import read, electrical, setup, separate, sha, restore_chain
from pilot_motion import extra_times, measures, objection
from pilot_shake import trajectory_loads


def fitted_recipe(reducer,b,hw,native):
    copy_recipe = copy.deepcopy(reducer)
    recipe = copy_recipe["assembly_update"]
    base = recipe["mass_g"]["proposed"]
    change = b["mounted"]["g"]-base
    recipe["mass_g"]["proposed"] += change
    recipe["delta_g"] += change
    ears = [k for seat in hw["attachment"]["measured_model"].values() for k in seat["removed"]]
    for tag,dim in (("bracket",[22.,95.,56.]),("camera",[36.,70.,52.])):
        item = b[tag]
        c = np.asarray(item["mm"])
        half = np.asarray(dim)*.5
        lo,hi = c-half,c+half
        if tag=="bracket":
            lo,hi = copy.deepcopy(hw["geometry"]["bridge_mm"])
            lo[1],hi[1] = -47.5,47.5
            polar = native["roof"]["rad2_mm2"]
            vol = native["roof"]["volume_mm3"]
        else:
            vol = math.prod(dim)
            polar = (dim[0]**2+dim[2]**2)/12.
        meta=dict(mid_mm=c.tolist(),family="core",g=item["g"],bound=np.r_[lo,hi].tolist(),
             rad2_mm2=polar, role="fixed", job="LoadCase", side=1, cad_mm3=vol, raw_mm3=None)
        recipe["entries"]["Trial_"+tag]=dict(instance="Trial_"+tag,record=meta,replaced=ears if tag=="bracket" else [])
    return copy_recipe


def optimise_payload(dest,recipe,root,goal,seed=None,nodes=(25,),reserve=0.,cap=14.7,minimum=None,
                     landing=tuple(range(117,126)),flight=tuple(range(52,61)),level=1.7,pitch=(),allowance=.024,maximize=False):
    from pilot_jump import solve
    if dest.exists():
        raise FileExistsError(dest)
    return solve(dest,recipe,"eco05",seed or root/"motion/air/motion.npz",target=goal,
                 limit=cap, voltage=14.4, cell=.022, exact=True, guard=nodes, coil_temp=65.,
                 landing=landing,flight=flight,global_buffer=reserve,regeneration_floor=minimum,level=level,pitch=pitch,allowance=allowance,maximize=maximize)


def compare_payload(work,root,balance,trial,hw):
    model,power,device,_=trial
    tc=separate("trajectory_check")
    path=root / "motion/air"
    tc.model,tc.TAPE=model.model,path
    q,v,a,t,flight,_,cfg,solver,_,mass=tc.sample("motion",hz=1800)
    base=tc.batch(solver,q,v,a)
    spec=cfg["spec"]
    records=[]
    ledger=read(work/"pieces.json")
    ears=[k for d in hw["attachment"]["measured_model"].values() for k in d["removed"]]
    original=model.TAPE
    try:
        for offset in (0.,-15.,15.):
            table=copy.deepcopy(ledger)
            for k in ears:
                table["parts"].pop(k)
            for key in ("bracket","camera"):
                row=balance[key]
                point=np.array(row["mm"])
                if key=="camera":
                    point[2]+=offset
                table["parts"]["Test_"+key]=dict(mid_mm=point.tolist(),family="core",g=row["g"],
                                  bound=np.r_[point,point].tolist(),rad2_mm2=0.)
            model.TAPE=work/("overhead%d"%offset)
            model.TAPE.mkdir(exist_ok=True)
            packaged(model.TAPE/"pieces.json",table)
            model.model.cache_clear()
            actual,_,mc=model.model()
            if abs(mc["total_kg"]*1000.-balance["mounted"]["g"])>1.e-5 or mc["density_scale"]!=1.:
                raise ValueError("hidden density rescale")
            current=tc.batch(actual,q,v,a)
            w=current["wrench"]
            residual=np.linalg.norm(w[:2,flight],axis=0)
            baseline=np.linalg.norm(base["wrench"][:2,flight],axis=0)
            angles=np.abs(w[2])
            check,_,_=electrical(power,device,dict(t=t),spec,current)
            records.append(dict(camera_height_above_pin_mm=balance["camera_above_pin_mm"]+offset,
                before_in_air_N=float(baseline.max()), unmatched_air_force_N=float(residual.max()),
                pitch_residual_Nm=float(angles.max()), uncompensated_s=float(t[angles.argmax()]),
                hip_peak_Nm=float(abs(current["tau"][0]).max()), peak_pack_A=check["pack_A"],
                minimum_headroom_V=check["six_channel_voltage_reserve_V"], issues=check["issues"]))
    finally:
        model.TAPE=original
        model.model.cache_clear()
    return dict(basis="Both ears and knobs removed. 53.8 g bracket and 145 g camera as fixed point masses. Same q,v,a as standard unloaded 20 cm jump. Force residual during free flight must vanish. Current conditional on the imposed motion only.",
                records=records, reference_mass_g=mass["base_kg"]*1000., fitted_g=balance["mounted"]["g"], reuse_jump=False)


def defects(d,goal,physical):
    errors=[]
    if abs(physical["height_mm"]-goal*1000.)>.02 or physical["flight_force_N"]>1.e-5 or physical["com_flight_error_mm"]>.05:
        errors.append("ballistic")
    if d["status"]!="Solve_Succeeded" or d["primal"][-1]>1.e-4:
        errors.append("numerics")
    if physical["pitch_residual_Nm"]>.031:
        errors.append("pitch")
    return errors


def replay(directory,source,recipe,b,hw,native,hz=7200,corners=True):
    record=read(source/"decision.json")
    model,power,device,_=setup(directory,recipe)
    if not record["converged"]:
        if record["status"] not in ("Infeasible_Problem_Detected","Maximum_Iterations_Exceeded","Restoration_Failed","Error_In_Step_Computation"):
            raise ValueError("unclassified failure")
        return dict(converged=False, decision=record, hardware=False, reject=["no_trajectory"])
    cfg=read(source/"motion.json")
    if cfg["source"]!=sha(directory/"pieces.json") or abs(cfg["kg"]*1000.-b["mounted"]["g"])>.00001:
        raise ValueError("payload mismatch")
    tc=separate("trajectory_check")
    tc.model,tc.TAPE=model.model,source
    q,v,a,t,flight,track,_,f,radius,mass=tc.sample("motion",hz=hz)
    if abs(mass["base_kg"]-cfg["kg"])>1.e-8 or abs(mass["density_scale"]-1.)>1.e-8:
        raise ValueError("unmatched loaded solver")
    states=tc.batch(f,q,v,a)
    with np.load(source/"motion.npz") as raw:
        offsets,spline,events=extra_times(raw,t,v,flight)
        clock=raw["t"].copy()
    extra=tc.batch(f,*[spline(offsets,j) for j in range(3)])
    idx=np.argsort(np.r_[t,offsets])
    total=np.r_[t,offsets][idx]
    series={k: np.hstack([states[k],extra[k]])[:,idx] for k in ("tau","rate")}
    support=np.ones(len(t),dtype=bool)
    support[flight]=False
    spec=cfg["spec"]
    stable,log,_=electrical(power,device,dict(t=t),spec,states)
    physical=measures(states,log,q,t,flight,radius,tc,spec)
    def assess(ds):
        out,curve,_=electrical(power,device,dict(t=total),ds,series)
        fault=objection(out,ds,physical)
        peak=int(curve[:,0].argmax())
        low=int(curve[:,3].argmin())
        return dict(metrics=out, reject=fault, peak_node=int(np.searchsorted(clock,total[peak])-1),
                    modulation_node=int(np.searchsorted(clock,total[low])-1)),curve
    check,curve=assess(spec)
    errors=list(check["reject"])
    errors+=defects(record,cfg["goal"],physical)
    boundary={}
    if corners:
        for voltage in (14.4,15.95):
            for cell in (.017,.022):
                ds=dict(spec,voltage=voltage,cell=cell)
                qid=f"{voltage:g}V_{cell:g}ohm"
                status=check if spec==ds else assess(ds)[0]
                boundary[qid]=status
                if status["reject"]:
                    errors.append(qid)
    loads=trajectory_loads(q,v,a,t,b,hw,native)
    loads["basis"]="Re-optimised fitted trajectory, fixed bracket and camera centres. No independent yaw or impact impulse."
    select=sorted({*range(0,len(total),max(1,len(total)//240)),len(total)-1,int(np.argmax(curve[:,0])),int(np.argmin(curve[:,3])),int(np.argmin(curve[:,0])),int(np.argmin(curve[:,6]))})
    curve_data=[[float(total[j]),float(curve[j,0]),float(curve[j,6])] for j in select]
    ceiling={"ceiling":cfg["requested_ceiling_m"]} if "requested_ceiling_m" in cfg else {}
    return dict(**ceiling,converged=True,decision=record,source=sha(source/"motion.npz"),spec=cfg["spec"],
                resolution_hz=hz, samples=len(total), additional_samples=len(offsets), switches=len(events), grid_only=stable,
                verification=check,corners=boundary,motion=physical,loads=loads,reject=errors,hardware=False,
                applied_load_g=b["attachment"]["g"], trajectory_columns=["s","A","headroom_V"],trace=curve_data)


def setup_fitted(work,root):
    force=read(root/"assembly/reactions.json")
    hw=read(root/"assembly/retention.json")
    b=force["balance"]
    native={"roof":force["top"]["geometry"]}
    revision=restore_chain(root,root/"checks/inertia.json")
    model=setup(work/"standard",revision)[0]
    recipe=fitted_recipe(revision,b,hw,native)
    hi=float(model.model()[2]["high_mm"])
    recipe["stand_top_mm"]=hi
    loaded=setup(work/"proposed",recipe)[0]
    high=loaded.model()[2]["high_mm"]
    entry=read(root/"motion/air/motion.json")
    incorrect=loaded.start(speed=entry["initial"])[0]
    aligned=loaded.start(speed=entry["initial"],height=.218+(high-hi)*.001)[0]
    if not (incorrect[4]>loaded.KNEE_LIMITS[1] and loaded.KNEE_LIMITS[0]<aligned[4]<loaded.KNEE_LIMITS[1]):
        raise ValueError("unregistered posture")
    stand=dict(standard_datum_mm=hi, installed_top_mm=high, first_wrong_knee_deg=math.degrees(incorrect[4]),
               adjusted_knee_deg=math.degrees(aligned[4]), knee_max_deg=math.degrees(loaded.KNEE_LIMITS[1]),
               standard_mm=218., fitted_mm=218.+high-hi, earth="Z up")
    return recipe,b,hw,native,stand


def validate(payload):
    if payload["release"] is not False or payload["tested_hardware"] is not False:
        raise ValueError("hardware status")
    stand=payload["posture"]
    if not stand["first_wrong_knee_deg"]>stand["knee_max_deg"]>stand["adjusted_knee_deg"] or stand["fitted_mm"]<=stand["standard_mm"]:
        raise ValueError("height reference")
    cases=payload["cases"]
    heights=dict(full=.2, warm=.2, direct=.2, fine=.17, coarse=.17, lower=.17, bridge=.185, ceiling=.2)
    if set(cases)!=set(heights):
        raise ValueError("height cases missing")
    for label,case in cases.items():
        result=case["decision"]
        goal=result.get("goal_m",result.get("goal"))
        if heights[label]!=case.get("ceiling",goal) or (label=="ceiling")!=("ceiling" in case) or not .1<=goal<=heights[label]:
            raise ValueError("trial identity")
        if case["hardware"] is not False or case["converged"]!=result["converged"]:
            raise ValueError("simulation status")
        spec=case["spec"] if case["converged"] else result["spec"]
        if spec!=dict(modelled="coil01",field=.82,temp=65.,voltage=14.4,cell=.022,load=10.,
                      bus_temp=50.,limit=14.7,flux_factor=1.,mu=.655):
            raise ValueError("changed heat or supply")
        if not case["converged"]:
            if result["status"] not in ("Infeasible_Problem_Detected","Maximum_Iterations_Exceeded","Restoration_Failed","Error_In_Step_Computation") or case["reject"]!=["no_trajectory"] or any(k in case for k in ("motion","trace","source","verification")):
                raise ValueError("invalid claim for non-solution")
            continue
        if not np.isclose(payload["mass_g"]*.001,result["trial_mass_kg"]):
            raise ValueError("test mass")
        if set(case["corners"])!={"14.4V_0.017ohm","14.4V_0.022ohm","15.95V_0.017ohm","15.95V_0.022ohm"}:
            raise ValueError("incomplete boundary")
        if case["resolution_hz"]!=14400 or case["additional_samples"]<2 or case["samples"]<14000:
            raise ValueError("missed boundary events")
        prior=case["half_grid"]
        if prior["hz"]!=7200 or prior["samples"]>=case["samples"] or prior["samples"]<7000:
            raise ValueError("missing time-grid comparison")
        metrics=case["verification"]["metrics"]
        time,amps,headroom=np.asarray(case["trace"]).T
        if not np.isfinite(case["trace"]).all() or not (np.diff(time)>0).all() or any(abs(x-metrics[key])>1.e-7 for x,key in
                  [(max(amps),"pack_A"),(min(amps),"minimum_pack_A"),(min(headroom),"six_channel_voltage_reserve_V"),
                   (time[amps.argmax()],"pack_peak_s")]):
            raise ValueError("missing transient")
        if case["verification"]!=case["corners"]["14.4V_0.022ohm"]:
            raise ValueError("nominal mismatch")
        default=objection(metrics,spec,case["motion"])
        if case["verification"]["reject"]!=default:
            raise ValueError("changed observation")
        errors=default+defects(result,goal,case["motion"])
        for cid,item in case["corners"].items():
            if item["reject"]!=objection(item["metrics"],spec,case["motion"]):
                raise ValueError("unreported corner")
            if item["reject"]:
                errors.append(cid)
        if sorted(case["reject"])!=sorted(errors):
            raise ValueError("unreported failure")
        if not errors and (prior["reject"] or abs(prior["peak_A"]-metrics["pack_A"])>.01 or
                           abs(prior["height_mm"]-case["motion"]["height_mm"])>.02):
            raise ValueError("grid disagreement")


def evaluate(root,folder):
    with tempfile.TemporaryDirectory(prefix="beni-payload-") as tmp:
        work=Path(tmp)
        recipe,b,hw,native,posture=setup_fitted(work,root)
        reports={}
        for src in sorted(folder.iterdir()):
            if not src.is_dir():
                continue
            name=src.name
            full=replay(work/name,src,recipe,b,hw,native,hz=14400)
            if full["converged"]:
                prior=replay(work/(name+"_half"),src,recipe,b,hw,native,hz=7200,corners=False)
                full["half_grid"]=dict(hz=prior["resolution_hz"],samples=prior["samples"],reject=prior["reject"],
                                peak_A=prior["verification"]["metrics"]["pack_A"],height_mm=prior["motion"]["height_mm"])
            reports[name]=full
        sources=["assembly/reactions.json","assembly/retention.json","motion/air/motion.npz","checks/inertia.json"]
        packet=dict(inputs={k:sha(root/k) for k in sources}, mass_g=b["mounted"]["g"], posture=posture,
             conditions="Fixed head, standard wheels, 36 × 70 × 52 mm 145 g camera surrogate 30 mm above the pin. Bracket angular inertia from CAD. Starting height measured at the unloaded upper datum. No 3D yaw, contact loss, shock, ramp or rotation at the camera clamp.",
             cases=reports,release=False,tested_hardware=False)
        validate(packet)
        errors={}
        for field,new,reason in (("release",True,"hardware status"),("cases",{},"height cases missing")):
            bad=copy.deepcopy(packet)
            bad[field]=new
            try:
                validate(bad)
            except ValueError as exc:
                if str(exc)!=reason:
                    raise
                errors[field]=reason
            else:
                raise ValueError("unrejected fault")
        for trail,badvalue,reason in [
              ("bridge.spec.temp",25.,"changed heat or supply"),("full.motion",{},"invalid claim for non-solution"),
              ("lower.corners",{},"incomplete boundary"),("fine.reject",[],"unreported failure"),
              ("bridge.motion.pitch_residual_Nm",reports["coarse"]["motion"]["pitch_residual_Nm"],"unreported failure"),
              ("bridge.decision.goal_m",.17,"trial identity"),("ceiling.reject",[],"unreported failure"),
              ("lower.half_grid.peak_A",reports["bridge"]["verification"]["metrics"]["pack_A"],"grid disagreement"),
              ("bridge.trace",reports["lower"]["trace"],"missing transient")]:
            bad=copy.deepcopy(packet)
            cursor=bad["cases"]
            *keys,k=trail.split(".")
            for key in keys:
                cursor=cursor[key]
            if cursor.get(k)==badvalue:
                raise ValueError("empty control")
            cursor[k]=badvalue
            try:
                validate(bad)
            except ValueError as exc:
                if str(exc)!=reason:
                    raise
                errors[trail]=reason
            else:
                raise ValueError("unrejected fault")
        packet["controls"]=errors
        return packet


def collect(folder,entries):
    for item in entries:
        key,origin=item.split("=",1)
        src=Path(origin)
        if not key.isalnum():
            raise ValueError("bad run")
        record=read(src/"decision.json")
        dest=folder/key
        dest.mkdir(parents=True,exist_ok=False)
        files=["decision.json"]
        if record["converged"]:
            files+=["motion.npz","motion.json"]
        for name in files:
            shutil.copyfile(src/name,dest/name)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--folder",type=Path,default=MODEL/"assembly/payload")
    parser.add_argument("--collect",nargs="+")
    parser.add_argument("--solve",type=float)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    if args.solve is not None:
        if not args.out or args.out.exists() or not .1<=args.solve<=.2:
            raise ValueError("separate target and validated height range required")
        with tempfile.TemporaryDirectory(prefix="beni-stand-") as tmp:
            recipe,*_=setup_fitted(Path(tmp),MODEL)
            print(optimise_payload(args.out,recipe,MODEL,args.solve))
        return
    if args.collect:
        collect(args.folder,args.collect)
    target=args.folder/"screen.json"
    report=evaluate(MODEL,args.folder)
    if args.write:
        packaged(target,report)
    stored=read(target)
    validate(stored)
    if stored!=report:
        raise ValueError("different payload review")
    print({k:row["reject"] for k,row in stored["cases"].items()})


if __name__=="__main__":
    main()
