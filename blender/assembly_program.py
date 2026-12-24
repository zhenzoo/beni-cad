from pathlib import Path
import sys,math,argparse
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender"),str(ROOT/"scripts")]
from assembly_film import *
from assembly_playback import groups,service,revision
from assembly_views import dry,tires,material_check,fade_floor,interval,FRAMES
from mathutils import Matrix,Vector

def checks(folder):
    doc=get(folder/"view.json")
    if doc["take"]!=sha(Path(events.__file__)) or doc["manifest"]!=sha(DOC) or doc["schedule"]!=sha(DIR/"layout.json"):raise ValueError("unvalidated shot")
    if doc["drive_release"]!=revision():raise ValueError("motion revision")
    return doc

def bind_tracks(frames,poses,assets,rig,pose):
    source={r:o for o,r,_ in frames.anchors}
    out=[]
    wires=defaultdict(list)
    for i,(r,part_ids) in enumerate(poses.items()):
        node=source.pop(r,None)
        if node is None:
            node=bpy.data.objects.new(f"S{i:03d}   /   "+part_ids[0],None)
            frames.group.objects.link(node)
            node.empty_display_size=U*1.7
            node.parent=rig[r.peg]
        out.append((node,r,np.asarray(pose["global_mm"][r.peg])))
        for k in part_ids:
            obj=assets[k]
            obj.parent=node
            if r.shape:
                old=frames.tracks[k]
                if old.shape!=r.shape or not np.allclose(events.target(old,events.key_time(old)),events.target(r,events.key_time(r))):raise ValueError(("blend",k))
                wires[r].append(obj.data.shape_keys.key_blocks["Release"])
    for unused in source.values():
        if unused.children:raise ValueError(unused.name)
        frames.group.objects.unlink(unused)
    frames.anchors=out
    frames.wires=wires

def key_hardware(assets):
    for k,o in assets.items():
        if not k.startswith((service.CLIP,service.BOLTS)):continue
        if o.data.users>1:o.data=o.data.copy()
        if o.data.shape_keys:raise ValueError(("existing shape",k))
        v=field(o.data.vertices,"co","f4",3).astype("f8")/U
        o.shape_key_add(name="Fitted")
        phase=[events.ease(i/132.,.436,.456) if k.startswith(service.CLIP) else service.progress(i/132.)%1. for i in range(133)]
        if not max(phase):raise ValueError(("no movement",k))
        for p in sorted(set(phase)-{0.}):
            j=phase.index(p)
            shape=o.shape_key_add(name=f"Release {j}",from_mix=False)
            shape.data.foreach_set("co",(service.deformed(k,v,j/132.)*U).ravel().astype("f4"))
            for i,q in enumerate(phase):
                shape.value=float(q==p)
                for f in (16+i,326-i):shape.keyframe_insert(data_path="value",frame=f)

def verify_hardware(sc,assets):
    rings={k:field(o.data.vertices,"co","f4",3).astype("f8")/U for k,o in assets.items() if k.startswith((service.CLIP,service.BOLTS))}
    if len(rings)!=4:raise ValueError("hip fasteners")
    err=[]
    for f in [1,*range(68,83),148,194,*range(260,275),341]:
        sc.frame_set(f)
        dg=bpy.context.evaluated_depsgraph_get()
        for k,pts in rings.items():
            measured=field(assets[k].evaluated_get(dg).data.vertices,"co","f4",3)/U
            expected=service.deformed(k,pts,interval(f))
            err.append((float(np.linalg.norm(measured-expected,axis=1).max()),f,k))
    if max(err)[0]>.001:raise ValueError(("shape",max(err)))
    sc.frame_set(1)
    return dict(samples=len(err),worst=max(err),sources=revision(),script=sha(Path(__file__)))

def program(folder,sc,assets,parts,rig,pose):
    check=checks(folder)
    poses=groups(parts,pose)
    frames=Release(sc,assets,parts,rig,pose,get(DIR/"layout.json")["spacing"])
    step_light(sc)
    bind_tracks(frames,poses,assets,rig,pose)
    for idx,(node,r,base) in enumerate(frames.anchors):
        node["clip"]=idx
        if r.fastener:
            node.rotation_mode="AXIS_ANGLE"
            pivot=np.array(r.fastener[4])
        else:node.rotation_mode="QUATERNION"
        for k in poses[r]:
            o=assets[k]
            if r.fastener:o.matrix_parent_inverse=Matrix.Translation(Vector(pivot)*-U)
    sc.frame_start,sc.frame_end=FRAMES[0],FRAMES[-1]
    sc.render.fps=24
    sc.render.fps_base=1.
    sc.camera.rotation_mode="QUATERNION"
    bpy.context.preferences.edit.keyframe_new_interpolation_type="LINEAR"
    fade_floor()
    key_hardware(assets)
    for j,d in enumerate(check["camera"]):
        t=j/132.
        keys=[16+j,326-j]
        if j==0:keys+=[1,341]
        lens(sc,View(**d))
        for f in keys:
            for attr in ("rotation_quaternion","location"):sc.camera.keyframe_insert(data_path=attr,frame=f)
            sc.camera.data.keyframe_insert(data_path="lens",frame=f)
        for node,r,ref in frames.anchors:
            attr=None
            if r.fastener:
                a,b,span,axis,p,pitch,thread=r.fastener
                q=events.local(r,t,ref)
                node.location=Vector(q[:3,3]+q[:3,:3]@np.array(p))*U
                node.rotation_axis_angle=(math.tau*thread*events.ease(t,a,a+(b-a)*.58)/pitch,*axis)
                attr="rotation_axis_angle"
            else:
                node.matrix_basis=matrix(events.local(r,t,ref))
                if r.moving:attr="scale" if r.moving.startswith("return_") else "rotation_quaternion"
            if r.shape:
                ratio=float(np.linalg.norm(events.target(r,t))/np.linalg.norm(events.target(r,events.key_time(r))))
                for z in frames.wires[r]:
                    z.value=ratio
                    for f in keys:z.keyframe_insert(data_path="value",frame=f)
            for f in keys:
                node.keyframe_insert(data_path="location",frame=f)
                if attr:node.keyframe_insert(data_path=attr,frame=f)
    for f,name in [(1,"01   /   Beni"),(23,"02   /   Battery release"),(55,"03   /   Unplug"),(72,"04   /   Hip mounts"),(111,"05   /   Gimbal"),(148,"06   /   Exploded"),(194,"07   /   Refit"),(326,"08   /   Beni")]:
        sc.timeline_markers.new(name,frame=f)
    sc.frame_set(1)
    bpy.context.view_layer.update()
    tires(sc,assets,rig)
    sc["assembly_registration"]=sha(folder/"view.json")
    sc["assembly_release"]=check["take"]
    sc["drive_release"]=revision()["cad/assembly_service.py"]

def verify(sc,assets,parts,rig,pose,folder):
    doc=checks(folder)
    if sc["assembly_release"]!=doc["take"] or sc["assembly_registration"]!=sha(folder/"view.json"):raise ValueError("wrong revision")
    if sc["drive_release"]!=revision()["cad/assembly_service.py"]:raise ValueError("service revision")
    by=groups(parts,pose)
    anchors={o.get("clip"):o for o in sc.objects if "clip" in o}
    if len(anchors)!=len(by):raise ValueError("groups")
    for j,(r,keys) in enumerate(by.items()):
        node=anchors[j]
        if node.parent!=rig[r.peg] or any(assets[k].parent!=node for k in keys):raise ValueError(("ownership",keys))
    errs=[]
    def error(mat,ref):
        E=np.asarray(mat)-np.asarray(ref)
        return float(max(np.max(abs(E[:3,:3]))*160.,np.max(abs(E[:3,3]))/U))
    seen=set()
    for rough in (True,False):
        tire="offroad" if rough else "standard"
        sc["All terrain"]=rough
        sc.update_tag()
        sc.frame_set(1)
        bpy.context.view_layer.update()
        root=Vector((0.,0.,U*10.*float(rough)))
        lift=Matrix.Translation(root)
        for f in (1,16,23,36,55,60,67,69,70,71,72,74,75,76,77,79,81,85,90,119,128,143,148,171,194,224,256,261,266,267,268,270,271,272,278,316,326,341):
            sc.frame_set(f)
            t=interval(f)
            diffs=[]
            blends=[]
            for j,(r,keys) in enumerate(by.items()):
                ref=np.array(pose["global_mm"][r.peg])
                expected=lift@matrix(ref@events.local(r,t,ref))
                for k in keys:
                    o=assets[k]
                    if active(k,tire)!=o.visible_get():raise ValueError(("visibility",f,k))
                    if not active(k,tire):continue
                    seen.add(k)
                    diffs.append((error(o.matrix_world,expected),k))
                    if r.shape:
                        m=o.data.shape_keys.key_blocks
                        value=np.linalg.norm(events.target(r,t))/np.linalg.norm(events.target(r,events.key_time(r)))
                        blends.append((float(abs(m["Release"].value-value)),k))
            if max(diffs)[0]>.003 or max(blends)[0]>1.e-5:raise ValueError((f,max(diffs),max(blends)))
            errs.append([f,*max(diffs),*max(blends),tire])
    if seen!=set(assets):raise ValueError("untested part")
    sc.frame_set(1)
    return errs

def run(a):
    folder=AS_BUILT/a.job
    out=folder/"beni_video1_teardown.blend"
    if not a.reopen:
        sc,assets,parts,rig,pose=read()
        print("Source",len(assets),flush=True)
        program(folder,sc,assets,parts,rig,pose)
        print("Animation",len(bpy.data.actions),dry(sc,assets),flush=True)
        sc.render.filepath="//beni_product_F12.png"
        sc.render.image_settings.compression=10
        sc["scope"]="Reconstruction / selected board layouts and materials"
        sc["view"]="01  Product    ·    148  Exploded    ·    326  Assembled"
        studio.setup_view(sc)
        tune(sc,a.samples,"screen",a.width)
        sc.eevee.taa_samples=12
        for win in bpy.data.screens:
            for ar in win.areas:
                if ar.type=="VIEW_3D":
                    space=ar.spaces.active
                    space.region_3d.view_camera_zoom=10.
                    space.show_region_ui=False
                    space.shading.type="MATERIAL"
                    space.shading.use_scene_world=True
                    space.shading.use_scene_lights=True
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
        del sc,assets,parts,rig,pose
    sc,assets,parts,rig,pose=read(out)
    report=material_check(assets,parts)
    report.update(tires=dry(sc,assets),poses=verify(sc,assets,parts,rig,pose,folder))
    report["drive_release"]=verify_hardware(sc,assets)
    views=[ar.spaces.active for ar in bpy.context.screen.areas if ar.type=="VIEW_3D"]
    if not views or any(v.overlay.show_overlays or v.shading.type!="MATERIAL" or not (v.shading.use_scene_lights and v.shading.use_scene_world) for v in views):raise ValueError("workspace")
    lamps={o.name:[o.data.energy,o.data.size,o.data.size_y] for o in sc.objects if o.type=="LIGHT"}
    if len(lamps)!=4 or abs(sc.camera.data.lens-58.)>.001:raise ValueError("lighting")
    report.update(count=len(assets),groups=len(rig),cad=sha(CAD),drawing=sha(SCENE/"catalog.json"),assembly=sha(folder/"view.json"),
        parts=sha(DOC),file=sha(out),brightness=lamps,look=sc.view_settings.look,engine=sc.render.engine,
        views=[v.region_3d.view_perspective for v in views],camera=sc.camera.data.lens,release=sc["assembly_release"])
    if a.stills:
        for f in a.stills:
            sc.frame_set(f)
            if a.width!=sc.render.resolution_x:tune(sc,a.samples,"screen",a.width)
            sc.render.filepath=str(folder/f"scene_{f:03d}.png")
            bpy.ops.render.render(write_still=True)
            report["frame"+str(f)]=sha(Path(sc.render.filepath))
        sc.frame_set(1)
    dump(folder/"native_check.json",report)
    print("Verified",len(assets),len(report["assignments"]),len(report["shaders"]),report["packed"],max((r[1],r[0],r[2]) for r in report["poses"]),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--job",required=True)
    p.add_argument("--width",type=int,default=1920)
    p.add_argument("--samples",type=int,default=32)
    p.add_argument("--stills",type=int,nargs="+")
    p.add_argument("--reopen",action="store_true")
    run(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
