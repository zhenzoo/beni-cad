import argparse
import math
from pathlib import Path
from pilot_native import centroid, bounds, packed, digest
from pilot_pack import registration, read, replacements, archive, ROOT
from kinematics import STAND_HIP, STAND_KNEE


def tangent(shape):
    centre = centroid(shape)
    solids = shape.Solids
    if abs(sum(x.Volume for x in solids) - shape.Volume) > 1.e-4:
        raise ValueError("unaccounted solid")
    inertia = 0.
    for x in solids:
        off = x.CenterOfMass - centre
        inertia += x.MatrixOfInertia.A22 + x.Volume * (off.x**2 + off.z**2)
    if inertia <= 0.:
        raise ValueError("invalid moment")
    return inertia / shape.Volume


def state(source, destination):
    full = read(source / "stack.json")
    if full["check"]["sha"] != digest(source / "BeniStudy.FCStd"):
        raise ValueError("obsolete assembly")
    original, frame, view = registration()
    masses = {v["material_key"]: v["density_g_cm3"] for v in full["parts"].values()}
    items, geometry, removed = replacements(source, STAND_HIP, STAND_KNEE, masses)
    old = read(archive() / "assembly02/pieces.json")["parts"]
    if removed != set(full["superseded"]) or set(items) != set(full["parts"]):
        raise ValueError("overlapping models")
    delta = math.fsum(d["mass_g"] for d in items.values()) - math.fsum(old[k]["g"] for k in sorted(removed))
    expected = full["mass_g"]["proposed"] - full["mass_g"]["legacy"]
    if abs(delta - expected) > 1.e-5:
        raise ValueError(("closure", delta, expected))
    result = {}
    for key, item in items.items():
        geo = geometry[key]
        alias = key
        f, m = item["file"], item["motion"]
        if f == "Reducer":
            alias, = item["replaces"]
            family = old[alias]["family"]
        elif f == "HipLimit" and m == "thigh":
            family = "arm"
        elif f in ("Camera", "Service") or (f == "HipLimit" and m in ("base", "floating")):
            family = "core"
        else:
            raise ValueError(("unrecognised motion", key, m))
        side = -1 if key.endswith("_Right") else 1
        r2 = tangent(geo)
        sub = dict(family=family, role=m, job=f, side=side, g=item["mass_g"], cad_mm3=item["volume_mm3"],
                   raw_mm3=None, mid_mm=item["centroid_mm"], rad2_mm2=r2, bound=sum(bounds(geo, 9), []))
        if alias in result:
            raise ValueError(("reused source", alias))
        if f == "Reducer":
            raw = old[alias]
            if m != raw["role"] or math.dist(sub["mid_mm"][::2], raw["mid_mm"][::2]) > .003:
                raise ValueError(("changed orbit", alias, raw["role"], m, sub["mid_mm"], raw["mid_mm"]))
            rec = read(source / "Reducer/assembly.json")["layout"]["inertia"][alias.rsplit("_", 1)[0]]
            ref = rec["trial"]
            if abs(ref["rad2_mm2"] - r2) > 1.e-6 or abs(ref["mass_g"] - sub["g"]) > 1.e-6:
                raise ValueError(("reference inertia", alias, ref["rad2_mm2"], r2, ref["mass_g"], sub["g"]))
        result[alias] = dict(instance=key, record=sub, replaced=item["replaces"])
    if len(removed) != sum(len(x["replaced"]) for x in result.values()):
        raise ValueError("duplicated mass")
    out = dict(input=digest(source / "stack.json"), reference=full["master"], source=digest(archive() / "assembly02/pieces.json"),
               pose_rad=[STAND_HIP, STAND_KNEE], entries=result, delta_g=delta, mass_g=full["mass_g"],
               limitation="Sagittal motion. Core includes the floating ring at its initial position. Inertial coupling at the hard stop and head yaw excluded.")
    packed(destination, out)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--source", type=Path, default=ROOT / "deliveries/prototype/mechanics")
    args = p.parse_args()
    print(state(args.source, args.out)["delta_g"])
