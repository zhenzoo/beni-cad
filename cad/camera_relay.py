from dataclasses import dataclass, asdict
from math import log, exp
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"blender"), str(ROOT/"cad")]
from shot_design import View, ease


@dataclass(frozen=True)
class Step:
    name: str
    j: int
    clock: float
    view: View
    faces: tuple = ()
    weight: float = 0.
    lift: float = 0.
    sink: float = 0.
    light: tuple = ()

    def raw(self):
        return asdict(self)


def monotone(t, points):
    if t <= points[0][0]:
        return points[0][1]
    if t >= points[-1][0]:
        return points[-1][1]
    intervals = [q[0]-p[0] for p, q in zip(points, points[1:])]
    slopes = [(q[1]-p[1])/h for p, q, h in zip(points, points[1:], intervals)]
    def slope(i):
        if not 0 < i < len(points)-1:
            return 0.
        a, b = slopes[i-1], slopes[i]
        if a*b <= 0.:
            return 0.
        w, v = 2*intervals[i]+intervals[i-1], intervals[i]+2*intervals[i-1]
        return (w+v)/(w/a+v/b)
    i = next(i for i, p in enumerate(points[1:]) if t <= p[0])
    h = intervals[i]
    u = (t-points[i][0])/h
    return points[i][1] + u*u*(3.-2.*u)*(points[i+1][1]-points[i][1]) + h*u*(1.-u)*((1.-u)*slope(i)-u*slope(i+1))


def route(t, keys):
    params = [(k, (v.az, v.elevation, *v.target, log(v.height_mm), v.u, v.v, v.lens)) for k, v in keys]
    a, e, x, y, z, h, u, v, mm = (monotone(t, [(k, values[i]) for k, values in params]) for i in range(9))
    return View(a, e, (x, y, z), exp(h), u, v, mm)


def reveal(keys, t):
    face = keys[0]
    for lo, hi, end in keys[1:]:
        if t <= lo:
            return (face,), 0.
        if t < hi:
            return (face, end), ease(t, lo, hi)
        face = end
    return (face,), 0.


def jobs(sequence):
    for s in sequence:
        for side, face in enumerate(s.faces):
            yield s, side, face


def label(s, side):
    return s.name + "_" + str(s.j).zfill(4) + "_" + str(side)
