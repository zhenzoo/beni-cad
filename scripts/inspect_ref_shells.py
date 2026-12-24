r"""
Deep Engineering Geometry Inspector for Reference Product-Engineer STEP Shells:
  底壳_1112.stp
  上盖_1112.stp
Extracts: bounding box, volume, face/edge/cylinder inventory, boss hole diameters (ID/OD),
wall thickness estimates, rib/fillet statistics, lip/groove (止口) Z-levels, and exports
reference GLB/STEP copies into reference/ref_shells\.
"""
import os
import json
import math
from collections import Counter
import FreeCAD as App
import Part

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "reference", "ref_shells")
os.makedirs(OUT_DIR, exist_ok=True)

FILES = [
    ("bottom_shell", os.path.join(os.environ.get("BENI_SHELL_DIR") or os.path.join(os.path.expanduser("~"), "Downloads"), "底壳_1112.stp")),
    ("top_cover",    os.path.join(os.environ.get("BENI_SHELL_DIR") or os.path.join(os.path.expanduser("~"), "Downloads"), "上盖_1112.stp")),
]

report = {}
for key, path in FILES:
    if not os.path.exists(path):
        report[key] = {"error": f"missing: {os.path.basename(path)}"}
        continue
    shape = Part.read(path)
    bb = shape.BoundBox
    solids = shape.Solids
    faces = shape.Faces

    # Analyze cylindrical faces (screw holes, boss ODs, heat-set insert holes, fillets, pins)
    cyl_radii = []
    vertical_cyls = []
    horiz_cyls = []
    plane_zs = []
    plane_xs = []
    plane_ys = []
    for f in faces:
        surf = f.Surface
        tname = type(surf).__name__
        if tname == "Cylinder":
            r = round(float(surf.Radius), 2)
            ax = surf.Axis
            is_z = abs(ax.z) > 0.95
            fbb = f.BoundBox
            h = round(fbb.ZLength if is_z else max(fbb.XLength, fbb.YLength, fbb.ZLength), 2)
            cyl_radii.append(r)
            rec = {
                "r": r, "d": round(r * 2.0, 2), "h": h,
                "cx": round(surf.Center.x, 1), "cy": round(surf.Center.y, 1),
                "z0": round(fbb.ZMin, 2), "z1": round(fbb.ZMax, 2),
                "area": round(f.Area, 1),
            }
            if is_z:
                vertical_cyls.append(rec)
            else:
                horiz_cyls.append(rec)
        elif tname == "Plane":
            ax = surf.Axis
            if abs(ax.z) > 0.98 and f.Area > 20.0:
                plane_zs.append((round(f.BoundBox.ZMin, 2), round(f.Area, 1)))
            elif abs(ax.x) > 0.98 and f.Area > 20.0:
                plane_xs.append((round(f.BoundBox.XMin, 2), round(f.Area, 1)))
            elif abs(ax.y) > 0.98 and f.Area > 20.0:
                plane_ys.append((round(f.BoundBox.YMin, 2), round(f.Area, 1)))

    # Group vertical cylinders by (cx, cy) to detect coaxial BOSS columns (ID + OD pairs!)
    boss_clusters = {}
    for c in vertical_cyls:
        k = (round(c["cx"] * 2) / 2, round(c["cy"] * 2) / 2)
        boss_clusters.setdefault(k, []).append(c)

    coaxial_bosses = []
    for (cx, cy), items in boss_clusters.items():
        ds = sorted(set(it["d"] for it in items))
        max_h = max(it["h"] for it in items)
        if len(ds) >= 2 and ds[0] <= 8.0 and ds[-1] <= 14.0:
            coaxial_bosses.append({"x": cx, "y": cy, "diameters_mm": ds, "max_h_mm": max_h, "z_span": [min(i["z0"] for i in items), max(i["z1"] for i in items)]})

    # Estimate wall thicknesses from adjacent parallel plane pairs (0.6mm .. 4.0mm apart)
    def find_thin_pairs(planes):
        zs = sorted(set(p[0] for p in planes))
        gaps = []
        for i in range(len(zs)):
            for j in range(i + 1, len(zs)):
                d = round(zs[j] - zs[i], 2)
                if 0.6 <= d <= 3.5:
                    gaps.append(d)
        return Counter(gaps).most_common(8)

    d_counts = Counter(round(r * 2.0, 2) for r in cyl_radii).most_common(20)
    surf_types = Counter(type(f.Surface).__name__ for f in faces).most_common(10)

    report[key] = {
        "file": os.path.basename(path),
        "size_kb": round(os.path.getsize(path) / 1024, 1),
        "solids": len(solids),
        "faces": len(faces),
        "edges": len(shape.Edges),
        "volume_cm3": round(shape.Volume / 1000.0, 2),
        "area_cm2": round(shape.Area / 100.0, 2),
        "bbox_mm": {
            "x": [round(bb.XMin, 2), round(bb.XMax, 2), round(bb.XLength, 2)],
            "y": [round(bb.YMin, 2), round(bb.YMax, 2), round(bb.YLength, 2)],
            "z": [round(bb.ZMin, 2), round(bb.ZMax, 2), round(bb.ZLength, 2)],
        },
        "surface_types": surf_types,
        "top_cylinder_diameters_mm": d_counts,
        "coaxial_boss_count": len(coaxial_bosses),
        "coaxial_bosses_sample": coaxial_bosses[:20],
        "horiz_cylinders_count": len(horiz_cyls),
        "z_plane_thin_gaps_mm": find_thin_pairs(plane_zs),
        "x_plane_thin_gaps_mm": find_thin_pairs(plane_xs),
        "y_plane_thin_gaps_mm": find_thin_pairs(plane_ys),
        "major_z_planes_mm": sorted(plane_zs, key=lambda x: -x[1])[:12],
    }

out_json = os.path.join(OUT_DIR, "ref_shells_analysis.json")
open(out_json, "w", encoding="utf-8").write(json.dumps(report, indent=2, ensure_ascii=False))
print("REF_SHELLS_ANALYSIS_OK=" + out_json)
for k, v in report.items():
    print(f"\n=== {k} ({v.get('size_kb')} KB) ===")
    print("  bbox_mm:", v.get("bbox_mm"))
    print("  solids/faces/vol_cm3:", v.get("solids"), v.get("faces"), v.get("volume_cm3"))
    print("  surface_types:", v.get("surface_types"))
    print("  top_cyl_D_mm:", v.get("top_cylinder_diameters_mm")[:12])
    print("  coaxial_bosses:", v.get("coaxial_boss_count"), v.get("coaxial_bosses_sample")[:8])
    print("  thin_gaps Z/X/Y:", v.get("z_plane_thin_gaps_mm")[:5], v.get("x_plane_thin_gaps_mm")[:5], v.get("y_plane_thin_gaps_mm")[:5])
