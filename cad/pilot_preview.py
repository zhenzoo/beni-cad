import argparse
import json
import zlib
import base64
from array import array
from pathlib import Path
import sys

from pilot_pack import read, digest, JOBS, ROOT, App
from pilot_native import delta
import MeshPart


def stream(shape, deflection):
    mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=deflection, AngularDeflection=.16, Relative=False)
    v, t = mesh.Topology
    if len(v) < 4 or len(t) < 4:
        raise ValueError("invalid mesh")
    verts = array("f", [x for a in v for x in a])
    idx = array("I", [i for a in t for i in a])
    if sys.byteorder != "little":
        verts.byteswap()
        idx.byteswap()
    code = zlib.compress(verts.tobytes() + idx.tobytes(), level=7)
    return dict(n=len(v), f=len(t), data=base64.b64encode(code).decode("ascii"))


def export(folder, target):
    tag = read(folder / "stack.json")
    out = {}
    for name, fn in JOBS.items():
        d = folder / name
        record = read(d / "assembly.json")
        f = d / (name + ".FCStd")
        if tag["local"][name] != digest(d / "assembly.json") or record["files"][f.name] != digest(f):
            raise ValueError("changed module")
        fc = App.openDocument(str(f))
        fc.recompute()
        baseline = fn()
        report = []
        for part in record["parts"]:
            k = part["id"]
            obj = fc.getObject(k)
            if not obj.Visibility:
                raise ValueError(k)
            delta(baseline[k], obj.Shape, k, 1.e-5)
            body = stream(obj.Shape, .009 if name == "Service" else .004)
            report.append(dict(id=k, title=part["title"], rgb=part["cmf"]["hex"], volume=part["volume_mm3"],
                               count=part["solids"], mesh=body))
        App.closeDocument(fc.Name)
        out[name] = dict(components=report, source=digest(f))
        print(name, len(report), sum(q["mesh"]["f"] for q in report), flush=True)
    encoded = json.dumps(out, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    target.write_bytes(("window.BeniChanges=" + encoded + "\n").encode("utf8"))
    print("compressed", target.stat().st_size)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("out", type=Path)
    args.add_argument("--root", type=Path, default=ROOT / "deliveries/prototype/mechanics")
    opt = args.parse_args()
    export(opt.root, opt.out)
