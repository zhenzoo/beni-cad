from pathlib import Path
import json
import os

import bpy

stage = Path(os.environ["BENI_BEHIND"]) / "workbench"
scene = bpy.context.scene
file = Path(bpy.data.filepath)
job = {"transmission":(1,64), "knee_section":(1,44), "leg_shell":(1,1)}
lo, hi = job[file.stem]
folder = stage / file.stem
folder.mkdir(parents=True,exist_ok=True)
objects = list(scene.objects)
stats = dict(name=file.name,objects=len(objects),meshes=sum(obj.type=="MESH" for obj in objects),
             camera=scene.camera.name,source_range=[scene.frame_start,scene.frame_end],
             rendered=[lo,hi],version=list(bpy.app.version))
assert scene.frame_start<=lo<=hi<=scene.frame_end
scene.render.engine="BLENDER_WORKBENCH"
scene.render.resolution_x=1440
scene.render.resolution_y=810
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.render.image_settings.color_mode="RGBA"
scene.render.image_settings.color_depth="8"
scene.render.image_settings.compression=25
scene.render.film_transparent=True
scene.render.use_compositing=False
scene.render.use_sequencer=False
shade=scene.display.shading
shade.light="STUDIO"
shade.color_type="MATERIAL"
shade.show_cavity=True
shade.cavity_type="BOTH"
shade.show_object_outline=True
scene.display.render_aa="8"
scene.frame_start=lo
scene.frame_end=hi
scene.render.filepath=str(folder/"pose_####")
bpy.ops.render.render(animation=True)
assert all((folder/f"pose_{k:04}.png").stat().st_size>1024 for k in range(lo,hi+1))
(folder/"scene.json").write_text(json.dumps(stats,indent=2),encoding="utf8")
