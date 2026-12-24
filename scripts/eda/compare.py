import argparse
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET

from coupon import DRILLS, ROOT, dump, require, sha, source, write
import fabrication as fab

sys.path.append(str(ROOT/"scripts"))
import engineering_loop as loop

TOOLS = ("kicad", "librepcb")


def read(path):
    return json.loads(path.read_bytes())


def verified(run, tool):
    key = "jf_" + tool
    pair = loop.reusable(run/"attempts", key, loop.fingerprint(key, {}, loop.versions()))
    require(pair, ("missing or stale receipt", tool, run))
    rec, work = pair
    status = read(run/"status.json")["cases"][key]
    require(status["state"] == "verified" and status["id"] == rec["id"] and
            (run/status["folder"]).resolve() == work.parent.resolve(), "latest attempt invalid")
    return rec, work/"trial"


def bypasses(path, actual, tool, original):
    top = fab.pick(path/"reference/out/gbr", "*COPPER-TOP.gbr" if tool == "librepcb" else "*F_Cu.gbr")
    signal, pads, strokes = fab.copper(top, original)
    require(pads == actual["pads"] and strokes == actual["traces"], "readback changed")
    duplicated = signal[:-1] + [signal[0]]
    require(duplicated != signal and len(duplicated) == len(signal), "empty mutation")
    try:
        fab.check_pairs(duplicated, original)
    except ValueError as error:
        require(str(error) == "duplicate or missing terminal", error)
    else:
        raise ValueError("silently accepted duplicate")
    expected = deepcopy(original)
    expected[0]["w"] += 0.01
    try:
        fab.copper(top, expected)
    except ValueError as error:
        require("land identity or dimensions" in str(error), error)
    else:
        raise ValueError("wrong aperture")
    try:
        fab.edges(fab.pick(path/"resize/out/gbr", "*OUTLINES.gbr" if tool == "librepcb" else "*Edge_Cuts.gbr"),
                  actual["profile_mm"][0])
    except ValueError as error:
        require("edge coordinates" in str(error), error)
    else:
        raise ValueError("stale outline")
    require(not fab.check_pairs(signal, original), "normal pin list rejected")
    checks = ["duplicate terminal", "pad width drift", "stale outline"]
    if tool == "kicad":
        job = fab.pick(path/"reference/out/gbr", "*.gbrjob")
        stack = fab.pick(path/"reference/out", "stack.ipc2581")
        require(fab.kicad_layers(job, stack) == actual["layers_mm"], "stack readback changed")
        xml = ET.parse(stack)
        layers = {x.get("layerOrGroupRef"): x for x in xml.findall(".//{*}StackupLayer")}
        copper, mask = layers["F.Cu"], layers["F.Mask"]
        a, b = copper.get("thickness"), mask.get("thickness")
        require(float(a) != float(b), "empty layer mutation")
        copper.set("thickness", b)
        mask.set("thickness", a)
        try:
            fab.kicad_layers(job, BytesIO(ET.tostring(xml.getroot())))
        except ValueError as error:
            require(str(error) == "stack thickness mismatch", error)
        else:
            raise ValueError("undetected same-total layer swap")
        checks.append("copper and mask swapped")
    return checks


def _signature(report):
    def item(row):
        if isinstance(row, dict):
            return json.dumps(dict(row, items=sorted(row["items"])), sort_keys=True)
        if " ↔ " in row:
            prefix, sep, body = row.partition(": ")
            pair, mark, limit = body.partition(" < ")
            ends = pair.split(" ↔ ")
            require(sep and len(ends) == 2 and all(ends), ("ambiguous endpoints", row))
            return prefix + sep + " ↔ ".join(sorted(ends)) + mark + limit
        return row
    result = deepcopy(report)
    for case in ("erc", "open", "clearance"):
        for label, rows in result[case].items():
            result[case][label] = sorted(item(r) for r in rows)
    return result


def normal(row):
    return sorted([min(line[0], line[2]), min(line[1], line[3]), max(line[0], line[2]),
                   max(line[1], line[3]), *line[4:]] for line in row["traces"])


def gather(run, tool):
    record, path = verified(run, tool)
    contacts = source()
    require(read(path/"contacts.json") == contacts, "old pinout")
    cases = {}
    for case in ("reference", "swap", "resize"):
        info = read(path/case/"readback.json")
        cases[case] = dict(box=[*info["size_mm"][:2], info["nominal_mm"]], holes=info["holes_mm"],
                           pads=info["pads"], lines=normal(info), mismatches=info["mismatches"])
    summary = record["result"]
    faults = summary["negative"]
    control = bypasses(path, read(path/"reference/readback.json"), tool, contacts["lands"])
    require(faults["swap"]["independent"] == cases["swap"]["mismatches"], "external audit drift")
    require(cases["reference"]["holes"] == [[x, y, 2] for x, y in DRILLS], "missing registration")
    pdf = fab.pick(path/"reference/out", "*.pdf")
    numbers = {k: len(faults[k]["erc" if k == "erc" else "drc"]) for k in ("erc", "open", "clearance")}
    path_tags = {"gerber": fab.pick(path/"reference/out/gbr", "*COPPER-TOP.gbr" if tool == "librepcb" else "*F_Cu.gbr"),
                 "drill": fab.pick(path/"reference/out/gbr", "*NPTH.drl"),
                 "sheet": pdf, "step": fab.pick(path/"reference/out", "*.step"),
                 "netlist": fab.pick(path/"reference/out", "*.d356")}
    detail = dict(engine=summary["measured"]["version"], checks=control,
                  input=record["input"], measured=summary["measured"], native=numbers)
    audit = dict(id=record["id"], seconds=record["seconds"], outputs={k: sha(v) for k, v in path_tags.items()})
    return cases, detail, audit, pdf, faults


def output(trials, dest):
    require(len({p.resolve() for p in trials}) == len(trials) >= 2, "two distinct trials required")
    shared = None
    traces = {}
    reports = {}
    drawings = {}
    for tool in TOOLS:
        group = [gather(run, tool) for run in trials]
        examples, detail, _, pdf, faults = group[0]
        require(all(x[:2] == group[0][:2] for x in group), ("not repeatable", tool))
        baseline = _signature(faults)
        require(all(_signature(x[4]) == baseline for x in group), ("diagnostics changed", tool))
        duplicate = deepcopy(faults)
        errors = duplicate["erc"]["erc"]
        errors[1] = deepcopy(errors[0])
        require(_signature(duplicate) != baseline, ("duplicate fault not detected", tool))
        ids = {x[2]["id"] for x in group}
        require(len(ids) == len(group), ("replayed record", tool))
        if shared is not None:
            for k in shared:
                for key in shared[k]:
                    require(examples[k][key] == shared[k][key], (k, key, "tools disagree"))
        shared = examples
        drawings[tool] = pdf
        traces[tool] = dict(detail=detail, runs=[x[2] for x in group])
        reports[tool] = faults
    dest.mkdir(parents=True, exist_ok=False)
    for tool, pdf in drawings.items():
        shutil.copyfile(pdf, dest/(tool + ".pdf"))
    data = dict(tools=traces, cases=shared)
    write(dest/"data.js", "window.jf27="+json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")))
    dump(dest/"diagnostics.json", reports)
    print({k: [r["seconds"] for r in v["runs"]] for k, v in traces.items()})


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("runs", type=Path, nargs="+")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    output(args.runs, args.out)
