from pathlib import Path
import sys,os,json,math,time,argparse
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from assembly_studio import *
from assembly_spread import paths,local_move,ease
from collections import Counter
from shot_design import camera_path
from functools import lru_cache
MODEL=AS_BUILT/"studio04/assembly.blend"
FRAMING=AS_BUILT/"studio04/camera.json"
FRAMES=(1,16,148,194,326,341)

def read(path=MODEL):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    sc=bpy.context.scene
    doc,atlas,parts=sources()
    if sc["freecad_sha256"]!=doc["sources"]["cad"] or sc["manifest_sha256"]!=sha(DOC):raise ValueError("stale source")
    assets={o["cad_id"]:o for o in sc.objects if o.get("cad_id")}
    rig={o["cad_id_group"]:o for o in sc.objects if o.get("cad_id_group")}
    pose=atlas["pose"]
    if assets.keys()!=parts.keys() or rig.keys()!=pose["matrices"].keys():raise ValueError("mapping")
    return sc,assets,parts,rig,pose

def units(sc,assets,rig,pose,tr):
    group=new_collection(sc.collection,"09   /   Exploded view")
    units={}
    for key,d in tr["paths"].items():
        action=bpy.data.objects.new(key+"   /   "+d["group"],None)
        group.objects.link(action)
        action.empty_display_type="PLAIN_AXES"
        action.empty_display_size=U*2.5
        action.parent=rig[d["group"]]
        action["release_id"]=key
        if "thread" in d:action.rotation_mode="AXIS_ANGLE"
        units[key]=action
    for k,key in tr["objects"].items():
        d=tr["paths"][key]
        o=assets[k]
        o.parent=units[key]
        if "thread" in d:o.matrix_parent_inverse=Matrix.Translation(Vector(d["thread"]["seat"])*-U)
    return units

def apply(parts,pose,tr,t,f=None):
    for key,d in tr["paths"].items():
        o=parts[key]
        m=matrix(local_move(pose,d,t))
        if "thread" in d:
            p=d["thread"]
            span=ease(t,p["a"],p["b"])*p["d"]
            axis=Vector(p["axis"])
            o.location=(Vector(p["seat"])+axis*span)*U
            o.rotation_axis_angle=(math.tau*min(p["depth"],span)/p["pitch"],*axis)
        else:o.matrix_basis=m
        if f is None:continue
        o.keyframe_insert(data_path="location",frame=f)
        if "thread" in d:o.keyframe_insert(data_path="rotation_axis_angle",frame=f)
        if "release" in d and d["release"]:o.keyframe_insert(data_path="rotation_euler",frame=f)
        if "latch" in d and d["latch"]["spring"]:o.keyframe_insert(data_path="scale",frame=f)

@lru_cache(None)
def frameset():
    rows=get(FRAMING)["camera"]
    return [(i/(len(rows)-1),View(*r[:4],960.,540.,r[-1])) for i,r in enumerate(rows)]

def camera(q):
    return camera_path(q,frameset())

def interval(frame):
    a,b,c,d,e,f=FRAMES
    return max(0.,min(1.,(frame-b)/(c-b),(e-frame)/(e-d)))

def keyframe(sc,frames,pose,tr):
    sc.frame_start=FRAMES[0]
    sc.frame_end=FRAMES[-1]
    cam=sc.camera
    cam.rotation_mode="QUATERNION"
    for f in [1]+list(range(FRAMES[1],FRAMES[2]+1,2))+list(range(FRAMES[3],FRAMES[4]+1,2))+[FRAMES[-1]]:
        t=interval(f)
        apply(frames,pose,tr,t,f)
        lens(sc,camera(t))
        cam.keyframe_insert(data_path="location",frame=f)
        cam.keyframe_insert(data_path="rotation_quaternion",frame=f)
        cam.data.keyframe_insert(data_path="lens",frame=f)
    for f,name in [(1,"01   /   Beni"),(39,"02   /   Unlock"),(73,"03   /   Pack"),(107,"04   /   Frame"),(148,"05   /   Exploded"),(194,"06   /   Refit"),(326,"07   /   Beni")]:
        sc.timeline_markers.new(name,frame=f)
    sc.frame_set(1)
    bpy.context.view_layer.update()
    return sc

def tune(sc,n,mode,width):
    sc.render.resolution_x=width
    sc.render.resolution_y=round(width*9/16)
    sc.render.resolution_percentage=100
    sc.render.engine="BLENDER_EEVEE" if bpy.app.version>=(5,0,0) else "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples=n
    sc.eevee.taa_samples=min(n,24)
    sc.eevee.use_raytracing=mode=="screen"
    if hasattr(sc.eevee,"use_fast_gi"):sc.eevee.use_fast_gi=mode=="screen"

def variant(sc,assets,tire):
    root=bpy.data.objects["Beni_Root"]
    for coll in bpy.data.collections:
        if "tyre" in coll:
            coll.hide_viewport=coll["tyre"]!=tire
            coll.hide_render=coll.hide_viewport
    sc["standard"]=tire
    bpy.context.view_layer.update()
    k="Wheel_Standard_Tread_Left" if tire=="standard" else "Wheel_OffRoad_Tread_Left"
    root.location.z-=world_z(assets[k])*U
    bpy.context.view_layer.update()
    return ground(assets,tire)

def macro(sc,assets,parts,k):
    if k=="pack":
        keep=lambda i,r:r["top_module"].startswith("Mod_02") and not (i.startswith("Battery_Pack_") or i.startswith(("Battery_Quick","Battery_Grip","Battery_Return")) or i.startswith("Pack_Flex_Cover") or i.startswith("Battery_Link_") or i in {"Battery_Data_Plate","Battery_Indicator_Mask","Battery_SOC_LED_Bars","Battery_Key_Diaphragm","Battery_Power_Button"})
        view=(-123.,19.,(-51.,0.,106.),102.,89.)
    elif k=="esc":
        keep=lambda i,r:i.startswith("Hip_ESC_") and i.endswith("_Left") and not i.startswith("Hip_ESC_Saddle")
        view=(-79.,29.,(33.258,3.,99.218),39.,97.)
    elif k=="cpu":
        keep=lambda i,r:i.startswith("PCB_CPU_")
        view=(17.,62.,(5.66,0.,193.9),77.,97.)
    elif k=="winding":
        keep=lambda i,r:i.startswith(("Wheel_Hub_Motor_Core_","Wheel_Star_","Wheel_Hub_Stator_","Wheel_Hub_Front_","Wheel_Hub_Shaft_","Wheel_Hub_Seat_","Wheel_Hub_Rear_")) and i.endswith("_Left")
        view=(64.,26.,(0.,72.,40.),58.,96.)
    elif k=="section":
        keep=lambda i,r:not (r["is_outer_shell"] or i.startswith("Head_Exhaust") or i.startswith("Battery_") and not i.startswith("Battery_Link"))
        view=(-118.,23.,(0.,0.,109.),313.,73.)
    else:raise KeyError(k)
    for key,obj in assets.items():obj.hide_render=not keep(key,parts[key])
    poseview(sc,view)
    bpy.data.objects["Studio • floor"].hide_render=True
    sc.view_settings.exposure=.22 if k in ("esc","cpu") else -.29
    if k=="winding":
        o=next(o for o in sc.objects if o.name.startswith("Key"))
        position(o,(-1.69,2.34,4.5),(0.,.72,.4))
    if k=="esc":
        o=next(o for o in sc.objects if o.name.startswith("Key"))
        position(o,(2.87,-2.32,3.12),(.33,0.,.99))

def inspect(a):
    sc,assets,parts,rig,pose=read()
    folder=AS_BUILT/a.job
    folder.mkdir(parents=True,exist_ok=True)
    tune(sc,a.samples,a.mode,a.width)
    tr=paths(parts,pose)
    frames=units(sc,assets,rig,pose,tr)
    floor=bpy.data.objects["Studio • floor"]
    start=next(o for o in sc.objects if o.name.startswith("Key"))
    neutral=start.matrix_world.copy()
    for key in a.review:
        start.matrix_world=neutral
        floor.hide_render=False
        sc.view_settings.exposure=-.87
        if key.startswith("open"):
            t=int(key[4:])/100.
            apply(frames,pose,tr,t)
            lens(sc,camera(t))
            for k,o in assets.items():o.hide_render=not active(k,"standard")
            floor.hide_render=True
            sc.view_settings.exposure=-.65
        elif key.startswith(("turn","rugged")):
            tire="offroad" if key.startswith("rugged") else "standard"
            if sc["standard"]!=tire:variant(sc,assets,tire)
            angle=int(key[6:] if tire=="offroad" else key[4:])
            poseview(sc,(angle,14.,(0.,0.,114.),305.,64.))
            for k,o in assets.items():o.hide_render=not (active(k,tire) and composed(k,parts[k]))
        elif key in CAMERAS and key!="pack":
            poseview(sc,CAMERAS[key])
            for k,o in assets.items():o.hide_render=not (active(k,"standard") and composed(k,parts[k]))
        else:macro(sc,assets,parts,key)
        render(sc,folder/(key+".png"))
        if key.startswith("open"):apply(frames,pose,tr,0.)
        if sc["standard"]!="standard":variant(sc,assets,"standard")

def fade_floor():
    m=bpy.data.objects["Studio • floor"].active_material
    tree=m.node_tree
    p=tree.nodes["Principled BSDF"].inputs["Alpha"]
    fade=tree.nodes.new("ShaderNodeMath")
    fade.name="Exploded view • table"
    fade.operation="MULTIPLY"
    fade.location=(-54,-301)
    tree.links.new(p.links[0].from_socket,fade.inputs[0])
    tree.links.new(fade.outputs[0],p)
    for frame,r in ((1,1.),(21,1.),(45,0.),(297,0.),(321,1.),(341,1.)):
        fade.inputs[1].default_value=r
        fade.inputs[1].keyframe_insert(data_path="default_value",frame=frame)

def tires(sc,assets,rig):
    for col in bpy.data.collections:
        if col.get("tyre"):col.hide_viewport=False
    sc.frame_set(1)
    bpy.context.view_layer.update()
    offset=world_z(assets["Wheel_Standard_Tread_Left"])-world_z(assets["Wheel_OffRoad_Tread_Left"])
    if abs(offset-10.)>.005:raise ArithmeticError(offset)
    sc["All terrain"]=False
    sc.id_properties_ui("All terrain").update(description="标准轮 / 越野轮")
    def connect(target,path,formula,ix=-1):
        c=target.driver_add(path,ix)
        d=c.driver
        d.type="SCRIPTED"
        var=d.variables.new()
        var.name="trail"
        var.type="SINGLE_PROP"
        var.targets[0].id_type="SCENE"
        var.targets[0].id=sc
        var.targets[0].data_path='["All terrain"]'
        d.expression=formula
    root=rig["Beni_Root"]
    connect(root,"location",f"{root.location.z} + trail * {offset*U}",2)
    for col in bpy.data.collections:
        if col.get("tyre"):
            col.hide_render=False
            for obj in col.objects:
                for prop in ("hide_viewport","hide_render"):
                    connect(obj,prop,"trail" if col["tyre"]=="standard" else "1 - trail")
    sc.update_tag()
    bpy.context.view_layer.update()

def material_check(assets,parts):
    usage=Counter()
    finish={}
    totals=Counter()
    for k,o in assets.items():
        r=parts[k]
        if o.get("material_key")!=r["material_key"] or o.name!=k:raise ValueError(k)
        if abs(o.get("smooth_sharp_degrees",0.)-32.)>1.e-8:raise ValueError((k,"smoothing"))
        total=len(o.data.polygons)
        if total!=r["drawing"]["triangles"]:raise ValueError((k,total))
        totals[r["variant"]]+=total
        usage[r["material_key"]]+=1
        for m in o.data.materials:
            if m.get("finish_id")!=r["material_key"]:raise ValueError((k,m.name,m.get("finish_id"),r["material_key"]))
            if m.name in finish:continue
            nodes=m.node_tree.nodes
            port=nodes["Principled BSDF"].inputs["Base Color"]
            stack=ancestors(port)
            active=ancestors(nodes["Material Output"].inputs["Surface"])
            if not any(n.type=="AMBIENT_OCCLUSION" for n in stack) or not stack<=active:raise ValueError((k,m.name,"ao"))
            tex=[]
            for n in stack:
                if n.type!="TEX_IMAGE":continue
                if not n.image.packed_file:raise ValueError((k,"texture"))
                tex.append(n.image.name)
            finish[m.name]=dict(finish=m["finish_id"],images=tex)
    return dict(triangles=totals,assignments=usage,shaders=finish,packed=sum(bool(i.packed_file) for i in bpy.data.images))

def pose_errors(sc,assets,pose,track):
    errors={}
    for f in (1,42,88,148,194,326,341):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        t=interval(f)
        mx={}
        for tag,d in track["paths"].items():
            mx[tag]=matrix(np.array(pose["global_mm"][d["group"]])@local_move(pose,d,t))
        free={g:matrix(v) for g,v in pose["global_mm"].items()}
        err=[]
        for k,o in assets.items():
            if not active(k,"standard"):continue
            expect=mx[track["objects"][k]] if k in track["objects"] else free[pose["pegs"][k]]
            err.append((float(np.abs(np.asarray(o.matrix_world)-np.asarray(expect)).max()),k))
        residual,who=max(err)
        if residual>2.e-5:raise ValueError(("joint",f,who,residual))
        errors[f]=dict(max_matrix_residual=residual,worst=who,lens_mm=sc.camera.data.lens)
    sc.frame_set(1)
    return errors

def dry(sc,assets):
    hits={}
    for rough in (False,True,False):
        sc["All terrain"]=rough
        sc.update_tag()
        sc.frame_set(1)
        bpy.context.view_layer.update()
        tire="offroad" if rough else "standard"
        hit=ground(assets,tire)
        drawn=[k for k,o in assets.items() if o.visible_get()]
        expect={k for k in assets if active(k,tire)}
        if set(drawn)!=expect:raise ValueError((tire,len(drawn),len(expect),list(set(drawn)^expect)[:8]))
        for c in bpy.data.collections:
            if c.get("tyre") and any(o.hide_render!=(c["tyre"]!=tire) for o in c.objects):raise ValueError(("render_tire",c.name))
        hits[tire]=dict(z_mm=hit,visible=len(drawn))
    return hits

def deliver(a):
    folder=AS_BUILT/a.job
    folder.mkdir(parents=True,exist_ok=True)
    out=folder/"beni_video1_teardown.blend"
    if a.reopen:sc,assets,parts,rig,pose=read(out)
    else:
        sc,assets,parts,rig,pose=read()
        print("Preservation",len(assets),flush=True)
        record=material_check(assets,parts)
        tr=paths(parts,pose)
        if get(FRAMING)["motions"]!=tr:raise ValueError("framing registration")
        frames=units(sc,assets,rig,pose,tr)
        fade_floor()
        keyframe(sc,frames,pose,tr)
        print("Timeline",len(frames),flush=True)
        tires(sc,assets,rig)
        print("On floor",dry(sc,assets),flush=True)
        print("Poses",pose_errors(sc,assets,pose,tr),flush=True)
        sc.render.filepath="//beni_product_F12.png"
        sc.render.image_settings.compression=10
        sc["scope"]="Reconstruction / selected board layouts and materials"
        sc["view"]="01  Product    ·    148  Exploded    ·    326  Assembled"
        sc["assembly_registration"]=sha(FRAMING)
        studio.setup_view(sc)
        tune(sc,a.samples,"screen",a.width)
        sc.eevee.taa_samples=12
        for win in bpy.data.screens:
            for area in win.areas:
                if area.type=="VIEW_3D":
                    shading=area.spaces.active.shading
                    shading.type="MATERIAL"
                    shading.use_scene_world=True
                    shading.use_scene_lights=True
        for a0 in bpy.context.screen.areas:
            if a0.type=="VIEW_3D":
                space=a0.spaces.active
                space.region_3d.view_camera_zoom=10.
                space.show_region_ui=False
                space.shading.use_scene_world=True
                space.shading.use_scene_lights=True
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
        del sc,assets,parts,rig,pose,frames
        sc,assets,parts,rig,pose=read(out)
    report=material_check(assets,parts)
    report.update(tires=dry(sc,assets),poses=pose_errors(sc,assets,pose,paths(parts,pose)))
    sc.frame_set(1)
    lamps={o.name:[o.data.energy,o.data.size,o.data.size_y] for o in sc.objects if o.type=="LIGHT"}
    if len(lamps)!=4 or abs(sc.camera.data.lens-58.)>.001:raise ValueError("lighting")
    views=[p.spaces.active for p in bpy.context.screen.areas if p.type=="VIEW_3D"]
    report["reopened_view_modes"]=[v.shading.type for v in views]
    print("Workspace",[(v.shading.type,v.overlay.show_overlays,v.shading.use_scene_world,v.shading.use_scene_lights,v.region_3d.view_perspective) for v in views],flush=True)
    if not views or any(v.overlay.show_overlays or v.shading.type!="MATERIAL" or not (v.shading.use_scene_lights and v.shading.use_scene_world) for v in views):raise ValueError("workspace")
    for v in views:
        v.shading.type="RENDERED"
        v.shading.use_scene_lights_render=True
        v.shading.use_scene_world_render=True
        if v.shading.type!="RENDERED":raise ValueError("live render view")
    report.update(count=len(assets),groups=len(rig),cad=sha(CAD),drawing=sha(SCENE/"catalog.json"),assembly=sha(FRAMING),
        parts=sha(DOC),file=sha(out),brightness=lamps,look=sc.view_settings.look,engine=sc.render.engine,
        views=[v.region_3d.view_perspective for v in views],camera=sc.camera.data.lens)
    if not a.quick:
        bpy.ops.render.render(write_still=True)
        report["f12"]=sha(folder/"beni_product_F12.png")
    dump(folder/"native_check.json",report)
    print("Readback",len(assets),len(report["assignments"]),len(report["shaders"]),report["packed"],report.get("f12"),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--width",type=int,default=1280)
    parser.add_argument("--samples",type=int,default=12)
    parser.add_argument("--job",default="samples04")
    parser.add_argument("--mode",default="fast")
    parser.add_argument("--review",nargs="+")
    parser.add_argument("--reopen",action="store_true")
    parser.add_argument("--quick",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.review:inspect(args)
    else:deliver(args)
