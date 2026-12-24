from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"cad"),str(ROOT/"blender")]
import head_pass
from head_optics import crops, box, turn
from relay_render import capture, options


def patches(a, sequence, sc, draw, dependencies):
    files = [*dependencies, Path(__file__), ROOT/"cad/head_optics.py", head_pass.STORY/"rotor/0721.json"]
    if a.job.startswith("turn"):
        return capture(a, turn(), sc, draw, files)
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU" if a.job.endswith("C") else "GPU"
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.cycles.denoising_use_gpu = False
    sc.cycles.max_bounces = 18
    sc.cycles.transmission_bounces = 17
    sc.cycles.caustics_refractive = False
    sc.cycles.caustics_reflective = False
    sc.render.use_border = True
    sc.render.use_crop_to_border = False
    big = a.job.startswith("macro")
    r = sc.render
    size = 516 if big else 136
    r.border_min_x = .5-size/1920.
    r.border_max_x = .5+size/1920.
    r.border_min_y = .5-size/1080.
    r.border_max_y = .5+size/1080.
    def frame(s, layer):
        info = draw(s, layer)
        x,y,q = box(s)
        if x!=960 or y!=540 or q>size-5:
            raise ArithmeticError(("frustum",s.name,s.j,x,y,q))
        info["disc"] = [x,y,q]
        return info
    capture(a, crops(big), sc, frame, files)


if __name__=="__main__":
    head_pass.capture = patches
    head_pass.render(options())
