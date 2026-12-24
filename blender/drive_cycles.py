import json
import math
import os
import time
import sys
import argparse
from pathlib import Path
import bpy
from mathutils import Vector,Matrix
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from surface_finishes import finish_for
from rig_motion import carrier_offset
from belt_motion import RollingBelt
from drive_camera import frame_at

WORK=ROOT/"deliveries/video1_frames/engineering"
U=.01


def paint(item):
    finish=finish_for(item)
    label=item["material_key"]+"_"+finish.color
    if "surface_finish" in item:
        label+="_"+str(round(finish.rough*1000))+"_"+str(round(finish.size*10000))
        if item["id"].startswith(("Stereo_Window","Head_Prime_Window")):label=item["id"]+"_coating"
    if label in bpy.data.materials:
        return bpy.data.materials[label]
    m=bpy.data.materials.new(label)
    m.diffuse_color=(*finish.linear(),1.)
    m.use_nodes=True
    nodes=m.node_tree.nodes
    links=m.node_tree.links
    p=nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=m.diffuse_color
    ao=nodes.new("ShaderNodeAmbientOcclusion")
    ao.name="Contact • 0.72 mm"
    ao.location=(-944,-270)
    ao.inputs["Distance"].default_value=U*.72
    ao.samples=4
    bounce=nodes.new("ShaderNodeMapRange")
    bounce.name="Cavity return"
    bounce.location=(-689,-242)
    bounce.inputs["To Min"].default_value=.58
    bounce.inputs["To Max"].default_value=1.
    links.new(ao.outputs["AO"],bounce.inputs["Value"])
    albedo=nodes.new("ShaderNodeMixRGB")
    albedo.blend_type="MULTIPLY"
    albedo.location=(-165,-352)
    albedo.inputs["Fac"].default_value=1.
    albedo.inputs[1].default_value=m.diffuse_color
    links.new(bounce.outputs["Result"],albedo.inputs[2])
    links.new(albedo.outputs["Color"],p.inputs["Base Color"])
    p.location=(120,300)
    nodes.get("Material Output").location=(477,292)
    if item["material_key"]=="PC_ABS_WHITE":
        facing=nodes.new("ShaderNodeLayerWeight")
        facing.location=(-944,-565)
        flake=nodes.new("ShaderNodeMixRGB")
        flake.name="Mica • grazing tint"
        flake.location=(-693,-532)
        flake.inputs[1].default_value=m.diffuse_color
        flake.inputs[2].default_value=(.759,.81,.866,1.)
        links.new(facing.outputs["Fresnel"],flake.inputs["Fac"])
        links.new(flake.outputs[0],albedo.inputs[1])
    p.inputs["Metallic"].default_value=finish.metal
    p.inputs["Roughness"].default_value=finish.rough
    p.inputs["Coat Weight"].default_value=finish.coat
    p.inputs["Coat Roughness"].default_value=max(.125,finish.rough*.76)
    if finish.brush:
        socket=next(s for s in p.inputs if s.name in ("Anisotropic","Anisotropic IOR Level"))
        socket.default_value=finish.brush
    if finish.size:
        coords=nodes.new("ShaderNodeTexCoord")
        grain=nodes.new("ShaderNodeTexNoise")
        grain.noise_dimensions="3D"
        grain.inputs["Scale"].default_value=1./(U*finish.size)
        grain.inputs["Detail"].default_value=1.7
        grain.inputs["Roughness"].default_value=.61
        relief=nodes.new("ShaderNodeBump")
        relief.inputs["Strength"].default_value=finish.bump
        relief.inputs["Distance"].default_value=U*finish.depth
        links.new(coords.outputs["Object"],grain.inputs["Vector"])
        links.new(grain.outputs["Fac"],relief.inputs["Height"])
        links.new(relief.outputs["Normal"],p.inputs["Normal"])
        polish=nodes.new("ShaderNodeMapRange")
        polish.inputs["To Min"].default_value=max(.05,finish.rough-.043)
        polish.inputs["To Max"].default_value=finish.rough+.058
        links.new(grain.outputs["Fac"],polish.inputs["Value"])
        links.new(polish.outputs["Result"],p.inputs["Roughness"])
        coords.location=(-920,210)
        grain.location=(-711,240)
        relief.location=(-390,-65)
        polish.location=(-405,300)
    return m


def body(vertices,triangles,item):
    name=item["id"]
    mesh=bpy.data.meshes.new(name)
    mesh.vertices.add(len(vertices))
    mesh.vertices.foreach_set("co",(vertices*U).ravel().astype(np.float32))
    mesh.loops.add(triangles.size)
    mesh.loops.foreach_set("vertex_index",triangles.ravel().astype(np.int32))
    mesh.polygons.add(len(triangles))
    mesh.polygons.foreach_set("loop_start",np.arange(0,triangles.size,3,dtype=np.int32))
    mesh.update(calc_edges=True)
    mesh.polygons.foreach_set("use_smooth",np.ones(len(triangles),np.bool_))
    mesh.set_sharp_from_angle(angle=math.radians(32.))
    mesh.update()
    if name.startswith(("Thigh_Outer_Shell","Thigh_Service_Hatch","Thigh_Hip_Cup","Shin_Metal_Link","Shin_Wire_Lid","Knee_Hinge_Shaft")):
        y=vertices[:,1].astype(float)
        maxy=max(abs(y.min()),abs(y.max()))
        pos=y[triangles.ravel()]
        normals=np.zeros((triangles.size,3),dtype=np.float32)
        mesh.corner_normals.foreach_get("vector",normals.ravel())
        selected=(abs(normals[:,1])>.912)&(abs(abs(pos)-maxy)<.001)
        normals[selected,0]=0.
        normals[selected,2]=0.
        normals[selected,1]=np.sign(normals[selected,1])
        mesh.normals_split_custom_set(normals.tolist())
        mesh.update()
    if name in ("Battery_Pack_Housing","Battery_Pack_Nose"):
        pts=vertices[triangles.ravel(),:].astype(float)
        normals=np.zeros((triangles.size,3),np.float32)
        mesh.corner_normals.foreach_get("vector",normals.ravel())
        sign=-1. if name.endswith("Housing") else 1.
        offset=np.asarray(item.get("body_offset",(0.,0.,0.)),dtype=float)
        pts-=offset
        flat=(abs(pts[:,0]-(-56.+sign*25.5))<.0004)&(normals[:,0]*sign>.76)
        normals[flat]=[sign,0,0]
        if sign<0:
            x=pts[:,0]+81.5
            valid=(x>=5.479)&(x<=17.106)
            for ax,half,offset in ((1,26.3,0.),(2,37.5,2.)):
                c=pts[:,ax]-offset
                edge=valid&(np.abs(np.abs(c)-(half-(17.105-x)*.0192))<.0003)&(np.abs(normals[:,ax])>.91)
                normals[edge]=0.
                normals[edge,0]=-.0192
                normals[edge,ax]=np.sign(c[edge])
                normals[edge]/=np.sqrt(1.+.0192**2)
        mesh.normals_split_custom_set(normals.tolist())
        mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    obj.data.materials.append(paint(item))
    obj["cad_id"]=name
    obj["smooth_sharp_degrees"]=32.
    for key in ("motion","zh_name","mount","confidence","evidence","material_key","mass_g","solid_count"):
        if key in item:
            obj[key]=item[key]
    obj.color=obj.data.materials[0].diffuse_color
    return obj


def matrix(frame):
    value=np.asarray(frame,dtype=np.float64).copy()
    value[:3,3]*=U
    return Matrix(value.tolist())


def position(obj,loc,target):
    obj.location=Vector(loc)
    direction=(obj.location-Vector(target)).normalized()
    obj.rotation_euler=direction.to_track_quat("Z","Y").to_euler()


def lighting(scene):
    for name,loc,energy,w,h,tint in [
            ("Softbox • left",(-1.1,-1.3,1.75),91.,1.63,1.36,(1.,.947,.88)),
            ("Strip • top",(0.,.8,1.38),58.,2.2,.32,(.93,.965,1.)),
            ("Window • right",(1.70,-.23,.72),43.,.66,1.80,(.945,.976,1.)),
            ("Kicker • rim",(-.8,1.68,.5),50.,.27,1.6,(1.,.99,.93)),
            ("Return • floor",(.1,.38,-1.12),14.,1.8,.55,(.93,.912,.869))]:
        spec=bpy.data.lights.new(name,'AREA')
        spec.shape='RECTANGLE'
        spec.energy=energy
        spec.size=w
        spec.size_y=h
        spec.color=tint
        obj=bpy.data.objects.new(name,spec)
        scene.collection.objects.link(obj)
        position(obj,loc,(0.,.38,0.))
    world=bpy.data.worlds.new("Cyclorama")
    world.use_nodes=True
    bg=world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value=(.68,.708,.724,1.)
    bg.inputs[1].default_value=.45
    scene.world=world


def make_scene(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.name="BENI • Power transmission"
    scene.unit_settings.system="METRIC"
    scene.unit_settings.scale_length=.1
    scene.unit_settings.length_unit="MILLIMETERS"
    scene.render.engine="CYCLES"
    prefs=bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type=args.device
    prefs.get_devices()
    for d in prefs.devices:
        d.use=d.type==args.device
        if d.use:
            print("Device",d.name,d.type,flush=True)
    scene.cycles.device='GPU' if args.device!="NONE" else 'CPU'
    scene.cycles.max_bounces=4
    scene.cycles.diffuse_bounces=2
    scene.cycles.glossy_bounces=3
    scene.cycles.samples=args.samples
    scene.cycles.use_denoising=args.denoise!="NONE"
    if scene.cycles.use_denoising:
        scene.cycles.denoiser=args.denoise
        if hasattr(scene.cycles,"denoising_use_gpu"):
            scene.cycles.denoising_use_gpu=True
    scene.cycles.denoising_input_passes="RGB_ALBEDO_NORMAL"
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.sample_clamp_indirect=5.
    scene.render.resolution_x=args.width
    scene.render.resolution_y=round(args.width*9/16)
    scene.render.resolution_percentage=100
    scene.render.use_persistent_data=True
    scene.render.film_transparent=True
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGBA"
    scene.render.image_settings.compression=10
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look="AgX - Medium High Contrast"
    scene.view_settings.exposure=-.48
    formatting=bpy.data.cameras.new("Tracking Macro")
    cam=bpy.data.objects.new("Track",formatting)
    scene.collection.objects.link(cam)
    cam.data.sensor_width=36.
    cam.data.clip_start=.012
    cam.data.clip_end=150.
    scene.camera=cam
    if not getattr(args,"studio",False):
        lighting(scene)
    return scene


def load_geometry(scene,path,side="Left"):
    objects=[]
    collections={}
    j=json.loads((path/"assembly.json").read_text(encoding="utf8"))
    scene["freecad_sha256"]=j["sha256"]
    data=np.load(path/"assembly.npz")
    split=np.load(path/"section.npz") if (path/"section.npz").exists() else {}
    def pieces():
        for part in j["parts"]:
            name=part["id"]
            if name+"insidev" in split:
                for label in ("inside","screen"):
                    yield dict(part,id=name+"."+label,prefix=name+label),split
            else:
                yield part,data
    for item,bank in pieces():
        name=item["id"]
        if side in ("Left","Right") and name.split(".",1)[0].endswith("_"+("Right" if side=="Left" else "Left")):
            continue
        prefix=item["prefix"]
        v,i=bank[prefix+"v"],bank[prefix+"i"]
        obj=body(v,i,item)
        tag=item.get("motion","base")
        if tag not in collections:
            g=bpy.data.collections.new(tag)
            scene.collection.children.link(g)
            collections[tag]=g
        collections[tag].objects.link(obj)
        belt=RollingBelt(v,data[prefix+"b"]) if prefix+"b" in data else None
        objects.append((obj,tag,v,belt))
    return objects


def pose(scene,objects,frame):
    cam=scene.camera
    v=frame.view
    (x,y,z),cx,cy=v.camera()
    cam.data.lens=v.lens
    cam.data.shift_x=cx
    cam.data.shift_y=cy
    cam.matrix_world=Matrix.Translation(Vector((x*U,y*U,z*U))) @ Matrix(v.basis()).transposed().to_4x4()
    for obj,tag,vertices,track in objects:
        alpha=frame.visible(obj.name,tag)
        obj.hide_render=alpha<.45
        obj.hide_viewport=obj.hide_render
        obj.matrix_world=matrix(frame.frames[tag])
        if track is not None or tag=="coil":
            pts=track.moved(frame.hip) if track is not None else vertices+carrier_offset(vertices,frame.state)
            obj.data.vertices.foreach_set("co",(pts*U).ravel().astype(np.float32))
            obj.data.update()


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("job")
    cli.add_argument("--device",default="CUDA",choices=["CUDA","OPTIX","NONE"])
    cli.add_argument("--width",type=int,default=960)
    cli.add_argument("--samples",type=int,default=6)
    cli.add_argument("--denoise",choices=["OPENIMAGEDENOISE","OPTIX","NONE"],default="OPTIX")
    cli.add_argument("--test",nargs="+",type=float,default=[2.65,5.78,8.78,12.42,15.58])
    cli.add_argument("--out",default="cycles")
    args=cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    scene=make_scene(args)
    path=WORK/args.job
    start=time.time()
    objects=load_geometry(scene,path)
    print("Prepared",len(objects),time.time()-start,flush=True)
    for t in args.test:
        begin=time.time()
        pose(scene,objects,frame_at(t))
        scene.render.filepath=str(path/(args.out+str(round(t*100))+".png"))
        bpy.ops.render.render(write_still=True)
        print("Completed",t,time.time()-begin,time.time()-start,flush=True)


if __name__=="__main__":
    main()
