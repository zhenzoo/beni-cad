"""
FreeCAD 1.1.4 Parametric Builder — Official Scene 2: Coastal Sunset Highway ("滨海滑板")
+ Articulated Dynamic Skateboarder & Skateboard Actor ("actor_skater.glb")
Layout (FreeCAD Z-up, +X Forward, +Y Left = Coastal Cliff & Road Edge, -Y Right = Sunset Ocean!):
  - Clean smooth dark coastal asphalt road (26 m long, zero clutter obstacles!)
  - Right (-Y): Low concrete seawall, wooden/steel coastal guardrail, shimmering ocean deck + rolling wave ridges + sunset horizon disc
  - Left (+Y): Terraced coastal sandstone cliffs, promenade curb, curved palm trees with radial frond fans
  - Articulated Skater Actor (App::Part hierarchy):
      Skater_Root -> Skateboard_Deck (double-kick maple deck + alloy trucks + 4 urethane wheels)
                  -> Skater_Body (pelvis/hoodie torso/head/cap + Articulated Push Leg + Stance Leg + Left/Right Balance Arms)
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


def add_part(doc, grp, name, shape, tol=1.8):
    shape.tessellate(tol)
    o = doc.addObject("Part::Feature", name)
    o.Shape = shape
    o.Label = name
    grp.addObject(o)
    return o


def make_palm_tree(cx, cy, z0, h=4600.0, lean_y=-420.0):
    # Gently curved palm trunk via BSpline pipe
    pts = [
        App.Vector(cx, cy, z0),
        App.Vector(cx + 80, cy + lean_y * 0.35, z0 + h * 0.35),
        App.Vector(cx - 40, cy + lean_y * 0.72, z0 + h * 0.72),
        App.Vector(cx, cy + lean_y, z0 + h),
    ]
    c = Part.BSplineCurve()
    c.interpolate(pts)
    spine = Part.Wire([c.toShape()])
    prof = Part.Wire([Part.Circle(pts[0], c.tangent(c.FirstParameter)[0], 110.0).toShape()])
    trunk = spine.makePipeShell([prof], True, True)

    top = pts[-1]
    fronds = []
    for i in range(8):
        ang = math.radians(i * 45.0 + 15.0)
        f = Part.makeBox(1350.0, 220.0, 38.0, App.Vector(0, -110.0, -19.0))
        f.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), 22.0)  # droop gently outward
        f.rotate(App.Vector(0, 0, 0), App.Vector(0, 0, 1), math.degrees(ang))
        f.translate(top)
        fronds.append(f)
    return trunk, Part.makeCompound(fronds)


def build_coastal_scene():
    doc = App.newDocument("Beni_Coastal_Skate_SSOT")
    root = doc.addObject("App::Part", "Scene_Coastal_Root")

    # 1. Clean Dark Coastal Asphalt Highway (X: -5000..21000, Y: -2200..2600)
    road = Part.makeBox(26000.0, 4800.0, 120.0, App.Vector(-5000.0, -2200.0, -120.0))
    add_part(doc, root, "Coastal_Asphalt_Dark", road, tol=2.5)

    # 2. Crisp Coastal Road Markings (amber coastal edge line + dashed white center)
    white_m, amber_m = [], []
    for x in range(-4000, 20000, 1500):
        white_m.append(Part.makeBox(750.0, 85.0, 4.0, App.Vector(float(x), 150.0, 0.0)))
    amber_m.append(Part.makeBox(25000.0, 90.0, 4.0, App.Vector(-4500.0, -1850.0, 0.0)))
    amber_m.append(Part.makeBox(25000.0, 90.0, 4.0, App.Vector(-4500.0, 2250.0, 0.0)))
    add_part(doc, root, "Coastal_Lane_White", Part.makeCompound(white_m), tol=2.5)
    add_part(doc, root, "Coastal_Lane_Amber", Part.makeCompound(amber_m), tol=2.5)

    # 3. RIGHT SIDE (-Y): Concrete Seawall Promenade + Coastal Railings + Ocean Water + Wave Crests + Sunset Orb!
    seawall = Part.makeBox(26000.0, 950.0, 380.0, App.Vector(-5000.0, -3150.0, -240.0))
    add_part(doc, root, "Coastal_Seawall", seawall, tol=2.5)

    rails = []
    for x in range(-4500, 20500, 1400):
        rails.append(Part.makeBox(85.0, 85.0, 880.0, App.Vector(float(x), -2750.0, 140.0)))
    rails.append(Part.makeBox(25600.0, 95.0, 75.0, App.Vector(-4800.0, -2755.0, 960.0)))
    rails.append(Part.makeBox(25600.0, 45.0, 45.0, App.Vector(-4800.0, -2730.0, 580.0)))
    add_part(doc, root, "Coastal_Guardrail", Part.makeCompound(rails), tol=2.0)

    # Ocean Surface + Subtle Wave Ridges on Right (-Y: -3150 .. -24000, Z = -620)
    ocean = Part.makeBox(36000.0, 22000.0, 180.0, App.Vector(-9000.0, -25150.0, -800.0))
    add_part(doc, root, "Coastal_Ocean_Water", ocean, tol=5.0)

    waves = []
    for wy in (-4200.0, -6800.0, -10400.0, -14800.0):
        for wx in range(-5000, 21000, 4200):
            waves.append(Part.makeBox(2600.0, 160.0, 45.0, App.Vector(float(wx), wy, -625.0)))
    add_part(doc, root, "Coastal_Ocean_Foam", Part.makeCompound(waves), tol=3.0)

    # Warm Sunset Sun Orb on Right Horizon (-Y = -22000, Z = 2600)
    sun = Part.makeSphere(1650.0, App.Vector(9000.0, -23000.0, 2800.0))
    add_part(doc, root, "Coastal_Sunset_Orb", sun, tol=12.0)

    # 4. LEFT SIDE (+Y): Promenade Curb, Layered Sandstone Coastal Cliffs & Palm Trees
    curb_l = Part.makeBox(26000.0, 1600.0, 140.0, App.Vector(-5000.0, 2600.0, 0.0))
    add_part(doc, root, "Coastal_Left_Walkway", curb_l, tol=2.5)

    cliffs = []
    cliff_segs = [(-4800, 5200, 3200), (200, 5400, 4200), (5400, 6200, 3600), (11200, 5800, 4600), (16600, 4600, 3400)]
    for cx, lx, hz in cliff_segs:
        c1 = Part.makeBox(lx, 3200.0, hz, App.Vector(cx, 4150.0, 0.0))
        c2 = Part.makeBox(lx * 0.72, 2200.0, hz * 0.52, App.Vector(cx + lx * 0.14, 3750.0, 0.0))
        cliffs.append(c1.fuse(c2))
    add_part(doc, root, "Coastal_Sandstone_Cliffs", Part.makeCompound(cliffs), tol=4.0)

    trunks, fronds = [], []
    for px in (-2600.0, 1400.0, 5200.0, 9400.0, 13600.0, 17400.0):
        t, f = make_palm_tree(px, 3350.0, 140.0, h=4300.0 + (int(px) % 700), lean_y=-520.0)
        trunks.append(t); fronds.append(f)
    add_part(doc, root, "Coastal_Palm_Trunks", Part.makeCompound(trunks), tol=2.5)
    add_part(doc, root, "Coastal_Palm_Fronds", Part.makeCompound(fronds), tol=3.0)

    doc.recompute()
    for o in root.Group:
        if hasattr(o, "Shape") and not o.Shape.isNull():
            t = 35.0 if ("Orb" in o.Name or "Palm" in o.Name) else 10.0
            o.Shape.tessellate(t)

    fcstd = os.path.join(SCENE_CAD_DIR, "scene_coastal_skate.FCStd")
    step = os.path.join(SCENE_CAD_DIR, "scene_coastal_skate.step")
    glb = os.path.join(MODEL_DIR, "scene_coastal_skate.glb")
    doc.saveAs(fcstd)
    Import.export([root], step)
    Import.export([root], glb)
    print("SCENE_COASTAL_OK=" + json.dumps({"fcstd_kb": round(os.path.getsize(fcstd)/1024, 1), "glb_kb": round(os.path.getsize(glb)/1024, 1)}))


def build_skater_actor():
    """Build an articulated 1:1 FreeCAD Skateboarder (1.72m tall) + Double-Kick Skateboard with 4 wheels."""
    doc = App.newDocument("Beni_Actor_Skater_SSOT")
    root = doc.addObject("App::Part", "Skater_Root")

    # 1. Double-Kick Skateboard (Length 800mm, Width 205mm, Deck Z = 95mm)
    board_grp = doc.addObject("App::Part", "Skateboard_Group")
    root.addObject(board_grp)

    flat = Part.makeBox(520.0, 200.0, 14.0, App.Vector(-260.0, -100.0, 88.0))
    nose = Part.makeBox(145.0, 194.0, 14.0, App.Vector(0, -97.0, -7.0))
    nose.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), -18.0)
    nose.translate(App.Vector(255.0, 0, 95.0))
    tail = Part.makeBox(145.0, 194.0, 14.0, App.Vector(-145.0, -97.0, -7.0))
    tail.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), 18.0)
    tail.translate(App.Vector(-255.0, 0, 95.0))
    add_part(doc, board_grp, "Skater_Board_Deck", flat.fuse(nose).fuse(tail), tol=1.2)

    trucks = []
    for tx in (-205.0, 205.0):
        base = Part.makeBox(65.0, 52.0, 22.0, App.Vector(tx - 32.5, -26.0, 66.0))
        axle = Part.makeCylinder(8.0, 196.0, App.Vector(tx, -98.0, 29.0), App.Vector(0, 1, 0))
        hanger = Part.makeCylinder(14.0, 48.0, App.Vector(tx, 0, 29.0), App.Vector(0, 0, 1))
        trucks.append(base.fuse(axle).fuse(hanger))
    add_part(doc, board_grp, "Skater_Board_Trucks", Part.makeCompound(trucks), tol=1.2)

    wheels = []
    for tx in (-205.0, 205.0):
        for ty in (-82.0, 82.0):
            wheels.append(Part.makeCylinder(29.0, 34.0, App.Vector(tx, ty - 17.0, 29.0), App.Vector(0, 1, 0)))
    add_part(doc, board_grp, "Skater_Board_Wheels", Part.makeCompound(wheels), tol=1.2)

    # 2. Articulated Rider (sideways riding stance facing +X, looking forward +X, hip at Z=940mm)
    body_grp = doc.addObject("App::Part", "Skater_Body_Group")
    body_grp.Placement = App.Placement(App.Vector(0, 0, 940.0), App.Rotation())
    root.addObject(body_grp)

    # Hoodie Torso + Pelvis + Neck + Head + Cap
    pelvis = Part.makeBox(160.0, 300.0, 140.0, App.Vector(-80.0, -150.0, -70.0))
    torso = Part.makeBox(200.0, 360.0, 440.0, App.Vector(-100.0, -180.0, 60.0))
    add_part(doc, body_grp, "Skater_Hoodie_Torso", pelvis.fuse(torso), tol=1.8)

    neck = Part.makeCylinder(48.0, 85.0, App.Vector(10.0, 0, 490.0), App.Vector(0, 0, 1))
    head = Part.makeSphere(108.0, App.Vector(25.0, 0, 645.0))
    add_part(doc, body_grp, "Skater_Head", neck.fuse(head), tol=1.8)

    cap_dome = Part.makeSphere(114.0, App.Vector(22.0, 0, 665.0))
    cap_clip = Part.makeBox(300.0, 300.0, 180.0, App.Vector(-130.0, -150.0, 660.0))
    brim = Part.makeBox(115.0, 160.0, 16.0, App.Vector(75.0, -80.0, 675.0))
    add_part(doc, body_grp, "Skater_Cap", cap_dome.common(cap_clip).fuse(brim), tol=1.8)

    # Front Stance Leg (planted on front deck X=+140, Z=102)
    fleg_grp = doc.addObject("App::Part", "Skater_Front_Leg")
    fleg_grp.Placement = App.Placement(App.Vector(110.0, 30.0, -50.0), App.Rotation())
    body_grp.addObject(fleg_grp)
    f_thigh = Part.makeCylinder(64.0, 410.0, App.Vector(0, 0, 0), App.Vector(0.18, 0, -1))
    f_shin = Part.makeCylinder(48.0, 410.0, App.Vector(70.0, 0, -390.0), App.Vector(-0.10, 0, -1))
    f_shoe = Part.makeBox(245.0, 96.0, 68.0, App.Vector(-40.0, -48.0, -840.0))
    add_part(doc, fleg_grp, "Skater_Front_Leg_Mesh", f_thigh.fuse(f_shin), tol=1.8)
    add_part(doc, fleg_grp, "Skater_Front_Shoe", f_shoe, tol=1.5)

    # Rear Push Leg (articulated for dynamic pushing off asphalt + placing on rear tail!)
    rleg_grp = doc.addObject("App::Part", "Skater_Push_Leg")
    rleg_grp.Placement = App.Placement(App.Vector(-110.0, -30.0, -50.0), App.Rotation())
    body_grp.addObject(rleg_grp)
    r_thigh = Part.makeCylinder(64.0, 410.0, App.Vector(0, 0, 0), App.Vector(-0.14, 0, -1))
    r_shin = Part.makeCylinder(48.0, 410.0, App.Vector(-55.0, 0, -390.0), App.Vector(0.06, 0, -1))
    r_shoe = Part.makeBox(245.0, 96.0, 68.0, App.Vector(-110.0, -48.0, -840.0))
    add_part(doc, rleg_grp, "Skater_Push_Leg_Mesh", r_thigh.fuse(r_shin), tol=1.8)
    add_part(doc, rleg_grp, "Skater_Push_Shoe", r_shoe, tol=1.5)

    # Left & Right Balance Arms (pivoted at shoulders Z=440)
    for label, sy, ang_y in [("Front", 215.0, -48.0), ("Rear", -215.0, 52.0)]:
        arm_grp = doc.addObject("App::Part", f"Skater_Arm_{label}")
        arm_grp.Placement = App.Placement(App.Vector(0, sy, 435.0), App.Rotation())
        body_grp.addObject(arm_grp)
        ua = Part.makeCylinder(42.0, 310.0, App.Vector(0, 0, 0), App.Vector(math.sin(math.radians(ang_y)), 0.15 * (1 if sy > 0 else -1), -math.cos(math.radians(ang_y))))
        ex = 300.0 * math.sin(math.radians(ang_y))
        ez = -300.0 * math.cos(math.radians(ang_y))
        fa = Part.makeCylinder(34.0, 270.0, App.Vector(ex, 40 * (1 if sy > 0 else -1), ez), App.Vector(math.sin(math.radians(ang_y * 1.15)), 0, -0.35))
        add_part(doc, arm_grp, f"Skater_Arm_{label}_Mesh", ua.fuse(fa), tol=1.8)

    doc.recompute()
    for o in doc.Objects:
        if hasattr(o, "Shape") and not o.Shape.isNull():
            o.Shape.tessellate(1.8)

    fcstd = os.path.join(SCENE_CAD_DIR, "actor_skater.FCStd")
    step = os.path.join(SCENE_CAD_DIR, "actor_skater.step")
    glb = os.path.join(MODEL_DIR, "actor_skater.glb")
    doc.saveAs(fcstd)
    Import.export([root], step)
    Import.export([root], glb)
    print("ACTOR_SKATER_OK=" + json.dumps({"fcstd_kb": round(os.path.getsize(fcstd)/1024, 1), "glb_kb": round(os.path.getsize(glb)/1024, 1)}))


build_coastal_scene()
build_skater_actor()
