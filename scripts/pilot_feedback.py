import math
import csv

from pilot_drive import ROOT, ORDER, read, archive, electrical, np
from rig_motion import motion_frames
import kinematics as k

BOARDS = ROOT / "deliveries/prototype/compute/peripherals"


def boards():
    with (BOARDS / "logical-lands.csv").open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    nets = {r["terminal"]: r["local_net"] for r in rows}
    if len(rows) != len(nets):
        raise ValueError("duplicate land")
    paths = read(BOARDS / "graph.json")
    channels = {}
    for prefix in ("foc_8323_", "foc_knee_", "wheel_"):
        for side in ("left", "right"):
            axis = prefix + side
            connector = [nets[axis + ".J3." + str(i)] for i in range(1, 6)]
            if connector != ["V33", "H1", "H2", "H3", "GND"]:
                raise ValueError(("J3", axis))
            for i in (1, 2, 3):
                key = f"{axis}.H{i}"
                pair = (f"{axis}.J3.{1+i}", f"{axis}.U2.{24+i}")
                name = f"H{i}"
                pins = sorted(a for a, b in nets.items() if a.startswith(axis + ".") and b == name)
                if pins != list(pair):
                    raise ValueError(("legs", name, pins))
                link = paths["expanded"][key]
                if link[0] != pins[0] or link[-1] != pins[1]:
                    raise ValueError(("path", link))
                channels[key] = pins
    with (BOARDS / "model-bom.csv").open("r", encoding="utf-8-sig", newline="") as f:
        enc = {r["ref"]: r["value"] for r in csv.DictReader(f) if r["network"] == "Encoder"}
    yaw = []
    for i, target in enumerate((19, 18, 7)):
        name = "HALL_" + "ABC"[i]
        src = f"H{i+1}"
        bypass, load = "C" + str(101 + i * 2), "C" + str(102 + i * 2)
        pull = "R" + str(101 + i)
        required = {src: ("13AD", ["YAW_3V3", name, "GND"]), bypass: ("100n", ["YAW_3V3", "GND"]),
                    pull: ("1k", ["YAW_3V3", name]), load: ("1n5", [name, "GND"])}
        for part, (value, expected) in required.items():
            loc = [nets[f"Encoder.{part}.{n+1}"] for n in range(len(expected))]
            if enc[part] != value or loc != expected:
                raise ValueError((src, part, name))
        pads = [f"Encoder.{src}.2", f"Encoder.J{4+i}.1", f"Yaw.JH.{i+1}", f"Yaw.U1.{target}"]
        if {nets[p] for p in pads} != {name}:
            raise ValueError(name)
        yaw.append(pads)
    return dict(yaw=yaw, leg_headers=channels, fitted_leg_sensor=None, leg_pullup_at_header=None,
                leg_inputs=["PA15", "PB3", "PB4"], single_timer_CH123=False,
                candidate="Timestamp GPIO events on three distinct EXTI lines. Check actual pin mux, supply, IRQ load and phase order.",
                source="STM32G431KBUx UFQFPN32 positions 25/26/27. Target-specific external Hall assembly unknown.",
                yaw_pull_ohm=1000., yaw_cap_F=1.5e-9, yaw_supply_V=3.3, yaw_RC_s=1.5e-6,
                equivalent="DRV5013AD DBZ open drain. SS comparison only. No verified device marking on legs.")


def transition(states, direction):
    ring = (1, 5, 4, 6, 2, 3)
    faults = []
    for i, (a, b) in enumerate(zip(states, states[1:])):
        if a not in ring or b not in ring:
            faults.append([i, "invalid code"])
        elif (ring.index(b) - ring.index(a)) % 6 != direction % 6:
            faults.append([i, "sequence"])
    return faults


def feedback(articulation, cases, power):
    signals = boards()
    data = {}
    wind = read(ROOT / "reference/engineering/drive.json")["model"]["coils"]
    for j, stage in enumerate(ORDER):
        motor = articulation["motor"][stage]
        polepairs, ratio = power.PROPS[stage][2], power.PROPS[stage][5]
        if polepairs * 2 != motor["magnets"] or ratio != (5.5, 6., 1.)[j]:
            raise ValueError((stage, polepairs, ratio))
        recorded = {name: pair["candidate"]["speed_rad_s"][j] for name, pair in cases.items()}
        run = max(recorded, key=recorded.get)
        freq = polepairs * ratio * recorded[run] / math.tau
        edges = 6 * polepairs
        target = np.arange(edges + 1) * math.tau / edges
        codes = []
        for phase in target * polepairs + math.pi / 6:
            bits = [int(math.sin(phase - t) > 0) for t in (0., math.tau / 3, 2. * math.tau / 3)]
            codes.append(sum(b << n for n, b in enumerate(bits)))
        fwd, rev = transition(codes, -1), transition(codes[::-1], 1)
        missed = transition(codes[:3] + codes[4:], -1)
        flipped = transition([((x & 1) << 1) | ((x & 2) >> 1) | (x & 4) for x in codes], -1)
        stuck = transition([x & 6 for x in codes], -1)
        if fwd or rev or len(missed) != 1 or missed[0][1] != "sequence" or not flipped or not stuck:
            raise ValueError(("synthetic Hall test", stage, codes[:7], fwd[:1]))
        data[stage] = dict(coil_turns=wind[stage][0], poles=2 * polepairs, edges_per_motor_rev=edges,
                           edges_per_output_rev=ratio * edges, peak_source=run, electrical_Hz=freq,
                           peak_edges_s=freq * 6., min_interval_us=1.e6 / (freq * 6.),
                           sensor_min_bandwidth_Hz=20000, peak_vs_bandwidth=freq / 20000.,
                           initial_states=codes[:7], invalid_transitions=dict(skip_one=len(missed), exchange_ab=len(flipped),
                                                                            stuck_a=len(stuck)))
    return dict(paths=signals, synthetic=data, comparison="120 degree equivalent edge test. Phase labels arbitrary. "
                "No magnetic field trace, logic margin, propagation budget or hardware timing measured.")


def wheel():
    parts = read(archive() / "assembly02/pieces.json")["parts"]
    err = []
    for side, hand in ((1, "Left"), (-1, "Right")):
        for family in ("Wheel_Standard_Tire", "Wheel_OffRoad_Tire", "Wheel_Hub_Rotor_Magnets"):
            expected = "hub" if "Hub" in family else "wheel"
            if parts[family + "_" + hand]["role"] != expected:
                raise ValueError((family, hand))
        for knee in (k.KNEE_LIMITS[0], k.STAND_KNEE, k.KNEE_LIMITS[1]):
            for hip in (-.83, k.STAND_HIP, 1.04):
                reference = None
                for theta in np.linspace(-2. * math.pi, 2. * math.pi, 145):
                    body = motion_frames(hip, knee, spin=theta, side=side)
                    rel = np.linalg.inv(body["hub"]) @ body["wheel"]
                    if reference is None:
                        reference = rel
                    err.append(float(np.max(abs(rel - reference))))
    if max(err) > 1.e-7:
        raise ValueError("relative slip")
    return dict(matrices=len(err), error=max(err), ratio=1., scope="Rigid hub-to-tire assumption, no key fatigue test.")


def supply(trial, compressed, config):
    m, power, hw, changes = trial
    with np.load(compressed) as f:
        series = {k: f[k] for k in ("t", "rate", "tau", "electrical")}
    result = {}
    specs = config["spec"]
    for voltage in (15.95, 14.4):
        for cell in (.017, .022):
            d = dict(specs, voltage=voltage, cell=cell)
            run, log, conditions = electrical(power, hw, series, d, series)
            if voltage == specs["voltage"] and cell == specs["cell"]:
                error = np.max(abs(log - series["electrical"]))
                if error > 1.e-7:
                    raise ValueError(("nominal not reproduced", error))
            failure = list(run["issues"])
            for k, under in (("DC limit", run["pack_A"] > d["limit"]),
                             ("voltage headroom", run["six_channel_voltage_reserve_V"] < 0.),
                             ("regeneration", run["minimum_pack_A"] < 0.)):
                if under:
                    failure.append(k)
            result["%.2fV-%02dmOhm" % (voltage, round(cell*1000))] = dict(conditions=conditions, metrics=run, reject=failure)
    return result
