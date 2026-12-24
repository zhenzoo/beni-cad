import argparse
import ctypes as c
import json
import math
import os
from pathlib import Path
import re
import subprocess

from coupon import dump, require, sha


class Vec(c.Structure):
    _fields_ = [("name", c.c_char_p), ("type", c.c_int), ("flags", c.c_short),
                ("real", c.POINTER(c.c_double)), ("imag", c.c_void_p), ("count", c.c_int)]


class CircuitError(ValueError):
    pass


def alerts(lines):
    return [line.strip() for line in lines if re.search(
        r"\b(warn(ing)?|error|fatal|abort(ed)?|singular|ignored|invalid|failed)\b", line, re.I)]


def inspect_codes(codes, lines):
    errors = alerts(lines)
    if errors or any(codes):
        raise CircuitError(str((codes, errors[:4])))


def validated(data, names):
    require(set(data) == set(names) and data, "wrong vector")
    lengths = {len(v) for v in data.values()}
    require(len(lengths) == 1 and min(lengths) > 0, "incomplete trace")
    require(all(math.isfinite(k) for v in data.values() for k in v), "nonfinite trace")
    if "time" in names:
        clock = data["time"]
        require(len(clock) > 1 and clock[0] >= 0 and
                all(a < b for a, b in zip(clock, clock[1:])), "time out of order")
    else:
        require(lengths == {1}, "expected one DC point")
    return data


def raw(path, names):
    hdr, tail = path.read_text("ascii").split("Variables:\n")
    count = int(re.search(r"No\. Points:\s+([0-9]+)", hdr)[1])
    width = int(re.search(r"No\. Variables:\s+([0-9]+)", hdr)[1])
    require("Flags: real" in hdr and "ngspice-" in hdr, "expect ASCII real ngspice trace")
    definition, body = tail.split("Values:\n")
    var = [v.split() for v in definition.splitlines() if v.strip()]
    require([int(v[0]) for v in var] == list(range(width)), "raw column sequence")
    labels = [v[1].lower() for v in var]
    require(len(set(labels)) == width and set(names) <= set(labels), "raw vector names")
    tokens = body.split()
    require(count > 0 and len(tokens) == (1 + width) * count, "raw record length")
    traces = {k: [] for k in names}
    for i in range(count):
        base = i * (width + 1)
        require(int(tokens[base]) == i, "raw row sequence")
        for k in names:
            traces[k].append(float(tokens[base + 1 + labels.index(k)]))
    return validated(traces, names)


def config(directory):
    directory.mkdir()
    (directory/"spinit").write_text("set num_threads=1\nset filetype=ascii\n", encoding="ascii")
    return dict(SPICE_SCRIPTS=str(directory), SPICE_ASCIIRAWFILE="1",
                HOME=str(directory), USERPROFILE=str(directory))


class Shared:
    def __init__(self, dll):
        with os.add_dll_directory(str(dll.parent)):
            self.lib = lib = c.CDLL(str(dll))
        self.log = []
        self.status = []
        message = c.CFUNCTYPE(c.c_int, c.c_char_p, c.c_int, c.c_void_p)
        stop = c.CFUNCTYPE(c.c_int, c.c_int, c.c_bool, c.c_bool, c.c_int, c.c_void_p)
        self.cb = message(self.capture)
        self.exit = stop(self.exited)
        lib.ngSpice_Init.argtypes = [message, message, stop, c.c_void_p, c.c_void_p, c.c_void_p, c.c_void_p]
        lib.ngSpice_Circ.argtypes = [c.POINTER(c.c_char_p)]
        lib.ngSpice_Command.argtypes = [c.c_char_p]
        lib.ngGet_Vec_Info.argtypes = [c.c_char_p]
        lib.ngGet_Vec_Info.restype = c.POINTER(Vec)
        init = lib.ngSpice_Init(self.cb, self.cb, self.exit, None, None, None, None)
        inspect_codes([init] + self.status, self.log)
        self.version = next(l for l in self.log if "ngspice-" in l)
        self.log.clear()

    def capture(self, data, i, p):
        self.log.append(data.decode("utf8", errors="replace"))
        return 0

    def exited(self, status, immediate, requested, i, p):
        self.status.append(status or -1)
        return 0

    def solve(self, deck, names, folder):
        self.log.clear()
        self.status.clear()
        lines = [k.encode("ascii") for k in deck.splitlines()] + [None]
        codes = [self.lib.ngSpice_Circ((c.c_char_p * len(lines))(*lines))]
        if not any(codes + self.status):
            codes.append(self.lib.ngSpice_Command(b"run"))
        dump(folder/"shared.json", dict(status=codes + self.status, log=self.log))
        try:
            inspect_codes(codes + self.status, self.log)
            data = {}
            for name in names:
                ptr = self.lib.ngGet_Vec_Info(name.encode("ascii"))
                require(bool(ptr), "missing " + name)
                v = ptr.contents
                require(v.count > 0 and v.flags & 1 and bool(v.real), "nonreal " + name)
                data[name] = list(v.real[:v.count])
            return validated(data, names)
        finally:
            if not self.status:
                inspect_codes([self.lib.ngSpice_Command(b"destroy all"),
                               self.lib.ngSpice_Command(b"remcirc")], [])


def cli(exe, folder, names):
    args = [exe, "-n", "-b", "-r", "circuit.raw", "circuit.cir"]
    proc = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=60, cwd=folder,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    lines = proc.stdout.decode("utf8", "replace").splitlines()
    dump(folder/"console.json", dict(status=[proc.returncode], log=lines))
    inspect_codes([proc.returncode], lines)
    return raw(folder/"circuit.raw", names)


class Pair:
    def __init__(self, directory):
        self.root = directory.resolve()
        self.root.mkdir(parents=True, exist_ok=False)
        os.environ.update(config(self.root/"init"))
        base = Path(os.environ["BENI_EDA"]).resolve()
        dll = base/"kicad/bin/ngspice.dll"
        self.exe = base/"ngspice47/Spice64/bin/ngspice_con.exe"
        self.shared = Shared(dll)
        status = subprocess.run([self.exe, "-n", "-v"], capture_output=True, timeout=30,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        require(status.returncode == 0, "ngspice unavailable")
        version = next(s.strip() for s in status.stdout.decode("utf8", "replace").splitlines() if "ngspice-" in s)
        self.setup = dict(kicad=sha(dll), standalone=sha(self.exe), shared=self.shared.version,
                          cli=version, init=sha(self.root/"init/spinit"))
        dump(self.root/"engines.json", self.setup)
        self.attempts = []

    def run(self, label, deck, names, reject=None):
        require(bool(re.fullmatch(r"[0-9a-zA-Z_-]+", label)), "invalid label")
        require(names and len(names) == len(set(names)), "invalid observations")
        folder = self.root/label
        folder.mkdir()
        source = folder/"circuit.cir"
        source.write_bytes((deck.rstrip()+"\n").encode("ascii"))
        deck = source.read_text("ascii")
        result = {}
        defects = {}
        for k, invoke in (("console", lambda: cli(self.exe, folder, names)),
                          ("shared", lambda: self.shared.solve(deck, names, folder))):
            try:
                result[k] = invoke()
            except CircuitError as exc:
                defects[k] = str(exc)
        common = dict(test=label, circuit=sha(source), vectors=names)
        if reject is not None:
            require(len(defects) == 2 and all(reject in v.lower() for v in defects.values()),
                    ("wrong rejection", label, defects))
            stats = {k: json.loads((folder/(k+".json")).read_bytes())["status"] for k in defects}
            self.attempts.append(dict(**common, rejected=defects, status=stats))
            return
        if defects:
            raise CircuitError((label, defects))
        a, b = result["console"], result["shared"]
        require(all(len(a[n]) == len(b[n]) for n in names), ("grid size mismatch", label))
        error = {n: max(abs(x-y) for x, y in zip(a[n], b[n])) for n in names}
        for n in names:
            require(error[n] <= (1e-13 if n == "time" else 1e-8), ("solver difference", label, n, error[n]))
        dump(folder/"vectors.json", result)
        self.attempts.append(dict(**common, points=len(a[names[0]]), differences=error,
                                  vectors_sha=sha(folder/"vectors.json")))
        return b

    def finish(self):
        dump(self.root/"cases.json", self.attempts)


def must_reject(action, reason):
    try:
        action()
    except ValueError as exc:
        if reason not in str(exc):
            raise
        return reason
    raise ValueError("fault not detected: " + reason)


def analytic(trace):
    require("v(out)" in trace and len(trace["time"]) >= 1000, "insufficient RC trace")
    t = trace["time"]
    require(t[0] < 1e-6 and math.isclose(t[-1], .005, abs_tol=1e-13)
            and max(b-a for a, b in zip(t, t[1:])) <= 5.001e-6, "wrong RC interval")
    expected = [3.3 * (1 - math.exp(-s/.001)) for s in t]
    peak = max(abs(x-y) for x, y in zip(trace["v(out)"], expected))
    require(peak <= .00001, "RC value outside analytic bound")
    return expected, peak


def divider(values):
    require(abs(values["v(cc)"][0]-5*5100/61100) <= 1e-9, "divider mismatch")
    return values["v(cc)"][0]


def evaluate(out):
    pair = Pair(out)
    dc = "divider\nV1 src 0 5\nR1 src cc 56000\nR2 cc 0 5100\n.op\n.end"
    rc = "rc\nV1 src 0 3.3\nR1 src out 10k\nC2 out 0 100n ic=0\n.tran 20u 5m 0 5u uic\n.end"
    v0 = divider(pair.run("divider", dc, ["v(cc)"]))
    trace = pair.run("rc", rc, ["time", "v(out)"])
    ref, peak = analytic(trace)
    pair.run("missing-R", dc.replace(" cc 56000", " cc"), ["v(cc)"], "not a valid resistor")
    wrong = pair.run("wrong-R", dc.replace(" 5100", " 510"), ["v(cc)"])
    swapped = pair.run("wrong-C", rc.replace("100n", "10n"), ["time", "v(out)"])
    v1 = divider(pair.run("restored", dc, ["v(cc)"]))
    require(v1 == v0, "prior job contamination")
    checks = [
        must_reject(lambda: divider(wrong), "divider mismatch"),
        must_reject(lambda: analytic(swapped), "RC value outside analytic bound"),
        must_reject(lambda: validated({"time": [0, 1, 1]}, ["time"]), "time out of order"),
        must_reject(lambda: validated({"v(cc)": [float("nan")]}, ["v(cc)"]), "nonfinite"),
        must_reject(lambda: raw(pair.root/"rc/circuit.raw", ["v(missing)"]), "raw vector names")
    ]
    raw_rc = (pair.root/"rc/circuit.raw").read_bytes()
    short = pair.root/"truncated.raw"
    short.write_bytes(raw_rc[:len(raw_rc)//2])
    checks.append(must_reject(lambda: raw(short, ["time"]), "raw record length"))
    pair.finish()
    report = dict(v=v0, wrong=wrong["v(cc)"][0], peak=peak, analytic=ref,
                  trace=trace, setup=pair.setup, trials=pair.attempts, checks=checks)
    dump(pair.root/"readback.json", report)
    print(pair.setup["shared"], pair.setup["cli"])
    print("divider V", v0, wrong["v(cc)"][0], "RC points", len(ref), "peak V", peak)
    print("ignored resistor", pair.attempts[2]["status"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    evaluate(parser.parse_args().out)
