from itertools import combinations, product
import re
import argparse
from tempfile import TemporaryDirectory

from pilot_native import (App, Part, V, ROOT, Import, Native, JOBS, EYES, PROBES, TOP, GLASS, OUTPUT, MASTER, REFERENCE,
                          digest, bounds, original, separation, delta, centroid, packed, inject_gui_document, json,
                          ElementTree, ZipFile, Path, math, gears)
from pilot_common import bbox_gap
from pilot_articulation import drive_parts

MATES = {
    "Service": [
        ("Battery_Data_Plate", "BayGuard"), ("Battery_Pack_Nose", "BayGuard"), ("PDB_Soldermask", "ServiceAnchors"),
        ("PDB_Soldermask", "ServiceClamp"), ("Fastener_PDB_1", "UpperTail"), ("PDB_Blade_Carrier", "UpperTail"),
        ("PDB_Blade_Housing", "UpperTail"), ("PDB_Terminations", "ServiceClamp"), ("BayGuard", "ServiceShell"),
        ("BayRevision", "ServiceShell"), ("ServiceBoard", "BayRevision"), ("BayGuard", "BayScrew2"),
        ("BayGuard", "BayScrew4"), ("ServiceLiner", "ServiceBoard"), ("ServiceLiner", "ServiceClamp")],
    "Camera": [
        ("Head_Cowl_Dorsal", "ChangeGlass"), ("Head_Prime_Glass_7", "ChangeGlass"), ("Head_Prime_Escutcheon", "SeatBond"),
        ("Head_Prime_Escutcheon", "CameraSeatFilm"), ("Head_Prime_Lip", "GuardFrame"), ("Head_Prime_Barrel", "CameraRegister"),
        ("Head_Prime_Pad", "CamPackage"), ("Head_Prime_Pad", "CameraCore"), ("Head_Speaker_Rear", "CameraTail"),
        ("Head_Cowl_Ventral", "CameraRegister"), ("Head_Cowl_Dorsal", "CameraRegister"), ("Head_EyeL_Mount", "CameraRegister"),
        ("CameraRegister", "CameraSeatFilm"), ("CamPixel", "Head_Prime_Barrel"), ("PlusSeat", "CameraLug"),
        ("MinusSeat", "CameraLug"), ("CameraBTB", "CameraTail"), ("CameraContacts", "CameraTail")],
    "Reducer": [("RevSun", "RevPlanet1"), ("RevAnnulus", "RevPlanet1"), ("RevAnnulus", "Knee_Key_Pins"),
                ("RevAnnulus", "Knee_Follower_Plate"), ("RevPlanet1", "Knee_Thrust_Washers"),
                ("RevPlanet1", "Knee_Gear_Bearings")],
    "HipLimit": [("RevCowl", "TravelRing"), ("RevDriver", "TravelRing"), ("RevCowl", "RevDriver")]
}


def evaluate(name, geometry):
    aabb = {k: bounds(v) for k, v in geometry.items()}
    studied, checks = {}, {}
    if name != "Reducer":
        for p, q in combinations(geometry, 2):
            if bbox_gap(aabb[p], aabb[q]) > .195:
                continue
            u = separation(geometry[p], geometry[q])
            if u["overlap_mm3"] > 1.e-6:
                raise ValueError(("overlap", p, q, u))
            studied[p + "/" + q] = u["clearance_mm"]
    def item(key):
        if key in geometry:
            return geometry[key]
        return gears.retained(key) if name == "Reducer" else original(key)
    for p, q in MATES[name]:
        probe = separation(item(p), item(q))
        if probe["overlap_mm3"] > 1.e-6:
            raise ValueError(("reference", p, q, probe))
        checks[p + "/" + q] = probe
    fail = None
    if name == "Service":
        fail = separation(original("Battery_Bay_Housing"), item("ServiceShell"))
        if fail["overlap_mm3"] < 8. or checks["BayRevision/ServiceShell"]["clearance_mm"] <= 0.:
            raise ValueError("old housing challenge")
        for key in ("BayScrew2", "BayScrew4"):
            if checks["BayGuard/" + key]["clearance_mm"] > 1.e-5:
                raise ValueError("loose screw")
    if name == "Camera":
        for u in ("Head_Prime_Escutcheon", "CameraRegister"):
            if checks[u + "/CameraSeatFilm"]["clearance_mm"] > .00001:
                raise ValueError("mount floating")
        rotated = item("CameraLug").copy()
        rotated.rotate(V(0., 0., 68.75), V(1., 0., 0.), 180.)
        fail = separation(rotated, item("CameraRegister"))
        if fail["overlap_mm3"] < .0001:
            raise ValueError(("key", fail))
    return dict(contacts=checks, local_close_pairs=studied, assembly_fault=fail)


def view(components, direction):
    boxes = [t["box"] for t in components]
    lo = [min(t[0][i] for t in boxes) for i in range(3)]
    hi = [max(t[1][i] for t in boxes) for i in range(3)]
    focus = (V(*lo) + V(*hi)) / 2.
    rot = App.Rotation(V(), V(0, 0, 1), V(*direction), "ZYX")
    size = max(max(abs(p[j]) for j in (0, 1)) for p in [
        rot.inverted().multVec(V(*q) - focus) for q in product(*zip(lo, hi))]) * 2.12
    pos = focus + rot.multVec(V(0, 0, 520.))
    return dict(position=" ".join("%.8f" % v for v in pos),
                orientation=" ".join("%.8f" % v for v in (*rot.Axis, rot.Angle)), height=round(size, 5))


def visibility(path, ids):
    with ZipFile(path) as z:
        order = ElementTree.fromstring(z.read("GuiDocument.xml"))
        items = order.findall(".//ViewProvider")
        if not items:
            raise ValueError("missing GUI view")
        showing = set()
        for v in items:
            flag = v.find("./Properties/Property[@name='Visibility']/Bool").get("value")
            if flag == "true":
                mat = v.find("./Properties/Property[@name='ShapeAppearance']/MaterialList").get("file")
                if not z.read(mat):
                    raise ValueError("material")
                showing.add(v.get("name"))
        if showing != set(ids):
            raise ValueError(("gui visibility", showing ^ set(ids)))


def native_check(path, manifest, name, nominal):
    keys = [item["id"] for item in manifest["parts"]]
    visibility(path, keys)
    fc = App.openDocument(str(path))
    try:
        fc.recompute()
        live = {k: fc.getObject(k) for k in keys}
        shown = {o.Name for o in fc.Objects if o.Visibility and hasattr(o, "Shape")}
        if set(keys) != shown:
            raise ValueError(("native visibility", shown ^ set(keys)))
        first = {k: delta(nominal[k], ob.Shape, k, 1.e-5) for k, ob in live.items()}
        field, diff, consumers = PROBES[name]
        initial = getattr(fc.Dimensions, field).Value
        setattr(fc.Dimensions, field, initial + diff)
        fc.recompute()
        if not all(o.isValid() for o in fc.Objects):
            raise ValueError("edit unsuccessful")
        signal = {k: o.Shape.Volume - nominal[k].Volume for k, o in live.items()}
        if {k for k, d in signal.items() if abs(d) > 1.e-5} != set(consumers):
            raise ValueError(("unexpected edit", field, signal))
        setattr(fc.Dimensions, field, initial)
        fc.recompute()
        restore = {k: delta(nominal[k], ob.Shape, k, 1.e-5) for k, ob in live.items()}
        if not all(o.isValid() for o in fc.Objects):
            raise ValueError("restore unsuccessful")
        response = dict(field=field, default_mm=initial, delta_mm=diff, delta_volumes_mm3=signal,
                        max_restore_volume_error_mm3=max(t["volume_delta_mm3"] for t in restore.values()))
        return dict(start=first, edit=response, checks=evaluate(name, {k: v.Shape.copy() for k, v in live.items()}))
    finally:
        App.closeDocument(fc.Name)


def step_check(path, order, nominal):
    text = path.read_text("ascii", errors="replace")
    tags = re.findall(r"= PRODUCT\('([^']*)',", text)
    if tags[1:] != order:
        raise ValueError(("STEP labels", tags, order))
    whole = Part.read(str(path))
    layers = whole.childShapes()
    if len(layers) != len(order):
        raise ValueError(("STEP children", len(layers), len(order)))
    results = {}
    for k, layer in zip(order, layers):
        results[k] = delta(nominal[k], layer, k, .0001)
        if len(layer.Solids) > 1:
            loose = list(layer.Solids)
            for shape in nominal[k].Solids:
                def distance(j):
                    t = loose[j]
                    return ((centroid(shape) - centroid(t)).Length +
                            abs(t.Volume - shape.Volume) / max(shape.Volume, .0001) +
                            max(abs(a - b) for x, y in zip(bounds(shape), bounds(t)) for a, b in zip(x, y)))
                i = min(range(len(loose)), key=distance)
                delta(shape, loose.pop(i), k, .0001)
    return dict(components=results, solids=len(whole.Solids), volume_mm3=whole.Volume)


def export(directory, name):
    target = directory / name
    target.mkdir(parents=True, exist_ok=True)
    f = target / (name + ".FCStd")
    s = target / (name + ".step")
    if f.exists() or s.exists():
        raise FileExistsError("Use a clean trial folder")
    r = JOBS[name]()
    n = Native(r)
    n.populate()
    records = [dict(id=k, title=c.title, material_key=GLASS.get(k, c.material), cmf=dict(hex=c.rgb), display_default=True,
                    geometry=n.parts[k].TypeId, role=c.motion, basis=c.datum, change=c.mode, replaces=list(c.replacements),
                    box=bounds(c.geo), centroid_mm=list(centroid(c.geo)), volume_mm3=c.geo.Volume,
                    solids=len(c.geo.Solids), faces=len(c.geo.Faces)) for k, c in r.entries.items()]
    report = dict(name=name, label=TOP[name], version=App.Version()[:3], source=REFERENCE, parts=records,
                  variables_mm=n.vars, layout=r.data, cad_camera=view(records, EYES[name]), release=False)
    aux = [dict(id=o.Name, display_default=False) for o in n.aux + [n.settings]]
    keys = list(r.entries)
    components = [n.parts[k] for k in keys]
    Import.export(components, str(s))
    for k, ob in zip(keys, components):
        ob.Label = k + " · " + r.entries[k].title
    n.doc.recompute()
    n.doc.saveAs(str(f))
    App.closeDocument(n.doc.Name)
    with TemporaryDirectory() as tmp:
        manifest = Path(tmp) / "cmf.json"
        packed(manifest, dict(parts=records + aux, cad_camera=report["cad_camera"]))
        inject_gui_document(str(f), str(manifest))
    nominal = {k: r[k] for k in r.entries}
    report["files"] = {file.name: digest(file) for file in (f, s)}
    packed(target / "assembly.json", report)
    step = step_check(s, keys, nominal)
    result = native_check(f, report, name, nominal)
    report["checks"] = dict(native=result, step=step)
    if report["files"] != {file.name: digest(file) for file in (f, s)}:
        raise ValueError("changed on verification")
    packed(target / "assembly.json", report)
    print(name, len(records), len(n.vars), step["solids"], result["edit"]["field"], flush=True)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    if digest(MASTER) != REFERENCE:
        raise ValueError("master")
    args.out.mkdir(parents=True, exist_ok=True)
    for name in args.names or list(JOBS) + ["articulation"]:
        if name == "articulation":
            packed(args.out / "articulation.json", drive_parts())
        else:
            export(args.out, name)


if __name__ == "__main__":
    main()
