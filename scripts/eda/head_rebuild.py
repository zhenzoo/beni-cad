import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

import sexpdata

from coupon import dump, require, sha
from head_check import foot_id, group, one
from head_review import REVIEW, manifest, read, verify
import head_routing as router
import head_signal as signal
import head_fit as fit


def project(folder, key):
    return folder / key / (key + ".kicad_pcb")


def process_history(work, records):
    logs = sorted(work.rglob("*.exit.json"))
    require(work.is_dir() and records == [read(p) for p in logs], "process history drift")
    for path, record in zip(logs, records):
        directory = path.parent
        trial = directory.parent == work / "trials" and directory.name in {"overshoot", "baseline", "omitted_return"}
        require(trial or directory.parent == work and directory.name in {"ISP", "CPU", "Sensor"}, "unknown retry folder")
        name = "CPU" if trial else directory.name
        sch, pcb = name + ".kicad_sch", name + ".kicad_pcb"
        commands = {
            "erc.json": (["sch", "erc", "--format", "json", "-o", "erc.json", sch], ["erc.json"]),
            "readback.xml": (["sch", "export", "netlist", "--format", "kicadxml", "-o", "readback.xml", sch], ["readback.xml"]),
            "drc.json": (["pcb", "drc", "--schematic-parity"] + (["--refill-zones"] if trial else []) +
                         ["--format", "json", "-o", "drc.json", pcb], ["drc.json"]),
        }
        if not trial:
            commands["sch-convert"] = (["sch", "upgrade", sch], [sch])
            commands["pcb-convert"] = (["pcb", "drc", "--refill-zones", "--save-board", "--schematic-parity",
                                       "--format", "json", "-o", "refill.json", pcb], [pcb, "refill.json"])
        op = path.name.removesuffix(".exit.json")
        require(op in commands and set(record) == {"args", "exit"} and record["args"] == commands[op][0],
                "unexpected native command")
        allowed = {0xC0000409} if op.endswith("-convert") else {0xC0000409, 0xC0000005}
        require(record["exit"] in allowed, "unexpected native exit")
        for item in commands[op][1]:
            original = directory / item
            repeated = directory / (op + "-repeat") / item
            require(original.is_file() and repeated.is_file() and repeated.stat().st_size and sha(original) == sha(repeated),
                    "missing or changed retry output")


def verify_boards(candidate):
    old = read(REVIEW / "audit.json")
    new = read(candidate / "audit.json")
    for path, row in ((REVIEW, old), (candidate, new)):
        require(row["files"] == manifest(path), "board manifest drift")
    boards = old["cards"]
    require(set(boards) == {"Sensor", "ISP", "CPU"}, "unexpected card list")
    for key in boards:
        rel = project(Path(), key)
        require(router.stable_board(REVIEW / rel) == router.stable_board(candidate / rel), "geometry drift " + key)
        for row in (old, new):
            del row["files"][rel.as_posix()]
    process_history(candidate.parent / "work", new.pop("restarts"))
    require(isinstance(old.pop("restarts"), list), "missing process history")
    require(new == old, "engineering outputs or source files differ")
    for name in ("placements.csv", "single-endpoints.csv", "boundary-warnings.csv"):
        require(sha(REVIEW / name) == sha(candidate / name), "changed table " + name)
    return {k: card["parts"] for k, card in boards.items()}


def verify_signal(folder):
    report = read(folder / "signal.json")
    require(report.pop("input") == sha(folder / "routing.json"), "signal input drift")
    return report


def displaced_board(path, distance):
    tree = sexpdata.loads(path.read_text("utf8"))
    hole, = [fp for fp in group(tree, "footprint") if foot_id(fp) == "H2"]
    pos = one(hole, "at")
    pos[1] = round(pos[1] + distance, 6)
    return hashlib.sha256((sexpdata.dumps(tree).strip() + "\n").encode()).hexdigest()


def physical_signature(folder, boards, routing):
    result = fit.comparable(read(folder / "fit.json"))
    for key, path in (("review", boards / "audit.json"), ("routing", routing / "routing.json"),
                      ("signal", routing / "signal.json")):
        require(result["inputs"].pop(key) == sha(path), "wrong assembly input " + key)
    actual = {key: sha(project(boards, key)) for key in ("CPU", "ISP", "Sensor")}
    for key, digest in actual.items():
        require(result["cards"][key].pop("project") == digest, "board identity " + key)
    cpu = project(boards, "CPU")
    actual.update(rerouted=sha(project(routing, "Sensor")), restored=actual["CPU"],
                  near=displaced_board(cpu, .10), offset=displaced_board(cpu, .25))
    require(set(result["exchange"]) == set(actual), "exchange coverage")
    for key, digest in actual.items():
        require(result["exchange"][key].pop("project") == digest, "wrong physical trial " + key)
    return result


def check_routing(candidate):
    evidence = read(candidate / "routing.json")
    require(evidence["files"] == manifest(candidate / "Sensor"), "changed routing outputs")
    router.compare_files(read(router.ROUTING / "routing.json"), evidence, candidate / "Sensor")
    return evidence


def build(out, compiler):
    cli = Path(os.environ["KICAD_CLI"]).resolve()
    fc = Path(os.environ["BENI_FREECAD_PYTHON"]).resolve()
    require(shutil.which("g++") and Path(shutil.which("g++")).samefile(compiler), "compiler selection")
    version = subprocess.check_output([compiler, "-dumpfullversion"], text=True).strip()
    out.mkdir(parents=True, exist_ok=False)
    print("workspace", out, flush=True)
    before = {p: sha(p) for p in (REVIEW / "audit.json", router.ROUTING / "routing.json",
                                   router.ROUTING / "signal.json", fit.STUDY / "fit.json", fit.MASTER)}
    boards = out / "boards/head-review"
    routing = out / "copper/head-routing"
    assembly = out / "assembly/head-fit"
    verify(cli, None, boards.parent)
    counts = verify_boards(boards)
    print("native projects compared", counts, flush=True)
    router.REVIEW = boards
    router.run(cli, routing.parent, True, True)
    routes = check_routing(routing)
    misses = {k: [t["misses"] for t in rows] for k, rows in routes["attempts"].items()}
    print("unrouted by trial", misses, flush=True)
    waves = signal.analyse(routes, out / "fields")
    waves["input"] = sha(routing / "routing.json")
    dump(routing / "signal.json", waves)
    model = verify_signal(routing)
    require(model == verify_signal(router.ROUTING), "signal response drift")
    fit.REVIEW = boards
    fit.ROUTING = routing
    fit.generate(assembly.parent, cli, fc, False)
    nominal = physical_signature(fit.STUDY, REVIEW, router.ROUTING)
    current = physical_signature(assembly, boards, routing)
    require(current == nominal, "physical comparison differs")
    require(all(sha(p) == h for p, h in before.items()), "reference drift during build")
    require(manifest(boards) == read(boards / "audit.json")["files"], "trial changed after review")
    require(manifest(routing / "Sensor") == routes["files"], "trial changed after simulation")
    require(not current["ready_to_fabricate"] and not current["scope"]["measured"], "invalid release")
    proof = dict(compiler=version, parts=counts, unrouted=misses, selected=model["selection"],
                 restarts=read(boards / "audit.json")["restarts"],
                 impedance_ohm={key: row["field"]["z_pair_ohm"] for key, row in model["cases"].items()},
                 reopened=current["after_reopen"], interference_mm3=current["drill"][1]["volume"],
                 power_mOhm={k: row["round_trip_mOhm"] for k, row in current["power"]["sensitivity"].items()},
                 ready_to_fabricate=current["ready_to_fabricate"], measured=current["scope"]["measured"])
    outputs = (boards / "audit.json", routing / "routing.json", routing / "signal.json",
               assembly / "fit.json", assembly / "HeadFit.FCStd")
    proof["outputs"] = {p.relative_to(out).as_posix(): sha(p) for p in outputs}
    dump(out / "comparison.json", proof)
    print("construction and counterexamples reproduced, review only", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    args = parser.parse_args()
    build(args.out.resolve(), args.compiler.resolve())
