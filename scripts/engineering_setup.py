import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

SCRIPTS = Path(__file__).resolve().parent
REPO = SCRIPTS.parent
LOCK = SCRIPTS/"requirements-windows.lock"
PACKAGES = json.loads((SCRIPTS/"engineering_windows.json").read_bytes())
TOOLS = {"core":(), "eda":("fc","kicad","libre"), "head":("fc","kicad","ngspice47"),
         "full":("fc","blender"), "bench":("fc","kicad","ngspice47","libre","blender")}
ASSEMBLY = "deliveries/prototype/mechanics/BeniStudy.FCStd"


def digest(path):
    with path.open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def require(test, reason):
    if not test:
        raise RuntimeError(reason)


def run(cmd, capture=False, codes=(0,)):
    p = subprocess.run(list(map(str,cmd)), cwd=REPO, stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE if capture else None, stderr=subprocess.PIPE if capture else None,
                       creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    body = (p.stdout or p.stderr).decode("utf8","replace").strip() if capture else ""
    reason = p.stderr.decode("utf8","replace").strip() if capture and p.stderr else body
    require(p.returncode in codes, f"{Path(cmd[0]).name} returned {p.returncode} {reason[-450:]}")
    return body


def verify(path, sha):
    require(path.is_file(), f"missing {path}")
    require(digest(path)==sha, f"checksum mismatch at {path}")


def archive(opts, key):
    spec = PACKAGES[key]
    target = opts.cache/spec["file"]
    if not target.is_file():
        require(not opts.offline, f"offline archive missing at {target}")
        opts.cache.mkdir(parents=True,exist_ok=True)
        curl = Path(os.environ["SystemRoot"])/"System32/curl.exe"
        for url in spec["urls"]:
            print("download",spec["file"],flush=True)
            stage = target.with_suffix("."+uuid.uuid4().hex+".part")
            try:
                run([curl,"--fail","--silent","--show-error","--location","--proto","=https",
                     "--proto-redir","=https","--connect-timeout","25","--speed-limit","1024",
                     "--speed-time","90","--retry","1","--output",stage,url])
            except RuntimeError:
                continue
            verify(stage,spec["sha256"])
            stage.rename(target)
            break
    verify(target,spec["sha256"])
    return target


def validate_tool(folder, key):
    for filename, sha in PACKAGES[key]["files"].items():
        verify(folder/filename,sha)


def provide(opts, key):
    parent = opts.root/"tools"
    dest = parent/key
    if not dest.exists():
        require(opts.mode!="check", f"missing tool {key} at {dest}")
        tool = archive(opts,"7zr") if key=="7zip" else provide(opts,"7zip")/"7z.exe"
        source = archive(opts,key)
        folder = parent/("install-"+uuid.uuid4().hex[:10])
        folder.mkdir(parents=True)
        flags = ["-tNsis"] if key=="kicad" else []
        print("unpack",key,flush=True)
        run([tool,"x","-bd","-y","-o"+str(folder),*flags,source,*PACKAGES[key].get("include",())],True)
        validate_tool(folder,key)
        folder.rename(dest)
    validate_tool(dest,key)
    return dest


def python_env(opts):
    require(sys.version_info[:3]==(3,12,14), "wrong managed Python")
    locks = [LOCK]
    if opts.mode=="film":
        locks.append(SCRIPTS/"series/requirements-windows.lock")
    folder = opts.root/("py312-"+"-".join(digest(lock)[:10] for lock in locks))
    python = folder/"Scripts/python.exe"
    content = "\n".join(lock.read_text("utf8") for lock in locks)
    expected = dict(re.findall(r"^([\w.-]+)==([^\s]+)",content,re.M))
    require(expected and len(expected)==sum("==" in s for s in content.splitlines()), "unparsed lock entry")
    if opts.mode not in ("check","compare"):
        if not python.exists():
            run([opts.uv,"venv","--no-python-downloads","--python",sys.executable,folder])
        run([opts.uv,"pip","install","--strict","--no-deps","--require-hashes","--only-binary",":all:",
             "--no-python-downloads","--python",python,*(arg for lock in locks for arg in ("-r",lock))])
    require(python.is_file(),f"missing interpreter at {python}")
    run([opts.uv,"pip","check","--python",python,"--no-python-downloads"])
    installed = json.loads(run([opts.uv,"pip","list","--python",python,"--format","json"],True))
    found = {pkg["name"].lower().replace("_","-"):pkg["version"] for pkg in installed}
    changed = sorted(k for k in set(found)|set(expected) if found.get(k)!=expected.get(k))
    require(not changed,f"unexpected environment {folder} {changed}")
    check = ("import sys, pathlib, numpy, scipy, shapely, cv2, skrf, z3, sexpdata, manifold3d; "
             "print(sys.version.split()[0],pathlib.Path(sys.base_prefix).resolve()==pathlib.Path(sys.argv[1]).resolve())")
    require(run([python,"-I","-B","-c",check,Path(sys.executable).parent],True)=="3.12.14 True","unexpected Python origin")
    print("verified Python",python,len(expected),"packages",flush=True)
    return python


def engines(opts):
    paths = {key:provide(opts,key) for key in TOOLS[opts.suite]}
    tests = []
    if "fc" in paths:
        folder = paths["fc"]/"FreeCAD_1.1.3-Windows-x86_64-py311/bin"
        fc = str(folder/"python.exe")
        ccx = str(folder/"ccx.exe")
        os.environ.update(FREECAD_BIN=str(folder),FREECAD_PYTHON=fc,BENI_FREECAD_PYTHON=fc,
                          CALCULIX_EXE=ccx)
        probe = "import FreeCAD as A,Part; print('.'.join(A.Version()[:3]),Part.makeBox(1,2,3).Volume)"
        tests.extend([([fc,"-B","-c",probe],"1.1.3 6.0"),([ccx,"-v"],"Version 2.22")])
    if "kicad" in paths:
        cli = str(paths["kicad"]/"bin/kicad-cli.exe")
        os.environ.update(BENI_EDA=str(paths["kicad"].parent),KICAD_CLI=cli,
                          KICAD_CONFIG_HOME=str(opts.root/"config"),KICAD_DISABLE_DATA_COLLECTION="1")
        tests.append(([cli,"version"],"10.0.9"))
    if "libre" in paths:
        cli = str(paths["libre"]/"bin/librepcb-cli.exe")
        os.environ["LIBREPCB_CLI"] = cli
        tests.append(([cli,"--version"],"LibrePCB CLI Version 2.1.1"))
    if "ngspice47" in paths:
        exe = str(paths["ngspice47"]/"Spice64/bin/ngspice_con.exe")
        tests.append(([exe,"-n","-v"],"ngspice-47"))
    if "blender" in paths:
        exe = str(paths["blender"]/"blender-5.3.1-windows-x64/blender.exe")
        os.environ["BLENDER_EXE"] = exe
        tests.append(([exe,"--background","--factory-startup","--version"],"Blender 5.3.1"))
    for cmd, match in tests:
        result = run(cmd,True,(0,201) if cmd[-1]=="-v" and Path(cmd[0]).name=="ccx.exe" else (0,))
        require(match in result,f"expected {match} from {cmd[0]}")
        print(Path(cmd[0]).name,match,flush=True)


def lfs(opts):
    names = []
    if opts.suite in ("head","bench"):
        names.append(ASSEMBLY)
    if opts.suite=="full":
        if opts.mode!="film":
            names.extend(["cad/beni_assembly.FCStd","blender/beni_video1_teardown.blend",
                          "deliveries/modules/beni_video1_teardown.mp4"])
        names.extend(p.relative_to(REPO).as_posix() for p in (REPO/"deliveries/modules").glob("A[0-9][0-9]-*.mp4"))
    for name in names:
        path = REPO/name
        require(path.is_file(),f"missing tracked file {name}")
        with path.open("rb") as stream:
            record = stream.read(200)
        if record.startswith(b"version https://git-lfs.github.com/spec/"):
            require(not opts.offline,f"LFS pointer at {name}. Supply this object before offline replay.")
            expected = re.search(rb"oid sha256:([a-f0-9]{64})",record)
            require(expected is not None, f"invalid LFS pointer at {name}")
            run(["git","lfs","pull","--include="+name,"--exclude="])
            verify(path,expected[1].decode("ascii"))
        if name==ASSEMBLY:
            verify(path,json.loads((path.parent/"stack.json").read_bytes())["check"]["sha"])


def films(opts, python):
    bin_dir = provide(opts,"ffmpeg")/"ffmpeg-9.1-essentials_build/bin"
    for name in ("ffmpeg","ffprobe"):
        version = run([bin_dir/(name+".exe"),"-version"],True).splitlines()[0]
        require(version.startswith(name+" version 9.1-essentials_build-www.gyan.dev "), "unexpected "+name)
        print(version,flush=True)
    env = dict(os.environ,PATH=str(bin_dir)+os.pathsep+os.environ["PATH"])
    for key in ("BENI_STUDY","BENI_ASSEMBLY_WORK","BENI_BEHIND","BENI_SERIES"):
        env.pop(key,None)
    return subprocess.run([python,"-B","-s","-X","utf8",SCRIPTS/"series/verify_products.py","--deep"],
                          cwd=REPO,env=env,stdin=subprocess.DEVNULL).returncode


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--uv",type=Path,required=True)
    p.add_argument("--cache",type=Path,required=True)
    p.add_argument("--mode",type=str.lower,choices=("install","check","run","resume","compare","build","film"),required=True)
    p.add_argument("--suite",type=str.lower,choices=TOOLS,required=True)
    p.add_argument("--run-dir",type=Path)
    p.add_argument("--against",type=Path)
    p.add_argument("--offline",action="store_true")
    opts = p.parse_args()
    if opts.mode=="film":
        require(opts.suite=="full" and not opts.run_dir and not opts.against,"Film requires full without a run directory")
    if opts.mode=="resume":
        require(opts.run_dir and (opts.run_dir/"run.json").is_file(),"missing run.json for resume")
    if opts.mode=="build":
        require(opts.suite=="head","Build requires the head suite")
    if opts.mode in ("run","build") and opts.run_dir:
        require(not opts.run_dir.exists(),"Run needs a new folder. Resume needs the prior folder.")
    if opts.mode in ("check","compare"):
        opts.offline = True
    if opts.offline:
        os.environ["UV_OFFLINE"] = "1"
    os.environ.update(GIT_TERMINAL_PROMPT="0",GCM_INTERACTIVE="Never",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",
                      BENI_ISOLATED="1",PYTHONUTF8="1",PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",PYTHONPATH="")
    os.environ.pop("QT_QPA_PLATFORM",None)
    python = python_env(opts)
    if opts.mode=="compare":
        require(opts.run_dir and opts.against,"need two run directories")
        return subprocess.run([python,"-B","-s","-X","utf8",SCRIPTS/"compare_engineering_runs.py","--suite",
                               opts.suite,opts.run_dir,opts.against],cwd=REPO,stdin=subprocess.DEVNULL).returncode
    lfs(opts)
    if opts.mode=="film":
        return films(opts,python)
    engines(opts)
    if opts.mode in ("install","check"):
        print(f"Tools ready for {opts.suite}. No engineering cases executed.")
        return 0
    if opts.mode=="build":
        folder = provide(opts,"compiler")/"w64devkit/bin"
        compiler = folder/"g++.exe"
        require(run([compiler,"-dumpfullversion"],True)=="16.2.0","unexpected C++ version")
        os.environ["PATH"] = str(folder)+os.pathsep+os.environ["PATH"]
        path = opts.run_dir or opts.root/"runs"/("build-"+uuid.uuid4().hex[:10])
        return subprocess.run([python,"-B","-s","-X","utf8",SCRIPTS/"eda/head_rebuild.py",
                               "--out",path,"--compiler",compiler],cwd=REPO,stdin=subprocess.DEVNULL).returncode
    cmd = [python,"-B","-s","-X","utf8",SCRIPTS/"engineering_loop.py"]
    if opts.mode=="resume":
        cmd.extend(["--resume",opts.run_dir,"--expect-suite",opts.suite])
    else:
        path = opts.run_dir or opts.root/"runs"/(opts.suite+"-"+uuid.uuid4().hex[:10])
        cmd.extend(["--suite",opts.suite,"--out",path])
    return subprocess.run(cmd,cwd=REPO,stdin=subprocess.DEVNULL).returncode


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (OSError,RuntimeError,ValueError,KeyError) as error:
        print("Setup stopped:",error,file=sys.stderr)
        raise SystemExit(2)
