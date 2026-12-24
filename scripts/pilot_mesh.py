from fractions import Fraction
import math
from pathlib import Path
import sys
import numpy as np
from shapely import Polygon
from shapely.affinity import rotate, translate
import z3

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cad"))
from pilot_ratio import Gear, ref, RAD, enumerate_designs, dimensions


def proof(g):
    q, p, motor, ring = z3.Reals("carrier planet sun annulus")
    solver = z3.Solver()
    solver.add(ring == 0, g.sun * (motor - q) + g.planet * (p - q) == 0,
               g.annulus * (ring - q) == g.step * (p - q), q != 0)
    if solver.check() != z3.sat:
        raise ValueError("stalled model")
    solver.push()
    solver.add(motor != 6 * q)
    wrong = str(solver.check())
    solver.pop()
    solver.add(motor == 5 * q)
    bad = str(solver.check())
    if wrong != "unsat" or bad != "unsat":
        raise ValueError("gear ratio not enforced")
    reg = z3.Solver()
    reg.add(q == 1, ring == 0, g.sun * (motor - q) + g.planet * (p - q) == 0,
            ref.ZR * (ring - q) == ref.ZP * (p - q), motor != 6 * q)
    if reg.check() != z3.sat:
        raise ValueError("legacy 80-tooth annulus must violate proposed ratio")
    return dict(nonzero_motion="sat", exclusion_of_any_other_ratio=wrong, forcing_old_ratio=bad,
                legacy_counterexample=str(reg.model()[motor]))


def polygon(s, n, internal=False, out=False):
    obj = Polygon([v for typ, pts in s.profile(n, internal, out, samples=15) for v in pts[:-1]])
    if not obj.is_valid or obj.area <= 0:
        raise ValueError(("invalid teeth", n))
    return obj


def contact_ratio(z1, z2, module, internal):
    def path(z, inside):
        rad = z * module / 2
        base = rad * math.cos(ref.ALPHA)
        tip = rad + (-1 if inside else 1) * module
        reach = math.sqrt(tip ** 2 - base ** 2) - rad * math.sin(ref.ALPHA)
        return -reach if inside else reach
    return (path(z1, False) + path(z2, internal)) / (math.pi * module * math.cos(ref.ALPHA))


def mesh(g, samples=129, journal_error=0., backlash=0., only_one=False):
    sun = polygon(g, g.sun)
    tooth = polygon(g, g.planet)
    small = polygon(g, g.step, out=True)
    annulus = polygon(g, g.annulus, True, True)
    def spin(gear, theta):
        return rotate(gear, theta, origin=(0, 0), use_radians=True)
    def render(i, angle, shift=0., delta=0.):
        a, raw = g.orientation(i, angle)
        x, z = ref.xy(a, RAD + journal_error)
        inner = translate(spin(tooth, raw + shift + delta), x, z)
        outer = translate(spin(small, raw + shift + delta), x, z)
        drive = spin(sun, angle * float(g.ratio))
        return drive, inner, outer
    tests = []
    invalid = []
    count = 1 if only_one else ref.N
    for i in range(count):
        for t in np.linspace(-.5, .5, samples) * math.tau / g.annulus:
            a, b, c = render(i, float(t), delta=backlash)
            aa = a.intersection(b).area
            bb = c.difference(annulus).area
            if max(aa, bb) > 1e-8:
                invalid.append([i, math.degrees(t), aa, bb])
            tests.append([i, math.degrees(t), a.distance(b), annulus.boundary.distance(c)])
    a, b, c = render(0, 0., math.pi / g.planet)
    return dict(samples=len(tests), planets=count, min_gap=np.min(np.asarray(tests), axis=0)[2:].tolist(),
                max_gap=np.max(np.asarray(tests), axis=0)[2:].tolist(), bad_count=len(invalid),
                half_pitch_fault_mm2=[a.intersection(b).area, c.difference(annulus).area],
                worst=max(invalid, default=None, key=lambda r: max(r[2:])), test_radial_offset_mm=journal_error,
                phase_rad=backlash, nominal_curve=tests[:samples])


def evaluate():
    g, choices = enumerate_designs()
    if g != Gear() or g.ratio != Fraction(6, 1):
        raise ValueError(("candidate changed", g))
    record = g.design()
    ratios = [contact_ratio(g.sun, g.planet, g.m_in, False),
              contact_ratio(g.step, g.annulus, g.m_out, True)]
    if min(ratios) <= 1. or min(g.walls().values()) <= 0.:
        raise ValueError((ratios, g.walls()))
    if g.step != g.planet:
        raise ValueError("combined tooth period must be recomputed")
    passed = mesh(g)
    if passed["bad_count"] or min(passed["half_pitch_fault_mm2"]) < .2:
        raise ValueError(("nominal phase", passed["worst"], passed["half_pitch_fault_mm2"]))
    stressed = []
    for d in (-.065, -.04, -.02, .02, .04, .065):
        trial = mesh(g, 49, journal_error=d, only_one=True)
        trial.pop("nominal_curve")
        stressed.append(trial)
    if min(stressed[i]["bad_count"] for i in (0, 5)) == 0:
        raise ValueError("symmetric centre error not detected")
    capacity = []
    for angle in (.10, .18, .25, .32):
        trial = mesh(g, 49, backlash=math.radians(angle), only_one=True)
        trial.pop("nominal_curve")
        capacity.append(trial)
    if not capacity[-1]["bad_count"]:
        raise ValueError("phase error not detected")
    return dict(gear=record, width=dimensions(g), comparison=choices, closure=proof(g),
                contact_ratios=ratios, nominal=passed, centre_error=stressed, phase_error=capacity,
                limits="Rigid transverse profile sample over one repeat. No tooth profile shift, preload, chamfers, bearing runout or life rating.")


if __name__ == "__main__":
    data = evaluate()
    print(data["nominal"]["min_gap"], data["contact_ratios"], data["closure"])
