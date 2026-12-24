from pathlib import Path

import numpy as np

from pilot_drive import archive, read, setup, separate, electrical, json


def coupled(work, reducer, settings, scale=1.7):
    pm, dl, recorded, changes = setup(work, reducer)
    engine = separate("flight_path")
    check = separate("trajectory_check")
    for m in (engine, check):
        m.model, m.start, m.operating = pm.model, pm.start, dl.operating
        m.motor, m.hardware, m.TAPE = dl.motor, dl.hardware, work
    if reducer and "stand_top_mm" in reducer:
        ref = reducer["stand_top_mm"]
        def pose(tire, nominal, speed, height):
            extent = pm.model(tire, nominal)[2]["high_mm"]
            if not 0. < ref <= extent:
                raise ValueError("stand datum")
            return pm.start(tire, nominal, speed, height=height+(extent-ref)*.001)
        engine.start = pose
    rig = engine.Setup(**{**settings["spec"], "modelled": recorded})
    plan = engine.Route(rig, None, settings["tire"], settings["goal"], settings["initial"], scale)
    if not (-.636 <= plan.origin[3] <= 1.49 and pm.KNEE_LIMITS[0]+.014 <= plan.origin[4] <= pm.KNEE_LIMITS[1]-.02):
        raise ValueError("stand outside operating angles")
    if rig.summary()[1]["ratio"] != 6.:
        raise ValueError("ratio did not reach NLP")
    settings["kg"] = plan.machine["total_kg"]
    return plan, dl, recorded, check, changes


def direction_budget(plan, knots, buffer, landing=False, flight=False):
    import casadi as ca
    q, v, a, _, _ = plan.var
    info = plan.setup.summary()[1]
    left, right = (plan.last, plan.touch) if flight else ((plan.touch, plan.n - 1) if landing else (0, plan.last))
    if not knots or min(knots) < left or max(knots) >= right:
        raise ValueError("guard outside loaded intervals")
    cols = list(knots)
    nxt = [i + 1 for i in cols]
    width = ca.repmat(ca.DM(plan.during[cols]).T, 6, 1)
    if flight:
        width = width * plan.var[3]
    for step in (0., .2, .4, .5, .6, .8, 1.):
        dt = width * step
        acc = (1. - step) * a[:, cols] + step * a[:, nxt]
        pos = q[:, cols] + dt * v[:, cols] + dt**2 * (a[:, cols] / 3. + acc / 6.)
        vel = v[:, cols] + dt * (a[:, cols] + acc) / 2.
        state = plan.sim.map(len(cols))(q=pos, v=vel, a=acc)
        power = plan.circuit.map(len(cols))(tau=state["tau"], rate=state["rate"])
        if landing or flight:
            plan.o.subject_to(power["watts"] <= plan.maxpower - buffer)
            continue
        i = state["tau"][1, :] / info["output_kt"]
        emf = state["rate"][1, :] * info["pairs"] * info["ratio"] * info["lambda_Wb"]
        branch = 1.5 * i * (emf + i * info["path_ohm"]) + .0378 * ca.sqrt(i*i + .01) + .31
        both = power["watts"] + 2. * (branch - power["branch"][1, :])
        plan.o.subject_to(both <= plan.maxpower - buffer)


def pitch_budget(plan, knots, allowance):
    import casadi as ca
    q, v, a, _, _ = plan.var
    cols = list(knots)
    if len(set(cols)) != len(cols) or not 0 < allowance <= .031 or any(
            i < 0 or i >= plan.n - 1 or plan.last <= i < plan.touch for i in cols):
        raise ValueError("invalid ground intervals")
    nxt = [i + 1 for i in cols]
    interval = ca.repmat(ca.DM(plan.during[cols]).T, 6, 1)
    fn = plan.sim.map(len(cols))
    for fraction in (.245, .5, .755):
        dt = interval * fraction
        acc = (1. - fraction) * a[:, cols] + fraction * a[:, nxt]
        pos = q[:, cols] + dt * v[:, cols] + dt**2 * (a[:, cols] / 3. + acc / 6.)
        vel = v[:, cols] + dt * (a[:, cols] + acc) / 2.
        moment = fn(q=pos, v=vel, a=acc)["wrench"][2, :]
        plan.o.subject_to(plan.o.bounded(-allowance, moment, allowance))


def solve(directory, reducer, case, seed, target=None, limit=None, level=1.7, regeneration_floor=None, exact=False, voltage=None, cell=None, guard=(), buffer=1.5, coil_temp=None, landing=(), landing_buffer=2.4, global_buffer=0., flight=(), flight_buffer=1.8, pitch=(), allowance=.024, maximize=False):
    import time
    start = time.monotonic()
    original = archive() / "assembly02"
    config = read(original / (case + ".json"))
    if target is not None:
        config["goal"] = target
    if limit is not None:
        config["spec"]["limit"] = limit
    for name, value in (("voltage", voltage), ("cell", cell), ("temp", coil_temp)):
        if value is not None:
            config["spec"][name] = value
    plan, dl, hw, tc, edits = coupled(directory, reducer, config, level)
    if global_buffer:
        if not 0. < global_buffer < plan.maxpower:
            raise ValueError("invalid power reserve")
        plan.maxpower -= global_buffer
        config["reserve_W"] = global_buffer
    plan.build(electrical=True, target=not maximize)
    qv, vv, av, _, _ = plan.var
    if guard:
        direction_budget(plan, guard, buffer)
        config["guard"] = {"nodes": list(guard), "reserve_W": buffer, "axis": "Knee"}
    if landing:
        direction_budget(plan, landing, landing_buffer, True)
        config["landing"] = {"nodes": list(landing), "reserve_W": landing_buffer}
    if flight:
        direction_budget(plan, flight, flight_buffer, flight=True)
        config["flight"] = {"nodes": list(flight), "reserve_W": flight_buffer}
    if pitch:
        pitch_budget(plan, pitch, allowance)
        config["pitch"] = {"nodes": list(pitch), "bound_Nm": allowance}
    if regeneration_floor is not None:
        q = plan.sim.map(plan.n)(q=qv, v=vv, a=av)
        watts = plan.circuit.map(plan.n)(rate=q["rate"], tau=q["tau"])["watts"]
        plan.o.subject_to(watts >= regeneration_floor)
    if exact:
        plan.o.solver("ipopt", {"print_time": False, "expand": True, "detect_simple_bounds": True},
                      {"linear_solver": "mumps", "max_iter": 380, "hessian_approximation": "exact", "tol": 1.e-6,
                       "acceptable_tol": 1.e-5, "print_level": 5, "mu_strategy": "adaptive", "sb": "yes"})
    with np.load(Path(seed)) as prior:
        if not prior["valid"]:
            raise ValueError("seed not converged")
        air = float(prior["air"])
        t = plan.clock(air)
        curve = tc.CubicHermiteSpline(prior["t"], prior["q"], prior["v"], axis=1)
        same = np.array_equal(t, prior["t"])
        state = [prior[k] for k in ("q", "v", "a")] if same else [curve(t, j) for j in range(3)]
        for variable, initial in zip(plan.var, [*state, air, prior["peak"]], strict=True):
            plan.o.set_initial(variable, initial)
    try:
        choice = plan.o.solve()
    except RuntimeError:
        record = plan.o.stats()
        trajectory = record.get("iterations") or {}
        detail = trajectory.get("inf_pr") or []
        result = dict(converged=False, status=record.get("return_status"), residual=detail[-1:] or None,
                      spec=config["spec"], goal=config["goal"], steps=record.get("iter_count"), exact_hessian=exact, minimum_watts=regeneration_floor)
        (directory / "decision.json").write_text(json.dumps(result, indent=2), "utf8")
        return result
    report = choice.stats()
    q, v, a, dt, peak = [choice.value(i) for i in plan.var]
    clock = plan.clock(dt)
    res = report["iterations"]["inf_pr"]
    if not (report["success"] and report["return_status"] == "Solve_Succeeded" and res[-1] < 1.e-4):
        raise ValueError(("optimizer", report["return_status"], res[-1]))
    if maximize:
        achieved = float(q[1, plan.key] - plan.r)
        if achieved > config["goal"] + .00001 or abs(q[1].max() - plan.r - achieved) > .00001:
            raise ValueError("free apex exceeds ceiling")
        config["requested_ceiling_m"] = config["goal"]
        config["goal"] = achieved
    if abs(q[1, plan.key] - plan.r - config["goal"]) > .00001:
        raise ValueError("height not met")
    config["status"] = report["return_status"]
    config["source"] = plan.machine["source"]
    (directory / "motion.json").write_text(json.dumps(config, indent=2, ensure_ascii=False), "utf8")
    np.savez_compressed(directory / "motion.npz", t=clock, q=q, v=v, a=a, air=dt, peak=peak, valid=True,
                        liftoff=plan.last, landing=plan.touch, apex=plan.key, r=plan.r, residue=res)
    q, v, a, t, sl, correction, _, solver, radius, assembled = tc.sample("motion")
    if abs(assembled["total_kg"] - config["kg"]) > 1.e-8:
        raise ValueError("inertia drift")
    positions = tc.batch(solver, q, v, a)
    states = dict(q=q, v=v, a=a, t=t)
    power, measured, params = electrical(dl, hw, states, config["spec"], positions)
    wrench = positions["wrench"]
    resid = np.linalg.norm(wrench[:2, sl], axis=0)
    support = np.ones(len(t), bool)
    support[sl] = False
    cg = positions["cog"][1, sl]
    stance = wrench[:, support]
    max_off_plane = float(np.max(abs(wrench[2])))
    friction_violation = float((abs(stance[0]) - stance[1] * config["spec"]["mu"]).max())
    summary = dict(converged=True, status=report["return_status"], goal_m=config["goal"], steps=report["iter_count"],
                   exact_hessian=exact, nodes=len(clock), grid=len(t), flight_s=dt, primal=[res[0], res[-1]], estimated_fraction=peak,
                   sample_hz=1800, max_tread_bottom_m=float((q[1] - radius).max()), cg_rise_m=float(cg.max() - cg[0]),
                   min_vertical_support_N=float(stance[1].min()), friction_violation_N=friction_violation,
                   pitch_residual_Nm=max_off_plane, flight_residual_N=float(resid.max()), trial_mass_kg=config["kg"],
                   min_body_angle_deg=float(np.degrees(q[2]).min()), max_body_angle_deg=float(np.degrees(q[2]).max()),
                   torque_Nm=np.max(abs(positions["tau"]), axis=1).tolist(),
                   knee_rad_s=float(np.max(abs(positions["rate"][1]))), power=power, assumptions=params,
                   max_power_limit_A=config["spec"]["limit"], extra_minimum_W=regeneration_floor,
                   elapsed_s=round(time.monotonic() - start, 3), guard=config.get("guard"), tested_hardware=False)
    np.savez_compressed(directory / "resampled.npz", **states, cog=positions["cog"], rate=positions["rate"],
                        tau=positions["tau"], wrench=wrench, electrical=measured, air=(~support))
    (directory / "decision.json").write_text(json.dumps(summary, allow_nan=False, indent=2), "utf8")
    return summary
