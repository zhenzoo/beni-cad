from itertools import combinations
import argparse
from pathlib import Path

from pilot_pack import App, JOBS, digest, read, registration, packed, ROOT
from pilot_common import bbox_gap, bounds, separation
from pilot_articulation import drive_parts


def extract(root, output):
    import MeshPart
    master = root / "BeniStudy.FCStd"
    data = read(root / "stack.json")
    if data["check"]["sha"] != digest(master):
        raise ValueError("mechanical assembly changed")
    out = output / "facets"
    out.mkdir(parents=True, exist_ok=False)
    old, _, _ = registration()
    fc = App.openDocument(str(master))
    fc.recompute()
    base = fc.getObject("Beni_Root").getGlobalPlacement().inverse()
    live = {a.Name: a for a in fc.Objects if a.TypeId in ("Part::Feature", "Mesh::Feature") and a.Visibility}
    edited = set(data["parts"])
    source = set(live) - edited
    expected = {k for k, p in old.items() if p["display_default"]} - set(data["superseded"])
    if source != expected or not edited.issubset(live):
        raise ValueError("incomplete selection")

    def location(key):
        obj = live[key]
        return base.multiply(obj.getGlobalPlacement())

    def shape(key):
        obj = live[key]
        piece = obj.Mesh.copy() if obj.TypeId == "Mesh::Feature" else obj.Shape.copy()
        piece.Placement = location(key)
        return piece

    def box(key):
        val = shape(key)
        if live[key].TypeId != "Mesh::Feature":
            return bounds(val, 10)
        a = val.BoundBox
        return [[a.XMin, a.YMin, a.ZMin], [a.XMax, a.YMax, a.ZMax]]

    boxes = {k: box(k) for k in live}
    pairs = sorted([(x, y) for x in edited for y in source if bbox_gap(boxes[x], boxes[y]) < .05])
    pairs.extend((x, y) for x, y in combinations(sorted(edited), 2) if bbox_gap(boxes[x], boxes[y]) < .05)
    chosen = {k for pair in pairs for k in pair}
    print("envelopes", len(pairs), len(chosen), flush=True)
    objects = {}
    for i, k in enumerate(sorted(chosen)):
        geo = shape(k)
        refs = boxes[k]
        mesh_only = live[k].TypeId == "Mesh::Feature"
        if mesh_only:
            poly = geo
        else:
            poly = MeshPart.meshFromShape(Shape=geo, LinearDeflection=.003, AngularDeflection=.12, Relative=False)
        f = out / (k + ".stl")
        poly.write(str(f))
        bb = poly.BoundBox
        delta = max(*(a - b for a, b in zip(refs[0], (bb.XMin, bb.YMin, bb.ZMin))),
                    *(b - a for a, b in zip(refs[1], (bb.XMax, bb.YMax, bb.ZMax))), 0.)
        if delta > .0031:
            raise ValueError(("facet outside deflection budget", k, refs, bb))
        objects[k] = dict(file=f.name, digest=digest(f), mesh_only=mesh_only, facets=poly.CountFacets, overshoot_mm=delta)
        if i % 50 == 0:
            print("export", i, k, flush=True)
    App.closeDocument(fc.Name)
    packed(output / "pairs.json", dict(assembly=digest(master), bounds=boxes, objects=objects, pairs=pairs,
                                      changed=sorted(edited), cross_space=len(source)*len(edited), guard_mm=.05))
    packed(output / "articulation.json", drive_parts())

def verify(root, output):
    report = read(output / "screen.json")
    assembly = read(root / "stack.json")
    if report["assembly"] != digest(root / "BeniStudy.FCStd") or report["assembly"] != assembly["check"]["sha"]:
        raise ValueError("obsolete assembly")
    if report["unresolved"] or report["bad_mesh"] or report["revised"] != len(assembly["parts"]):
        raise ValueError("unresolved neighbourhood")
    sources = {}
    exact = []
    for a, b, measure in report["suspected_mm3"]:
        name = assembly["parts"][a]["file"]
        if b not in assembly["parts"] or assembly["parts"][b]["file"] != name or name in ("Reducer", "HipLimit"):
            raise ValueError(("unresolved posed overlap", a, b, measure))
        if name not in sources:
            if digest(root / name / "assembly.json") != assembly["local"][name]:
                raise ValueError("invalid part report")
            sources[name] = JOBS[name]()
        model = sources[name]
        result = separation(model[a], model[b])
        if result["overlap_mm3"] > 1.e-6:
            raise ValueError(("native overlap", a, b, result))
        exact.append(dict(pair=[a, b], tessellated_mm3=measure, brep=result))
    report["native_recheck"] = exact
    report["basis"] = "OCC nominal solids for flagged stationary parts. No deformation or tolerance sweep. No assertion for unchanged pairs."
    packed(output / "neighbours.json", report)
    print("verified", report["counts"], len(exact), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("operation", choices=["extract", "verify"])
    cli.add_argument("out", type=Path)
    cli.add_argument("--root", type=Path, default=ROOT / "deliveries/prototype/mechanics")
    args = cli.parse_args()
    (extract if args.operation == "extract" else verify)(args.root, args.out)
