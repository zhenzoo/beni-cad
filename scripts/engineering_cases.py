from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
DATA = ROOT / "reference/engineering"
MODELS = ROOT / "web/assets/models"
CHECKS = MODELS / "checks"
sys.path[:0] = [str(ROOT / "cad")]


class Rejected(ValueError):
    pass


def require(ok, msg):
    if not ok:
        raise Rejected(msg)


def close(x, expected, tol, label):
    require(math.isfinite(x) and abs(x - expected) <= tol, f"{label}: {x} vs {expected} ±{tol}")


def read(path):
    return path.read_text(encoding="utf-8")


def load(path):
    return json.loads(read(path))


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def record(name):
    return load(CHECKS / (name + ".json"))


def manifest():
    return load(MODELS / "parts_manifest.json")


def report(measured, negative, scope):
    require(bool(measured) and bool(negative) and bool(scope), "incomplete result")
    return dict(measured=measured, negative=negative, scope=scope)


def input_guard(files):
    snapshot = load(DATA / "snapshot.json")
    for name in files:
        path = DATA / name
        require(sha(path) == snapshot["files"][name], "input changed: " + name)
    return snapshot


def inventory(work):
    import installed_fv as iv

    m = manifest()
    rows = {p["id"]: p for p in m["parts"]}
    require(len(rows) == len(m["parts"]) == m["part_count"], "duplicate part or missing instance")
    groups = {k: [p for p in rows.values() if p["top_module"] == k] for k in m["top_modules"]}
    require(len(groups) == 8 and all(groups.values()), "missing module")
    require(sum(map(len, groups.values())) == len(rows), "unassigned parts")
    require(all(p["valid"] and math.isfinite(p["mass_g"]) and p["mass_g"] >= 0 for p in rows.values()), "invalid geometry or mass")
    gains = {}
    for tire in ("standard", "offroad"):
        live = [p for p in rows.values() if p["variant"] in ("common", tire)]
        require(len(live) == m["live_entries"][tire], "variant count " + tire)
        if tire == "standard":
            require({p["id"] for p in live} == {p["id"] for p in rows.values() if p["display_default"]}, "standard selection")
        gains[tire] = math.fsum(p["mass_g"] for p in live)
        close(gains[tire], m["cad_mass_" + ("std" if tire == "standard" else tire) + "_wheels_g"], .00001, tire)
    mechanical = iv.mechanics_test({k:(p["document"], p) for k,p in rows.items()}, record("board_register")["boards"])
    require(mechanical["paths"] == record("installed_fv")["mechanics"]["paths"], "mechanical route mismatch")
    require(len(mechanical["paths"]) == 18 and len(mechanical["negative"]) == 5, "mechanical coverage")
    return report(dict(parts=len(rows), groups={k:len(v) for k,v in groups.items()}, standard_g=gains["standard"],
                       offroad_g=gains["offroad"], extra_g=gains["standard"]-m["official_mass_g"], paths=mechanical["paths"]),
                  mechanical["negative"], "Manifest, role, mass symmetry and mechanical chain. No hardware measurements.")


def profile(work):
    from hood_projection import fit
    import cv2

    input_guard(["profile.json","geometry.npz","td_055.jpg"])
    d = load(DATA / "profile.json")
    output, negative = {}, {}
    with np.load(DATA / "geometry.npz") as curves:
        for name, path in (("bench", DATA / "td_055.jpg"), ("profile", ROOT / "docs/assets/beni-evidence/profile.jpg")):
            row = d[name]
            require(sha(path) == row["sha256"], "calibration photo " + name)
            px = np.asarray(row["corners_px"][:len(row["section_xz_mm"])],float)
            pos = np.asarray(row["section_xz_mm"],float)
            matrix = np.asarray(row["mm_to_px"])
            scale = math.dist(row["hip"],row["knee"]) / 70.
            close(scale,row["pixels_per_mm"],1e-6,name+" scale")
            close(float(np.max(abs(pos @ matrix + row["hip"] - px))),0.,scale*.00071,name+" inverse registration")
            if name == "profile":
                reverse = float(np.max(abs(pos @ matrix.T + row["hip"] - px)))
                require(reverse > 100, "transpose negative")
                negative["transposed_profile_px"] = reverse
            expected = 18 if name == "bench" else 12
            require(len(px) == expected and len(set(map(tuple,px))) == expected, "contour coverage")
            def measure(contour):
                return fit(np.ascontiguousarray(contour,dtype=np.float32),pos)
            checks = {key:measure(curves[key]) for key in ("prior","new","prior_shell","new_shell")}
            old, new = (checks[k]["mean_abs_projection_mm"] for k in ("prior","new"))
            require(new < old and new < 1.63, name + " projection regression")
            require(checks["new_shell"]["mean_abs_projection_mm"] < checks["prior_shell"]["mean_abs_projection_mm"], "shell regression")
            require(cv2.contourArea(curves["new"]) > 0, "flat contour")
            wrong = measure(curves["new"] + [0.,12.])["mean_abs_projection_mm"]
            require(wrong > old and wrong > new, "registration negative")
            negative[name + "_offset12_mm"] = wrong
            output[name] = dict(px_per_mm=scale, points=len(pos), holdout_mm=row["knee_wheel_projection_mm"], **checks)
    return report(output, negative, "Two fitted photos. The independent 75 mm segment checks scale, not manufacturing accuracy.")


def drive(work):
    import kinematics as k
    from leg_calibration import legacy, stats

    input_guard(["geometry.npz"])
    base = k.TimingDrive()
    residual = lambda b: k.pitch_perimeter(b.center, b.large, b.small)-b.loop
    alt = k.TimingDrive(96)
    prior = k.pitch_perimeter(40.804, base.large, base.small)
    close(residual(base),0.,1e-8,"belt closure")
    close(residual(alt),0.,1e-8,"alternate belt")
    close(base.center,47.335,.001,"production candidate")
    require(base.loop - prior > 11, "old centers not detected")
    short = base.loop - base.pitch/2
    try:
        k.TimingDrive(length=short)
    except ValueError as exc:
        require(str(exc) == "Non-integral belt", "wrong cause of rejection")
        half = str(exc)
    else:
        raise Rejected("half-pitch belt accepted")
    with np.load(DATA / "geometry.npz") as values:
        angles, goal = values["angles"], values["torque"]
    close(float(max(abs(goal-(.22*np.sin(angles-1)+.15*np.sin(2*(angles-1)))))), 0,1e-10,"reference law")
    require(len(angles) == 1003 and np.all(np.diff(angles)>0), "knee domain")
    states = [k.closure(t) for t in angles]
    current = np.array([-q.spring_torque for q in states])
    old = stats(np.array([legacy(t) for t in angles]),goal,angles)
    now = stats(current,goal,angles)
    inverted = stats(-current,goal,angles)
    h = 1e-6
    derivative = np.array([(k.closure(t-h).spring_Nmm-k.closure(t+h).spring_Nmm)/(2*h*1000) for t in angles[1:-1]])
    energy = float(np.max(abs(derivative-current[1:-1])))
    require(energy < 1e-7 and now["max_error_Nm"] < .025 < old["max_error_Nm"] and inverted["max_error_Nm"] > .5,"spring energy or sign")
    anchor = lambda t: k.add((-k.L1,0.),k.turn((0.,k.CRANK_R), t+k.ARM_TRIM))
    error = max(math.dist(q.output_pin,anchor(q.knee)) for q in states)
    stale = max(math.dist(k.REST.output_pin,anchor(q.knee)) for q in states)
    require(error < 1e-7 and stale > 8., "pin and bore tracking")
    np.savez_compressed(work / "spring.npz",angles=angles,reference=goal,old=[legacy(t) for t in angles],new=current)
    return report(dict(center_mm=base.center, alternate_mm=alt.center, target_mm=base.loop, teeth=base.teeth, spring=now,
                       samples=len(angles), energy_error_Nm=energy, pin_error_mm=error),
                  dict(old_length_mm=prior, half_pitch_mm=short, reason=half, frozen_pin_mm=stale, old_spring=old, reversed_spring=inverted),
                  "Open-Beni spring reference. Frozen pin and shortened belt are injected. Multiple driven pulleys can fit.")


def impact(work):
    from frame_shock import neck_check, G

    input_guard(["supports.json"])
    d, m = load(DATA / "supports.json"), manifest()
    seats = d["current"]
    rows = [p for p in m["parts"] if p["id"].startswith("Fastener_Yaw_")]
    require({p["id"] for p in rows} == {"Fastener_"+k for k in seats} and all(p["revision"] == d["revision"] for p in rows), "outdated seats")
    require(len(seats)==3 and len(d["old"])==4 and all(not v["issues"] for v in seats.values()) and "short_thread" in d["short"],"seat control")
    mass = math.fsum(p["mass_g"] for p in m["parts"] if p["top_module"]=="Mod_05_Head_Gimbal_Module")/1000
    xy = np.array([p["seat"][:2] for p in seats.values()])
    require(np.max(abs(xy.sum(0))) < 1e-7 and np.allclose(xy.T@xy,np.eye(2) * np.sum(xy[:,0]**2)), "asymmetric bolt group")
    def test(bolts, high, stop):
        result = neck_check(list(bolts.values()), .12, high, stop / 1000, .25, 32., 2.)
        return dict(stop_mm=stop, max_N=result["max_external_increment_N"], limit_N=result["assumed_load_limit_N"],
                    critical_mm=result["minimum_effective_stop_mm"], exceeds=result["solver_exceeds"])
    old = test(d["old"],mass,3.)
    now = [test(seats,mass,stop) for stop in (3.,3.5,7.,45.)]
    robust = [test(seats,.44,stop) for stop in (3.,3.5,7.,45.)]
    require(old["exceeds"]=="unsat" and [x["exceeds"] for x in now]==["sat","unsat","unsat","unsat"] and
            [x["exceeds"] for x in robust]==["sat","sat","unsat","unsat"], "drop sign or sensitivity")
    for upper, values in ((mass,now),(.44,robust)):
        threshold = values[0]["critical_mm"]
        require(test(seats,upper,threshold-.001)["exceeds"]=="sat" and test(seats,upper,threshold+.001)["exceeds"]=="unsat","boundary witness")
    prior = load(ROOT / "docs/simulation_gravity_impact_report.json")
    basis = prior["drop_impact_physics_basis"]
    speed = math.sqrt(2*G*basis["drop_height_m"])
    impulses = {}
    for name,key in (("damped","damped_wheel_first_pulse_ms"),("rigid","rigid_side_pulse_ms")):
        span = basis[key]*.001
        delta = 2*G*basis[name+"_peak_g"]*span/math.pi
        require(delta < speed, "historical half-sine control")
        impulses[name]=dict(ms=span*1000, delta_mps=delta, net_peak_required_g=speed*math.pi/(2*G*span))
    require(prior["cad_std_mass_g"]!=m["cad_mass_std_wheels_g"], "unexpected reference revision")
    return report(dict(head_kg=mass, drop_m=.25, arm_mm=32., pulse_factor=2., seats=xy.tolist(), current=now, upper_440g=robust),
                  dict(four_point=old, short_thread=d["short"], prior_mass_g=prior["cad_std_mass_g"], prior_speed_mps=speed, prior_pulses=impulses),
                  "Equivalent axial load and one-axis moment, margin 1.8. 0.5 m net half-sine check is separate. No fatigue or performed drop test.")


def channels(work):
    import installed_fv as iv
    import flow_timing
    import z3

    snapshot = input_guard(["lanes.json"])
    lanes = load(DATA / "lanes.json")
    byid = {p["id"]:(p["document"],dict(p,detail=lanes.get(p["id"],{}))) for p in manifest()["parts"]}
    cards, hashes = iv.read()
    require(hashes == snapshot["boards"] == record("interfaces")["boards"],"board inventory or contents changed")
    joins, count = iv.netcheck(iv.terminals(cards))
    require(count == record("interfaces")["checked"], "terminal count")
    pins, edges = iv.linked(cards,joins,record("copper_audit")["links"],byid)
    connected, missing = iv.routes(pins,edges)
    expected = record("installed_fv")
    require(not missing and set(connected) == set(expected["paths"]) and len(connected)==224, "one or more paths open")
    wiring = iv.negative_wiring(pins, edges)
    require(set(wiring)==set(expected["wire_faults"]) and len(wiring)==10, "wiring control")
    require(set(wiring["return"]["failed"])=={"foc_knee_left.return","wheel_left.return"},"common return control")
    flow_timing.run(work)
    rules = load(work / "flow_timing.json")
    require(rules["domain"]=="sat" and rules["violation_search"]=="unsat" and
            set(rules["claims"])==set(record("flow_timing")["claims"]) and len(rules["claims"])==23,"timing domain")
    s = z3.Solver()
    s.from_string((work / "timing.smt2").read_text("utf8"))
    require(s.check()==z3.unsat,"SMT export")
    controls = rules["negative_controls"]
    require(len(controls)==12 and set(controls)==set(record("flow_timing")["negative_controls"]), "timing controls")
    watchdog = controls["watchdog"]["watchdog"]
    require(watchdog.get("crc")=="True" and watchdog.get("seqgood")=="True" and watchdog.get("driver_fault")=="False"
            and int(watchdog["stale_us"])>=3000,"watchdog counterexample")
    active = expected["safety_model"]["mode"]
    motion = {k:dict(energy=dict(peak_A=expected["actuators"][k]["peak_A"])) for k in active}
    rail = all(k+".return" in connected for k in ("foc_8323_left","foc_8323_right","wheel_left","wheel_right","foc_knee_left","foc_knee_right"))
    args = (rail, bool(rules["claims"]), len(expected["mechanics"]["paths"])==18 and len(expected["installation"]["tire_checks"])==4,
            expected["pupil_and_sound"]["light"], expected["pupil_and_sound"]["audio"],record("swing")["sweep"]["yaw_gate_deg"],motion)
    result = iv.bounded(*args)
    require(result["violations"]==expected["safety_model"]["violations"] and len(result["violations"])==7,"control properties")
    broken = {k:iv.bounded(*args,mutant=k) for k in result["violations"]}
    require(all(broken.values()), "unreachable control mutants")
    return report(dict(board_designs=len(cards),board_instances=manifest()["board_count"],connections=len(connected),
                       timing=sorted(rules["claims"]),control=result["violations"],reachable=result["reachable"],solver=rules["solver"]),
                  dict(wiring=sorted(wiring),shared_return=wiring["return"],timing=sorted(controls),watchdog=watchdog,control=sorted(broken)),
                  "Finite timing and logic constraints on reconstructed endpoints. No firmware, ball map, signal integrity or EMC certification.")


def senses(work):
    from voice_line import calc, retrieve, free_check, level

    input_guard(["rays.json","microphone.json"])
    rays = load(DATA / "rays.json") + [record("rays")]
    corner = []
    for case in rays:
        require(case["aperture_stations"]==89 and case["diagonal_fov_deg"]==155., "optical basis")
        rows = [r["frequencies"] for r in case["coverage"] if round(r["azimuth_deg"],3) in (-36.87,216.87)]
        require(len(rows)==2 and rows[0]==rows[1] and len(rows[0])==23,"corner pairing")
        corner.append(rows[0][-1])
    require(corner == [0,72,89,0,89], "corner sequence")
    pupil = record("pupil_clearance")
    require(pupil["blocked_previous"]==rays[-2]["mechanical_blockers"] and pupil["blocked"]==rays[-1]["mechanical_blockers"]
            and not any(pupil["blocked"].values()) and any(pupil["blocked_previous"].values()), "housing mask")
    sampled = sum(sum(x["frequencies"]) for x in rays[-1]["coverage"])
    require(sampled==record("installed_fv")["pupil_and_sound"]["admitted_rays"]==13884,"coverage")
    shift = next(q for q in pupil["axis_sensitivity"] if q[0] == .04)
    require(shift[1] < 0 and shift[2]>0, "lens offset control")
    check = free_check()
    require(check["error"] < 1e-9 and check["perturbed"] > 1.,"duct sensitivity")
    frequencies = np.arange(100.,16001.,10.)
    band = frequencies <= 6000.
    old = retrieve(load(DATA / "microphone.json"))
    before, cropped = [level(calc(old,frequencies,.075,180.,.0013,crop=t)) for t in (0.,2.5)]
    old_peaks = [float(frequencies[x.argmax()]) for x in (before,cropped)]
    require(old_peaks == [9190.,13240.] and min(before.max(),cropped.max())>18, "resonance control")
    response = record("response")
    require(response["sha256"]==sha(CHECKS/"aperture.json"), "aperture revision")
    curves, errors = [], []
    for unit, port in zip(record("aperture")["units"], response["ports"], strict=True):
        require(unit["board"]==port["board"],"audio order")
        cfg = port["sweep"][0]
        gain = level(calc(retrieve(unit), frequencies, cfg["compliance_eq_mm3"], cfg["membrane_specific_R"],response["face_mass_kg_m2"]))
        require(np.isfinite(gain).all() and cfg["membrane_specific_R"]==520, "microphone basis")
        close(float(max(gain[band])),cfg["max_band_db"],1e-7,unit["board"])
        close(float(min(gain[band])),cfg["min_band_db"],1e-7,unit["board"])
        curves.append(gain)
        errors.append(float(abs(gain[band]).max()))
    require(len(curves)==3 and max(errors)<1.,"three microphone deviation")
    np.savez_compressed(work / "sound.npz", hz=frequencies, before=before, cropped=cropped, channels=curves)
    return report(dict(through=corner, admitted=sampled, max_abs_db=errors, air_column_error=check["error"]),
                  dict(blocked_by_mask=corner[-2], offset_mm=shift[0], offset_margin_mm=shift[1], resonance_hz=old_peaks,
                       prior_db=[float(max(before)),float(max(cropped))], altered_column_error=check["perturbed"]),
                  "Recount of saved optical rays and independent three-channel duct calculation. Monochromatic optics and linear pressure model.")


def jump(work):
    from drive_limits import RecordedDrive, operating

    input_guard(["drive.json","take20.npz","eco05.npz"])
    supply = record("supply_window")
    source = {a["case"]: a for a in supply["traces"]}
    setup = RecordedDrive(load(DATA / "drive.json"))
    mass = manifest()["cad_mass_std_wheels_g"] / 1000.
    metrics, log, controls = {}, {}, {}
    nominal = None
    for trace in ("take20","eco05"):
        path = DATA/(trace+".npz")
        require(sha(path)==source[trace]["trace"] and source[trace]["hz"]==1800, "trace revision")
        trials = {z["assumption"]:z for z in source[trace]["cases"]}
        with np.load(path) as n:
            t, speed, torque, air, z, vz, wheel = (n["t"],n["rate"],n["tau"],n["air"],n["cog"][1],n["cg_v"][1],n["q"][1])
        require(len(t)==(2123 if trace=="take20" else 2017) and np.all(np.diff(t)>0) and air.any() and
                speed.shape==torque.shape==(3,len(t)), "missing trajectory data")
        start = vz[air][0]
        rel_t = t - t[air][0]
        vertical = z[air] - z[air][0]
        rise = float(vertical.max())
        err = float(np.max(abs(vertical - start*rel_t[air] + .5*9.80665*rel_t[air]**2)))
        require(err < .00001, "flight height residual")
        bottom = float(wheel[air].max()-wheel[0])
        close(bottom,.25 if trace=="take20" else .20,1e-5,"wheel bottom")
        candidate = trials["common"]["spec"]
        live = dict(candidate, limit=15.)
        if nominal is not None:
            require(nominal == live, "conditions differ")
        nominal = live
        log[trace+"_t"] = rel_t
        log[trace+"_cog"] = z
        log[trace+"_wheel"] = wheel - wheel[0]
        for group in (["common"] if trace=="take20" else ["common","winding_65","cell_21","both","reduced_ocv"]):
            case = trials[group]
            p = case["spec"]
            amps, iterations, faults = [], [], set()
            for rate, tau in zip(speed.T,torque.T,strict=True):
                commands = dict(zip(("Hip","Knee","Wheel"),zip(rate.tolist(),tau.tolist(),strict=True),strict=True))
                x = operating(setup,commands,ocv=p["voltage"],temp=p["temp"],field=p["field"],cell=p["cell"],bus_temp=p["bus_temp"],aux=p["load"])
                require(x["channels"] and len(x["channels"])==6 and x["iterations"]<99,"DC equilibrium unavailable")
                amps.append(x["pack_A"])
                iterations.append(x["iterations"])
                faults.update(x["faults"])
            current = np.asarray(amps)
            peak = float(current.max())
            above = float(np.trapezoid((current>live["limit"]).astype(float),t)*1000.)
            close(peak,case["recalculated"]["peak_A"],1e-6,"peak current")
            close(above,case["above15_ms"],1e-5,"pulse duration")
            value = dict(peak_A=peak, above15_ms=above, max_bus_iterations=max(iterations), faults=sorted(faults))
            log[trace+"_"+group] = current
            if group=="common":
                metrics[trace] = dict(**value, search_limit_A=candidate["limit"], samples=len(t), lift_mps=float(start), vertical_J=float(.5*mass*start**2),
                                      rise_m=rise, wheel_m=bottom, ballistic_error_m=err, flight_s=float(rel_t[air][-1]))
            else:
                controls[group] = value
    require(metrics["take20"]["peak_A"]>15>metrics["eco05"]["peak_A"] and
            metrics["take20"]["above15_ms"]>0==metrics["eco05"]["above15_ms"],"current envelope control")
    require(max(controls[x]["peak_A"] for x in ("cell_21","winding_65"))<15<controls["both"]["peak_A"]<controls["reduced_ocv"]["peak_A"],
            "combined change did not reverse the decision")
    np.savez_compressed(work/"current.npz",**log)
    return report(dict(**metrics, conditions=nominal), controls,
                  "Same recorded joint rates and torques through the motor and DC solvers. 15 A is a design comparison. Ballistic correction was part of the original fit.")


def terrain(work):
    film = record("film_program")["story"]["07-motion"]
    frame, floor, wheel, live, fixed = np.asarray(film["heights_mm"]).T
    require(len(frame)==87 and np.all(np.diff(frame)==1), "terrain continuity")
    spans = dict(zip(("ground","wheel","compensated","locked"),[float(np.ptp(c)) for c in (floor,wheel,live,fixed)],strict=True))
    gain = float(1-spans["compensated"]/spans["locked"])
    require(.57 < gain < .59 and abs(spans["ground"]-24.12)<.02, "terrain gain")
    flipped = float(1-spans["locked"]/spans["compensated"])
    require(flipped < 0 and "wheel discontinuity" in film["negative"], "terrain negative")
    return report(dict(samples=len(frame),spans_mm=spans,reduction=gain),
                  dict(swapped_gain=flipped,locked_mm=spans["locked"]),
                  "Same all-terrain wheels and ground. The comparison isolates joint compensation, not tire performance.")


def binary(key):
    if key in ("kicad", "librepcb"):
        variable = key.upper()+"_CLI"
        value = os.environ.get(variable) or shutil.which(key+"-cli")
        if not value:
            base = os.environ.get("BENI_EDA")
            if not base:
                raise FileNotFoundError(variable)
            value = Path(base)/("libre" if key=="librepcb" else "kicad")/"bin"/(key+"-cli"+(".exe" if os.name=="nt" else ""))
    elif key in ("ngspice","shared"):
        base = os.environ.get("BENI_EDA")
        if not base:
            raise FileNotFoundError("BENI_EDA")
        value = Path(base)/("kicad/bin/ngspice.dll" if key=="shared" else "ngspice47/Spice64/bin/ngspice_con.exe")
    elif key == "blender":
        value = os.environ.get("BLENDER_EXE") or shutil.which("blender")
        if not value:
            base = Path(os.environ.get("ProgramFiles","/opt"))/"Blender Foundation"
            value = next(iter(sorted(base.glob("Blender */blender.exe"),reverse=True)),base/"blender")
    else:
        folder = Path(os.environ.get("FREECAD_BIN",Path(os.environ.get("LOCALAPPDATA",Path.home()))/"Programs/FreeCAD 1.1/bin"))
        value = os.environ.get("CALCULIX_EXE") if key=="ccx" else os.environ.get("FREECAD_PYTHON")
        value = value or (folder/(key+(".exe" if os.name=="nt" else "")))
        if key=="ccx" and not Path(value).is_file() and shutil.which("ccx"):
            value = shutil.which("ccx")
    exe = Path(value).expanduser().resolve()
    if not exe.is_file():
        raise FileNotFoundError(exe)
    return exe


def invoke(work, commands, name, cwd=None):
    log = work/(name+".log")
    env = dict(os.environ, PYTHONPATH="", PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1",
               OMP_NUM_THREADS="2", CCX_NPROC_RESULTS="2", OPENBLAS_NUM_THREADS="1")
    with log.open("wb") as writer:
        r = subprocess.run([str(z) for z in commands], cwd=cwd or work, env=env, stdout=writer,
                           stderr=subprocess.STDOUT, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if r.returncode:
        raise RuntimeError(f"{name} exit {r.returncode} | {log.read_text('utf8', errors='replace')[-650:]}")
    return log


def jf_trial(work, tool):
    log = work/"board.log"
    work = work/"trial"
    work.mkdir()
    env = dict(os.environ, PYTHONPATH="", PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    cmd = [sys.executable, SCRIPTS/"eda/bench.py", "--tool", tool, "--cli", binary(tool),
           "--freecad", binary("python"), "--out", work]
    with log.open("wb") as stream:
        proc = subprocess.run(cmd, cwd=work, env=env, stdout=stream, stderr=subprocess.STDOUT,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if proc.returncode:
        detail = log.read_text("utf8", errors="replace")[-600:]
        if proc.returncode == 1 and (work/"rejection.json").is_file():
            raise Rejected(load(work/"rejection.json")["reason"])
        raise RuntimeError(f"{tool} exit {proc.returncode} | {detail}")
    result = load(work/"measurements.json")
    require(result["tool"] == tool, "wrong EDA output")
    return report(result["measured"], result["negative"], result["scope"])


def jf_kicad(work):
    return jf_trial(work, "kicad")


def jf_librepcb(work):
    return jf_trial(work, "librepcb")


def head_trial(work, name, file, check=False):
    destination = work/"trial"
    env = dict(os.environ, PYTHONPATH="", PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
               PYTHONUTF8="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    if name!="head_signal":
        env["KICAD_CLI"] = str(binary("kicad"))
    if name=="head_fit":
        env["BENI_FREECAD_PYTHON"] = str(binary("python"))
    log = work/"board.log"
    cmd = [sys.executable, "-X", "utf8", SCRIPTS/"eda/head_replay.py", name, "--out", destination]
    if check:
        cmd.append("--check")
    with log.open("wb") as writer:
        proc = subprocess.run(cmd, cwd=work, env=env, stdout=writer, stderr=subprocess.STDOUT,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if proc.returncode:
        fault = work/"rejection.json"
        if proc.returncode==1 and fault.is_file():
            raise Rejected(load(fault)["reason"])
        tail = log.read_text("utf8", errors="replace")[-650:]
        if proc.returncode==2 and (work/"missing.json").is_file():
            raise FileNotFoundError(load(work/"missing.json")["reason"])
        raise RuntimeError(f"{name} exit {proc.returncode} | {tail}")
    return load(destination/file)


def head_review(work):
    data = head_trial(work,"head_review","head-review/audit.json")
    cards = data["cards"]
    require(set(cards)=={"CPU","ISP","Sensor"} and not data["release"] and not data["hardware_measured"],"three-board scope")
    fields = ("layers","parts","segments","vias","logical_u1","single_net","issues","body")
    faults = {k:c["negative"] for k,c in cards.items()}
    require(all(t and all(x["reason"] for x in t) for t in faults.values()),"missing board witness")
    return report({k:{i:c[i] for i in fields} for k,c in cards.items()},faults,data["scope"])


def head_routing(work):
    data = head_trial(work,"head_routing","head-routing/routing.json")
    tests = data["tests"]
    require(not data["release"] and not data["physical_test"] and not data["fabricator_approved"],"routing scope")
    require(tests["thin"]["diagnostics"]["error.track_width"]>0 and tests["nominal"]==tests["restored"],"track width response")
    rows = {"selected":data["selected"]["via_track_events"]}
    rows["baseline"] = data["baseline"]["Sensor"]["via_track_events"]
    return report(dict(via_track_events=rows,drc=data["checks"]["drc"]),
                  dict(thin=tests["thin"],wrong_layer=data["wrong_layer"]),data["scope"])


def head_signal(work):
    data = head_trial(work,"head_signal","signal.json",True)
    rows = data["cases"]
    require(data["selection"]=="selected" and not rows["wide"]["in_reference"],"impedance challenge")
    signals = {k:c["field"]["z_pair_ohm"] for k,c in rows.items()}
    return report(dict(pair_ohm=signals,length_mm=data["assumptions"]["length_mm"],skrf=data["skrf"]),
                  dict(wide_first_mv=rows["wide"]["response"]["first_error_mv"],veto=data["veto_trial"]),data["scope"])


def head_fit(work):
    data = head_trial(work,"head_fit","head-fit/fit.json",True)
    require(not data["ready_to_fabricate"] and not any(data["scope"][k] for k in
            ("assembly_complete","measured","production","hand_release")),"assembly scope")
    rows = {q["case"]:q for q in data["drill"]}
    require(rows["offset"]["volume"]>0 and rows["restored"]["margin"]==rows["CPU"]["margin"]>0,"lost screw witness")
    faults = {r["fault"]:r["reason"] for r in data["negatives"]}
    require(faults["straight pin numbering"].startswith("wrong bridge link") and
            faults["H2 shifted towards H4"]=="fixed shank conflict","no wrong pin or interference witness")
    power = {k:q["round_trip_mOhm"] for k,q in data["power"]["sensitivity"].items()}
    require(power["lost_stripe"]>power["restored"]==power["full"],"missing supply recovery")
    return report(dict(paths=data["paths"]["unique"],conflict_mm3=rows["offset"]["volume"],
                       restored_mm=rows["restored"]["margin"],contacts=data["after_reopen"],
                       guide_states=len(data["guide"]["feed_states"]),round_trip_mOhm=power),faults,data["scope"])


def pin(work):
    import pin_results
    import mount_results

    brep = "Input_Stud_brace03.brep"
    input_guard([brep,"loose.inp","piloted.inp"])
    ccx = binary("ccx")
    shutil.copyfile(DATA/brep,work/brep)
    basis = next(p for p in manifest()["parts"] if p["id"]=="Knee_Crank_Pin_Left")
    row = dict(basis,id=Path(brep).stem)
    vals = {}
    mesh = None
    for name, ref in (("loose",.0193367291344),("piloted",.00199126338987)):
        inp = work/(name+".inp")
        shutil.copyfile(DATA/inp.name,inp)
        payload = read(inp)
        def section(tag):
            return payload.split(tag+"\n",1)[1].split("\n*",1)[0]
        nodes = np.fromstring(section("*NODE,NSET=NALL").replace(","," "),sep=" ").reshape(-1,4)
        elements = np.fromstring(section("*ELEMENT,TYPE=C3D10,ELSET=BODY").replace(","," "),sep=" ",dtype=int).reshape(-1,11)
        require(np.array_equal(nodes[:,0],np.arange(1,len(nodes)+1)) and
                np.array_equal(elements[:,0],np.arange(1,len(elements)+1)),"node ordering")
        xyz, el = nodes[:,1:], elements[:,1:]
        if mesh is None:
            mesh = xyz, el
        else:
            require(np.array_equal(mesh[0],xyz) and np.array_equal(mesh[1],el), "unequal meshes")
        held, loads, probe = pin_results.mount(xyz, first=True, clear=name=="loose")
        ordinals = np.fromstring(section("*NSET,NSET=ROOT").replace(","," "),sep=" ",dtype=int)
        require(np.array_equal(ordinals,np.where(held)[0]+1), "fixed region drift")
        stresses = np.fromstring(section("*CLOAD").replace(","," "),sep=" ").reshape(-1,3)
        forces = np.zeros_like(xyz)
        np.add.at(forces,(stresses[:,0].astype(int)-1,stresses[:,1].astype(int)-1),stresses[:,2])
        close(float(np.max(abs(forces-loads))),0.,1e-6,"load patch")
        close(float(np.linalg.norm(forces.sum(0))),200.,1e-7,"applied force")
        close(float(section("*ELASTIC").split(",")[0]),row["E_MPa"],1e-6,"Young's modulus")
        invoke(work,[ccx,"-i",name],name)
        result = mount_results.readcase((name,row,xyz,el,None,forces,held,probe),study=work)
        close(result["axial_projection_mm"],ref,ref*.02,"pin mesh baseline")
        vals[name] = {k:np.asarray(result[k]).tolist() for k in ("axial_projection_mm","volume_rel_error","imbalance_N","moment_error_Nmm",
                                              "stress_p99_MPa","stress_peak_MPa","nodes","cells","fixed","load_N")}
    ratio = vals["loose"]["axial_projection_mm"]/vals["piloted"]["axial_projection_mm"]
    require(ratio>9 and vals["loose"]["fixed"]<vals["piloted"]["fixed"],"support loss control")
    return report(dict(piloted=vals["piloted"],ratio=ratio),dict(loose=vals["loose"]),
                  "CalculiX linear static solution for the same pin mesh and 200 N ring load, comparing two support constraints.")


def release(work):
    results = {}
    for name in ("check_beni_release","check_beni_spec"):
        log = invoke(work,[sys.executable,SCRIPTS/(name+".py"),"--selftest"],name,ROOT)
        results[name] = read(log).strip().splitlines()[-1]
    return report(results,dict(selftests=["assembly, connection and clip faults","specification and illustration mismatches"]),
                  "Repository readback and embedded fault injections on the existing module films and specification.")


def cad(work):
    invoke(work,[binary("python"),"-X","utf8",SCRIPTS/"engineering_cad.py",work],"freecad")
    info = load(work/"native.json")
    require(sha(work/"thigh.FCStd")==info["cad"] and sha(work/"thigh.npz")==info["mesh"],"CAD checksum")
    require(len(info["shapes"])==len(info["order"])==9 and set(info["order"])==set(info["shapes"]),"part inventory")
    mm = info["probe_volumes_mm3"]
    require(0<mm["wall135"]<mm["wall155"]<mm["loft"] and abs(info["interference_mm3"])<1e-5 and info["displaced_mm3"]>1,
            "thickness or interference control")
    return report(dict(freecad=info["version"], volumes_mm3=mm, interface_mm3=info["interference_mm3"],
                       instances=len(info["shapes"]),facets=sum(r["facets"] for r in info["shapes"].values())),
                  dict(hatch_offset_mm=3.,intersection_mm3=info["displaced_mm3"]),
                  "Rebuilt, saved and reopened nine FreeCAD features. 1.35 mm wall is a new sensitivity case. 1.55 mm is the retained nominal.")


def lid_screen(before,after):
    def signal(img):
        a = np.asarray(img.convert("RGB"),float)
        r,g,b = a.transpose(2,0,1)
        y,x = np.nonzero((r>100)&(r>g*1.4)&(g>b*1.35))
        require(len(x)>.02*a.shape[0]*a.shape[1],"orange hatch missing")
        return np.array([np.mean(x),np.mean(y)])
    require(before.size==after.size==(960,540), "frame dimensions")
    delta = signal(after)-signal(before)
    require(delta[0]>32 and delta[1]>32, "hatch did not move in rendered pixels")
    return delta.tolist()


def preview(work, parents):
    from PIL import Image

    source = parents["cad"]
    invoke(work,[binary("blender"),"-b","--factory-startup","-noaudio","--python-exit-code","1",
                 "--python",ROOT/"blender/engineering_preview.py","--",source,work],"blender")
    meta = load(work/"render.json")
    require(meta["mesh"]==sha(source/"thigh.npz") and meta["pieces"]==load(source/"native.json")["order"],"mesh handoff")
    close(meta["lid_mm"][1]-meta["lid_mm"][0],37.,.001,"animation key")
    with Image.open(work/"assembled.png") as start, Image.open(work/"removed.png") as end:
        delta = lid_screen(start,end)
        try:
            lid_screen(start,start)
        except Rejected as e:
            require(str(e)=="hatch did not move in rendered pixels","incorrect frozen-frame result")
            reason = str(e)
        else:
            raise Rejected("duplicate frame accepted")
    return report(dict(blender=meta["blender"],engine=meta["engine"],parts=len(meta["pieces"]),travel_mm=meta["lid_mm"],shift_px=delta),
                  dict(duplicate_frame=reason),"Keyframe and rendered-pixel motion test. Orange is a diagnostic material. Two poses do not validate the full removal path.")
