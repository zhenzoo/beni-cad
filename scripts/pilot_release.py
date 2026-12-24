from __future__ import annotations

import argparse
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from pilot_observe import BOARD, BOARD_SHEET, BOARD_COLUMNS, ASSEMBLY, CASES, WHERE, review, encode

ROOT = WHERE.parents[1]
MODEL = WHERE / "mechanics"
EDA = WHERE / "compute/platform"
PERIPH = WHERE / "compute/peripherals"
FIELD = ROOT / "docs/assets/beni-evidence"
ORDER = {"Map18": ("F.Cu", "B.Cu"), "SenseC": ("F.Cu", "B.Cu"), "X5Bench": ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")}
SKIPPED = {
    "erc": {"footprint_filter", "four_way_junction", "simulation_model_issue", "single_global_label"},
    "drc": {"footprint_filters_mismatch", "footprint_type_mismatch", "missing_courtyard",
            "track_not_centered_on_via", "tuning_profile_track_geometries"}
}


class Defect(ValueError):
    pass


def require(condition, cause):
    if not condition:
        raise Defect(cause)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def against(root, records):
    for name, expected in records.items():
        file = root / name
        require(file.is_file() and file.resolve().is_relative_to(root.resolve()) and sha(file) == expected, "changed " + name)


def electronic(name, folder, t):
    native = {}
    for check, suffix in (("erc", "sch"), ("drc", "pcb")):
        item = read(folder / (check + ".json"))
        require(item["source"] == name + ".kicad_" + suffix and item["included_severities"] == ["error", "warning"],
                "wrong KiCad target")
        require({n["key"] for n in item["ignored_checks"]} == SKIPPED[check], "rule exclusions")
        if check == "erc":
            require(item["sheets"] and all(row["violations"] == [] for row in item["sheets"]), "electrical rules")
        else:
            require(all(item[q] == [] for q in ("violations", "unconnected_items", "schematic_parity")), "physical rules")
        native[check] = item["kicad_version"]
    require(native["erc"] == native["drc"], "mixed engines")
    return dict(name=name, release=t["release"], built=native["drc"], layers=[i for i, mm in t["layers"] if i.endswith(".Cu")],
                copper=t["copper"], placed=len(t["packages"]), holes=len(t["drills"]), pads=t["ipc_pads"]["layer_pads"],
                changes=sorted(t["corrected"]), faults=len(t["controls"]), source=t["source_sha256"],
                actual=sha(folder / (name + ".kicad_pcb")), schematic=t["schematic_sha256"],
                diagram=sha(folder / (name + ".kicad_sch")), archive=t["sha256"])


def load_basis(source):
    import pilot_observe as observe
    import pilot_current as current
    manifest = read(source / "review.json")
    interface = WHERE / "interfaces"
    compute = WHERE / "compute"
    core = read(EDA / "manifest.json")
    peripherals = read(PERIPH / "manifest.json")
    two = read(interface / "manifest.json")
    against(EDA, core["files"])
    against(PERIPH, peripherals["files"])
    against(ROOT, peripherals["workers"])
    against(interface, two["native_files"])
    boards = {}
    require(set(manifest["boards"]) == set(ORDER), "board set")
    for name, r in manifest["boards"].items():
        folder = (EDA if name == "X5Bench" else interface) / name
        info = electronic(name, folder, r)
        package = source / r["archive"]
        require(info["archive"] == sha(package), "archive substitution")
        with ZipFile(package) as z:
            require(z.testzip() is None and len(z.namelist()) == r["files"], "bad member")
            for suffix in (".kicad_sch", ".kicad_pcb"):
                k = name + suffix
                require(z.read(name + "/" + k) == (folder / k).read_bytes(), "archived original")
        boards[name] = info
    evidence = json.loads((FIELD / "research.js").read_text("utf8").split("=", 1)[1])
    graph = read(PERIPH / "graph.json")
    dep = graph["dependencies"]
    photos = evidence["images"]
    raw = {str(i): photos[i-1]["sha256"] for i in (7, 9, 27, 28) if photos[i-1]["id"] == i}
    require(set(raw) == {"7", "9", "27", "28"} and evidence["revision"] == dep["revision"] == 815, "evidence")
    require(dep["battery"] == evidence["power"], "battery evidence")
    require(dep["legacy"] == sha(ROOT / "cad/mfg_parts/head_packages.json"), "legacy package evidence")
    source_data = read(compute / "original/stack.json")
    bay = read(MODEL / "assembly/access.json")
    fasteners = read(MODEL / "assembly/retention.json")
    master = read(MODEL / "stack.json")
    checks = read(MODEL / "checks/tests.json")
    pack = read(MODEL / "checks/interfaces.json")
    dynamics = read(MODEL / "assembly/reactions.json")
    load = read(MODEL / "assembly/payload/screen.json")
    motion = read(MODEL / "motion/screen.json")
    views = read(MODEL / "drawings/report.json")
    against(MODEL, checks["inputs"])
    against(MODEL / "checks", {k+".json": v for k, v in checks["artifacts"].items()})
    against(PERIPH, master["dependencies"])
    against(PERIPH, pack["retained"]["board_sources"])
    against(MODEL, load["inputs"])
    against(MODEL, dynamics["inputs"])
    against(MODEL, views["inputs"])
    against(MODEL / "drawings", views["files"])
    require(read(MODEL / "checks/inertia.json")["input"] == sha(MODEL/"stack.json") and
            motion["inertia"] == sha(MODEL / "checks/inertia.json"), "stale inertia")
    cam = source_data["contacts"]
    require(cam["source"] == raw["28"] and len(cam["sites"]) == 40 and cam["vendor_polarity"] is None and
            cam["scale_mm_per_px"] is None, "unassigned contacts")
    require(source_data["bench_only"] is True and two["release"] == "ENGINEERING_REVIEW_ONLY", "independent fixtures")
    require(views["full_standard_review"] is False and fasteners["thread"]["fit_class_verified"] is False,
            "drawing scope")
    field = read(EDA / "verification/board.json")
    power = read(EDA / "verification/power.json")
    sample, = [v for v in power["ground_sweep"] if v["temp_C"] == 20 and v["metal_scale"] == 1
               and v["contact_ohm"] == [.01, .09] and v["amps"] == 3]
    require(sample["low_pin"] == sample["md"], "return pin")
    supply = read(interface / "SenseC/simulation/simulation.json")
    tracks = read(interface / "Map18/checks.json")["connections"]
    lanes = [k for k, row in tracks.items() if row == {"top": 1, "bottom": 1, "plated": 1}]
    scenarios = [r["test"] for r in read(EDA / "verification/tests.json")]
    require(len(set(scenarios)) == len(scenarios), "duplicate SPICE cases")
    require(observe.MAP_SHEET.read_bytes() == observe.map_blank(), "Map18 template changed")
    require(current.SHEET.read_bytes() == current.encode(current.fixture()), "X5 template changed")
    forms = {}
    for path, group, cols in ((BOARD_SHEET, BOARD, BOARD_COLUMNS), (observe.FIT_SHEET, ASSEMBLY, observe.FIT_COLUMNS),
                              (observe.SHEET, CASES, observe.COLUMNS)):
        require(path.read_bytes() == encode(group, cols), "template changed")
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            header, *rows = list(csv.reader(f))
        forms[path.name] = review(rows, path.parent, group)
    jumps = load["cases"]
    values = {}
    for key in ("bridge", "lower", "ceiling"):
        run = jumps[key]
        values[key] = dict(current=run["verification"]["metrics"]["pack_A"], issues=run["reject"],
                           height_mm=run["motion"]["height_mm"], spec=run["spec"])
    return dict(boards=boards, source=dep["raw_images"], observed=raw, ports=graph["ports"], forms=forms,
                flags=[manifest["release"], manifest["tested_hardware"], core["release"], peripherals["release"],
                       peripherals["hardware_test"], master["measured"], master["release"], graph["hardware_measured"],
                       graph["release"], source_data["device_power_on"], bay["release"], fasteners["release"],
                       field["release"], checks["release"], checks["hardware_tested"], pack["released"], power["release"],
                       dynamics["physical_test"], dynamics["release"], dynamics["waterproof_claim"], views["release"],
                       views["inspected_hardware"], load["release"], load["tested_hardware"], motion["tested_hardware"]],
                body=[sha(MODEL / "BeniStudy.FCStd"), master["check"]["sha"], bay["paths"]["assembly"], fasteners["geometry"]["source"]],
                service=bay["placement"]["service_electrical_map"], lanes=sorted(lanes),
                ramps=[(v["us"], v["peak_ma"]) for v in supply["ramp"]], jobs=supply["jobs"], traces=peripherals["counts"],
                x5=dict(screening=current.test(), jobs=len(scenarios), contact=sample["peak_A"], pin=sample["md"], high=power["reference"]["peak_A"],
                        unbounded=power["unscreened"]["peak_A"], status=field["observations"]),
                trials=values, no_motion={k:jumps[k]["reject"] for k in ("direct", "warm", "full")},
                standard=motion["jump"]["air"]["corners"]["14.40V-22mOhm"]["metrics"]["pack_A"],
                hands=len(bay["paths"]["checks"]), swept=bay["paths"]["checks"]["P95_neck"]["min_gap_mm"],
                press=bay["paths"]["checks"]["seat_before_cpu"]["min_gap_mm"],
                weight=load["mass_g"], mass_shift=dynamics["whole"]["rise_mm"], directions=dynamics["whole"]["directions"])

def disposition(d):
    require(len(d["flags"]) == 25 and all(v is False for v in d["flags"]), "unverified release")
    require(set(d["source"]) == {"7", "9", "27", "28"} and d["source"] == d["observed"], "wrong source")
    require(len(d["body"]) == 4 and len(set(d["body"])) == 1, "obsolete CAD")
    require(set(d["boards"]) == set(ORDER), "board set")
    for name, r in d["boards"].items():
        require(r["name"] == name and r["release"] is False, "board identity")
        require(r["source"] == r["actual"] and r["diagram"] == r["schematic"], "stale board")
        require(tuple(r["layers"]) == tuple(r["copper"]) == ORDER[name], "copper order")
        require(r["built"] == "10.0.9" and min(r[k] for k in ("placed", "holes", "pads", "faults")) > 0,
                "no board audit")
    t = d["ports"]
    require(t["reported_lead"] == 18 and t["legacy_signals"] == 16 and t["measured_lead"] is None
            and t["protocol"] is None and t["assigned_pins"] == [] and d["service"] is None, "unknown pinout")
    require(d["lanes"] == [f"M{j:02}" for j in range(1,19)], "mapping lanes")
    require(len(d["ramps"]) == 2 and [round(u) for u, peak in d["ramps"]] == [100, 1000] and
            d["ramps"][0][1] > d["ramps"][1][1] > 0, "ramp comparison")
    cpu = d["x5"]
    benchmark = cpu["screening"]
    narrow, wide = benchmark["uncertainty"]
    require(benchmark["pin"] == cpu["pin"] and benchmark["measured"] is False and
            benchmark["supply"] == 11 and benchmark["ground"] == 71 and benchmark["conditions"] == 24 and
            narrow["pin"] == wide["pin"] == cpu["pin"] and narrow["peak_ma"] < 300 < wide["peak_ma"]
            and narrow["blocked"] == [] and wide["blocked"] == [cpu["pin"]], "unbounded contact uncertainty")
    require(cpu["contact"] > .300 and cpu["unbounded"] > cpu["contact"] and cpu["high"] > .300, "ground counterexample")
    require(cpu["status"] == {"deployment":"blocked", "USB_fixture":"not connected", "hardware":"unmeasured"},
            "hardware unknown")
    require(d["hands"] and d["swept"] > 0 and d["press"] > 0 and d["directions"] > 0, "unresolved clearance")
    require(set(d["forms"]) == {"first-article.csv", "fit-record.csv", "board-record.csv"}, "missing sheet")
    sizes = {}
    for file, record in d["forms"].items():
        must_be = {"first-article.csv": CASES, "fit-record.csv": ASSEMBLY, "board-record.csv": BOARD}[file]
        require(record["release"] is False and record["pending_review"] == 0
                and record["states"] == {r[0]:"待测" for r in must_be}, "unverified sample")
        sizes[file] = len(record["states"])
    require(d["no_motion"] == {k:["no_trajectory"] for k in ("warm","direct","full")}, "no trajectory")
    for name, target in (("bridge",185), ("lower",170), ("ceiling",191.1)):
        trial = d["trials"][name]
        spec = trial["spec"]
        require(spec["temp"] == 65 and spec["voltage"] == 14.4 and spec["cell"] == .022 and
                spec["limit"] == 14.7 and abs(trial["height_mm"]-target) < .1, "motion scope")
        if name == "ceiling":
            require(trial["current"] > spec["limit"] and {"contact","backfeed","bus"} <= set(trial["issues"]), "bad trajectory")
        else:
            require(not trial["issues"] and 0 < trial["current"] < spec["limit"], "loaded jump")
    require(0 < d["standard"] < 14.7 and d["mass_shift"] > 0, "base jump")
    groups = {k:[] for k in ORDER}
    for key, board, title, locator, action, units, _ in BOARD:
        groups[board].append(dict(id=key, title=title, source=locator, action=action, measurement=units,
                                  status=d["forms"][BOARD_SHEET.name]["states"][key]))
    return dict(first=groups, pending=sizes, pins=len(d["lanes"]), ramps=d["ramps"], port_jobs=d["jobs"],
                module=cpu, review=d["traces"], kicad=d["boards"]["X5Bench"]["built"],
                excluded={k:sorted(v) for k,v in SKIPPED.items()}, tests=d["hands"], gap=d["swept"],
                tool=d["press"], added_height=d["mass_shift"], directions=d["directions"], weight=d["weight"],
                load=d["trials"], air=d["standard"], no_solution=len(d["no_motion"]),
                authorization={"order":False, "energize":False, "fit":False, "firmware":False})


def counterexamples(d):
    old = d["boards"]["X5Bench"]["layers"]
    scenarios = [
        ("wrong source", ("source","27"), d["observed"]["28"]),
        ("obsolete CAD", ("body",1), d["boards"]["SenseC"]["source"]),
        ("board set", ("boards",), {k:v for k,v in d["boards"].items() if k!="SenseC"}),
        ("stale board", ("boards","Map18","diagram"), d["boards"]["SenseC"]["schematic"]),
        ("copper order", ("boards","X5Bench","layers"), [old[0],old[2],old[1],old[3]]),
        ("unknown pinout", ("ports","measured_lead"), d["ports"]["legacy_signals"]),
        ("mapping lanes", ("lanes",), d["lanes"][:-1]),
        ("ramp comparison", ("ramps",), d["ramps"][::-1]),
        ("ground counterexample", ("x5","contact"), .299),
        ("unbounded contact uncertainty", ("x5","screening","uncertainty",1,"blocked"), []),
        ("hardware unknown", ("x5","status","hardware"), "verified"),
        ("unverified sample", ("forms","board-record.csv","states","map-stock"), "符合记录"),
        ("no trajectory", ("no_motion","full"), []),
        ("bad trajectory", ("trials","ceiling","issues"), []),
        ("motion scope", ("trials","lower","spec","temp"), 20),
        ("unverified release", ("flags",0), True),
        ("unresolved clearance", ("swept",), -.01)
    ]
    for target, path, v in scenarios:
        x = deepcopy(d)
        node = x
        for k in path[:-1]:
            node = node[k]
        node[path[-1]] = v
        require(x != d, "unchanged input")
        try:
            disposition(x)
        except Defect as error:
            if error.args != (target,):
                raise
        else:
            raise ValueError(("false acceptance", path))
    return [k for k, _, _ in scenarios]


def examine(source):
    d = load_basis(source)
    result = disposition(d)
    result["rejected"] = counterexamples(d)
    return json.loads(json.dumps(result, ensure_ascii=False, allow_nan=False))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", type=Path, default=FIELD / "handoff-data.js")
    args = parser.parse_args()
    state = examine(WHERE / "handoff")
    key, eq, text = args.snapshot.read_text("utf8").partition("=")
    require(key == "window.BeniHandoff" and eq and json.loads(text)["status"] == state, "page differs")
    print("review only", state["pending"], len(state["rejected"]), "counterexamples", state["authorization"])


if __name__ == "__main__":
    main()
