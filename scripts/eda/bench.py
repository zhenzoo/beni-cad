import argparse
import json
import os
from pathlib import Path
import subprocess

from coupon import CASES, NAME, dump, require, sha, source
from fabrication import measure


def invoke(exe, folder, label, args, codes=(0,)):
    env = dict(os.environ, KICAD_CONFIG_HOME=str(folder/"config"),
               KICAD_DOCUMENTS_HOME=str(folder/"documents"))
    proc = subprocess.run([exe, *args], cwd=folder, env=env, timeout=120,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    text = proc.stdout.decode("utf8", "replace")
    text = text.replace(str(folder), ".").replace(str(exe), exe.name)
    dump(folder/(label+".log.json"), dict(args=args, status=proc.returncode, response=text))
    if proc.returncode not in codes:
        raise RuntimeError(f"{label} {proc.returncode} | {text[-600:]}")
    return proc.returncode, text


def libre_check(exe, path, case):
    def command(tag, options, codes=(0,)):
        return invoke(exe, path.parent, tag, ["open-project", path.name, *options], codes)
    command("normalize", ["--save"])
    command("canonical", ["--strict"])
    issues = {}
    for label in ("erc", "drc"):
        if label == "drc" and case == "erc":
            break
        code, log = command(label, ["--"+label], (0, 1))
        rows = [x.split("] ", 1)[-1].strip() for x in log.splitlines() if x.strip().startswith("- [")]
        require("Approved messages: 0" in log and f"Non-approved messages: {len(rows)}" in log,
                ("LibrePCB diagnostics", label, log[-500:]))
        require(code == int(bool(rows)), "LibrePCB result code")
        issues[label] = rows
    if case == "erc":
        require(len(issues["erc"]) == 2 and all(any("Unconnected component signal" in row and
                f"J{i}:14" in row for row in issues["erc"]) for i in (1, 2)), issues)
    elif case == "open":
        require(not issues["erc"] and len(issues["drc"]) == 1 and all(key in issues["drc"][0]
                for key in ("Missing connection", "T14", "J1:14", "J2:14")), issues)
    elif case == "clearance":
        rows = issues["drc"]
        require(not issues["erc"] and len(rows) == 6 and all("Clearance" in row and
                "T14" in row and "0.15 mm" in row for row in rows) and all(any(f"'{k}'" in row
                for row in rows) for k in ("T13", "T15", "J1:13", "J1:15", "J2:13", "J2:15")), issues)
    else:
        require(not any(issues.values()), issues)
        command("jobs", ["--run-jobs", "--outdir", "out"])
    return issues


PDF_CRASH = 0xC0000409


def pdf_readback(path, expected):
    import pymupdf
    if not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError("sheet absent")
    with pymupdf.open(path) as doc:
        if not len(doc) or doc.is_repaired:
            raise RuntimeError("sheet incomplete")
        labels = set()
        frames = []
        for page in doc:
            labels.update(t.strip() for t in page.get_text().splitlines())
            paths = len(page.get_drawings())
            if paths < 1:
                raise RuntimeError("sheet geometry missing")
            frames.append(dict(paths=paths, mm=[round(k * 25.4 / 72, 2) for k in (page.rect.width, page.rect.height)]))
    missing = set(expected) - labels
    if missing:
        raise RuntimeError("sheet component labels missing " + str(sorted(missing)))
    return dict(pages=frames, components=sorted(expected), sha256=sha(path))


def export_sheet(exe, folder, source_file, target, expected, runner=subprocess.run):
    require(not target.exists() and target.resolve().is_relative_to(folder.resolve()), "fresh PDF required")
    ledger = folder / "sheet.log.json"
    require(not ledger.exists(), "fresh PDF ledger required")
    original = sha(source_file)
    details = []
    for number in (1, 2):
        sandbox = folder / ("pdf-" + str(number))
        sandbox.mkdir()
        temp = sandbox / target.name
        env = dict(os.environ, KICAD_CONFIG_HOME=str(sandbox/"config"),
                   KICAD_DOCUMENTS_HOME=str(sandbox/"documents"))
        args = ["sch", "export", "pdf", "-o", temp.relative_to(folder).as_posix(),
                source_file.relative_to(folder).as_posix()]
        proc = runner([exe, *args], cwd=folder, env=env, timeout=120,
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        text = proc.stdout.decode("utf8", "replace").replace(str(folder), ".").replace(str(exe), exe.name)
        details.append(dict(args=args, status=proc.returncode, response=text,
                            bytes=temp.stat().st_size if temp.is_file() else None))
        receipt = dict(status=proc.returncode, source=original, attempts=details)
        dump(ledger, receipt)
        if sha(source_file) != original:
            raise RuntimeError("sheet source changed")
        if proc.returncode == 0:
            receipt["readback"] = pdf_readback(temp, expected)
            with target.open("xb") as out:
                out.write(temp.read_bytes())
            require(sha(target) == receipt["readback"]["sha256"], "PDF delivery changed")
            dump(ledger, receipt)
            return receipt
        if number == 2 or (proc.returncode & 0xFFFFFFFF) != PDF_CRASH:
            raise RuntimeError(f"sheet {proc.returncode} | {text[-600:]}")
    raise RuntimeError("sheet not exported")


def kicad_exports(exe, folder):
    board = NAME + ".kicad_pcb"
    sheet = NAME + ".kicad_sch"
    (folder/"out/gbr").mkdir(parents=True)
    export_sheet(exe, folder, folder/sheet, folder/"out/JF27.pdf", {"J1", "J2"})
    tasks = {
        "netlist": ["sch", "export", "netlist", "--format", "kicadxml", "-o", "out/JF27.xml", sheet],
        "bom": ["sch", "export", "bom", "-o", "out/JF27.csv", sheet],
        "gerbers": ["pcb", "export", "gerbers", "-o", "out/gbr/", "--no-protel-ext", "--use-drill-file-origin",
                    "--layers", "F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts", board],
        "drill": ["pcb", "export", "drill", "-o", "out/gbr/", "--excellon-units", "mm",
                  "--drill-origin", "plot", "--excellon-separate-th", board],
        "testpoints": ["pcb", "export", "ipcd356", "-o", "out/JF27.d356", board],
        "stackup": ["pcb", "export", "ipc2581", "--units", "mm", "-o", "out/stack.ipc2581", board],
        "step": ["pcb", "export", "step", "--board-only", "--drill-origin", "-o", "out/JF27.step", board]
    }
    for key, args in tasks.items():
        invoke(exe, folder, key, args)


def kicad_check(exe, path, case):
    issues = {}
    for label in ("erc", "drc"):
        if label == "drc" and case == "erc":
            break
        spec = ["sch", "erc"] if label == "erc" else ["pcb", "drc", "--schematic-parity", "--all-track-errors"]
        result = label + ".json"
        ext = ".kicad_sch" if label == "erc" else ".kicad_pcb"
        args = [*spec, "--format", "json", "--exit-code-violations", "-o", result, NAME+ext]
        code, _ = invoke(exe, path.parent, label, args, (0, 5))
        report = json.loads((path.parent/result).read_bytes())
        if label == "erc":
            found = [v for sh in report["sheets"] for v in sh["violations"]]
        else:
            found = [v for k in ("violations", "unconnected_items", "schematic_parity") for v in report[k]]
        rows = [{"type": v["type"], "severity": v["severity"], "message": v["description"],
                 "items": [a["description"] for a in v["items"]]} for v in found]
        require(code == (5 if rows else 0), ("KiCad result code", code, rows))
        issues[label] = rows
    if case == "erc":
        rows = issues["erc"]
        require(len(rows) == 2 and all(x["type"] == "pin_not_connected" and "14" in str(x["items"])
                for x in rows) and all(f"J{i}" in str(rows) for i in (1, 2)), issues)
    elif case == "open":
        require(not issues["erc"] and len(issues["drc"]) == 1 and issues["drc"][0]["type"] == "unconnected_items"
                and all(x in str(issues["drc"][0]["items"]) for x in ("J1", "J2", "T14")), issues)
    elif case == "clearance":
        rows = issues["drc"]
        require(not issues["erc"] and len(rows) == 6 and all(x["type"] == "clearance" and "T14" in str(x["items"])
                for x in rows) and all(v in str(rows) for v in ("T13", "T15")), issues)
    else:
        require(not any(issues.values()), issues)
        kicad_exports(exe, path.parent)
    return issues


def run(args):
    out = args.out.resolve()
    li = args.tool == "librepcb"
    if li:
        from libre import generate
    else:
        from kicad import generate
    check = libre_check if li else kicad_check
    out.mkdir(parents=True, exist_ok=True)
    require(not any((out/x).exists() for x in [*CASES, "measurements.json", "rejection.json"]), "new output required")
    data = source()
    dump(out/"contacts.json", data)
    _, version = invoke(args.cli, out, "version", ["--version"] if li else ["version"])
    negative = {}
    sample = {}
    for case in CASES:
        folder = out / case
        project = generate(folder, data, case, args.cli)
        print(case, project.name, flush=True)
        diagnostics = check(args.cli, project, case)
        dump(folder/"findings.json", diagnostics)
        if case in ("reference", "resize", "swap"):
            m = measure(folder, args.tool, data["lands"], case, args.freecad)
            dump(folder/"readback.json", m)
            if case == "swap":
                negative[case] = dict(native=diagnostics, independent=m["mismatches"])
            else:
                sample[case] = m
        else:
            negative[case] = diagnostics
    base, wide = sample["reference"], sample["resize"]
    for k in ("pads", "traces", "holes_mm", "bom", "layers_mm", "nominal_mm"):
        require(base[k] == wide[k], ("board width changed", k))
    change = round(wide["volume_mm3"]-base["volume_mm3"], 6)
    require(wide["size_mm"][1:] == base["size_mm"][1:], "unexpected height or thickness change")
    require(change == round(base["size_mm"][1]*base["size_mm"][2], 6), ("board volume change", change))
    require(source() == data, "source changed while running")
    measured = dict(version=version.splitlines()[0], inputs=data["inputs"], pads=len(base["pads"]),
                    routes=len(base["traces"]), drills=base["holes_mm"], size_mm=base["size_mm"],
                    width_change_mm=wide["size_mm"][0]-base["size_mm"][0], delta_mm3=change,
                    nominal_mm=base["nominal_mm"], layers_mm=base["layers_mm"],
                    reader=base["freecad"], tool=sha(args.cli))
    result = dict(tool=args.tool, measured=measured, negative=negative,
                  scope="JF27 test coupon, synthetic nets and board. No production release.")
    dump(out/"measurements.json", result)
    print(measured, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--tool", required=True, choices=["librepcb", "kicad"])
    cli.add_argument("--cli", required=True, type=Path)
    cli.add_argument("--freecad", required=True, type=Path)
    cli.add_argument("--out", required=True, type=Path)
    args = cli.parse_args()
    if args.out.exists() and any(args.out.iterdir()):
        cli.error("Choose an unused destination")
    try:
        run(args)
    except ValueError as exc:
        dump(args.out/"rejection.json", dict(reason=str(exc)))
        raise
