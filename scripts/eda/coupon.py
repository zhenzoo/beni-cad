from pathlib import Path
import hashlib
import json
import math
import uuid

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "cad/mfg_parts/head"
CASES = ("reference", "erc", "open", "clearance", "swap", "resize")
PINS = range(1, 28)
REFS = ("J1", "J2")
CENTRE = 10.0
HEIGHT = 16.0
THICKNESS = 1.6
DRILLS = ((2.0, 3.0), (18.0, 12.0))
ROWS = (4.0, 12.0)
WIDTH = 20.0
MIN_GAP = 0.15
TRACK = 0.16
FAULT = 14
NAME = "JF27"
DESIGN = "Beni-JF27"


def uid(key):
    seed = uuid.uuid5(uuid.NAMESPACE_URL, DESIGN + "/" + str(key))
    return str(uuid.UUID(bytes=seed.bytes, version=4))


def write(path, text):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(text.strip() + "\n", encoding="utf-8", newline="\n")


def dump(path, data):
    write(path, json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(test, field):
    if not test:
        raise ValueError(field)


def source():
    files = [MODULE / (name + ".json") for name in ("Sensor", "ISP")]
    banks = []
    for path in files:
        board = json.loads(path.read_bytes())
        rows = [p for p in board["pads"] if p["ref"] == "JF" and str(p["pin"]).isdigit()]
        require(sorted(int(p["pin"]) for p in rows) == list(PINS), "JF pin list")
        require(all(p["basis"] == "reconstruction" and p["kind"] == "land" for p in rows), "JF basis")
        pads = sorted(rows, key=lambda p: p["x"])
        require(len({p["y"] for p in pads}) == 1, "not a row")
        require(all(math.isclose(b["x"] - a["x"], 0.4) for a, b in zip(pads, pads[1:])), "pitch")
        require(math.isclose(pads[-1]["x"] - pads[0]["x"], 10.4), "span")
        banks.append(pads)
    lands = []
    for i, (a, b) in enumerate(zip(*banks), 1):
        require(int(a["pin"]) == i and int(b["pin"]) == 28 - i, "JF orientation")
        require(a["net"] and a["net"] == b["net"], "JF candidate pairing")
        require(all(a[k] == b[k] for k in ("x", "w", "h")), "opposite rows")
        require(a["w"] == 0.219 and a["h"] == 0.97, "test dimensions changed")
        lands.append(dict(pin=i, opposite=int(b["pin"]), x=a["x"], w=a["w"], h=a["h"]))
    return dict(inputs={p.relative_to(ROOT).as_posix(): sha(p) for p in files}, lands=lands)


def board_width(case):
    require(case in CASES, case)
    return WIDTH + (1.0 if case == "resize" else 0.0)


def contact(i, case, ref):
    if ref == "J1":
        return i
    require(ref == "J2", ref)
    if case == "swap" and i in (13, 14):
        i = 27 - i
    return 28 - i


def net(i):
    return f"T{i:02}"


def width(i, case):
    return 0.44 if case == "clearance" and i == FAULT else TRACK


def placed(row):
    return round(row["x"] + CENTRE, 5)


def point(q):
    return f"{q:.5f}".rstrip("0").rstrip(".") if q else "0"
