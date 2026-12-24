import argparse
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
ASSEMBLY = ROOT / "cad" / "beni_assembly.FCStd"
KINDS = {"App::Part", "Part::Feature", "Mesh::Feature"}


def tree(obj):
    yield obj
    if obj.TypeId == "App::Part":
        for child in obj.Group:
            yield from tree(child)


def signature(obj):
    import FreeCAD as App

    pose = tuple(obj.getGlobalPlacement().toMatrix().A)
    if obj.TypeId == "App::Part":
        return (obj.TypeId, tuple(c.Name for c in obj.Group)), pose
    if obj.TypeId == "Part::Feature":
        shape = obj.Shape.copy()
        shape.Placement = App.Placement()
        if shape.isNull() or not shape.isValid():
            raise ValueError(f"Invalid shape: {obj.Name}")
        identity = (obj.TypeId, len(shape.Solids), len(shape.Faces), len(shape.Edges))
        values = [shape.Volume, shape.Area]
        box = shape.optimalBoundingBox(False, False)
    elif obj.TypeId == "Mesh::Feature":
        shape = obj.Mesh.copy()
        shape.Placement = App.Placement()
        if not shape.CountFacets:
            raise ValueError(f"Empty mesh: {obj.Name}")
        identity = (obj.TypeId, shape.CountPoints, shape.CountFacets)
        values = [shape.Area]
        box = shape.BoundBox
    else:
        raise ValueError(f"Unsupported type: {obj.TypeId}")
    values.extend([box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax])
    return identity, pose + tuple(values)


def verify(expected, actual):
    if expected.keys() != actual.keys():
        raise ValueError(f"Membership changed: {expected.keys() ^ actual.keys()}")
    for name, (kind, values) in expected.items():
        after, measured = actual[name]
        if kind != after:
            raise ValueError(f"Hierarchy or topology changed: {name}")
        for a, b in zip(values, measured, strict=True):
            if not math.isclose(a, b, rel_tol=1e-7, abs_tol=1e-6):
                raise ValueError(f"Position or geometry changed: {name} ({a} vs {b})")


def export(app, source, destination):
    expected = {obj.Name: signature(obj) for obj in tree(source)}
    work = app.newDocument("BeniComponent")
    with TemporaryDirectory(dir=destination.parent) as directory:
        path = Path(directory) / destination.name
        try:
            work.License = "CERN-OHL-P-2.0 for original zhenzoo hardware contributions only"
            work.LicenseURL = "https://spdx.org/licenses/CERN-OHL-P-2.0.html"
            part = work.copyObject(source, True)
            part.Placement = source.getGlobalPlacement()
            work.recompute()
            work.saveAs(str(path))
        finally:
            app.closeDocument(work.Name)
        saved = app.openDocument(str(path))
        try:
            actual = {o.Name: signature(o) for o in saved.Objects if o.TypeId in KINDS}
            verify(expected, actual)
        finally:
            app.closeDocument(saved.Name)
        with destination.open("xb") as output:
            output.write(path.read_bytes())
    print(f"{destination.name}: {len(expected)} nodes", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Extract geometry in assembly coordinates using FreeCAD Python.")
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--name", nargs="+", help="Native FreeCAD object or group names")
    choice.add_argument("--modules", action="store_true", help="Export each top-level module")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if not ASSEMBLY.is_file() or ASSEMBLY.stat().st_size < 1024:
        parser.error("Fetch cad/beni_assembly.FCStd with git lfs pull first")
    if os.environ.get("FREECAD_BIN"):
        sys.path.insert(0, os.environ["FREECAD_BIN"])
    import FreeCAD as App
    import Mesh
    import Part
    assembly = App.openDocument(str(ASSEMBLY))
    try:
        top = assembly.getObject("Beni_Root")
        nodes = {o.Name: o for o in tree(top)}
        names = [obj.Name for obj in top.Group] if args.modules else list(dict.fromkeys(args.name))
        for name in names:
            if name not in nodes or name == top.Name:
                parser.error(f"Unknown component: {name}")
        targets = [(nodes[name], args.out.resolve() / (name + ".FCStd")) for name in names]
        for _, dest in targets:
            if dest.exists():
                parser.error(f"File already exists: {dest.name}")
        args.out.mkdir(exist_ok=True, parents=True)
        for node, dest in targets:
            export(App, node, dest)
    finally:
        App.closeDocument(assembly.Name)


if __name__ == "__main__":
    main()
