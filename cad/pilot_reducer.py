from functools import lru_cache
import math
from pilot_common import Parts, V, Part, Y, original, group
from pilot_ratio import Gear, dimensions, ref, KEY_RADIUS

O = V(0, 0, 0)
AXIS_Y = 48.


def shaft(y, last, radius, x=0., z=0.):
    return Part.makeCylinder(radius, last - y, V(x, y, z), Y)


def contour(g, y, count, internal=False, small=False):
    edges = []
    for kind, pts in g.profile(count, internal, small):
        points = [V(x, y, z) for x, z in pts]
        if kind == "arc":
            edge = Part.Arc(*points).toShape()
        elif kind == "line":
            edge = Part.makeLine(*points)
        elif kind == "involute":
            curve = Part.BSplineCurve()
            curve.interpolate(points)
            edge = curve.toShape()
        else:
            raise ValueError(kind)
        edges.append(edge)
    wire = Part.Wire(edges)
    if not wire.isClosed():
        raise ValueError("open gear profile")
    return wire


def disk(wire, length):
    return Part.Face(wire).extrude(Y * length)


def punches(y, last):
    return group(shaft(y, last, .736, *ref.xy(math.pi / 8 + i * math.pi / 2, KEY_RADIUS)) for i in range(ref.N))


@lru_cache(maxsize=2)
def stock(g=Gear()):
    dims = dimensions(g)
    y0, y1, y2, y3 = [dims[a] for a in ("y0", "y1", "y2", "y3")]
    a = disk(contour(g, y0, g.planet), y1 - y0)
    b = disk(contour(g, y2, g.step, small=True), y3 - y2)
    hub = shaft(y1, y2, dims["break_radius"])
    blank = hub.fuse(a).fuse(b).removeSplitter()
    bore = shaft(y0 - .1, y3 + .1, dims["sleeve_bore"])
    planet = blank.cut(bore)
    first, last, start = 33.62, 43.72, dims["shoulder"]
    relief = shaft(first - .1, start, g.relief)
    cutter = disk(contour(g, start - .03, g.annulus, True, True), last - start + .06)
    outer = shaft(first, last, 15.362)
    keys = punches(first - .1, last + .1)
    annulus = outer.cut(relief).cut(cutter).cut(keys).removeSplitter()
    for key, geo in (("planet", planet), ("annulus", annulus)):
        if len(geo.Solids) != 1 or not geo.isValid() or not geo.Solids[0].isClosed():
            raise ValueError(key)
    return dict(gear=planet.Solids[0], annulus=annulus.Solids[0],
                wide=a, small=b, hub=hub, bore=bore, cylinder=outer, relief=relief, tooth=cutter, keys=keys)


def yawed(s, ang):
    shape = s.copy()
    shape.rotate(O, -Y, math.degrees(ang))
    return shape


def retained(label):
    body = original(label + "_Left")
    body.translate(Y * AXIS_Y)
    return body


def assembly(g, data, hip, carrier, phase=0., journal=0.):
    sun = retained("Knee_Sun")
    result = {"Knee_Sun": yawed(sun, hip + float(g.ratio) * carrier),
              "Knee_Annulus": yawed(data["annulus"], hip)}
    for i in range(ref.N):
        a, theta = g.orientation(i, carrier)
        x, z = ref.xy(a + hip, ref.CENTER + journal)
        p = yawed(data["gear"], theta + hip + phase)
        p.translate(V(x, 0., z))
        result["Knee_Planet" + str(i + 1)] = p
    return result


def inertial(geo, density=7.85):
    if len(geo.Solids) != 1:
        raise ValueError("disconnected gear")
    one = geo.Solids[0]
    gram = density * .001 * one.Volume
    m = one.MatrixOfInertia
    return dict(volume_mm3=one.Volume, mass_g=gram, local_com_mm=list(one.CenterOfMass),
                rad2_mm2=m.A22 / one.Volume, I_kgm2=m.A22 * density * 1.e-12)


def build(hip=0., carrier=0., g=Gear()):
    if (g.sun, g.m_in, g.planet, g.ratio, g.pin_phases()) != (20, .35, 30, 6, 0):
        raise ValueError("sample requires retained sun")
    blank = stock(g)
    current = assembly(g, blank, hip, carrier)
    r = Parts("Reducer")
    r.record("layout", dict(hip_rad=hip, carrier_rad=carrier, gear=g.design(), dimensions=dimensions(g),
                            left_to_right="mirror y", key_radius=KEY_RADIUS, annulus_end_y=[33.62, 43.72],
                            original_sun="Knee_Sun_Left", motion_source="infer from fixed ring and stepped planets"))
    saved = {}
    for name, shape in current.items():
        if name == "Knee_Sun":
            title, role, color = "保留 · 二十齿太阳轮", "knee_motor", "c2a170"
        elif name == "Knee_Annulus":
            title, role, color = "一百齿内齿圈 · 四处键槽", "thigh", "84929f"
        else:
            title, role, color = "双联行星轮 " + name[-1], "planet" + name[-1], "abb5bd"
        key = name.replace("Knee_", "Rev")
        old = retained(name)
        saved[name] = dict(legacy=inertial(old), trial=inertial(shape))
        r.add(key, title, shape, "STEEL_BEARING", color, "datum" if name == "Knee_Sun" else "candidate",
              name + "_Left", role, [name + "_Left"])
    r.record("inertia", saved)
    return r
