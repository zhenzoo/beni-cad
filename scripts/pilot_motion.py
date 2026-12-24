import argparse
import json
from pathlib import Path
import shutil
import tempfile

import numpy as np
from scipy.interpolate import CubicHermiteSpline
from scipy.optimize import brentq

from pilot_drive import ROOT, archive, read, restore_chain, compare, setup, separate, electrical, sha

PARTS = ROOT / "deliveries/prototype/mechanics"
ORIGINAL = PARTS / "motion"
BROWSER = ROOT / "docs/assets/beni-evidence/motion.js"
CASES = {
    "before": ("low79", 20, "low66", "eco05"),
    "lower": ("eco80", 20, "low79", "eco05"),
    "switch": ("guard82", 20, "low79", "eco05"),
    "hot": ("hot84a", 20, "guard82", "eco05"),
    "brake": ("hot84b", 20, "hot84a", "eco05"),
    "margin": ("hot85c", 20, "hot84b", "eco05"),
    "air": ("air87c", 20, "hot84b", "eco05"),
    "nominal": ("slim80", 21, "slim63", "eco05"),
    "edge": ("edge82", 21.5, "edge65", "eco05"),
    "reserve": ("guardEdge83", 21.5, "edge82", "eco05"),
    "higher": ("two82", 22, "edge82", "eco05"),
    "control": ("high82", 25, "high62", "take20")
}
LEVELS = (1800, 7200)


def save(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n", "utf8")


def collect(work, out):
    if out.exists():
        raise FileExistsError(out)
    out.mkdir(parents=True)
    entries = {}
    for key, (source, cm, init, case) in CASES.items():
        raw = work / source
        packet = out / key
        packet.mkdir()
        rec = read(raw / "decision.json")
        shutil.copyfile(raw / "decision.json", packet / "decision.json")
        if rec["converged"]:
            config = read(raw / "motion.json")
            if config["source"] != sha(raw / "pieces.json"):
                raise ValueError((key, "mass input"))
            for name in ("motion.npz", "motion.json"):
                shutil.copyfile(raw / name, packet / name)
        seed = work / init / "motion.npz"
        source_name = next((k for k, v in CASES.items() if v[0] == init), None)
        if not source_name:
            shutil.copyfile(seed, packet / "seed.npz")
        entries[key] = dict(case=case, seed=source_name or "seed", seed_sha=sha(seed),
                            inputs={f.name: sha(f) for f in sorted(packet.iterdir())},
                            parts=sha(raw / "pieces.json"), height_cm=cm)
    save(out / "sources.json", entries)


def inputs(path, key, work):
    entry = read(path / "sources.json")[key]
    section = path / key
    for name, digest in entry["inputs"].items():
        if sha(section / name) != digest:
            raise ValueError((key, "trajectory source", name))
    seed = section / "seed.npz" if entry["seed"] == "seed" else path / entry["seed"] / "motion.npz"
    if sha(seed) != entry["seed_sha"] or entry["parts"] != sha(work / "pieces.json"):
        raise ValueError((key, "candidate inertia or seed"))
    d = read(section / "decision.json")
    cm = CASES[key][1]
    if entry["height_cm"] != cm or abs(d.get("goal_m", d.get("goal")) * 100. - cm) > 1.e-6:
        raise ValueError((key, "goal"))
    if not d["converged"]:
        if key not in ("higher", "hot") or d["status"] not in ("Infeasible_Problem_Detected", "Maximum_Iterations_Exceeded", "Restoration_Failed", "Error_In_Step_Computation"):
            raise ValueError((key, d["status"]))
        return d, None, seed
    s = read(section / "motion.json")
    if d["status"] != "Solve_Succeeded" or d["primal"][-1] >= .0001 or s["source"] != entry["parts"]:
        raise ValueError((key, "primal or model"))
    if s.get("guard") != d.get("guard"):
        raise ValueError("power constraint")
    for field, value in (("voltage", "ocv"), ("cell", "cell"), ("load", "aux"), ("field", "field"),
                         ("temp", "temp"), ("bus_temp", "bus_temp")):
        if s["spec"][field] != d["assumptions"][value]:
            raise ValueError((key, field))
    with np.load(section / "motion.npz") as raw:
        if not raw["valid"] or np.any(np.diff(raw["t"]) <= 0.) or raw["residue"][-1] != d["primal"][-1]:
            raise ValueError((key, "trajectory timebase"))
        if not (0 < raw["liftoff"] < raw["apex"] < raw["landing"] < len(raw["t"])):
            raise ValueError((key, "phase order"))
        height = raw["q"][1, int(raw["apex"])] - raw["r"]
        if abs(height - s["goal"]) > .00001 or abs(height - .01 * cm) > .00001:
            raise ValueError((key, "tread"))
    return d, s, seed


def extra_times(native, time, v, flight):
    spline = CubicHermiteSpline(native["t"], native["q"], native["v"], axis=1)
    support = np.ones(len(time), bool)
    support[flight] = False
    from_q = lambda t: spline(t, 1)
    rates = (lambda x: x[3], lambda x: x[4], lambda x: x[5] - x[2] - x[3] - x[4])
    events = []
    for channel, get in enumerate(rates):
        y = get(v)
        for i in np.flatnonzero((y[1:] * y[:-1] <= 0.) & (y[1:] != y[:-1]) & support[1:] & support[:-1]):
            t = brentq(lambda t: get(from_q(t)), time[i], time[i+1], xtol=1.e-13)
            events.append((t, channel))
    knots = native["t"]
    boundaries = np.r_[knots[:int(native["liftoff"])+1], knots[int(native["landing"]):]]
    delta = 1.e-8
    offsets = np.unique(np.array([x + dt for x in [*boundaries, *(i[0] for i in events)] for dt in (-delta, delta)]))
    keep = (offsets > time[0]) & (offsets < time[-1]) & ((offsets < time[flight.start]) | (offsets > time[flight.stop-1]))
    return offsets[keep], spline, events


def measures(states, log, q, t, flight, radius, tc, spec):
    w, tau, rate = [states[k] for k in ("wrench", "tau", "rate")]
    support = np.ones(len(t), bool)
    support[flight] = False
    st = w[:, support]
    start, end = flight.start, flight.stop - 1
    z = states["cog"][1, flight]
    v0 = states["cg_v"][:, start]
    dt = t[flight] - t[start]
    return dict(height_mm=float((q[1] - radius).max() * 1000), samples=len(t),
                com_rise_mm=float(np.max(z - z[0])) * 1000., liftoff_s=float(t[start]), landing_s=float(t[end]),
                velocity_m_s=v0.tolist(), com_flight_error_mm=float(np.max(abs(z-z[0]-v0[1]*dt+.5*tc.G*dt*dt))) * 1000.,
                knee_torque_Nm=float(np.max(abs(tau[1]))), peak_kinetic_J=float(states["T"].max()),
                torque_margin_Nm=(tc.THR - np.max(abs(tau), axis=1)).tolist(),
                velocity_margin_rad_s=(tc.VEL - np.max(abs(rate), axis=1)).tolist(),
                pitch_residual_Nm=float(abs(w[2]).max()), flight_force_N=float(np.max(np.linalg.norm(w[:2, flight], axis=0))),
                normal_N=[float(st[1].min()), float(st[1].max())],
                friction_margin_N=float((spec["mu"] * st[1] - abs(st[0])).min()),
                e_pack_J=float(np.trapezoid(log[:, 0] * spec["voltage"], t)))


def objection(run, spec, motion):
    out = []
    for name, test in (("bus", run["pack_A"] > spec["limit"]), ("15A", run["pack_A"] > 15.),
                       ("backfeed", run["minimum_pack_A"] < 0.), ("phase", run["six_channel_voltage_reserve_V"] < 0.),
                       ("contact", motion["normal_N"][0] < 0.), ("slip", motion["friction_margin_N"] < 0.),
                       ("torque", min(motion["torque_margin_Nm"]) < 0.), ("speed", min(motion["velocity_margin_rad_s"]) < 0.),
                       ("drive", bool(run["issues"]))):
        if test:
            out.append(name)
    return out


def run_case(trial, path, key, work, curves):
    model, power, hw, _ = trial
    d, cfg, seed = inputs(path, key, work)
    if cfg is None:
        return {"decision": d, "tested_hardware": False}
    tc = separate("trajectory_check")
    tc.model, tc.TAPE = model.model, path / key
    spec = cfg["spec"]
    record = {}
    for hz in (*LEVELS, 14400) if key == "air" else LEVELS:
        q, v, a, t, flight, correction, _, solver, radius, mass = tc.sample("motion", hz=hz)
        if abs(mass["base_kg"] - cfg["kg"]) > 1.e-8 or abs(mass["density_scale"] - 1.) > 1.e-9:
            raise ValueError((key, "mass override"))
        states = tc.batch(solver, q, v, a)
        nominal, log, params = electrical(power, hw, dict(t=t), spec, states)
        physical = measures(states, log, q, t, flight, radius, tc, spec)
        record[str(hz)] = dict(motion=physical, power=nominal)
        if hz == LEVELS[0]:
            if any(abs(d["power"][k] - nominal[k]) > 1.e-7 for k in ("pack_A", "min_bus_V", "peak_phase_A", "copper_J_per_knee")):
                raise ValueError((key, "saved power"))
            if abs(physical["height_mm"] / 1000. - d["max_tread_bottom_m"]) > 1.e-7:
                raise ValueError((key, "saved height"))
    with np.load(path / key / "motion.npz") as raw:
        extra, spline, events = extra_times(raw, t, v, flight)
    off_grid = tc.batch(solver, *[spline(extra, n) for n in range(3)])
    idx = np.argsort(np.r_[t, extra])
    t2 = np.r_[t, extra][idx]
    series = {name: np.hstack([states[name], off_grid[name]])[:, idx] for name in ("tau", "rate")}
    h = np.r_[q[1], spline(extra)[1]][idx] - radius
    def curve(ds):
        result, data, assumptions = electrical(power, hw, dict(t=t2), ds, series)
        valid = objection(result, ds, physical)
        return dict(metrics=result, reject=valid, conditions=assumptions), data
    base, raw_curve = curve(spec)
    corners = {}
    for voltage in (15.95, 14.4):
        for cell in (.017, .022):
            test = dict(spec, voltage=voltage, cell=cell)
            point = "%.2fV-%02dmOhm" % (voltage, round(cell * 1000))
            corners[point] = base if spec == test else curve(test)[0]
    hot_spec = dict(spec, voltage=14.4, cell=.021, temp=65.)
    try:
        warm, _ = curve(hot_spec)
    except ValueError as exc:
        fault = exc.args[0]
        if not isinstance(fault, tuple) or fault[0] != "power equilibrium" or fault[2] != ["DC_equilibrium_unavailable"]:
            raise
        demand = fault[1]
        index = np.flatnonzero(np.logical_and.reduce([series[name][i] == demand[axis][k]
                                for k, name in enumerate(("rate", "tau"))
                                for i, axis in enumerate(("Hip", "Knee", "Wheel"))]))
        if len(index) != 1:
            raise ValueError("unresolved power failure interval") from exc
        outputs = {k: power.load(power.motor(hw, k, hot_spec["field"], hot_spec["temp"]), *v)["dc_W"]
                   for k, v in demand.items()}
        r = power.hardware(hw)["pack"] + 4. * hot_spec["cell"]
        load = 2. * sum(outputs.values()) + hot_spec["load"]
        open_voltage = hot_spec["voltage"]
        available = 15. * (open_voltage - 15. * r)
        if 2. * r * 15. >= open_voltage or load <= available:
            raise ValueError("inconclusive demand bound") from exc
        warm = dict(metrics=None, reject=["DC_equilibrium_unavailable", "power_above_15A_budget"],
                    conditions=hot_spec, time_s=float(t2[index[0]]), shaft=demand, watts_per_side=outputs,
                    required_W=load, source_at_15A_W=available, pack_ohm=r)
    power_rows = raw_curve[:, 0]
    if base["metrics"]["pack_A"] + 1.e-8 < nominal["pack_A"]:
        raise ValueError("event probing lost samples")
    grid = np.array_split(np.arange(len(t2)), 290)
    keep = {int(np.argmax(power_rows)), int(np.argmax(h))}
    for block in grid:
        keep.update(int(block[i]) for i in (np.argmax(power_rows[block]), np.argmin(power_rows[block])))
    keep.update(np.flatnonzero((t2 > .291) & (t2 < .312)))
    times = np.array(sorted(keep))
    curves[key] = np.column_stack([t2, power_rows, h * 1000., series["rate"][1], raw_curve[:, 1]])[times].round(7).tolist()
    segment = [(float(ti), n) for ti, n in events if n == 1 and .28 < ti < .33]
    passage = []
    for ti, _ in segment:
        ids = [np.argmin(abs(t2 - ti - direction * 1.e-8)) for direction in (-1., 1.)]
        if series["rate"][1, ids[0]] * series["rate"][1, ids[1]] >= 0.:
            raise ValueError("knee sign")
        passage.append(dict(time_s=ti, current_A=power_rows[ids].tolist(), knee_torque_Nm=series["tau"][1, ids].tolist()))
    print(key, "peak", base["metrics"]["pack_A"], "cold", corners["14.40V-22mOhm"]["metrics"]["pack_A"], base["reject"], flush=True)
    return dict(decision=d, input=cfg, replay=record, switches=passage, additional_samples=len(extra), with_events=base,
                corners=corners, warm=warm, tested_hardware=False)


def check(data):
    series = data["jump"]
    if set(series) != set(CASES):
        raise ValueError("missing trial")
    for key, record in series.items():
        if record["tested_hardware"] is not False:
            raise ValueError("simulation only")
        if not record["decision"]["converged"]:
            if key not in ("higher", "hot") or set(record) != {"decision", "tested_hardware"}:
                raise ValueError("failed solver reported metrics")
            continue
        for name, corner in [("with_events", record["with_events"]), ("warm", record["warm"]), *record["corners"].items()]:
            if corner["metrics"] is None:
                if (name != "warm" or corner["reject"] != ["DC_equilibrium_unavailable", "power_above_15A_budget"]
                        or corner["required_W"] <= corner["source_at_15A_W"]
                        or abs(corner["source_at_15A_W"] - 15. * (corner["conditions"]["voltage"] - 15. * corner["pack_ohm"])) > 1.e-7
                        or abs(corner["required_W"] - 2. * sum(corner["watts_per_side"].values()) - corner["conditions"]["load"]) > 1.e-7):
                    raise ValueError("failed equilibrium")
                continue
            actual = objection(corner["metrics"], record["input"]["spec"], record["replay"]["7200"]["motion"])
            if actual != corner["reject"]:
                raise ValueError("incorrect verdict " + key + "/" + name)
        if record["replay"]["7200"]["motion"]["com_flight_error_mm"] > .001:
            raise ValueError("ballistic closure")
    guarded = series["switch"]
    air = series["air"]
    if (not air["input"]["flight"] or air["input"]["spec"]["temp"] != 65.
            or any(x["reject"] for x in [air["warm"], air["with_events"], *air["corners"].values()])
            or len(air["corners"]) != 4 or air["replay"]["14400"]["power"]["pack_A"] >= air["input"]["spec"]["limit"]):
        raise ValueError("unverified landing or flight revision")
    hold = series["brake"]
    if (hold["decision"]["power"]["pack_A"] >= hold["input"]["spec"]["limit"] or not hold["input"]["landing"]
            or hold["replay"]["7200"]["power"]["pack_A"] <= hold["input"]["spec"]["limit"]):
        raise ValueError("temporal counterexample")
    if series["control"]["warm"]["metrics"] is not None:
        raise ValueError("missing supply counterexample")
    if "15A" not in guarded["warm"]["reject"]:
        raise ValueError("warm winding control")
    if len(guarded["corners"]) != 4 or any(v["reject"] for v in guarded["corners"].values()):
        raise ValueError("corner not covered")
    if not all("bus" in series[k]["with_events"]["reject"] for k in ("before", "lower", "hot", "brake")):
        raise ValueError("directional counterexample")
    if series["reserve"]["with_events"]["metrics"]["pack_A"] >= series["edge"]["with_events"]["metrics"]["pack_A"]:
        raise ValueError("unresolved edge peak")
    if "15A" not in series["edge"]["with_events"]["reject"] or "15A" not in series["control"]["with_events"]["reject"]:
        raise ValueError("high motion control")
    if not series["nominal"]["corners"]["14.40V-22mOhm"]["reject"]:
        raise ValueError("weak pack control")
    if guarded["with_events"]["metrics"]["pack_A"] >= series["before"]["with_events"]["metrics"]["pack_A"]:
        raise ValueError("improvement lost")
    traces = data["same_track"]["cases"]
    if len(traces) != 7 or traces["eco05_trace"]["candidate"]["electrical"]["minimum_pack_A"] >= 0.:
        raise ValueError("unchanged trace regression")


def selftest(data):
    from copy import deepcopy
    changes = [
        ("with_events", "pack_A", 16., "incorrect verdict"),
        ("with_events", "minimum_pack_A", -.2, "incorrect verdict"),
        ("with_events", "six_channel_voltage_reserve_V", -.2, "incorrect verdict"),
        ("with_events", "pack_A", float(data["jump"]["before"]["with_events"]["metrics"]["pack_A"]), "incorrect verdict"),
        ("trial", "tested_hardware", True, "simulation only"),
        ("trial", "corners", {}, "corner not covered"),
    ]
    rejected = []
    for scope, name, changed, reason in changes:
        bad = deepcopy(data)
        region = bad["jump"]["switch"]
        target = region if scope == "trial" else region[scope]["metrics"]
        if target[name] == changed:
            raise ValueError("unchanged injection")
        target[name] = changed
        try:
            check(bad)
        except ValueError as exc:
            if not str(exc).startswith(reason):
                raise
            rejected.append(dict(field=name, failure=str(exc)))
        else:
            raise ValueError(("accepted mutation", name))
    return rejected


def evaluate(folder):
    with tempfile.TemporaryDirectory(prefix="beni-jump-") as place:
        work = Path(place)
        revision = restore_chain(PARTS, PARTS / "checks/inertia.json")
        original = compare(work, revision)
        trial = setup(work, revision)
        curves = {}
        results = {k: run_case(trial, folder, k, work, curves) for k in CASES}
        data = dict(same_track=original, jump=results, inertia=sha(PARTS / "checks/inertia.json"),
                    sources=sha(folder / "sources.json"), tested_hardware=False, curve_columns=["s", "A", "mm", "rad_s", "V"])
        check(data)
        data["reject_tests"] = selftest(data)
        return data, curves


def preview(data, curves):
    take = {"jump": data["jump"], "curves": curves, "fixed": data["same_track"]["cases"]}
    return "window.BeniMotion=" + json.dumps(take, allow_nan=False, ensure_ascii=False, separators=(",", ":")) + ";\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--folder", type=Path, default=ORIGINAL)
    parser.add_argument("--browser", type=Path, default=BROWSER)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--solve", choices=CASES)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.collect:
        collect(args.collect, args.folder)
    if args.solve:
        from pilot_jump import solve
        if not args.out or args.out.exists():
            raise ValueError("new output directory required")
        revision = restore_chain(PARTS, PARTS / "checks/inertia.json")
        setup(args.out, revision)
        record, config, seed = inputs(args.folder, args.solve, args.out)
        spec = config["spec"] if config else record["spec"]
        guard = record.get("guard") or {}
        landing = (config or {}).get("landing", {})
        flight = (config or {}).get("flight", {})
        solve(args.out, revision, CASES[args.solve][-1], seed, target=CASES[args.solve][1] * .01,
              limit=spec["limit"], voltage=spec["voltage"], cell=spec["cell"], exact=record["exact_hessian"],
              guard=guard.get("nodes", ()), buffer=guard.get("reserve_W", 1.5), coil_temp=spec["temp"],
              landing=landing.get("nodes", ()), landing_buffer=landing.get("reserve_W", 2.4),
              global_buffer=(config or {}).get("reserve_W", 0.),
              flight=flight.get("nodes", ()), flight_buffer=flight.get("reserve_W", 1.8))
        return
    data, charts = evaluate(args.folder)
    drive = preview(data, charts)
    path = args.folder / "screen.json"
    if args.write:
        save(path, data)
        args.browser.write_text(drive, encoding="utf8")
    if read(path) != json.loads(json.dumps(data)) or args.browser.read_text("utf8") != drive:
        raise ValueError("replay diverges from published numbers")
    print("motion replay, event tests, power corners and publication agree")


if __name__ == "__main__":
    main()
