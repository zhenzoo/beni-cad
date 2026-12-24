import bpy,json,os,time,hashlib
from pathlib import Path
doc=Path(bpy.data.filepath).resolve()
root=doc.parents[1]
with doc.open("rb") as fp:
    version=hashlib.file_digest(fp,"sha256").hexdigest()
work=root/"deliveries/video1_frames/engineering/assembly02/views"/version
work.mkdir(parents=True,exist_ok=True)
sc=bpy.context.scene
assert doc.name=="beni_video1_teardown.blend" and abs(sc.camera.data.lens-58.)<.01
areas=[a for a in bpy.context.screen.areas if a.type=="VIEW_3D"]
live=max(areas,key=lambda a:a.width*a.height)
v=live.spaces.active
v.shading.type="RENDERED"
v.shading.use_scene_world_render=True
v.shading.use_scene_lights_render=True
v.overlay.show_overlays=False
v.region_3d.view_perspective="CAMERA"
start=time.monotonic()
status=work/"viewport.json"

def grab():
    if Path(bpy.data.filepath).resolve()!=doc or live not in list(bpy.context.screen.areas):return
    screen=work/"Blender.png"
    entry=dict(file=version,p=os.getpid(),mode=v.shading.type,lens=sc.camera.data.lens,frame=sc.frame_current,engine=sc.render.engine,
        part_slots=len(sc.objects),camera=v.region_3d.view_perspective,elapsed=time.monotonic()-start)
    try:
        with bpy.context.temp_override(window=bpy.context.window_manager.windows[0],area=live):
            entry["draw"]=list(bpy.ops.screen.screenshot(filepath=str(screen)))
    except Exception as e:
        entry["error"]=str(e)
    status.write_text(json.dumps(entry),encoding="utf-8")

status.write_text(json.dumps({"p":os.getpid(),"mode":v.shading.type,"startup":start}),encoding="utf-8")
bpy.app.timers.register(grab,first_interval=38.)
