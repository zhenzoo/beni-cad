import argparse
from collections import Counter
from itertools import combinations
import json
import math
from pathlib import Path

import FreeCAD as App
import Part

from package_shapes import bounds, match, signature

V = App.Vector


def need(ok, label):
    if not ok:
        raise ValueError(label)


def shape(doc):
    doc.recompute()
    parts = [obj.Shape for obj in doc.Objects if obj.TypeId == "Part::Box"]
    need(bool(parts) and all(s.Volume > 0 and s.isValid() for s in parts), "unhealthy package")
    for a, b in combinations(parts, 2):
        ab = a.BoundBox.intersected(b.BoundBox)
        if ab.isValid() and min(ab.XLength, ab.YLength, ab.ZLength) > 1.e-5:
            need(a.common(b).Volume <= 1.e-6, "package internal overlap")
    return Part.makeCompound(parts)


def build_one(name, meta):
    doc = App.newDocument(name)
    angle = 0
    def block(tag, x, y, z, w, h, height):
        obj = doc.addObject("Part::Box", tag)
        obj.Length, obj.Width, obj.Height = w, h, height
        rot = App.Rotation(V(0, 0, 1), angle)
        obj.Placement = App.Placement(rot.multVec(V(x-w/2, y-h/2, z)), rot)
        return obj
    if "_at" in name:
        kind, a = name.rsplit("_at", 1)
        angle = int(a)
        pitch, pw, ph, w, h, relief, height = meta["parts"][kind]
        end = {"R1206": .425, "R0805": .35, "C0805": .5, "DYA": .24, "DPY": .24}[kind]
        if kind in ("DYA", "DPY"):
            width = .3 if kind == "DYA" else .5
            block("Body", 0, 0, .09, w, h, height-.09)
            for i in (-1, 1):
                block("Terminal", i*pitch, 0, 0, end, width, .09)
        else:
            block("Body", 0, 0, .02, w-2*end, h, height-.02)
            for i in (-1, 1):
                block("Terminal", i*(w-end)/2, 0, 0, end, h, height)
    elif name in ("DF60", "DF100"):
        n = int(name[2:])
        w = {60: 14.6, 100: 22.6}[n]
        angle = 90 if n == 60 else 180
        block("Base", 0., 0., .16, w, 3.38, 1.33)
        for sign in (-1, 1):
            block("Side", 0, sign*1.605, 1.49, w, .17, 1.41)
            block("End", sign*(w/2-.19), 0, 1.49, .38, 3.04, 1.41)
        for i in range(n//2):
            x = (i-(n//2-1)/2)*.4
            for side in (-1, 1):
                block("Terminal", x, side*1.54, 0, .17, .62, .16)
    elif name == "USB3076":
        block("Back", 0, -1.4, .15, 7.4, 1.70, 2.20)
        block("ShieldFloor", 0, 1.375, .15, 7.4, 3.85, .17)
        block("ShieldTop", 0, 1.375, 2.17, 7.4, 3.85, .18)
        block("Tongue", 0., 1.14, 1.37, 4.7, 3.38, .49)
        for sign in (-1, 1):
            block("Wall", sign*3.58, 1.375, .32, .24, 3.85, 1.85)
            block("Stake", sign*3.575, 1.20, -1., .20, .9, 1.15)
            block("Foot", sign*1.125, 1.20, 0, 1.24, 1.4, .15)
            block("SideFoot", sign*2.32, -1.03, 0, .75, .75, .15)
        for i in range(-2, 3):
            block("Terminal", .65*i, -1.45, 0, .25, 1.12, .15)
    elif name in ("TSW2", "TSW3"):
        n = int(name[-1])
        for i in range(n):
            x = (i-(n-1)/2)*2.54
            block("Body", x, 0., 0., 2.54, 2.54, 2.54)
            block("Post", x, 0., 2.54, .64, .64, 5.84)
            block("Tail", x, 0., -2.54, .64, .64, 2.54)
    else:
        raise ValueError(name)
    return doc


def check_file(path, native, name):
    doc = App.openDocument(str(native))
    part = shape(doc)
    sig = signature(part)
    area = len(part.Solids)
    got = Part.read(str(path))
    need(got.isValid() and len(got.Solids) == area, name + " solids")
    match(signature(got), sig, name + " neutral shape", 1.e-4)
    if name.startswith("DF"):
        need(area == int(name[2:]) + 5, "socket contacts")
        need(abs(got.BoundBox.ZMax-2.9) < .0001, "socket height")
    App.closeDocument(doc.Name)
    return dict(signature=sig, solids=area)


def build(folder, meta):
    native = folder.parent / "packages"
    models = folder / "models"
    for p in (native, models):
        p.mkdir(exist_ok=False)
    output = {}
    for name in sorted(set(m["model"] for m in meta["placement"].values() if m["model"])):
        doc = build_one(name, meta)
        result = shape(doc)
        fcstd = native/(name + ".FCStd")
        step = models/(name + ".step")
        doc.saveAs(str(fcstd))
        result.exportStep(str(step))
        App.closeDocument(doc.Name)
        output[name] = check_file(step, fcstd, name)
    return output


def audit_board(slab, details):
    bh = details["stack"]["to_mask_mm"]
    layer = dict(details["stack"]["layers"])
    core = round(bh-layer["F.Mask"]-layer["B.Mask"]-layer["F.Cu"]-layer["B.Cu"], 6)
    b = slab.BoundBox
    extent = [b.XLength, b.YLength]
    match(bounds(slab), [0., extent[0], 0., extent[1], 0., core], "STEP body height")
    need(slab.isValid() and len(slab.Solids) == 1, "substrate")
    all_holes = [p["hole"] for p in details["pads"] if p["hole"]]
    cuts = sum(math.pi*(d/2)**2 + d*math.hypot(x-u, y-v) for x, y, u, v, d in all_holes)
    volume = core * (math.prod(extent)-cuts)
    need(abs(slab.Volume-volume) < .002, "drilled volume")
    arcs = []
    for face in slab.Faces:
        s = face.Surface
        if isinstance(s, Part.Cylinder) and abs(face.BoundBox.ZLength - core) < .0001:
            arcs.append(tuple(round(a, 4) for a in (s.Center.x, s.Center.y, s.Radius*2)))
    expected = []
    for x, y, u, v, dia in all_holes:
        expected += [(round(a, 4), round(b, 4), round(dia, 4)) for a, b in {(x, y), (u, v)}]
    need(Counter(expected) == Counter(arcs), "STEP holes")
    return dict(substrate_mm=core, measured_mm=b.ZLength, outer_copper_mm=layer["F.Cu"],
                drill_count=len(all_holes), round_faces=len(arcs), area_removed_mm2=round(cuts, 6),
                volume_mm3=round(slab.Volume, 5), volume_error_mm3=round(slab.Volume-volume, 8))


def compare_installed(folder, meta, details):
    name = folder.name
    target = folder / "output"
    bare = Part.read(str(target/(name+".step")))
    full = Part.read(str(target/(name+"-installed.step")))
    need(full.isValid(), "assembly STEP invalid")
    result = audit_board(bare, details)
    board, = bare.Solids
    need(len(full.Solids) > 1, "empty assembly STEP")
    found = Counter(signature(s) for s in full.Solids)
    need(found[signature(board)] == 1, "missing board body")
    targets = {}
    for ref, c in meta["placement"].items():
        if not c["model"]:
            continue
        model = Part.read(str(folder / "models" / (c["model"]+".step")))
        x, y = c["anchor"]
        model.translate(V(x, meta["height"]-y, 0))
        targets[ref] = model
    need(sum(len(m.Solids) for m in targets.values()) == len(full.Solids)-1, "installed population")
    datum = full.BoundBox.ZMin - min(m.BoundBox.ZMin for m in targets.values())
    standoff = datum - bare.BoundBox.ZMax - result["outer_copper_mm"]
    need(abs(standoff-.05) < 1.e-5, "changed STEP component stand-off")
    result["export_z_allowance_mm"] = round(standoff, 6)
    calc = Counter([signature(board)])
    for part in targets.values():
        for s in part.Solids:
            t = s.copy()
            t.translate(V(0, 0, datum))
            calc[signature(t)] += 1
    need(calc == found, ("installed model coordinates", sum((calc & found).values()), len(full.Solids),
                         list((calc-found).keys())[:2], list((found-calc).keys())[:2]))
    for m in targets.values():
        m.translate(V(0, 0, datum))
    count = 0
    for (a, left), (b, right) in combinations([("PCB", bare), *targets.items()], 2):
        overlap = left.BoundBox.intersected(right.BoundBox)
        if overlap.isValid() and min(overlap.XLength, overlap.YLength, overlap.ZLength) > 1.e-5:
            count += 1
            need(left.common(right).Volume < 1.e-6, "solid clash " + a + " " + b)
    result.update(z_mount_mm=round(datum, 6), population=len(targets), solids=len(full.Solids), close_pairs=count)
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["build", "check"])
    ap.add_argument("board", type=Path)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--detail", type=Path)
    a = ap.parse_args()
    manifest = json.loads(a.manifest.read_bytes())
    if a.mode == "build":
        data = build(a.board, manifest)
    else:
        data = compare_installed(a.board, manifest, json.loads(a.detail.read_bytes()))
    a.out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    print("FreeCAD", a.mode, len(data), "items")
