"""
Headless FreeCAD 1.1.4 Parametric Street Test Course Builder
Builds a real 1:1 urban street environment (mm, Z-up, ground at Z=0):
  - Paved sprint sidewalk (X: -2500 .. +2200 mm) for 8.0 m/s (28.8 km/h) high-speed run
  - 3x Speed bumps / bounce ripples (X: 2400..3500 mm, H=40 mm)
  - 150 mm Curb + 2-Step Urban Staircase (X: 4300..6100 mm, Z=150 mm -> 300 mm -> down ramp)
  - 200 mm High Urban Obstacle Block (X: 7400 mm, H=200 mm — cleared by Beni's 254 mm jump!)
  - Sidewalk curbs, grass strips, street lamps, park benches, bollards & crosswalk markings
Exports:
  - cad/street_scene.FCStd
  - cad/street_scene.step
  - web/assets/models/street_scene.glb
  - web/assets/models/street_colliders.json (Exact heightfield & AABB colliders for physics!)
"""
import os
import json
import FreeCAD as App
import Part
import Import

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAD_DIR = os.path.join(ROOT, "cad")
MODEL_DIR = os.path.join(ROOT, "web", "assets", "models")
os.makedirs(MODEL_DIR, exist_ok=True)


def add_obj(doc, grp, name, shape):
    shape.tessellate(0.8)
    obj = doc.addObject("Part::Feature", name)
    obj.Shape = shape
    obj.Label = name
    grp.addObject(obj)
    return obj


def main():
    doc = App.newDocument("Beni_Street_Scene_SSOT")
    root = doc.addObject("App::Part", "Street_Scene_Root")

    # 1. Main Asphalt Road Deck (X: -3000..10500, Y: -2200..2200, Z: -80..0)
    road = Part.makeBox(13500.0, 4400.0, 80.0, App.Vector(-3000.0, -2200.0, -80.0))
    add_obj(doc, root, "Street_Asphalt_Road", road)

    # 2. White Road Lane Markings & Crosswalk Stripes (Z: 0..3 mm)
    stripes = []
    for i in range(6):
        stripes.append(Part.makeBox(650.0, 180.0, 3.0, App.Vector(-2200.0, -1400.0 + i * 520.0, 0.0)))
    for x in range(-1000, 9500, 1200):
        stripes.append(Part.makeBox(600.0, 90.0, 3.0, App.Vector(float(x), -45.0, 0.0)))
    add_obj(doc, root, "Street_Lane_Markings", Part.makeCompound(stripes))

    # 3. Left & Right Elevated Sidewalk Curbs (Y: ±1550..±2800, H = 120 mm)
    curb_l = Part.makeBox(13500.0, 1250.0, 120.0, App.Vector(-3000.0, 1550.0, 0.0))
    curb_r = Part.makeBox(13500.0, 1250.0, 120.0, App.Vector(-3000.0, -2800.0, 0.0))
    add_obj(doc, root, "Street_Sidewalk_Curbs", curb_l.fuse(curb_r))

    # 4. Grass Strips along outer sidewalk edge (off-road visual context)
    grass_l = Part.makeBox(13500.0, 1400.0, 130.0, App.Vector(-3000.0, 2800.0, 0.0))
    grass_r = Part.makeBox(13500.0, 1400.0, 130.0, App.Vector(-3000.0, -4200.0, 0.0))
    add_obj(doc, root, "Street_Grass_Verges", grass_l.fuse(grass_r))

    # 5. Bounce / Suspension Test Speed Bumps (3x H=42 mm, L=220 mm at X=2300, 2850, 3400)
    bumps = []
    bump_colliders = []
    for bx in (2300.0, 2850.0, 3400.0):
        # Smooth trapezoid bump
        p = Part.makePolygon([
            App.Vector(bx - 130.0, -900.0, 0.0),
            App.Vector(bx - 55.0, -900.0, 42.0),
            App.Vector(bx + 55.0, -900.0, 42.0),
            App.Vector(bx + 130.0, -900.0, 0.0),
            App.Vector(bx - 130.0, -900.0, 0.0),
        ])
        b = Part.Face(p).extrude(App.Vector(0, 1800.0, 0))
        bumps.append(b)
        bump_colliders.append({"type": "bump", "x0": (bx - 130.0)/1000.0, "x1": (bx + 130.0)/1000.0, "y0": -0.9, "y1": 0.9, "h": 0.042})
    add_obj(doc, root, "Test_Speed_Bumps", Part.makeCompound(bumps))

    # 6. 150 mm Two-Step Urban Staircase + Return Ramp (X: 4300..6500 mm)
    step1 = Part.makeBox(750.0, 1800.0, 150.0, App.Vector(4300.0, -900.0, 0.0))
    step2 = Part.makeBox(950.0, 1800.0, 300.0, App.Vector(5050.0, -900.0, 0.0))
    # Smooth exit ramp from X=6000 (Z=300) down to X=6900 (Z=0)
    ramp_poly = Part.makePolygon([
        App.Vector(6000.0, -900.0, 0.0),
        App.Vector(6000.0, -900.0, 300.0),
        App.Vector(6900.0, -900.0, 0.0),
        App.Vector(6000.0, -900.0, 0.0),
    ])
    ramp = Part.Face(ramp_poly).extrude(App.Vector(0, 1800.0, 0))
    add_obj(doc, root, "Test_Urban_Stairs_150mm", step1.fuse(step2).fuse(ramp))

    # 7. 200 mm High Jump Obstacle Barrier (X: 7650..7950 mm, H=200 mm — cleared by 254 mm jump!)
    obs_bar = Part.makeBox(260.0, 1800.0, 200.0, App.Vector(7650.0, -900.0, 0.0))
    add_obj(doc, root, "Test_Jump_Obstacle_200mm", obs_bar)

    # 8. Street Lamps (4x modern urban poles along sidewalks)
    lamps = []
    for lx in (-1200.0, 2600.0, 6200.0, 9200.0):
        side = 1.0 if (int(lx) % 2400 == 0) else -1.0
        sy = side * 2050.0
        base = Part.makeCylinder(110.0, 180.0, App.Vector(lx, sy, 120.0), App.Vector(0, 0, 1))
        pole = Part.makeCylinder(45.0, 2600.0, App.Vector(lx, sy, 300.0), App.Vector(0, 0, 1))
        arm = Part.makeBox(80.0, 750.0, 65.0, App.Vector(lx - 40.0, sy - (700.0 if side > 0 else 50.0), 2820.0))
        head = Part.makeBox(260.0, 320.0, 55.0, App.Vector(lx - 130.0, sy - (820.0 if side > 0 else -500.0), 2780.0))
        lamps.append(base.fuse(pole).fuse(arm).fuse(head))
    add_obj(doc, root, "Street_Lamp_Posts", Part.makeCompound(lamps))

    # 9. Urban Park Benches & Safety Bollards
    benches = []
    for bx in (500.0, 5200.0):
        sy = 2150.0
        seat = Part.makeBox(1400.0, 420.0, 50.0, App.Vector(bx - 700.0, sy - 210.0, 520.0))
        back = Part.makeBox(1400.0, 45.0, 360.0, App.Vector(bx - 700.0, sy + 180.0, 560.0))
        leg1 = Part.makeBox(60.0, 380.0, 400.0, App.Vector(bx - 580.0, sy - 190.0, 120.0))
        leg2 = Part.makeBox(60.0, 380.0, 400.0, App.Vector(bx + 520.0, sy - 190.0, 120.0))
        benches.append(seat.fuse(back).fuse(leg1).fuse(leg2))
    add_obj(doc, root, "Street_Park_Benches", Part.makeCompound(benches))

    bollards = []
    for bx in (-2200.0, -600.0, 1200.0, 3800.0, 7000.0, 8800.0):
        for sy in (-1680.0, 1680.0):
            bollards.append(Part.makeCylinder(55.0, 680.0, App.Vector(bx, sy, 120.0), App.Vector(0, 0, 1)))
    add_obj(doc, root, "Street_Safety_Bollards", Part.makeCompound(bollards))

    doc.recompute()
    for o in root.Group:
        if hasattr(o, "Shape"):
            o.Shape.tessellate(0.8)

    fcstd_path = os.path.join(CAD_DIR, "street_scene.FCStd")
    step_path = os.path.join(CAD_DIR, "street_scene.step")
    glb_path = os.path.join(MODEL_DIR, "street_scene.glb")
    col_path = os.path.join(MODEL_DIR, "street_colliders.json")

    doc.saveAs(fcstd_path)
    Import.export([root], step_path)
    Import.export([root], glb_path)

    colliders = {
        "units": "meters",
        "x_range": [-2.6, 9.8],
        "y_range": [-1.45, 1.45],
        "features": bump_colliders + [
            {"type": "step", "name": "Step_1_150mm", "x0": 4.30, "x1": 5.05, "y0": -0.9, "y1": 0.9, "h": 0.150},
            {"type": "step", "name": "Step_2_300mm", "x0": 5.05, "x1": 6.00, "y0": -0.9, "y1": 0.9, "h": 0.300},
            {"type": "ramp", "name": "Exit_Ramp", "x0": 6.00, "x1": 6.90, "y0": -0.9, "y1": 0.9, "h0": 0.300, "h1": 0.0},
            {"type": "obstacle", "name": "Jump_Barrier_200mm", "x0": 7.65, "x1": 7.91, "y0": -0.9, "y1": 0.9, "h": 0.200},
        ],
    }
    with open(col_path, "w", encoding="utf-8") as f:
        json.dump(colliders, f, indent=2)

    print("BUILD_STREET_OK=" + json.dumps({
        "fcstd_kb": round(os.path.getsize(fcstd_path) / 1024, 1),
        "step_kb": round(os.path.getsize(step_path) / 1024, 1),
        "glb_kb": round(os.path.getsize(glb_path) / 1024, 1),
    }))


main()
