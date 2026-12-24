import argparse
import json
import math
from pathlib import Path

from boardkit import Pad, Part, add
from x5_carrier import Carrier, G, POWER, VIN, X, Y, orient
from x5_pinout import GROUNDS, need

BACK = "B.Cu"


def returns(b):
    handled = {245, 247, 219, 223, 229, 225, 227}
    for n in GROUNDS:
        if n in handled:
            continue
        p = b.contact(n)
        d = 1. if n % 2 == 0 else -1.
        step = (0, d) if n <= 200 else (-d, 0.)
        if n == 66:
            b.stitch(p, add(p, (0, 1.78)), .17)
        elif n == 60:
            b.trace(G, p, (43.2, 27.05), (43.52, 27.37), (43.52, 27.6), width=.17)
            b.via_end(G, (43.52, 27.6))
        elif n == 107:
            b.trace(G, p, (53.6, 56.93), (53.22, 56.55), (53.12, 56.55), width=.17)
            b.via_end(G, (53.12, 56.55))
        elif n == 162:
            b.trace(G, p, (42.8, 61.10), (42.45, 61.45), (42.3, 61.45), width=.17)
            b.via_end(G, (42.3, 61.45))
        elif n == 259:
            b.trace(G, p, add(p, (.53, 0)), add(p, (.97, -.44)), width=.17)
            b.via_end(G, add(p, (.97, -.44)))
        elif n in {235, 214}:
            delta, rise, flat = {235: (.93, -.16, .5),
                                 214: (-1.03, .31, -.5)}[n]
            q = add(p, (delta, rise))
            if rise:
                b.trace(G, p, add(p, (flat, 0)), add(p, (flat + math.copysign(abs(rise), flat), rise)), q, width=.16)
            else:
                b.trace(G, p, q, width=.16)
            b.via_end(G, q)
        elif n == 226:
            b.trace(G, p, add(p, (-.53, 0)), add(p, (-.85, -.32)), width=.17)
            b.via_end(G, add(p, (-.85, -.32)))
        else:
            b.stitch(p, add(p, step), .18)
    b.trace(G, b.contact(229), (74.684, 42.229), (74.864, 42.049), (75.304, 42.049), width=.155)
    b.via_end(G, (75.304, 42.049))
    b.trace(G, b.contact(223), (73.994, 43.429), (74.565, 44.), (74.744, 44.), width=.155)
    b.trace(G, b.contact(219), (74.515, 44.229), (74.744, 44.), width=.16)
    b.via_end(G, (74.744, 44.))
    pair = (74.444, 38.829)
    for n in (245, 247):
        p = b.contact(n)
        b.trace(G, p, add(p, (.72, 0)), pair, width=.17)
    b.via_end(G, pair)


FEED_MM = {77: .33, 79: .33, 81: .30, 83: .30, 85: .33, 87: .33,
           249: .32, 251: .28, 253: .24, 255: .27, 257: .28}


def branches(b, widen):
    for index, md in enumerate(POWER):
        u, v = p = b.contact(md)
        horizontal = md > 200
        first = 6 if horizontal else 0
        size = 5 if horizontal else 6
        i = index - first
        n = index + 1
        bank = [b.contact(t)[1 if horizontal else 0] for t in POWER[first:first+size]]
        mid = (min(bank) + max(bank))/2
        cross = v if horizontal else u
        place = round(mid + ((size-1)*.5 - i)*3.2, 6)
        offset = place - cross
        straight = (1.43 if horizontal else .91) + .32 * min(i, size-i-1)
        name = f"P{md}"
        sx = 12 + index*13
        def pos(a, d):
            xy = (u+d, a) if horizontal else (a, v-d)
            return tuple(round(val, 6) for val in xy)
        r = b.pair(f"R{n}", VIN, name, pos(place, 14.75), 180 if horizontal else 270, (sx, 91), draw=False)
        c = b.pair(f"C{n}", name, G, pos(place-.45, 9.5), 0 if horizontal else 90, (sx, 101), draw=False)
        b.stitch(r.point("1"), pos(place, 17.65), .7, VIN, .8, .4)
        b.stitch(c.point("2"), pos(place-.45, 11.65), .45)
        points = [p, pos(cross, straight)]
        if abs(offset) > .001:
            points.append(pos(place, straight + abs(offset)))
        tap = pos(place, 8.55)
        points.append(tap)
        if widen:
            a, end = points[1:3]
            t = .56/math.dist(a, end)
            join = tuple(round(x+t*(y-x), 6) for x, y in zip(a, end))
            b.trace(name, p, a, width=.18)
            b.trace(name, a, join, width=.218)
            b.trace(name, join, *points[2:], width=FEED_MM[md])
        else:
            b.trace(name, *points, width=.18)
        b.trace(name, tap, c.point("1"), width=.4)
        b.trace(name, tap, pos(place+.8, 9.35), pos(place+.8, 12.4875), r.point("2"), width=.37)
        b.wire_to((sx, 87), (sx, 89))
        b.wire_to((sx, 93), (sx, 96))
        b.wire_to((sx, 96), (sx, 99))
        b.label(sx, 96, name)
        b.wire_to((sx, 103), (sx, 106))
        b.monitor[md] = dict(resistor=r.ref, capacitor=c.ref, power_via=pos(place, 17.65),
                             ground_via=pos(place-.45, 11.65), tap=tap, line=name)
    for y, net in [(87, VIN), (106, G)]:
        b.bus(net, [(12+13*j, y) for j in range(11)])


def supply(b):
    j = b.header("J8", [(VIN, "5V IN"), (G, "GND")], (82., 12.), (22, 124), "Bench", True)
    b.text((82., 3.7), "J8   BENCH", 1.22)
    b.text((79., 5.65), "+5V", .95)
    b.text((85., 5.65), "GND", .95)
    b.text((82, 21.3), "NO PACK", .87)
    b.text((49., 72.), "J8   5 V CLASS    /    CHECK VOLTAGE WINDOW BEFORE POWER", .88)
    for i, (xx, sx) in enumerate([(79., 40), (85., 50)], 12):
        c = b.pair("C"+str(i), VIN, G, (xx, 16.2), 0, (sx, 124))
        b.stitch(c.point("1"), (xx-.95, 17.55), .6, VIN, .8, .4)
        b.stitch(c.point("2"), (xx+.95, 17.55), .6, G, .8, .4)
    d = b.pair("D8", VIN, G, (82., 8.3), 0, (60, 124))
    b.trace(VIN, j.point("1"), (79., 9.6), (80.3, 8.3), d.point("1"), width=.4)
    b.trace(G, j.point("2"), (85., 9.6), (83.7, 8.3), d.point("2"), width=.4)
    b.probe(6, (30., 68.7), G, (137, 123))
    b.stitch((30., 68.7), (30., 67.2), .4)
    b.text((30., 70.35), "G", .86)
    b.probe(7, (25., 68.7), VIN, (127, 123))
    b.stitch((25., 68.7), (25., 67.2), .4, VIN)
    b.text((25., 70.35), "IN", .86)


def usb(b, width):
    cx, cy = 59.875, 2.65
    lands = [Pad(str(i+1), .65*(i-2), -1.45, .4, 1.4) for i in range(5)]
    for sign in (-1, 1):
        lands += [Pad("SH", 3.575*sign, 1.2, 1.05, 1.90, "thru_hole", "oval", (.45, 1.25)),
                  Pad("SH", 2.32*sign, -1.03, 1.15, 1.45),
                  Pad("SH", 1.125*sign, 1.2, 1.75, 1.90)]
    nets = {"1": "VBUS_PC", "2": "USB_DN", "3": "USB_DP", "4": None, "5": G, "SH": G}
    pins = [(n, label, -6 if i < 3 else 6, 2*(i % 3 - 1), 0 if i < 3 else 180)
            for i, (n, label) in enumerate(zip(nets, ("VBUS", "D-", "D+", "ID", "GND", "CASE")))]
    usb = Part("J4", "USB3076", "USB3076-30-A", "USB3076_at180", (cx, cy), (0, 0),
               [orient(pad, 180) for pad in lands], nets, "USB3076", (191, 21), "socket", pins,
               (0, -.525, 7.4, 5.55), model="USB3076")
    b.install(usb, 180, 2.35, length=5)
    b.trace(G, (56.30, 1.45), (63.45, 1.45), width=.6)
    for side in (-1, 1):
        x = cx + 2.32*side
        b.trace(G, (x, 3.68), (x, 1.45), width=.45)
    b.trace(G, usb.point("5"), (57.555, 4.1), (57.555, 3.68), width=.35)
    b.stitch((57.555, 3.68), (56.405, 3.68), .35)
    b.stitch((62.195, 3.68), (63.345, 3.68), .35)
    for side, n, pad, dref, sx in ((1, 103, "2", "D1", 183), (-1, 105, "3", "D2", 197)):
        net = nets[pad]
        a = 54.2 + .2*side
        mid = 60.2 + .2*side
        es = 60.2 + .49*side
        q = usb.point(pad)
        y = round(53.5 + side*.2*(math.sqrt(2)-1), 6)
        pts = [b.contact(n), (a, y), (mid, y-6.), (mid, 8.), (es, 7.71), (es, 6.54),
               (es, 5.6), (q[0], 5.435), q]
        b.trace(net, *pts, width=width)
        diode = b.pair(dref, net, G, (es + .35*side, 6.54), 0 if side == 1 else 180, (sx, 34), tvs=True)
        b.stitch(diode.point("2"), (es + 1.37*side, 6.54), .24)
        b.lines[net] = pts
    vp = usb.point("1")
    d = b.pair("D3", "VBUS_PC", G, (64.4, 6.2), 0, (169, 34))
    r = b.pair("R25", "VBUS_PC", G, (64.5725, 8.8), 0, (211, 34))
    b.trace("VBUS_PC", vp, (vp[0], 5.04), (63.26, 5.04), (63.66, 5.44), d.point("1"), r.point("1"), width=.23)
    b.trace(G, d.point("2"), (65.14, 7.), (65.485, 7.345), r.point("2"), width=.3)
    b.stitch(d.point("2"), (66.04, 6.2))
    b.note(164, 41, "VBUS_PC is isolated from VIN5. D1 and D2 sit in the pair. No test stubs.", 1.35)
    b.note(164, 44, "Xmodem via J5 followed by Fastboot via J4 requires a compatible vendor image.")


def uart(b):
    j = b.header("J5", [("PC_TX", "RX"), (G, "GND"), ("PC_RX", "TX")], (51.4, 4.7),
                 (191, 54), "UART0")
    for i, (n, s, pin, xx) in enumerate(((68, -1, "1", 48.86), (64, 1, "3", 53.94))):
        rx = ("RX18", "TX18")[i]
        wire = ("PC_TX", "PC_RX")[i]
        d = b.pair("D" + str(4+i), wire, G, (xx-.74*s, 9.6), 180 if s == 1 else 0,
                   (172+36*i, 64))
        r = b.pair("R" + str(23+i), wire, rx, (xx, 12.4), 270, (172+36*i, 74))
        b.stitch(d.point("2"), (xx-1.48*s, 10.55))
        b.trace(wire, j.point(pin), d.point("1"), r.point("1"))
        lead = r.point("2")
        via = (xx, 14.6)
        b.stitch(lead, via, .22, rx)
        x, y = b.contact(n)
        a = (x+.2*s, 27.60)
        b.trace(rx, (x, y), (x, 27.04), (a[0], 27.24), a, width=.17)
        b.via_end(rx, a)
        turn = [(41.4, 19.3), (46.1, 14.6)] if s < 0 else [(42.6, 20.9), (46.9, 16.6), (51.94, 16.6)]
        b.trace(rx, a, *turn, via, side=BACK)
    b.note(187, 64, "Module TX to host RX", 1.25)
    b.note(187, 67, "Module RX to host TX", 1.25)
    b.note(187, 70, "GND is pin 2. No power pin.", 1.25)
    b.note(187, 73, "No drive while unpowered.", 1.25)


def controls(b):
    j = b.header("J6", [("SHUNT_BOOT", "LOW"), (G, "GND")], (9.27, 17.2), (183, 89), "FLASH")
    f = b.pair("R14", "FLASH_N", "SHUNT_BOOT", (12.8, 14.), 180, (182, 100))
    d = b.pair("D6", "SHUNT_BOOT", G, (7.26, 14.), 180, (168, 100))
    b.trace("SHUNT_BOOT", j.point("1"), d.point("1"), f.point("2"), width=.22)
    b.stitch(d.point("2"), (5.65, 14.))
    up = b.pair("R15", "AON18", "FLASH_N", (16., 14.9125), 90, (196, 100))
    b.trace("FLASH_N", f.point("1"), up.point("2"), (18.2, 14.))
    b.via_end("FLASH_N", (18.2, 14.))
    b.trace("FLASH_N", (18.2, 14.), (28.02, 14.), (36.4, 22.38), side=BACK)
    b.stitch(b.contact(93), (36.4, 22.38), .18, "FLASH_N")
    b.stitch(up.point("1"), (16., 17.2), .2, "AON18")
    b.trace("AON18", b.contact(231), (74.0, 41.829), (74.17, 41.659), (74.444, 41.659), width=.16)
    b.via_end("AON18", (74.444, 41.659))
    b.trace("AON18", (74.444, 41.659), (70.63, 41.659), (59.771, 30.8), (22., 30.8), (16., 24.8), (16., 17.2), side=BACK)
    b.text((9.27, 20.), "J6   FLASH", .9)
    b.text((9.27, 22.1), "OPEN TO RUN", .82)
    o = b.header("J7", [("SHUNT_RST", "LOW"), (G, "GND")], (9.27, 41.),
                 (209, 89), "RESET")
    rc = b.pair("R13", "RESET_N", "SHUNT_RST", (13., 37.6), 180, (210, 100))
    dd = b.pair("D7", "SHUNT_RST", G, (7.26, 37.6), 180, (210, 110))
    b.trace("SHUNT_RST", o.point("1"), dd.point("1"), rc.point("2"))
    b.stitch(dd.point("2"), (5.65, 37.6))
    b.trace("RESET_N", b.contact(92), (36.8, 29.4), (28.6, 37.6), rc.point("1"), width=.17)
    b.text((9.27, 43.9), "J7   RESET", .9)
    b.text((9.27, 46.), "OPEN TO RUN", .82)
    p = b.probe(1, (27.4, 17.6), "GLOBAL_EN", (77, 123))
    b.trace("GLOBAL_EN", b.contact(99), (35.2, 22.46), (30.34, 17.6), p.point("1"), width=.18)
    b.text((27.4, 15.74), "EN 5V", .86)
    t = b.probe(2, (15., 30.), "RESET_OUT", (87, 123))
    b.trace("RESET_OUT", b.contact(100), (35.2, 27.03), (32.23, 30.), t.point("1"), width=.18)
    b.text((14.8, 28.3), "RST OUT", .86)
    q = b.pair("R12", "BOOT", G, (44.1125, 65.), 0, (13, 144))
    b.trace("BOOT", b.contact(160), q.point("1"), width=.18)
    b.stitch(q.point("2"), (46.3, 65.))
    tp = b.probe(5, (43.2, 68.7), "BOOT", (117, 123))
    b.trace("BOOT", q.point("1"), tp.point("1"))
    b.text((43.2, 70.3), "EMMC", .86)
    b.note(7, 152, "160   /   4.7 k to ground selects eMMC. Floating selects NAND. Never bond directly to ground.")
    b.note(7, 155, "J6 asserts flash at startup. J7 asserts reset. Remove both shunts for normal operation.")
    b.note(7, 158, "Power down before connecting the module. Capture boot pins, rail transients and reset before enabling TX.")


def reference(b):
    for pins, net, tie in [([78, 84, 86], "REF33", 27.55), ([88, 90], "REF18", 27.94)]:
        both = []
        for md in pins:
            p = b.contact(md)
            a = (p[0], tie)
            b.trace(net, p, a, width=.17)
            both.append(a)
        b.trace(net, *both, width=.17)
    t = b.probe(3, (35.2, 68.7), "REF33", (97, 123))
    b.text((35.2, 70.35), "3V3", .86)
    b.trace("REF33", (39.6, 27.55), (39.6, 29.8), (44., 34.2), (44., 37.5))
    b.via_end("REF33", (44., 37.5))
    b.trace("REF33", (44., 37.5), (41.8, 37.5), (32.6, 46.7), (32.6, 64.75), (35.2, 67.35), side=BACK)
    b.stitch(t.point("1"), (35.2, 67.35), .2, "REF33")
    b.trace("REF18", (37.2, 27.94), (37.2, 30.9), (42.3, 36.), (42.3, 40.1))
    b.via_end("REF18", (42.3, 40.1))
    b.trace("REF18", (42.3, 40.1), (58.3, 40.1), (62.8, 44.6), width=.2, side=BACK)
    v = b.probe(4, (61.45, 68.7), "REF18", (107, 123))
    b.text((61.45, 70.35), "1V8", .86)
    b.stitch(v.point("1"), (61.45, 67.35), .2, "REF18")
    b.trace("REF18", (62.8, 44.6), (62.8, 56.), (61.45, 57.35), (61.45, 67.35), side=BACK)
    opt = b.pair("R16", "VSEL", "REF18", (65., 43.429), 180, (32, 144))
    high = b.pair("R17", "REF18", "BOARD_ID", (65., 46.), 0, (51, 144))
    low = b.pair("R18", G, "BOARD_ID", (65., 48.6), 0, (70, 144))
    b.trace("VSEL", b.contact(224), opt.point("1"), width=.18)
    b.via_end("REF18", (62.8, 44.6))
    b.trace("REF18", opt.point("2"), (64.0875, 44.6), high.point("1"))
    b.trace("REF18", (62.8, 44.6), (64.0875, 44.6))
    b.trace("BOARD_ID", b.contact(216), (69., 45.029), (68.029, 46.), high.point("2"), low.point("2"), width=.18)
    b.stitch(low.point("1"), (63.95, 49.83))
    b.note(84, 141, "R16 reports the fixed 3.3 V selection in the 1.8 V domain.")
    b.note(84, 145, "R17 / R18 encode 0.9 V for the custom carrier.")
    b.note(84, 148, "Check the carrier code against the BSP before boot.")
    b.trace("REF18", (62.8, 56.), (83.15, 56.), (85.8, 53.35), side=BACK)
    b.via_end("REF18", (85.8, 53.35))
    refs = []
    for idx, (n, label, x, y) in enumerate([(243, "SCL6", 75.194, 39.429), (241, "SDA6", 74.424, 40.029),
                                           (227, "SCL4", 74.604, 42.8), (225, "SDA4", 75.304, 43.365)]):
        p = b.contact(n)
        b.via_end(label, (x, y))
        if y != p[1]:
            turn = {227: 74.115, 225: 74.055}.get(n, 74.105)
            b.trace(label, p, (turn, p[1]), (turn+(y-p[1]), y), (x, y), width=.155)
        else:
            b.trace(label, p, (x, y), width=.165)
        at = 46. + 2.45*idx
        r = b.pair(f"R{19+idx}", label, "REF18", (83., at), 0, (170+idx*14, 126))
        b.stitch(r.point("1"), (80.75, at), .20, label)
        lane = 79.55 - idx*.73
        b.trace(label, (x, y), (lane-1.5, y), (lane, y+1.5), (lane, at-80.75+lane), (80.75, at),
                width=.17, side=BACK)
        refs.append(r.point("2"))
    b.trace("REF18", *refs, (85.8, 53.35))
    b.note(164, 136, "Camera sensors and flexes are absent here.")
    b.note(164, 139, "Do not connect unverified contacts or inject external pull-ups.")


def create(profile, width=.165, widen=True):
    b = Carrier(profile)
    b.heading()
    returns(b)
    branches(b, widen)
    supply(b)
    usb(b, width)
    uart(b)
    controls(b)
    reference(b)
    b.artwork()
    need({n for n in b.monitor} == set(POWER), "feed allocation")
    return b


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("profile", type=Path)
    ap.add_argument("output", type=Path)
    a = ap.parse_args()
    board = create(json.loads(a.profile.read_bytes()))
    board.save(a.output)
    print(len(board.components), len(board.legs), len(board.vias))
