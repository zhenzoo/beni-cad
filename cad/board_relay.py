from dataclasses import replace
from functools import lru_cache
from camera_relay import Step, View, route, ease, reveal
from card_camera import at, where, move

FILL = {
    "front": (27., -1.03, -1.12, .523, -.65),
    "low": (89., -.84, -.43, -.74, -.65),
    "sensor": (36., .991, -.87, .937, -.38),
    "socket": (89., -.84, -.43, -.74, -.39),
    "stack": (36., 1.37, -.21, .864, -.65),
}


def light(row):
    if row.sub == "sensor":
        return "sensor" if row.view.az <= 100 else "socket"
    if row.view.elevation < -5:
        return "low"
    return "stack" if row.sub == "stack" else "front"


def transfer(record, step, layer):
    if layer == "sensor.link":
        return move() if record["motion"] in ("card_Sensor", "card_ISP", "ribbon_Image") else None
    state = at(452 if layer == "stack" else 420)
    state.spread, state.sink, state.sub = step.lift, step.sink, layer
    return where(record, state)


@lru_cache(None)
def program():
    shots = []
    def take(lo, hi, linger=0, still=None):
        for k in range(lo, hi+1):
            for _ in range(1 + (linger if k == (hi if still is None else still) else 0)):
                shots.append(Step("card", k, float(k), at(k).view))

    def travel(name, start, end, n, mid, layers, lamps=None, lift=None, sink=0., unroll=0.):
        old, new = at(start), at(end)
        keys = [(0, old.view), *mid, (n, replace(new.view, az=new.view.az+unroll))]
        if lamps is None:
            lamps = (light(old), (0, n, light(new)))
        for j in range(1, n):
            cam = route(j, keys)
            sides, mix = reveal(layers, j)
            sources, ratio = reveal(lamps, j)
            fill = tuple(a+(b-a)*ratio for a,b in zip(FILL[sources[0]], FILL[sources[-1]]))
            height = old.spread if lift is None else lift(j)
            shots.append(Step(name, j, start+(end-start)*j/n, cam, sides, mix, height, sink, fill))

    take(45, 72, 9, 66)
    travel("turn", 72, 94, 45, [(22, View(89., 9., (40., 0., 69.), 37., 1160., 537., 101.))],
           ("sensor",), ("sensor", (14, 31, "socket")))
    take(94, 110, 16, 102)
    travel("ribbon", 110, 111, 75, [
        (24, View(232., 24., (31., 0., 68.), 53., 1200., 548., 91.)),
        (43, View(281., 33., (12., 0., 66.), 75., 1158., 550., 85.)),
        (58, View(327., 40., (1., 0., 65.9), 71., 1166., 542., 81.))],
        ("sensor", (14, 29, "sensor.link"), (45, 64, "isp")), ("socket", (9, 47, "front")), unroll=360.)
    take(111, 146, 12, 140)
    take(147, 163, 10)
    take(164, 198, 12, 191)
    travel("slot", 198, 199, 72, [
        (18, View(2., 65., (-14., .2, 66.), 44., 1160., 519., 94.)),
        (37, View(75., 43., (-21., 1., 66.5), 65., 1126., 508., 89.)),
        (56, View(158., 8., (-28., 4.1, 68.), 42., 1110., 528., 90.))],
        ("foil", (0, 16, "isp"), (41, 59, "bridge")), ("front", (51, 71, "low")))
    take(199, 229, 10, 214)
    take(230, 262, 8, 241)
    travel("under", 262, 263, 61, [
        (15, View(164., -1., (-29., 5., 79.8), 32., 1120., 522., 91.)),
        (31, View(112., -11., (-22., 4., 80.), 68., 1190., 527., 88.)),
        (46, View(49., -30., (-21., 4.5, 80.), 58., 1195., 530., 86.))],
        ("bridge", (17, 34, "cpu")), ("front", (15, 42, "low")))
    take(263, 300, 11, 289)
    travel("over", 300, 347, 66, [
        (32, View(0., -2., (-8., 0., 81.), 60., 1200., 542., 127.))],
        ("cpu",), ("low", (24, 45, "front")))
    take(347, 356, 16, 351)
    travel("soc", 356, 357, 26, [
        (11, View(-5., 81., (-11.4, .9, 81.), 53., 1163., 568., 119.))],
        ("cpu",))
    take(357, 402, 7, 395)
    travel("dram", 402, 403, 51, [
        (14, View(-6., 78., (-8.2, -5.7, 81.9), 33., 1144., 525., 111.)),
        (32, View(-14., 71., (-8.55, -15.7, 82.1), 29., 1147., 528., 106.))],
        ("cpu",))
    take(403, 451, 8, 440)
    travel("seat", 451, 452, 55, [
        (15, View(-67., 30., (-9., -16.35, 82.), 16., 1153., 524., 112.)),
        (34, View(-46., 51., (-8., -9., 81.), 43., 1115., 525., 105.))],
        ("bga", (32, 50, "stack")), ("front", (30, 52, "stack")),
        lift=lambda j: 1.-ease(j, 1, 21), sink=1.)
    take(452, 479, 8, 477)
    return tuple(shots)


def verify():
    from math import dist
    seq = program()
    x5, mem = (-8., 1.31, 82.76), (-8.30559, -15.5096, 82.477)
    joint = {}
    jumps = []
    for i, s in enumerate(seq):
        if len(s.faces) > 2 or not 0. <= s.weight <= 1.:
            raise ValueError((s.name, s.j))
        if i:
            a = seq[i-1]
            az = abs((s.view.az-a.view.az+180.) % 360.-180.)
            el = abs(s.view.elevation-a.view.elevation)
            shift = dist(s.view.target, a.view.target)
            ratio = max(a.view.height_mm/s.view.height_mm, s.view.height_mm/a.view.height_mm)
            if max(az, el) > 9. or shift > 5. or ratio > 1.145:
                jumps.append((s.name, s.j, az, el, shift, ratio))
        if s.name == "dram":
            soc, ram = s.view.project(x5), s.view.project(mem)
            if ram[0] >= soc[0]:
                raise ValueError("memory side")
            if 12 <= s.j <= 20:
                for p, rx, ry in ((x5, 7.883, 7.883), (mem, 7.133, 4.883)):
                    for sx in (-rx, rx):
                        for sy in (-ry, ry):
                            u, v = s.view.project((p[0]+sx, p[1]+sy, p[2]))
                            if not 535 < u < 1900 or not 110 < v < 1000:
                                raise ValueError(("chip edges", s.j, u, v))
            if s.j <= 26 and not (430 < ram[0] < 1400 and 860 < soc[0] < 1860):
                raise ValueError(("lost context", s.j, ram, soc))
            if s.j in (1, 14, 32, 50):
                joint[s.j] = [soc, ram]
    if jumps:
        raise ValueError(jumps[:5])
    if not joint or seq[-1].j != 479:
        raise ValueError("missing reveal")
    return joint
