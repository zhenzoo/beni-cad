"""
FreeCAD 1.1.4 Parametric Builder — Official Scene 5: Street Dance Studio & Stage ("街舞舞台")
+ Articulated Dynamic Dancer ("actor_dancer.glb")
100% FreeCAD B-Rep solids, zero HTML primitives:
  - Warm timber sprung dance floor + circular center spotlight stage inlay
  - Architectural back mirror wall with steel mullions + wooden practice barre
  - Side acoustic timber slat backdrop wall + dual stacked PA speaker towers
  - Overhead aluminum box truss gantry + 6 angled theatrical spotlight cans
  - Articulated Street Dancer (hoodie torso, beanie head, L/R arms, L/R legs) for 360° Beni orbit tracking
Exports:
  - cad/scenes/scene_dance.FCStd / .step -> web/assets/models/scene_dance.glb
  - cad/scenes/actor_dancer.FCStd / .step -> web/assets/models/actor_dancer.glb
"""
import os
import json
import math
import FreeCAD as App
import Part
import Import

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCENE_CAD_DIR = os.path.join(ROOT, "cad", "scenes")
MODEL_DIR = os.path.join(ROOT, "web", "assets", "models")
os.makedirs(SCENE_CAD_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)


def add_part(doc, grp, name, shape, tol=8.0):
    shape.tessellate(tol)
    o = doc.addObject("Part::Feature", name)
    o.Shape = shape
    o.Label = name
    grp.addObject(o)
    return o


def build_dance_scene():
    doc = App.newDocument("Beni_Dance_Stage_SSOT")
    root = doc.addObject("App::Part", "Scene_Dance_Root")

    # 1. Warm Timber Dance Floor (11m x 9m) + Circular Center Stage Ring (R=2.4m)
    floor = Part.makeBox(11000.0, 9000.0, 120.0, App.Vector(-5500.0, -4500.0, -120.0))
    add_part(doc, root, "Dance_Wood_Floor", floor, tol=10.0)

    outer_r = Part.makeCylinder(2450.0, 6.0, App.Vector(0, 0, 0.0), App.Vector(0, 0, 1))
    inner_r = Part.makeCylinder(2310.0, 10.0, App.Vector(0, 0, -2.0), App.Vector(0, 0, 1))
    add_part(doc, root, "Dance_Stage_Ring", outer_r.cut(inner_r), tol=12.0)

    # 2. Back Architectural Studio Wall (+Y = 3900) with Mirror Panels & Steel Mullions
    back_wall = Part.makeBox(11000.0, 220.0, 4200.0, App.Vector(-5500.0, 3900.0, 0.0))
    add_part(doc, root, "Dance_Back_Wall", back_wall, tol=10.0)

    mirrors = Part.makeBox(7600.0, 24.0, 2400.0, App.Vector(-3800.0, 3865.0, 320.0))
    add_part(doc, root, "Dance_Mirror_Glass", mirrors, tol=8.0)

    mullions = []
    for mx in range(-3800, 3801, 1520):
        mullions.append(Part.makeBox(55.0, 55.0, 2460.0, App.Vector(float(mx) - 27.5, 3845.0, 290.0)))
    mullions.append(Part.makeBox(7700.0, 55.0, 55.0, App.Vector(-3850.0, 3845.0, 290.0)))
    mullions.append(Part.makeBox(7700.0, 55.0, 55.0, App.Vector(-3850.0, 3845.0, 2720.0)))
    add_part(doc, root, "Dance_Mirror_Frame", Part.makeCompound(mullions), tol=6.0)

    # Wooden Practice Barre in front of mirror
    barre = [Part.makeCylinder(24.0, 7400.0, App.Vector(-3700.0, 3550.0, 1050.0), App.Vector(1, 0, 0))]
    for bx in (-3200.0, -1000.0, 1000.0, 3200.0):
        barre.append(Part.makeBox(36.0, 340.0, 36.0, App.Vector(bx - 18.0, 3550.0, 1032.0)))
    add_part(doc, root, "Dance_Practice_Barre", Part.makeCompound(barre), tol=6.0)

    # 3. Left Acoustic Timber Slat Wall (-X = -5100)
    slats = []
    for sy in range(-3400, 3600, 360):
        slats.append(Part.makeBox(80.0, 120.0, 3800.0, App.Vector(-5050.0, float(sy), 0.0)))
    add_part(doc, root, "Dance_Acoustic_Slats", Part.makeCompound(slats), tol=8.0)

    # 4. Dual PA Speaker Towers flanking mirror wall
    spk_body, spk_cones = [], []
    for sx in (-4350.0, 4350.0):
        sub = Part.makeBox(620.0, 580.0, 820.0, App.Vector(sx - 310.0, 3050.0, 0.0))
        top = Part.makeBox(520.0, 480.0, 760.0, App.Vector(sx - 260.0, 3100.0, 840.0))
        spk_body.append(sub.fuse(top))
        spk_cones.append(Part.makeCylinder(200.0, 24.0, App.Vector(sx, 3035.0, 420.0), App.Vector(0, -1, 0)))
        spk_cones.append(Part.makeCylinder(155.0, 24.0, App.Vector(sx, 3085.0, 1220.0), App.Vector(0, -1, 0)))
    add_part(doc, root, "Dance_Speakers_Cabinet", Part.makeCompound(spk_body), tol=8.0)
    add_part(doc, root, "Dance_Speakers_Cones", Part.makeCompound(spk_cones), tol=8.0)

    # 5. Overhead Aluminum Box Truss Gantry + 6 Theatrical Spotlights
    truss = []
    for tx in (-4200.0, 4200.0):
        truss.append(Part.makeBox(220.0, 220.0, 3850.0, App.Vector(tx - 110.0, 2400.0, 0.0)))
    truss.append(Part.makeBox(8650.0, 220.0, 220.0, App.Vector(-4325.0, 2400.0, 3650.0)))
    truss.append(Part.makeBox(8650.0, 180.0, 180.0, App.Vector(-4325.0, -1800.0, 3650.0)))
    for tx in (-4200.0, 4200.0):
        truss.append(Part.makeBox(180.0, 4400.0, 180.0, App.Vector(tx - 90.0, -1800.0, 3650.0)))
    add_part(doc, root, "Dance_Truss_Aluminum", Part.makeCompound(truss), tol=8.0)

    spots, lenses = [], []
    for lx in (-2600.0, 0.0, 2600.0):
        for ly, dy in [(2400.0, -0.45), (-1750.0, 0.45)]:
            can = Part.makeCylinder(105.0, 280.0, App.Vector(lx, ly, 3580.0), App.Vector(0, dy, -1))
            lens = Part.makeCylinder(92.0, 25.0, App.Vector(lx, ly + dy * 260.0, 3320.0), App.Vector(0, dy, -1))
            spots.append(can); lenses.append(lens)
    add_part(doc, root, "Dance_Spotlight_Cans", Part.makeCompound(spots), tol=8.0)
    add_part(doc, root, "Dance_Spotlight_Glow", Part.makeCompound(lenses), tol=8.0)

    doc.recompute()
    for o in doc.Objects:
        if hasattr(o, "Shape") and not o.Shape.isNull():
            o.Shape.tessellate(10.0)
    fcstd = os.path.join(SCENE_CAD_DIR, "scene_dance.FCStd")
    step = os.path.join(SCENE_CAD_DIR, "scene_dance.step")
    glb = os.path.join(MODEL_DIR, "scene_dance.glb")
    doc.saveAs(fcstd)
    Import.export([root], step)
    Import.export([root], glb)
    print("SCENE_DANCE_OK=" + json.dumps({"fcstd_kb": round(os.path.getsize(fcstd)/1024, 1), "glb_kb": round(os.path.getsize(glb)/1024, 1)}))


def build_dancer_actor():
    """Articulated Street Dancer (1.72m) for 360° Beni Orbit Tracking."""
    doc = App.newDocument("Beni_Actor_Dancer_SSOT")
    root = doc.addObject("App::Part", "Dancer_Root")

    body = doc.addObject("App::Part", "Dancer_Body_Group")
    body.Placement = App.Placement(App.Vector(0, 0, 920.0), App.Rotation())
    root.addObject(body)

    pelvis = Part.makeBox(180.0, 310.0, 155.0, App.Vector(-90.0, -155.0, -75.0))
    jacket = Part.makeBox(215.0, 380.0, 450.0, App.Vector(-107.5, -190.0, 65.0))
    add_part(doc, body, "Dancer_Street_Jacket", jacket, tol=6.0)
    add_part(doc, body, "Dancer_Cargo_Pelvis", pelvis, tol=6.0)

    neck = Part.makeCylinder(46.0, 80.0, App.Vector(0, 0, 505.0), App.Vector(0, 0, 1))
    head = Part.makeSphere(104.0, App.Vector(8.0, 0, 650.0))
    add_part(doc, body, "Dancer_Head", neck.fuse(head), tol=6.0)

    beanie = Part.makeSphere(112.0, App.Vector(5.0, 0, 675.0))
    bclip = Part.makeBox(260.0, 260.0, 160.0, App.Vector(-125.0, -130.0, 665.0))
    add_part(doc, body, "Dancer_Beanie", beanie.common(bclip), tol=6.0)

    for label, sy in [("L", 120.0), ("R", -120.0)]:
        leg = doc.addObject("App::Part", f"Dancer_Leg_{label}")
        leg.Placement = App.Placement(App.Vector(0, sy, -40.0), App.Rotation())
        body.addObject(leg)
        thigh = Part.makeCylinder(72.0, 415.0, App.Vector(0, 0, 0), App.Vector(0, 0.08 * (1 if sy > 0 else -1), -1))
        shin = Part.makeCylinder(64.0, 415.0, App.Vector(0, 32 * (1 if sy > 0 else -1), -405.0), App.Vector(0, 0, -1))
        shoe = Part.makeBox(255.0, 104.0, 74.0, App.Vector(-85.0, -52.0 + 32 * (1 if sy > 0 else -1), -880.0))
        add_part(doc, leg, f"Dancer_Pants_{label}", thigh.fuse(shin), tol=6.0)
        add_part(doc, leg, f"Dancer_Sneaker_{label}", shoe, tol=5.0)

    for label, sy in [("L", 220.0), ("R", -220.0)]:
        arm = doc.addObject("App::Part", f"Dancer_Arm_{label}")
        arm.Placement = App.Placement(App.Vector(0, sy, 445.0), App.Rotation())
        body.addObject(arm)
        sgn = 1.0 if sy > 0 else -1.0
        ua = Part.makeCylinder(46.0, 290.0, App.Vector(0, 0, 0), App.Vector(0.15, 0.55 * sgn, -0.82))
        fa = Part.makeCylinder(38.0, 260.0, App.Vector(42.0, 155.0 * sgn, -235.0), App.Vector(0.85, 0.2 * sgn, 0.45))
        add_part(doc, arm, f"Dancer_Arm_{label}_Mesh", ua.fuse(fa), tol=6.0)

    doc.recompute()
    for o in doc.Objects:
        if hasattr(o, "Shape") and not o.Shape.isNull():
            o.Shape.tessellate(5.0)
    fcstd = os.path.join(SCENE_CAD_DIR, "actor_dancer.FCStd")
    step = os.path.join(SCENE_CAD_DIR, "actor_dancer.step")
    glb = os.path.join(MODEL_DIR, "actor_dancer.glb")
    doc.saveAs(fcstd)
    Import.export([root], step)
    Import.export([root], glb)
    print("ACTOR_DANCER_OK=" + json.dumps({"fcstd_kb": round(os.path.getsize(fcstd)/1024, 1), "glb_kb": round(os.path.getsize(glb)/1024, 1)}))


build_dance_scene()
build_dancer_actor()
