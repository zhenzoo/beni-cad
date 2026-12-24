from dataclasses import asdict, dataclass
import math
from pathlib import Path
from xml.etree import ElementTree
from pilot_common import Parts, Part, V, Y, original, unite, ROOT
from pilot_reducer import shaft, retained, yawed


@dataclass(frozen=True)
class Stop:
    dog: float = 10.
    lug: float = 78.
    gap_axial: float = .10
    race_r: float = 21.50
    boss_r: float = 20.69
    id_r: float = 20.15
    od_r: float = 21.82
    race_face: float = 45.12
    dog_face: float = 46.12

    @property
    def free(self):
        return math.pi - math.radians(self.dog + self.lug) * .5

    @property
    def span(self):
        return self.free * 4.


def joint_limits():
    root = ROOT / "reference/repos/Open-Beni/assets/beni_base"
    inp = ElementTree.parse(root / "urdf/beni.urdf")
    mujoco = ElementTree.parse(root / "mjcf/beni.xml")
    pairs = []
    for k in ("L1", "R1"):
        v = inp.find(f".//joint[@name='{k}']/limit")
        lim = tuple(float(v.get(tag)) for tag in ("lower", "upper"))
        actual = tuple(float(t) for t in mujoco.find(f".//joint[@name='{k}']").get("range").split())
        if lim != actual:
            raise ValueError((k, lim, actual))
        pairs.append(lim)
    if pairs[0] != pairs[1]:
        raise ValueError("hip limits differ")
    return pairs[0]


def sector(a, b, r0, r1, centre, width):
    def arc(rad, s):
        angles = [centre + i * s * math.radians(width) / 2 for i in (-1, 0, 1)]
        return [V(rad * math.cos(t), a, rad * math.sin(t)) for t in angles]
    u, v = arc(r1, 1), arc(r0, -1)
    edges = [Part.Arc(*u).toShape(), Part.makeLine(u[-1], v[0]), Part.Arc(*v).toShape(), Part.makeLine(v[-1], u[0])]
    return Part.Face(Part.Wire(edges)).extrude(Y * (b - a))


def annular(a, b, lo, hi):
    return shaft(a, b, hi).cut(shaft(a - .01, b + .01, lo))


def limiter(theta, state, g=Stop()):
    lo, hi = max(-g.free, theta - g.free), min(g.free, theta + g.free)
    return min(max(state, lo), hi) if lo <= hi + 1.e-9 else None


def blanks(g):
    low, high = g.race_face + g.gap_axial, g.dog_face - g.gap_axial
    belt = annular(low, high, g.id_r, g.od_r)
    stop = sector(43.77, low, 20.22, 21.23, math.pi, g.lug)
    toe = sector(high, 48.36, 20.97, 21.78, math.pi, g.lug)
    collar = annular(43.77, g.race_face, g.race_r, 22.41)
    fixed = sector(43.76, g.race_face, 20.25, 22.41, 0., g.dog)
    sleeve = annular(g.dog_face, 48.62, 20.14, g.boss_r)
    rotor = sector(g.dog_face, 48.36, 20.55, 21.75, 0., g.dog)
    return dict(floating=unite([belt, stop, toe]), stationary=unite([collar, fixed]),
                moving=unite([sleeve, rotor]), lower_lug=stop, upper_lug=toe, static_dog=fixed, driven_dog=rotor,
                neutral=belt, driver_sleeve=sleeve, lower_shelf=collar)


def build(hip=0., g=Stop(), last=0.):
    low, high = joint_limits()
    mid = (low + high) * .5
    t = hip - mid
    phi = limiter(t, last, g)
    if phi is None:
        raise ValueError("beyond mechanical stop")
    data = blanks(g)
    stationary = original("Hip_Dust_Cowl_Left").fuse(data["stationary"]).removeSplitter()
    drive = retained("Hip_Flange").fuse(yawed(data["moving"], -mid)).removeSplitter()
    r = Parts("HipLimit")
    r.add("RevCowl", "固定挡块 · 原轴承罩", stationary, "PC_ABS", "c4c8ce", "revised", "Hip_Dust_Cowl_Left",
          "base", ["Hip_Dust_Cowl_Left"])
    r.add("RevDriver", "随动挡块 · 髋输出法兰", yawed(drive, hip), "AL6061", "808b97", "revised",
          "Hip_Flange_Left", "thigh", ["Hip_Flange_Left"])
    r.add("TravelRing", "双面活动限位环", yawed(data["floating"], phi), "POM", "db9650",
          "candidate", "Hip_Journal_Left", "floating")
    r.record("layout", dict(**asdict(g), theta_rad=hip, ring_rad=phi, mid_rad=mid, sector_free_deg=math.degrees(g.free),
                            model_interval_rad=[low, high], stop_interval_rad=[mid - g.span / 2, mid + g.span / 2],
                            original_housing_datum="existing shoulder and bearing cover",
                            scope="recorded mechanism, candidate geometry. No destructive stop test."))
    if any(len(c.geo.Solids) != 1 or not c.geo.isValid() for c in r.entries.values()):
        raise ValueError("stop boss not attached")
    return r
