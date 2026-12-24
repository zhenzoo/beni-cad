import os, json, FreeCAD, Part, Import, Mesh

out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "probe_out")
os.makedirs(out_dir, exist_ok=True)

doc = FreeCAD.newDocument("FreeCAD_Probe")
asm = doc.addObject("App::Part", "Beni_Assembly")

box = Part.makeBox(100, 80, 60)
chassis = doc.addObject("Part::Feature", "Chassis_Core")
chassis.Shape = box.makeFillet(5, box.Edges)
asm.addObject(chassis)

wheel = doc.addObject("Part::Feature", "Wheel_Left")
wheel.Shape = Part.makeCylinder(45, 22)
wheel.Placement = FreeCAD.Placement(FreeCAD.Vector(50, -25, 0), FreeCAD.Rotation(FreeCAD.Vector(1,0,0), 90))
asm.addObject(wheel)

doc.recompute()

fcstd_path = os.path.join(out_dir, "probe.FCStd")
step_path = os.path.join(out_dir, "probe.step")
glb_path = os.path.join(out_dir, "probe.glb")
gltf_path = os.path.join(out_dir, "probe.gltf")
obj_path = os.path.join(out_dir, "probe.obj")

doc.saveAs(fcstd_path)
res = {
    "fcstd_bytes": os.path.getsize(fcstd_path),
    "chassis_vol_mm3": round(chassis.Shape.Volume, 2),
    "wheel_vol_mm3": round(wheel.Shape.Volume, 2),
}

for key, fn, path in [
    ("step", lambda p: Import.export([asm], p), step_path),
    ("glb", lambda p: Import.export([asm], p), glb_path),
    ("gltf", lambda p: Import.export([asm], p), gltf_path),
    ("obj", lambda p: Mesh.export([chassis, wheel], p), obj_path),
]:
    try:
        fn(path)
        res[key + "_ok"] = os.path.exists(path)
        res[key + "_bytes"] = os.path.getsize(path) if res[key + "_ok"] else 0
    except Exception as e:
        res[key + "_ok"] = False
        res[key + "_err"] = str(e)

# Check if gltf has node names
if res.get("gltf_ok"):
    with open(gltf_path, "r", encoding="utf-8") as f:
        g = json.load(f)
    res["gltf_nodes"] = [n.get("name") for n in g.get("nodes", [])]

print("PROBE_RESULT=" + json.dumps(res, ensure_ascii=False))
