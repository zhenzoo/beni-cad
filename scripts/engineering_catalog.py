from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "docs/assets/engineering/catalog.js"
SOURCES = ("cad", "scripts", "blender")
METHODS = {
    "取证与校准":"engineering_paths product_evidence extract_ fetch_ parse_ inspect_ref teardown_index motion_reference hood_projection leg_observation torso_registration evb_survey portrait_scale frame_measure capture_loop_inputs",
    "数据与验收":"engineering_ test_engineering check_beni verify_ fv_ installed_fv verify_formal service_release assembly_release check_stereo spec_ generate_spec build_spec publish_ release_",
    "电路与物料":"boards board_ laminate cable_ pack_circuit pack_solver body_terminal terminal_ board card_ copper clock head_laminate layer pcb layout_ esc_ register distribution_ check_8 pin_routing relay flex loom_ flow_timing coated_ leg_power lead_ check_esc",
    "光路与声学":"optic voice_ head_optics head_lens head_audio acoustic pupil_ sensory_",
    "接触与强度":"mount_ pin_results support_ contact_ frame_shock readback fitcheck axis_check sim_ clearance neck_ structural bearing_surfaces spindle_",
    "动力与运动":"drive_ wheel_em rig_motion kinematics linkage pitch_model load_ trail_drive running_mass load_ motion_ leg_calibration trajectory_ apex_ flight_path suspension yaw_commutation",
    "镜头与合成":"studio film_ feature_ reel playback review comparison sequence _art _music _titles _sound _edit board_reel assembly_master assembly_mix _camera _director _cut _tape _projection chapter_ _master playback _mix assembly_continuous assembly_take program_ _shot _scene scene_",
}


PILOT = {
    "实体与装配":"access articulation balance bay camera common exchange geometry inertia native pack reducer stop assembly fit interfaces",
    "接触与强度":"contacts ratio retention clearance mesh retention_check shake",
    "光路与声学":"window",
    "电路与物料":"current feedback",
    "数据与验收":"checks observe release",
    "动力与运动":"drive jump motion payload",
    "工程图":"projection print print_check",
    "镜头与合成":"preview shots workshop circuits",
}


def source_files():
    files = subprocess.check_output(["git","ls-files","-z","--cached","--others","--exclude-standard","--",
                                     *(f"{p}/*.py" for p in SOURCES)],cwd=ROOT).decode("utf8").split("\0")
    return sorted(p for p in set(files) if p and (ROOT/p).is_file() and (len(Path(p).parts)==2 or Path(p).parent in (Path("scripts/series"), Path("scripts/eda"))))


def inspect_source(rel):
    p = ROOT/rel
    tree = ast.parse(p.read_text("utf-8-sig"))
    funcs = [s.name for s in tree.body if isinstance(s,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and not s.name.startswith("_")]
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node,ast.Import):
            imports.update(a.name.partition(".")[0] for a in node.names)
        if isinstance(node,ast.ImportFrom) and node.module:
            imports.add(node.module.partition(".")[0])
    tools = sorted(imports & {"FreeCAD","Part","Sketcher","Mesh","bpy","mathutils","manifold3d","numpy","scipy","z3","casadi","shapely","cv2","PIL","moderngl","torch","pybullet","gmsh","trimesh","OCP","skia","pymupdf","fitz","sexpdata","skrf","pandas","ezdxf","reportlab"})
    topic = "三维渲染" if rel.startswith("blender/") else next(
        (tag for tag, keys in METHODS.items() if any(k in p.stem for k in keys.split())),
        "实体与装配" if rel.startswith("cad/") else "工程辅助")
    if rel.startswith("scripts/series/"):
        topic = "工程系列影片"
    if rel.startswith("scripts/eda/"):
        topic = "电路与物料"
    if Path(rel).parent in (Path("scripts"), Path("cad")) and p.stem.startswith("pilot_"):
        names = [group for group, codes in PILOT.items() if p.stem.removeprefix("pilot_") in codes.split()]
        if len(names) != 1:
            raise ValueError("classify prototype source " + rel)
        topic, = names
    return [rel,topic,tools,funcs]


def build():
    rows = [inspect_source(p) for p in source_files()]
    if not all(any(p.startswith(f+"/") for p,*_ in rows) for f in SOURCES):
        raise ValueError("incomplete source tree")
    return "window.beniCatalog=[\n"+",\n".join(json.dumps(r,ensure_ascii=False,separators=(",",":")) for r in rows)+"\n];\n"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out",type=Path)
    args = p.parse_args()
    value = build()
    parsed = json.loads(value.split("=",1)[1].rstrip(";\n"))
    if len(parsed)!=len(source_files()) or len({r[0] for r in parsed})!=len(parsed):
        raise ValueError("source coverage")
    if args.out:
        with args.out.open("x",encoding="utf8",newline="\n") as stream:
            stream.write(value)
    elif INDEX.read_text("utf8").strip()!=value.strip():
        raise ValueError("index stale, regenerate using --out and review the changes")
    print(len(parsed),"sources,",sum(len(r[3]) for r in parsed),"public top-level symbols")


if __name__ == "__main__":
    main()
