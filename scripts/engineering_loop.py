from __future__ import annotations

import argparse
import ast
import contextlib
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import importlib.metadata as packages
import json
import os
from pathlib import Path
import platform
import re
import sys
import tempfile
import time
import traceback
import uuid

import engineering_cases as cases

ROOT = cases.ROOT
MODEL = "web/assets/models/"
FIX = "reference/engineering/"


@dataclass(frozen=True)
class Case:
    title: str
    inputs: tuple
    sources: tuple = ()
    parents: tuple = ()
    tool: str = ""


def reports(*keys):
    return tuple(MODEL + "checks/" + s + ".json" for s in keys)


def fixture(*names):
    return tuple(FIX + name for name in ("snapshot.json",*names))


CASES = {
    "inventory": Case("装配归属与机械传递", (MODEL+"parts_manifest.json", *reports("installed_fv","board_register")), ("installed_fv",)),
    "profile": Case("照片标尺与轮廓残差", (*fixture("profile.json","geometry.npz","td_055.jpg"),"docs/assets/beni-evidence/profile.jpg"), ("hood_projection",)),
    "drive": Case("带轮、销孔与弹簧", fixture("geometry.npz"), ("leg_calibration","kinematics")),
    "impact": Case("三点固定与跌落假设", (*fixture("supports.json"),"docs/simulation_gravity_impact_report.json"), ("frame_shock",), ("inventory",)),
    "channels": Case("接线、时序与控制反例", (*fixture("lanes.json"),"cad/mfg_parts/**/*.json",
                     *reports("interfaces","swing","copper_audit","flow_timing")),("installed_fv","flow_timing"),("inventory",)),
    "senses": Case("通光记录与三麦频响", (*fixture("rays.json","microphone.json"),
                   *reports("rays","pupil_clearance","aperture","response","installed_fv")), ("voice_line",)),
    "jump": Case("两条起跳轨迹的供电", (*fixture("take20.npz","eco05.npz","drive.json"),*reports("supply_window")),
                 ("drive_limits",), ("inventory",)),
    "terrain": Case("同胎草地的重心对照", reports("film_program")),
    "pin": Case("销轴 200 N 有限元",fixture("Input_Stud_brace03.brep","loose.inp","piloted.inp"),
                ("mount_results","pin_results"),("inventory",),"ccx"),
    "cad": Case("重建并重开九个实体", ("scripts/engineering_cad.py",),("leg_shell","engineering_cad"),("inventory",),"python"),
    "preview": Case("同版网格、关键帧与成像", ("blender/engineering_preview.py",),(),("cad",),"blender"),
    "release": Case("整机、原片、网页与规格书", ("cad/beni_assembly.FCStd","blender/beni_video1_teardown.blend",
                    "deliveries/modules/*.mp4","deliveries/modules/*.jpg","web/assets/models/checks/*.json",
                    "docs/assets/engineering/A[0-9][0-9].json",
                    "web/assets/models/*.json","web/assets/models/*bundle.js","web/index.html","web/assets/assembly.js",
                    "docs/SPEC-002-*.html","docs/assets/spec-002/*.*","cad/mfg_parts/head_packages.json",
                    "deliveries/beni_video2_capabilities.mp4","blender/fonts/mondo-robotics.svg",
                    "web/assets/evidence/fcc/ant_gain*_p1.png","web/assets/evidence/official/charging_hub.png","web/assets/evidence/official/motion_tracker.png",
                    "blender/assembly_program.py","blender/verify_playback.py","cad/assembly_service.py","cad/assembly_take.py",
                    "cad/film_edition.py","cad/hip_output.py","scripts/assembly_playback.py","scripts/assembly_release_check.py",
                    "scripts/head_screen.py","scripts/trail_screen.py","scripts/film_screen.py","scripts/service_release_check.py",
                    "scripts/verify_web_app.py"), ("check_beni_release","check_beni_spec"))
}
EDA_INPUTS = ("cad/mfg_parts/head/Sensor.json", "cad/mfg_parts/head/ISP.json",
              "scripts/eda/coupon.py", "scripts/eda/fabrication.py", "scripts/eda/read_step.py", "scripts/eda/bench.py")
EDA_CASES = {
    "jf_kicad": Case("KiCad 主摄排线试板", EDA_INPUTS+("scripts/eda/kicad.py",), tool="kicad"),
    "jf_librepcb": Case("LibrePCB 主摄排线试板", EDA_INPUTS+("scripts/eda/libre.py", "scripts/eda/rules.lp",
                   "scripts/eda/jobs.lp"), tool="librepcb"),
}
COMPUTE = "deliveries/prototype/compute/"
MECHANICS = "deliveries/prototype/mechanics/"
HEAD_CASES = {
    "head_review": Case("头部原理图、三板与封装",
        ("cad/mfg_parts/head_packages.json", *("cad/mfg_parts/head/"+name+".json" for name in ("CPU","ISP","Sensor")),
         COMPUTE+"original/stack.json", COMPUTE+"original/PF00024-02.csv", COMPUTE+"head-review/**/*"),
        ("head_review",), tool="kicad"),
    "head_routing": Case("布线、回流与工艺否决",
        (COMPUTE+"head-routing/routing.json", COMPUTE+"head-routing/seeds/*.json", COMPUTE+"head-routing/Sensor/**/*",
         "scripts/head_escape.cpp","scripts/head_route.py","scripts/head_copper.py"),
        ("head_routing",), ("head_review",), "kicad"),
    "head_signal": Case("局部阻抗与反射", (COMPUTE+"head-routing/signal.json",),
        ("head_signal",), ("head_routing",), "ngspice"),
    "head_fit": Case("三板、螺柱、排线与供电",
        (MECHANICS+"BeniStudy.FCStd", MECHANICS+"stack.json", MECHANICS+"Camera/assembly.json",
         COMPUTE+"peripherals/paths.csv", COMPUTE+"head-fit/fit.json"),
        ("head_fit","head_fit_native"), ("head_signal",), "kicad")
}
SUITES = {"core":[k for k,v in CASES.items() if not v.tool and k!="release"], "full":list(CASES),
          "eda":list(EDA_CASES), "head":list(HEAD_CASES)}
CASES.update(EDA_CASES)
CASES.update(HEAD_CASES)
SUITES["bench"] = [k for k in CASES if k!="release"]


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def encode(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",",":")).encode("utf8")


def digest(data):
    return hashlib.sha256(encode(data)).hexdigest()


def write(path, data):
    temp = path.with_name("."+path.name+"."+uuid.uuid4().hex)
    temp.write_bytes(encode(data)+b"\n")
    os.replace(temp,path)


def plan(names):
    selected, walking = [], set()
    def add(name):
        if name in walking or name not in CASES:
            raise ValueError("Invalid dependency: "+name)
        if name in selected:
            return
        walking.add(name)
        for parent in CASES[name].parents:
            add(parent)
        walking.remove(name)
        selected.append(name)
    if not names:
        raise ValueError("Empty case list")
    for key in names:
        add(key)
    return selected


def sources(names, eda=False):
    files = set()
    queue = list(names)
    while queue:
        name = queue.pop()
        for rel in (("scripts/eda","scripts","cad") if eda else ("scripts","cad")):
            file = ROOT/rel/(name+".py")
            if not file.is_file() or file in files:
                continue
            files.add(file)
            for node in ast.walk(ast.parse(file.read_text("utf-8-sig"))):
                if isinstance(node,ast.Import):
                    queue.extend(t.name.split(".")[0] for t in node.names)
                elif isinstance(node,ast.ImportFrom) and node.module:
                    queue.append(node.module.split(".")[0])
    return files


def versions():
    if os.environ.get("BENI_ISOLATED")!="1":
        from engineering_paths import archive
        fallback = archive() / "deps"
        if fallback.is_dir() and str(fallback) not in sys.path:
            sys.path.append(str(fallback))
    runtime = {"python":sys.version.split()[0],"host":platform.system()+"-"+platform.machine()}
    for tag in ("numpy","scipy","pillow","shapely","manifold3d","z3-solver","beautifulsoup4","opencv-python","opencv-python-headless","trimesh"):
        try:
            runtime[tag] = packages.version(tag)
        except packages.PackageNotFoundError:
            continue
    return runtime


def evaluator_id(name):
    tree = ast.parse(cases.read(Path(cases.__file__)))
    funcs = {v.name:v for v in tree.body if isinstance(v,ast.FunctionDef)}
    always = [ast.dump(v) for v in tree.body if not isinstance(v,ast.FunctionDef)]
    used = set()
    queue = [name]
    while queue:
        k = queue.pop()
        if k in used:
            continue
        used.add(k)
        queue.extend(x.id for x in ast.walk(funcs[k]) if isinstance(x,ast.Name) and x.id in funcs)
    return digest(always + [ast.dump(funcs[k]) for k in sorted(used)])


def fingerprint(name, upstream, env):
    job = CASES[name]
    files = sources((*job.sources, "head_replay") if name in HEAD_CASES else job.sources, name in HEAD_CASES) | {Path(__file__).resolve()}
    for module in job.sources:
        if not any(p.stem==module for p in files):
            raise FileNotFoundError("module "+module)
    for pattern in job.inputs:
        matches = [f for f in ROOT.glob(pattern) if f.is_file()]
        if not matches:
            raise FileNotFoundError(pattern)
        files.update(matches)
    inputs = {p.relative_to(ROOT).as_posix():cases.sha(p) for p in sorted(files)}
    snapshot = FIX+"snapshot.json"
    if snapshot in inputs:
        data = cases.load(ROOT/snapshot)
        tag = {"files":{n[len(FIX):]:data["files"][n[len(FIX):]] for n in inputs if n.startswith(FIX) and n!=snapshot}}
        if name=="channels":
            tag["boards"]=data["boards"]
        checks = {"impact","pin","jump","channels"}
        tag["live"]={k:v for k,v in data["sources"].items() if k in inputs or (name in checks and k==MODEL+"parts_manifest.json")}
        if name in checks and MODEL+"parts_manifest.json" not in tag["live"]:
            raise cases.Rejected("snapshot lacks model reference")
        inputs.pop(snapshot)
        inputs[snapshot+"#"+name] = digest(tag)
        for k,expected in tag["live"].items():
            if cases.sha(ROOT/k)!=expected:
                raise cases.Rejected("snapshot source changed: "+k)
    identity = dict(name=name, files=inputs, evaluator=evaluator_id(name), runtime=env, parents={p:upstream[p]["id"] for p in job.parents})
    if job.tool:
        identity["engine"] = cases.sha(cases.binary(job.tool))
    if name in HEAD_CASES:
        for module in (("scikit-rf","pandas","sexpdata") if name=="head_signal" else ("sexpdata",)):
            try:
                identity[module] = packages.version(module)
            except packages.PackageNotFoundError as exc:
                raise FileNotFoundError("package "+module) from exc
    if name in ("head_signal","head_fit"):
        identity["spice"] = cases.sha(cases.binary("ngspice"))
        identity["shared"] = cases.sha(cases.binary("shared"))
    if name=="head_fit":
        assembly = ROOT/MECHANICS/"BeniStudy.FCStd"
        with assembly.open("rb") as f:
            if f.read(42).startswith(b"version https://git-lfs.github.com/spec/"):
                raise FileNotFoundError("LFS pointer: "+assembly.name)
        if inputs[MECHANICS+"BeniStudy.FCStd"]!=cases.load(ROOT/MECHANICS/"stack.json")["check"]["sha"]:
            raise cases.Rejected("BeniStudy.FCStd differs from stack")
        reader = cases.binary("python")
        for item in ("python.exe","FreeCAD.pyd","FreeCADApp.dll","FreeCADBase.dll","../lib/Part.pyd","../lib/MeshPart.pyd"):
            identity[item] = cases.sha(reader if item=="python.exe" else reader.parent/item)
    if name in EDA_CASES or job.tool=="kicad":
        if name in EDA_CASES:
            identity["step_reader"] = cases.sha(cases.binary("python"))
        cli = cases.binary(job.tool)
        if job.tool == "librepcb":
            identity["stroke_font"] = cases.sha(cli.parent.parent/"share/librepcb/fontobene/newstroke.bene")
        for dll in ("_pcbnew.dll", "_eeschema.dll", "kicommon.dll", "_pcbnew.kiface", "_eeschema.kiface"):
            if (cli.parent/dll).is_file():
                identity[dll] = cases.sha(cli.parent/dll)
    return identity


def outputs(folder):
    return {f.relative_to(folder).as_posix():cases.sha(f) for f in sorted(folder.rglob("*")) if f.is_file()}


def reusable(base, name, identity):
    key = digest(identity)
    for old in sorted(base.glob(f"{name}-*"),reverse=True):
        file = old/"record.json"
        if not file.is_file():
            continue
        try:
            box = cases.load(file)
            claimed = box.pop("id")
            if (claimed!=digest(box) or box["state"]!="verified" or box["name"]!=name or box["input"]!=key or box["dependencies"]!=identity or
                    not box["result"]["negative"] or not box["result"]["measured"] or
                    not box["outputs"] or outputs(old/"payload")!=box["outputs"] or
                    box["result"]!=cases.load(old/"payload"/"values.json")):
                continue
        except (OSError,KeyError,ValueError,AttributeError,TypeError):
            continue
        return dict(box,id=claimed), old/"payload"
    return None


def run_case(folder,name,identity,parents,upstream):
    work = folder/"payload"
    work.mkdir(parents=True)
    start = time.monotonic()
    record = dict(name=name, started=stamp(), input=digest(identity), dependencies=identity)
    write(folder/"started.json",record)
    try:
        with (work/"console.log").open("w",encoding="utf8") as log:
            with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
                out = cases.preview(work,parents) if name=="preview" else getattr(cases,name)(work)
        if not out.get("measured") or not out.get("negative") or not out.get("scope"):
            raise cases.Rejected("incomplete result")
        if fingerprint(name,upstream,identity["runtime"])!=identity:
            raise cases.Rejected("input changed during execution")
        for key in identity["parents"]:
            if outputs(parents[key])!=upstream[key]["outputs"]:
                raise cases.Rejected("parent changed during execution: "+key)
        write(work/"values.json",out)
        record.update(state="verified", result=out, outputs=outputs(work))
    except Exception as exc:
        if isinstance(exc,cases.Rejected):
            state = "rejected"
        elif isinstance(exc,(FileNotFoundError,ImportError)):
            state = "unavailable"
        else:
            state = "error"
        (folder/"failure.txt").write_text(traceback.format_exc(),encoding="utf8")
        record.update(state=state, reason=f"{type(exc).__name__}: {exc}")
    record.update(ended=stamp(), seconds=round(time.monotonic()-start,3))
    record["id"] = digest(record)
    write(folder/"record.json",record)
    return record, work


def execute(workspace, selected=None, until=None):
    root = Path(workspace).expanduser().resolve()
    if selected is not None:
        items = plan(selected)
        if until and until not in items:
            raise ValueError("stop target absent")
        root.mkdir(parents=True,exist_ok=False)
        write(root/"run.json",{"format":1,"started":stamp(),"items":items,"selection":selected})
    else:
        run = cases.load(root/"run.json")
        items = plan(run["selection"])
        if run["format"]!=1 or items!=run["items"] or (until and until not in items):
            raise ValueError("run graph changed")
    state = root/"attempts"
    state.mkdir(exist_ok=True)
    env = versions()
    start = time.monotonic()
    records, results, payloads = {}, {}, {}
    print("workspace",root,flush=True)
    for name in items:
        spec = CASES[name]
        missing = [p for p in spec.parents if p not in results]
        if missing:
            records[name] = dict(state="blocked",reason="requires "+", ".join(missing))
        else:
            try:
                identity = fingerprint(name,results,env)
                cached = reusable(state,name,identity)
                if cached:
                    record, location = cached
                else:
                    target = state/f"{name}-{time.time_ns()}-{uuid.uuid4().hex[:6]}"
                    record, location = run_case(target,name,identity,payloads,results)
                summary = {key:record[key] for key in ("state","seconds","id") if key in record}
                summary.update(reused=bool(cached), folder=location.parent.relative_to(root).as_posix())
                if record["state"]=="verified":
                    results[name] = record
                    payloads[name] = location
                else:
                    summary["reason"]=record["reason"]
                records[name] = summary
            except Exception as exc:
                state_name = "rejected" if isinstance(exc,cases.Rejected) else "unavailable" if isinstance(exc,FileNotFoundError) else "error"
                records[name] = dict(state=state_name,reason=f"{type(exc).__name__}: {exc}")
        item = records[name]
        print(name,item["state"],"reused" if item.get("reused") else "ran",item.get("reason",item.get("seconds","")),flush=True)
        data = dict(items=items, cases=records, complete=len(results)==len(items), updated=stamp(),
                    pending=[k for k in items if k not in results], seconds=round(time.monotonic()-start,3))
        write(root/"status.json",data)
        if name == until:
            break
    return data


def cli():
    p = argparse.ArgumentParser(description="Beni engineering checks")
    choice = p.add_mutually_exclusive_group()
    choice.add_argument("--suite",choices=SUITES)
    choice.add_argument("--only",nargs="+",choices=CASES)
    choice.add_argument("--resume",type=Path)
    choice.add_argument("--list",action="store_true")
    p.add_argument("--out",type=Path)
    p.add_argument("--stop-after",choices=CASES)
    p.add_argument("--expect-suite",choices=SUITES)
    args = p.parse_args()
    if args.list:
        for name, job in CASES.items():
            print(name, job.title, "/".join(job.parents) or "direct", job.tool or "Python")
        return 0
    if args.expect_suite and (not args.resume or cases.load(args.resume/"run.json")["selection"]!=SUITES[args.expect_suite]):
        p.error("resume suite does not match the original selection")
    if args.resume is not None and args.out is not None:
        p.error("--out and --resume refer to different operations")
    dest = args.resume or args.out or Path(tempfile.gettempdir())/"beni-engineering"/uuid.uuid4().hex
    selected = None if args.resume is not None else args.only or SUITES[args.suite or "core"]
    data = execute(dest, selected, args.stop_after)
    if data["complete"]:
        return 0
    if any(k["state"] in ("error","unavailable") for k in data["cases"].values()):
        return 2
    if any(k["state"]=="rejected" for k in data["cases"].values()):
        return 1
    return 3


if __name__ == "__main__":
    raise SystemExit(cli())
