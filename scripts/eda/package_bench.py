import argparse
import json
import os
from pathlib import Path
import shutil

import bench
import compare
from coupon import require, sha, write
import spice


def publish_project(trial, dest, tool):
    source = compare.verified(trial, tool)[1]/"reference"
    if tool == "kicad":
        names = ["fp-lib-table", "sym-lib-table", "TestJF.kicad_sym", "TestJF.pretty/JF27.kicad_mod"]
        names += ["JF27.kicad_" + suffix for suffix in ("pro", "pcb", "sch")]
    else:
        names = ["JF27.lpp", ".librepcb-project", "resources/fontobene/newstroke.bene"]
        for scope in ("library", "project", "boards", "schematics", "circuit"):
            for file in (source/scope).rglob("*"):
                if file.is_file() and (file.name.startswith(".librepcb-") or
                                       (file.suffix == ".lp" and not file.name.endswith(".user.lp"))):
                    names.append(file.relative_to(source).as_posix())
    for name in names:
        target = dest/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source/name, target)
        require(sha(source/name) == sha(target), name)
    return len(names)


def reopen(root, work):
    base = Path(os.environ["BENI_EDA"])
    target = work/"reopen"
    for tool in compare.TOOLS:
        folder = target/tool
        shutil.copytree(root/tool, folder)
        if tool == "kicad":
            exe = base/"kicad/bin/kicad-cli.exe"
            result = bench.kicad_check(exe, folder/"JF27.kicad_pro", "reference")
        else:
            exe = base/"libre/bin/librepcb-cli.exe"
            result = bench.libre_check(exe, folder/"JF27.lpp", "reference")
        require(result == {"erc": [], "drc": []}, ("project", tool, result))
        for item in (root/tool).rglob("*"):
            if item.is_file():
                rel = item.relative_to(root/tool)
                require(sha(item) == sha(folder/rel), ("changed after reopening", tool, str(rel)))


def publish(args):
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    web = out/"jf27"
    compare.output(args.runs, web)
    target = out/"bench"
    counts = {k: publish_project(args.runs[0], target/k, k) for k in compare.TOOLS}
    reopen(target, out)
    solver = out/"simulations"
    spice.evaluate(solver)
    data = json.loads((solver/"readback.json").read_bytes())
    output = target/"spice"
    output.mkdir()
    for case in data["trials"]:
        src = solver/case["test"]/"circuit.cir"
        require(sha(src) == case["circuit"], "replaced input")
        shutil.copyfile(src, output/(case["test"]+".cir"))
    shutil.copyfile(solver/"readback.json", output/"readback.json")
    require(json.loads((output/"readback.json").read_bytes()) == data, "replaced trace")
    invalid = json.loads((solver/"wrong-C/vectors.json").read_bytes())["shared"]
    present = dict(v=data["v"], wrong=data["wrong"], peak=data["peak"], points=len(data["analytic"]),
                   max_pair=data["trials"][1]["differences"]["v(out)"],
                   reject=data["trials"][2]["status"], ok=data["trace"], drift=invalid)
    write(web/"curve.js", "window.rcBench=" + json.dumps(present, allow_nan=False, separators=(",", ":")))
    print(counts, "ERC DRC clean after reopening")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    publish(parser.parse_args())
