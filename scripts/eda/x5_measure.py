import argparse
import hashlib
import json
import math
from pathlib import Path

import FreeCAD as App
import Part


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def bounds(shape):
    b = shape.BoundBox
    return [round(v, 6) for v in (b.XMin, b.YMin, b.ZMin, b.XLength, b.YLength, b.ZLength)]


def close(x, y, delta=.001):
    return len(x) == len(y) and all(abs(a - b) < delta for a, b in zip(x, y))


def interface(path, envelope=None):
    src = Part.read(str(path))
    need(src.isValid() and len(src.Solids) > 1, "invalid module STEP")
    solids = sorted(src.Solids, key=lambda s: abs(s.Volume), reverse=True)
    slab = solids[0]
    u, v, z, w, h, t = bounds(slab)
    need(close((w, h, t), (55., 40., 1.6)), "carrier outline")
    revolved = {}
    for face in slab.Faces:
        s = face.Surface
        if isinstance(s, Part.Cylinder) and abs(s.Axis.z) > .999 and abs(face.BoundBox.ZLength - t) < .001:
            key = (round(s.Center.x - u, 4), round(v + h - s.Center.y, 4), round(2*s.Radius, 4))
            revolved[key] = revolved.get(key, 0.) + face.Area/(s.Radius * t)
    holes = sorted(k for k, angle in revolved.items() if abs(angle-2*math.pi) < .002)
    corners = sorted(k for k, angle in revolved.items() if abs(angle-math.pi/2) < .002)
    need(len(holes) == len(corners) == 4 and len(revolved) == 8, "partial cylinder and bore separation")
    need(all(abs(d-2.5) < .001 for _, _, d in holes), "clearance hole")
    sockets, packages, other = [], [], []
    for part in solids[1:]:
        x, y, elev, dx, dy, dz = bounds(part)
        center = [round(x + dx/2 - u, 5), round(v + h - y - dy/2, 5)]
        if envelope is not None:
            envelope.append([round(vv,6) for vv in (x-u, v+h-y-dy, elev-z, dx, dy, dz)])
        if close((dx, dy, dz), (21.52, 2.97, 1.14)) or close((dx, dy, dz), (2.97, 13.52, 1.14)):
            sockets.append(dict(xy=center, size=[dx, dy, dz], z=elev))
        else:
            if max(dx, dy) >= 6:
                packages.append(dict(xy=center, size=[dx, dy, dz], z=elev))
            if elev < z:
                other.append([round(z - elev, 6), *center, dx, dy])
    need(len(sockets) == 3 and len(other) > 0, "connector identity")
    sockets.sort(key=lambda r: (r["size"][0] < r["size"][1], r["xy"][1]))
    return dict(source=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(), freecad=App.Version()[:3],
                count=len(solids), bounds=bounds(src), board=bounds(slab), holes=holes, round_corners=corners,
                header=sockets, packages=packages, underside=max(other), largest_by_volume_mm3=round(slab.Volume, 4))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--envelope", type=Path)
    a = ap.parse_args()
    rows = []
    summary = interface(a.input, rows)
    if a.envelope is not None:
        with a.envelope.open("x", encoding="utf8") as f:
            json.dump(rows, f)
    with a.output.open("x", encoding="utf8", newline="\n") as f:
        json.dump(summary, f, indent=2)
        f.write("\n")
    print({k: summary[k] for k in ("freecad", "count", "holes", "header", "underside")})
