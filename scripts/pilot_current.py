from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/eda"))
from x5_balance import ALPHA, CHOICES, GROUNDS, LIMIT_A, POWER, SENSE, TEMPERATURES, WIDTH, negative, positive, solve

BASE = ROOT / "deliveries/prototype"
UNIT = BASE / "compute/platform"
SHEET = BASE / "x5-contacts.csv"
META = ["样件编号", "电路版", "加工版", "批次", "仪表与夹具", "补偿及不确定度依据", "温度 ℃"]
PINS = ["模组脚号", "载板焊盘", "网络", "补偿后接触电阻 mΩ", "绝对误差上界 mΩ"]
AMPS = 3.
HIGH = .090


def check(test, cause):
    if not test:
        raise ValueError(cause)


def fixture():
    data = [META, [""] * len(META), PINS]
    for n in POWER + GROUNDS:
        pad = f"J{1 + (n-1)//100}.{1 + (n-1)%100}"
        data.append([str(n), pad, f"P{n}" if n in POWER else "GND", "", ""])
    return data


def encode(rows):
    out = io.StringIO(newline="")
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue().encode("utf-8-sig")


def copper():
    raw = UNIT / "verification/copper.json"
    source = json.loads((UNIT / "manifest.json").read_bytes())["files"]
    for p in (raw, UNIT / "X5Bench/X5Bench.kicad_pcb", UNIT / "X5Bench/X5Bench.kicad_sch"):
        check(hashlib.sha256(p.read_bytes()).hexdigest() == source[p.relative_to(UNIT).as_posix()], "stale X5Bench inputs")
    d = json.loads(raw.read_bytes())
    check(tuple(d["md"]) == POWER and tuple(d["gnd"]) == GROUNDS and d["TCR"] == ALPHA, "terminal order")
    return d


def response(matrix):
    check(np.isfinite(matrix).all() and np.max(abs(matrix-matrix.T)) < 1.e-10, "asymmetric matrix")
    check(np.linalg.eigvalsh(matrix).min() > 1.e-6 and np.linalg.cond(matrix) < 1.e5, "singular return model")
    inv = np.linalg.inv(matrix)
    w = inv.sum(axis=1)
    check(w.min() > 1.e-8, "nonpositive injection")
    fixed = inv - np.outer(w, w) / w.sum()
    check(np.diag(fixed).min() > 1.e-8 and fixed[~np.eye(len(w), dtype=bool)].max() < -1.e-9,
          "unproven current monotonicity")
    return AMPS*w/w.sum(), np.diag(fixed)


def extremal(matrix, low, high):
    check(matrix.shape == (len(low), len(low)) and high.shape == low.shape and np.min(high-low) >= 0, "bounds")
    response(matrix + np.diag(low))
    base, conductance = response(matrix + np.diag(high))
    denominator = 1. - (high-low)*conductance
    check(denominator.min() > 1.e-6, "singular change")
    prediction = base/denominator
    vertices = np.tile(high, (len(high), 1))
    np.fill_diagonal(vertices, low)
    values, _ = solve(matrix, vertices, AMPS)
    check(np.max(abs(np.diag(values)-prediction)) < 1.e-10 and np.max(values-prediction[None, :]) < 1.e-10,
          "branch current comparison")
    return prediction


def crossing(d, mesh, temp, factor):
    branch = d[mesh]
    z = np.array(branch["negative"])*(1+ALPHA*(temp-20))*factor
    h = np.full(len(GROUNDS), HIGH)
    response(z)
    currents, sensitivity = response(z+np.diag(h))
    roots = HIGH + (currents/LIMIT_A-1.)/sensitivity
    idx = int(roots.argmax())
    r = float(roots[idx])
    check(0 < r < HIGH and GROUNDS[idx] == 260, "dominant ground changed")
    around = [negative(branch, temp, (r+offset, HIGH), AMPS, factor) for offset in (-.000001, 0., .000001)]
    check(around[0]["peak_A"] > LIMIT_A > around[2]["peak_A"] and
          abs(around[1]["peak_A"]-LIMIT_A) < 1.e-10 and around[1]["low_pin"] == GROUNDS[idx], "threshold witness")
    return dict(mesh=mesh, temp_C=temp, metal=factor, pin=GROUNDS[idx], crossing_mohm=round(r*1000, 6))


def sweep(d):
    a = [crossing(d, g, t, f) for g in ("fine","coarse") for t in TEMPERATURES for f in (.8,1.,1.25)]
    nominal = [r for r in a if r["temp_C"] == 20 and r["metal"] == 1.]
    check(len(nominal) == 2 and abs(nominal[0]["crossing_mohm"] - nominal[1]["crossing_mohm"]) < .02, "mesh crossing")
    for temp in TEMPERATURES:
        fine = d["fine"]
        ground = np.asarray(fine["negative"])*(1+ALPHA*(temp-20))
        prediction = extremal(ground, np.full(len(GROUNDS), .010), np.full(len(GROUNDS), HIGH))
        ref = negative(fine, temp, (.010, HIGH))["max_each_A"]
        check(np.max(abs(prediction-ref)) < 1.e-10, "return path envelope")
        feed = input_bounds(fine, temp, np.zeros(len(POWER)), np.full(len(POWER), HIGH))
        brute = positive(fine, SENSE, temp, WIDTH, (0., HIGH))["max_each_A"]
        check(np.max(abs(feed-brute)) < 1.e-10, "feed corner disagreement")
    return dict(pin=nominal[0]["pin"], high_mohm=HIGH*1000, limit_ma=LIMIT_A*1000,
                fine=nominal[0]["crossing_mohm"], coarse=nominal[1]["crossing_mohm"],
                smallest=min(a, key=lambda x:x["crossing_mohm"]), largest=max(a, key=lambda x:x["crossing_mohm"]),
                conditions=len(a), ground=len(GROUNDS), supply=len(POWER), measured=False)


def input_bounds(data, temp, low, high):
    r, tol, tcr, _ = CHOICES[SENSE]
    t = 1+ALPHA*(temp-20)
    dt = max(abs(temp-20), abs(temp-25))
    branch = (np.array(data["feed_ohm"])+np.array(data["traces_ohm"]))*t
    floor = low + r*(1-tol)*(1-tcr*dt) + branch*(1/(1+WIDTH)-1)
    ceil = high + r*(1+tol)*(1+tcr*dt) + branch*(1/(1-WIDTH)-1)
    return extremal(np.array(data["positive"])*t, floor, ceil)


def contact_report(data, identity=None, model=None):
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True))
    blank = fixture()
    check(len(rows) == len(blank) and rows[0] == META and rows[2] == PINS and len(rows[1]) == len(META),
          "X5 contact layout")
    meta = [f.strip() for f in rows[1]]
    check(all(k not in ("", "待测", "未知", "-") for k in meta) and
          (identity is None or tuple(meta[:4]) == identity), "X5 sample identity")
    temp = float(meta[-1])
    check(min(TEMPERATURES) <= temp <= max(TEMPERATURES), "X5 temperature outside model")
    bounds = []
    for row, expected in zip(rows[3:], blank[3:], strict=True):
        pin = expected[0]
        check(len(row) == 5 and row[:3] == expected[:3], "X5 pad or order " + pin)
        try:
            reading, uncertainty = map(float, row[3:])
        except ValueError as exc:
            raise ValueError("X5 missing contact " + pin) from exc
        check(np.isfinite((reading, uncertainty)).all() and 0 < uncertainty and
              0 <= reading-uncertainty and reading+uncertainty <= HIGH*1000 and
              reading-uncertainty < reading+uncertainty, "X5 contact bounds " + pin)
        bounds.append((reading-uncertainty, reading+uncertainty))
    d = copper() if model is None else model
    low, high = np.asarray(bounds).T*.001
    n = len(POWER)
    results = []
    for mesh in ("fine", "coarse"):
        info = d[mesh]
        feed = input_bounds(info, temp, low[:n], high[:n])
        results.append(("power", mesh, 1., POWER, feed))
        for factor in (.8, 1., 1.25):
            z = np.array(info["negative"])*(1+ALPHA*(temp-20))*factor
            ground = extremal(z, low[n:], high[n:])
            results.append(("ground", mesh, factor, GROUNDS, ground))
    peaks = {}
    for key, mesh, factor, pins, current in results:
        for pin, amps in zip(pins, current, strict=True):
            if pin not in peaks or amps*1000 > peaks[pin]["upper_mA"]:
                peaks[pin] = dict(pin=pin, net=key, mesh=mesh, metal=factor, upper_mA=float(amps*1000))
    blocked = [p for p in peaks if peaks[p]["upper_mA"] >= LIMIT_A*1000-1.e-7]
    maximum = {kind:max((k for k in peaks.values() if k["net"] == kind), key=lambda x:x["upper_mA"])
               for kind in ("power","ground")}
    return dict(peaks=maximum, blocked=blocked, entries=len(peaks), temp_C=temp, amps=AMPS, limit_mA=LIMIT_A*1000,
                envelope=list(peaks.values()), release=False, evidence_sha256=hashlib.sha256(data).hexdigest())


def test():
    d = copper()
    model = sweep(d)
    trial = fixture()
    trial[1] = ["sim", "A", "B", "01", "sim fixture", "synthetic", "20"]
    batch = tuple(trial[1][:4])
    for row in trial[3:]:
        row[3:] = ["45", "1"]
    case = contact_report(encode(trial), batch, d)
    check(not case["blocked"] and case["entries"] == 82 and case["release"] is False, "balanced contact control")
    for i, j, wrong, tag in ((1, 3, "02", "X5 sample identity"), (1, 6, "86", "X5 temperature outside model"),
                            (-1, 1, "J3.59", "X5 pad or order 260"), (3, 3, "", "X5 missing contact 77"),
                            (3, 4, "0", "X5 contact bounds 77"), (-1, 3, "NaN", "X5 contact bounds 260"),
                            (-1, 3, "90", "X5 contact bounds 260")):
        initial = trial[i][j]
        check(initial != wrong, "unchanged contact test")
        trial[i][j] = wrong
        try:
            contact_report(encode(trial), batch, d)
        except ValueError as exc:
            if exc.args != (tag,):
                raise
        else:
            raise ValueError("contact control missed " + tag)
        trial[i][j] = initial
    for row in trial[3+len(POWER):]:
        row[3:] = ["89", "1"]
    trial[-1][3:] = ["11", "0.1"]
    narrow = contact_report(encode(trial), batch, d)
    check(not narrow["blocked"], "narrow uncertainty control")
    trial[-1][4] = "1"
    larger = contact_report(encode(trial), batch, d)
    check(larger["blocked"] == [260] and larger["peaks"]["ground"]["upper_mA"] > LIMIT_A*1000,
          "contact uncertainty missed")
    model["uncertainty"] = [dict(radius_mohm=radius, pin=q["peaks"]["ground"]["pin"],
                                  peak_ma=round(q["peaks"]["ground"]["upper_mA"], 6),
                                  blocked=q["blocked"]) for radius, q in ((.1, narrow), (1., larger))]
    return model


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--review", type=Path)
    args = cli.parse_args()
    report = test()
    check(SHEET.read_bytes() == encode(fixture()), "X5 template drift")
    if args.review is None:
        print(json.dumps(report))
        return
    summary = contact_report(args.review.read_bytes())
    print(json.dumps(summary, allow_nan=False))
    if summary["blocked"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
