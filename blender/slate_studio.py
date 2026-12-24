import sys
import time
import math
import json
import hashlib
import argparse
from pathlib import Path
from types import SimpleNamespace
import bpy
import numpy as np
from mathutils import Matrix,Vector

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from drive_cycles import make_scene,load_geometry,pose,position,U,WORK
from rig_motion import motion_frames,cast
from kinematics import closure
from shot_design import View


def cyclorama(scene,strength=1.):
    w=bpy.data.worlds.new("Slate • seamless horizon")
    w.use_nodes=True
    tree=w.node_tree
    node=tree.nodes.new
    link=tree.links.new
    bg=tree.nodes.get("Background")
    bg.inputs["Strength"].default_value=strength
    bg.location=(310,140)
    tree.nodes.get("World Output").location=(555,140)
    tex=node("ShaderNodeTexCoord")
    tex.location=(-802,114)
    axis=node("ShaderNodeSeparateXYZ")
    axis.location=(-580,207)
    link(tex.outputs["Normal"],axis.inputs[0])
    gradient=node("ShaderNodeMapRange")
    gradient.location=(-370,196)
    gradient.inputs["From Min"].default_value=-.61
    gradient.inputs["From Max"].default_value=.67
    link(axis.outputs["Z"],gradient.inputs["Value"])
    sweep=node("ShaderNodeValToRGB")
    sweep.location=(-155,228)
    ramp=sweep.color_ramp
    ramp.interpolation='B_SPLINE'
    ramp.elements[0].color=(.117,.153,.204,1.)
    ramp.elements[1].color=(.012,.016,.024,1.)
    ramp.elements.new(.26).color=(.028,.039,.056,1.)
    ramp.elements.new(.47).color=(.010,.015,.024,1.)
    ramp.elements.new(.83).color=(.064,.083,.104,1.)
    link(gradient.outputs["Result"],sweep.inputs["Fac"])
    path=node("ShaderNodeLightPath")
    path.location=(-257,-54)
    bounce=node("ShaderNodeMixRGB")
    bounce.location=(106,55)
    bounce.inputs[1].default_value=(.072,.087,.114,1.)
    gloss=node("ShaderNodeMixRGB")
    gloss.location=(-580,-226)
    gloss.inputs[1].default_value=(.084,.097,.127,1.)
    gloss.inputs[2].default_value=(.375,.39,.43,1.)
    link(path.outputs["Is Glossy Ray"],gloss.inputs["Fac"])
    link(gloss.outputs[0],bounce.inputs[1])
    link(path.outputs["Is Camera Ray"],bounce.inputs["Fac"])
    link(sweep.outputs["Color"],bounce.inputs[2])
    link(bounce.outputs[0],bg.inputs[0])
    scene.world=w


def rig(scene,center=(-.36,.69,-.25),radius=1.,az=90.,watts=1.):
    group=bpy.data.collections.new("Studio • four softboxes")
    scene.collection.children.link(group)
    rot=Matrix.Rotation(math.radians(az-90.),3,"Z")
    for name,loc,energy,w,h,tint in [
            ("Key • silk",(1.53,1.85,1.83),126.,1.41,1.9,(1.,.956,.898)),
            ("Rim • cool",(-.62,-1.44,1.14),96.,2.05,.40,(.767,.884,1.)),
            ("Fill • strip",(-1.89,1.14,-.23),36.,.56,1.72,(.88,.933,1.)),
            ("Top • contour",(.035,-.134,2.39),51.,1.92,.73,(1.,.985,.958))]:
        spec=bpy.data.lights.new(name,'AREA')
        spec.shape='RECTANGLE'
        spec.energy=energy*radius*radius*watts
        spec.size=w*radius
        spec.size_y=h*radius
        spec.color=tint
        obj=bpy.data.objects.new(name,spec)
        group.objects.link(obj)
        position(obj,Vector(center)+rot@Vector(loc)*radius,center)
        obj["power_W"]=spec.energy
    cyclorama(scene)
    scene.view_settings.exposure=-.54
    scene.render.film_transparent=False


def seamless(scene,focus=(0.,0.),span=9.,z=0.):
    corners=[(i*span,j*span,0.) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    data=bpy.data.meshes.new("Studio • floor")
    data.from_pydata(corners,[],[(0,1,2,3)])
    obj=bpy.data.objects.new(data.name,data)
    obj.location=(*focus,z)
    scene.collection.objects.link(obj)
    m=bpy.data.materials.new("Basalt • micro reflection")
    m.use_nodes=True
    if hasattr(m,"surface_render_method"):
        m.surface_render_method='DITHERED'
    tree=m.node_tree
    node=tree.nodes.new
    link=tree.links.new
    p=tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(.037,.047,.062,1.)
    p.inputs["Metallic"].default_value=.11
    p.inputs["Roughness"].default_value=.36
    p.inputs["Coat Weight"].default_value=.118
    p.inputs["Coat Roughness"].default_value=.28
    p.location=(140,200)
    tree.nodes.get("Material Output").location=(520,200)
    uv=node("ShaderNodeTexCoord")
    uv.location=(-844,124)
    noise=node("ShaderNodeTexNoise")
    noise.location=(-513,156)
    noise.inputs["Scale"].default_value=171.
    noise.inputs["Detail"].default_value=2.
    link(uv.outputs["Object"],noise.inputs["Vector"])
    relief=node("ShaderNodeBump")
    relief.location=(-151,104)
    relief.inputs["Distance"].default_value=U*.012
    relief.inputs["Strength"].default_value=.158
    link(noise.outputs["Fac"],relief.inputs["Height"])
    link(relief.outputs["Normal"],p.inputs["Normal"])
    distance=node("ShaderNodeVectorMath")
    distance.operation='LENGTH'
    distance.location=(-559,-182)
    link(uv.outputs["Object"],distance.inputs[0])
    fade=node("ShaderNodeMapRange")
    fade.location=(-310,-228)
    fade.interpolation_type='SMOOTHERSTEP'
    fade.inputs["From Min"].default_value=span*.32
    fade.inputs["From Max"].default_value=span*.963
    fade.inputs["To Min"].default_value=1.
    fade.inputs["To Max"].default_value=0.
    link(distance.outputs["Value"],fade.inputs["Value"])
    link(fade.outputs["Result"],p.inputs["Alpha"])
    data.materials.append(m)
    return obj


def setup_view(scene,engine="EEVEE"):
    scene.render.engine=("BLENDER_EEVEE" if bpy.app.version>=(5,0,0) else "BLENDER_EEVEE_NEXT") if engine=="EEVEE" else "CYCLES"
    if engine=="EEVEE":
        scene.eevee.taa_samples=24
        scene.eevee.taa_render_samples=48
        scene.eevee.use_raytracing=True
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!='VIEW_3D':
                continue
            s=area.spaces.active
            s.overlay.show_overlays=False
            s.show_gizmo=False
            s.clip_end=150.
            s.clip_start=.005
            s.lens=scene.camera.data.lens
            s.region_3d.view_distance=(scene.camera.location-Vector(scene["focus_m"])/scene.unit_settings.scale_length).length
            s.region_3d.view_location=Vector(scene["focus_m"])/scene.unit_settings.scale_length
            s.region_3d.view_rotation=scene.camera.matrix_world.to_quaternion()
            s.region_3d.view_perspective='CAMERA'
            s.region_3d.view_camera_zoom=4.
            s.shading.type='RENDERED'
            s.shading.use_scene_lights_render=True
            s.shading.use_scene_world_render=True


def signcheck(path):
    meta=json.loads((path/"assembly.json").read_text("utf8"))
    f=path/"assembly.FCStd"
    if f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest()!=meta["sha256"]:
        raise RuntimeError("Mesh receipt and CAD file disagree")
    return meta


def store_file(scene,dest,lens=58.):
    scene.render.resolution_percentage=100
    scene.render.resolution_x=2560
    scene.render.resolution_y=1440
    scene.render.filepath="//"+dest.stem+"_F12.png"
    bpy.context.preferences.filepaths.save_version=0
    setup_view(scene)
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(dest))
    sc=bpy.context.scene
    assets=[o for o in sc.objects if o.get("cad_id")]
    lamps=[o.data for o in sc.objects if o.type=="LIGHT"]
    data={"engine":sc.render.engine,"camera_mm":sc.camera.data.lens,"look":sc.view_settings.look,
          "freecad_sha256":sc["freecad_sha256"],"count":len(assets),"visible":sum(not o.hide_render for o in assets),
          "lamps_w":[l.energy for l in lamps],"materials":sorted(set(o.active_material.name for o in assets)),
          "no_occlusion_node":[o.name for o in assets if not any(n.type=="AMBIENT_OCCLUSION" for n in o.active_material.node_tree.nodes)]}
    if len(lamps)!=4 or abs(sc.camera.data.lens-lens)>.0001 or data["no_occlusion_node"] or not data["visible"]:
        raise ValueError(data)
    dest.with_suffix(".receipt.json").write_text(json.dumps(data,indent=1),encoding="utf8")
    print("Native readback",data,flush=True)
    return sc

def leg_view(mode,angle=90.):
    hip=-math.atan2(92.,341.)
    knee=math.atan2(-215*341+317*92,215*92+317*341)
    if mode in ("match","closed","seam"):
        view=View(90.,0.,(-31.,76.,10.2),90.,960.,540.,1170.)
    elif mode=="hero":
        view=View(61.,12.,(-41.,71.,-9.5),151.,960.,540.,58.)
    elif mode=="macro":
        view=View(115.,29.,(-5.,77.,.78),72.,960.,540.,89.)
    elif mode=="heel":
        view=View(31.,-18.,(-29.,70.,-5.4),106.,960.,540.,73.)
    elif mode=="shaft":
        view=View(73.,8.,(-65.,75.,15.3),66.,960.,540.,93.)
    elif mode=="fold":
        hip=.30
        knee=.65
        view=View(68.,16.,(-31.,70.,-28.),154.,960.,540.,58.)
    elif mode=="reverse":
        view=View(-81.,-6.,(-48.,64.,-24.),134.,960.,540.,78.)
    elif mode=="round":
        view=View(angle,9.,(-48.,64.,-24.),138.,960.,540.,78.)
    else:
        raise KeyError(mode)
    def showing(name,tag):
        if tag in ("input","base","belt","driver","driver_cage","hip_case","hip_balls","pulley"):
            return False
        if mode in ("match","macro","seam") and name.startswith(("Thigh_Service_Hatch","Thigh_Service_Screw","Thigh_Service_Cover")):
            return False
        if name.startswith(("Hip_Flange","Hip_Journal","Hip_Mount","Hip_Bearing","Hip_Retain","Hip_Crown","Knee_Stator","Knee_Rotor","Knee_Pilot","Knee_Aft","Knee_Shaft_Clip","Knee_Spindle_Spacers")):
            return False
        if name.startswith(("Hip_Driven_","Hip_Main_","Hip_Bearing_","Hip_Pulley_","Knee_Coaxial_","Knee_Motor_")):
            return False
        return True
    return SimpleNamespace(hip=hip,state=closure(knee),view=view,frames=motion_frames(hip,knee),visible=showing)


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("job")
    cli.add_argument("--device",default="CUDA",choices=["CUDA","OPTIX","NONE"])
    cli.add_argument("--width",type=int,default=1280)
    cli.add_argument("--samples",type=int,default=8)
    cli.add_argument("--denoise",choices=["OPENIMAGEDENOISE","OPTIX","NONE"],default="OPTIX")
    cli.add_argument("--shots",nargs="+",default=["match","hero","macro"])
    cli.add_argument("--out",default="slate")
    cli.add_argument("--save",action="store_true")
    cli.add_argument("--watts",type=float,default=1.)
    cli.add_argument("--angle",type=float,default=90.)
    cli.add_argument("--exposure",type=float,default=-.54)
    args=cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.studio=True
    scene=make_scene(args)
    scene.name="Beni • wheel leg"
    path=WORK/args.job
    signcheck(path)
    start=time.time()
    objects=load_geometry(scene,path)
    rig(scene,watts=args.watts)
    scene.view_settings.exposure=args.exposure
    print("Prepared",len(objects),time.time()-start,flush=True)
    for mode in args.shots:
        frame=leg_view(mode,args.angle)
        begin=time.time()
        pose(scene,objects,frame)
        scene.render.filepath=str(path/(args.out+"_"+mode+".png"))
        bpy.ops.render.render(write_still=True)
        print("Completed",mode,time.time()-begin,time.time()-start,flush=True)
    if args.save:
        frame=leg_view("hero")
        pose(scene,objects,frame)
        scene["focus_m"]=[v*.001 for v in frame.view.target]
        bpy.context.view_layer.update()
        store_file(scene,path/(args.out+".blend"))


if __name__=="__main__":
    main()
