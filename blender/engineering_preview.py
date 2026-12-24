from pathlib import Path
import hashlib
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector


def shader(name, rgb, metal, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*rgb,1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    return m


def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()


def make_scene(source, dst):
    data = json.loads((source/"native.json").read_text("utf8"))
    package = source/"thigh.npz"
    if hashlib.sha256(package.read_bytes()).hexdigest()!=data["mesh"]:
        raise ValueError("mesh identity")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = True
    scene.cycles.seed = 61
    scene.render.resolution_x,scene.render.resolution_y = 960,540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.fps = 24
    scene.world = bpy.data.worlds.new("BeniStudio")
    scene.world.color = (.10,.125,.16)
    view = scene.view_settings
    view.view_transform = "AgX"
    view.exposure = -.4
    target = (-.308,.21,.055)
    def place(obj,pos):
        scene.collection.objects.link(obj)
        obj.location = pos
        return obj
    for k,position,color,power,span in (
        ("Main",(-1.,1.2,1.5),(1.,.92,.84),54.,1.65),
        ("Edge",(.4,-.82,1.12),(.69,.83,1.),68.,1.21),
        ("Soft",(.91,.95,.23),(.82,.89,1.),14.,.83)):
        lamp = bpy.data.lights.new(k,"AREA")
        lamp.energy, lamp.color, lamp.size = power,color,span
        aim(place(bpy.data.objects.new(k,lamp),position),target)
    matte = shader("PC-ABS",(.69,.70,.68),.045,.31)
    gun = shader("Seal",(.013,.015,.018),.24,.34)
    brass = shader("Brass",(.62,.31,.08),.85,.23)
    ember = shader("Probe",(.89,.139,.016),.16,.3)
    pieces = {}
    with np.load(package) as pack:
        for j,key in enumerate(data["order"]):
            mesh = bpy.data.meshes.new(key)
            mesh.from_pydata((pack[f"p{j}_v"]*.01).tolist(),[],pack[f"p{j}_i"].tolist())
            mesh.update()
            if mesh.validate() or len(mesh.polygons)!=data["shapes"][key]["facets"]:
                raise ValueError(key)
            mesh.materials.append([matte,matte,ember,gun,brass,matte,matte,gun,gun][j])
            obj = place(bpy.data.objects.new(key,mesh),(0,0,0))
            pieces[key] = obj
            for polygon in mesh.polygons:
                polygon.use_smooth = True
            mesh.set_sharp_from_angle(angle=math.radians(24))
    camera = bpy.data.cameras.new("Macro")
    camera.lens = 58.
    camera.clip_start = .01
    scene.camera = place(bpy.data.objects.new("Macro",camera),(.72,2.87,.88))
    aim(scene.camera,target)
    bpy.ops.mesh.primitive_plane_add(size=40,location=(0,0,-.28))
    bpy.context.object.data.materials.append(shader("Floor",(.014,.021,.029),.21,.42))
    lid = pieces["Thigh_Service_Hatch_Left"]
    scene.frame_end = 48
    for frame, move in ((1,0.),(12,0.),(36,.37),(48,.37)):
        for obj in (lid,pieces["Thigh_Service_Screw_Left"]):
            obj.location.y = move
            obj.keyframe_insert(data_path="location",frame=frame)
    scene.frame_set(1)
    scene.render.filepath = "//proof.png"
    path = str(dst/"thigh.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path,compress=True)
    bpy.ops.wm.open_mainfile(filepath=path)
    scene = bpy.context.scene
    positions = []
    for frame,filename in ((1,"assembled"),(48,"removed")):
        scene.frame_set(frame)
        positions.append(bpy.data.objects["Thigh_Service_Hatch_Left"].matrix_world.translation.y)
        scene.render.filepath = str(dst/(filename+".png"))
        bpy.ops.render.render(write_still=True)
    if abs(positions[1]-positions[0]-.37)>1e-6:
        raise ValueError("stale transform")
    summary = dict(blender=bpy.app.version_string,engine=scene.render.engine,mesh=data["mesh"],pieces=list(pieces),
                   lid_mm=[p*100 for p in positions], render_size=[scene.render.resolution_x,scene.render.resolution_y])
    (dst/"render.json").write_text(json.dumps(summary,indent=1),"utf8")


if __name__=="__main__":
    args = sys.argv[sys.argv.index("--")+1:]
    make_scene(*[Path(a).resolve() for a in args])
