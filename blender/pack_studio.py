import argparse
import sys
import time
import math
from types import SimpleNamespace
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender"),str(ROOT/"cad")]
from pack_profile import *
from shot_design import View,cut,ease,camera_path
from rig_motion import move
from params import BAT_X_CENTER,BAT_Z_CENTER
CENTER=(BAT_X_CENTER,0,HEIGHT/2)
FLOOR=HEIGHT/2-BAT_Z_CENTER
OFF=BAT_X_CENTER-25.5
CAMERAS={
    "back":View(180.,0.,CENTER,92.,960.,516.,1300.),
    "sleek":View(215.,14.,CENTER,112.,960.,505.,58.),
    "hand":View(145.,23.,CENTER,112.,960.,505.,77.),
    "latch":View(237.,13.,(-63.,-23.,40.),56.,957.,508.,79.),
    "socket":View(31.,8.,CENTER,95.,955.,535.,107.),
    "mating":View(143.,24.,(-67.,0.,38.),104.,966.,525.,77.),
    "light":View(194.,12.,(-79.,0.,55.),31.,933.,514.,101.),
    "rear":View(180.,0.,CENTER,84.5,960.,540.,362.),
    "pin":View(24.,12.,(-30.,0.,64.),36.,960.,534.,93.),
    "insert":View(108.,15.,(-87.,0.,39.),98.,966.,521.,78.),
    "cell":View(142.,21.,CENTER,99.,960.,517.,86.)}


def pose_for(view,withdraw=0.,stroke=0.,bay=False,section=False,gauge=False):
    shift=move(-withdraw,0.,FLOOR)
    state={"bay":move(0.,0.,FLOOR),"pack":shift,"button":shift}
    for tag,s in (("Left",1),("Right",-1)):
        state["tab_"+tag]=shift@move(0.,-s*stroke,0.)
        spring=shift.copy()
        spring[1,1]=1.-stroke/7.19
        spring[1,3]=s*22.96*stroke/7.19
        state["return_"+tag]=spring
    def visible(name,tag):
        if tag=="bay" and not bay:return False
        return True
    return SimpleNamespace(view=view,frames=state,visible=visible,stroke=stroke,withdraw=withdraw,section=section)


def shot(name):
    view=CAMERAS[name]
    if name=="insert":
        return pose_for(view,56.,0.,True)
    return pose_for(view,bay=name=="mating",section=name=="cell")


def duplicate(obj,suffix):
    m=obj.active_material.copy()
    m.name=suffix
    obj.data.materials[0]=m
    return m,m.node_tree.nodes["Principled BSDF"]


def emission(obj):
    m,p=duplicate(obj,"Beni • SOC optics")
    p.inputs["Roughness"].default_value=.294
    p.inputs["Metallic"].default_value=.006
    p.inputs["Emission Color"].default_value=(.412,1.,.092,1.)
    p.inputs["Emission Strength"].default_value=1.24
    p.inputs["Transmission Weight"].default_value=.152
    p.inputs["Coat Weight"].default_value=.262
    links=m.node_tree.links
    if p.inputs["Base Color"].links:
        links.remove(p.inputs["Base Color"].links[0])
    p.inputs["Base Color"].default_value=(.123,.443,.015,1.)
    m.diffuse_color=(.634,1.,.12,1.)
    from microfinish import bar_light
    bar_light(m,p)
    return p


def newscene(job,width,samples,realtime,sub="stills",floor=True):
    import bpy
    from slate_studio import rig,seamless,signcheck
    from drive_cycles import make_scene,load_geometry,pose,WORK
    path=WORK/job
    meta=signcheck(path)
    out=path/sub
    out.mkdir(exist_ok=True)
    scene=make_scene(SimpleNamespace(device="CUDA",denoise="OPTIX",width=width,samples=samples,studio=True))
    scene.name="Beni • I0982A"
    rig(scene,center=(-.62,.0,.375),radius=1.31,az=174.,watts=.83)
    if floor:seamless(scene,(-.675,0.),6.8,0.)
    scene.render.image_settings.color_mode="RGB"
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.compression=14
    from microfinish import pack_lights,granular
    pack_lights(scene)
    if realtime:
        scene.render.engine="BLENDER_EEVEE_NEXT"
        scene.eevee.taa_render_samples=samples
        scene.eevee.use_raytracing=False
    objects=load_geometry(scene,path,"Both")
    by_id={p["id"]:p for p in meta["parts"]}
    stylers={}
    processed=set()
    for obj,tag,v,track in objects:
        key=obj.name
        row=by_id[key]
        if row["material_key"]=="PC_ABS_WHITE" and obj.active_material not in processed:
            granular(obj.active_material)
            processed.add(obj.active_material)
        obj["pack_cover"]=bool(row["is_outer_shell"])
        if key=="Battery_SOC_LED_Bars":
            stylers["LED"]=emission(obj)
        if key=="Battery_Data_Plate":
            m,p=duplicate(obj,"I0982A • print")
            if p.inputs["Base Color"].links:m.node_tree.links.remove(p.inputs["Base Color"].links[0])
            p.inputs["Base Color"].default_value=(.74,.75,.717,1.)
            p.inputs["Roughness"].default_value=.48
            p.inputs["Metallic"].default_value=.029
            uv=obj.data.uv_layers.new(name="Mark")
            vi=np.empty(len(obj.data.loops),"i4")
            obj.data.loops.foreach_get("vertex_index",vi)
            xy=np.column_stack(((v[:,1]+17.22)/34.44,(v[:,2]-BAT_Z_CENTER+31.33)/52.98))
            uv.data.foreach_set("uv",xy[vi,:].ravel().astype("f4"))
            ink=m.node_tree.nodes.new("ShaderNodeTexImage")
            ink.location=(-656,707)
            ink.image=bpy.data.images.load(str(ROOT/"cad/mfg_parts/I0982A.png"))
            ink.image.pack()
            m.node_tree.links.new(ink.outputs["Color"],p.inputs["Base Color"])
            stylers["plate"]=m
    return scene,objects,stylers,out


def shoot(job,width,samples,realtime,shots,save,out):
    import bpy
    from slate_studio import store_file
    from drive_cycles import pose
    scene,objects,style,folder=newscene(job,width,samples,realtime,out)
    start=time.time()
    for label in shots:
        f=shot(label)
        pose(scene,objects,f)
        scene.render.filepath=str(folder/(label+".png"))
        bpy.ops.render.render(write_still=True)
        print("Completed",label,round(time.time()-start,1),flush=True)
    if save:
        f=shot("sleek")
        pose(scene,objects,f)
        scene["focus_m"]=[v*.001 for v in f.view.target]
        bpy.context.view_layer.update()
        store_file(scene,folder.parent/"battery.blend")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--width",type=int,default=1568)
    p.add_argument("--samples",type=int,default=24)
    p.add_argument("--realtime",action="store_true")
    p.add_argument("--shots",nargs="*",default=["sleek","back","latch","socket"])
    p.add_argument("--save",action="store_true")
    p.add_argument("--out",default="stills")
    shoot(**vars(p.parse_args(sys.argv[sys.argv.index("--")+1:])))
