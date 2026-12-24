import argparse
from functools import lru_cache
from pathlib import Path
import math

from pilot_bay import Layout, build
from pilot_common import App, Part, X, Y, Z, V, axial, bounds, cuboid, digest, group, original, profile, radiused, unite
from pilot_access import ROOT_DIR, shifted, volume
from pilot_pack import packed, read
from pilot_native import inject_gui_document
from pilot_preview import stream

G = Layout()
H = -15.24
K = 75.80
SKIN = 42.57
OUTSIDE = SKIN + 2.
RADIUS = 1.7
DRILL = 1.60
BORE = 4.95
PITCH = .4
THREAD = 4.10


def model_clamp(diameter=DRILL, depth=BORE):
    raw = build().recipes
    stock = unite([raw["strap"]] + raw["bushes"])
    start = G.wing + G.insert_stop
    holes = []
    r = diameter / 2.
    for _, _, y, z in G.pattern:
        body = axial(start - .05, start + depth, y, z, r)
        tip = Part.makeCone(r, 0., r / math.tan(math.radians(59)), V(start + depth, y, z), X)
        holes.append(body.fuse(tip).removeSplitter())
    return stock, holes, stock.cut(group(holes)).removeSplitter()


def clamp_native(out, scratch):
    stock, holes, trial = model_clamp()
    cam = read(ROOT_DIR / "Service/assembly.json")["cad_camera"]
    cam["height"] = 38.
    pose = V(-.70, -.58, .415)
    pose.normalize()
    vector = pose * 520. + V(-36, 0., G.level)
    cam["position"] = " ".join("%.9f" % t for t in vector)
    rot = App.Rotation(V(), Z, pose, "ZYX")
    cam["orientation"] = " ".join("%.9f" % t for t in [*rot.Axis, rot.Angle])
    dst, step = out / "TapBlank.FCStd", out / "TapBlank.step"
    if dst.exists() or step.exists():
        raise FileExistsError("choose a clean design directory")
    doc = App.newDocument("TapBlank")
    base = doc.addObject("Part::Feature", "ClampStock")
    base.Label = "背夹坯 · 未开孔"
    base.Shape = stock
    base.Visibility = False
    for key, value in (("Drill", DRILL), ("FullDepth", BORE), ("Pitch", PITCH), ("ThreadLength", THREAD)):
        base.addProperty("App::PropertyLength", key, "Tool")
        setattr(base, key, value)
    paths = []
    for i, (a, b, y, z) in enumerate(G.pattern, 1):
        x = G.wing + G.insert_stop
        bore = doc.addObject("Part::Cylinder", f"Pilot{i}")
        bore.Label = "攻丝前底孔 " + str(i)
        bore.Placement = App.Placement(V(x - .05, y, z), App.Rotation(Z, X))
        bore.setExpression("Radius", "ClampStock.Drill / 2")
        bore.setExpression("Height", "ClampStock.FullDepth + 0.05 mm")
        tip = doc.addObject("Part::Cone", f"Point{i}")
        tip.Placement = App.Placement(V(x + BORE, y, z), App.Rotation(Z, X))
        tip.Radius2 = 0.
        tip.setExpression("Radius1", "ClampStock.Drill / 2")
        tip.setExpression("Height", "ClampStock.Drill / 2 / tan(59)")
        tip.setExpression("Placement.Base.x", f"ClampStock.FullDepth + ({x:.5f} mm)")
        cutter = doc.addObject("Part::Fuse", f"Drill{i}")
        cutter.Base = bore
        cutter.Tool = tip
        for obj in (bore, tip, cutter):
            obj.Visibility = False
        paths.append(cutter)
    cuts = doc.addObject("Part::Compound", "HoleSet")
    cuts.Links = paths
    cuts.Visibility = False
    result = doc.addObject("Part::Cut", "ClampPilot")
    result.Base = base
    result.Tool = cuts
    result.Label = "四处攻丝底孔 · 未制螺纹"
    result.Visibility = True
    doc.recompute()
    if not result.Shape.isValid() or len(result.Shape.Solids) != 1 or abs(result.Shape.Volume - trial.Volume) > 1.e-5:
        raise ValueError(("tap feature", result.Shape.Volume, trial.Volume, [x.State for x in doc.Objects]))
    doc.saveAs(str(dst))
    Part.export([result], str(step))
    manifest = scratch / "blank_cmf.json"
    packed(manifest, dict(parts=[dict(id=o.Name, display_default=o.Name == "ClampPilot", cmf=dict(hex="87a5b3"))
                                 for o in doc.Objects], cad_camera=cam))
    App.closeDocument(doc.Name)
    inject_gui_document(str(dst), str(manifest))
    fc = App.openDocument(str(dst))
    fc.recompute()
    named = fc.getObject("ClampStock")
    item = fc.getObject("ClampPilot")
    measurements = []
    for d, h in [(DRILL, BORE), (1.65, BORE), (DRILL, BORE + .1), (DRILL, BORE)]:
        named.Drill = d
        named.FullDepth = h
        fc.recompute()
        new = item.Shape
        expected = stock.Volume - len(holes) * math.pi * (d / 2.)**2 * (h + d / 6. / math.tan(math.radians(59.)))
        if not new.isValid() or abs(new.Volume - expected) > .00001 or bounds(new) != bounds(trial):
            raise ValueError(("wrong tap volume", d, h, new.Volume, expected))
        measurements.append([d, h, round(new.Volume, 7)])
    if measurements[0] != measurements[-1] or measurements[1][2] >= measurements[0][2]:
        raise ValueError("dead parameter")
    App.closeDocument(fc.Name)
    restored = Part.read(str(step))
    if not restored.isValid() or abs(restored.Volume - trial.Volume) > .0001 or len(restored.Solids) != 1:
        raise ValueError("tap STEP readback")
    dims = sorted([(f.Surface.Radius, bounds(f)[1][0] - bounds(f)[0][0])
                   for f in restored.Faces if isinstance(f.Surface, Part.Cylinder)
                   and abs(f.Surface.Radius - DRILL / 2.) < .0001 and abs(f.Surface.Axis.dot(X)) > .9999])
    if len(dims) != 4 or any(abs(v - BORE) > .0001 for r, v in dims):
        raise ValueError(("through or damaged bore", dims))
    print("pilot", measurements, flush=True)
    return dict(blank=dict(fcstd=digest(dst), step=digest(step), bounds=bounds(restored), cylinders=dims,
                           volume_mm3=restored.Volume, edit_diameter_depth_volume=measurements,
                           unthreaded=True, thread_design_mm=THREAD, pitch_mm=PITCH, release=False))


def side_cylinder(radius, start, stop, x=H, z=K):
    return Part.makeCylinder(radius, stop - start, V(x, start, z), Y)


def support(gap=SKIN, floor=100.4, rear=11.0):
    top = floor + 2.
    side = gap + 2.
    outline = [(-side, K), (-side, top - 6), (-side + 6, top), (side - 6, top), (side, top - 6),
               (side, K), (gap, K), (gap, floor - 4.86), (gap - 4.86, floor), (-gap + 4.86, floor),
               (-gap, floor - 4.86), (-gap, K)]
    bridge = profile(H - rear, H + 11., outline)
    foot = side_cylinder(7., gap, side)
    seats = [foot, foot.mirror(V(), Y)]
    boss = Part.makeCylinder(9.75, 3.2, V(H, 0., top - .1), Z)
    wings = []
    for p in (-5.75, 0., 5.75):
        wing = cuboid(H - 6., H + 6., p - 1.33, p + 1.33, top + 2.09, 118.80)
        crown = side_cylinder(6., p - 1.33, p + 1.33, H, 118.80)
        wings.append(wing.fuse(crown).removeSplitter())
    main = unite([bridge, boss, *wings, *seats])
    bores = group([side_cylinder(2.27, -54., 54.), side_cylinder(2.65, -14., 14., H, 118.80)])
    main = main.cut(bores).removeSplitter()
    if not main.isValid() or len(main.Solids) != 1:
        raise ValueError("mount disconnected")
    knobs = unite([side_cylinder(2., 38.04, side), side_cylinder(6.55, side, 47.5)])
    return {"Bridge": main, "FastenL": knobs, "FastenR": knobs.mirror(V(), Y)}


def preserve_mount(out, scratch, rig, registered):
    doc = App.newDocument("RoofFit")
    fn, step = out / "RoofFit.FCStd", out / "RoofFit.step"
    if fn.exists() or step.exists():
        raise FileExistsError(out)
    members, info = [], []
    vocabulary = {"Bridge": ("双侧支架 · 接口量规", "98bbc0"), "FastenL": ("左侧手拧件", "ce6740"),
                  "FastenR": ("右侧手拧件", "ce6740")}
    for k, v in {**registered, **rig}.items():
        item = doc.addObject("Part::Feature", k)
        label, rgb = vocabulary.get(k, (k, "c7d0d7"))
        item.Label = label
        item.Shape = v.copy()
        if k.startswith("Head_Accessory"):
            rgb = "caa668"
        if k.endswith("Insert"):
            rgb = "b39153"
        if k.endswith("Pad"):
            rgb = "373a3e"
        if k in rig:
            members.append(item)
        info.append(dict(id=k, title=label, cmf=dict(hex=rgb), rgb=rgb, count=len(v.Solids), volume=v.Volume,
                         box=bounds(v), group="moving" if k in rig else "head", display_default=True))
    doc.recompute()
    doc.saveAs(str(fn))
    Part.export(members, str(step))
    App.closeDocument(doc.Name)
    pose = V(.64, -.89, .53)
    pose.normalize()
    rot = App.Rotation(V(), Z, pose, "ZYX")
    frame = dict(position=" ".join("%.9f" % t for t in pose*520. + V(0, 0, 88.)),
                 orientation=" ".join("%.9f" % t for t in [*rot.Axis, rot.Angle]), height=172.)
    layout = scratch / "roof_cmf.json"
    packed(layout, dict(parts=info, cad_camera=frame))
    inject_gui_document(str(fn), str(layout))
    doc = App.openDocument(str(fn))
    doc.recompute()
    meshes = []
    for row in info:
        item = doc.getObject(row["id"])
        if not item or not item.Shape.isValid() or len(item.Shape.Solids) != row["count"]:
            raise ValueError(("roof readback", row["id"]))
        if abs(item.Shape.Volume - row["volume"]) > .0003 or bounds(item.Shape) != row["box"]:
            raise ValueError(("roof lost location", row["id"]))
        meshes.append(dict(row, mesh=stream(item.Shape, .028)))
    App.closeDocument(doc.Name)
    ref = Part.read(str(step))
    diff = abs(ref.Volume - sum(s.Volume for s in rig.values()))
    if diff > .001 or len(ref.Solids) != 3 or not ref.isValid():
        raise ValueError(("roof STEP", len(ref.Solids), diff))
    packed(scratch / "roof_view.json", dict(source=digest(fn), components=meshes))
    return dict(fcstd=digest(fn), step=digest(step), step_components=list(rig), volume_error_mm3=diff,
                dimension_scope="Simplified side interface and tool gauge. External camera, cross pin and exact proprietary fit excluded.")


def roof_check(root, out, scratch):
    data = read(root / "stack.json")
    manifest = read(ROOT_DIR.parents[2] / "web/assets/models/parts_manifest.json")
    if digest(root / "BeniStudy.FCStd") != data["check"]["sha"]:
        raise ValueError("unregistered scene")
    identity = {p["id"]: p for p in manifest["parts"]} if isinstance(manifest["parts"], list) else manifest["parts"]
    solids = ["Head_Cowl_Dorsal", "Head_Cowl_Ventral"]
    solids.extend("Head_Fin" + side + "_" + suffix for side in ("L", "R") for suffix in ("Insert", "Pad"))
    solids.extend(f"Head_Accessory_Pin{i}" for i in range(1, 6))
    solids.extend(["Head_Accessory_SeatL", "Head_Accessory_SeatR"])
    rig = support()
    pieces = {k: original(k) for k in solids}
    walls = [pieces[k] for k in solids[:2]]
    tests = []
    for k, obj in rig.items():
        for j, item in pieces.items():
            if obj.BoundBox.intersect(item.BoundBox):
                hit = volume(obj, item)
                if hit > .000001:
                    raise ValueError(("mount hit", k, j, hit))
                tests.append([k, j, hit])
    frame = rig["Bridge"]
    paths = {}
    for dz in (0., .2, 1., 2., 3., 4., 5., 6., 8., 10., 12., 15., 19., 24., 30., 35.):
        part = shifted(frame, z=dz)
        paths[str(dz)] = sum(volume(part, layer) for layer in walls)
    if max(paths.values()) > .000001:
        raise ValueError(("roof extraction", paths))
    bad = {"low": volume(shifted(frame, z=-4.), walls[0])}
    seats = {}
    for sig, side in ((1, "L"), (-1, "R")):
        key = "Head_Fin" + side
        embed = pieces[key + "_Insert"]
        shaft = original(key + "_Spindle")
        bad["ears_" + side] = volume(frame, original(key))
        bad["shift_" + side] = volume(shifted(rig["Fasten" + side], x=.25), embed)
        inner = min(f.Surface.Radius for f in embed.Faces if isinstance(f.Surface, Part.Cylinder))
        outer = max(f.Surface.Radius for f in shaft.Faces if isinstance(f.Surface, Part.Cylinder))
        sign = lambda s: sorted(v[1] * sig for v in bounds(s))
        lo, hi = sign(embed)
        tip, head = sign(rig["Fasten" + side])
        b = bounds(embed)
        x, z = [(b[0][j] + b[1][j]) / 2. for j in (0, 2)]
        if max(abs(H - x), abs(K - z), abs(outer - 2.), abs(inner - 2.014)) > .000001:
            raise ValueError("ear datum changed")
        installed = [key, key + "_Grip", key + "_Spindle"]
        seats[side] = dict(mount_mm=[x, sig * SKIN, z], insert_limits_mm=[lo, hi], insert_radial_clearance_mm=inner - outer,
                           axial_overlap_mm=hi - tip, removed=installed, removed_model_g=sum(identity[k]["mass_g"] for k in installed),
                           pad_thickness_mm=bounds(pieces[key + "_Pad"])[1][1] - bounds(pieces[key + "_Pad"])[0][1])
    mic = identity["Head_Cowl_Dorsal"]["detail"]["mic_xy"]
    unobstructed = []
    for x, y in mic:
        test = Part.makeCylinder(1.5, 58., V(x, y, 91.), Z)
        unobstructed.append(sum(volume(test, obj) for obj in rig.values()))
    vents = [(-45.40, y * s, z + 5.13, w, 2.57) for s in (-1, 1) for y, z, w in
             ((17.76, 74.21, 5.72), (6.96, 74.21, 12.04), (17.76, 68.66, 5.72))]
    vent_nozzles = group([cuboid(x - 12., x + 2., y-w/2., y+w/2., z-h/2., z+h/2.) for x, y, z, w, h in vents])
    vent_cover = sum(volume(vent_nozzles, obj) for obj in rig.values())
    bad["occlude"] = volume(shifted(frame, x=-8.), Part.makeCylinder(1.5, 58., V(*mic[-1], 91.), Z))
    if not all(v > 0 for v in bad.values()) or vent_cover or any(unobstructed):
        raise ValueError(("mount controls", bad, unobstructed, vent_cover))
    native = preserve_mount(out, scratch, rig, pieces)
    return dict(source=digest(root / "BeniStudy.FCStd"), fasteners=seats, assembled_pairs=tests, failed_mm3=bad,
                clearances=dict(mic_axis_mm3=unobstructed, microphone_xy=mic, mic_probe_diameter_mm=3.,
                                rear_vent_axis_mm3=vent_cover, vents_x_y_z_w_h=vents,
                                shell_roof_z_mm=bounds(walls[0])[1][2], saddle_bottom_z_mm=100.4,
                                pogo_to_saddle_mm=100.4 - max(bounds(pieces[f"Head_Accessory_Pin{i}"])[1][2] for i in range(1, 6))),
                lift_mm_vs_shell_overlap_mm3=paths, bridge_mm=bounds(frame), fixture=native, release=False)


def window_plate(root, out, scratch):
    from pilot_access import plug, grip_cable, pinch, write_facet
    ready = build()
    door = ready["BayGuard"]
    if abs(door.Volume - read(root / "stack.json")["parts"]["BayGuard"]["volume_mm3"]) > 1.e-5:
        raise ValueError("guard changed")
    dst = out / "ServiceBezel.FCStd"
    step = out / "ServiceBezel.step"
    if dst.exists() or step.exists():
        raise FileExistsError("moving design")
    doc = App.newDocument("ServiceBezel")
    base = doc.addObject("Part::Feature", "BayGuard")
    base.Label = "挡片毛坯与两处沉头座"
    base.Shape = door
    base.Visibility = False
    blank = doc.addObject("Part::Box", "Window")
    blank.Placement = App.Placement(V(G.cover - .1, G.centre - 6.5, G.level - 3.55), App.Rotation())
    blank.Length, blank.Width, blank.Height = 2., 13., 7.10
    blank.setExpression("Placement.Base.y", "-3 mm - Width / 2")
    blank.setExpression("Placement.Base.z", "17.8 mm - Height / 2")
    blank.Visibility = False
    doc.recompute()
    edges = [i+1 for i, e in enumerate(blank.Shape.Edges) if abs(e.tangentAt(0).dot(X)) > .99]
    tool = doc.addObject("Part::Fillet", "CornerTool")
    tool.Base = blank
    tool.Edges = [(i, 1.24, 1.24) for i in edges]
    tool.Visibility = False
    obj = doc.addObject("Part::Cut", "OpenBezel")
    obj.Base, obj.Tool = base, tool
    obj.Label = "上机量规 · 插接时保留四点支撑"
    obj.Visibility = True
    doc.recompute()
    doc.saveAs(str(dst))
    Part.export([obj], str(step))
    manifest = scratch / "bezel_cmf.json"
    cam = read(root / "Service/assembly.json")["cad_camera"]
    direction = V(-1., -.28, .23)
    direction.normalize()
    rot = App.Rotation(V(), Z, direction, "ZYX")
    cam["position"] = " ".join("%.9f" % t for t in (V(G.cover, G.centre, G.level)+520.*direction))
    cam["orientation"] = " ".join("%.9f" % t for t in [*rot.Axis, rot.Angle])
    cam["height"] = 31.
    packed(manifest, dict(parts=[dict(id=o.Name, display_default=o.Name == "OpenBezel", cmf=dict(hex="179792"))
                                 for o in doc.Objects], cad_camera=cam))
    App.closeDocument(doc.Name)
    inject_gui_document(str(dst), str(manifest))
    restored = App.openDocument(str(dst))
    trace = []
    for width in (13., 12.85, 13.):
        restored.getObject("Window").Width = width
        restored.recompute()
        trial = restored.getObject("OpenBezel").Shape.copy()
        check = door.cut(radiused(G.cover - .1, G.cover + 1.9, G.centre, G.level, width, 7.1, 1.24))
        if not trial.isValid() or len(trial.Solids) != 1 or abs(trial.Volume - check.Volume) > .00001:
            raise ValueError(("opening", trial.Volume, check.Volume))
        trace.append([width, round(trial.Volume, 6)])
    App.closeDocument(restored.Name)
    sample = Part.read(str(step))
    if (not sample.isValid() or len(sample.Solids) != 1 or abs(sample.Volume - trial.Volume) > .00005
            or trace[0] != trace[-1] or trace[0][1] >= trace[1][1]):
        raise ValueError(("window check", trace))
    pairs = {k: volume(ready[k], trial) for k in ["BayRevision","BayScrew1","BayScrew2","BayScrew3","BayScrew4",
                                                    "ServiceBody","ServiceShell","ServiceClamp"]}
    clear = {}
    for key, geo in {**grip_cable(), **pinch("P95", G.mouth - 22., G.centre, G.level, 4.)}.items():
        pairs[key] = volume(geo, trial)
    for dz, dy in [(0., 0.), (.2, -.2), (-.2, .2), (.2, .2), (-.2, -.2)]:
        shape = shifted(plug(6.4, 12.35, 6.5)["barrel"], y=dy, z=dz)
        clear[f"{dy:g},{dz:g}"] = dict(overlap=volume(shape, trial), mm=round(shape.distToShape(trial)[0], 6))
    probes = {"large": volume(plug(6.4, 15., 9.)["barrel"], trial),
              "closed": volume(plug(6.2, 12.35, 6.5)["shell"], door),
              "offset": volume(shifted(plug(6.4, 12.35, 6.5)["barrel"], z=.38), trial)}
    if any(pairs.values()) or any(v["overlap"] or v["mm"] < .09 for v in clear.values()) or min(probes.values()) <= .00001:
        raise ValueError(("clearance", pairs, clear, probes))
    tag = write_facet(trial, scratch / "ServiceBezel.stl")
    cmf = dict(id="OpenBezel", title="维护开窗压板", rgb="14958b", mesh=stream(trial, .012), group="bezel",
               box=bounds(trial), count=len(trial.Solids), volume=trial.Volume)
    packed(scratch / "bezel_view.json", dict(components=[cmf], source=digest(dst)))
    print("bezel", trace, probes, clear, flush=True)
    return dict(bezel=dict(fcstd=digest(dst), step=digest(step), width_volume=trace, post_mm3=pairs, corners=clear,
                           failed_mm3=probes, dim_mm=[13.,7.10,1.24], shift_yz_mm=.20, facet=tag,
                           minimum_lower_web_mm=3.55*(-1)+4.02, dry_unpowered_only=True, release=False))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--root", type=Path, default=ROOT_DIR)
    options = parser.parse_args()
    scratch = options.output
    out = scratch / "hardware"
    out.mkdir(parents=True, exist_ok=False)
    data = window_plate(options.root, out, scratch)
    data.update(roof_check(options.root, out, scratch))
    data.update(clamp_native(out, scratch))
    packed(scratch / "hardware.json", data)
    print("mount", data["failed_mm3"], data["clearances"]["pogo_to_saddle_mm"], flush=True)


if __name__ == "__main__":
    main()
