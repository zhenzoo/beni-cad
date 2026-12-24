import argparse
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from engineering_paths import sha
from pilot_clearance import mf, solid

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "deliveries/prototype/mechanics"
GUARD = {"BayGuard", "BayScrew2", "BayScrew4"}
FASTENERS = {"BayScrew1", "BayScrew2", "BayScrew3", "BayScrew4"}


def read(f):
    return json.loads(f.read_bytes())


def packaged(f, obj):
    f.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf8")


def bbox_gap(a, b):
    return sum(max(0, q - s, r - p)**2 for q, p, r, s in zip(*a, *b))**.5


def vector(x, y=0., z=0.):
    return (x, y, z)


def valid(shape, key):
    if shape.status() != mf.Error.NoError:
        raise ValueError((key, str(shape.status())))
    return shape


def move(shape, d):
    return shape if not any(d) else shape.translate(d)


def hull(shape, d):
    return valid(mf.Manifold.batch_hull([shape, move(shape, d)]), "path")


def outside(box, zone):
    return any(m < a or n > b for m, n, a, b in zip(*box, *zone))


class Scene:
    def __init__(self, root, out):
        a, t = read(out / "fixture.json"), read(out / "tools.json")
        self.assembly = sha(root / "BeniStudy.FCStd")
        if a["assembly"] != t["assembly"] or a["assembly"] != self.assembly:
            raise ValueError("assembly does not match")
        self.out = out
        self.root = root
        self.tools = t
        self.pieces = a["objects"]
        self.boxes = a["bounds"]
        self.zones = a["zones"]
        need = {k for k, b in self.boxes.items() if min(bbox_gap(b, z) for z in self.zones) < 2}
        if need != set(self.pieces):
            raise ValueError("missing static part")
        self.all = set(self.pieces)
        self.pack = {k for k, item in self.pieces.items() if item["parent"] == "Mod_02_Battery_Pack"}
        self.open = self.all - self.pack
        self.service = self.open - GUARD
        edited = read(root / "stack.json")["parts"]
        self.tray = {k for k, item in self.pieces.items() if item["motion"] == "tray" and k in edited}
        self.isp = {k for k, item in self.pieces.items() if item["parent"] == "Head_Electronics_ISP"} | {
            "CameraTail", "CameraCore", "CameraBond", "CameraBTB", "CameraContacts", "CameraRegister", "CameraLug"}
        self.board = self.tray | {"BayRevision"}
        self.issues = {}
        self.checks = {}

    @lru_cache(maxsize=500)
    def get(self, key):
        if isinstance(key, str):
            tag, where = self.pieces[key], "scene"
        else:
            tag, where = self.tools["tool"][key[0]][key[1]], "tools"
        body, reason = solid(self.out / where / tag["file"], tag)
        if body is None:
            self.issues[str(key)] = reason
            return None
        return body

    def get_tool(self, tool, keep=None):
        parts = {(tool, tag): self.get((tool, tag)) for tag in self.tools["tool"][tool]
                 if keep is None or tag in keep}
        if not parts or any(v is None for v in parts.values()):
            raise ValueError(tool)
        return parts

    def probe(self, name, bodies, scene, shifts=((0., 0., 0.),), sweep=None, guard=1.95, path_type="pose", isolated=False):
        if not scene or not bodies or not shifts or name in self.checks or set(bodies) & scene:
            raise ValueError(("empty or invalid", name))
        pairs = set()
        hits, uncertain = {}, set()
        witness = None
        local = guard
        tests = 0
        for k, source in bodies.items():
            label = k[1] if isinstance(k, tuple) else k
            if source is None:
                uncertain.add(label)
                continue
            body = hull(source, sweep) if sweep is not None else source
            for d in shifts:
                tool = move(body, d)
                b = tool.bounding_box()
                bb = [b[:3], b[3:]]
                if not isolated and all(outside(bb, zone) for zone in self.zones):
                    for o, bound in self.boxes.items():
                        if o not in self.pieces and bbox_gap(bb, bound) < guard:
                            raise ValueError(("outside cache", name, label, o, b))
                close = sorted((bbox_gap(bb, self.boxes[o]), o) for o in scene)
                for lower, o in close:
                    if lower > max(local, .00001):
                        break
                    other = self.get(o)
                    if other is None:
                        uncertain.add(o)
                        continue
                    gap = float(tool.min_gap(other, max(local, .0001)))
                    pairs.add((label, o))
                    tests += 1
                    if gap > local and gap > .00001:
                        continue
                    if gap < local:
                        local = gap
                        witness = [label, o, list(d)]
                    if gap > .00001:
                        continue
                    cut = valid(tool ^ other, (k, o))
                    vol = float(cut.volume())
                    if vol > .000001:
                        face = list(cut.bounding_box())
                        rec = dict(tool=label, obstacle=o, volume_mm3=round(vol, 7),
                                   shift=[round(t, 6) for t in d], bbox=[round(t, 5) for t in face])
                        if (label, o) not in hits or hits[label, o]["volume_mm3"] < vol:
                            hits[label, o] = rec
        failures = sorted(hits.values(), key=lambda item: (-item["volume_mm3"], item["tool"], item["obstacle"]))
        mode = "swept hull" if sweep else path_type
        row = dict(mode=mode, isolated=isolated, interval=list(sweep) if sweep else None, samples=len(shifts),
                   static_parts=len(scene), pairs=len(pairs), tests=tests,
                   min_gap_mm=round(local, 6), lower_bound=witness is None, near=witness,
                   clashes=failures, unresolved=sorted(uncertain),
                   verdict="blocked" if failures else "unknown" if uncertain else "touch" if local < .01 else "clear")
        self.checks[name] = row
        return row

    def gauge(self, key, scene, name=None, keep=None, **kwargs):
        return self.probe(name or key, self.get_tool(key, keep), scene, **kwargs)

    def part(self, k, scene, name, **kwargs):
        return self.probe(name, {k: self.get(k)}, scene, **kwargs)


def check_paired_grip(db, which):
    k = which + "_neck"
    db.gauge(k, db.service, sweep=vector(-52))
    hand = db.get_tool(k)
    plug = db.get_tool("loom")
    contact = {}
    for (_, part), a in hand.items():
        for (_, body), b in plug.items():
            cut = valid(a ^ b, part)
            if cut.volume() > .000001:
                raise ValueError(("self contact", part, body, cut.volume()))
            contact[part + "_" + body] = round(a.min_gap(b, 5.), 5)
        if part != "palm":
            b = plug["loom", "neck"]
            start = 1 if part == "thumb" else -1
            hit = valid(a.translate((0., -.02 * start, 0.)) ^ b, part)
            if hit.volume() < .001:
                raise ValueError(("no seating area", part))
            contact[part + "_indent_mm3"] = round(hit.volume(), 6)
    db.contact[which] = contact


def access(db):
    db.contact = {}
    db.gauge("loom", db.service, sweep=vector(-52))
    for label in db.tools["hand"]["cases"]:
        check_paired_grip(db, label)
    for i in range(1, 5):
        k = f"BayScrew{i}"
        scene = db.open if i % 2 == 0 else db.service
        db.gauge(f"sight_{i}", scene - {k}, sweep=vector(-18))
        for stem in ("driver", "short"):
            db.gauge(f"{stem}_{i}", scene - {k}, sweep=vector(-35))
        db.gauge(f"driver_{i}", {k}, f"drive_fit_{i}", keep={"stem", "bit"})
        db.part(k, scene - {k}, f"withdraw_{i}", shifts=[vector(-x) for x in (0., .125, .4, .8, 1.4, 2., 4., 6., 9., 13., 24., 39., 56.)],
                path_type="screw axis")
    db.gauge("driver_2", {"Battery_Pack_Nose", "Battery_Pack_Housing"}, "pack_installed",
             keep={"stem", "handle"})
    db.gauge("view", db.open - {"BayGuard"}, "guard_sight", keep={"guard"})
    db.gauge("pull", db.service, sweep=vector(-40))
    db.part("BayGuard", db.service, "guard_move",
            shifts=[vector(-x) for x in (0., .15, .3, .6, 1., 1.6, 2.2, 4., 7., 13., 21., 30., 41., 55.)],
            path_type="guard extraction")
    db.part("BayGuard", GUARD - {"BayGuard"}, "guard_retained", shifts=[vector(-.5)])
    db.gauge("view", db.service, "plug_sight", keep={"port"})
    db.gauge("view", {"BayGuard"}, "port_covered", keep={"port"})
    for key in ("gct", "old", "nom", "long", "wide", "slim"):
        db.gauge(key, db.service, key + "_grip", keep={"barrel", "cable"}, sweep=vector(-48))
        db.gauge(key, db.service - {"ServiceBody", "ServiceTongue"}, key + "_entry",
                 keep={"shell"}, sweep=vector(-48))
    for which in db.tools["hand"]["cases"]:
        db.gauge(which + "_cover", db.open - {"BayScrew2", "BayScrew4", "BayGuard"}, sweep=vector(-47))
        db.gauge(which + "_flex", db.open - {"UpperTail", "UpperTracks", "UpperFilm"})
        for k in db.tools["tool"]:
            if k.startswith(which + "_plug_"):
                db.gauge(k, db.service, sweep=vector(-45))
                if k.endswith("_12_0"):
                    db.gauge(k, db.service, k + "_check", shifts=[vector(-x) for x in (0., 6., 12., 24., 36., 45.)],
                             path_type="placed hand")
    for seq, scene in [("full", db.all), ("before_cpu", db.isp - {"CameraTail"})]:
        db.gauge("press", scene, "seat_" + seq, sweep=vector(0., 0., 28.))
        db.gauge("view", scene, "seat_sight_" + seq, keep={"press"})
    db.gauge("grip", db.open - {"UpperTail", "UpperTracks", "UpperFilm"}, "upper_late", sweep=vector(0, 0, 14))
    db.gauge("grip", db.tray - {"UpperTail", "UpperTracks", "UpperFilm"}, "upper_early", sweep=vector(0, 0, 14))
    db.gauge("grip", {"UpperTail"}, "upper_pinched", shifts=[vector(.13)])
    for key in ("PDB_Carrier_Board", "PDB_Soldermask", "PDB_Blade_Housing", "PDB_Cradle"):
        db.part("ServiceClamp", {key}, "distance_" + key)
    db.part("ServiceBoard", {"PDB_Carrier_Board"}, "card_to_card")
    db.part("UpperTail", {"PDB_Carrier_Board", "PDB_Soldermask", "PDB_Blade_Housing"}, "tail_to_pdb")
    tray = {k: db.get(k) for k in sorted(db.tray)}
    path = [vector(x) for x in (0, .08, .2, .6, 1.1, 1.8, 2.5, 3.4, 4.2, 5., 5.7, 6.2, 6.55, 7., 9., 14.)]
    db.probe("cassette_early", tray, {"BayRevision"}, shifts=path, path_type="preloaded cassette", isolated=True)
    db.probe("cassette_late", tray, {"PDB_Carrier_Board", "PDB_Cradle", "PDB_Soldermask"},
             shifts=[vector(.25), vector(1.)], path_type="fixed distribution board", isolated=True)
    db.probe("cassette_inverse", tray, {"BayRevision"}, shifts=[vector(-.5)])


def latch(db):
    travel = db.tools["travel"]
    locked = (0., travel / 2, 1.47, travel)
    for i, side in enumerate(["Left", "Right"]):
        direction = 2 * i - 1
        tab = "Battery_QuickRelease_Latch" + ("" if not i else "_Right")
        knurl = "Battery_Grip_Texture_" + side
        if abs(db.boxes[knurl][i ^ 1][1] + direction * 31.5) > .0001:
            raise ValueError(("grip datum", side))
        for disp in locked:
            db.part(tab, {"BayRevision"}, f"lock_{side}_{disp:g}", shifts=[vector(-.74, direction * disp)])
        db.part(tab, {"BayRevision", "Battery_Pack_Housing", "Battery_Pack_Nose"}, f"drop_{side}",
                shifts=[vector(0., direction * x) for x in np.linspace(0., travel, 10)], path_type="button")
        db.part(tab, {"BayRevision"}, f"slide_{side}", shifts=[
            vector(-x, direction * (travel if x < 12. else 0.))
            for x in (0., .18, .36, .74, .86, 1.4, 2.1, 4., 6.5, 8.8, 11.8, 12., 16., 24., 39., 50., 55.)],
                path_type="pack release")
        for which in db.tools["hand"]["cases"]:
            label = "thumb" if not i else "index"
            for k in db.tools["tool"]:
                if not k.startswith(which + "_latch_"):
                    continue
                contact = db.get_tool(k, {label})
                db.probe(k + "_" + side + "_touch", contact, {knurl}, shifts=[vector(0, direction * .02)])
                db.probe(k + "_" + side + "_pack", contact, db.pack - {tab, knurl}, sweep=vector(0, direction * travel))
                db.probe(k + "_" + side + "_slip", contact, db.open,
                         shifts=[vector(0., direction * t) for t in (0., travel)], sweep=vector(-55.))
                if not i:
                    db.gauge(k, db.all, k + "_palm", keep={"palm"}, sweep=vector(-55.))
    for who, dest in (("Battery_Pack_Nose", "BayRevision"), ("Conn_Battery_9Pin_Receptacle", "PDB_Blade_Housing")):
        db.part(who, {dest}, who + "_slide", shifts=[vector(-x) for x in (
            0, .18, .36, .74, .86, 1.4, 2.1, 4., 6.5, 8.8, 11.8, 12., 16., 24., 39., 50., 55.)], path_type="keyed extraction")
    db.part("Battery_Pack_Nose", {"BayRevision"}, "wrong_guide", shifts=[vector(-.45, .46)])


def evaluate(data):
    checks, occ = data["paths"]["checks"], data["exact"]
    paths, size = data["paths"], data["fit"]
    if paths["assembly"] != occ["assembly"] or not occ["rollback"]["restored"] or paths["issues"]:
        raise ValueError("incomplete comparison")
    if not paths["grip"] or set(paths["grip"]) != {"P50", "P95"}:
        raise ValueError("incomplete finger cases")
    def blocked(row, where):
        c = checks[row]
        return c["verdict"] == "blocked" and any(h["obstacle"] == where and h["volume_mm3"] > .00001 for h in c["clashes"])

    def clear(row, limit=0):
        v = checks[row]
        return v["verdict"] == "clear" and v["min_gap_mm"] > limit and not v["clashes"] and not v["unresolved"]

    def no_hit(k):
        return not checks[k]["clashes"] and not checks[k]["unresolved"] and checks[k]["verdict"] in {"touch", "clear"}

    if any(row["unresolved"] for row in checks.values()):
        raise ValueError("unresolved static body")
    for side in ("Left", "Right"):
        for d in (0., .86, 1.47, 1.72):
            key = f"lock_{side}_{d:g}"
            verified = occ["latch"][key]
            if (verified > 0) != (d < 1.47):
                raise ValueError("unlatched travel")
            if d < 1.47 and not blocked(key, "BayRevision"):
                raise ValueError("lock not detected")
        if not clear(f"slide_{side}", .24) or not no_hit(f"drop_{side}"):
            raise ValueError("hook path")
        for scale in ("P50", "P95"):
            prefix = f"{scale}_latch_71.5_{side}"
            if not (clear(prefix + "_pack") and clear(prefix + "_slip")
                    and blocked(prefix + "_touch", "Battery_Grip_Texture_" + side)
                    and clear(f"{scale}_latch_71.5_palm")):
                raise ValueError("latch grip")
    if not all(no_hit(k) for k in ("Battery_Pack_Nose_slide", "Conn_Battery_9Pin_Receptacle_slide", "guard_move")):
        raise ValueError("guide fit")
    if not blocked("wrong_guide", "BayRevision") or not blocked("guard_retained", "BayScrew2"):
        raise ValueError("no guard lock")
    for i in (1, 2, 3, 4):
        name = f"withdraw_{i}"
        seat = occ["screws"][name]
        if not (clear(f"driver_{i}") and clear(f"sight_{i}") and clear(f"drive_fit_{i}")
                and blocked(f"short_{i}", "BayRevision") and seat["first_interference_deg"] > 0.):
            raise ValueError("driver reach")
        if any(seat["seat_intersection_mm3"]) or any(
            r["obstacle"] != ("BayGuard" if i % 2 == 0 else "BayRevision") or r["shift"][0] != 0.
            for r in checks[name]["clashes"]):
            raise ValueError("screw interference")
    if not all(clear(k) for k in ("guard_sight", "pull", "plug_sight", "loom", "P50_neck", "P95_neck", "long_entry",
                                  "gct_entry", "gct_grip", "nom_entry", "nom_grip", "long_grip", "card_to_card", "tail_to_pdb")):
        raise ValueError("service tool path")
    if not (blocked("pack_installed", "Battery_Pack_Nose") and blocked("port_covered", "BayGuard")
            and blocked("P95_plug_12_0_check", "BayRevision") and clear("P50_plug_12_0_check")
            and blocked("P95_cover", "BayRevision")):
        raise ValueError("service obstruction")
    if not (clear("seat_before_cpu") and clear("seat_sight_before_cpu") and blocked("seat_full", "PCB_CPU_Core")
            and blocked("seat_sight_full", "PCB_CPU_Core") and blocked("upper_late", "Front_Torso_Shell")
            and clear("upper_early") and blocked("upper_pinched", "UpperTail")
            and no_hit("cassette_early") and blocked("cassette_late", "PDB_Carrier_Board")
            and blocked("cassette_inverse", "BayRevision")):
        raise ValueError("cable order")
    if abs(size["checks"]["clamp_mask"]["nominal_mm"] - checks["distance_PDB_Soldermask"]["min_gap_mm"]) > .005:
        raise ValueError("board reference")
    if not size["meets_assumed_stack"] or occ["fpc"]["static_2_margin_mm"] <= 0 or occ["fpc"]["dynamic_1_margin_mm"] >= 0:
        raise ValueError("flex classification")
    case = occ["gauges"]["4.55"]
    if case["ref_mm3"] or case["old_mm3"] <= 0 or not occ["gauges"]["6.2"]["ref_mm3"]:
        raise ValueError("plug depth")
    if data["release"] or paths["released"] or occ["release"]:
        raise ValueError("unsupported production claim")
    return len(checks)


def reject_changes(data):
    import copy
    trials = [
        ("no hook", ["exact", "latch", "lock_Right_0"], 0., "unlatched travel"),
        ("half press", ["paths", "checks", "lock_Left_0.86", "clashes"], [], "lock not detected"),
        ("retaining screw", ["paths", "checks", "guard_retained", "verdict"], "clear", "no guard lock"),
        ("missed wire", ["paths", "checks", "upper_pinched", "clashes"], [], "cable order"),
        ("missed cover", ["paths", "checks", "port_covered", "clashes"], [], "service obstruction"),
        ("wrong hand", ["paths", "checks", "P95_neck", "min_gap_mm"], 0., "service tool path"),
        ("missed contact", ["exact", "gauges", "4.55", "old_mm3"], 0., "plug depth"),
        ("changed stack", ["fit", "checks", "clamp_mask", "nominal_mm"], .02, "board reference"),
        ("release", ["release"], True, "unsupported production claim")]
    results = []
    for name, path, value, reason in trials:
        case = copy.deepcopy(data)
        obj = case
        for k in path[:-1]:
            obj = obj[k]
        if obj[path[-1]] == value:
            raise ValueError(("unchanged test", name))
        obj[path[-1]] = value
        try:
            evaluate(case)
        except ValueError as err:
            if str(err) != reason:
                raise
            results.append({"case": name, "caught": str(err)})
        else:
            raise ValueError(("accepted", name))
    return results


def publish(root, out):
    from pilot_fit import evaluate_bay
    from shutil import copyfile
    data = read(root / "Service/assembly.json")
    g = data["layout"]["layout"]
    checks = evaluate_bay(g["face"], g["cover"], g["insert_stop"])
    paths = read(out / "paths.json")
    native = read(out / "confirmed.json")
    target = root / "assembly"
    report = dict(paths=paths, exact=native, fit=checks, release=False,
                  scope="Body frame, millimetres. Bounded insertion paths and discrete placements. No force, reach, vendor mating, electrical, live hardware or production clearance.",
                  interpretation="A positive swept convex margin is conservative on triangulated solids. A hull intersection needs a pose witness. Penetration probes test intended touch. The four screw seats and 1.47 mm latch contacts use the OCC result.",
                  placement=dict(extraction_axis=[-1, 0, 0], button_mm=paths["travel"], release_after_mm=12.,
                                 pinch_tip_x=-71.5, neck_width_mm=8., fingertip_from_socket_mm=22.,
                                 cable_outer_diameter_mm=4.30, cable_exit_radius_mm=25., cable_exit_length_mm=24.,
                                 press_axis=[0., 0., -1.], cable_requirements=None,
                                 grip_force_N=None, service_electrical_map=None, contact_force_N=None),
                  path_provenance=dict(master=sha(root / "BeniStudy.FCStd"), visible=len(read(out / "fixture.json")["bounds"]),
                                       screened=len(read(out / "fixture.json")["objects"]), mesh_deflection_mm=.004,
                                       native_mesh_inputs="unchanged source facets", release_margin_mm=None))
    if report["path_provenance"]["master"] != paths["assembly"]:
        raise ValueError("changed study")
    count = evaluate(report)
    report["rejected"] = reject_changes(report)
    source = out / "insertion"
    target.mkdir(exist_ok=True, parents=True)
    for file, k in [("Insertion.FCStd", "fcstd"), ("Insertion.step", "step")]:
        src, dst = source / file, target / file
        if native["native"][k] != sha(src):
            raise ValueError(("wrong input", file))
        if dst.exists() and sha(dst) != sha(src):
            raise FileExistsError(dst)
        if not dst.exists():
            copyfile(src, dst)
        if sha(dst) != sha(src):
            raise ValueError(("wrong copy", file))
    packaged(target / "access.json", report)
    if evaluate(read(target / "access.json")) != count:
        raise ValueError("serialization")
    print(count, "path records", len(report["rejected"]), "negative controls")


def run(root, out):
    db = Scene(root, out)
    print("loaded", len(db.all), len(db.pack), len(db.tray), len(db.isp), flush=True)
    access(db)
    packaged(out / "access.json", db.checks)
    print("access", len(db.checks), len(db.issues), flush=True)
    latch(db)
    report = dict(assembly=db.assembly, checks=db.checks, issues=db.issues, hand=db.tools["hand"],
                  usb=db.tools["plug"], travel=db.tools["travel"], grip=db.contact, released=False)
    packaged(out / "paths.json", report)
    print("paths", len(db.checks), db.issues, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("out", type=Path)
    cli.add_argument("--root", type=Path, default=MODEL)
    cli.add_argument("--publish", action="store_true")
    args = cli.parse_args()
    (publish if args.publish else run)(args.root, args.out)
