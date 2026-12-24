import bpy
import json
from pathlib import Path

path=Path(bpy.data.filepath)
scene=bpy.context.scene
if not (scene.get("freecad_sha256") and scene.camera):
    raise ValueError(path.name)
win=bpy.context.window
area=next(a for a in win.screen.areas if a.type=="VIEW_3D")
space=area.spaces.active
space.shading.type="RENDERED"
space.shading.use_scene_lights_render=True
space.shading.use_scene_world_render=True
space.overlay.show_overlays=False
space.show_gizmo=False
space.region_3d.view_perspective="CAMERA"
space.region_3d.view_camera_zoom=5.
area.tag_redraw()


def record():
    if bpy.context.scene!=scene or Path(bpy.data.filepath)!=path or area.type!="VIEW_3D":
        return None
    if scene!=win.scene or area not in list(win.screen.areas):
        return None
    filename=path.parent/(path.stem+"_viewport.png")
    with bpy.context.temp_override(window=win,area=area):
        bpy.ops.screen.screenshot_area(filepath=str(filename))
    data=dict(path=path.name,mode=space.shading.type,camera=space.region_3d.view_perspective,
              engine=scene.render.engine,angle=scene.camera.data.lens,width=area.width,height=area.height)
    filename.with_suffix(".json").write_text(json.dumps(data,indent=1),encoding="utf8")
    return None


bpy.app.timers.register(record,first_interval=26.)
