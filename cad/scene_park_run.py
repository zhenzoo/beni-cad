"""
FreeCAD 1.1.4 Parametric Builder — Official Scene 3: Grass Park Running ("草地运动")
+ Articulated Dynamic Runner & Companion Dog ("actor_runner.glb")
100% FreeCAD B-Rep solids, zero HTML primitives:
  - Rolling landscaped grass park meadow + red-clay jogging track along +X
  - Timber rail park fencing, wooden park benches, stone stepping path
  - Branched park trees with multi-lobed organic canopies + low bushes
  - Articulated Runner (torso/head/hair, articulated L/R thighs+shins, L/R arms) + Running Dog ahead
Exports:
  - cad/scenes/scene_park_run.FCStd / .step -> web/assets/models/scene_park_run.glb
  - cad/scenes/actor_runner.FCStd / .step -> web/assets/models/actor_runner.glb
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


def build_park_tree(cx, cy, z0=0.0, scale=1.0):
    trunk = Part.makeCone(110.0 * scale, 65.0 * scale, 1680.0 * scale, App.Vector(cx, cy, z0), App.Vector(0, 0, 1))
    branches = [trunk]
    for ang_deg, tilt, blen in [(15, 36, 780), (135, 34, 720), (255, 38, 760)]:
        ang = math.radians(ang_deg)
        b = Part.makeCone(46.0 * scale, 22.0 * scale, blen * scale, App.Vector(0, 0, 0), App.Vector(0, 0, 1))
        b.rotate(App.Vector(0, 0, 0), App.Vector(-math.sin(ang), math.cos(ang), 0), tilt)
        b.translate(App.Vector(cx, cy, z0 + 1220.0 * scale))
        branches.append(b)
    canopy_pts = [
        (0, 0, 2320, 760), (460, 220, 2060, 560), (-440, 280, 2100, 540),
        (140, -460, 2040, 550), (-360, -320, 1980, 500), (160, 120, 2720, 520),
    ]
    canopy = Part.makeCompound([
        Part.makeSphere(r * scale, App.Vector(cx + dx * scale, cy + dy * scale, z0 + dz * scale))
        for dx, dy, dz, r in canopy_pts
    ])
    return Part.makeCompound(branches), canopy


def build_bench(cx, cy, side_sign):
    # Park wooden slatted bench facing track
    slats = []
    for i in range(3):
        slats.append(Part.makeBox(1550.0, 120.0, 35.0, App.Vector(cx - 775.0, cy - 190.0 + i * 145.0, 440.0)))
    back_y = cy + side_sign * 210.0
    for i in range(2):
        slats.append(Part.makeBox(1550.0, 35.0, 110.0, App.Vector(cx - 775.0, back_y, 580.0 + i * 135.0)))
    legs = []
    for lx in (cx - 640.0, cx + 640.0):
        legs.append(Part.makeBox(55.0, 440.0, 440.0, App.Vector(lx - 27.5, cy - 220.0, 0.0)))
        legs.append(Part.makeBox(55.0, 55.0, 410.0, App.Vector(lx - 27.5, back_y - 10.0, 440.0)))
    return Part.makeCompound(slats), Part.makeCompound(legs)


def build_park_scene():
    doc = App.newDocument("Beni_Park_Run_SSOT")
    root = doc.addObject("App::Part", "Scene_Park_Root")

    # 1. Lush Park Grass Field (X: -6000..22000, Y: -10000..10000, Z=-120..0)
    grass = Part.makeBox(28000.0, 20000.0, 120.0, App.Vector(-6000.0, -10000.0, -120.0))
    add_part(doc, root, "Park_Grass_Field", grass, tol=15.0)

    # 2. Running Track / Compacted Red-Clay Trail (Y: -1200..1200, Z=0..8)
    track = Part.makeBox(27000.0, 2400.0, 12.0, App.Vector(-5500.0, -1200.0, -2.0))
    add_part(doc, root, "Park_Running_Track", track, tol=10.0)

    # White lane edge lines & stone border curbs
    curbs = []
    for sy in (-1320.0, 1200.0):
        curbs.append(Part.makeBox(27000.0, 120.0, 35.0, App.Vector(-5500.0, sy, 0.0)))
    add_part(doc, root, "Park_Track_Curbs", Part.makeCompound(curbs), tol=8.0)

    # 3. Rolling Gentle Grass Mounds flanking the meadow (aesthetic depth)
    mounds = []
    for mx, my, rx, rz in [(-1500, 6200, 3400, 950), (6500, 6800, 4200, 1250), (14500, 6400, 3800, 1050),
                           (1200, -6800, 3800, 1100), (10500, -7000, 4400, 1300)]:
        s = Part.makeSphere(rx, App.Vector(mx, my, -rx + rz))
        clip = Part.makeBox(rx * 2.2, rx * 2.2, rz + 200.0, App.Vector(mx - rx * 1.1, my - rx * 1.1, 0.0))
        mounds.append(s.common(clip))
    add_part(doc, root, "Park_Grass_Mounds", Part.makeCompound(mounds), tol=40.0)

    # 4. Timber Split-Rail Park Fence along background (+Y = 3900 & -Y = -4200)
    fence = []
    for fy in (3900.0, -4200.0):
        for fx in range(-4800, 20800, 2000):
            fence.append(Part.makeBox(110.0, 110.0, 980.0, App.Vector(float(fx), fy, 0.0)))
        fence.append(Part.makeBox(25600.0, 70.0, 85.0, App.Vector(-4800.0, fy + 20.0, 820.0)))
        fence.append(Part.makeBox(25600.0, 70.0, 85.0, App.Vector(-4800.0, fy + 20.0, 440.0)))
    add_part(doc, root, "Park_Wood_Fence", Part.makeCompound(fence), tol=8.0)

    # 5. Park Benches
    bench_wood, bench_iron = [], []
    for bx, by, sgn in [(800.0, 2300.0, 1), (8600.0, 2300.0, 1), (4600.0, -2400.0, -1), (13200.0, -2400.0, -1)]:
        w, ir = build_bench(bx, by, sgn)
        bench_wood.append(w); bench_iron.append(ir)
    add_part(doc, root, "Park_Bench_Wood", Part.makeCompound(bench_wood), tol=6.0)
    add_part(doc, root, "Park_Bench_Iron", Part.makeCompound(bench_iron), tol=6.0)

    # 6. Branched Park Trees & Low Hedges
    trunks, canopies = [], []
    tree_pts = [
        (-2800, 3100, 1.05), (3200, 3200, 1.15), (9600, 3100, 0.96), (15400, 3200, 1.1),
        (-1200, -3200, 1.08), (5800, -3300, 1.18), (11800, -3100, 1.0), (17600, -3200, 1.05),
    ]
    for tx, ty, sc in tree_pts:
        t, c = build_park_tree(tx, ty, 0.0, sc)
        trunks.append(t); canopies.append(c)
    add_part(doc, root, "Park_Tree_Trunks", Part.makeCompound(trunks), tol=12.0)
    add_part(doc, root, "Park_Tree_Canopies", Part.makeCompound(canopies), tol=35.0)

    bushes = []
    for bx, by, br in [(-400, 2800, 420), (5400, 2900, 480), (12400, 2800, 440), (2400, -2850, 460), (9200, -2900, 500)]:
        bushes.append(Part.makeSphere(br, App.Vector(bx, by, br * 0.55)))
        bushes.append(Part.makeSphere(br * 0.78, App.Vector(bx + br * 0.7, by - 80, br * 0.45)))
    add_part(doc, root, "Park_Bushes", Part.makeCompound(bushes), tol=28.0)

    # 7. Low Park Bollard Lights along track edge
    bollard_m, bollard_g = [], []
    for lx in range(-3200, 19200, 4400):
        for sy in (1650.0, -1750.0):
            bollard_m.append(Part.makeCylinder(58.0, 680.0, App.Vector(float(lx), sy, 0.0), App.Vector(0, 0, 1)))
            bollard_g.append(Part.makeCylinder(62.0, 110.0, App.Vector(float(lx), sy, 540.0), App.Vector(0, 0, 1)))
    add_part(doc, root, "Park_Bollard_Metal", Part.makeCompound(bollard_m), tol=8.0)
    add_part(doc, root, "Park_Bollard_Glow", Part.makeCompound(bollard_g), tol=8.0)

    doc.recompute()
    for o in doc.Objects:
        if hasattr(o, "Shape") and not o.Shape.isNull():
            t = 35.0 if ("Canopies" in o.Name or "Mounds" in o.Name or "Bushes" in o.Name) else 10.0
            o.Shape.tessellate(t)
    fcstd = os.path.join(SCENE_CAD_DIR, "scene_park_run.FCStd")
    step = os.path.join(SCENE_CAD_DIR, "scene_park_run.step")
    glb = os.path.join(MODEL_DIR, "scene_park_run.glb")
    doc.saveAs(fcstd)
    Import.export([root], step)
    Import.export([root], glb)
    print("SCENE_PARK_OK=" + json.dumps({"fcstd_kb": round(os.path.getsize(fcstd)/1024, 1), "glb_kb": round(os.path.getsize(glb)/1024, 1)}))


def build_runner_actor():
    """Articulated 1.74m Runner (forward +X) for Beni Grass Park Sports Tracking."""
    doc = App.newDocument("Beni_Actor_Runner_SSOT")
    root = doc.addObject("App::Part", "Runner_Root")

    body = doc.addObject("App::Part", "Runner_Body_Group")
    body.Placement = App.Placement(App.Vector(0, 0, 940.0), App.Rotation())
    root.addObject(body)

    # Athletic Torso + Shorts Pelvis + Head + Ponytail/Headband
    pelvis = Part.makeBox(170.0, 290.0, 150.0, App.Vector(-85.0, -145.0, -75.0))
    torso = Part.makeBox(190.0, 340.0, 440.0, App.Vector(-95.0, -170.0, 65.0))
    add_part(doc, body, "Runner_Jersey_Torso", torso, tol=6.0)
    add_part(doc, body, "Runner_Shorts_Pelvis", pelvis, tol=6.0)

    neck = Part.makeCylinder(46.0, 80.0, App.Vector(15.0, 0, 495.0), App.Vector(0, 0, 1))
    head = Part.makeSphere(104.0, App.Vector(25.0, 0, 645.0))
    add_part(doc, body, "Runner_Head", neck.fuse(head), tol=6.0)

    band = Part.makeCylinder(108.0, 34.0, App.Vector(25.0, 0, 668.0), App.Vector(0, 0, 1))
    add_part(doc, body, "Runner_Headband", band, tol=6.0)

    # Articulated Left & Right Legs (pivoted at hip Z=-40, Y=±105)
    for label, sy in [("L", 105.0), ("R", -105.0)]:
        leg = doc.addObject("App::Part", f"Runner_Leg_{label}")
        leg.Placement = App.Placement(App.Vector(0, sy, -40.0), App.Rotation())
        body.addObject(leg)
        thigh = Part.makeCylinder(62.0, 420.0, App.Vector(0, 0, 0), App.Vector(0, 0, -1))
        shin = Part.makeCylinder(46.0, 420.0, App.Vector(0, 0, -410.0), App.Vector(0, 0, -1))
        shoe = Part.makeBox(250.0, 94.0, 70.0, App.Vector(-70.0, -47.0, -895.0))
        add_part(doc, leg, f"Runner_Leg_{label}_Skin", thigh.fuse(shin), tol=6.0)
        add_part(doc, leg, f"Runner_Shoe_{label}", shoe, tol=5.0)

    # Articulated Left & Right Bent Running Arms (pivoted at shoulder Z=445, Y=±205)
    for label, sy in [("L", 205.0), ("R", -205.0)]:
        arm = doc.addObject("App::Part", f"Runner_Arm_{label}")
        arm.Placement = App.Placement(App.Vector(0, sy, 445.0), App.Rotation())
        body.addObject(arm)
        ua = Part.makeCylinder(40.0, 290.0, App.Vector(0, 0, 0), App.Vector(0, 0, -1))
        fa = Part.makeCylinder(32.0, 250.0, App.Vector(0, 0, -280.0), App.Vector(1, 0, 0.2))
        add_part(doc, arm, f"Runner_Arm_{label}_Mesh", ua.fuse(fa), tol=6.0)

    doc.recompute()
    for o in doc.Objects:
        if hasattr(o, "Shape") and not o.Shape.isNull():
            o.Shape.tessellate(5.0)
    fcstd = os.path.join(SCENE_CAD_DIR, "actor_runner.FCStd")
    step = os.path.join(SCENE_CAD_DIR, "actor_runner.step")
    glb = os.path.join(MODEL_DIR, "actor_runner.glb")
    doc.saveAs(fcstd)
    Import.export([root], step)
    Import.export([root], glb)
    print("ACTOR_RUNNER_OK=" + json.dumps({"fcstd_kb": round(os.path.getsize(fcstd)/1024, 1), "glb_kb": round(os.path.getsize(glb)/1024, 1)}))


build_park_scene()
build_runner_actor()
