import argparse
import csv
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import ZipFile

from pilot_native import (App, Part, V, Y, ROOT, JOBS, TOP, OUTPUT, MASTER, REFERENCE, gears, stop, digest,
                          packed, bounds, delta, centroid, field, inject_gui_document, json, math)
from pilot_common import original

sys.path.insert(0, str(ROOT / "scripts"))
from engineering_paths import archive

PCB = ROOT / "deliveries/prototype/compute/peripherals"
KINDS = {"CU": "CU_ED", "LCP": "LCP_SOCKET", "SS304": "STAINLESS", "PI": "FPC_POLYIMIDE",
         "SAC": "SAC305", "PET": "PET_SKIN", "FR4": "PCB_GLASS", "D263": "COVER_GLASS",
         "SILICON": "SILICON_DIE", "PC_ABS": "PC_ABS_WHITE", "AL6061": "ALU_6061"}
POM = "https://www.ensingerplastics.com/-/media/ensinger/files/document-teaser-files/brochures/shapes/food-technology-shapes-en.ashx?rev=-1#page=27"


def read(path):
    return json.loads(path.read_bytes())


def load_report(folder, name):
    d = folder / name
    r = read(d / "assembly.json")
    if r["source"] != REFERENCE or not r["checks"]["native"]["edit"] or r["release"]:
        raise ValueError(name)
    if set(r["files"]) != {name + ext for ext in (".FCStd", ".step")}:
        raise ValueError("format")
    if any(digest(d / k) != v for k, v in r["files"].items()):
        raise ValueError(("component altered", name))
    return r


def registration():
    if digest(MASTER) != REFERENCE:
        raise ValueError("master seal")
    src = archive() / "assembly02/frame04"
    data = read(src / "beni_assembly.json")
    if data["sha256"] != REFERENCE:
        raise ValueError("wrong episode")
    frame = read(src / "frame.json")
    orig = {p["id"]: p for p in data["parts"]}
    if set(orig) != set(frame["pegs"]):
        raise ValueError("frame graph")
    return orig, frame, data["cad_camera"]


def chip_envelopes():
    files = ["stack.json", "model-bom.csv", "logical-lands.csv", "graph.json"]
    seals = {f: digest(PCB / f) for f in files}
    data = read(PCB / "stack.json")
    with (PCB / "model-bom.csv").open("r", encoding="utf-8-sig", newline="") as stream:
        parts = list(csv.DictReader(stream))
    with (PCB / "logical-lands.csv").open("r", encoding="utf-8-sig", newline="") as stream:
        pads = list(csv.DictReader(stream))
    out = {}
    for i in data:
        k = i["instance"]
        chip = [v for v in parts if v["instance"] == k]
        refs = [v["ref"] for v in chip if v["population"] == "candidate"]
        pins = [v["terminal"] for v in pads if v["instance"] == k]
        if len(pins) != len(set(pins)) or len(refs) != len(set(refs)):
            raise ValueError(("duplicate", k))
        sub = [v["ref"] for v in chip if v["population"] == "DNP"]
        if sub != i["skip"] or len(chip) != len(refs) + len(sub):
            raise ValueError("population")
        if i["net_id"] is not None and (len(refs) != i["installed"] or len(pins) != i["pads"]):
            raise ValueError(("component count", k))
        active = [v for v in refs if not (i["net_id"] == "ISP" and v == "JF")]
        if i["net_id"] == "Sensor":
            active = []
        out[k] = dict(network=i["net_id"], artwork=i["source"], archive=i["archive"],
                      nominal_core_mm=i["recorded_core_mm"], thickness_mm=i["finished_mm"],
                      assembled_box_mm=i["assembled_box_mm"], skipped=sub, original=refs, active=active,
                      disposition={"Sensor": "reference only", "ISP": "JF retired, 2x20 geometry only"}.get(
                          i["net_id"], "as modelled"), release=False)
    if len(out) != len(data) or len(parts) != sum(len(i["original"]) + len(i["skipped"]) for i in out.values()):
        raise ValueError("incomplete registry")
    return out, seals


def replacements(base, h, knee, masses):
    result = {}
    rawgeo = {}
    drops = set()
    for name in JOBS:
        registry = load_report(base, name)
        index = {t["id"]: t for t in registry["parts"]}
        paired = name in ("HipLimit", "Reducer")
        if name == "Reducer":
            import kinematics
            candidate = gears.build(h, knee - kinematics.STAND_KNEE)
        elif name == "HipLimit":
            candidate = stop.build(h)
        else:
            candidate = JOBS[name]()
        if set(candidate.entries) != set(index):
            raise ValueError(("missing", name))
        for key, piece in candidate.entries.items():
            item = index[key]
            mat = KINDS.get(piece.material, piece.material)
            if mat != KINDS.get(item["material_key"], item["material_key"]):
                raise ValueError(("material", key))
            density = masses[mat]
            for hand in (("Left", "Right") if paired else ("",)):
                tag = key + "_" + hand if hand else key
                geo = piece.geo.copy()
                if hand == "Right":
                    geo = geo.mirror(V(), Y)
                prior = [k.replace("_Left", "_Right") if hand == "Right" else k for k in piece.replacements]
                if drops.intersection(prior) or tag in result:
                    raise ValueError("duplicate part")
                drops.update(prior)
                if not math.isclose(geo.Volume, item["volume_mm3"], rel_tol=2.e-6, abs_tol=2.e-6):
                    raise ValueError(("posed volume", tag))
                group = ("Mod_03_Chassis_Frame_And_Bay" if key == "RevCowl" else
                         "Mod_07_Left_Leg_Assembly" if hand == "Left" else "Mod_08_Right_Leg_Assembly") if hand else (
                         "Mod_03_Chassis_Frame_And_Bay" if name == "Service" else "Mod_05_Head_Gimbal_Module")
                rawgeo[tag] = geo
                result[tag] = dict(id=tag, file=name, parent=group, zh_name=piece.title, material_key=mat,
                                   density_g_cm3=density, cmf=item["cmf"], volume_mm3=geo.Volume, box=bounds(geo),
                                   centroid_mm=list(centroid(geo)), mass_g=geo.Volume * density / 1000.,
                                   motion=piece.motion, replaces=prior, display_default=True)
    return result, rawgeo, drops


def parents(entries, frame):
    for tag in entries.values():
        matrix = frame["global_mm"][tag["parent"]]
        if matrix != frame["global_mm"]["Beni_Root"]:
            raise ValueError("non-identity module")


def covers(old, boards):
    inventory = {}
    assigned = {}
    for name, data in boards.items():
        anchor = old[name]
        if len(anchor["dims_mm"]) != 3 or max(abs(a-b) for a,b in zip(anchor["dims_mm"],data["assembled_box_mm"])) > .00001:
            raise ValueError(("anchor", name))
        binds = []
        for key, p in old.items():
            if name not in p["mating_targets"] or p["joint_type"] not in ("soldered", "soldered_smd", "laminated", "insert_mould"):
                continue
            if p["motion"] != anchor["motion"]:
                continue
            binds.append(key)
            assigned.setdefault(key, []).append(name)
        if not binds:
            raise ValueError(("no fitted object", name))
        for r in data["skipped"]:
            prefix, letter = name.split("_Substrate_")
            if prefix + "_" + r + "_" + letter in old:
                raise ValueError(("unpopulated", name, r))
        inventory[name] = binds
    return inventory


def setup(folder):
    old, frame, view = registration()
    densities = {i["material_key"]: i["density_g_cm3"] for i in old.values()}
    densities["POM"] = 1.41
    h, b = frame["attitude"]["joints_rad"]
    parts, geometry, obsolete = replacements(folder, h, b, densities)
    parents(parts, frame)
    if not obsolete.issubset(old) or set(parts).intersection(old):
        raise ValueError(("unknown retirement", obsolete.difference(old)))
    if any(not old[t]["display_default"] for t in obsolete):
        raise ValueError("inactive geometry counted twice")
    boards, seals = chip_envelopes()
    assignments = covers(old, boards)
    for name, keys in assignments.items():
        boards[name]["old_objects"] = keys
        boards[name]["mounted"] = [k for k in keys if k not in obsolete]
    visible = [k for k, v in old.items() if v["display_default"] and k not in obsolete]
    base = sum(q["mass_g"] for q in old.values() if q["display_default"])
    rollup = {}
    for name in JOBS:
        items = [v for v in parts.values() if v["file"] == name]
        before = sum(old[k]["mass_g"] for t in items for k in t["replaces"])
        after = sum(t["mass_g"] for t in items)
        rollup[name] = dict(before_g=before, after_g=after, delta_g=after-before)
    total = sum(old[k]["mass_g"] for k in visible) + sum(d["mass_g"] for d in parts.values())
    if abs(total - sum(v["delta_g"] for v in rollup.values()) - base) > 1.e-6:
        raise ValueError("mass closure")
    report = dict(version=App.Version()[:3], master=REFERENCE, pose_rad=[h, b], body_to_world=frame["global_mm"]["Beni_Root"],
                  parts=parts, superseded=sorted(obsolete), visible=len(visible) + len(parts), measured=False, release=False,
                  mass_g=dict(legacy=base, proposed=total, changes=rollup), densities="Prior assembly proxies except POM",
                  pom_density=POM, boards=boards, dependencies=seals,
                  local={k: digest(folder / k / "assembly.json") for k in JOBS})
    return old, frame, view, geometry, report


def apply(fc, old, frame, geometry, info):
    marks = []
    for key, meta in old.items():
        prior = fc.getObject(key)
        desired = meta["display_default"] and key not in info["superseded"]
        prior.Visibility = desired
        if key in info["boards"]:
            ctx = info["boards"][key]
            field(prior, "String", "LayoutId", ctx["network"] or "Passive")
            field(prior, "String", "SourceArtwork", ctx["artwork"])
            field(prior, "String", "Boundary", ctx["disposition"])
            field(prior, "StringList", "SelectedRefs", ctx["active"])
        marks.append(dict(meta, display_default=desired))
    for tag, item in info["parts"].items():
        parent = fc.getObject(item["parent"])
        ob = fc.addObject("Part::Feature", tag)
        parent.addObject(ob)
        if ob.Name != tag:
            raise ValueError(("duplicate id", tag, ob.Name))
        ob.Shape = geometry[tag].copy()
        ob.Label = item["zh_name"] + " · " + tag
        field(ob, "String", "SourceModule", item["file"])
        field(ob, "String", "Stock", item["material_key"])
        field(ob, "StringList", "Retired", item["replaces"])
        ob.Visibility = True
        marks.append(item)
    fc.recompute()
    return marks


def inspect(f, info, old, frame, geometry):
    with ZipFile(f) as z:
        masks = ElementTree.fromstring(z.read("GuiDocument.xml"))
    enabled = {i.get("name") for i in masks.findall(".//ViewProvider") if i.find(
        "./Properties/Property[@name='Visibility']/Bool").get("value") == "true"}
    geo = set(info["parts"])
    all_parts = set(old) | geo
    expected = {k for k, v in old.items() if v["display_default"] and k not in info["superseded"]} | geo
    if enabled & all_parts != expected or len(expected) != info["visible"]:
        raise ValueError(("GUI visibility", (enabled & all_parts) ^ expected))
    fc = App.openDocument(str(f))
    try:
        fc.recompute()
        kinds = {"Part::Feature", "Mesh::Feature"}
        live = {q.Name: q for q in fc.Objects if q.TypeId in kinds}
        if set(live) != all_parts or {k for k, v in live.items() if v.Visibility} != expected:
            raise ValueError(("document visibility", all_parts ^ set(live), {k for k,v in live.items() if v.Visibility} ^ expected))
        largest = 0.
        for key in all_parts:
            ob = live[key]
            if ob.TypeId == "Mesh::Feature":
                if ob.Mesh.CountFacets <= 0:
                    raise ValueError(("empty mesh", key))
            elif ob.Shape.isNull() or not ob.isValid():
                raise ValueError(("empty solid", key))
            if key in geo:
                d = delta(geometry[key], ob.Shape, key, .00001)
                largest = max(largest, d["volume_delta_mm3"])
            if key in info["boards"]:
                ctx = info["boards"][key]
                if ob.SourceArtwork != ctx["artwork"] or list(ob.SelectedRefs) != ctx["active"]:
                    raise ValueError(("lost reference designators", key))
                if not set(ctx["mounted"]).issubset(expected):
                    raise ValueError(("lost package", key))
            track = info["parts"][key]["parent"] if key in geo else frame["pegs"][key]
            group = fc.getObject(track)
            if ob not in group.Group:
                raise ValueError(("wrong frame", key, track))
        if digest(MASTER) != info["master"]:
            raise ValueError("original altered")
        return dict(native=len(live), visible=len(expected), superseded=len(info["superseded"]), groups=len(frame["groups"]),
                    largest_volume_delta_mm3=largest, boards=len(info["boards"]), sha=digest(f))
    finally:
        App.closeDocument(fc.Name)


def reread(directory, target):
    old, frame, _, geometry, info = setup(directory)
    master = directory / "BeniStudy.FCStd"
    info["check"] = inspect(master, info, old, frame, geometry)
    prior = read(directory / "stack.json")
    if target.exists() or target.resolve() == (directory / "stack.json").resolve():
        raise FileExistsError(target)
    current = json.loads(json.dumps(info, allow_nan=False))
    if {k: v for k, v in current.items() if k != "dependencies"} != {k: v for k, v in prior.items() if k != "dependencies"}:
        raise ValueError("native readback differs from assembly")
    packed(target, info)
    print(info["check"], [k for k in info["dependencies"] if info["dependencies"][k] != prior["dependencies"].get(k)])


def pack(directory, out):
    old, frame, view, geometry, info = setup(directory)
    out.mkdir(parents=True, exist_ok=True)
    f = out / "BeniStudy.FCStd"
    if f.exists():
        raise FileExistsError(f)
    print("registered", len(geometry), info["mass_g"], flush=True)
    packed(out / "stack.json", info)
    with TemporaryDirectory() as tmp:
        ref = Path(tmp) / "BeniSource.FCStd"
        shutil.copyfile(MASTER, ref)
        doc = App.openDocument(str(ref))
        doc.recompute()
        objects = apply(doc, old, frame, geometry, info)
        doc.saveAs(str(f))
        App.closeDocument(doc.Name)
        cmf = Path(tmp) / "cmf.json"
        packed(cmf, dict(parts=objects, cad_camera=view))
        inject_gui_document(str(f), str(cmf))
    info["check"] = inspect(f, info, old, frame, geometry)
    packed(out / "stack.json", info)
    print(info["check"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--readback", action="store_true")
    arg = p.parse_args()
    (reread if arg.readback else pack)(arg.folder, arg.out)
