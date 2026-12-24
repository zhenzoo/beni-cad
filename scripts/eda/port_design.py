from boardkit import Board, Pad, Part, add
from coupon import require


def contacts(names, edge=1, dx=6, step=2):
    return [(pin, caption, edge*dx, (i-(len(names)-1)*.5)*step, 180 if edge>0 else 0)
            for i, (pin, caption) in enumerate(names)]


def drill_four(b):
    for x in (3.5, b.width-3.5):
        for y in (3.5, b.height-3.5):
            b.hole((x, y), 2.4)
            b.exclusions.append([(x+2.85*u,y+2.85*v) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]])


def guide18(case="ok"):
    b = Board("Map18", "18 independent paths   /   PASSIVE MAPPING ONLY", 56, 38)
    labels = [str(i) for i in range(1, 19)]
    nets = {p: f"M{int(p):02}" for p in labels}
    lands = [Pad(p, (i-8.5)*.5, -1.85, .3, 1.3) for i, p in enumerate(labels)]
    lands += [Pad("", sign*6.15, 1.4, 1.8, 2.2) for sign in [-1, 1]]
    socket = b.put(Part("J1", "FH12-18S-0.5SH(55)", "FH12-18S-0.5SH(55)", "FH12_18",
                       (28, 32), (-9.3, 0), lands, nets, "ZIF18", (24, 38), "socket",
                       contacts([(n, "F"+n) for n in labels]), (0, 1.2, 13.1, 6.4), model="FH12"))
    rings = [Pad(p, (i-8.5)*2.54*(-1 if case == "reverse" else 1), 0, 1.8, 1.8, "thru_hole",
                 "rect" if p == "1" else "circle", (1.,)) for i, p in enumerate(labels)]
    pair = {p: str(19-int(p)) if case == "reverse" else p for p in labels}
    pads = b.put(Part("TP1", "18 OPEN TEST RINGS", "PCB TEST PADS", "Probe_18",
                      (28, 9.5), (-24.65, 0), rings,
                      {p: nets[pair[p]] for p in labels}, "PROBE18", (76, 38), "target",
                      contacts([(n, "T"+n) for n in labels], -1), (0, 0, 44.98, 1.8)))
    b.note(11, 8, "BENI     /     18P  -  UNPOWERED CONTACT MAPPING", 2.05)
    b.note(11, 11, "Independent point pairs. M01 through M18 are test IDs only.")
    b.note(11, 14, "J1 accepts a bottom-contact, 0.5 mm pitch, 0.30 mm test tail. Check the actual cable before fitting.")
    b.note(88, 23, "NO SOURCE", 1.75)
    b.note(88, 26, "No supply or ground plane.")
    b.note(88, 29, "No USB signal assignment.")
    b.note(88, 35, "PIN 1", 1.75)
    b.note(88, 38, "Square ring on TP1.")
    b.note(88, 41, "Follow J1 silkscreen.")
    b.note(88, 44, "Confirm both tail faces.")
    b.note(88, 50, "RECORD", 1.75)
    b.note(88, 53, "Pad ID and endpoint.")
    b.note(88, 56, "Recheck adjacent pins.")
    b.note(11, 62, "Fixture, not the original mainboard. Unknown thickness, exposed-copper length or contact orientation = STOP.")
    for p in labels:
        mate = pair[p]
        a = socket.terminal(p)[:2]
        k = pads.terminal(mate)[:2]
        if case != "omit" or p != "9":
            b.wire_to(a, k, nets[p])
        start, end = socket.point(p), pads.point(mate)
        first = (start[0], 29.0)
        second = (end[0], round(29.0-abs(end[0]-first[0]), 6))
        if case != "open" or p != "9":
            b.trace(nets[p], start, first, second, end, width=.16)
        b.text((end[0], 7.36), p, .84)
    b.text((28, 2.6), "BENI   MAP18   /   P0", 1.05)
    b.text((28, 4.6), "NO POWER   -   TEST PADS ONLY", .85)
    b.text((28, 14.6), "18 ISOLATED PATHS", .9)
    b.text((19.4, 30), "1", 1)
    b.text((36.7, 30), "18", .9)
    b.text((11.1, 33.2), "0.50 mm")
    b.text((44.5, 33.2), "0.30 mm")
    b.text((28, 18), "FPC METAL TO PCB   /   TEST ONLY", .95, back=True)
    drill_four(b)
    if case == "edge":
        b.drills[0] = ((.5, 3.5), 2.4)
    return b


USB = {"A1": "GND", "A4": "VBUS", "A5": "CC1", "A6": "DP1", "A7": "DN1", "A8": "SBU1",
       "A9": "VBUS", "A12": "GND", "B1": "GND", "B4": "VBUS", "B5": "CC2", "B6": "DP2",
       "B7": "DN2", "B8": "SBU2", "B9": "VBUS", "B12": "GND", "SH": "SHIELD"}
PAIR = [("1", "~", 0, -2, 270), ("2", "~", 0, 2, 90)]


def usb_lands(legacy=False):
    fingers = [(-3.2, ["A1", "B12"]), (-2.4, ["A4", "B9"]), (-1.75, ["B8"]), (-1.25, ["A5"]),
               (-.75, ["B7"]), (-.25, ["A6"]), (.25, ["A7"]), (.75, ["B6"]),
               (1.25, ["A8"]), (1.75, ["B5"]), (2.4, ["A9", "B4"]), (3.2, ["A12", "B1"])]
    pads = [Pad(n, x, -3.68 if legacy else -3.72, .6 if len(group)>1 else .3, 1.15,
                shape="roundrect", radius=.45 if not legacy and abs(x)>3. else .2)
            for x, group in fingers for n in group]
    for s in (-1, 1):
        pads.extend([Pad("", s*2.89, -2.605, .65, .65, "np_thru_hole", "circle", (.65,)),
                     Pad("SH", s*4.32, 1.075, 1., 1.8, "thru_hole", "oval", (.6, 1.4)),
                     Pad("SH", s*4.32, -3.105, 1., 2.1, "thru_hole", "oval", (.6, 1.7))])
    return pads


def dual(name, val, order, package, location, refxy, dims, net, style, sx, sy, reverse=False):
    dx, w, h, body_w, body_h, radius = dims
    pads = [Pad(str(i+1), s*dx*(-1 if reverse else 1), 0, w, h, shape="roundrect", radius=radius)
            for i, s in enumerate((-1, 1))]
    return Part(name, val, order, package + ("_R" if reverse else ""), location, refxy,
                pads, {"1": net, "2": "GND"}, style+"_"+package+("_R" if reverse else ""), (sx, sy), style, PAIR, (0, 0, body_w, body_h), model=package)


def probe(ref, net, point, offset, sheet):
    pad = Pad("1", 0, 0, 1.8, 1.8, "thru_hole", "circle", (1.,))
    return Part(ref, net, "PCB TEST PAD", "TP_100", point, offset, [pad], {"1": net}, "TP",
                sheet, "probe", [("1", "~", 0, 1, 90)], (0, 0, 1.8, 1.8))


def sink(case="ok"):
    b = Board("SenseC", "USB-C sink   /   5 V bench load only", 42, 36, inner_ground=True)
    b.plane_border = [(.45,.45),(41.55,.45),(41.55,35.55),(.45,35.55)]
    b.plane_gap = .40
    for x in (18.11,23.89):
        b.bottom_exclusions.append([(x+.74*u,29.72+.74*v) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]])
    nets = {k: v if v in {"CC1", "CC2", "VBUS", "GND"} else None for k, v in USB.items()}
    nets["SH"] = "GND"
    names = "A4 A9 B4 B9 A1 A12 B1 B12 SH A5 B5 A6 A7 B6 B7 A8 B8".split()
    lands = usb_lands(case == "legacy")
    if case == "pin":
        nets["A5"], nets["B5"] = nets["B5"], nets["A5"]
        lands = [Pad("A5" if p.n=="B5" else "B5", p.x, p.y, p.w, p.h, shape=p.shape, radius=p.radius)
                 if p.n in {"A5", "B5"} else p for p in lands]
    socket = b.put(Part("J1", "USB4105-GF-A", "USB4105-GF-A", "USB4105", (21, 32.325), (-6.35, 0),
                        lands, nets, "USB_C", (18, 37), "socket",
                        contacts([(n, USB[n]) for n in names]), (0, 0, 8.94, 7.35), model="GCT"))
    b.net_labels(socket, 7)
    esd = (.74, .67, .4, 1.7, .85, .125)
    rc = (.9125, 1.025, 1.4, 2.0, 1.25, .18)
    load = (1.4625, 1.125, 1.75, 3.1, 1.60, .18)
    c0805 = (.95, 1.0, 1.45, 2., 1.25, .18)
    points = ((16, 9.5), (21.8, 9.5), (27, 9.5))
    data = [("CC1", 19.75, 18), ("CC2", 22.75, 35), ("VBUS", 27, 52)]
    for i, (net, x, row) in enumerate(data, 1):
        reverse = i == 1
        sign = -1 if reverse else 1
        d = b.put(dual("D"+str(i), "TVS", "TPD1E10B06DYAR", "SOD523_DYA", (x+sign*.74, 24.5),
                       (0, -1.28), esd, net, "bidir", 53, row, reverse))
        res = (1.4625, "1k", "RC1206FR-071KL", "R_1206", 16, load) if i == 3 else (
               .9125, "510R" if i == 2 and case=="value" else "5k1", "RC0805FR-075K1L", "R_0805", 19, rc)
        offset, printed, order, package, y, dims = res
        r = b.put(dual("R"+str(i), printed, order, package, (x+sign*offset, y), (0, -1.76), dims,
                       net, "resistor", 66, row, reverse))
        tp = b.put(probe("TP"+str(i), net, points[i-1], (0, -1.85), (95, row-3)))
        high = [(43, row-2), (53, row-2), (66, row-2)]
        low = [(43, row+2), (53, row+2)]
        taps = [d.point("1")]
        grounds = [d, r]
        if i==3:
            cap = b.put(dual("C1", "2u2", "GRM21BR71E225KA73L", "C_0805", (27.95, 21.4),
                             (4.4, 0), c0805, net, "capacitor", 79, row))
            high.append((79, row-2))
            low.extend([(66, row+2), (79, row+2), (95, row+2)])
            grounds.append(cap)
            taps.append(cap.point("1"))
        else:
            low.append((66, row+2))
        high.append((95, row-2))
        b.bus(net, high)
        b.bus("GND", low)
        for component in grounds:
            p = component.point("2")
            via = add(p, (sign*(1.25 if component != d else .94), 0))
            b.trace("GND", p, via, width=.36)
            b.via("GND", via)
        dest = tp.point("1")
        if i<3:
            key = "A5" if (i==1) != (case=="pin") else "B5"
            b.trace(net, socket.point(key), d.point("1"))
            b.trace(net, d.point("1"), r.point("1"), (x, 15.), (dest[0], 15.-abs(x-dest[0])), dest)
        else:
            b.trace(net, socket.point("A9"), (23.4, 27.4), (23.7, 27.1), (26., 27.1),
                    (27., 26.1), *taps, r.point("1"), dest, width=.32)
        b.text((dest[0], 11.56), net, .87)
    b.put(probe("TP4", "GND", (10., 9.5), (0., -1.85), (95, 53)))
    b.text((10., 11.56), "GND", .87)
    b.trace("VBUS", socket.point("A4"), (18.6, 29.09), (20.155, 30.645),
            (21.845, 30.645), (23.4, 29.09), socket.point("A9"), width=.25)
    for sign in (-1, 1):
        gnd = socket.point("A1" if sign == -1 else "A12")
        b.trace("GND", gnd, (gnd[0]+sign*.545, 28.645), (21+sign*4.32, 29.22), width=.34)
    if case == "short":
        b.trace("CC1", (19.75, 19), (22.75, 19))
    if case == "open":
        b.legs = [r for r in b.legs if not (r[0]=="CC2" and r[1]==socket.point("B5"))]
    b.note(10, 8, "BENI    /    USB-C     ATTACH + 5 V SENSE", 2.05)
    b.note(10, 11, "Isolated test board. No battery, PD controller, data connection or power output.")
    b.note(10, 60, "D1 / D2 / D3  -  TPD1E10B06DYAR to ground. Input protection requires a separate transient test.")
    b.note(10, 63, "R1 / R2  -  5.1 k, 1%.     R3  -  1 k, 1%.     C1  -  2.2 uF, 25 V.     TP4  -  common probe return.")
    b.note(43, 14, "A5    /    CC1")
    b.note(43, 31, "B5    /    CC2")
    b.note(43, 48, "A4 + A9 + B4 + B9    /    BUS")
    b.text((21, 2.8), "BENI   SENSE-C   /   P0", 1.12)
    b.text((21, 5.), "5V   BENCH ONLY", .92)
    b.text((7.2, 19), "NO PD", .91)
    b.text((7.2, 21.2), "NO DATA", .91)
    b.text((34.25, 24.5), "TVS", .89)
    b.text((21, 19), "5V LOAD   -   NOT A CHARGER", 1, back=True)
    drill_four(b)
    return b
