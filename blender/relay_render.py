from pathlib import Path
import argparse
import json
import sys
import time
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "cad"), str(ROOT / "blender")]
from camera_relay import jobs, label
from assembly_sources import AS_BUILT, sha, dump


def capture(a, sequence, scene, draw, dependencies):
    if not a.job.isalnum():
        raise ValueError("invalid job")
    dst = AS_BUILT / "rev12" / a.job
    dst.mkdir(exist_ok=True)
    meta = dst / "render.json"
    sources = {f.relative_to(ROOT).as_posix(): sha(f) for f in [Path(__file__), ROOT / "cad/camera_relay.py", *dependencies]}
    config = dict(resolution=a.width, samples=a.samples, sources=sources, version=bpy.app.version_string)
    if meta.exists():
        data = json.loads(meta.read_text("utf8"))
        if data["setting"] != config:
            raise ValueError("render inputs changed")
    else:
        data = dict(setting=config, frames={})
    selected = set(a.only or [])
    wanted = []
    for step, side, face in jobs(sequence):
        key = label(step, side)
        if selected and not {step.name, step.name+"_"+str(step.j), key}.intersection(selected):
            continue
        item = data["frames"].get(key)
        if item:
            if json.loads(json.dumps(step.raw())) != item["pose"] or sha(dst/item["file"]) != item["sha"]:
                raise ValueError(("changed result", key))
            continue
        wanted.append((step, side, face, key))
    if not wanted:
        print("Existing collection", len(data["frames"]), flush=True)
        return
    print("Frames", len(wanted), flush=True)
    scene.render.filepath = str(dst / ("take%05d_" % len(data["frames"]) + "####"))
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 12
    scene.render.resolution_x = a.width
    scene.render.resolution_y = a.width*9//16
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.render.use_motion_blur = False
    scene.camera.data.dof.use_dof = False
    scene.frame_start = 1
    scene.frame_end = len(wanted)
    started = time.monotonic()
    info = {}
    def apply(sc, deps=None):
        if scene != sc:
            return
        s, side, face, k = wanted[min(len(wanted), max(1, sc.frame_current))-1]
        info[k] = draw(s, face)
    def save(sc, deps=None):
        i = sc.frame_current
        s, side, face, k = wanted[i-1]
        file = Path(sc.render.frame_path(frame=i))
        camera = sc.camera
        err = 0.
        for vec in ((0.,0.,0.), (1.,1.,0.), (0.,-1.,0.), (.35,.25,1.)):
            pos = tuple(x + u*.05*s.view.height_mm for x,u in zip(s.view.target,vec))
            world = .01*Vector(pos)
            loc = world_to_camera_view(sc, camera, world)
            px, py = s.view.project(pos)
            err = max(err, abs(1920.*loc.x-px), abs(1080.*(1.-loc.y)-py))
        if err > .04:
            raise ValueError(("camera", k, err))
        elapsed = round(time.monotonic()-started, 2)
        data["frames"][k] = dict(file=file.name, sha=sha(file), layer=face, pose=s.raw(),
                                aim_error=err, elapsed=elapsed, state=info[k])
        if i % 8 == 0 or i == 1 or i == len(wanted):
            dump(meta, data)
            print("record", k, i, len(wanted), elapsed, flush=True)
    bpy.app.handlers.frame_change_pre.append(apply)
    bpy.app.handlers.render_write.append(save)
    scene.frame_set(1)
    bpy.ops.render.render(animation=True)
    if not all(key in data["frames"] for *_, key in wanted):
        raise ValueError("incomplete render")
    print("Capture complete", len(data["frames"]), flush=True)


def options():
    p = argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--samples", type=int, default=12)
    p.add_argument("--only", nargs="+")
    return p.parse_args(sys.argv[sys.argv.index("--")+1:])
