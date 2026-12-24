from pathlib import Path
import json
import math
import sys
from xml.etree import ElementTree
from zipfile import ZipFile

from pilot_common import App, Part, ROOT, MASTER, REFERENCE, X, Y, Z, V, original, bounds, separation, group, digest
import Import
import pilot_bay as bay
import pilot_camera as cam
import pilot_stop as stop
import pilot_reducer as gears

sys.path.insert(0, str(ROOT / "scripts"))
from apply_fcstd_gui import inject_gui_document

OUTPUT = ROOT / "deliveries/prototype/mechanics"
JOBS = {"Service": bay.build, "Camera": cam.build, "Reducer": gears.build, "HipLimit": stop.build}
EYES = {"Service": (-1., -.49, .35), "Camera": (-.7, -.88, .49),
        "Reducer": (.31, 1., .47), "HipLimit": (-.42, 1., .40)}
PROBES = {"Service": ("TieRadius", -.025, ["BayRevision", "ServiceBoard", "ServiceLiner"]),
          "Camera": ("LugRadius", .025, ["CameraLug"]),
          "Reducer": ("BearingRadius", -.002, ["RevPlanet1", "RevPlanet2", "RevPlanet3", "RevPlanet4"]),
          "HipLimit": ("LatchWidth", -.02, ["TravelRing"])}
TOP = {"Service": "电池仓与隐藏接口", "Camera": "主摄光学座与引出排线",
       "Reducer": "双联行星减速器", "HipLimit": "双级活动限位"}
GLASS = {"ChangeGlass": "COVER_GLASS"}


def packed(f, obj):
    f.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", "utf8")


def plane_end(geo, axis, sense=1):
    u, v = bounds(geo, 9)
    start = (u if sense > 0 else v)[axis]
    faces = [f for f in geo.Faces if all(abs(s[axis] - start) < .000002 for s in bounds(f, 9))]
    if len(faces) != len(geo.Solids):
        raise ValueError(("profile count", start, len(faces), len(geo.Solids)))
    shape = group(faces) if len(faces) > 1 else faces[0]
    return shape, v[axis] - u[axis]


def field(obj, kind, name, value):
    if name not in obj.PropertiesList:
        obj.addProperty("App::Property" + kind, name, "Pilot")
        setattr(obj, name, value)
    return obj


class Native:
    def __init__(self, items):
        self.source = items
        self.doc = App.newDocument("Beni" + items.name)
        self.settings = self.doc.addObject("App::VarSet", "Dimensions")
        self.settings.Label = "参数 · " + TOP[items.name]
        self.parts, self.vars = {}, {}
        self.aux = []
        self.raw = items.recipes

    def parameter(self, name, value):
        if name in self.vars and abs(self.vars[name] - value) > 1.e-6:
            raise ValueError(("different values", name, self.vars[name], value))
        self.vars[name] = float(value)
        field(self.settings, "Length", name, value)
        return self.settings.Name + "." + name

    def make(self, kind, name):
        ob = self.doc.addObject("Part::" + kind, name)
        if name in self.source.entries:
            if name in self.parts:
                raise ValueError(name)
            self.parts[name] = ob
        else:
            self.aux.append(ob)
        return ob

    def frozen(self, name, geo):
        ob = self.make("Feature", name)
        ob.Shape = geo.copy()
        return ob

    def pad(self, name, geo=None, axis=0, param=None, sense=1):
        geo = self.source[name] if geo is None else geo
        face, gauge = plane_end(geo, axis, sense)
        support = self.frozen(name + "Profile", face)
        ob = self.make("Extrusion", name)
        ob.Base = support
        ob.Dir = (X, Y, Z)[axis] * sense
        ob.Solid = True
        ob.setExpression("LengthFwd", self.parameter(param or name + "Depth", gauge))
        return ob

    def turn(self, name, geo, dim, axis=0):
        u, v = bounds(geo, 9)
        c = [(a + b) * .5 for a, b in zip(u, v)]
        c[axis] = u[axis]
        j = (axis + 1) % 3
        ob = self.make("Cylinder", name)
        ob.Placement = App.Placement(V(*c), App.Rotation(Z, (X, Y, Z)[axis]))
        ob.Height = v[axis] - u[axis]
        ob.setExpression("Radius", self.parameter(dim, (v[j] - u[j]) / 2))
        return ob

    def join(self, k, parts, mode="MultiFuse"):
        ob = self.make(mode, k)
        if mode == "Compound":
            ob.Links = parts
        elif mode == "MultiFuse":
            ob.Shapes = parts
            ob.Refine = True
        else:
            raise ValueError(mode)
        return ob

    def minus(self, k, stock, tool):
        ob = self.make("Cut", k)
        ob.Base, ob.Tool = stock, tool
        ob.Refine = True
        return ob

    def service(self):
        t = self.raw
        def pattern(name, blanks, var):
            sub = [self.turn(name + chr(i + 65), s, var) for i, s in enumerate(blanks)]
            return self.join(name, sub, "Compound")
        bosses = pattern("Piers", t["piers"], "PierRadius")
        head = self.join("HousingAndPiers", [self.frozen("HousingOriginal", original("Battery_Bay_Housing")), bosses])
        hole = self.minus("OpenPort", head, self.pad("Mouth", t["mouth"]))
        rebate = self.minus("BezelSeat", hole, self.pad("SeatPocket", t["seat"]))
        tubes = self.minus("GuideHoles", rebate, pattern("TieDrills", t["collars"], "TieRadius"))
        self.minus("BayRevision", tubes, self.frozen("ScrewRecesses", t["seats"]))
        blank = self.pad("GuardStock", t["cover_stock"], param="BezelDepth", sense=-1)
        aperture = self.minus("ShieldRelief", blank, self.pad("PlugRelief", t["cavity"]))
        self.minus("BayGuard", aperture, self.frozen("GuardSinks", t["sinks"]))
        tie = pattern("TieThrough", t["tie"].Solids, "TieRadius")
        slab = self.minus("CardDrilled", self.pad("FR4", t["card"], param="CardThickness"), tie)
        bits = t["keyed"].Solids
        pair = self.join("SlotAndKey", [self.pad("Keys", group(bits[:2])), self.pad("Slots", group(bits[2:]))], "Compound")
        self.minus("ServiceBoard", slab, pair)
        self.minus("ServiceLiner", self.pad("PETSheet", t["film"]), tie)
        skin = self.pad("Strap", t["strap"], param="StrapThickness")
        screws = pattern("Boss", t["bushes"], "BushRadius")
        rigid = self.join("StrapAssembly", [skin, screws])
        self.minus("ServiceClamp", rigid, pattern("Blind", t["blind"], "InternalMajorRadius"))
        for name in ("ServiceShell", "ServiceAnchors", "ServiceTongue", "ServiceFeet", "ServicePads", "UpperTail",
                     "UpperTracks", "UpperFeet", "UpperWets", "UpperFilm"):
            self.pad(name)

    def camera(self):
        t = self.raw
        self.minus("CameraLug", self.pad("EarBlank", t["ears"].removeSplitter()), self.turn("LugThroat", t["bore"], "LugRadius"))
        plate = self.minus("CentreGuide", self.frozen("GuideBlank", t["guide"]),
                           self.turn("CylinderClearance", t["relief"], "GuideRadius"))
        posts = [self.pad("Rail" + str(i + 1), b, param="GuideSupport") for i, b in enumerate(t["stems"])]
        self.join("CameraRegister", [plate] + posts)
        for name in ("SeatBond", "GuardFrame", "ChangeSeal", "ChangeGlass", "CameraCore", "CameraBond", "CameraSeatFilm",
                     "CamAttach", "CamDieFoot", "CamPackage", "CamPixel", "PlusSeat", "PlusTape", "MinusSeat", "MinusTape"):
            self.pad(name)
        self.pad("CameraTail", axis=1, param="RibbonWidth")
        self.pad("CameraBTB", axis=2, param="MezzanineHeight")
        self.pad("CameraContacts", axis=2, param="MezzanineHeight")

    def reducer(self):
        g = gears.Gear()
        t = gears.stock(g)
        drum = self.turn("Blank", t["cylinder"], "RingRadius", 1)
        recess = self.minus("RingRough", drum, self.turn("Bore", t["relief"], "InletRadius", 1))
        tapped = self.minus("RingTooth", recess, self.pad("ToothSpace", t["tooth"], 1))
        self.minus("RevAnnulus", tapped, self.pad("RingKeys", t["keys"], 1))
        lens = [self.pad("InputWheel", t["wide"], 1), self.turn("Neck", t["hub"], "ReliefRadius", 1),
                self.pad("OutputWheel", t["small"], 1)]
        solid = self.join("DoubleGear", lens)
        cutter = self.turn("Bearing", t["bore"], "BearingRadius", 1)
        for i in range(4):
            a, theta = g.orientation(i, 0.)
            x, z = gears.ref.xy(a, gears.ref.CENTER)
            cut = self.minus("RevPlanet" + str(i + 1), solid, cutter)
            cut.Placement = App.Placement(V(x, 0., z), App.Rotation(-Y, math.degrees(theta)))

    def hiplimit(self):
        g = stop.Stop()
        p = stop.blanks(g)
        mid = self.source.data["layout"]["mid_rad"]
        case = [self.frozen("RetainedCowl", original("Hip_Dust_Cowl_Left")),
                self.pad("Shelf", p["lower_shelf"], 1), self.pad("FixedStop", p["static_dog"], 1)]
        self.join("RevCowl", case)
        rotor = [self.frozen("RetainedDriver", gears.retained("Hip_Flange")),
                 self.pad("Sleeve", gears.yawed(p["driver_sleeve"], -mid), 1),
                 self.pad("OutputDog", gears.yawed(p["driven_dog"], -mid), 1)]
        self.join("RevDriver", rotor)
        ring = [self.pad(name, p[k], 1, var, direction) for name, k, var, direction in
                (("Band", "neutral", "RingThickness", 1), ("Latch", "lower_lug", "LatchWidth", -1),
                 ("RearLatch", "upper_lug", "OuterFlag", 1))]
        self.join("TravelRing", ring)

    def populate(self):
        getattr(self, self.source.name.lower())()
        for k, c in self.source.entries.items():
            if k not in self.parts:
                self.frozen(k, c.geo)
            obj = self.parts[k]
            obj.Label = k
            field(obj, "String", "Stock", c.material)
            field(obj, "String", "Basis", c.datum)
            field(obj, "String", "Operation", c.title)
            field(obj, "String", "MotionGroup", c.motion)
            field(obj, "StringList", "Substituted", list(c.replacements))
        for obj in self.aux:
            obj.Visibility = False
        self.settings.Visibility = False
        self.doc.recompute()
        self.validate()

    def validate(self):
        invalid = [(o.Name, o.State) for o in self.doc.Objects if not o.isValid()]
        if invalid:
            raise ValueError(("broken features", invalid))
        for k, obj in self.parts.items():
            delta(self.source[k], obj.Shape, k, 1.e-5)


def centroid(shape):
    return sum((t.CenterOfMass * float(t.Volume) for t in shape.Solids), V(0., 0., 0.)) / float(shape.Volume)


def delta(src, dst, key, tol):
    if dst.isNull() or not dst.isValid() or not dst.Solids or not all(t.isClosed() for t in dst.Solids):
        raise ValueError(("geometry", key))
    vol = abs(src.Volume - dst.Volume)
    deviation = max(abs(a - b) for x, y in zip(bounds(src), bounds(dst)) for a, b in zip(x, y))
    centre = (centroid(src) - centroid(dst)).Length
    if len(src.Solids) != len(dst.Solids) or vol > max(tol, abs(src.Volume) * tol) or max(deviation, centre) > tol * 2:
        raise ValueError((key, vol, deviation, centre, len(src.Solids), len(dst.Solids), bounds(src), bounds(dst)))
    return dict(volume_delta_mm3=vol, bound_delta_mm=deviation, centre_delta_mm=centre)
