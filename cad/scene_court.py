"""
FreeCAD 1.1.4 Parametric Builder — Official Scene 4: Sports Tennis Court ("球馆打球")
+ Articulated Court Player with Racket & Bouncing Ball ("actor_player.glb")
100% FreeCAD B-Rep solids, zero HTML primitives:
  - Clay/terracotta outer court apron + deep forest-green playing court surface
  - Crisp white regulation baseline, service lines, center mark & sidelines
  - Tensioned central net assembly (steel posts, top white headband, lattice slats)
  - Perimeter steel fence frame + tiered spectator bleachers + overhead lighting gantry
  - Articulated Player with tennis racket + separate Bouncing_Ball App::Part node
Exports:
  - cad/scenes/scene_court.FCStd / .step -> web/assets/models/scene_court.glb
  - cad/scenes/actor_player.FCStd / .step -> web/assets/models/actor_player.glb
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


def build_court_scene():
    doc = App.newDocument("Beni_Sports_Court_SSOT")
    root = doc.addObject("App::Part", "Scene_Court_Root")

    # 1. Outer Terracotta Court Apron (X: -8500..8500, Y: -5500..5500)
    apron = Part.makeBox(17000.0, 11000.0, 120.0, App.Vector(-8500.0, -5500.0, -120.0))
    add_part(doc, root, "Court_Outer_Apron", apron, tol=12.0)

    # 2. Inner Deep Forest-Green Playing Surface (X: -6200..6200, Y: -3600..3600, Z=0..5)
    inner = Part.makeBox(12400.0, 7200.0, 6.0, App.Vector(-6200.0, -3600.0, 0.0))
    add_part(doc, root, "Court_Inner_Green", inner, tol=10.0)

    # 3. Crisp White Court Lines (baselines, sidelines, singles lines, service lines, center line)
    lw = 70.0
    lines = [
        Part.makeBox(12400.0, lw, 4.0, App.Vector(-6200.0, -3600.0, 6.0)),
        Part.makeBox(12400.0, lw, 4.0, App.Vector(-6200.0, 3600.0 - lw, 6.0)),
        Part.makeBox(12400.0, lw, 4.0, App.Vector(-6200.0, -2800.0, 6.0)),
        Part.makeBox(12400.0, lw, 4.0, App.Vector(-6200.0, 2800.0 - lw, 6.0)),
        Part.makeBox(lw, 7200.0, 4.0, App.Vector(-6200.0, -3600.0, 6.0)),
        Part.makeBox(lw, 7200.0, 4.0, App.Vector(6200.0 - lw, -3600.0, 6.0)),
        Part.makeBox(lw, 5600.0, 4.0, App.Vector(-3200.0, -2800.0, 6.0)),
        Part.makeBox(lw, 5600.0, 4.0, App.Vector(3200.0 - lw, -2800.0, 6.0)),
        Part.makeBox(6400.0, lw, 4.0, App.Vector(-3200.0, -lw / 2.0, 6.0)),
    ]
    add_part(doc, root, "Court_White_Lines", Part.makeCompound(lines), tol=8.0)

    # 4. Central Net Assembly along X=0 (Y: -4100..4100, H=960mm)
    posts = [
        Part.makeCylinder(52.0, 1080.0, App.Vector(0.0, -4100.0, 0.0), App.Vector(0, 0, 1)),
        Part.makeCylinder(52.0, 1080.0, App.Vector(0.0, 4100.0, 0.0), App.Vector(0, 0, 1)),
    ]
    add_part(doc, root, "Court_Net_Posts", Part.makeCompound(posts), tol=6.0)

    band = Part.makeBox(36.0, 8200.0, 75.0, App.Vector(-18.0, -4100.0, 915.0))
    add_part(doc, root, "Court_Net_Headband", band, tol=6.0)

    net_bars = []
    for nz in range(120, 900, 130):
        net_bars.append(Part.makeBox(12.0, 8100.0, 14.0, App.Vector(-6.0, -4050.0, float(nz))))
    for ny in range(-3900, 4000, 260):
        net_bars.append(Part.makeBox(12.0, 14.0, 880.0, App.Vector(-6.0, float(ny), 40.0)))
    add_part(doc, root, "Court_Net_Mesh", Part.makeCompound(net_bars), tol=8.0)

    # 5. Perimeter Steel Fence Frame (back + right wall, open front for unobstructed camera viewing)
    fence = []
    for fx in range(-8400, 8600, 2100):
        fence.append(Part.makeCylinder(42.0, 3200.0, App.Vector(float(fx), 5350.0, 0.0), App.Vector(0, 0, 1)))
    for fy in range(-5200, 5400, 2100):
        fence.append(Part.makeCylinder(42.0, 3200.0, App.Vector(-8400.0, float(fy), 0.0), App.Vector(0, 0, 1)))
        fence.append(Part.makeCylinder(42.0, 3200.0, App.Vector(8400.0, float(fy), 0.0), App.Vector(0, 0, 1)))
    for fz in (120.0, 1600.0, 3150.0):
        fence.append(Part.makeBox(16800.0, 45.0, 45.0, App.Vector(-8400.0, 5330.0, fz)))
        fence.append(Part.makeBox(45.0, 10700.0, 45.0, App.Vector(-8420.0, -5350.0, fz)))
        fence.append(Part.makeBox(45.0, 10700.0, 45.0, App.Vector(8380.0, -5350.0, fz)))
    add_part(doc, root, "Court_Fence_Steel", Part.makeCompound(fence), tol=8.0)

    # Dark wind-screen fabric panels along back fence
    screen = Part.makeBox(16600.0, 24.0, 2200.0, App.Vector(-8300.0, 5370.0, 140.0))
    add_part(doc, root, "Court_Windscreen", screen, tol=10.0)

    # 6. Spectator Wooden Bleachers + Umpire Chair on back side (+Y = 4200..5100)
    bleachers = []
    for tier in range(3):
        bleachers.append(Part.makeBox(5200.0, 440.0, 65.0, App.Vector(-2600.0, 4150.0 + tier * 420.0, 380.0 + tier * 360.0)))
    add_part(doc, root, "Court_Bleachers_Wood", Part.makeCompound(bleachers), tol=8.0)

    # 7. Overhead Stadium Floodlight Masts & Luminaires
    masts, lights = [], []
    for mx, my in [(-7800.0, 5000.0), (0.0, 5000.0), (7800.0, 5000.0)]:
        masts.append(Part.makeCylinder(72.0, 5200.0, App.Vector(mx, my, 0.0), App.Vector(0, 0, 1)))
        masts.append(Part.makeBox(1200.0, 140.0, 110.0, App.Vector(mx - 600.0, my - 220.0, 5050.0)))
        lights.append(Part.makeBox(1080.0, 160.0, 75.0, App.Vector(mx - 540.0, my - 340.0, 4970.0)))
    add_part(doc, root, "Court_Light_Masts", Part.makeCompound(masts), tol=10.0)
    add_part(doc, root, "Court_Light_Panels", Part.makeCompound(lights), tol=8.0)

    doc.recompute()
    for o in doc.Objects:
        if hasattr(o, "Shape") and not o.Shape.isNull():
            o.Shape.tessellate(10.0)
    fcstd = os.path.join(SCENE_CAD_DIR, "scene_court.FCStd")
    step = os.path.join(SCENE_CAD_DIR, "scene_court.step")
    glb = os.path.join(MODEL_DIR, "scene_court.glb")
    doc.saveAs(fcstd)
    Import.export([root], step)
    Import.export([root], glb)
    print("SCENE_COURT_OK=" + json.dumps({"fcstd_kb": round(os.path.getsize(fcstd)/1024, 1), "glb_kb": round(os.path.getsize(glb)/1024, 1)}))


def build_player_actor():
    """Articulated Tennis Player with Racket + Separate Bouncing Ball node."""
    doc = App.newDocument("Beni_Actor_Player_SSOT")
    root = doc.addObject("App::Part", "Player_Root")

    body = doc.addObject("App::Part", "Player_Body_Group")
    body.Placement = App.Placement(App.Vector(0, 0, 930.0), App.Rotation())
    root.addObject(body)

    pelvis = Part.makeBox(165.0, 290.0, 150.0, App.Vector(-82.5, -145.0, -75.0))
    torso = Part.makeBox(190.0, 345.0, 440.0, App.Vector(-95.0, -172.5, 65.0))
    add_part(doc, body, "Player_Polo_Torso", torso, tol=6.0)
    add_part(doc, body, "Player_Shorts", pelvis, tol=6.0)

    neck = Part.makeCylinder(46.0, 80.0, App.Vector(10.0, 0, 495.0), App.Vector(0, 0, 1))
    head = Part.makeSphere(104.0, App.Vector(20.0, 0, 645.0))
    add_part(doc, body, "Player_Head", neck.fuse(head), tol=6.0)

    visor = Part.makeBox(135.0, 170.0, 18.0, App.Vector(55.0, -85.0, 678.0))
    add_part(doc, body, "Player_Visor", visor, tol=6.0)

    for label, sy in [("L", 110.0), ("R", -110.0)]:
        leg = doc.addObject("App::Part", f"Player_Leg_{label}")
        leg.Placement = App.Placement(App.Vector(0, sy, -40.0), App.Rotation())
        body.addObject(leg)
        thigh = Part.makeCylinder(60.0, 420.0, App.Vector(0, 0, 0), App.Vector(0, 0, -1))
        shin = Part.makeCylinder(45.0, 415.0, App.Vector(0, 0, -410.0), App.Vector(0, 0, -1))
        shoe = Part.makeBox(245.0, 96.0, 68.0, App.Vector(-70.0, -48.0, -890.0))
        add_part(doc, leg, f"Player_Leg_{label}_Mesh", thigh.fuse(shin), tol=6.0)
        add_part(doc, leg, f"Player_Shoe_{label}", shoe, tol=5.0)

    # Left balance arm
    arm_l = doc.addObject("App::Part", "Player_Arm_L")
    arm_l.Placement = App.Placement(App.Vector(0, 210.0, 440.0), App.Rotation())
    body.addObject(arm_l)
    ua_l = Part.makeCylinder(38.0, 290.0, App.Vector(0, 0, 0), App.Vector(0.25, 0.2, -1))
    fa_l = Part.makeCylinder(32.0, 250.0, App.Vector(70.0, 55.0, -275.0), App.Vector(1, -0.2, 0.15))
    add_part(doc, arm_l, "Player_Arm_L_Mesh", ua_l.fuse(fa_l), tol=6.0)

    # Right swinging arm + Tennis Racket
    arm_r = doc.addObject("App::Part", "Player_Arm_R")
    arm_r.Placement = App.Placement(App.Vector(0, -210.0, 440.0), App.Rotation())
    body.addObject(arm_r)
    ua_r = Part.makeCylinder(40.0, 285.0, App.Vector(0, 0, 0), App.Vector(0.35, -0.35, -0.85))
    fa_r = Part.makeCylinder(34.0, 260.0, App.Vector(100.0, -100.0, -240.0), App.Vector(0.95, -0.15, 0.25))
    add_part(doc, arm_r, "Player_Arm_R_Mesh", ua_r.fuse(fa_r), tol=6.0)

    # Tennis Racket (grip + throat + oval hoop)
    grip = Part.makeCylinder(16.0, 210.0, App.Vector(330.0, -140.0, -180.0), App.Vector(1, 0, 0.35))
    outer_hoop = Part.makeCylinder(135.0, 22.0, App.Vector(640.0, -150.0, -70.0), App.Vector(0, 1, 0))
    inner_hole = Part.makeCylinder(114.0, 30.0, App.Vector(640.0, -154.0, -70.0), App.Vector(0, 1, 0))
    hoop = outer_hoop.cut(inner_hole)
    add_part(doc, arm_r, "Player_Racket_Frame", grip.fuse(hoop), tol=5.0)

    # Bouncing Tennis Ball (separate root sibling node for independent flight animation!)
    ball_grp = doc.addObject("App::Part", "Court_Tennis_Ball_Group")
    ball_grp.Placement = App.Placement(App.Vector(1400.0, 0.0, 1100.0), App.Rotation())
    root.addObject(ball_grp)
    add_part(doc, ball_grp, "Court_Tennis_Ball", Part.makeSphere(36.0, App.Vector(0, 0, 0)), tol=4.0)

    doc.recompute()
    for o in doc.Objects:
        if hasattr(o, "Shape") and not o.Shape.isNull():
            o.Shape.tessellate(5.0)
    fcstd = os.path.join(SCENE_CAD_DIR, "actor_player.FCStd")
    step = os.path.join(SCENE_CAD_DIR, "actor_player.step")
    glb = os.path.join(MODEL_DIR, "actor_player.glb")
    doc.saveAs(fcstd)
    Import.export([root], step)
    Import.export([root], glb)
    print("ACTOR_PLAYER_OK=" + json.dumps({"fcstd_kb": round(os.path.getsize(fcstd)/1024, 1), "glb_kb": round(os.path.getsize(glb)/1024, 1)}))


build_court_scene()
build_player_actor()
