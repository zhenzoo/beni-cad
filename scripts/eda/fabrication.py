from collections import Counter
import csv
import json
import math
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

from coupon import DRILLS, HEIGHT, PINS, REFS, ROWS, THICKNESS, TRACK, board_width, net, placed, require


def pick(directory, pattern):
    files = list(directory.glob(pattern))
    require(len(files) == 1 and files[0].stat().st_size > 0, ("export missing or ambiguous", pattern, len(files)))
    return files[0]


def kicad_layers(job, ipc_file):
    report = json.loads(job.read_bytes())
    spec = report["GeneralSpecs"]
    require(spec["LayerNumber"] == 2 and spec["BoardThickness"] == THICKNESS, "nominal thickness")
    layers = [(s["Type"], s["Thickness"]) for s in report["MaterialStackup"] if "Thickness" in s]
    require([s for s, _ in layers] == ["SolderMask", "Copper", "Dielectric", "Copper", "SolderMask"],
            "unexpected stack")
    root = ET.parse(ipc_file).getroot()
    require(root.find(".//{*}CadHeader").get("units") == "MILLIMETER", "IPC-2581 units")
    group, = root.findall(".//{*}Stackup")
    require(float(group.attrib["overallThickness"]) == THICKNESS and
            group.attrib["whereMeasured"] == "MASK", "IPC-2581 reference planes")
    sheet = [(s.attrib["layerOrGroupRef"], float(s.attrib["thickness"]))
             for s in group.findall(".//{*}StackupLayer") if float(s.attrib["thickness"]) > 0]
    require([k for k, _ in sheet] == ["F.Mask", "F.Cu", "DIELECTRIC_1", "B.Cu", "B.Mask"], "IPC-2581 layers")
    values = [v for _, v in sheet]
    require(values == [v for _, v in layers] and abs(sum(values)-THICKNESS) < 1e-7, "stack thickness mismatch")
    return dict(sheet)


def step(source, freecad, w, expected_z):
    proc = subprocess.run([freecad, Path(__file__).with_name("read_step.py"), source],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90, check=True)
    rec = json.loads(next(line[5:] for line in proc.stdout.splitlines() if line.startswith(b"JF27=")))
    require(rec["valid"] and len(rec["solids"]) == 1, "STEP solid count")
    body = rec["solids"][0]
    size = [round(x, 5) for x in body["size"]]
    require(body["valid"] and size == [w, HEIGHT, expected_z], ("STEP size", size))
    require(all(abs(x) < 1e-5 for x in body["origin"][:2]), ("STEP origin", body["origin"]))
    rings = sorted({(round(x, 5), round(y, 5), round(d, 5)) for x, y, d, axis, h in body["rings"]
                    if abs(axis-1) < 1e-6 and abs(h-expected_z) < 1e-5})
    require(rings == [(x, y, 2.0) for x, y in DRILLS], ("STEP cylinders", rings))
    expected = (w*HEIGHT - len(DRILLS)*math.pi)*expected_z
    require(abs(body["volume"]-expected) < 1e-4, ("STEP volume", body["volume"], expected))
    return dict(freecad=rec["backend"], size_mm=size, volume_mm3=round(body["volume"], 6),
                holes_mm=[list(t) for t in rings])


def excellon(path):
    raw = path.read_text("utf-8-sig")
    require("M48" in raw and "METRIC" in raw and "M30" in raw and "NonPlated" in raw, "drill units or type")
    tools = {}
    holes = []
    number = None
    for line in raw.splitlines():
        match = re.fullmatch(r"T(\d+)C([0-9.]+)", line)
        if match:
            tools[int(match[1])] = float(match[2])
        elif re.fullmatch(r"T\d+", line):
            number = int(line[1:])
        elif line.startswith(("X", "Y")):
            pos = re.fullmatch(r"X([+\-]?[\d.]+)Y([+\-]?[\d.]+)", line)
            require(pos and number in tools, ("drill syntax", line))
            holes.append([float(pos[1]), float(pos[2]), tools[number]])
    require(sorted(holes) == [[x, y, 2] for x, y in DRILLS], ("drill mismatch", holes))
    return sorted(holes)


def gerber(path):
    text = path.read_text("utf-8-sig")
    scale = re.search(r"%FSLAX\d(\d)Y\d(\d)\*%", text)
    require(scale and scale[1] == scale[2] and "%MOMM*%" in text and "M02*" in text, "Gerber format")
    factor = 10 ** int(scale[1])
    apertures, pads, lines = {}, [], []
    active = x = y = ref = pin = signal = None
    for raw in text.splitlines():
        row = raw.strip()
        match = re.search(r"TO.N,([^*,]+)", row)
        if match:
            signal = match[1].lstrip("/")
        match = re.search(r"TO.P,(J[12]),(\d+)", row)
        if match:
            ref, pin = match[1], int(match[2])
        if re.search(r"\bTD\*", row):
            ref = pin = signal = None
        a = re.fullmatch(r"%ADD(\d+)([CR]),([0-9.]+)(?:X([0-9.]+))?\*%", row)
        if a:
            apertures[int(a[1])] = [a[2], float(a[3]), float(a[4]) if a[4] else None]
        elif re.fullmatch(r"D\d+\*", row):
            active = int(row[1:-1])
        elif row.startswith(("X", "Y")):
            m = re.fullmatch(r"(?:X([+\-]?\d+))?(?:Y([+\-]?\d+))?D0?([123])\*", row)
            require(m and active in apertures, ("Gerber coordinate", row, active))
            x2 = int(m[1])/factor if m[1] else x
            y2 = int(m[2])/factor if m[2] else y
            require(None not in (x2, y2), "unknown start")
            shape = apertures[active]
            if m[3] == "3":
                pads.append([x2, y2, ref, pin, signal, *shape])
            if m[3] == "1":
                require(None not in (x, y), "missing stroke start")
                lines.append([x, y, x2, y2, signal, *shape])
            x, y = x2, y2
    return pads, lines


def edges(path, w):
    pads, strokes = gerber(path)
    require(not pads and len(strokes) == 4, "unexpected outline")
    actual = sorted(sorted([tuple(line[:2]), tuple(line[2:4])]) for line in strokes)
    ring = [(0, 0), (w, 0), (w, HEIGHT), (0, HEIGHT), (0, 0)]
    expected = sorted(sorted([p, q]) for p, q in zip(ring, ring[1:]))
    require(actual == expected, ("edge coordinates", actual))
    return [w, HEIGHT]


def copper(path, lands):
    pads, lines = gerber(path)
    require(len(pads) == 2*len(lands) and len(lines) == len(lands), ("pad or route count", len(pads), len(lines)))
    actual = []
    for row in lands:
        x, signal = placed(row), net(row["pin"])
        for ref, y in zip(REFS, ROWS):
            at = [p for p in pads if p[:2] == [x, y]]
            require(len(at) == 1 and at[0][2] == ref and at[0][4:] == [signal, "R", row["w"], row["h"]],
                    ("land identity or dimensions", ref, x, y, at))
            actual.append((ref, at[0][3], signal))
        run = [e for e in lines if e[0] == x]
        require(len(run) == 1 and run[0][2] == x and sorted(run[0][1:4:2]) == list(ROWS)
                and run[0][4:] == [signal, "C", TRACK, None], ("trace", x, run))
    require(Counter((ref, p) for ref, p, _ in actual) == Counter((r, p) for r in REFS for p in PINS), "repeated pin")
    return sorted(actual), sorted(pads), sorted(lines)


def ipc(path):
    raw = path.read_text("utf-8-sig")
    require("999" in raw.splitlines()[-1], "IPC footer")
    data = []
    for row in raw.splitlines():
        if row.startswith("327"):
            match = re.match(r"327/?(T\d\d)(?:\{\d+\})?\s+(J[12])\s*-\s*(\d+)\s", row)
            require(match is not None, ("IPC syntax", row))
            data.append((match[2], int(match[3]), match[1]))
    require(len(data) == 54, ("IPC count", len(data)))
    return sorted(data)


def schema(path):
    root = ET.parse(path).getroot()
    pins = [(node.attrib["ref"], int(node.attrib["pin"]), group.attrib["name"].lstrip("/"))
            for group in root.findall("./nets/net") for node in group.findall("./node")]
    require(len(pins) == 54, ("schematic count", len(pins)))
    return sorted(pins)


def check_pairs(actual, lands):
    wanted = {(r, p): net(row["pin"]) for row in lands for r, p in zip(REFS, (row["pin"], row["opposite"]))}
    require(Counter(t[:2] for t in actual) == Counter(wanted.keys()), "duplicate or missing terminal")
    return [[ref, p, wanted[ref, p], signal] for ref, p, signal in sorted(actual) if signal != wanted[ref, p]]


def measure(folder, tool, lands, case, freecad):
    li = tool == "librepcb"
    out = folder / "out"
    data = out / "gbr"
    w = board_width(case)
    layers = {} if li else kicad_layers(pick(data, "*.gbrjob"), pick(out, "stack.ipc2581"))
    thickness = THICKNESS if li else layers["DIELECTRIC_1"]
    build = step(pick(out, "*.step"), freecad, w, thickness)
    build.update(nominal_mm=THICKNESS, layers_mm=layers)
    build["profile_mm"] = edges(pick(data, "*OUTLINES.gbr" if li else "*Edge_Cuts.gbr"), w)
    require(excellon(pick(data, "*NPTH.drl")) == build["holes_mm"], "hole registration")
    signals, pads, lines = copper(pick(data, "*COPPER-TOP.gbr" if li else "*F_Cu.gbr"), lands)
    require(signals == ipc(pick(out, "*.d356")), "IPC / copper disagree")
    if not li:
        require(schema(pick(out, "*.xml")) == signals, "schematic / copper disagree")
    else:
        board, = json.loads(pick(out, "*.json").read_bytes())["project"]["boards"]
        require(board["bounding_box"] == dict(x=0, y=0, width=w, height=HEIGHT) and
                board["npth_drills"] == dict(count=2, diameters=[2]) and
                board["pcb_thickness"] == THICKNESS, "LibrePCB summary")
    table = list(csv.reader(pick(out, "**/*.csv").read_text("utf-8-sig").splitlines()))
    require(len(table) >= 2 and all(any(r in c for row in table[1:] for c in row) for r in REFS), "BOM")
    pdf = pick(out, "*.pdf").read_bytes()
    require(pdf.startswith(b"%PDF-") and b"%%EOF" in pdf[-128:], "schematic PDF")
    differences = check_pairs(signals, lands)
    expected = [["J2", 14, "T14", "T13"], ["J2", 15, "T13", "T14"]] if case == "swap" else []
    require(differences == expected, ("netlist vs reference", case, differences))
    build.update(pads=pads, traces=lines, mismatches=differences, bom=table)
    return build
