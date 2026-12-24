import argparse
from collections import Counter
from contextlib import contextmanager
from importlib.metadata import version
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from uuid import uuid4
from xml.etree import ElementTree as ET

from coupon import ROOT, dump, require, sha, write


SOURCE = ROOT / "deliveries/prototype/interfaces/SenseC"
SCH = "SenseC.kicad_sch"
PCB = "SenseC.kicad_pcb"
FILES = (SCH, PCB, "SenseC.kicad_pro", "sym-lib-table", "fp-lib-table", "BeniPrototype.kicad_sym")
LIB = "BeniPrototype.pretty"


def read(path):
    return json.loads(path.read_text("utf-8"))


def clone(out, sheet=None, board=None):
    out.mkdir()
    for file in FILES:
        base = sheet if file == SCH and sheet else board if file == PCB and board else SOURCE
        shutil.copyfile(base / file, out / file)
    shutil.copytree(SOURCE / LIB, out / LIB)


def measure(cli, directory, name="SenseC", required_ref="R3", refill=False, all_tracks=False):
    isolated_config(directory / "config", server=False)

    def run(*args):
        report_name = args[args.index("-o")+1]
        for attempt in range(2):
            work = directory
            if attempt:
                work = directory / (report_name+"-repeat")
                work.mkdir()
                for file in directory.iterdir():
                    if file.suffix in {".kicad_sch", ".kicad_pcb", ".kicad_pro", ".kicad_dru", ".kicad_sym"} or file.name in {"sym-lib-table", "fp-lib-table"}:
                        shutil.copyfile(file, work / file.name)
                        require(sha(file) == sha(work/file.name), "repeat input drift")
                    elif file.suffix == ".pretty" and file.is_dir():
                        shutil.copytree(file, work/file.name)
                isolated_config(work / "config", server=False)
            env = dict(os.environ, KICAD_CONFIG_HOME=str(work / "config"), KICAD_DOCUMENTS_HOME=str(work / "documents"))
            result = subprocess.run([cli, *args], cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if result.returncode == 0:
                require((work / report_name).stat().st_size > 0, report_name)
                if attempt:
                    shutil.copyfile(work / report_name, directory / report_name)
                return
            message = result.stdout.decode("utf-8", "replace")[-400:]
            dump(work / (report_name+".exit.json"), {"args": args, "exit": result.returncode})
            if attempt or result.returncode not in (0xC0000409, 0xC0000005) or os.name != "nt":
                raise RuntimeError(f"{work.name} {args[:3]} exited {result.returncode}. {message}")
    run("sch", "erc", "--format", "json", "-o", "erc.json", name+".kicad_sch")
    run("sch", "export", "netlist", "--format", "kicadxml", "-o", "readback.xml", name+".kicad_sch")
    wire = ET.parse(directory / "readback.xml")
    comps = wire.findall(".//components/comp")
    values = {c.attrib["ref"]: c.findtext("value") for c in comps}
    require(len(values) == len(comps) and required_ref in values, "missing or duplicate designators")
    terminals = {}
    for n in wire.findall(".//nets/net"):
        net = n.attrib["name"]
        require(net not in terminals, "duplicate net "+net)
        terminals[net] = sorted(i.attrib["ref"]+"."+i.attrib["pin"] for i in n.findall("node"))
    erc = read(directory / "erc.json")
    diag = [v for s in erc["sheets"] for v in s["violations"]]
    require(erc["sheets"] and terminals, "empty schematic readback")
    info = {"values": values, "nets": terminals, "erc": reasons(diag)}
    if (directory / (name+".kicad_pcb")).exists():
        extra = (("--refill-zones",) if refill else ()) + (("--all-track-errors",) if all_tracks else ())
        run("pcb", "drc", "--schematic-parity", *extra, "--format", "json", "-o", "drc.json", name+".kicad_pcb")
        board = read(directory / "drc.json")
        info.update(drc=reasons(board["violations"]), unconnected=len(board["unconnected_items"]),
                    parity=reasons(board["schematic_parity"]))
    return info


def reasons(data):
    return dict(Counter(row["severity"]+"."+row["type"] for row in data))


def clean(status):
    return not any(status[key] for key in ("erc", "drc", "unconnected", "parity"))


def sheet_test(cli, out):
    import kicad_sch_api as api
    results = {}
    for branch in ("native", "read_write", "change", "disconnect", "restore"):
        folder = out / branch
        clone(folder, sheet=out / "change" if branch == "restore" else None)
        if branch != "native":
            doc = api.load_schematic(folder / SCH)
            r3 = doc.components.get("R3")
            if branch == "change":
                require(r3.value == "1k", "source R3 value")
                r3.value = "2k"
            if branch == "restore":
                require(r3.value == "2k", "value edit did not persist")
                r3.value = "1k"
            if branch == "disconnect":
                wires = [w for w in doc.wires if {tuple(round(v, 4) for v in (p.x, p.y)) for p in (w.start, w.end)}
                         == {(167.64, 83.82), (241.30, 83.82)}]
                require(len(wires) == 1 and doc.wires.remove(wires[0].uuid), "missing R2 to TP2 wire")
            doc.save(folder / SCH)
        results[branch] = measure(cli, folder)
    base = results["native"]
    require(clean(base) and base["nets"]["/CC2"] == ["D2.1", "J1.B5", "R2.1", "TP2.1"], "native reference")
    require(results["read_write"] == base == results["restore"], "sheet round trip changed the design")
    changed = results["change"]
    require(changed["values"] == dict(base["values"], R3="2k") and changed["nets"] == base["nets"], "value control")
    require(sum(changed["parity"].values()) == 1 and "R3" in json.dumps(read(out / "change/drc.json")["schematic_parity"]),
            "R3 disagreement not localized")
    opened = results["disconnect"]
    require(opened["nets"]["/CC2"] == ["D2.1", "J1.B5", "R2.1"] and opened["values"] == base["values"],
            "disconnect missed TP2")
    require(opened["erc"].get("error.pin_not_connected") == 1 and "TP2" in json.dumps(read(out / "disconnect/erc.json")["sheets"])
            and sum(opened["parity"].values()) == 1, "open test did not identify TP2")
    return results


def isolated_config(path, server=True):
    folder = path / "10.0"
    dump(folder / "kicad_common.json", {"meta": {"version": 6}, "api": {"enable_server": server},
         "graphics": {"canvas_type": 2}, "do_not_show_again": {"data_collection_prompt": True, "update_check_prompt": True}})
    dump(folder / "pcbnew.json", {"meta": {"version": 5}, "system": {"first_run_shown": True}})
    dump(folder / "kicad.json", {"meta": {"version": 0}})
    for name in ("fp", "sym", "design-block"):
        write(folder / (name+"-lib-table"), "("+name.replace("-", "_")+"_lib_table (version 7))")


@contextmanager
def owned_editor(exe, pcb, prefs):
    import ctypes
    from ctypes import wintypes
    import kipy
    import win32event
    import win32gui
    import win32process

    user = ctypes.WinDLL("user32", use_last_error=True)
    desktop = "BeniProbe"+uuid4().hex
    user.CreateDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p, wintypes.DWORD,
                                    wintypes.DWORD, ctypes.c_void_p]
    user.CreateDesktopW.restype = wintypes.HANDLE
    user.CloseDesktop.argtypes = [wintypes.HANDLE]
    handle = user.CreateDesktopW(desktop, None, None, 0, 0x1ff, None)
    require(handle, "could not isolate PCB editor")
    process = None
    try:
        with tempfile.TemporaryDirectory(prefix="bipc-") as temp:
            sock = Path(temp) / "kicad/api.sock"
            require(len(str(sock).encode()) < 104, "socket path too long")
            sock.parent.mkdir()
            info = win32process.STARTUPINFO()
            info.lpDesktop = "WinSta0" + chr(92) + desktop
            env = dict(os.environ, KICAD_CONFIG_HOME=str(prefs), TEMP=temp, TMP=temp,
                       KICAD_DISABLE_CHECK_FOR_UPDATES="1", KICAD_DISABLE_DATA_COLLECTION="1")
            env["KICAD_DOCUMENTS_HOME"] = str(prefs / "documents")
            for key in ("KICAD_API_SOCKET", "KICAD_API_TOKEN"):
                env.pop(key, None)
            command = subprocess.list2cmdline([str(exe), str(pcb)])
            process, thread, pid, _ = win32process.CreateProcess(str(exe), command, None, None, False,
                                                                 0x08000000, env, str(pcb.parent), info)
            thread.Close()
            try:
                timeout = time.monotonic()+45
                last = ""
                while time.monotonic() < timeout:
                    require(win32event.WaitForSingleObject(process, 0) != 0, "probe editor exited")
                    try:
                        session = kipy.KiCad(socket_path="ipc://"+str(sock), client_name="Beni", timeout_ms=2600)
                        board = session.get_board()
                    except (kipy.errors.ApiError, kipy.errors.ConnectionError, OSError, TimeoutError) as err:
                        last = str(err)
                        time.sleep(.25)
                        continue
                    require(Path(board.document.project.path).resolve() == pcb.parent.resolve()
                            and board.name == pcb.name, "unexpected editor project")
                    yield board
                    break
                else:
                    raise TimeoutError("PCB editor not ready: "+last)
            finally:
                callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
                def close_owned(window, data):
                    if win32process.GetWindowThreadProcessId(window)[1] == pid and win32gui.IsWindowVisible(window):
                        if win32gui.GetWindowText(window).endswith("PCB Editor") or win32gui.GetClassName(window) == "wxWindowNR":
                            win32gui.PostMessage(window, 16, 0, 0)
                    return True
                user.EnumDesktopWindows.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.LPARAM]
                user.EnumDesktopWindows(handle, callback(close_owned), 0)
                if win32event.WaitForSingleObject(process, 8000) != 0:
                    win32process.TerminateProcess(process, 1)
                    win32event.WaitForSingleObject(process, 3000)
                    raise RuntimeError("temporary editor did not close normally")
                code = win32process.GetExitCodeProcess(process)
                require(code == 0, f"PCB Editor exit {code}")
    finally:
        if process is not None:
            process.Close()
        user.CloseDesktop(handle)


def live_test(cli, out, sheet):
    require(os.name == "nt", "live probe needs Windows and KiCad 10")
    ipc = out / "editor"
    clone(ipc, sheet=out / "change")
    prefs = out / "profile"
    isolated_config(prefs)
    results = {}
    with owned_editor(cli.with_name("pcbnew.exe"), ipc / PCB, prefs) as board:
        def item(name):
            component, = [c for c in board.get_footprints() if c.reference_field.text.value == name]
            return component

        def geometry():
            objects = [sorted((str(x.id), str(x)) for x in seq)
                       for seq in (board.get_tracks(), board.get_pads(), board.get_vias())]
            return objects + [sorted((str(x.id), str(x.position), str(x.orientation), x.reference_field.text.value)
                                     for x in board.get_footprints())]

        def set_r3(name, resistance, position):
            r = item("R3")
            tx = board.begin_commit()
            try:
                r.value_field.text.value = resistance
                r.position = position
                require(len(board.update_items(r)) == 1, "R3 update")
            except Exception:
                board.drop_commit(tx)
                raise
            board.push_commit(tx, message="R3 "+name)
            board.save()
            current = item("R3")
            require(current.value_field.text.value == resistance and str(current.position) == str(position), "editor readback")
            clone(out / name, sheet=out / ("restore" if name == "restored" else "change"), board=ipc)
            results[name] = measure(cli, out / name)

        normal = geometry()
        require(all(normal), "geometry reference incomplete")
        origin = item("R3").position
        require(item("R3").value_field.text.value == sheet["native"]["values"]["R3"], "unexpected board revision")
        set_r3("matched", "2k", origin)
        require(clean(results["matched"]) and normal == geometry(), "value change affected layout")
        try:
            set_r3("overlap", "2k", item("C1").position)
            overlap = results["overlap"]
            require(normal != geometry() and overlap["drc"].get("error.courtyards_overlap")
                    and not overlap["parity"], "component collision not detected")
            fault = read(out / "overlap/drc.json")["violations"]
            require(any(row["type"] == "courtyards_overlap" and all(r in str(row["items"]) for r in ("R3", "C1"))
                        for row in fault), "overlap not localized")
        finally:
            set_r3("back", "2k", origin)
        require(results["back"] == results["matched"] and normal == geometry(), "layout not restored")
        set_r3("restored", "1k", origin)
        require(normal == geometry(), "editor did not restore geometry")
        results["read_counts"] = dict(zip(("tracks", "pads", "vias", "footprints"), map(len, normal)))
    shutil.copyfile(out / "restore" / SCH, ipc / SCH)
    reopened = out / "reopen"
    clone(reopened, sheet=ipc, board=ipc)
    shutil.copyfile(ipc / "SenseC.kicad_pro", reopened / "SenseC.kicad_pro")
    require(all(sha(reopened / f) == sha(ipc / f) for f in FILES), "clean reopen drift")
    results["reopened"] = measure(cli, reopened)
    require(results["reopened"] == results["restored"] == sheet["native"], "disk restore failed")
    return results


def inputs():
    return {p.relative_to(SOURCE).as_posix(): sha(p) for p in sorted([SOURCE / file for file in FILES]+list((SOURCE / LIB).glob("*.kicad_mod")))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--cli", default=os.environ.get("KICAD_CLI", "kicad-cli"))
    args = ap.parse_args()
    out = args.out.resolve()
    require(not out.is_relative_to(SOURCE.resolve()), "do not write into SenseC")
    out.mkdir(parents=True, exist_ok=False)
    executable = shutil.which(str(args.cli))
    require(executable, "set KICAD_CLI")
    cli = Path(executable).resolve()
    build = subprocess.check_output([cli, "version"], text=True).strip()
    require(build.startswith("10."), "validated with KiCad 10 only")
    snapshot = inputs()
    os.environ["KICAD_CONFIG_HOME"] = str(out / "cli-config")
    os.environ["KICAD_DISABLE_DATA_COLLECTION"] = "1"
    os.environ["KICAD_DISABLE_CHECK_FOR_UPDATES"] = "1"
    report = {"kicad": build, "kicad-sch-api": version("kicad-sch-api"), "source": snapshot}
    report["sheet"] = sheet_test(cli, out)
    if args.live:
        report["kicad-python"] = version("kicad-python")
        report["editor"] = live_test(cli, out, report["sheet"])
    report["process_exits"] = {f.relative_to(out).as_posix(): read(f) for f in out.rglob("*.exit.json")}
    require(inputs() == snapshot, "source changed during test")
    dump(out / "editor-probe.json", report)
    print(build, "sheet", list(report["sheet"]), "editor", list(report.get("editor", {})), "repeated commands", len(report["process_exits"]))


if __name__ == "__main__":
    main()
