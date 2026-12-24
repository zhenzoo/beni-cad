from dataclasses import replace
import json
from pathlib import Path

from boardkit import LIB, Board, Pad, Part, add, line, symbol, symbol_body
from coupon import write
from x5_line import LAMINATE
from x5_pinout import COUNTS, OPEN, POWER, USED, need, verify

X, Y = 20., 22.
W, H = 98., 80.
MODEL = "X5Bench"
VIN = "VIN5"
G = "GND"
SENSE = "RT1206BRD071R1L"
ESD = "TPD1E10B06DYAR"
FAST = "TPD1E05U06DPYR"
MLCC = "CC0805KKX7R8BB225"
RES = {"4k7": "RC0805FR-074K7L", "10k": "RC0805FR-0710KL", "47k": "RC0805FR-0747KL",
       "100R": "RC0805FR-07100RL", "100k": "RC0805FR-07100KL", "1k": "RC0805FR-071KL"}
SHUNTS = {"R12": "4k7", "R13": "1k", "R14": "4k7", "R15": "47k", "R16": "4k7",
          "R17": "10k", "R18": "10k", "R19": "4k7", "R20": "4k7", "R21": "4k7", "R22": "4k7",
          "R23": "100R", "R24": "100R", "R25": "100k"}
PAIR = [("1", "~", 0, -2, 270), ("2", "~", 0, 2, 90)]
GEN = {
    "R1206": (1.4625, 1.125, 1.75, 3.1, 1.6, .18, .55),
    "R0805": (.9125, 1.025, 1.4, 2., 1.25, .18, .5),
    "C0805": (.95, 1., 1.45, 2., 1.25, .18, 1.25),
    "DYA": (.74, .67, .4, 1.7, .85, .125, .77),
    "DPY": (.35, .30, .50, 1., .6, .16666, .45)
}


def once(data, a, b):
    need(data.count(a) == 1, "unexpected native format " + a)
    return data.replace(a, b)


def matrix(n, angle):
    x, y = n
    return {0: (x, y), 90: (y, -x), 180: (-x, -y), 270: (-y, x)}[angle]


def orient(p, angle):
    x, y = matrix((p.x, p.y), angle)
    if angle % 180:
        return replace(p, x=x, y=y, w=p.h, h=p.w, drill=p.drill[::-1])
    return replace(p, x=x, y=y)


def stack():
    m = LAMINATE
    stackup = [
        ("F.SilkS", "Top Silk Screen", None, None, ""),
        ("F.Paste", "Top Solder Paste", None, None, ""),
        ("F.Mask", "Top Solder Mask", m["mask_trace_mm"], m["mask_er"], ""),
        ("F.Cu", "copper", m["foil_mm"], None, ""),
        ("dielectric 1", "prepreg", m["outer_mm"], m["outer_er"], "3313"),
        ("In1.Cu", "copper", m["inner_foil_mm"], None, ""),
        ("dielectric 2", "core", m["core_mm"], m["core_er"], "FR4"),
        ("In2.Cu", "copper", m["inner_foil_mm"], None, ""),
        ("dielectric 3", "prepreg", m["outer_mm"], m["outer_er"], "3313"),
        ("B.Cu", "copper", m["foil_mm"], None, ""),
        ("B.Mask", "Bottom Solder Mask", m["mask_trace_mm"], m["mask_er"], ""),
        ("B.Paste", "Bottom Solder Paste", None, None, ""),
        ("B.SilkS", "Bottom Silk Screen", None, None, "")
    ]
    raw = []
    for layer, code, dz, er, mat in stackup:
        line = f'(layer "{layer}" (type "{code}")'
        if dz:
            line += f" (thickness {dz})"
        if mat:
            line += f' (material "{mat}")'
        if er:
            line += f' (epsilon_r {er})'
        raw.append(line + ")")
    return "(stackup\n" + "\n".join(raw) + '\n(copper_finish "ENIG") (dielectric_constraints yes))'


class Carrier(Board):
    def __init__(self, profile):
        verify(profile)
        super().__init__(MODEL, "RDK X5    /    104032    /    Bring-up carrier", W, H, inner_ground=True)
        self.module = profile
        self.plane_border = [(.5, .5), (W-.5, .5), (W-.5, H-.5), (.5, H-.5)]
        self.placement = {}
        self.monitor = {}
        self.lines = {}
        self.sockets()
        self.cases = {}

    def schematic(self, dest):
        super().schematic(dest)
        name = dest / (self.name + ".kicad_sch")
        raw = once(name.read_text(encoding="utf8"), '(paper "A4")', '(paper "A2")')
        lib = dest / (LIB + ".kicad_sym")
        bare = lib.read_text(encoding="utf8")
        for ref in ("D1", "D2"):
            part = self.components[ref]
            cathode = [line([(-.7, -.19), (-.5, .38), (.5, .38), (.7, .95)]),
                       line([(-.6, -.38), (0, .38), (.6, -.38), (-.6, -.38)]),
                       line([(0, 1), (0, .38)]), line([(0, -.38), (0, -1)])]
            before = "\n".join(symbol_body(part))
            after = "\n".join(cathode)
            inst, base = symbol(part, True), symbol(part, False)
            raw = once(raw, inst, once(inst, before, after))
            bare = once(bare, base, once(base, before, after))
        write(lib, bare)
        write(name, raw)

    def pcb(self, folder):
        super().pcb(folder)
        name = folder / (self.name + ".kicad_pcb")
        raw = name.read_text(encoding="utf8")
        raw = once(raw, '(0 "F.Cu" signal) (31 "B.Cu" signal)',
                   '(0 "F.Cu" signal) (1 "In1.Cu" power) (2 "In2.Cu" power) (31 "B.Cu" signal)')
        raw = once(raw, "(setup (pad_to_mask_clearance", "(setup " + stack() + " (pad_to_mask_clearance")
        names = sorted({self.wire_name(c, n) for c in self.components.values() for n in c.nets})
        border = " ".join("(xy " + self.absolute(p) + ")" for p in self.plane_border)
        extra = []
        for layer, net in (("In1.Cu", G), ("In2.Cu", VIN)):
            node = names.index("/" + net) + 1
            extra.append(f'(zone (net {node}) (net_name "/{net}") (layer "{layer}") (uuid {self.id(layer)})\n'
                         f'(hatch edge 0.5) (connect_pads yes (clearance 0.25)) (min_thickness 0.18)\n'
                         f'(fill yes (thermal_gap 0.3) (thermal_bridge_width 0.35)) (polygon (pts {border})))')
        for i, (p, dia) in enumerate(self.drills):
            for layer in ("F.Fab", "B.Fab"):
                extra.append(f'(gr_circle (center {self.absolute(p)}) (end {self.absolute(add(p,(2.75,0)))})'
                             f' (stroke (width 0.1) (type solid)) (fill none) (layer "{layer}")'
                             f' (uuid {self.id(layer+"ring"+str(i))}))')
        extra.append(f'(gr_rect (start {self.absolute((X,Y))}) (end {self.absolute((X+55,Y+40))})'
                     f' (stroke (width 0.15) (type dash)) (fill none) (layer "F.Fab") (uuid {self.id("SOM")}))')
        need(raw.rstrip().endswith("\n)"), "pcb tail")
        write(name, raw.rstrip()[:-1] + "\n".join(extra) + "\n)")

    def install(self, c, angle=0, height=0., label=True, mark=False, length=4):
        c.draw_ref = mark
        self.placement[c.ref] = dict(rotation_ccw=angle, height_mm=height, anchor=c.mount,
                                     datum=c.package.split("_at")[0])
        self.put(c)
        if label:
            self.net_labels(c, length=length)
        return c

    def sockets(self):
        for a, b, d in self.module["mechanical"]["holes"]:
            self.hole(add((X, Y), (round(a, 3), round(b, 3))), 2.7)
        for k, count in enumerate(COUNTS):
            ref = f"J{k+1}"
            center = self.module["centers"][k]["cad"]
            rows = [p for p in self.module["pins"] if p["conn"] == ref]
            nets, pins, pads = {}, [], []
            for p in rows:
                n, local = p["md"], str(p["pin"])
                nets[local] = p["net"]
                a, b = (round(p["x_mm"]-center[0], 6), round(p["y_mm"]-center[1], 6))
                w, h = (.2, .7) if k < 2 else (.7, .2)
                pads.append(Pad(local, a, b, w, h, shape="roundrect", radius=.2))
                x = -14 if n % 2 else 14
                y = (p["pin"]-1)//2 - (count//2-1)/2
                code = p["signal"].replace("_1V8", "").replace("_3V3", "").replace("_VREF", "_VR")
                code = {78: "GPIO_VREF", 93: "FLASH_SLEEP_N", 99: "GLOBAL_EN", 224: "VREF_STATUS"}.get(n, code)
                pins.append((local, f"{n:03d}_{code[:20]}", x, y, 0 if x < 0 else 180))
            order = f"DF40HC(3.0)-{count}DS-0.4V(51)"
            body = (22.6, 3.38) if k < 2 else (3.38, 14.6)
            angle = 180 if k < 2 else 90
            c = Part(ref, f"DF40  {count}P / 3.0", order, f"DF40HC{count}_at{angle}", add((X, Y), center),
                     (0, 0), pads, nets, f"MD{100*k+1:03d}_{100*k+count}", (29+54*k, 44 if k < 2 else 34),
                     "socket", pins, (0, 0, *body), model=f"DF{count}")
            self.install(c, angle, 2.9)

    def contact(self, pin):
        k, n = divmod(pin-1, 100)
        return self.components[f"J{k+1}"].point(str(n+1))

    def pair(self, ref, top, bottom, center, angle, sheet, *, signal=None, value=None, tvs=False,
             draw=True, refpos=None):
        if ref.startswith("D"):
            key, kind = ("DPY" if tvs else "DYA"), "bidir"
            order = FAST if tvs else ESD
            text = "05U06" if tvs else "10B06"
        elif ref.startswith("C"):
            key, kind, order, text = "C0805", "capacitor", MLCC, "2u2"
        elif int(ref[1:]) <= len(POWER):
            key, kind, order, text = "R1206", "resistor", SENSE, "1R1 0.1%"
        else:
            text = value or SHUNTS[ref]
            key, kind, order = "R0805", "resistor", RES[text]
        d, w, h, bw, bh, radius, height = GEN[key]
        pads = [orient(Pad(str(i+1), s*d, 0., w, h, shape="roundrect", radius=radius), angle)
                for i, s in enumerate((-1, 1))]
        if angle % 180:
            bw, bh = bh, bw
        model = key + "_at" + str(angle)
        c = Part(ref, text, order, model, center, refpos or (0, 0), pads,
                 {"1": top, "2": bottom}, kind.upper() + "_" + model, sheet, kind, PAIR, (0, 0, bw, bh),
                 model=model)
        self.install(c, angle, height, False, bool(refpos))
        if draw:
            x, y = sheet
            for idx, n in enumerate((top, bottom)):
                if n is None:
                    self.nc(x, y + 4*idx - 2)
                else:
                    end = y - 4 + 8*idx
                    self.wire_to((x, y + 4*idx - 2), (x, end))
                    self.label(x, end, n)
        return c

    def probe(self, i, point, net, sheet, refpos=None):
        pin = Pad("1", 0, 0, 1.4, 1.4, shape="circle")
        ref = "TP" + str(i)
        part = Part(ref, net, "Exposed PCB test point", "TP140", point, refpos or (0, 0), [pin], {"1": net}, "TP",
                    sheet, "probe", [("1", "~", 0, 1, 90)], (0, 0, 1.4, 1.4))
        self.install(part, label=False, mark=bool(refpos))
        x, y = sheet
        self.wire_to((x, y+1), (x, y+3))
        self.label(x, y+3, net)
        return part

    def header(self, ref, items, center, sheet, tag, cable=False):
        length = len(items)
        gaps = 6. if cable else 2.54
        pad, drill = (3.6, 1.7) if cable else (1.8, 1.05)
        body = ((length-1)*gaps+pad+.2, pad+.2) if cable else (length*2.54, 2.54)
        bars = [Pad(str(k+1), (k-(length-1)/2)*gaps, 0., pad, pad, "thru_hole",
                    "rect" if k == 0 else "circle", (drill,)) for k in range(length)]
        pkg = "WIRE_IN" if cable else "TSW" + str(length)
        pins = [(str(i+1), title, -6 if i % 2 == 0 else 6, 2*i-(length-1), 0 if i%2 == 0 else 180)
                for i, (_, title) in enumerate(items)]
        p = Part(ref, tag, "Soldered leads" if cable else f"TSW-10{length}-07-G-S", pkg, center, (0., 0.),
                 bars, {str(i+1): n for i, (n, _) in enumerate(items)}, tag.replace(" ", "_"), sheet, "socket",
                 pins, (0, 0, *body), model="" if cable else pkg)
        return self.install(p, height=0. if cable else 8.38, length=3)

    def via_end(self, n, p, size=.6, drill=.3):
        self.via(n, p, size, drill)
        return p

    def stitch(self, a, end, width=.25, net=G, size=.6, drill=.30):
        self.trace(net, a, self.via_end(net, end, size, drill), width=width)

    def artwork(self):
        self.text((17.5, 3.1), "BENI   /   X5", 1.65)
        self.text((17.6, 6.35), "BRING-UP    P0", .95)
        self.text((69.2, 3.35), "USB2  DEV", .9)
        self.text((69.2, 5.35), "DATA ONLY", .8)
        self.text((51.4, 1.8), "RX   G   TX", .82)
        self.text((51.4, 7.3), "J5   1V8", .8)
        self.text((38.6, 2.), "J1   87   >   77", .9)
        self.text((95.3, 37.43), "J3     249   >   257", .95, 90)
        self.text((49, 76.), "EVALUATION ONLY     /     NO BATTERY     /     NOT FOR PRODUCTION", 1.)
        self.text((51., 42.), "X5   /   104032", 1.35)
        self.text((51., 45.), "3.0  STACK", .95)
        self.text((55.15, 21.85), "1", .85)
        self.text((55.45, 55.7), "101", .8)
        self.text((73.45, 53.15), "201", .8)
        self.text((49, 38), "BENI   /   RDK X5   104032", 1.8, back=True)
        self.text((49, 42), "BENCH SUPPLY ONLY", 1.1, back=True)

    def heading(self):
        for x, t in [(7, "J1    /    001-100     POWER + CONTROL"), (61, "J2    /    101-200     USB + BOOT"),
                     (115, "J3    /    201-260     AUXILIARY")]:
            self.note(x, 11.5, t, 2.1)
        self.note(7, 8.0, "BENI    /    X5    +    LPDDR4    +    eMMC      |      RDKX5MD104032", 3.)
        self.note(115, 7.7, "P0     INDEPENDENT BENCH CARRIER     /     NO CONNECTION TO THE ROBOT", 1.5)
        self.note(8, 74, "Socket pins use local numbers. The first three digits of each signal name are module numbers.", 1.45)
        self.note(8, 77, "Names on open pins are abbreviated here. See pins.csv for the full vendor names, domains and routing status.", 1.35)
        self.note(114, 56, "3.3 V reference     /     078 = 084 = 086", 1.55)
        self.note(114, 60, "088 + 090        Pull-ups and board ID only")
        self.note(114, 63, "231                      Always-on reference for FLASH_N")
        self.note(114, 66, "101                      Open for USB 2.0 device role")
        self.note(114, 69, "076 + 111        Open on this carrier")
        self.note(114, 72, "No external load on the module references.")
        self.note(114, 75, "MIPI, SD, radio, motors and the pack are outside this test.")
        self.note(7, 83, "CURRENT SHARING     /     11 feeds    |    300 mA maximum per contact", 2.05)
        self.note(7, 110, "Contact resistance and DC drop must be checked on assembled hardware before a 3 A run.", 1.5)
        self.note(7, 114, "POWER IN     /     regulated bench source only", 1.9)
        self.note(71, 114, "OBSERVATION     /     high impedance probes only", 1.9)
        self.note(7, 135, "CONTROL + STRAPS     /     normal boot with both shunts open", 1.9)
        self.note(164, 11.5, "USB 2.0     /     device mode", 2.)
        self.note(164, 47, "UART0     /     921600 Bd    |    native 1.8 V", 2.)
        self.note(164, 82, "SERVICE     /     temporary short to GND", 2.)
        self.note(164, 116, "Idle I2C4 + I2C6     /     local pull-ups only", 1.8)
