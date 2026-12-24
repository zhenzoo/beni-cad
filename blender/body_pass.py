from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"cad"), str(ROOT/"blender")]
from body_relay import program, pose, attachment, verify
from relay_render import capture, options
import body_studio as studio
from drive_cycles import U, matrix, Matrix, Vector, position, WORK


def render(a):
    verify()
    sc, objects = studio.setup(["trunk02"], a.width, a.samples)
    required = {"Stereo_Window_Left","Stereo_Window_Right","Vision_Ribbon","Inertial_Ribbon","PDB_Carrier_Board"}
    if not required <= {r["id"] for _,r in objects}:
        raise ValueError("incomplete body")
    lamp = next(o for o in sc.objects if o.name.startswith("Fill"))
    def draw(step, layer):
        q = pose(step, layer)
        cam = sc.camera
        pos, cx, cy = q.view.camera()
        cam.data.lens, cam.data.shift_x, cam.data.shift_y = q.view.lens, cx, cy
        cam.matrix_world = Matrix.Translation(U*Vector(pos)) @ Matrix(q.view.basis()).transposed().to_4x4()
        count = 0
        tabs = {}
        for obj,r in objects:
            m = attachment(r, q)
            obj.hide_render = obj.hide_viewport = m is None
            if m is None:
                continue
            obj.matrix_world = matrix(m)
            count += 1
            if r.get("motion", "").startswith("tab_"):
                tabs[r["id"]] = [v/U for v in obj.matrix_world.translation]
        if count < 10 or layer=="service" and q.out < 350. and len(tabs)!=4:
            raise ValueError((step.name,step.j,layer,count,len(tabs)))
        ev, energy, x, y, z = step.light
        sc.view_settings.exposure = ev
        lamp.data.energy = energy
        position(lamp,(x,y,z),(-.15,0.,0.))
        return dict(count=count, pieces=tabs, stroke=q.stroke, out=q.out, bay=q.bay)
    capture(a, program(), sc, draw, [Path(__file__), ROOT/"cad/body_relay.py", ROOT/"blender/body_camera.py",
                                   ROOT/"blender/body_studio.py", ROOT/"blender/shot_design.py", ROOT/"cad/pack_profile.py",
                                   WORK/"trunk02/assembly.npz", WORK/"trunk02/assembly.json"])


if __name__ == "__main__":
    render(options())
