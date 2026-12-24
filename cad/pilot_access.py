import argparse
from pathlib import Path
import math

from pilot_pack import App, packed, read, registration
from pilot_common import ROOT, Part, V, X, Y, Z, axial, cuboid, radiused, unite, group, digest, bounds, separation, bbox_gap
from pilot_bay import Layout

ROOT_DIR = ROOT / "deliveries/prototype/mechanics"
ZONES = [[[-226, -63, -36], [-22, 63, 44]], [[2, -16, 63], [33, 16, 165]], [[-36, 13, 27], [-35, 17, 78]]]
BAY = Layout()


def write_facet(geo, target, raw=False):
    import MeshPart
    mesh = geo if raw else MeshPart.meshFromShape(Shape=geo, LinearDeflection=.004, AngularDeflection=.12, Relative=False)
    mesh.write(str(target))
    return dict(file=target.name, digest=digest(target), facets=mesh.CountFacets, mesh_only=raw)


def start(root, out):
    stack = read(root / "stack.json")
    master = root / "BeniStudy.FCStd"
    if stack["check"]["sha"] != digest(master):
        raise ValueError("changed assembly")
    return master, stack


def cache(root, out):
    master, stack = start(root, out)
    old, _, _ = registration()
    scene = out / "scene"
    prior = read(out / "fixture.json") if (out / "fixture.json").is_file() else {}
    if prior and prior["assembly"] != digest(master):
        raise ValueError("cache belongs to another assembly")
    scene.mkdir(exist_ok=bool(prior), parents=True)
    fc = App.openDocument(str(master))
    fc.recompute()
    offset = fc.getObject("Beni_Root").getGlobalPlacement().inverse()
    desired = {k for k, p in old.items() if p["display_default"]} - set(stack["superseded"])
    edited = stack["parts"]
    names = {o.Name for o in fc.Objects if o.TypeId in ("Part::Feature", "Mesh::Feature") and o.Visibility}
    if names != desired | set(edited) or len(names) != stack["visible"]:
        raise ValueError("wrong visibility")
    entries, boxes = {}, {}
    for k in sorted(names):
        if prior:
            box = prior["bounds"][k]
            boxes[k] = box
            if not any(bbox_gap(box, zone) < 2 for zone in ZONES):
                continue
            if k in prior["objects"]:
                tag = prior["objects"][k]
                if digest(scene / tag["file"]) != tag["digest"]:
                    raise ValueError(("changed mesh", k))
                if "shape" in tag and digest(scene / (k + ".brep")) != tag["shape"]:
                    raise ValueError(("changed solid", k))
                entries[k] = tag
                continue
        o = fc.getObject(k)
        raw = o.TypeId == "Mesh::Feature"
        item = o.Mesh.copy() if raw else o.Shape.copy()
        item.Placement = offset.multiply(o.getGlobalPlacement())
        if raw:
            b = item.BoundBox
            box = [[b.XMin, b.YMin, b.ZMin], [b.XMax, b.YMax, b.ZMax]]
        else:
            box = bounds(item, 8)
        boxes[k] = box
        if not any(bbox_gap(box, zone) < 2 for zone in ZONES):
            continue
        tag = write_facet(item, scene / (k + ".stl"), raw)
        ref = edited[k] if k in edited else old[k]
        tag.update(parent=ref.get("parent_group", ref.get("parent")), motion=ref["motion"])
        if not raw:
            dst = scene / (k + ".brep")
            item.exportBrep(str(dst))
            tag["shape"] = digest(dst)
        entries[k] = tag
        if len(entries) % 120 == 0:
            print(len(entries), k, flush=True)
    App.closeDocument(fc.Name)
    packed(out / "fixture.json", dict(assembly=digest(master), objects=entries, bounds=boxes, zones=ZONES))
    print("assets", len(entries), flush=True)


HANDS = {
    "P50": dict(thumb=[60.5, 17.4, 20.1, 17.2], index=[71.1, 14., 15.5, 13., 18., 16.8], palm=[83.1, 103.2]),
    "P95": dict(thumb=[66.3, 19.4, 22., 19.1], index=[77.2, 15.6, 17.1, 14.4, 19.4, 18.5], palm=[89.5, 111.7]),
}
HAND_REF = dict(credit="河内まき子、2012　AIST日本人の手の寸法データ",
                source="https://www.airc.aist.go.jp/dhrt/hand/index.html",
                data="https://www.airc.aist.go.jp/dhrt/hand/data/",
                male_n=327, years=[18, 64], units="mm",
                thumb=["L09", "N11", "B05", "D01"], index=["L10", "N12", "B07", "D03", "B06", "D02"],
                palm=["B03", "L04"], cases=HANDS,
                approximation="Independent marginal measurements. Straight finger volume, no tissue compression or reach claim. Joint stations at 0.24 / 0.53 length are design assumptions. Palm thickness 30 is a fixture allowance.")
TRAVEL = 1.72
REFERENCE = dict(shell=4.55, generic_shell=6.20, generic_tolerance=.20, tongue=4.45, tongue_tol=.10, steel_min=6.51, width=12.35, height=6.50,
                 plug_max=[8.28, 2.43], grip_length=30., receive_min=[8.32, 2.52], min_gap=.05,
                 receptacle="https://gct.co/files/drawings/usb4725.pdf",
                 dimensions="https://www.usb.org/sites/default/files/USB_Type-C_Compliance_Document_rev_1_2.pdf#page=48",
                 mating="https://www.usb.org/sites/default/files/USB%20Type-C%20Spec%20R2.0%20-%20August%202019_0.pdf#page=42",
                 status="Interface gauges only. GCT USB4725 A3 section A-A stop, simplified tongue, assumed boot length. 6.20 is an alternative reference, not a vendor datum.")


def finger(name, dims, end, direction, target, z):
    l, tip, near, d = dims[:4]
    far, thick = (near, d) if name == "thumb" else dims[-2:]
    def segment(a, b, width, height):
        return radiused(end - b, end - a, target + direction * width / 2, z, width, height, min(width, height) * .4)
    touch = segment(0., l * .24, d, tip)
    face = [e for e in touch.Edges if min(v.Point.x for v in e.Vertexes) > end - .0001]
    touch = touch.makeFillet(min(d, tip) * .36, face)
    return unite([touch, segment(l * .24, l * .53, d, near), segment(l * .53, l, thick, far)])


def pinch(which, x, y, z, half, spin=0):
    data = HANDS[which]
    pair = {"thumb": finger("thumb", data["thumb"], x, 1, y + half, z),
            "index": finger("index", data["index"], x, -1, y - half, z)}
    w, span = data["palm"]
    front = x - min(data[k][0] for k in pair)
    pair["palm"] = radiused(front - span, front, y, z, max(w, 2 * half + 18), 30., 9.)
    if spin:
        for geo in pair.values():
            geo.rotate(V(x, y, z), X, spin)
    return pair


def screwdriver(y, z, x, shaft, reach):
    tip = unite([cuboid(x - .85, x + .53, y - a, y + a, z - b, z + b)
                 for a, b in [(.19, .99), (.99, .19)]])
    return {"bit": tip, "stem": axial(x - reach, x - .85, y, z, shaft),
            "handle": axial(x - reach - 65., x - reach, y, z, 9.),
            "twist": axial(x - reach - 56., x - reach - 6., y, z, 31.)}


def plug(depth, width, height):
    y, z = BAY.centre, BAY.level
    nose = BAY.mouth + depth
    start = nose - REFERENCE["steel_min"]
    metal = radiused(start, nose, y, z, *REFERENCE["plug_max"], 1.215)
    void = radiused(nose - 4.85, nose + .1, y, z, 6.805, 1.275, .18)
    handle = radiused(start - REFERENCE["grip_length"], start, y, z, width, height, height * .39)
    wire = axial(start - REFERENCE["grip_length"] - 80., start - REFERENCE["grip_length"], y, z, 2.15)
    return dict(barrel=handle, shell=metal.cut(void), cable=wire)


def mating_sample():
    x, y, z = BAY.mouth, BAY.centre, BAY.level
    d = REFERENCE["shell"]
    void = radiused(x - .10, x + d, y, z, 8.34, 2.56, 1.10)
    tongue = radiused(x + d - REFERENCE["tongue"], x + d, y, z, 6.69, .70, .23)
    return void, tongue


def grip_cable():
    y, z = BAY.centre, BAY.level
    face = BAY.mouth + REFERENCE["shell"] - REFERENCE["steel_min"]
    junction, exit_x, loop, wire = -85., -92., 25., 2.15
    neck = radiused(junction, -54., y, z, 8., 6.5, 2.5)
    boot = radiused(-54., face, y, z, REFERENCE["width"], REFERENCE["height"], 2.5)
    elbow_start = V(exit_x, y, z)
    bend = Part.Face(Part.Wire(Part.makeCircle(wire, elbow_start, X))).revolve(
        V(exit_x, y, z - loop), -Y, 90)
    extension = Part.makeCylinder(wire, 24., V(exit_x - loop, y, z - loop), -Z)
    cable = unite([axial(exit_x, junction, y, z, wire), bend, extension])
    if len(cable.Solids) != 1 or bounds(cable)[0][2] > -31:
        raise ValueError("cable exit")
    return dict(boot=boot, neck=neck, cable=cable)


def probes():
    y, z = BAY.centre, BAY.level
    for which in HANDS:
        for x in [-68., -71.5, -74., -76.]:
            yield f"{which}_latch_{-x:g}", pinch(which, x, 0., -2.05, 31.50)
        for back in [2., 7., 12., 17., 22.]:
            for spin in ([0, 90] if back in [2., 12.] else [0]):
                yield f"{which}_plug_{back:g}_{spin}", pinch(which, BAY.mouth - back, y, z,
                                                             REFERENCE["height" if spin else "width"] / 2, spin)
        yield which + "_neck", pinch(which, BAY.mouth - 22., y, z, 4.)
        yield which + "_cover", pinch(which, BAY.cover + 1.3, y, z + 1.75, 11.9)
        yield which + "_flex", pinch(which, -35.23, 14.88, 30.2, 3.04)
    for i, (sy, sz, cy, cz) in enumerate(BAY.pattern, 1):
        xx = (BAY.cover if sz > 0 else BAY.front) + .047
        yield f"driver_{i}", screwdriver(cy, cz, xx, 1.35, 60.)
        yield f"short_{i}", screwdriver(cy, cz, xx, 3.50, 15.)
        yield f"sight_{i}", dict(axis=axial(xx - 118, xx - .06, cy, cz, .4))
    for case, depth, width, height in [("gct", REFERENCE["shell"], 12.35, 6.5),
                                       ("old", 4.45, 12.35, 6.5), ("nom", 6.20, 12.35, 6.5),
                                       ("long", 6.40, 12.35, 6.5), ("wide", 6.40, 15., 9.),
                                       ("slim", 6.40, 10., 5.)]:
        yield case, plug(depth, width, height)
    yield "loom", grip_cable()
    yield "pull", {"pad": axial(-43.2, BAY.cover, y, z, 2.55),
                   "rod": axial(-104., -43.2, y, z, 1.9)}
    yield "press", dict(stamp=cuboid(14.53, 16.43, -3.85, 3.85, 72.4325, 73.36),
                        rod=Part.makeCylinder(.93, 59., V(15.48, 0., 73.36), Z))
    yield "grip", dict(pad=cuboid(-35.905, -35.295, 13.55, 16.21, 28., 30.71),
                       stem=cuboid(-35.89, -35.37, 13.74, 16.02, 30.71, 63.))
    yield "view", dict(press=Part.makeCylinder(.60, 68., V(15.48, 0, 72.44), Z),
                       port=axial(-155., BAY.mouth - .02, y, z, 1.),
                       guard=axial(-155., BAY.cover - .02, y, z, 1.))


def gauges(root, out):
    master, stack = start(root, out)
    data = {}
    tools = out / "tools"
    tools.mkdir(exist_ok=True)
    for k, parts in probes():
        data[k] = {}
        for tag, geo in parts.items():
            if not geo.isValid() or geo.Volume <= 0:
                raise ValueError((k, tag))
            name = k + "_" + tag
            row = write_facet(geo, tools / (name + ".stl"))
            path = tools / (name + ".brep")
            geo.exportBrep(str(path))
            data[k][tag] = dict(**row, shape=digest(path), box=bounds(geo), volume=round(geo.Volume, 5))
    packed(out / "tools.json", dict(assembly=digest(master), tool=data, hand=HAND_REF, plug=REFERENCE, travel=TRAVEL))
    print("gauges", len(data))


def shifted(a, x=0., y=0., z=0.):
    new = a.copy()
    new.translate(V(x, y, z))
    return new


def volume(a, b):
    q = a.common(b)
    if q.isNull():
        return 0.
    if not q.isValid():
        raise ValueError("invalid OCC result")
    return round(sum(abs(s.Volume) for s in q.Solids), 8)


def native_fixture(root, out, geo, replacement):
    from pilot_native import inject_gui_document
    from pilot_preview import stream
    destination = out / "insertion"
    destination.mkdir(exist_ok=True)
    dst = destination / "Insertion.FCStd"
    step = destination / "Insertion.step"
    if dst.exists() or step.exists():
        raise FileExistsError("choose a clean review folder")
    stack = read(root / "stack.json")
    items = []
    parts = []
    doc = App.newDocument("Insertion")
    def add(key, label, body, color, group_id):
        obj = doc.addObject("Part::Feature", key)
        obj.Label = label
        if not body.isValid() or body.Volume <= 0 or obj.Name != key:
            raise ValueError(("display body", key, obj.Name))
        obj.Shape = body
        obj.addProperty("App::PropertyString", "Operation", "Assembly")
        obj.Operation = group_id
        info = dict(id=key, title=label, cmf=dict(hex=color), rgb=color, group=group_id, display_default=True,
                    count=len(body.Solids), box=bounds(body), volume=round(body.Volume, 6))
        items.append(info)
        parts.append(obj)

    for key in ["ServiceBoard", "ShieldLands", "ServiceLiner", "ServiceClamp", "ServiceShell",
                "ServiceAnchors", "ServiceFeet", "ServicePads", "UpperTail", "UpperFilm", "UpperTracks",
                "UpperFeet", "UpperWets", "BayScrew1", "BayScrew3"]:
        row = stack["parts"][key]
        add(key, row["zh_name"], geo(key), row["cmf"]["hex"], "board")
    add("DoorSample", "电池仓剖面 · 保留两侧握持通道",
        geo("BayRevision").common(cuboid(-80, -32, -35, 35, 4., 23.8)), "ccd2d7", "wall")
    add("SeatSample", "USB4725 A–A 截面量规 · 触点待核", replacement, "30393e", "board")
    for tag, obj in grip_cable().items():
        title, rgb = {"boot": ("保护套", "3b5a65"), "neck": ("窄握柄 · 8 mm", "178696"),
                      "cable": ("线缆 · 25 mm 弯曲半径", "35444d")}[tag]
        add("Lead_" + tag, title, obj, rgb, "plug")
    add("PlugGauge", "插头外形量规", plug(REFERENCE["shell"], 12.35, 6.5)["shell"], "becad2", "plug")
    for tag, obj in pinch("P95", BAY.mouth - 22, BAY.centre, BAY.level, 4.).items():
        add("Hand_" + tag, {"thumb": "拇指", "index": "食指", "palm": "手掌"}[tag] + " · P95 包络",
            obj, "e5ac78" if tag != "index" else "e19656", "hand")
    doc.recompute()
    doc.saveAs(str(dst))
    Part.export(parts, str(step))
    App.closeDocument(doc.Name)
    direction = V(-.33, -.75, .54)
    direction.normalize()
    rot = App.Rotation(V(), Z, direction, "ZYX")
    position = V(-114, -2., 9.) + direction * 520.
    fmt = lambda a: " ".join(f"{n:.8f}" for n in a)
    view = dict(position=fmt(position), orientation=fmt([*rot.Axis, rot.Angle]), height=242.)
    fn = out / "look.json"
    packed(fn, dict(parts=items, cad_camera=view))
    inject_gui_document(str(dst), str(fn))
    reopened = App.openDocument(str(dst))
    reopened.recompute()
    preview = []
    for spec in items:
        obj = reopened.getObject(spec["id"])
        if obj is None or obj.Operation != spec["group"] or not obj.Shape.isValid():
            raise ValueError(spec["id"])
        geo1 = obj.Shape
        if abs(geo1.Volume - spec["volume"]) > .0001 or len(geo1.Solids) != spec["count"] or bounds(geo1) != spec["box"]:
            raise ValueError(("lost feature", spec["id"]))
        preview.append(dict(spec, mesh=stream(geo1, .014)))
    App.closeDocument(reopened.Name)
    roundtrip = Part.read(str(step))
    count = sum(i["count"] for i in items)
    error = abs(sum(i["volume"] for i in items) - sum(abs(s.Volume) for s in roundtrip.Solids))
    if not roundtrip.isValid() or len(roundtrip.Solids) != count or error > .05:
        raise ValueError(("STEP readback", error, count, len(roundtrip.Solids)))
    packed(out / "present.json", dict(components=preview, source=digest(dst)))
    return dict(parts=items, fcstd=digest(dst), step=digest(step), solids=count, delta_mm3=error)


def confirm(root, out):
    master, stack = start(root, out)
    fixture = read(out / "fixture.json")
    if fixture["assembly"] != digest(master):
        raise ValueError("stale reference")
    from functools import lru_cache
    @lru_cache(None)
    def geo(k):
        name = out / "scene" / (k + ".brep")
        if digest(name) != fixture["objects"][k]["shape"]:
            raise ValueError(("stale solid", k))
        body = Part.Shape()
        body.read(str(name))
        return body

    gap = {}
    cover = geo("BayRevision")
    for side, direction in (("Left", -1.), ("Right", 1.)):
        tab = geo("Battery_QuickRelease_Latch" + ("_Right" if direction > 0 else ""))
        for h in (0., .86, 1.47, TRAVEL):
            gap[f"lock_{side}_{h:g}"] = volume(shifted(tab, -.74, direction * h), cover)
        if min(gap[f"lock_{side}_{h:g}"] for h in [0., .86]) < 1. or gap[f"lock_{side}_{TRAVEL:g}"]:
            raise ValueError("battery latch")
    screw = {}
    for i, (_, t, y, z) in enumerate(BAY.pattern, 1):
        seat = cover if t < 0 else geo("BayGuard")
        bolt = geo("BayScrew" + str(i))
        x = (BAY.front if t < 0 else BAY.cover) + .047
        drive = screwdriver(y, z, x, 1.35, 60.)
        torques = {}
        for theta in (0., 1., 2., 3., 4., 5., 6., 8.):
            bit = drive["bit"].copy()
            bit.rotate(V(x, y, z), X, theta)
            torques[str(theta)] = volume(bit, bolt)
        volumes = [volume(shifted(bolt, -f), seat) for f in (0., .015, .125, .80, 1.4, 4.25)]
        if any(volumes) or torques["0.0"] > 0 or torques["8.0"] <= .0001:
            raise ValueError((i, volumes, torques))
        screw[f"withdraw_{i}"] = dict(seat_intersection_mm3=volumes, driver_rotation_contact_mm3=torques,
                                      first_interference_deg=next(float(t) for t, v in torques.items() if v > .000001))
    cavity, tongue = mating_sample()
    body = geo("ServiceBody")
    ref = body.cut(cavity).fuse(tongue).removeSplitter()
    if len(ref.Solids) != 1 or not ref.isValid() or volume(ref, geo("ServiceShell")):
        raise ValueError("socket sample geometry")
    cases = {}
    for depth in (4.45, 4.55, 4.90, 6.00, 6.20, 6.40):
        stamp = plug(depth, 12.35, 6.5)
        metal = stamp["shell"]
        cases[str(depth)] = dict(old_mm3=volume(body, metal), lands_mm3=volume(geo("ServiceTongue"), metal),
                                 ref_mm3=volume(ref, metal), shield_mm3=volume(geo("ServiceShell"), metal),
                                 overmold_mm3=volume(cover, stamp["barrel"]),
                                 face_gap_mm=round(REFERENCE["steel_min"] - depth, 4))
    if cases["4.45"]["old_mm3"] or cases["4.55"]["old_mm3"] <= 0. or cases["4.55"]["ref_mm3"] or not cases["6.2"]["ref_mm3"]:
        raise ValueError(("did not detect interference", cases))
    restored = dict(baseline=volume(body, plug(4.55, 12.35, 6.5)["shell"]),
                    restored=digest(master) == fixture["assembly"])
    if not restored["restored"] or restored["baseline"] != cases["4.55"]["old_mm3"]:
        raise ValueError("changed static geometry")
    arcs = sorted(round(e.Curve.Radius, 6) for e in geo("CameraTail").Edges if isinstance(e.Curve, Part.Circle))
    stackup = read(root / "Camera" / "assembly.json")["layout"]["contacts"]
    t = stackup["stack_mm"]
    if not arcs or abs(min(arcs) + .5 * t - stackup["radius"]) > .00001:
        raise ValueError(("FPC bend", arcs))
    bends = dict(radii_mm=arcs, thickness_mm=t, copper_layers=None, static_min_1_mm=t * 6,
                 static_min_2_mm=t * 12, dynamic_min_1_mm=t * 100, static_2_margin_mm=round(min(arcs) - 12 * t, 6),
                 dynamic_1_margin_mm=round(min(arcs) - 100 * t, 6),
                 basis="https://jlcpcb.com/blog/flexible-pcb-bend-radius")
    table = dict(assembly=fixture["assembly"], latch=gap, screws=screw, gauges=cases, rollback=restored,
                 fpc=bends, release=False)
    packed(out / "occ.json", table)
    print("OCC", gap, cases["4.55"], arcs, flush=True)
    table["native"] = native_fixture(root, out, geo, ref)
    packed(out / "confirmed.json", table)
    print("native", table["native"]["solids"], flush=True)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("task", choices=["cache", "gauges", "confirm"])
    cli.add_argument("out", type=Path)
    cli.add_argument("--root", type=Path, default=ROOT_DIR)
    args = cli.parse_args()
    globals()[args.task](args.root, args.out)


if __name__ == "__main__":
    main()
