from dataclasses import asdict, dataclass
from fractions import Fraction
from itertools import product
import math
import axis_ratio as ref

RAD = ref.CENTER
SIDE = 15.417 - .736
PIN_CLEAR = ref.BEARING + .008
RELIEF = .12
KEY_RADIUS = 15.417
SPACE = .40
SPLIT = .20
MODULES = (.15, .18, .20, .225, .25, .30, .35, .40, .45, .50, .55, .60, .65, .70, .75, .80)
TABULAR = {20: .30769, 28: .34790, 30: .35510, 38: .37727, 45: .39093}


@dataclass(frozen=True)
class Gear:
    sun: int = ref.ZS
    planet: int = ref.ZP
    step: int = 30
    annulus: int = 100
    m_in: float = ref.M
    m_out: float = .25

    @property
    def ratio(self):
        return 1 + Fraction(self.annulus * self.planet, self.sun * self.step)

    @property
    def radii(self):
        return (self.sun * self.m_in / 2, self.planet * self.m_in / 2,
                self.step * self.m_out / 2, self.annulus * self.m_out / 2)

    @property
    def relief(self):
        return RAD + self.radii[1] + self.m_in + RELIEF

    def orientation(self, i, angle=0.):
        arm = i * math.tau / ref.N
        theta = arm + math.pi + (self.sun * arm - math.pi) / self.planet
        return arm + angle, theta + angle * (1 - self.annulus / self.step)

    def walls(self):
        sun, p, q, ann = self.radii
        return dict(shaft=sun - 1.25 * self.m_in - ref.BORE,
                    journal=min(p - 1.25 * self.m_in, q - 1.25 * self.m_out) - PIN_CLEAR,
                    between=RAD * math.sqrt(2.) - 2. * max(p + self.m_in, q + self.m_out),
                    key_relief=SIDE - self.relief, key_tooth=SIDE - (ann + 1.25 * self.m_out),
                    output_plate=ann - self.m_out - 11.53, sun_to_step=RAD - (sun + self.m_in) - (q + self.m_out))

    def profile(self, teeth, internal=False, output=False, samples=14, clearance=ref.B):
        factor = (self.m_out if output else self.m_in) / ref.M
        phase = math.pi / teeth if internal else 0.
        for kind, points in ref.profile(teeth, internal, samples, phase, clear=clearance / factor):
            yield kind, [(a * factor, b * factor) for a, b in points]

    def pin_phases(self):
        return (self.annulus * self.planet + self.sun * self.step) % (ref.N * math.gcd(self.planet, self.step))

    def design(self):
        return dict(**asdict(self), ratio=float(self.ratio), radius_mm=self.radii, centre_mm=RAD, planet_count=ref.N,
                    shaft_bore_mm=2 * ref.BORE, pressure_deg=math.degrees(ref.ALPHA),
                    backlash_target_mm=ref.B, phase_remainder=self.pin_phases(), reserve_mm=self.walls())


def bending(g, width1, width2, torque=1., efficiency=.911, load_paths=4):
    a, b, c, _ = g.radii
    forces = [abs(torque) * 1.e3 / (load_paths * efficiency * float(g.ratio) * a)]
    forces.append(forces[0] * b / c)
    coeff = (TABULAR[min(g.sun, g.planet)], TABULAR[g.step])
    stress = [f / (m * w * y) for f, m, w, y in zip(forces, (g.m_in, g.m_out), (width1, width2), coeff)]
    return dict(tangential_N=forces, factor=coeff, lewis_MPa=stress, peak_MPa=max(stress))


def optimize_width(g):
    candidates = []
    for tick in range(10, 121):
        w1 = tick * .05
        w2 = ref.FACE - SPACE - w1
        if w2 < .5:
            continue
        q = bending(g, w1, w2)
        candidates.append((q["peak_MPa"], w1, w2, q))
    best, a, b, q = min(candidates)
    mid = .5 * (ref.FACE - SPACE)
    return dict(input_mm=round(a, 6), output_mm=round(b, 6), transition_mm=SPACE,
                states=len(candidates), at_1Nm=q, equal_width_at_1Nm=bending(g, mid, mid))


def enumerate_designs():
    candidates = []
    feasible = []
    for mi, mo in product(MODULES, repeat=2):
        for s in range(18, 55):
            p = round(2 * RAD / mi) - s
            if p < 18 or not math.isclose((p + s) * mi, 2 * RAD, abs_tol=1e-9):
                continue
            for q in range(18, 62):
                r = Fraction(5 * s * q, p)
                if r.denominator != 1 or not math.isclose((float(r) - q) * mo, 2 * RAD, abs_tol=1e-9):
                    continue
                g = Gear(s, p, q, int(r), mi, mo)
                record = g.design()
                candidates.append(record)
                if min(g.walls().values()) <= 0 or g.pin_phases():
                    continue
                widths = optimize_width(g)
                record["width"] = widths
                feasible.append((widths["at_1Nm"]["peak_MPa"], g))
    if not feasible:
        raise ValueError("no gear fits the trial envelope")
    chosen = min(feasible, key=lambda row: row[0])[1]
    simple_pitch = RAD / 3. * 5.
    return chosen, dict(simple_sun_mm=RAD / 3., simple_ring_pitch_mm=simple_pitch,
                        max_simple_module_to_pin_mm=(SIDE - simple_pitch) / 1.25, grid_mm=MODULES,
                        sun_teeth=[18, 54], small_step_teeth=[18, 61], feasible=len(feasible), candidates=candidates,
                        comparison="six-to-one, 8.75 mm centres, four pins, unshifted 20 degree full depth",
                        criterion="lowest maximum external Lewis screening stress at equal four-way loading",
                        excludes="root fillet, internal strength, eccentricity, unbalanced bearings, contact fatigue and life")


def dimensions(g=Gear()):
    a = optimize_width(g)
    one = ref.GEAR0 + a["input_mm"]
    return dict(**a, y0=ref.GEAR0, y1=one, shoulder=one + SPLIT, y2=one + SPACE, y3=ref.GEAR1,
                inner_relief=g.relief, sleeve_bore=PIN_CLEAR, break_radius=3.16, land_mm=.008)
