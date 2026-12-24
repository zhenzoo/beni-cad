from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import *
import intro_motion as track
from assembly_sources import WORK
from dataclasses import replace

def footage(a):
    first,={name.split(":")[0] for name in a.shots}
    if first not in {"battery","batteryfull"}:raise KeyError(first)
    single=first=="battery"
    rows={first:[dict(group=first,local=i,**track.battery(i,single)) for i in range(track.PACK+1)]}
    shots=selections(a,rows)
    srcs=[Path(__file__),Path(track.__file__),track.BASE/"assembly.npz",track.BASE/"assembly.json",
          ROOT/"blender/pack_sequence.py",ROOT/"blender/pack_studio.py",ROOT/"blender/shot_design.py"]
    if not single:
        stage=Stage(a)
        stage.set(stage.visible_body())
        stage.lighting(-.614)
        def draw(row,dt):
            stage.stamp(row,View(**row["view"]),dict(weight=row["opacity"],fit=row["max_fit_mm"]))
        stage.start(shots,srcs,draw)
        return
    original=track.BASE/"pack_assembly.blend"
    bpy.ops.wm.open_mainfile(filepath=str(original))
    sc=bpy.context.scene
    sc.frame_set(1)
    if sc["freecad_sha256"]!=sha(track.BASE/"assembly.FCStd"):raise ValueError("battery revision")
    for pool in (bpy.data.objects,bpy.data.lights,bpy.data.cameras,bpy.data.materials):
        for obj in pool:
            if obj.animation_data:obj.animation_data_clear()
            if getattr(obj,"node_tree",None) and obj.node_tree.animation_data:obj.node_tree.animation_data_clear()
    floor=bpy.data.objects["Studio • floor"]
    sc.camera.data.dof.use_dof=False
    sc.camera.data.clip_start=.002
    sc.camera.data.clip_end=220.
    sc.eevee.taa_render_samples=a.samples
    sc.eevee.use_raytracing=False
    sc.render.resolution_percentage=100
    sc.render.resolution_x=a.width
    sc.render.resolution_y=round(a.width*9/16)
    sc.render.image_settings.file_format="PNG"
    sc.render.image_settings.color_mode="RGB"
    sc.render.image_settings.compression=11
    sc.render.use_persistent_data=True
    sc.render.use_overwrite=True
    sc.render.use_motion_blur=False
    def draw(row,dt):
        v=View(**row["view"])
        lens(sc,v)
        floor.location.z=row["floor_mm"]*U
    def verify(row):
        v=View(**row["view"])
        x=np.asarray(sc.camera.matrix_world.translation)/U
        if np.max(abs(x-v.camera()[0]))>.001 or abs(sc.camera.data.lens-v.lens)>.001:raise ValueError("camera transform")
        if bpy.data.objects["Battery_QuickRelease_Latch_Right"].hide_render:raise ValueError("latch")
        return dict(view=row["view"],floor_mm=floor.location.z/U,fit=row["max_fit_mm"],weight=1.-row["opacity"],position=x)
    publish(sc,a,shots,srcs+[original,ROOT/"blender/product_studio.py",track.FULL/"catalog.json",AS_BUILT/"studio04/local_bounds.json"],draw,verify)

if __name__=="__main__":footage(options())
