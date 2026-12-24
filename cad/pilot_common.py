from dataclasses import dataclass
from functools import lru_cache
import hashlib
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile
import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[1]
MASTER = ROOT / "cad/beni_assembly.FCStd"
REFERENCE = "0b3aff466891c4a40ced5411cfcacd0ea3e565ace9fc34809110b8be509c8ce4"
V = App.Vector
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)


def digest(file):
    with Path(file).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@lru_cache(maxsize=1)
def index():
    if digest(MASTER) != REFERENCE:
        raise ValueError("Master changed. Re-register body coordinates and source part keys")
    with ZipFile(MASTER) as model:
        xml = ElementTree.fromstring(model.read("Document.xml"))
    return {node.get("name"): node for node in xml.find("ObjectData")}


@lru_cache(maxsize=250)
def exact(name):
    src = index()[name].find("./Properties/Property[@name='Shape']")
    if src is None or not len(src):
        raise KeyError(("no BRep", name))
    shape = Part.Shape()
    with ZipFile(MASTER) as model:
        shape.importBrepFromString(model.read(src[0].attrib["file"]).decode("ascii"))
    if shape.isNull() or not shape.Solids:
        raise ValueError(name)
    return shape


def original(name):
    return exact(name).copy()


def bounds(shape, places=6):
    box = shape.optimalBoundingBox(False, False)
    return [[round(a, places) for a in row] for row in (
        (box.XMin, box.YMin, box.ZMin), (box.XMax, box.YMax, box.ZMax))]


def cuboid(x1, x2, y1, y2, z1, z2):
    return Part.makeBox(x2 - x1, y2 - y1, z2 - z1, V(x1, y1, z1))


def axial(x1, x2, y, z, radius):
    return Part.makeCylinder(radius, x2 - x1, V(x1, y, z), X)


def profile(x1, x2, yz):
    vertices = [V(x1, y, z) for y, z in yz]
    return Part.Face(Part.makePolygon(vertices + [vertices[0]])).extrude(X * (x2 - x1))


def radiused(x1, x2, y, z, width, height, radius):
    s = cuboid(x1, x2, y - width / 2, y + width / 2, z - height / 2, z + height / 2)
    if radius == 0:
        return s
    if abs(min(width, height) - 2 * radius) < 1e-7:
        dy, dz = width / 2 - radius, height / 2 - radius
        mid = cuboid(x1, x2, y - width / 2 + (radius if dy else 0), y + width / 2 - (radius if dy else 0),
                     z - height / 2 + (radius if dz else 0), z + height / 2 - (radius if dz else 0))
        return mid.multiFuse([axial(x1, x2, y + i * dy, z + i * dz, radius) for i in (-1, 1)]).removeSplitter()
    edges = [e for e in s.Edges if abs(e.tangentAt(0).dot(X)) > .9999]
    return s.makeFillet(radius, edges)


def unite(items):
    a, *b = items
    return a if not b else a.multiFuse(b).removeSplitter()


def group(items):
    return Part.makeCompound(list(items))


def stepped_path_x(x1, x2, points, thickness):
    return profile(x1, x2, [(a - thickness / 2, b) for a, b in points] +
                   [(a + thickness / 2, b) for a, b in reversed(points)])


@dataclass
class Component:
    key: str
    title: str
    geo: object
    material: str
    rgb: str
    mode: str
    datum: str
    motion: str
    replacements: tuple


class Parts:
    def __init__(self, name):
        self.name = name
        self.entries = {}
        self.data = {}
        self.recipes = {}

    def add(self, key, title, geo, material, color, mode, datum, motion="fixed", replacements=()):
        if key in self.entries or geo.isNull() or not geo.Solids or geo.Volume <= 1e-8:
            raise ValueError(key)
        self.entries[key] = Component(key, title, geo, material, color, mode, datum, motion, tuple(replacements))
        return geo

    def __getitem__(self, key):
        return self.entries[key].geo

    def record(self, key, value):
        if key in self.data:
            raise ValueError(key)
        self.data[key] = value


def bbox_gap(a, b):
    return sum(max(0, v - j, i - w) ** 2 for i, j, v, w in zip(*a, *b)) ** .5


def separation(a, b, tolerance=1e-6):
    d, pts, _ = a.distToShape(b)
    common_volume = 0.
    if d <= tolerance or a.BoundBox.isInside(b.BoundBox) or b.BoundBox.isInside(a.BoundBox):
        cross = a.common(b)
        common_volume = 0. if cross.isNull() else sum(abs(s.Volume) for s in cross.Solids)
    return dict(clearance_mm=round(d, 7), overlap_mm3=round(common_volume, 8),
                closest=[[round(float(v), 5) for v in p] for p in pts[0]] if pts else None)
