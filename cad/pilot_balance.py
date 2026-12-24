import argparse
import json
import math
from pathlib import Path

from pilot_access import App, ROOT_DIR, digest, registration, start


def mesh_volume(mesh):
    pts, triangles = mesh.Topology
    origin = mesh.BoundBox.Center
    vec = [p - origin for p in pts]
    moment = App.Vector()
    weights = []
    for i, j, k in triangles:
        a, b, c = vec[i], vec[j], vec[k]
        v = a.dot(b.cross(c))
        moment += (a + b + c) * v
        weights.append(v)
    volume = math.fsum(weights)/6
    if abs(volume) < 1.e-10:
        raise ValueError("mesh volume")
    return abs(volume), origin + moment*(1/(24*volume))


def centroid(feature):
    if feature.TypeId == "Mesh::Feature":
        obj = feature.Mesh.copy()
        obj.Placement = App.Placement()
        volume, cog = mesh_volume(obj)
        return volume, cog, dict(closed=bool(obj.isSolid()), faces=obj.CountFacets,
                                 volume_diff_mm3=volume-abs(obj.Volume), mesh_centre_offset_mm=(obj.CenterOfGravity-cog).Length)
    geo = feature.Shape.copy()
    geo.Placement = App.Placement()
    volumes = [(o.Volume, o.CenterOfMass) for o in geo.Solids]
    weight = math.fsum(v for v, _ in volumes)
    if not weight > 0.:
        raise ValueError((feature.Name, "solid volume"))
    cog = sum((c * v for v, c in volumes), App.Vector()) * (1./weight)
    return weight, cog, dict(solids=len(volumes))


def measure(root, path):
    master, stack = start(root, path.parent)
    old, _, _ = registration()
    fc = App.openDocument(str(master))
    try:
        fc.recompute()
        assembly = fc.getObject("Beni_Root").getGlobalPlacement()
        reference = assembly.inverse()
        desired = {k for k, p in old.items() if p["display_default"]} - set(stack["superseded"])
        observed = {o.Name for o in fc.Objects if o.TypeId in ("Part::Feature", "Mesh::Feature") and o.Visibility}
        if observed != desired | set(stack["parts"]) or len(observed) != stack["visible"]:
            raise ValueError("unknown installation")
        entries = {}
        for k in sorted(observed):
            obj = fc.getObject(k)
            local = reference.multiply(obj.getGlobalPlacement())
            volume, centre, meta = centroid(obj)
            entries[k] = dict(mm=list(local.multVec(centre)), volume_mm3=volume, **meta)
        print(len(entries), "positions")
        data = dict(assembly=digest(master), pose=stack["pose_rad"], transform=list(assembly.toMatrix().A),
                    components=entries)
        path.write_text(json.dumps(data, allow_nan=False, sort_keys=True), encoding="utf-8")
    finally:
        App.closeDocument(fc.Name)


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("out", type=Path)
    arg.add_argument("--root", type=Path, default=ROOT_DIR)
    cli = arg.parse_args()
    measure(cli.root, cli.out)
