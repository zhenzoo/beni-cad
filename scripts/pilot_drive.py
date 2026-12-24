from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cad"))
from engineering_paths import archive, sha
from pilot_ratio import Gear, dimensions, bending
import axis_ratio

ELECTRONICS = ROOT / "reference/engineering/drive.json"
INITIAL = ROOT / "reference/engineering/series/jump-fit.npz"
ORDER = ("Hip", "Knee", "Wheel")
RUNS = ("take20_trace", "eco05_trace", "sprint02", "sprint19", "sprint51", "follow07", "rollin02")


def read(p):
    return json.loads(Path(p).read_bytes())


def separate(name):
    spec = importlib.util.spec_from_file_location("trial_" + name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def restore_chain(folder, inertia):
    data = read(folder / "Reducer/assembly.json")
    reference = read(folder / "stack.json")
    recipe = read(inertia)
    if (recipe["input"] != sha(folder / "stack.json") or reference["check"]["sha"] != sha(folder / "BeniStudy.FCStd")
            or recipe["source"] != sha(archive() / "assembly02/pieces.json") or reference["master"] != recipe["reference"]):
        raise ValueError("inertia source")
    if set(reference["superseded"]) != {k for t in recipe["entries"].values() for k in t["replaced"]}:
        raise ValueError("stale superseded list")
    if set(reference["parts"]) != {t["instance"] for t in recipe["entries"].values()}:
        raise ValueError("incomplete exchange")
    for k, value in reference["local"].items():
        if sha(folder / k / "assembly.json") != value:
            raise ValueError("stale exchange source")
    return dict(data["layout"], assembly_update=recipe)


def revise_assembly(pieces, recipe):
    items = recipe["entries"]
    old = pieces["parts"]
    removed = [a for item in items.values() for a in item["replaced"]]
    if len(set(removed)) != len(removed) or not set(removed).issubset(old):
        raise ValueError("retired parts")
    previous = {k: old.pop(k) for k in removed}
    rows = []
    for alias, item in items.items():
        v = item["record"]
        if alias in old or min(v["rad2_mm2"], v["g"], v["cad_mm3"]) <= 0.:
            raise ValueError(("invalid replacement", alias))
        old[alias] = v
        dg = v["g"] - sum(previous[k]["g"] for k in item["replaced"])
        rows.append(dict(id=item["instance"], solver_id=alias, delta_g=dg))
    if abs(sum(t["delta_g"] for t in rows) - recipe["delta_g"]) > 1.e-6:
        raise ValueError("mass difference")
    return rows


def revise(pieces, reducer):
    if "assembly_update" in reducer:
        return revise_assembly(pieces, reducer["assembly_update"])
    changes = []
    for name, pair in reducer["inertia"].items():
        if name == "Knee_Sun":
            if abs(pair["trial"]["volume_mm3"] - pair["legacy"]["volume_mm3"]) > 1.e-6:
                raise ValueError("reused sun changed")
            continue
        for sign, side in ((1., "Left"), (-1., "Right")):
            item = name + "_" + side
            record = pieces["parts"][item]
            before, after = pair["legacy"], pair["trial"]
            if abs(before["mass_g"] - record["g"]) > 1.e-6 or abs(record["cad_mm3"] - before["volume_mm3"]) > 1.e-4:
                raise ValueError(("old part mismatch", item))
            if abs(before["local_com_mm"][1] * sign - record["mid_mm"][1]) > .01:
                raise ValueError(("origin", item))
            delta = after["mass_g"] - record["g"]
            record["g"] = after["mass_g"]
            record["mid_mm"][1] = after["local_com_mm"][1] * sign
            record["rad2_mm2"] = after["rad2_mm2"]
            record["cad_mm3"] = after["volume_mm3"]
            record["raw_mm3"] = None
            record["job"] = "Reducer"
            changes.append(dict(id=item, delta_g=delta))
    if len(changes) != 10:
        raise ValueError("both knee sets required")
    return changes


def setup(directory, reducer=None):
    mount = archive()
    sys.path.append(str(mount / "deps"))
    src = mount / "assembly02"
    model = separate("pitch_model")
    power = separate("drive_limits")
    pieces = read(src / "pieces.json")
    model.TAPE = src
    coeff = power.PROPS["Knee"]
    metadata = json.loads(str(np.load(INITIAL)["meta"]))
    if sha(src / "pieces.json") != metadata["model"] or sha(ELECTRONICS) != metadata["hardware"]:
        raise ValueError("solver reference changed")
    changes = []
    if reducer is not None:
        directory.mkdir(parents=True, exist_ok=True)
        changes = revise(pieces, reducer)
        model.TAPE = directory
        (directory / "pieces.json").write_text(json.dumps(pieces, ensure_ascii=False, allow_nan=False), "utf8")
        if "assembly_update" in reducer:
            update = reducer["assembly_update"]
            total = model.reduce_parts("standard")["base_kg"]
            if update["pose_rad"] != [model.H, model.K] or abs(1000. * total - update["mass_g"]["proposed"]) > 1.e-5:
                raise ValueError(("kinematic origin or mass", total, model.H, model.K))
        g = Gear()
        design = reducer["layout"]["gear"]
        if design["annulus"] != g.annulus or design["step"] != g.step or design["ratio"] != float(g.ratio):
            raise ValueError("tooth data not from reducer")
        model.RATIO, model.ZR, model.ZP = float(g.ratio), g.annulus, g.step
        power.PROPS["Knee"] = (*coeff[:5], float(g.ratio), *coeff[6:])
    if model.RATIO != power.PROPS["Knee"][5]:
        raise ValueError("inconsistent motor and transmission")
    return model, power, power.RecordedDrive(read(ELECTRONICS)), changes


def components(series, config, model, target_mass):
    from trajectory_check import batch
    f, radius, mass = model.model(config["tire"], target_mass)
    q, v, a = [series[k] for k in ("q", "v", "a")]
    states = batch(f, q, v, a)
    if not all(np.isfinite(y).all() for y in states.values()):
        raise ValueError("inverse dynamics diverged")
    demand = np.max(abs(states["tau"]), axis=1)
    if np.max(abs(states["rate"] - series["rate"])) > 1.e-8:
        raise ValueError("motion should be held fixed")
    air = series.get("air")
    ft = states["wrench"]
    data = dict(kg=mass["total_kg"], peak_torque_Nm=demand.tolist(), speed_rad_s=np.max(abs(states["rate"]), axis=1).tolist(),
                knee_motor_peak_rad_s=float(np.max(abs(states["rate"][1])) * model.RATIO),
                peak_kinetic_J=float(states["T"].max()), peak_cg_z_m=float(states["cog"][1].max()),
                max_tread_bottom_m=float((q[1] - radius).max()), residual_pitch_Nm=float(np.max(abs(ft[2]))),
                knee_URDF_margin_Nm=float(model.THR[1] - demand[1]), flexion_deg=np.degrees([q[4].min(), q[4].max()]).tolist())
    if air is not None:
        active = np.asarray(air, bool)
        data["flight_force_residual_N"] = float(np.max(np.linalg.norm(ft[:2, active], axis=0)))
        data["airtime_s"] = float(np.ptp(series["t"][active]))
    return data, states


def electrical(module, hw, series, spec, states):
    params = dict(temp=spec["temp"], ocv=spec["voltage"], field=spec["field"], cell=spec["cell"],
                  aux=spec["load"], bus_temp=spec["bus_temp"])
    logs, reasons = [], Counter()
    for v, tau in zip(states["rate"].T, states["tau"].T, strict=True):
        cmd = dict(zip(ORDER, zip(v.tolist(), tau.tolist()), strict=True))
        p = module.operating(hw, cmd, **params)
        ch = p["channels"]
        if len(ch) != 6 or p["iterations"] >= 99:
            raise ValueError(("power equilibrium", cmd, p["faults"]))
        reasons.update(p["faults"])
        expected = sum(s["dc_W"] + s["dc_A"] * (p["bus_V"] - s["dc_V"]) for s in ch.values()) + params["aux"]
        residual = abs(p["pack_A"] * params["ocv"] - expected - p["pack_loss_W"])
        if residual > .0001:
            raise ValueError(("supply power", residual))
        knee = ch["Left_Knee"]
        logs.append([p["pack_A"], p["bus_V"], knee["iq"], knee["phase_margin"], residual, knee["winding_W"],
                     min(q["phase_margin"] for q in ch.values())])
    ts = series["t"]
    data = np.array(logs)
    amps, bus, phase, margin, error, heating, all_margins = data.T
    if not np.isfinite(data).all() or np.any(np.diff(ts) <= 0):
        raise ValueError("non-finite measurements")
    integral = np.trapezoid
    motor = module.motor(hw, "Knee", field=params["field"], temp=params["temp"])
    peak = int(amps.argmax())
    result = dict(pack_A=float(amps.max()), minimum_pack_A=float(amps.min()), pack_peak_s=float(ts[peak]),
                  min_bus_V=float(bus.min()), peak_phase_A=float(abs(phase).max()),
                  phase_reserve_V=float(margin.min()), six_channel_voltage_reserve_V=float(all_margins.min()),
                  model_iq_peak_limit_A=float(motor["peak"]), over15_ms=float(integral((amps > 15.).astype(float), ts) * 1.e3),
                  copper_J_per_knee=float(integral(heating, ts)), issues=dict(reasons), source_balance_W=float(error.max()))
    return result, data, params


def same_track(trial, name, result, series, config, common):
    model, power, hw, _ = trial
    m, states = components(series, config, model, 1.8 if name == "sprint19" else None)
    p, trace, conditions = electrical(power, hw, series, common, states)
    m["electrical"] = p
    if model.RATIO == axis_ratio.RATIO:
        quantitative = {k: float(np.max(abs(states[k] - series[k]))) for k in ("wrench", "tau", "T", "rate")}
        quantitative.update(battery=float(np.max(abs(trace[:, 0] - series["I"]))),
                            reported_peak=float(abs(result["energy"]["peak_A"] - p["pack_A"])))
        if max(quantitative.values()) > 1.e-6:
            raise ValueError((name, "baseline", quantitative))
        m["reproduced_error"] = quantitative
    else:
        g = Gear()
        w = dimensions(g)
        m["lewis_screen"] = {str(count): bending(g, w["input_mm"], w["output_mm"], m["peak_torque_Nm"][1],
                                                efficiency=power.PROPS["Knee"][6], load_paths=count) for count in (1, 2, 4)}
    return m, conditions, states, trace


def compare(target, reducer, cases=RUNS):
    root = archive() / "assembly02"
    files = read(root / "trajectories.json")
    records = read(root / "motion_audit.json")
    first = setup(target)
    variant = setup(target, reducer)
    comparison = {}
    plots = {}
    for name in cases:
        path = root / (name + ".npz")
        if sha(path) != files["files"][name]:
            raise ValueError(("trajectory hash", name))
        z = dict(np.load(path))
        spec = read(root / (name + ".json"))
        conditions = spec["inputs"] if "inputs" in spec else read(root / (name.split("_")[0] + ".json"))["spec"]
        rec = records["run"][name]
        old, opts, a, t0 = same_track(first, name, rec, z, spec, conditions)
        new, opts2, b, t1 = same_track(variant, name, rec, z, spec, conditions)
        if opts != opts2:
            raise ValueError("unequal operating assumptions")
        comparison[name] = dict(tire=spec["tire"], samples=len(z["t"]), input_sha=files["files"][name],
                                assumptions=opts, legacy=old, candidate=new)
        plots[name] = np.column_stack([z["t"], a["tau"][1], b["tau"][1], a["rate"][1], t0[:, 0], t1[:, 0],
                                       t0[:, 2], t1[:, 2], t0[:, 3], t1[:, 3], a["wrench"][2], b["wrench"][2]])
        print(name, len(z["t"]), old["electrical"]["pack_A"], new["electrical"]["pack_A"],
              new["electrical"]["issues"], new["residual_pitch_Nm"], flush=True)
    np.savez_compressed(target / "drive.npz", **plots)
    return dict(order=ORDER, source=sha(root / "pieces.json"), hardware=sha(ELECTRONICS),
                transmission_changes=variant[3], efficiency_assumed=variant[1].PROPS["Knee"][6], cases=comparison,
                retained_mass_override={"sprint19": 1.8},
                plot_columns=["seconds", "old_Nm", "trial_Nm", "joint_rad_s", "pack_old_A", "pack_trial_A",
                              "q_old_A", "q_trial_A", "old_margin_V", "trial_margin_V", "old_pitch_Nm", "new_pitch_Nm"],
                limits=("Complete candidate mass update. Ring assigned to core. " if "assembly_update" in reducer else
                        "Two knee reductions only. New body/optics excluded. ") +
                       "Same q,v,a, prior coils and efficiency. Prescribed motion at new inertia may not balance unaided. No hardware ratings.")
