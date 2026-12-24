import argparse
import io
import json
import math
import statistics
from pathlib import Path
from zipfile import ZipFile

from beni_stack import ROOT, digest, need, table

KEY = "RDKX5MD104032"
POWER = (77, 79, 81, 83, 85, 87, 249, 251, 253, 255, 257)
GROUNDS = (1, 2, 7, 8, 13, 14, 22, 23, 32, 33, 42, 43, 52, 53, 59, 60, 65, 66, 71, 74, 98, 107, 108, 113,
           114, 119, 120, 125, 126, 131, 132, 137, 138, 144, 150, 155, 156, 161, 162, 167, 168, 173, 174, 179, 180,
           185, 186, 191, 192, 197, 198, 201, 202, 207, 208, 213, 214, 219, 220, 223, 226, 229, 232, 235, 244, 245,
           247, 250, 254, 259, 260)
USED = {64: ("DEBUG_UART0_TXD_1V8", "TX18"), 68: ("DEBUG_UART0_RXD_1V8", "RX18"),
        78: ("GPIO_VREF", "REF33"), 84: ("MD_3.3V", "REF33"), 86: ("MD_3.3V", "REF33"),
        88: ("MD_1.8V", "REF18"), 90: ("MD_1.8V", "REF18"), 92: ("SYS_HW_RESET_N_1V8", "RESET_N"),
        93: ("AON_FLASH_SLEEP_RESUME_N_1V8", "FLASH_N"), 99: ("GLOBAL_EN", "GLOBAL_EN"),
        100: ("RESETN_OUT_3V3", "RESET_OUT"), 103: ("USB2_D_N", "USB_DN"), 105: ("USB2_D_P", "USB_DP"),
        160: ("EMMC_BOOT", "BOOT"), 216: ("ADC_VINS7_RSVD", "BOARD_ID"), 224: ("VREF_STATUS_1V8", "VSEL"),
        225: ("CAM2_SDA4_1V8", "SDA4"), 227: ("CAM2_SCL4_1V8", "SCL4"),
        231: ("VDDIO18_DSP_UART", "AON18"), 241: ("CAM1_SDA6_1V8", "SDA6"), 243: ("CAM1_SCL6_1V8", "SCL6")}
OPEN = {76: "VRTC", 95: "MD_LED_PWR_N_3V3", 101: "USB2_ID_3V3", 111: "EN_OUT_3V3"}
NOMINAL = ((25., 3.), (25., 37.), (52., 20.))
COUNTS = (100, 100, 60)
ARCHIVE = "https://archive.d-robotics.cc/downloads/hardware/rdk_x5_module/"
BOOK = "RDK X5 Module Pinout Description and Application Note V1P1.xlsx"
CHECK = "RDK X5 Module Hardware Design Checklist V1P0.xlsx"
POWER_BOOK = "RDK X5 Module Typical Scenario Power Consumption V1P0.xlsx"
STEP = "RDK X5 Module V1P2 3D.stp"
DXF = "rdk_x5_md_hw_v1p2_dxf.zip"
BRIEF = "drobotics_rdk_x5_module_zh_v1_2.pdf"
GUIDE = "RDK X5 Module Hardware Design Guide V1P1.pdf"
CARRIER = "RDK X5 Module Carrier Board V1P1.pdf"
ORIGINALS = {n: n for n in (BOOK, CHECK, POWER_BOOK, STEP, DXF, BRIEF)}
ORIGINALS.update({"X5mod.pdf": GUIDE, "X5cb.pdf": CARRIER})
SETS = {
    "USB_DN": (103, .5085), "USB_DP": (105, .5088),
}
OBS = {
    2: ("review", "原理、层叠及接口按 V1P1 比对，量产前补原厂设计复核"),
    3: ("bench", "按 5 V 等级与 3 A 供电能力设计，实测逐针电流、压降和负载跃迁前禁止上电"),
    4: ("wired", "78 接 84 和 86，默认 3.3 V"),
    5: ("unused", "未装主动外设电源"),
    6: ("wired", "仅作参考或信号分压与上拉"),
    7: ("wired", "231 只用于 93 的上拉"),
    8: ("wired", "无 RTC 电池，76 保持悬空"),
    9: ("wired", "160 通过 4.7 kΩ 下拉，需配带 eMMC 的模组"),
    10: ("bench", "92 使用内部上拉，调试跳帽默认断开，需验证复位宽度"),
    11: ("bench", "99 仅测点，核工作期间高电平"),
    12: ("bench", "93 属常开电源域，未验证系统休眠"),
    13: ("unused", "未用 97"),
    14: ("wired", "111 悬空"),
    15: ("unused", "未引出网口"),
    16: ("wired", "101 悬空使用内部上拉，限定设备端"),
    17: ("unused", "未用 USB 3.0"),
    18: ("unused", "未引出 SD 卡或复用引脚"),
    19: ("wired", "未增加 SPI1 外部上下拉"),
    20: ("unused", "未使用从模式"),
    21: ("unused", "未装 I²C 0、1、3、5、7 外部上拉"),
    22: ("wired", "225、227、241、243 单独上拉到 MD 1.8 V"),
    23: ("unused", "未接高速 I²C 负载"),
    24: ("unused", "未用 I²C7 外设"),
    25: ("bench", "64 和 68 引出 1.8 V 原生串口并设保护器件，台架需测波形和静电抗扰"),
    26: ("unused", "未加电平转换，外接主机须原生兼容 1.8 V"),
    27: ("unused", "未接入外同步"),
    28: ("unused", "摄像头时序不在本载板上"),
    29: ("bench", "216 设计约 0.9 V，自定义板号须核系统识别"),
    30: ("wired", "216 电阻总和 20 kΩ"),
    31: ("bench", "插线前实测主机电平、空载输出和断电隔离"),
    32: ("bench", "核复位、烧录选择、存储启动和设备模式的上拉与采样"),
    33: ("bench", "USB 与串口端设保护器件，尚缺 ESD 实测"),
    34: ("unused", "未用电平转换芯片"),
    35: ("imported", "按模组针号和信号名核对 Pin Delay，仅将已布 USB 2.0 计入本板时延")
}


def workbook(book, page):
    import openpyxl
    b = openpyxl.load_workbook(book, read_only=True, data_only=True)
    try:
        return [[str(v).strip() if v is not None else "" for v in row] for row in b[page].values]
    finally:
        b.close()


def physical(dxf, step):
    import ezdxf
    with ZipFile(dxf) as z:
        name, = [n for n in z.namelist() if "BOTTOM" in n]
        content = z.read(name).decode("cp1252", errors="replace").replace("\r\n", "\n")
    doc = ezdxf.read(io.StringIO(content))
    data = {"PIN_BOTTOM": [], "BOARD_GEOMETRY_OUTLINE": []}
    for e in doc.modelspace():
        if e.dxftype() == "POLYLINE" and e.dxf.layer in data:
            xs, ys = zip(*[(v.dxf.location.x, v.dxf.location.y) for v in e.vertices])
            data[e.dxf.layer].append((min(xs), min(ys), max(xs)-min(xs), max(ys)-min(ys)))
    x0, y0, w, h = max(data["BOARD_GEOMETRY_OUTLINE"], key=lambda p: p[2]*p[3])
    need(math.dist([w, h], step["board"][3:5]) < .001, "DXF vs STEP")
    groups = [[], [], []]
    for x, y, dx, dy in data["PIN_BOTTOM"]:
        xx, yy = x + dx/2 - x0, y0 + h - y - dy/2
        if math.dist([dx, dy], [.2, .66]) < .001:
            groups[0 if yy < h/2 else 1].append((xx, yy))
        if math.dist([dx, dy], [.66, .2]) < .001:
            groups[2].append((xx, yy))
    centers = []
    for k, group in enumerate(groups):
        need(len(group) == COUNTS[k], "header count")
        c = [statistics.mean(v) for v in zip(*group)]
        observed = [round(t, 5) for t in c]
        snap = [round(t, 3) for t in c]
        ideal = NOMINAL[k]
        ds = math.dist(observed, step["header"][k]["xy"])
        need(ds < .015 and math.dist(c, ideal) < .05, "assembly registration")
        expected = [at_pad(k, i + 1, c, 1.355) for i in range(COUNTS[k])]
        delta = max(min(math.dist(p, q) for q in group) for p in expected)
        need(delta < .001 and len(set(group)) == len(expected), "DXF contact residual")
        centers.append(dict(drawing=list(ideal), cad=snap, dxf=observed, xy_step=step["header"][k]["xy"],
                            delta_mm=round(ds, 5), dxf_residual_mm=round(delta, 7)))
    return centers


def at_pad(index, local, center, row=1.54):
    count = COUNTS[index]
    need(1 <= local <= count, "local pin")
    d = (.5*(count//2-1) - (local-1)//2)*.4
    s = row if local % 2 else -row
    dx, dy = (s, d) if index == 2 else (d, -s)
    return round(center[0]+dx, 6), round(center[1]+dy, 6)


def net(n):
    if n in GROUNDS:
        return "GND"
    if n in POWER:
        return "P" + str(n)
    if n in USED:
        return USED[n][1]
    return None


def verify(data):
    rows = data["pins"]
    need([p["md"] for p in rows] == list(range(1, 261)), "index")
    need(tuple(p["md"] for p in rows if p["signal"] == "VDD_5V_IN") == POWER, "all feed pins")
    need(tuple(p["md"] for p in rows if p["signal"] == "GND") == GROUNDS, "all returns")
    need(len([p for p in rows if p["delay_ns"] is not None]) == 50, "delay coverage")
    need(data["part"] == KEY and data["typical_W"] == 5.7, "profile")
    need(len(data["mechanical"]["holes"]) == 4 and len(data["mechanical"]["round_corners"]) == 4, "mounts")
    for i, p in enumerate(rows):
        n = p["md"]
        k, local = divmod(i, 100)
        need((p["conn"], p["pin"]) == (f"J{k + 1}", local + 1), "pin offset")
        if n in USED:
            need(p["signal"] == USED[n][0], "signal function")
        if n in OPEN:
            need(p["signal"] == OPEN[n] and p["net"] is None, "held open")
        if p["net"] in SETS:
            need((n, p["delay_ns"]) == SETS[p["net"]], "USB pin delay")
        need(p["net"] == net(n), "pin intent")
        need((p["x_mm"], p["y_mm"]) == at_pad(k, local + 1, data["centers"][k]["cad"]), "contact center")
    need([e["row"] for e in data["review"]] == list(OBS), "checklist coverage")
    need(len(set((p["x_mm"], p["y_mm"]) for p in rows)) == len(rows), "overlapping contacts")


def capture(source, measure):
    import pymupdf
    from urllib.parse import quote
    refs = {name: dict(url=ARCHIVE + quote(name), sha256=digest(source / f)) for f, name in ORIGINALS.items()}
    step = json.loads(measure.read_bytes())
    need(step["sha256"] == refs[STEP]["sha256"] and step["source"] == STEP, "wrong STEP")
    centers = physical(source / DXF, step)
    pin = workbook(source / BOOK, "Description")
    delays = {int(r[0]): (r[1], float(r[2])) for r in workbook(source / BOOK, "Pin Delay")[1:] if r[0]}
    check = workbook(source / CHECK, "Checklist")
    power = workbook(source / POWER_BOOK, "RDK X5 Module")
    need(KEY[-6:] in power[2][0] and "4GB" in power[2][0] and "32EMMC" in power[2][0], "consumption SKU")
    with pymupdf.open(source / BRIEF) as manual:
        need(KEY in manual[3].get_text() and "LPDDR4" in manual[2].get_text(), "part number")
    with pymupdf.open(source / "X5mod.pdf") as manual:
        need(all(t in "".join(manual[9].get_text().split()) for t in ("300mA", "4.75V", "5.25V")), "guide")
    rows = []
    for i, r in enumerate(pin[1:]):
        k, a = divmod(i, 100)
        n = int(r[0])
        x, y = at_pad(k, a+1, centers[k]["cad"])
        if n in delays:
            need(delays[n][0] == r[1], "delay key")
        action = "wired" if net(n) is not None else ("reserved" if r[1] == "NC" else "open")
        rows.append(dict(md=n, conn="J" + str(k+1), pin=a+1, signal=r[1], domain=r[3], reference=r[4],
                         delay_ns=delays[n][1] if n in delays else None, net=net(n), disposition=action,
                         x_mm=x, y_mm=y))
    status = [dict(row=n, group=r[0], state=OBS[n][0], review=OBS[n][1]) for n, r in enumerate(check, 1)
              if n > 1 and any(r)]
    result = dict(part=KEY, mechanical=step, centers=centers, pins=rows, review=status,
                  typical_W=float(power[1][1].removesuffix("W")), sources=refs)
    verify(result)
    return result


def publish(dest, profile):
    verify(profile)
    dest.mkdir(parents=True, exist_ok=False)
    (dest / "module.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    for k in ("pins", "review"):
        table(dest / (k + ".csv"), list(profile[k][0]), [r.values() for r in profile[k]])
    table(dest / "delay.csv", ["md", "source_signal", "delay_ns", "routed_net"],
          [(p["md"], p["signal"], p["delay_ns"], p["net"]) for p in profile["pins"] if p["delay_ns"] is not None])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("measure", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--source", type=Path, default=ROOT / "reference/official")
    args = ap.parse_args()
    doc = capture(args.source, args.measure)
    publish(args.output, doc)
    print(doc["part"], len(doc["pins"]), doc["centers"])
