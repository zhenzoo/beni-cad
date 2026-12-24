import os, json, FreeCAD, Part, Import

out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "probe_out")
doc = FreeCAD.newDocument("FreeCAD_Probe")
asm = doc.addObject("App::Part", "Beni_Assembly")

box = Part.makeBox(100, 80, 60)
s1 = box.makeFillet(5, box.Edges)
s1.tessellate(0.2)
chassis = doc.addObject("Part::Feature", "Chassis_Core")
chassis.Shape = s1
asm.addObject(chassis)

s2 = Part.makeCylinder(45, 22)
s2.tessellate(0.2)
wheel = doc.addObject("Part::Feature", "Wheel_Left")
wheel.Shape = s2
wheel.Placement = FreeCAD.Placement(FreeCAD.Vector(50, -25, 0), FreeCAD.Rotation(FreeCAD.Vector(1,0,0), 90))
asm.addObject(wheel)

doc.recompute()
glb_path = os.path.join(out_dir, "probe_mesh.glb")
Import.export([asm], glb_path)
print("GLB_BYTES=", os.path.getsize(glb_path))
