import argparse
import csv
import hashlib
import json
import math
import sys
from collections import Counter
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
FIRMWARE = "559ea622a175b2d6a20affa394963ef4ff81fa81"
HEAD = ROOT / "cad/mfg_parts/head"
SOURCE = ROOT / "reference"
FIELD = ROOT / "docs/assets/beni-evidence/research.js"
PHOTO = SOURCE / "beni-product-research/media/images/28-img14.jpg"
AT = ("CPU", "ISP", "Sensor")
BOUNDARY = {"CPU": ("X5", 186), "ISP": ("A350", 138), "Sensor": ("OV50H", 27)}
DIGITAL = {
    "CPU": {"U2": ("LP4", 200), "U3": ("EMMC", 153), "U4": ("HPU3501", 49)},
    "ISP": {"U2": ("LP5", 315), "U3": ("W25N", 9), "U4": ("ACT88760", 81)},
    "Sensor": {}
}
CONTACT_KEYS = ("site", "column", "row", "x_px", "band_top_px", "band_last_px", "pitch_mm",
                "net", "vendor_pin", "common_group", "continuity_ohm", "rail_v")
GAPS = (
    ("PF00024-02", "双排各 20 个位置", "拆机图 28", "断电后核对配对面、定位特征、两排跨距和首尾距，逐点核连通与对地电阻"),
    ("JF", "27 触点与两固定耳", "首轮 CAD", "保留旧模型回归，暂停作为主摄选型与线序依据"),
    ("JI / JX", "28 芯两端反序", "首轮 CAD", "核两端器件朝向、导体数、通断、供电方向与差分线对"),
    ("X5", "X5 系列、eMMC 系统分区", "社区固件分析 0300", "核实板丝印、只读介质标识、内存密度、原厂球位、参考时钟和电源时序"),
    ("A350", "A3、LPDDR5 引导文件和 SPI NAND", "社区固件分析 0301", "核实处理器后缀、DDR 拓扑、闪存容量、球位及电源管理芯片配置"),
    ("SD", "重建卡座在 ISP，X5 软件导出 microSD", "ISP.JS 及 X5 服务记录", "核实卡座至控制器的实际线路，软件导出路径不能决定布线"),
    ("STEREO", "双目到上层 SoC", "附录 B", "核两个传感器型号、供电域、时钟、接收端和同步信号"),
    ("LOWER", "下层有多颗单片机", "附录 B", "按板号、线端及电源域追踪控制器，保留与影像板层级的歧义"),
    ("PDM", "JM0、JM1、JM2", "首轮 CAD", "核三麦供电、时钟分组和声道选择"),
    ("AUDIO", "JSP 与功放", "首轮 CAD", "核扬声器阻抗、桥接输出和热路径"),
    ("UWB", "JU 与测距板", "首轮 CAD", "核模组丝印、数字接口电平、天线方向及净空"),
    ("LED", "JEL 与 JER", "首轮 CAD 及附录 B", "核左右灯板控制、极性与限流"),
    ("DRIVE", "JB 与机身控制", "首轮 CAD", "核实穿轴线束、总线收发器、霍尔回路、复位和供电边界"),
    ("18P", "独立 USB-C 小板接主控并向上走线", "附录 B", "断电核线数、线距、插拔方向、地、VBUS、信号与保护，不与可见接口并接"),
    ("POWER", "电池铭牌 14.4 V，充电上限 16.8 V", "图 09", "查保护板、触点定义、浪涌、降压和反灌路径，禁止直接接 5 V 验证件")
)


def need(ok, fault):
    if not ok:
        raise ValueError(fault)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(fields)
        w.writerows(rows)


def query():
    from product_evidence import judge_scans
    raw = FIELD.read_text(encoding="utf8")
    need(raw.startswith("window.beniField="), "source field")
    result = json.loads(raw.split("=", 1)[1])
    need(result["revision"] == 815 and result["images"][27]["path"] == "media/images/28-img14.jpg", "wrong revision")
    scans = result["scans"]
    judge_scans(scans)
    return result["images"][27]["sha256"], scans


def primary():
    import cv2
    from product_evidence import judge_scans, rowscan
    sha, scans = query()
    need(digest(PHOTO) == sha, "other camera")
    actual = rowscan(cv2.cvtColor(cv2.imread(str(PHOTO)), cv2.COLOR_BGR2GRAY))
    judge_scans(actual)
    need(actual == scans, "capture drift")
    firmware = SOURCE / "repos/open_ineb/docs"
    keys = {
        "hardware.md": ("Sunrise X5", "eMMC", "lz110_a350", "LPDDR5"),
        "firmware_architecture.md": ("0300", "0301", "lpddr5_fw.bin", "SPI-NAND", "eMMC"),
        "x5_os_and_services.md": ("xchip://", "mmcblk1p1", "H.265")
    }
    import subprocess
    rev = subprocess.check_output(["git", "-C", str(firmware), "rev-parse", "HEAD"], text=True).strip()
    need(rev == FIRMWARE, "firmware reference revision")
    for doc, markers in keys.items():
        text = (firmware / doc).read_text(encoding="utf8")
        need(all(k in text for k in markers), doc)
    return {"photograph": sha, "firmware": rev, "references": {
        doc: digest(firmware / doc) for doc in keys}}


def correlate():
    sha, scans = query()
    sites = []
    for row, scan in zip(("U", "L"), scans[1:]):
        for i, x in enumerate(scan["x"], 1):
            sites.append(dict(zip(CONTACT_KEYS, (f"{row}{i:02d}", i, row, x, scan["lo"], scan["hi"] - 1, *([None] * 6)))))
    return {"source": sha, "orientation": "photo 28 original, left to right, upper and lower contact bands",
            "pitch_px": [r["step"] for r in scans[1:]], "sites": sites, "scale_mm_per_px": None,
            "handling": "observation_only", "vendor_polarity": None}


def inspect_sites(model):
    sha, scans = query()
    need(model["source"] == sha, "source photo")
    need(model["handling"] == "observation_only" and model["vendor_polarity"] is None and
         model["scale_mm_per_px"] is None, "unmeasured registration")
    sites = model["sites"]
    need(len(sites) == 40, "missing contacts")
    need(len(set(r["site"] for r in sites)) == len(sites) and
         len({(r["column"], r["row"]) for r in sites}) == 40, "merged rows")
    for i, r in enumerate(sites):
        band, col = divmod(i, 20)
        row = ("U", "L")[band]
        need(r["row"] == row and r["column"] == col + 1 and r["site"] == f"{row}{col + 1:02d}", "contact order")
        scan = scans[1 + band]
        need(scan["x"][col] == r["x_px"] and abs(scans[0]["x"][col] - r["x_px"]) <= 2, "wrong column")
        need((r["band_top_px"], r["band_last_px"]) == (scan["lo"], scan["hi"] - 1), "merged samples")
        need(set(r) == set(CONTACT_KEYS) and all(r[k] is None for k in CONTACT_KEYS[6:]), "unproven assignment")


def boards():
    paths = {k: HEAD / (k + ".json") for k in AT}
    return {k: json.loads(p.read_bytes()) for k, p in paths.items()}


def pads(d, ref):
    return [p for p in d["pads"] if p["ref"] == ref]


def connector(d, ref, n):
    raw = pads(d, ref)
    terminals = sorted([p for p in raw if p["pin"].isdigit()], key=lambda p: int(p["pin"]))
    need({p["pin"] for p in raw if not p["pin"].isdigit()} == {"A", "B"} and len(raw) == n + 2,
         "anchors counted as terminals")
    need([int(q["pin"]) for q in terminals] == list(range(1, n + 1)), "pin set")
    need(len({p["y"] for p in terminals}) == 1 and len({p["layer"] for p in terminals}) == 1 and
         all(p["basis"] == "reconstruction" for p in raw), "legacy registration")
    step = (terminals[-1]["x"] - terminals[0]["x"]) / (n - 1)
    need(math.isclose(abs(step), .4) and all(abs(p["x"] - terminals[0]["x"] - i * step) < .001
                                             for i, p in enumerate(terminals)), "legacy pitch")
    return terminals


def trace_baseline(cards):
    pkgs = json.loads((HEAD.parent / "head_packages.json").read_bytes())
    chips, links, outlines = [], [], []
    for k in AT:
        d = cards[k]
        need(d["id"] == k, "board family")
        outline = {key: d[key] for key in ("loc", "width", "height", "orient", "thickness", "layers", "stack_daylight")}
        outline["mask_each_side"] = d["process"]["mask"]
        need(abs(sum(d["layers"]) + sum(d["stack_daylight"]) + 2 * outline["mask_each_side"] -
                 d["thickness"]) < .001, "thickness")
        outline["sha256"] = digest(HEAD / (k + ".json"))
        outlines.append({"board": k, **outline})
        parts = {p["ref"]: p for p in d["parts"]}
        for ref, (pkg, count) in {"U1": BOUNDARY[k], **DIGITAL[k]}.items():
            sites = pads(d, ref)
            need(parts[ref]["pkg"] == pkg and len(sites) == count, "package identity")
            if ref == "U1":
                need(all(p["basis"] == "boundary only" and not p["mask_open"] and p["pin"].startswith("BND")
                         and p["paste_apertures"] == 0 and p["kind"] == "limit" for p in sites), "fabricated ball map")
            chips.append(dict(board=k, ref=ref, package=pkg, label=parts[ref]["label"], model=pkgs[pkg]["name"],
                              basis=dict(Counter(p["basis"] for p in sites)), pads=count,
                              paste=sum(p["paste_apertures"] for p in sites), size_mm=pkgs[pkg]["xyz"],
                              assumption=pkgs[pkg]["assumption"], fitted_part=None, approved_for_order=False))
        for ref, p in parts.items():
            if ref.startswith("Y"):
                chips.append(dict(board=k, ref=ref, package=p["pkg"], label=p["label"], model=p["label"],
                                  basis=dict(Counter(x["basis"] for x in pads(d, ref))), pads=len(pads(d, ref)),
                                  paste=sum(x["paste_apertures"] for x in pads(d, ref)),
                                  size_mm=[p["du"], p["dv"], p["height"]], assumption="model only",
                                  fitted_part=None, approved_for_order=False))
    for (a, ra), (b, rb), count in [(("Sensor", "JF"), ("ISP", "JF"), 27), (("CPU", "JI"), ("ISP", "JX"), 28)]:
        aa, bb = connector(cards[a], ra, count), connector(cards[b], rb, count)
        for p, q in zip(aa, reversed(bb), strict=True):
            need(p["net"] == q["net"], "reversed cable")
            links.append(dict(source=a + "." + ra, pin=int(p["pin"]), target=b + "." + rb,
                              mate=int(q["pin"]), model_net=p["net"], source_x_mm=p["x"], target_x_mm=q["x"],
                              measured_net=None))
    terminals = []
    for name, d in cards.items():
        for x in d["pads"]:
            if x["ref"].startswith("J"):
                terminals.append([name, x["ref"], x["pin"], x["net"], x["x"], x["y"], x["layer"], x["basis"], None])
    return dict(boards=outlines, chips=chips, interconnects=links, historical_pads=terminals)


def reject(injected, target, fault):
    try:
        target(injected)
    except ValueError as e:
        need(str(e) == fault, f"expected {fault}, received {e}")
        return fault
    raise RuntimeError("undetected " + fault)


def challenge(sites, cards):
    results = []
    for fault, mutate in [
        ("missing contacts", lambda s: s.update(sites=[p for p in s["sites"] if p["column"] != 13])),
        ("merged rows", lambda s: s["sites"][20].update(row="U")),
        ("wrong column", lambda s: s["sites"][31].update(x_px=s["sites"][32]["x_px"])),
        ("merged samples", lambda s: s["sites"][31].update(band_top_px=s["sites"][11]["band_top_px"])),
        ("unproven assignment", lambda s: s["sites"][0].update(net="GND")),
        ("unmeasured registration", lambda s: s.update(scale_mm_per_px=.4 / s["pitch_px"][0]))
    ]:
        bad = deepcopy(sites)
        mutate(bad)
        need(bad != sites, "injection")
        results.append(reject(bad, inspect_sites, fault))
    for fault, name, ref, change in [
        ("anchors counted as terminals", "Sensor", "JF", lambda pp: pp[-1].update(pin="28")),
        ("reversed cable", "ISP", "JX", lambda pp: pp[7].update(net="XUSB-")),
        ("fabricated ball map", "CPU", "U1", lambda pp: pp[0].update(mask_open=True, paste_apertures=1))
    ]:
        d = {**cards, name: {**cards[name], "pads": deepcopy(cards[name]["pads"])}}
        change(pads(d[name], ref))
        need(d[name]["pads"] != cards[name]["pads"], "unchanged data")
        results.append(reject(d, trace_baseline, fault))
    return results


def measurement_symbol(sites):
    from boardkit import LIB, Part, symbol
    pins = [(p["site"], "?", -7 if p["row"] == "U" else 7, 2 * p["column"] - 21,
             0 if p["row"] == "U" else 180) for p in sites["sites"]]
    c = Part("J1", "PF00024-02", "", "", (0, 0), (0, 0), [], {}, "PF00024-02_observation_ONLY",
             (0, 0), "socket", pins, (0, 0, 0, 0))
    body = symbol(c, False)
    for before, after in [('(in_bom yes) (on_board yes)', '(in_bom no) (on_board no)'),
                          (f'"Footprint" "{LIB}:"', '"Footprint" ""')]:
        need(body.count(before) == 1, "library format")
        body = body.replace(before, after)
    return '(kicad_symbol_lib (version 20231120) (generator "beni_observations")\n' + body + '\n)\n'


def publish(folder, sources):
    sites = correlate()
    inspect_sites(sites)
    cards = boards()
    hist = trace_baseline(cards)
    report = {**hist, "contacts": sites, "rejects": challenge(sites, cards), "origin": sources,
              "evidence": [dict(zip(("item", "indication", "basis", "required"), row)) for row in GAPS],
              "bench_only": True, "device_power_on": False}
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "stack.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    (folder / "PF00024-02.kicad_sym").write_text(measurement_symbol(sites), encoding="utf8", newline="\n")
    table(folder / "PF00024-02.csv", CONTACT_KEYS, [list(site.values()) for site in sites["sites"]])
    for key in ("interconnects", "chips", "evidence"):
        table(folder / (key + ".csv"), list(report[key][0]), [list(r.values()) for r in report[key]])
    table(folder / "historical-pads.csv", ["board", "ref", "contact", "model_net", "x_mm", "y_mm", "layer",
                                          "basis", "measured_net"], hist["historical_pads"])
    return report


def reopen(folder, original=False):
    import tempfile
    snapshot = json.loads((folder / "stack.json").read_bytes())
    origin = primary() if original else snapshot["origin"]
    need(origin["firmware"] == FIRMWARE and origin["photograph"] == query()[0], "evidence identity")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "evidence"
        result = publish(out, origin)
        need({p.name: digest(p) for p in folder.iterdir()} == {p.name: digest(p) for p in out.iterdir()},
             "output drift")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["build", "check", "check-originals"])
    ap.add_argument("directory", type=Path)
    args = ap.parse_args()
    if args.mode == "build":
        publish(args.directory, primary())
    doc = reopen(args.directory, args.mode != "check")
    print(json.dumps({"contacts": len(doc["contacts"]["sites"]), "paired": len(doc["interconnects"]),
                      "held": len(doc["evidence"]), "rejected": doc["rejects"], "power_on": doc["device_power_on"]}))
