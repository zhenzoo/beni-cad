import argparse
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np


def tone(name,rgb,rough,metal):
    mat=bpy.data.materials.new(name=name)
    if not mat.node_tree:
        mat.use_nodes=True
    bs=mat.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*rgb,1)
    bs.inputs["Metallic"].default_value=metal
    bs.inputs["Roughness"].default_value=rough
    return mat


def material(k):
    if "_Mask_" in k or k.endswith("_BareStep"):
        return "FR4"
    if k.endswith(("_Cap_Pattern","_Wet_Pattern","_CapLand_Pattern","_Term","_Shield","_Wet","_Spheres_Pattern","_Skirt")):
        return "Ni"
    if k.endswith("_C_Case_Pattern"):
        return "MLCC"
    if k.endswith(("_Substrate","_Base")):
        return "Chip"
    if "_U" in k or "_L1" in k:
        return "ASIC"
    if k in ("Study_Core","Study_Seal","Study_Copper"):
        return {"Study_Core":"PI","Study_Seal":"Ink","Study_Copper":"Cu"}[k]
    if k.endswith(("_Fingers","_Contacts")):
        return "Au"
    if k.endswith("_Latch"):
        return "POM"
    if k.endswith("_Case"):
        return "LCP"
    if k.endswith("_Foot"):
        return "Brass"
    if k.endswith(("_Cover","_M2","_Screw")) or "Ends" in k or "Joint" in k:
        return "Ni"
    if k.startswith("Head_Post"):
        return "PA"
    if k.startswith("Camera"):
        return "PI" if k=="CameraTail" else "Photo"
    return "Base"


def build(source):
    pal={
        "FR4":((.009,.067,.057),.58,.125),"PI":((.65,.138,.007),.47,.075),"Ink":((.75,.18,.008),.4,.03),
        "Chip":((.015,.055,.026),.36,.1),"ASIC":((.036,.048,.058),.44,.22),"MLCC":((.54,.332,.164),.55,.082),
        "Cu":((.99,.56,.109),.29,.64),"Au":((1.,.64,.162),.25,.79),"Ni":((.54,.63,.68),.28,.85),
        "LCP":((.08,.116,.125),.49,.05),"POM":((.68,.765,.745),.4,.04),"PA":((.136,.169,.17),.52,.01),
        "Brass":((.65,.37,.11),.39,.69),"Photo":((.03,.027,.055),.43,.18),"Base":((.052,.072,.081),.4,.18)
    }
    mats={k:tone(k,*v) for k,v in pal.items()}
    with np.load(source) as f:
        for file in sorted(f.files):
            if not file.endswith("_v"):
                continue
            key=file[:-2]
            mesh=bpy.data.meshes.new(key)
            mesh.from_pydata(f[file].tolist(),[],f[key+"_f"].tolist())
            mesh.update()
            ob=bpy.data.objects.new(key,mesh)
            bpy.context.collection.objects.link(ob)
            mesh.materials.append(mats[material(key)])
            if key=="Study_Seal":
                ob.hide_render=True
            if key.startswith("Head_Bed"):
                ob.hide_render=True
    return mats


def lamp(where,to,watts,span,hue):
    data=bpy.data.lights.new("Soft","AREA")
    data.energy=watts
    data.shape="DISK"
    data.size=span
    data.color=hue
    ob=bpy.data.objects.new("Soft",data)
    bpy.context.collection.objects.link(ob)
    ob.location=Vector(where)
    ob.rotation_euler=(Vector(to)-ob.location).to_track_quat("-Z","Y").to_euler()


def paint(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.samples=args.samples
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=5
    scene.cycles.seed=41
    scene.render.resolution_x=args.width
    scene.render.resolution_y=int(args.width*.75)
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.view_settings.view_transform="AgX"
    scene.view_settings.look="AgX - Medium High Contrast"
    scene.world=bpy.data.worlds.new("Chamber")
    if not scene.world.node_tree:
        scene.world.use_nodes=True
    tree=scene.world.node_tree
    n=tree.nodes.get("Background")
    n.inputs["Color"].default_value=(.32,.38,.44,1)
    n.inputs["Strength"].default_value=.39
    eye=tree.nodes.new("ShaderNodeLightPath")
    bg=tree.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value=(.006,.014,.018,1)
    mix=tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(eye.outputs["Is Camera Ray"],mix.inputs[0])
    tree.links.new(n.outputs[0],mix.inputs[1])
    tree.links.new(bg.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],tree.nodes.get("World Output").inputs[0])
    build(args.mesh)
    centre=(-10,4,79)
    lamp((-70,-48,154),centre,140000,97,(1.,.92,.84))
    lamp((32,60,115),centre,95000,54,(.58,.83,1.))
    lamp((-108,44,65),centre,75000,57,(.89,.98,1.))
    lamp((-45,-25,39),centre,45000,41,(.94,.72,.47))
    lamp((32,-73,80),centre,34000,29,(.86,.93,1.))
    lamp((-59,-5,78),(-27,5,78),3800,14,(1.,.82,.7))
    data=bpy.data.cameras.new("Scope")
    cam=bpy.data.objects.new("Scope",data)
    bpy.context.collection.objects.link(cam)
    scene.camera=cam
    data.type="ORTHO"
    data.clip_end=800
    views={
        "assembly":((-4.,0.,77.5),(-1.,-1.15,.59),108.),
        "bridge":((-31.1,4.9,78.45),(-.77,-1.,.02),33.),
        "mouth":((-26.7,3.75,72.81),(-.18,-1.,.155),15.8)
    }
    args.out.mkdir(parents=True,exist_ok=True)
    for k,(target,ray,extent) in views.items():
        if args.view and k not in args.view:
            continue
        for ob in scene.objects:
            if ob.name.startswith("Head_Post"):
                ob.hide_render=k=="mouth"
        aim=Vector(target)
        cam.location=aim+Vector(ray).normalized()*280.
        cam.rotation_euler=(aim-cam.location).to_track_quat("-Z","Y").to_euler()
        data.ortho_scale=extent
        scene.render.filepath=str(args.out/("fit-"+k+".png"))
        bpy.ops.render.render(write_still=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--mesh",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--width",type=int,default=1440)
    p.add_argument("--samples",type=int,default=24)
    p.add_argument("--view",nargs="*")
    paint(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
