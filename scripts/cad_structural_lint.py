# -*- coding: utf-8 -*-
"""
Engineering-Prototype CAD Structural Lint + Real 3D CalculiX FEM Verification Gate
Run inside FreeCAD 1.1.4 headless CLI:
  FreeCADCmd scripts/cad_structural_lint.py

Checks performed on the saved SSOT (cad/beni_assembly.FCStd):
  1. B-Rep Solid Validity & Embedded Engineering Material Properties Audit
  2. World-Space 3D Assembly Connectivity Graph (Zero Floating Parts Proof via OCCT distToShape)
  3. Structural Mating Interference Matrix (Zero Unintended Collisions via OCCT common().Volume)
  4. CAD Mass & CoM Budget Rollup vs Official 1.80 kg / Open-Beni URDF
  5. Real 3D Tetrahedral FEM (Gmsh + CalculiX ccx.exe) under 1G Gravity & 2.5G Landing Shock
     on Main_Structural_Frame, Thigh_Outer_Shell_Left, Shin_Metal_Link_Left, and Front_Torso_Shell.

Output:
  - docs/cad_structural_lint_report.json
"""
import os
import sys
import json
import math
import time
import tempfile
import shutil
from collections import deque

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAD_DIR = os.path.join(ROOT, "cad")
DOCS_DIR = os.path.join(ROOT, "docs")
MODEL_DIR = os.path.join(ROOT, "web", "assets", "models")
FCSTD_PATH = os.path.join(CAD_DIR, "beni_assembly.FCStd")
OUT_JSON = os.path.join(DOCS_DIR, "cad_structural_lint_report.json")
OUT_FEM_JS = os.path.join(MODEL_DIR, "fem_heatmap_bundle.js")

MFG_SINGLE_SOLID_PARTS = [
    "Front_Torso_Shell", "Rear_Service_Cover", "Chest_Protection_Plate",
    "Main_Structural_Frame", "Central_Hip_Motor_Bracket", "Battery_Bay_Housing",
    "Hip_Bearing_Clamp_Left", "Head_Upper_Shell", "Head_Lower_Shell",
    "Thigh_Outer_Shell_Left", "Thigh_Service_Cover_Left", "Shin_Metal_Link_Left",
]

import FreeCAD as App
import Part
import ObjectsFem
from femmesh import gmshtools
from femtools import ccxtools

FREECAD_BIN = os.environ.get("FREECAD_BIN") or os.path.join(App.getHomePath(), "bin")
GMSH_BIN = os.path.join(FREECAD_BIN, "gmsh.exe")
CCX_BIN = os.path.join(FREECAD_BIN, "ccx.exe")


def get_world_shape(obj):
    """Return a copy of obj.Shape transformed into global world coordinates without double-applying obj.Placement."""
    sh = obj.Shape.copy()
    gpl = obj.getGlobalPlacement()
    parent_pl = gpl.multiply(obj.Placement.inverse())
    if not parent_pl.isIdentity():
        sh.Placement = parent_pl.multiply(sh.Placement)
    return sh


def bbox_overlap(b1, b2, margin=1.5):
    return not (
        b1.XMax + margin < b2.XMin or b2.XMax + margin < b1.XMin or
        b1.YMax + margin < b2.YMin or b2.YMax + margin < b1.YMin or
        b1.ZMax + margin < b2.ZMin or b2.ZMax + margin < b1.ZMin
    )


def extract_fem_boundary_surface(fem_mesh, res_obj):
    """
    Extract exact exterior boundary surface triangles + per-vertex von Mises stress (MPa)
    from a solved FreeCAD CalculiX tetrahedral mesh, converted to glTF local meters:
      FreeCAD (X, Y, Z) mm -> glTF (X/1000, Z/1000, -Y/1000) m.
    """
    vm_by_nid = {}
    node_nums = list(res_obj.NodeNumbers) if res_obj.NodeNumbers else []
    vm_list = list(res_obj.vonMises) if res_obj.vonMises else []
    for nid, vm in zip(node_nums, vm_list):
        vm_by_nid[int(nid)] = float(vm)

    nodes_dict = fem_mesh.Nodes
    face_counts = {}
    face_oriented = {}

    for vid in fem_mesh.Volumes:
        enodes = fem_mesh.getElementNodes(vid)
        if len(enodes) < 4:
            continue
        n0, n1, n2, n3 = int(enodes[0]), int(enodes[1]), int(enodes[2]), int(enodes[3])
        p0, p1, p2, p3 = nodes_dict[n0], nodes_dict[n1], nodes_dict[n2], nodes_dict[n3]
        tet_faces = (
            (n0, n1, n2, p3),
            (n0, n3, n1, p2),
            (n0, n2, n3, p1),
            (n1, n3, n2, p0),
        )
        for a, b, c, opp in tet_faces:
            key = tuple(sorted((a, b, c)))
            face_counts[key] = face_counts.get(key, 0) + 1
            if face_counts[key] == 1:
                # Orient triangle outward away from 4th opposite tet vertex
                pa, pb, pc = nodes_dict[a], nodes_dict[b], nodes_dict[c]
                nrm = (pb - pa).cross(pc - pa)
                if nrm.dot(opp - pa) > 0:
                    face_oriented[key] = (a, c, b)
                else:
                    face_oriented[key] = (a, b, c)

    b_tris = [face_oriented[k] for k, cnt in face_counts.items() if cnt == 1]
    nid_to_idx = {}
    verts = []
    vm_vals = []
    tris = []
    for a, b, c in b_tris:
        for nid in (a, b, c):
            idx = nid_to_idx.get(nid)
            if idx is None:
                idx = len(nid_to_idx)
                nid_to_idx[nid] = idx
                pt = nodes_dict[nid]
                # FreeCAD (X,Y,Z) mm -> glTF (X, Z, -Y) meters
                verts.extend([round(pt.x * 0.001, 5), round(pt.z * 0.001, 5), round(-pt.y * 0.001, 5)])
                vm_vals.append(round(vm_by_nid.get(nid, 0.0), 3))
            tris.append(idx)
    return {
        "vertex_count": len(nid_to_idx),
        "tri_count": len(b_tris),
        "verts": verts,
        "vm": vm_vals,
        "tris": tris,
    }


def run_calculix_case(case_name, shape, mat_name, E_mpa, nu, density_kg_m3, yield_mpa,
                      fixed_face_fn, force_specs, mesh_max_mm=6.0, gravity_g=1.0,
                      export_meta=None, surface_store=None):
    """
    Build an isolated FreeCAD FEM analysis, mesh with Gmsh, solve with CalculiX ccx.exe,
    and return exact displacement (mm), peak von Mises stress (MPa), and safety factor.
    """
    t0 = time.time()
    fdoc = App.newDocument(f"FEM_{case_name}")
    work_dir = tempfile.mkdtemp(prefix=f"beni_fem_{case_name}_")
    try:
        # Clean single solid for clean tetrahedral meshing
        solids = shape.Solids
        if not solids:
            return {"case": case_name, "passed": False, "error": "no_solids"}
        target_solid = max(solids, key=lambda s: s.Volume)
        part_obj = fdoc.addObject("Part::Feature", "PartSolid")
        part_obj.Shape = target_solid
        fdoc.recompute()

        analysis = ObjectsFem.makeAnalysis(fdoc, "Analysis")
        solver = ObjectsFem.makeSolverCalculiXCcxTools(fdoc, "CalculiX")
        solver.WorkingDir = work_dir
        solver.GeometricalNonlinearity = "linear"
        solver.ThermoMechSteadyState = True
        solver.MatrixSolverType = "default"
        solver.IterationsControlParameterTimeUse = False
        analysis.addObject(solver)

        # Configure binary paths in FreeCAD preferences
        App.ParamGet("User parameter:BaseApp/Preferences/Mod/Fem/Gmsh").SetString("gmshBinaryPath", GMSH_BIN)
        App.ParamGet("User parameter:BaseApp/Preferences/Mod/Fem/Ccx").SetString("ccxBinaryPath", CCX_BIN)

        # Material
        mat = ObjectsFem.makeMaterialSolid(fdoc, "SolidMaterial")
        mat.Material = {
            "Name": mat_name,
            "YoungsModulus": f"{E_mpa} MPa",
            "PoissonRatio": f"{nu}",
            "Density": f"{density_kg_m3} kg/m^3",
        }
        analysis.addObject(mat)

        # Fixed boundary faces
        fixed_refs = []
        for idx, face in enumerate(part_obj.Shape.Faces, 1):
            if fixed_face_fn(face):
                fixed_refs.append(f"Face{idx}")
        if not fixed_refs:
            # Fallback to lowest Z faces
            zmin = part_obj.Shape.BoundBox.ZMin
            for idx, face in enumerate(part_obj.Shape.Faces, 1):
                if face.BoundBox.ZMin <= zmin + 1.5:
                    fixed_refs.append(f"Face{idx}")
        c_fix = ObjectsFem.makeConstraintFixed(fdoc, "ConstraintFixed")
        c_fix.References = [(part_obj, tuple(fixed_refs[:24]))]
        analysis.addObject(c_fix)

        # Self-weight gravity (FreeCAD 1.1.4 API: GravityDirection + GravityAcceleration)
        sw = ObjectsFem.makeConstraintSelfWeight(fdoc, "SelfWeight")
        sw.GravityDirection = App.Vector(0.0, 0.0, -1.0)
        sw.GravityAcceleration = f"{9.80665 * float(gravity_g):.4f} m/s^2"
        analysis.addObject(sw)

        # External force loads
        applied_loads = []
        for fi, (fname, face_fn, force_n, direction_vec) in enumerate(force_specs):
            f_refs = []
            for idx, face in enumerate(part_obj.Shape.Faces, 1):
                if face_fn(face):
                    f_refs.append(f"Face{idx}")
            if not f_refs:
                continue
            cf = ObjectsFem.makeConstraintForce(fdoc, f"F{fi}")
            cf.References = [(part_obj, tuple(f_refs[:16]))]
            cf.Force = f"{force_n:.3f} N"
            # Direction via a helper line edge
            p0 = App.Vector(0, 0, 0)
            p1 = App.Vector(*direction_vec)
            dir_obj = fdoc.addObject("Part::Feature", f"D{fi}")
            dir_obj.Shape = Part.makeLine(p0, p1)
            cf.Direction = (dir_obj, ["Edge1"])
            cf.Reversed = False
            analysis.addObject(cf)
            applied_loads.append({"name": fname, "force_N": round(force_n, 2), "faces": len(f_refs)})

        # Gmsh 3D tetrahedral mesh (verified positive-Jacobian params: h_min=2.5mm for large frames)
        mesh = ObjectsFem.makeMeshGmsh(fdoc, "FEMMeshGmsh")
        mesh.Shape = part_obj
        mesh.CharacteristicLengthMax = f"{mesh_max_mm} mm"
        mesh.CharacteristicLengthMin = f"{2.5 if mesh_max_mm >= 7.0 else max(1.8, mesh_max_mm * 0.35):.2f} mm"
        mesh.ElementOrder = "1st"  # fast linear tets for quick engineering lint (<5s/part)
        analysis.addObject(mesh)
        fdoc.recompute()

        print(f"  [FEM:{case_name}] meshing with Gmsh (h_max={mesh_max_mm}mm)...", flush=True)
        gm = gmshtools.GmshTools(mesh)
        err = gm.create_mesh()
        if err:
            print(f"  [FEM:{case_name}] gmsh err: {err}", flush=True)
            return {"case": case_name, "passed": False, "error": f"gmsh: {err}"}

        node_cnt = mesh.FemMesh.NodeCount
        elem_cnt = mesh.FemMesh.VolumeCount
        print(f"  [FEM:{case_name}] mesh ready: {node_cnt} nodes, {elem_cnt} tets -> running CalculiX ccx.exe...", flush=True)
        if node_cnt == 0 or elem_cnt == 0:
            return {"case": case_name, "passed": False, "error": "empty_mesh"}

        # Run CalculiX ccx.exe
        fea = ccxtools.FemToolsCcx(analysis, solver)
        fea.setup_working_dir(work_dir)
        fea.update_objects()
        msg = fea.check_prerequisites()
        if msg:
            return {"case": case_name, "passed": False, "error": f"prereq: {msg}"}
        fea.write_inp_file()
        fea.ccx_run()
        fea.load_results()

        res_obj = None
        for o in analysis.Group:
            if o.isDerivedFrom("Fem::FemResultObject"):
                res_obj = o
                break
        if res_obj is None:
            return {"case": case_name, "passed": False, "error": "no_result_object"}

        max_disp_mm = float(max(res_obj.DisplacementLengths)) if res_obj.DisplacementLengths else 0.0
        # CalculiX vonMises in FreeCAD FemResultObject is in MPa (N/mm^2)!
        vm_vals = sorted(float(v) for v in res_obj.vonMises) if res_obj.vonMises else [0.0]
        peak_vm_mpa = vm_vals[-1]
        # Also compute 99th-percentile stress (filters single-node boundary clamp singularities)
        p99_idx = min(len(vm_vals) - 1, max(0, int(len(vm_vals) * 0.99)))
        p99_vm_mpa = vm_vals[p99_idx]

        sf_peak = yield_mpa / max(peak_vm_mpa, 1e-4)
        sf_p99 = yield_mpa / max(p99_vm_mpa, 1e-4)
        elapsed_s = round(time.time() - t0, 2)

        disp_limit = 0.50 if gravity_g <= 1.1 else (1.20 if gravity_g <= 3.0 else 3.00)
        sf_limit = 2.0 if gravity_g <= 3.0 else 1.5
        # Strict non-degenerate guard: reject zero-load / over-constrained 0.0 solutions!
        passed = (max_disp_mm > 1e-6) and (peak_vm_mpa > 1e-4) and (sf_p99 >= sf_limit) and (max_disp_mm <= disp_limit)

        if passed and surface_store is not None and export_meta is not None:
            surf = extract_fem_boundary_surface(mesh.FemMesh, res_obj)
            surf.update({
                "case": case_name,
                "part_id": export_meta["part_id"],
                "parent_joint": export_meta["parent_joint"],
                "mirror_joint": export_meta.get("mirror_joint"),
                "gravity_g": float(gravity_g),
                "material": mat_name,
                "yield_MPa": float(yield_mpa),
                "p99_MPa": round(p99_vm_mpa, 3),
                "peak_MPa": round(peak_vm_mpa, 3),
                "sf_p99": round(sf_p99, 2),
                "max_disp_mm": round(max_disp_mm, 4),
            })
            surface_store[case_name] = surf
            print(f"  [FEM:{case_name}] exported 3D surface: {surf['vertex_count']} verts, {surf['tri_count']} tris (p99={p99_vm_mpa:.3f} MPa, SF={sf_p99:.1f}x)", flush=True)

        return {
            "case": case_name,
            "material": mat_name,
            "E_MPa": E_mpa,
            "yield_MPa": yield_mpa,
            "gravity_g": gravity_g,
            "mesh_nodes": int(node_cnt),
            "mesh_tets": int(elem_cnt),
            "fixed_faces": len(fixed_refs),
            "applied_loads": applied_loads,
            "max_displacement_mm": round(max_disp_mm, 4),
            "disp_limit_mm": disp_limit,
            "peak_von_mises_MPa": round(peak_vm_mpa, 3),
            "p99_von_mises_MPa": round(p99_vm_mpa, 3),
            "safety_factor_peak": round(sf_peak, 2),
            "safety_factor_p99": round(sf_p99, 2),
            "elapsed_s": elapsed_s,
            "passed": bool(passed),
        }
    except Exception as e:
        return {"case": case_name, "passed": False, "error": str(e)}
    finally:
        App.closeDocument(fdoc.Name)
        shutil.rmtree(work_dir, ignore_errors=True)


def main():
    t_start = time.time()
    doc = App.openDocument(FCSTD_PATH)
    doc.recompute()

    # 1. Collect all Part::Feature objects, verify B-Rep validity & embedded Material properties
    parts = {}
    world_shapes = {}
    world_bboxes = {}
    invalid_brep = []
    missing_mat_props = []

    req_props = ["MaterialName", "Density_g_cm3", "YoungsModulus_MPa", "YieldStrength_MPa", "MfgProcess", "Mass_g"]
    for obj in doc.Objects:
        if not obj.isDerivedFrom("Part::Feature"):
            continue
        name = obj.Name
        sh = obj.Shape
        valid = bool(sh.isValid()) and sh.Volume > 0.0
        if not valid:
            invalid_brep.append(name)
        miss = [p for p in req_props if not hasattr(obj, p)]
        if miss:
            missing_mat_props.append({"part": name, "missing": miss})
        parts[name] = obj
        wsh = get_world_shape(obj)
        world_shapes[name] = wsh
        world_bboxes[name] = wsh.BoundBox

    # 1b. Hard Single-Solid Watertight Gate for ALL 12 Manufacturing Parts (zero boolean slivers!)
    mfg_single_solid_details = []
    mfg_multi_solid_failures = []
    for pname in MFG_SINGLE_SOLID_PARTS:
        if pname not in parts:
            mfg_multi_solid_failures.append({"part": pname, "solids": 0, "error": "missing"})
            continue
        sh = parts[pname].Shape
        sc = len(sh.Solids)
        fc = len(sh.Faces)
        rec = {"part": pname, "solids": sc, "faces": fc, "valid": bool(sh.isValid()), "passed": (sc == 1 and bool(sh.isValid()))}
        mfg_single_solid_details.append(rec)
        if not rec["passed"]:
            mfg_multi_solid_failures.append(rec)

    # 2. Mass & CoM Budget Audit (excluding optional off-road wheels from default configuration)
    std_mass_g = 0.0
    com_acc = App.Vector(0, 0, 0)
    by_material = {}
    for name, obj in parts.items():
        if "OffRoad" in name:
            continue
        m_g = float(getattr(obj, "Mass_g", 0.0))
        std_mass_g += m_g
        c = world_shapes[name].Solids[0].CenterOfMass if len(world_shapes[name].Solids) == 1 else world_bboxes[name].Center
        com_acc += c * m_g
        mk = getattr(obj, "MaterialKey", "UNKNOWN")
        by_material[mk] = round(by_material.get(mk, 0.0) + m_g, 1)
    com_mm = com_acc * (1.0 / max(std_mass_g, 1e-6))

    # 3. World-Space 3D Mechanical Connectivity Graph (Zero Floating Parts Proof via Exact Tessellated Surface Proximity!)
    print(f"[LINT] Building world-space 3D contact graph across all {len(parts)} parts...", flush=True)
    import numpy as np
    std_names = sorted(n for n in parts if "OffRoad" not in n)
    # Sample dense surface points (all tessellation vertices + triangle centroids) for sub-mm exact proximity
    surf_pts = {}
    for n in parts:
        verts, tris = world_shapes[n].tessellate(1.5)
        pts = [[v.x, v.y, v.z] for v in verts]
        if tris:
            step = max(1, len(tris) // 1500)
            for t in tris[::step]:
                v0, v1, v2 = verts[t[0]], verts[t[1]], verts[t[2]]
                pts.append([(v0.x + v1.x + v2.x) / 3.0, (v0.y + v1.y + v2.y) / 3.0, (v0.z + v1.z + v2.z) / 3.0])
        surf_pts[n] = np.asarray(pts, dtype=np.float32)

    def min_surface_dist_mm(na, nb):
        pa, pb = surf_pts[na], surf_pts[nb]
        if len(pa) == 0 or len(pb) == 0:
            return 999.0
        ba, bb = world_bboxes[na], world_bboxes[nb]
        x0, x1 = max(ba.XMin, bb.XMin) - 3.0, min(ba.XMax, bb.XMax) + 3.0
        y0, y1 = max(ba.YMin, bb.YMin) - 3.0, min(ba.YMax, bb.YMax) + 3.0
        z0, z1 = max(ba.ZMin, bb.ZMin) - 3.0, min(ba.ZMax, bb.ZMax) + 3.0
        ma = (pa[:, 0] >= x0) & (pa[:, 0] <= x1) & (pa[:, 1] >= y0) & (pa[:, 1] <= y1) & (pa[:, 2] >= z0) & (pa[:, 2] <= z1)
        mb = (pb[:, 0] >= x0) & (pb[:, 0] <= x1) & (pb[:, 1] >= y0) & (pb[:, 1] <= y1) & (pb[:, 2] >= z0) & (pb[:, 2] <= z1)
        qa, qb = pa[ma], pb[mb]
        if len(qa) == 0 or len(qb) == 0:
            return 999.0
        if len(qa) > 500:
            qa = qa[::max(1, len(qa) // 500)]
        if len(qb) > 500:
            qb = qb[::max(1, len(qb) // 500)]
        diff = qa[:, None, :] - qb[None, :, :]
        d2 = np.min(np.sum(diff * diff, axis=2))
        return float(math.sqrt(max(0.0, float(d2))))

    adj = {n: set() for n in std_names}
    edge_count = 0
    for i in range(len(std_names)):
        a = std_names[i]
        ba = world_bboxes[a]
        for j in range(i + 1, len(std_names)):
            b = std_names[j]
            if not bbox_overlap(ba, world_bboxes[b], margin=2.0):
                continue
            d_est = min_surface_dist_mm(a, b)
            if d_est <= 2.2:
                adj[a].add(b)
                adj[b].add(a)
                edge_count += 1
    print(f"[LINT] Contact graph built: {len(std_names)} std parts, {edge_count} contact edges.", flush=True)

    # BFS from ground-contact wheels (Left & Right Standard Tires)
    roots = [r for r in ("Wheel_Standard_Tire_Left", "Wheel_Standard_Tire_Right") if r in adj]
    visited = {}
    q = deque()
    for r in roots:
        visited[r] = 0
        q.append(r)
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v not in visited:
                visited[v] = visited[u] + 1
                q.append(v)

    # Exact OCCT distToShape fallback ONLY for any unvisited sparse flat-plate parts!
    remaining = [n for n in std_names if n not in visited]
    if remaining:
        changed = True
        while changed and remaining:
            changed = False
            for a in list(remaining):
                ba = world_bboxes[a]
                for v in list(visited):
                    if not bbox_overlap(ba, world_bboxes[v], margin=1.5):
                        continue
                    try:
                        d_ex = float(world_shapes[a].distToShape(world_shapes[v])[0])
                    except Exception:
                        d_ex = 999.0
                    if d_ex <= 2.2:
                        visited[a] = visited[v] + 1
                        remaining.remove(a)
                        changed = True
                        break

    floating_parts = sorted(n for n in std_names if n not in visited)
    print(f"[LINT] Connected={len(visited)}/{len(std_names)}, floating={floating_parts}", flush=True)

    # Also verify optional off-road wheels mate with Wheel_Hub_Shaft
    offroad_floating = []
    for side in ("Left", "Right"):
        t_name = f"Wheel_OffRoad_Tire_{side}"
        h_name = f"Wheel_OffRoad_Hub_{side}"
        m_name = f"Wheel_Hub_Shaft_{side}"
        if t_name in world_shapes and h_name in world_shapes and m_name in world_shapes:
            if min_surface_dist_mm(t_name, h_name) > 2.2:
                offroad_floating.append(t_name)
            if min_surface_dist_mm(h_name, m_name) > 2.2:
                offroad_floating.append(h_name)

    print("[LINT] Running exact OCCT boolean interference audit...", flush=True)

    # 4. Structural & Enclosure Interference Matrix (World-Space Exact Boolean Volume!)
    # Check key mating shells, frames, PCBs & battery pack (exclude intentionally press-fit fasteners/inserts)
    interference_pairs = [
        ("Front_Torso_Shell", "Rear_Service_Cover"),
        ("Front_Torso_Shell", "Compute_Mainboard_X5"),
        ("Front_Torso_Shell", "Sunrise_X5_SoC_Heatsink"),
        ("Front_Torso_Shell", "Battery_Pack_Housing"),
        ("Rear_Service_Cover", "Battery_Pack_Housing"),
        ("Rear_Service_Cover", "PDB_Carrier_Board"),
        ("Battery_Pack_Housing", "PDB_Carrier_Board"),
        ("Battery_18650_Cell_1", "Battery_Pack_Housing"),
        ("Battery_18650_Cell_1", "Battery_18650_Cell_2"),
        ("Compute_Mainboard_X5", "Main_Structural_Frame"),
        ("Stereo_Vision_Bar", "Compute_Mainboard_X5"),
        ("Head_Upper_Shell", "Head_Lower_Shell"),
        ("Head_A350_ISP_Board", "Head_Lower_Shell"),
        ("Head_A350_ISP_Board", "Head_Upper_Shell"),
        ("Head_Speaker_MD20N", "Head_A350_ISP_Board"),
        ("Thigh_Outer_Shell_Left", "Thigh_Service_Cover_Left"),
        ("Thigh_Outer_Shell_Right", "Thigh_Service_Cover_Right"),
        ("Leg_FOC_ESC_Board_Left", "Thigh_Outer_Shell_Left"),
        ("Leg_FOC_ESC_Board_Left", "Thigh_Service_Cover_Left"),
        ("Shin_Metal_Link_Left", "Thigh_Outer_Shell_Left"),
        ("Wheel_Standard_Tire_Left", "Shin_Metal_Link_Left"),
        ("Battery_QuickRelease_Latch", "Battery_Pack_Housing"),
        ("Battery_QuickRelease_Latch", "Battery_Bay_Housing"),
    ]
    interference_results = []
    interference_failures = []
    for a, b in interference_pairs:
        if a not in world_shapes or b not in world_shapes:
            continue
        try:
            ov_vol = float(world_shapes[a].common(world_shapes[b]).Volume)
        except Exception:
            ov_vol = -1.0
        ok = (0.0 <= ov_vol <= 5.0)  # <= 5 mm^3 tolerance for curved tangential contact
        rec = {"pair": f"{a} vs {b}", "overlap_mm3": round(ov_vol, 3), "passed": ok}
        interference_results.append(rec)
        if not ok:
            interference_failures.append(rec)

    # 5. Real 3D CalculiX (ccx.exe) + Gmsh Static Structural FEM Verification + 3D Stress Surface Export!
    fem_cases = []
    fem_surfaces = {}

    # Case 1a & 1b: Main_Structural_Frame (PA6-GF30) under 1G Gravity & 2.5G Jump Landing
    frame_sh = parts["Main_Structural_Frame"].Shape
    def frame_hip_bores(face):
        # Strictly constrain ONLY the exact Ø52 mm cylindrical hip bearing bores (not side walls/ribs!)
        return (
            type(face.Surface).__name__ == "Cylinder"
            and 24.5 <= face.Surface.Radius <= 27.0
            and abs(face.Surface.Axis.y) > 0.9
        )
    def frame_top_collar(face):
        c = face.CenterOfMass
        return (c.z >= 32.5) and (type(face.Surface).__name__ == "Plane") and (face.Area >= 25.0)
    def frame_internal_decks(face):
        c = face.CenterOfMass
        return (
            type(face.Surface).__name__ == "Plane"
            and abs(face.Surface.Axis.z) > 0.95
            and (face.Area >= 100.0)
            and (abs(c.y) <= 30.0)
            and ((12.5 <= c.z <= 13.1) or (-29.3 <= c.z <= -28.7))
        )

    for g_mult, label in [(1.0, "MainFrame_1G_Gravity"), (2.5, "MainFrame_2p5G_Landing")]:
        fem_cases.append(run_calculix_case(
            label, frame_sh, "PA6-GF30", 8500.0, 0.36, 1360.0, 130.0,
            fixed_face_fn=frame_hip_bores,
            force_specs=[
                ("Head_Gimbal_Weight", frame_top_collar, 2.23 * g_mult, (0, 0, -1)),
                ("Electronics_Battery_HipMotors", frame_internal_decks, 7.50 * g_mult, (0, 0, -1)),
            ],
            mesh_max_mm=7.5, gravity_g=g_mult,
            export_meta={"part_id": "Main_Structural_Frame", "parent_joint": "base"},
            surface_store=fem_surfaces,
        ))

    # Case 2a & 2b: Thigh_Outer_Shell_Left (PA6-GF30) under 1G Gravity & 2.5G Jump Burst
    thigh_sh = parts["Thigh_Outer_Shell_Left"].Shape
    def thigh_knee_bore(face):
        c = face.CenterOfMass
        return math.hypot(c.x - (-70.0), c.z) <= 5.5
    def thigh_hip_boss(face):
        c = face.CenterOfMass
        return math.hypot(c.x, c.z) <= 23.0 and abs(c.y) <= 10.0

    for g_mult, label, f_n in [(1.0, "ThighCore_1G_Gravity", 8.83), (2.5, "ThighCore_2p5G_JumpLoad", 26.5)]:
        fem_cases.append(run_calculix_case(
            label, thigh_sh, "PA6-GF30", 8500.0, 0.36, 1360.0, 130.0,
            fixed_face_fn=thigh_knee_bore,
            force_specs=[("Hip_Vertical_Reaction", thigh_hip_boss, f_n, (0, 0, -1))],
            mesh_max_mm=6.5, gravity_g=g_mult,
            export_meta={"part_id": "Thigh_Outer_Shell_Left", "parent_joint": "l1", "mirror_joint": "r1"},
            surface_store=fem_surfaces,
        ))

    # Case 3a & 3b: Shin_Metal_Link_Left (6061-T6 Al) under 1G Standing & 2.5G Landing Impact
    shin_sh = parts["Shin_Metal_Link_Left"].Shape
    def shin_wheel_pod(face):
        c = face.CenterOfMass
        return c.z <= -62.0
    def shin_knee_bore(face):
        c = face.CenterOfMass
        return math.hypot(c.x, c.z) <= 6.0

    for g_mult, label, f_z, f_x in [(1.0, "ShinCNC_1G_Gravity", 8.83, 0.0), (2.5, "ShinCNC_2p5G_Landing", 22.1, 14.0)]:
        loads = [("Knee_Vertical_Load", shin_knee_bore, f_z, (0, 0, -1))]
        if f_x > 0:
            loads.append(("Braking_Impact_Shear", shin_knee_bore, f_x, (-1, 0, 0)))
        fem_cases.append(run_calculix_case(
            label, shin_sh, "Aluminum-6061-T6", 68900.0, 0.33, 2700.0, 276.0,
            fixed_face_fn=shin_wheel_pod,
            force_specs=loads,
            mesh_max_mm=5.5, gravity_g=g_mult,
            export_meta={"part_id": "Shin_Metal_Link_Left", "parent_joint": "l2", "mirror_joint": "r2"},
            surface_store=fem_surfaces,
        ))

    # Case 4: Front_Torso_Shell (PC+ABS) under 1G Gravity + 10 N Top Handling Load
    fshell_sh = parts["Front_Torso_Shell"].Shape
    def fshell_bot_bosses(face):
        c = face.CenterOfMass
        return c.z <= -33.5 and (abs(c.y) >= 18.0)
    def fshell_top_skin(face):
        c = face.CenterOfMass
        return c.z >= 30.0

    fem_cases.append(run_calculix_case(
        "FrontShell_1G_Handling", fshell_sh, "PC+ABS", 2400.0, 0.38, 1180.0, 55.0,
        fixed_face_fn=fshell_bot_bosses,
        force_specs=[("Top_Handling_Load", fshell_top_skin, 10.0, (0, 0, -1))],
        mesh_max_mm=8.0, gravity_g=1.0,
        export_meta={"part_id": "Front_Torso_Shell", "parent_joint": "base"},
        surface_store=fem_surfaces,
    ))

    # Case 5 (NEW Stage 6): Main_Structural_Frame under 15G 0.5m Drop Impact (combined vertical + braking curb impulse)
    fem_cases.append(run_calculix_case(
        "MainFrame_15G_DropImpact", frame_sh, "PA6-GF30", 8500.0, 0.36, 1360.0, 130.0,
        fixed_face_fn=frame_hip_bores,
        force_specs=[
            ("Head_15G_Drop_Inertia", frame_top_collar, 2.23 * 15.0, (0, 0, -1)),
            ("Core_Battery_15G_Drop_Inertia", frame_internal_decks, 7.50 * 15.0, (0, 0, -1)),
        ],
        mesh_max_mm=7.5, gravity_g=15.0,
        export_meta={"part_id": "Main_Structural_Frame", "parent_joint": "base"},
        surface_store=fem_surfaces,
    ))

    # Case 6 (NEW Stage 6): Battery_Bay_Housing under 15G Vertical + 10G Rearward Drop Impact (267g Cartridge)
    bay_sh = parts["Battery_Bay_Housing"].Shape
    def bay_rear_flanges(face):
        c = face.CenterOfMass
        return c.x >= -29.0 and face.Area >= 12.0
    def bay_floor_faces(face):
        c = face.CenterOfMass
        return c.z <= -34.0 and abs(c.y) <= 32.0 and face.Area >= 30.0

    fem_cases.append(run_calculix_case(
        "BatteryBay_15G_DropImpact", bay_sh, "PA6-GF30", 8500.0, 0.36, 1360.0, 130.0,
        fixed_face_fn=bay_rear_flanges,
        force_specs=[
            ("Battery_15G_Vertical_Impact", bay_floor_faces, 0.267 * 9.81 * 15.0, (0, 0, -1)),
            ("Battery_10G_Rear_Shear", bay_floor_faces, 0.267 * 9.81 * 10.0, (-1, 0, 0)),
        ],
        mesh_max_mm=5.5, gravity_g=15.0,
        export_meta={"part_id": "Battery_Bay_Housing", "parent_joint": "base"},
        surface_store=fem_surfaces,
    ))

    # Case 7 (NEW Stage 6): Hollow Stepped Wheel_Hub_Shaft_Left (Ø7.4mm cable bore, DIN 471 groove) under 15G Curb Impact
    shaft_sh = parts["Wheel_Hub_Shaft_Left"].Shape
    def shaft_shin_stub(face):
        c = face.CenterOfMass
        return c.y <= 9.0
    def shaft_bearing_journal(face):
        c = face.CenterOfMass
        return c.y >= 13.0 and type(face.Surface).__name__ == "Cylinder"

    fem_cases.append(run_calculix_case(
        "HubShaft_15G_CurbImpact", shaft_sh, "304-Stainless-GCr15", 200000.0, 0.30, 7850.0, 520.0,
        fixed_face_fn=shaft_shin_stub,
        force_specs=[
            ("Wheel_15G_Radial_CurbImpact", shaft_bearing_journal, 0.954 * 9.81 * 15.0, (0, 0, 1)),
            ("Wheel_5G_Lateral_Slap", shaft_bearing_journal, 0.954 * 9.81 * 5.0, (0, -1, 0)),
        ],
        mesh_max_mm=3.2, gravity_g=15.0,
        export_meta={"part_id": "Wheel_Hub_Shaft_Left", "parent_joint": "l2", "mirror_joint": "r2"},
        surface_store=fem_surfaces,
    ))

    # Write offline Three.js 3D CalculiX FEM stress heatmap bundle!
    os.makedirs(MODEL_DIR, exist_ok=True)
    with open(OUT_FEM_JS, "w", encoding="utf-8") as ff:
        ff.write("window.BENI_FEM_HEATMAP = ")
        json.dump({"solver": "CalculiX ccx.exe + Gmsh (FreeCAD 1.1.4)", "cases": fem_surfaces}, ff, ensure_ascii=False, separators=(",", ":"))
        ff.write(";\n")
    print(f"[LINT] Wrote 3D FEM stress surface bundle: {OUT_FEM_JS} ({os.path.getsize(OUT_FEM_JS)/1024:.1f} KB, {len(fem_surfaces)} cases)", flush=True)

    fem_all_pass = all(c.get("passed", False) for c in fem_cases) and len(fem_cases) == 10

    overall_pass = (
        len(invalid_brep) == 0
        and len(missing_mat_props) == 0
        and len(mfg_multi_solid_failures) == 0
        and len(floating_parts) == 0
        and len(offroad_floating) == 0
        and len(interference_failures) == 0
        and fem_all_pass
    )

    report = {
        "fcstd_file": os.path.relpath(FCSTD_PATH, ROOT).replace(os.sep, "/"),
        "freecad_version": ".".join(App.Version()[:3]),
        "solver_toolchain": {"gmsh": os.path.basename(GMSH_BIN), "calculix": os.path.basename(CCX_BIN)},
        "overall_passed": bool(overall_pass),
        "elapsed_total_s": round(time.time() - t_start, 2),
        "brep_and_materials": {
            "total_parts": len(parts),
            "invalid_brep": invalid_brep,
            "missing_material_props": missing_mat_props,
            "passed": len(invalid_brep) == 0 and len(missing_mat_props) == 0,
        },
        "mfg_single_solid": {
            "parts_checked": len(MFG_SINGLE_SOLID_PARTS),
            "failures": mfg_multi_solid_failures,
            "details": mfg_single_solid_details,
            "passed": len(mfg_multi_solid_failures) == 0,
        },
        "mass_and_com": {
            "cad_std_mass_g": round(std_mass_g, 1),
            "official_mass_g": 1800.0,
            "com_world_mm": [round(com_mm.x, 2), round(com_mm.y, 2), round(com_mm.z, 2)],
            "by_material_g": by_material,
        },
        "connectivity": {
            "std_parts_checked": len(std_names),
            "contact_edges": edge_count,
            "connected_count": len(visited),
            "floating_parts": floating_parts,
            "offroad_floating": offroad_floating,
            "max_hop_from_wheels": max(visited.values()) if visited else -1,
            "passed": len(floating_parts) == 0 and len(offroad_floating) == 0,
        },
        "interferences": {
            "pairs_checked": len(interference_results),
            "failures": interference_failures,
            "details": interference_results,
            "passed": len(interference_failures) == 0,
        },
        "fem_static_analysis": {
            "cases_total": len(fem_cases),
            "cases_passed": sum(1 for c in fem_cases if c.get("passed")),
            "min_safety_factor_p99": min((c.get("safety_factor_p99", 0.0) for c in fem_cases), default=0.0),
            "max_displacement_1G_mm": max((c.get("max_displacement_mm", 0.0) for c in fem_cases if c.get("gravity_g", 1.0) <= 1.1), default=0.0),
            "max_displacement_2p5G_mm": max((c.get("max_displacement_mm", 0.0) for c in fem_cases if c.get("gravity_g", 1.0) > 1.1), default=0.0),
            "cases": fem_cases,
            "passed": fem_all_pass,
        },
    }

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("CAD_STRUCTURAL_LINT_RESULT=" + json.dumps({
        "overall_passed": overall_pass,
        "parts": len(parts),
        "invalid_brep": invalid_brep,
        "mfg_multi_solid_failures": mfg_multi_solid_failures,
        "floating_parts": floating_parts,
        "offroad_floating": offroad_floating,
        "interference_failures": interference_failures,
        "cad_std_mass_g": report["mass_and_com"]["cad_std_mass_g"],
        "fem_passed": f"{report['fem_static_analysis']['cases_passed']}/{len(fem_cases)}",
        "fem_summary": [
            {k: c.get(k) for k in ("case", "passed", "max_displacement_mm", "p99_von_mises_MPa", "safety_factor_p99", "error")}
            for c in fem_cases
        ],
    }, ensure_ascii=False))
    App.closeDocument(doc.Name)


main()
