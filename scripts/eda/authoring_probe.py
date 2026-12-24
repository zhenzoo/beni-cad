import argparse
from collections import Counter
from importlib.metadata import version
import os
from pathlib import Path
import shutil
import subprocess
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from coupon import dump, require, sha, write
from editor_probe import SOURCE, measure, read


FIXTURE = Path(__file__).with_name("authoring")
POWER = "541c49bdad55134b5f6379e80c6d18f165c1d9e98ca7df36ad6ec2a316a6d11b"
REFS = {"R1","R2","R3","C1","TP1","TP2","TP3","TP4"}


def reference():
    xml = ET.parse(SOURCE / "wiring.xml")
    result = {}
    for n in xml.findall(".//nets/net"):
        points = sorted(p.attrib["ref"]+"."+p.attrib["pin"] for p in n.findall("node") if p.attrib["ref"] in REFS)
        if points:
            result[n.attrib["name"].lstrip("/")] = points
    require(set(result) == {"GND","CC1","CC2","VBUS"} and sum(map(len,result.values())) == 12, "source boundary")
    require(xml.findtext(".//components/comp[@ref='R3']/value") == "1k", "source value")
    return result


def topology(nets, cut):
    clean = {name.lstrip("/"): pins for name, pins in nets.items() if not name.startswith("unconnected-")}
    require(len(clean) == sum(not n.startswith("unconnected-") for n in nets), "alias collision")
    target = reference()
    if cut:
        target["CC2"].remove("R2.1")
    require(clean == target, "endpoint mismatch: "+str(clean))
    return clean


def board_readback(path, cut):
    import sexpdata
    def entries(tree, key):
        return [item for item in tree if isinstance(item,list) and item and str(item[0]) == key]
    data = sexpdata.loads(path.read_text("utf-8"))
    nets, places, widths = {}, {}, Counter()
    for fp in entries(data,"footprint"):
        ref, = [item[2] for item in entries(fp, "property") if item[1] == "Reference"]
        require(ref not in places, "duplicate footprint")
        places[ref] = entries(fp, "at")[0][1:]
        for pad in entries(fp, "pad"):
            for net in entries(pad, "net"):
                if len(net) >= 3 and net[2]:
                    nets.setdefault(net[2], []).append(f"{ref}.{pad[1]}")
    for s in entries(data, "segment"):
        widths[str(entries(s, "width")[0][1])] += 1
    require(set(places) == REFS and widths and entries(data, "gr_line")+entries(data,"gr_rect")+entries(data,"gr_poly"), "board coverage")
    return {"nets": topology({n:sorted(ps) for n,ps in nets.items()},cut), "places": places, "widths_mm": dict(widths)}


def run(command, cwd, env, log):
    proc = subprocess.run(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    (cwd / log).write_bytes(proc.stdout)
    require(proc.returncode == 0, f"exit {proc.returncode}, see {cwd / log}")


def make_ts(args, d, mode):
    source = (FIXTURE / "sense.tsx").read_text("utf-8")
    for old, new in {
        'resistance="1000"': 'resistance="2000"' if mode == "value" else None,
        'pin1:"net.CC2",pin2:': 'pin2:' if mode == "open" else None,
        ' minTraceWidth="0.22mm" pcbStyle={{silkscreenFontSize:1.1}}': '' if mode == "default" else None
    }.items():
        require(source.count(old) == 1, "fixture drift: "+old)
        if new is not None:
            source = source.replace(old,new)
    write(d / "pilot.tsx", source)
    cli = args.ts_root / "node_modules/tscircuit/cli.mjs"
    env = dict(os.environ, CI="true", DO_NOT_TRACK="1", DISABLE_TELEMETRY="1", BUN_NO_TELEMETRY="1",
               TS_CIRCUIT_NO_ANALYTICS="1", npm_config_offline="true")
    for kind, ext in (("kicad_sch","kicad_sch"),("kicad_pcb","kicad_pcb"),("gerbers","zip")):
        run([args.bun, "--preload", FIXTURE/"local.mjs", cli, "export", "pilot.tsx", "-f", kind, "-o", "pilot."+ext],
            d, env, kind+".log")
    with ZipFile(d/"pilot.zip") as z:
        names = sorted(z.namelist())
        require(z.testzip() is None and all(name in names and z.getinfo(name).file_size > 0 for name in
                ("F_Cu.gbr","B_Cu.gbr","Edge_Cuts.gbr","bom.csv","pick_and_place.csv")), "incomplete gerber export")
    result = measure(args.cli, d, "pilot")
    result.update(board=board_readback(d/"pilot.kicad_pcb", mode=="open"), outputs=names)
    return result


def make_cs(args, d, mode):
    lib = d / "symbols"
    lib.mkdir()
    require(sha(args.power) == POWER, "expected KiCad power.kicad_sym 9.0.5")
    shutil.copyfile(args.power, lib/"power.kicad_sym")
    shutil.copyfile(SOURCE/"BeniPrototype.kicad_sym", lib/"BeniPrototype.kicad_sym")
    env = dict(os.environ, KICAD_SYMBOL_DIR=str(lib), KICAD9_SYMBOL_DIR=str(lib), KICAD10_SYMBOL_DIR=str(lib),
               KICAD_FOOTPRINT_DIR=str(SOURCE), KICAD10_FOOTPRINT_DIR=str(SOURCE), KICAD_BIN_DIR=str(args.cli.parent),
               KICAD_CONFIG_HOME=str(d/"cs-config"), CIRCUIT_SYNTH_TELEMETRY="0", CS_DISABLE_TELEMETRY="true")
    run([sys.executable, "-X","utf8",FIXTURE/"sense.py",mode],d,env,"build.log")
    return measure(args.cli, d/"SensePilot", "SensePilot")


def make_skidl(d, mode):
    import sexpdata
    from head_check import field, group, one
    name = "skidl_sense.py"
    shutil.copyfile(FIXTURE/name, d/name)
    shutil.copyfile(SOURCE/"fp-lib-table", d/"fp-lib-table")
    env = dict(os.environ, PYTHONUTF8="1")
    for number in ("","6","7","8","9","10"):
        for what in ("SYMBOL","FOOTPRINT"):
            env[f"KICAD{number}_{what}_DIR"] = str(SOURCE)
    run([sys.executable,"-X","utf8",name,mode],d,env,"build.log")
    tree = sexpdata.loads((d/"pilot.net").read_text("utf-8"))
    comps = group(one(tree,"components"),"comp")
    values = {field(c,"ref"):field(c,"value") for c in comps}
    nets = group(one(tree,"nets"),"net")
    ends = {field(n,"name"):sorted(field(p,"ref")+"."+field(p,"pin") for p in group(n,"node")) for n in nets}
    require(len(nets)==len(ends) and len(comps)==len(values),"duplicate SKiDL labels")
    erc = (d/"skidl_sense.erc").read_text("utf-8")
    warnings = sorted(s for s in erc.splitlines() if s.startswith("ERC WARNING:"))
    require("ERC ERROR:" not in erc and "running ERC" in erc,"SKiDL ERC missing or failed")
    if mode=="open":
        require(len(warnings)==2 and any("CC2" in w and "TP2" in w for w in warnings)
                and any("Unconnected pin" in w and "/R2" in w for w in warnings),"SKiDL missed R2 cut")
    else:
        require(not warnings,"unexpected SKiDL finding")
    try:
        ET.parse(d/"pilot.xml")
        xml = "parsed"
    except ET.ParseError as exc:
        xml = str(exc)
    return dict(nets=ends,values=values,erc=warnings,xml_readback=xml)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", choices=("ts","cs","skidl"),required=True)
    ap.add_argument("--cli", default=os.environ.get("KICAD_CLI","kicad-cli"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--ts-root", type=Path)
    ap.add_argument("--bun", type=Path)
    ap.add_argument("--power", type=Path)
    args = ap.parse_args()
    path = shutil.which(args.cli)
    require(path, "need kicad-cli")
    args.cli = Path(path).resolve()
    out = args.out.resolve()
    require(not out.is_relative_to(SOURCE.resolve()), "write outside production input")
    out.mkdir(parents=True, exist_ok=False)
    ts = args.engine == "ts"
    if ts:
        require(args.ts_root and args.bun,"--ts-root and --bun required")
        args.ts_root, args.bun = args.ts_root.resolve(), args.bun.resolve()
        release = read(args.ts_root/"node_modules/tscircuit/package.json")["version"]
    elif args.engine=="skidl":
        release = version("skidl")
    else:
        require(args.power, "--power required")
        release = version("circuit-synth")
    checks = {}
    for mode in (["default"] if ts else [])+["normal","value","open","replay"]:
        d = out / mode
        d.mkdir()
        if args.engine=="skidl":
            check = make_skidl(d,mode)
        else:
            check = make_ts(args,d,mode) if ts else make_cs(args,d,mode)
        check["endpoints"] = topology(check["nets"], mode=="open")
        v = check["values"]
        require(set(v)==REFS and v["R3"] in ({"2kΩ","2000"} if mode=="value" else {"1kΩ","1000"}), "value target")
        require(all(v[r] in {"5k1","5.1kΩ"} for r in ("R1","R2")) and v["C1"] in {"2.2uF","2u2"}, "passive values")
        if ts:
            require(check["board"]["nets"] == check["endpoints"], "board endpoint mismatch")
        checks[mode] = check
        print(mode, check["erc"], check.get("drc"), flush=True)
    require(checks["normal"] == checks["replay"], "semantic replay drift")
    if ts:
        require(checks["default"]["drc"].get("error.track_width") and not checks["normal"]["drc"].get("error.track_width"), "width control")
        require(checks["normal"]["board"] == checks["value"]["board"], "placement drift")
        require(checks["open"]["erc"].get("error.pin_not_connected"), "missed cut")
    dump(out / "comparison.json", {"engine":args.engine,"version":release,"reference":reference(),"results":checks,
         "process_exits":{f.relative_to(out).as_posix():read(f) for f in out.rglob("*.exit.json")}})


if __name__ == "__main__":
    main()
