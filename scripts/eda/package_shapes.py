import argparse
from collections import Counter
import csv
from itertools import combinations
import math
from pathlib import Path

import FreeCAD as App
import Part

from coupon import dump, require, sha

PARTS = {
    "R_0805": (2., 1.25, .50, .35),
    "R_1206": (3.1, 1.6, .55, .45),
    "C_0805": (2., 1.25, 1.25, .35),
    "SOD523_DYA": (1.7, .85, .77, .20)
}


def bounds(shape):
    box = shape.BoundBox
    return [getattr(box, axis+side) for axis in "XYZ" for side in ("Min", "Max")]


def signature(shape):
    return tuple(round(v, 4) for v in (*bounds(shape), shape.Volume))


def match(a, b, tag, tol=1e-5):
    require(len(a) == len(b) and max(abs(x-y) for x, y in zip(a, b)) < tol, (tag, a, b))


def geometry(doc):
    doc.recompute()
    solids = [obj.Shape for obj in doc.Objects if obj.TypeId == "Part::Box"]
    require(len(solids)==3 and all(s.isValid() and s.Volume>0 for s in solids), "package solids")
    result = Part.makeCompound(solids)
    require(result.isValid(), "compound")
    for a, b in combinations(solids, 2):
        require(a.common(b).Volume<1e-8, "case and terminal overlap")
    return result


def create(folder, name, dims):
    doc = App.newDocument(name)
    config = doc.addObject("App::VarSet", "Dimensions")
    for tag, value in zip(("Span", "Breadth", "Depth", "Termination"), dims):
        config.addProperty("App::PropertyLength", tag, "Package")
        setattr(config, tag, value)
    for index, objname in enumerate(("Body", "Left", "Right")):
        lead = index and name=="SOD523_DYA"
        box = doc.addObject("Part::Box", objname)
        span = "Dimensions.Span - Dimensions.Termination * 2" if not index else "Dimensions.Termination"
        left = ("-Dimensions.Span / 2 + Dimensions.Termination", "-Dimensions.Span / 2",
                "Dimensions.Span / 2 - Dimensions.Termination")[index]
        box.setExpression("Length", span)
        box.setExpression("Width", "0.30 mm" if lead else "Dimensions.Breadth")
        box.setExpression("Height", "0.12 mm" if lead else "Dimensions.Depth")
        box.setExpression("Placement.Base.x", left)
        box.setExpression("Placement.Base.y", "-0.15 mm" if lead else "-Dimensions.Breadth / 2")
    shape = geometry(doc)
    length, width, height, term = dims
    match(bounds(shape), [-length/2, length/2, -width/2, width/2, 0, height], name)
    file = folder/(name+".FCStd")
    doc.saveAs(str(file))
    step = folder/(name+".step")
    shape.exportStep(str(step))
    before = signature(shape)
    App.closeDocument(doc.Name)
    model = App.openDocument(str(file))
    match(signature(geometry(model)), before, name+" reopen")
    original = model.Dimensions.Span.Value
    model.Dimensions.Span = original+.1
    changed = geometry(model)
    match([changed.BoundBox.XLength, changed.Volume-before[-1]],
          [length+.1, .1*width*height], name+" change", 1e-4)
    model.Dimensions.Span = original
    restored = geometry(model)
    match(signature(restored), before, name+" restore")
    readback = Part.read(str(step))
    require(readback.isValid() and len(readback.Solids)==3, name+" STEP")
    match(signature(readback), before, name+" export")
    App.closeDocument(model.Name)
    return dict(package=name, mm=dims, baseline=before, changed=signature(changed),
                restored=signature(restored), step=signature(readback), sha256=sha(step))


def probe(folder, name):
    design = folder/name
    out = design/"output"
    pcb = Part.read(str(out/(name+".step")))
    assembled = Part.read(str(out/(name+"-installed.step")))
    require(pcb.isValid() and assembled.isValid() and len(pcb.Solids)==1, name+" invalid step")
    with (out/"parts.csv").open(encoding="utf-8-sig") as stream:
        poses = {r["Ref"]:r for r in csv.DictReader(stream)}
    connector = {"SenseC":"GCT", "Map18":"FH12"}[name]
    w, h = {"SenseC":(42,36), "Map18":(56,38)}[name]
    match(bounds(pcb), (0,w,0,h,0,1.51), "substrate")
    expected = [pcb.Solids[0]]
    shapes = {}
    pads = []
    for ref, row in poses.items():
        if ref.startswith("TP"):
            continue
        tag = connector if ref=="J1" else row["Package"].removesuffix("_R")
        require(float(row["Rot"])==0 and row["Side"]=="top", "unsupported turn or side")
        part = Part.read(str(design/"models"/(tag+".step")))
        require(part.isValid() and part.Volume>0, "broken component "+ref)
        x, y = float(row["PosX"]), float(row["PosY"])
        part.translate(App.Vector(x, y, 1.595))
        shapes[ref] = part
        expected.extend(part.Solids)
        if tag=="GCT":
            for solid in part.Solids:
                for face in solid.Faces:
                    a, b, c, d, zlo, zhi = bounds(face)
                    if (abs(zlo-1.595)<1e-5 and abs(zhi-1.595)<1e-5 and abs((a+b)/2-x)<4 and
                            c-y>2.8 and face.Area>.05):
                        pads.append(dict(extent=[a,b,c,d], area=face.Area, center=face.CenterOfMass.x))
        elif tag in PARTS:
            for solid in part.Solids:
                if solid.BoundBox.XLength < PARTS[tag][3]+1e-5:
                    pads.append(dict(ref=ref, extent=bounds(solid)[:4],
                                     area=solid.BoundBox.XLength*solid.BoundBox.YLength))
    require(Counter(signature(s) for s in expected)==Counter(signature(s) for s in assembled.Solids),
            ("assembly identity", name, len(expected), len(assembled.Solids)))
    require(len(pads)==(30 if name=="SenseC" else 0), ("contact surfaces", len(pads)))
    above = {k:v for k,v in shapes.items() if k!="J1"}
    for ref in above:
        require(shapes[ref].BoundBox.ZMin>1.51, ("buried part",ref))
    check = []
    for (a, first), (b, second) in combinations(shapes.items(), 2):
        clearance = first.distToShape(second)[0]
        require(clearance>0, ("component collision",a,b))
        check.append((clearance,a,b))
    socket = shapes["J1"]
    overlap = socket.common(pcb).Volume
    require(overlap<1e-6, ("socket in substrate",overlap))
    clearance = socket.distToShape(pcb)[0]
    require(clearance>0, ("connector touching substrate",clearance))
    dims = bounds(socket)
    require(abs(dims[2]-(0 if name=="SenseC" else 1.6))<.002, ("socket edge",dims))
    result = dict(name=name, substrate=signature(pcb), installed=signature(assembled),
                  components={key:signature(s) for key,s in shapes.items()},
                  solids=len(assembled.Solids), contacts=pads, gap_mm=clearance,
                  overlap_mm3=overlap, closest_parts=min(check) if check else None,
                  board_sha256=sha(out/(name+".step")), assembled_sha256=sha(out/(name+"-installed.step")))
    if name=="SenseC":
        bad=socket.copy()
        bad.translate(App.Vector(0,-2.36,0))
        clash=bad.common(pcb).Volume
        require(clash>.001, ("shift did not hit board",clash))
        result.update(shift_mm=-2.36, shifted_overlap_mm3=clash)
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["make","probe"])
    p.add_argument("folder", type=Path)
    args = p.parse_args()
    if args.action=="make":
        args.folder.mkdir(exist_ok=False, parents=True)
        data = [create(args.folder,k,v) for k,v in PARTS.items()]
        dump(args.folder/"packages.json", dict(freecad=App.Version()[:3], parts=data))
    else:
        data = [probe(args.folder,k) for k in ("SenseC","Map18")]
        dump(args.folder/"mechanical.json", dict(freecad=App.Version()[:3], assemblies=data))


if __name__=="__main__":
    main()
