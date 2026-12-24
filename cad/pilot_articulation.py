import math

import kinematics as kin
from pilot_common import V, Y, Part, bounds, original, separation
from pilot_reducer import retained, yawed
from pilot_stop import Stop, joint_limits, limiter, blanks


def interval(values):
    seq = list(values)
    return [min(seq), max(seq)]


def crossings(name, centre, radius):
    shape = original(name)
    x, z = centre
    obs = []
    for off in (.4, .5, .68):
        r = radius - off
        circle = Part.makeCircle(r, V(x, shape.BoundBox.Center.y, z), Y)
        points = shape.section(circle).Vertexes
        angles = sorted(math.atan2(v.Point.z - z, v.Point.x - x) for v in points)
        count = len(angles) // 2
        if len(angles) != 2 * count or not count:
            raise ValueError((name, off))
        expected = math.tau / count
        errors = [abs((b - a) % math.tau - expected) for a, b in zip(angles, angles[2:] + angles[:2])]
        if max(errors) * radius > .0001:
            raise ValueError(("pitch drift", name, max(errors)))
        obs.append(dict(radius_mm=r, teeth=count, max_spacing_error_mm=max(errors) * radius))
    if len({v["teeth"] for v in obs}) != 1:
        raise ValueError((name, "tooth widths vary"))
    return obs


def belts():
    d = kin.DRIVE
    evidence = {}
    for side in ("Left", "Right"):
        a = crossings("Hip_Pinion_" + side, d.axis, d.small)
        b = crossings("Hip_Driven_Pulley_" + side, (0., 0.), d.large)
        c = len(original("Hip_Timing_Belt_Teeth_" + side).Solids)
        ratio = b[0]["teeth"] / a[0]["teeth"]
        if ratio != 5.5 or d.ratio != ratio or c * kin.PITCH != d.loop or c != d.teeth:
            raise ValueError((side, a, b, c))
        evidence[side] = dict(pinion=a, driven=b, belt_teeth=c, input_per_output=ratio)
    lo, hi = joint_limits()
    max_err, min_bad, n, bad = 0., math.inf, 0, 0
    for sample in range(1081):
        h = lo + (hi - lo) * sample / 1080
        travel = d.travel(h)
        for index in range(d.teeth):
            arc = index * d.pitch + travel
            err = d.mesh_error(arc, h)
            wrong = d.mesh_error(arc + .5 * d.pitch, h)
            if err is not None:
                max_err, n = max(max_err, abs(err)), n + 1
            if wrong is not None:
                min_bad, bad = min(min_bad, abs(wrong)), bad + 1
    if max_err > 1.e-6 or min_bad < .99999 or min(n, bad) < d.teeth:
        raise ValueError(("phase", n, bad, min_bad, max_err))
    return dict(geometry=evidence, nominal_pitch_mm=d.pitch, belt_length_mm=d.loop,
                centre_mm=d.center, poses=1081, engaged=n, max_phase_mm=max_err, half_pitch_min_mm=min_bad,
                rejected_teeth=bad, scope="Pulley section and kinematic phase only. No slip or tooth load rating.")


def springs():
    one = {side: len(original("Knee_Coil_" + side).Solids) for side in ("Left", "Right")}
    if set(one.values()) != {1}:
        raise ValueError("spring count")
    low, high = kin.KNEE_LIMITS
    scan = [kin.closure(low + (high - low) * i / 440) for i in range(441)]
    piston = interval(c.compression for c in scan)
    clear = min(c.spring_length for c in scan) - kin.SPRING_WIRE * (kin.SPRING_TOTAL + 1)
    err = max(abs(math.dist(c.input_pin, c.output_pin) - kin.L1) for c in scan)
    margin = kin.THROW - piston[1]
    if margin <= 0 or clear <= 0 or err > .00001:
        raise ValueError("rod geometry")
    try:
        kin.closure(scan[110].knee, scan[110].compression + .25)
    except ValueError as exc:
        fault = str(exc)
        if "overconstrains" not in fault:
            raise
    else:
        raise ValueError("rod mismatch accepted")
    return dict(springs=one, poses=len(scan), knee_deg=list(map(math.degrees, (low, high))), compression_mm=piston,
                reserve_mm=margin, force_N=interval(c.force for c in scan), energy_mJ=interval(c.spring_Nmm for c in scan),
                torque_Nm=interval(c.spring_torque for c in scan), link_error_mm=err, coil_bind_clearance_mm=clear,
                turns=kin.SPRING_TOTAL, active=kin.SPRING_ACTIVE, preload_mm=kin.SPRING_PRELOAD,
                wire_mm=kin.SPRING_WIRE, coil_mm=kin.COIL_D, nominal_rate_N_mm=kin.SPRING_RATE, fault=fault)


def travel():
    g = Stop()
    lo, hi = joint_limits()
    centre = (lo + hi) / 2
    v = blanks(g)
    runs = []
    for s in (-1, 1):
        state = 0.
        for j in range(1089):
            angle = s * (j - 544) * math.pi / 360
            actual = limiter(angle, state)
            if actual is None or abs(actual) > g.free + 1.e-7 or abs(angle - actual) > g.free + 1.e-7:
                raise ValueError(("stop limit", j))
            if j and (actual - state) * s < -1.e-8:
                raise ValueError("ring reversed before contact")
            state = actual
        for t in (270., 272., 274.):
            theta = s * math.radians(t)
            ring = s * min(g.free, math.radians(t) - g.free)
            a = separation(yawed(v["lower_lug"], ring), v["static_dog"])
            c = separation(yawed(v["upper_lug"], ring), yawed(v["driven_dog"], theta))
            accepted = limiter(theta, 0.) is not None
            mark = max(a["overlap_mm3"], c["overlap_mm3"])
            if accepted != (t <= 272.) or accepted != (mark <= 1.e-6):
                raise ValueError("contact contradicts stops")
            if t == 270. and a["clearance_mm"] <= .7 or t == 272. and max(a["clearance_mm"], c["clearance_mm"]) > 1.e-6:
                raise ValueError("contact angle")
            runs.append(dict(deg=t * s, lower=a, upper=c, accepted=accepted))
    adjacent = {}
    for tag in ("floating", "stationary", "moving"):
        for k in ("Hip_Journal", "Hip_Journal_Clip", "Thigh_Hip_Shoulder", "Thigh_Hip_Dust_Seal",
                  "Hip_Flange_Screws", "Hip_Pulley_Shear_Dowels"):
            p = separation(v[tag], retained(k))
            if p["overlap_mm3"] > 1.e-6:
                raise ValueError((tag, k))
            adjacent[tag + "/" + k] = p["clearance_mm"]
    return dict(poses_per_direction=1089, neutral_deg=math.degrees(centre), stop_to_stop_deg=math.degrees(g.span),
                range_reference_deg=list(map(math.degrees, (lo, hi))), margins_deg=math.degrees((g.span - hi + lo) / 2),
                angular_examples=runs, neutral_blank_clearance_mm=adjacent, nominal_axial_clearance_mm=g.gap_axial,
                scope="Left stack. Floating ring, two faces. Neither cable travel nor stop impact certified.")


def drive_parts():
    geom = {}
    for stage, part, coil in (("Hip", "Hip_Rotor_Magnets", "Hip_Drive_Winding"),
                              ("Knee", "Knee_Rotor_Magnets", "Knee_Motor_Copper_Stator"),
                              ("Wheel", "Wheel_Hub_Rotor_Magnets", "Wheel_Hub_Motor_Core"),
                              ("Yaw", "Head_Yaw_Magnets", None)):
        magnets = original(part + ("_Left" if coil else ""))
        coils = len(original(coil + "_Left").Solids) if coil else sum(
            len(original("Head_Yaw_Winding_%02d" % i).Solids) for i in range(1, 13))
        p, q = bounds(magnets)
        normal = 1 if coil else 2
        diam = q[0] - p[0]
        depth = q[normal] - p[normal]
        geom[stage] = dict(id=part, magnets=len(magnets.Solids), coil_solids=coils,
                           magnet_axial_mm=depth, magnet_span_x_mm=diam)
    if any(geom[x]["magnets"] % 2 or geom[x]["coil_solids"] % 3 for x in geom):
        raise ValueError(("pole or coil count", geom))
    return dict(motor=geom, belt=belts(), spring=springs(), limit=travel())
