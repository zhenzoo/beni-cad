import argparse
import hashlib
import json
from pathlib import Path
import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "deliveries/video1_frames/engineering"


def digest(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else hashlib.sha256(f.read()).hexdigest()


def rounded(v):
    return [round(float(c), 4) for c in v]


def read_member(s):
    b = s.BoundBox
    return {
        "centroid_local_mm": rounded(s.CenterOfMass),
        "size_local_mm": rounded([b.XLength, b.YLength, b.ZLength]),
        "vol_mm3": round(s.Volume, 5),
        "surface_mm2": round(s.Area, 4),
        "faces": len(s.Faces),
        "closed": s.isClosed(),
    }


def capture(model, manifest):
    doc = App.openDocument(str(model))
    src = json.loads(manifest.read_text("utf-8"))
    seen = set()
    rows = []
    for rec in src["parts"]:
        key = rec["id"]
        obj = doc.getObject(key)
        if obj is None or key in seen:
            raise RuntimeError(key)
        seen.add(key)
        shp = obj.Shape
        solids = [read_member(s) for s in shp.Solids]
        vol = shp.Volume
        delta = abs(vol - rec["volume_mm3"])
        if len(solids) != rec["solid_count"] or delta > 0.051 or obj.MaterialKey != rec["material_key"]:
            raise ValueError((key, delta, len(solids), rec["solid_count"], obj.MaterialKey))
        frame = doc.getObject(rec["parent_group"]).getGlobalPlacement()
        actual = shp.optimalBoundingBox(False,False)
        dims = rounded([actual.XLength, actual.YLength, actual.ZLength])
        cg = sum((s.CenterOfMass * s.Volume for s in shp.Solids), App.Vector()) / vol
        rows.append(dict(id=key, previous_label=rec["zh_name"], material_model=rec["material_std"],
            assembly=rec["parent_group"], fixation_model=rec["mount"], interfaces=rec["mating_targets"],
            evidence_to_review=rec["ref_ids"], category=rec["subsystem"], members=solids,
            dimensions_local_mm=dims, contact_model=rec["joint_type"], world_center_mm=rounded(frame.multVec(cg)),
            geometric_volume_mm3=round(vol, 5), wire_ends=[rec.get("start_connector"),rec.get("end_connector")],
            valid_geometry=bool(shp.isValid() and all(s["closed"] for s in solids)), component_origin="CAD reconstruction"))
    extra = [o.Name for o in doc.Objects if o.isDerivedFrom("Part::Feature") and o.Name not in seen]
    unknown_targets = {p["id"]:list(set(p["interfaces"])-seen) for p in rows if set(p["interfaces"])-seen}
    App.closeDocument(doc.Name)
    return dict(model_sha=digest(model), manifest_sha=digest(manifest), items=rows, unregistered=extra,
                unresolved_targets=unknown_targets, part_groups=len(rows), solids=sum(len(p["members"]) for p in rows))


def changes(rows, before):
    old = {r["id"]:r for r in before["items"]}
    for row in rows["items"]:
        prior = old.pop(row["id"], None)
        row["changed"] = (["added"] if prior is None else
            [k for k in ("members","material_model","fixation_model","interfaces","world_center_mm","assembly","wire_ends") if row[k] != prior[k]])
    rows["retired"] = list(old)
    rows["before_sha"] = before["model_sha"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("tag")
    parser.add_argument("--before")
    args = parser.parse_args()
    WORK.mkdir(exist_ok=True, parents=True)
    src = ROOT / "cad/beni_assembly.FCStd"
    manifest = ROOT / "web/assets/models/parts_manifest.json"
    result = capture(src,manifest)
    if args.before:
        changes(result,json.loads((WORK / (args.before+".json")).read_text("utf-8")))
    out = WORK / (args.tag+".json")
    if out.exists() and args.tag == "pre_refinement" and json.loads(out.read_text("utf-8"))["model_sha"] != result["model_sha"]:
        raise RuntimeError("Original assembly differs from the retained baseline")
    out.write_text(json.dumps(result, ensure_ascii=False, separators=(",",":")),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="items"}))
    print("Open or invalid", [p["id"] for p in result["items"] if not p["valid_geometry"]])


if __name__ == "__main__":
    main()
