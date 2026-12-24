from pathlib import Path
import sys,time,argparse,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from assembly_film import *
import assembly_director as show
from dataclasses import asdict

def run(a):
    doc=get(DIR/"layout.json")
    report=get(DIR/"release_audit.json")
    take=sha(Path(events.__file__))
    if doc["source"]!=sha(DOC) or report["take"]!=take or report["schedule"]!=sha(DIR/"layout.json"):
        raise ValueError("unverified release")
    sc,assets,parts,rig,pose=read()
    tune(sc,a.samples,a.mode,a.width)
    sc.render.image_settings.file_format="PNG"
    sc.render.image_settings.color_mode="RGB"
    sc.render.image_settings.compression=13
    sc.render.fps=show.FPS
    sc.render.fps_base=1.
    sc.camera.data.dof.use_dof=False
    sc.render.use_overwrite=True
    sc.render.use_persistent_data=True
    sc.render.use_motion_blur=False
    frames=[show.view(n) for n in a.keys] if a.keys else [show.view(i) for i in range(a.start,a.end+1)]
    out=AS_BUILT/a.job
    out.mkdir(parents=True,exist_ok=True)
    if (out/"shots.json").exists():raise ValueError("choose a new take")
    floor=step_light(sc)
    release=all(f.plane=="release" for f in frames)
    if release:
        lift=Release(sc,assets,parts,rig,pose,doc["spacing"])
        if all(f.floor for f in frames):
            for k,o in assets.items():
                o.hide_render=not (active(k,"standard") and (composed(k,parts[k]) or k.startswith(("PDB_Blade","Battery_","Dock_","Conn_Battery"))))
            print("Exterior",sum(not o.hide_render for o in assets.values()),flush=True)
        if all(f.name=="loom" for f in frames):
            for k,o in assets.items():
                if parts[k]["motion"] in ("dock_screw","bay") or parts[k]["top_module"].startswith("Mod_02_"):o.hide_render=True
    else:
        assert all(f.plane!="release" for f in frames)
        overlays=Slicer(sc,assets,parts)
        cut_light(sc)
        for tag in set(f.plane for f in frames)-{"solid"}:overlays.load(tag)
    sc.render.filepath=str(out/"F####")
    sc.frame_start=1
    sc.frame_end=len(frames)
    info=dict(source=doc["source"],take=take,script=sha(Path(show.__file__)),engine=sha(Path(__file__)),width=a.width,mode=a.mode,samples=a.samples,shots={})
    start=time.monotonic()
    def apply(scene,deps=None):
        f=frames[max(0,min(len(frames)-1,scene.frame_current-1))]
        if release:
            lift.pose(f.progress)
            floor.hide_render=not f.floor
            sc.view_settings.exposure=-.74 if f.floor else -.62
        elif overlays.active!=f.plane:
            overlays.show(f.plane)
        lens(sc,f.view)
    def save(scene,deps=None):
        m=scene.frame_current
        f=frames[m-1]
        path=out/f"F{m:04d}.png"
        if not path.exists():raise ValueError(str(path))
        record=asdict(f)
        record.update(file=path.name,sha=sha(path),elapsed_s=round(time.monotonic()-start,3))
        info["shots"][str(f.index)]=record
        if m==1 or m%6==0 or m==len(frames):dump(out/"shots.json",info)
        print("shot",f.index,f.name,round(f.progress,5),record["elapsed_s"],flush=True)
    bpy.app.handlers.frame_change_pre.append(apply)
    bpy.app.handlers.render_write.append(save)
    sc.frame_set(1)
    bpy.ops.render.render(animation=True)
    if len(info["shots"])!=len(frames):raise ValueError("dropped frames")
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--job",required=True)
    parser.add_argument("--keys",nargs="+",type=int)
    parser.add_argument("--start",type=int)
    parser.add_argument("--end",type=int)
    parser.add_argument("--width",type=int,default=1920)
    parser.add_argument("--samples",type=int,default=10)
    parser.add_argument("--mode",default="fast")
    run(parser.parse_args(sys.argv[sys.argv.index("--")+1:]))
