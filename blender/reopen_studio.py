import sys
import json
import argparse
import hashlib
from pathlib import Path
import bpy

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"


def check(args):
    path=WORK/args.job
    f=path/(args.stem+".blend")
    bpy.ops.wm.open_mainfile(filepath=str(f))
    scene=bpy.context.scene
    views=[a.spaces.active for s in bpy.data.screens for a in s.areas if a.type=="VIEW_3D"]
    lights=[o for o in scene.objects if o.type=="LIGHT"]
    parts=[o for o in scene.objects if o.get("cad_id") and not o.hide_render]
    data={"blend":hashlib.sha256(f.read_bytes()).hexdigest(),"views":[[a.shading.type,a.region_3d.view_perspective,a.overlay.show_overlays] for a in views],
         "camera":scene.camera.data.lens,"engine":scene.render.engine,"ae":scene.view_settings.look,"asset_count":len(parts),
         "shaders":sorted(set(o.active_material.name for o in parts)),"lamps":[[o.data.energy,o.data.size,o.data.size_y] for o in lights]}
    data["restored_rendered"]=any(v[0]=="RENDERED" and not v[-1] for v in data["views"])
    if not (len(lights)==4 and scene.camera is not None and len(parts)>0 and any(v[1]=="CAMERA" and not v[-1] for v in data["views"])):
        raise RuntimeError(data)
    print("Readback",data,flush=True)
    if args.frame is not None:
        scene.frame_set(args.frame)
    scene.render.resolution_x=args.width
    scene.render.resolution_y=round(args.width*9./16)
    scene.eevee.taa_render_samples=args.samples
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.render.filepath=str(path/(args.stem+"_eevee.png"))
    bpy.ops.render.render(write_still=True)
    (path/(args.stem+"_eevee.json")).write_text(json.dumps(data,indent=1),encoding="utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("job")
    parser.add_argument("stem")
    parser.add_argument("--width",type=int,default=1280)
    parser.add_argument("--samples",type=int,default=16)
    parser.add_argument("--frame",type=int)
    check(parser.parse_args(sys.argv[sys.argv.index("--")+1:]))
