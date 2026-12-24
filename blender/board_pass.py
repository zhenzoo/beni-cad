from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"cad"), str(ROOT/"blender")]
from board_relay import program, transfer, verify
from relay_render import capture, options
import card_studio as studio
from drive_cycles import U, matrix, Matrix, Vector, position, WORK


def render(a):
    verify()
    sc, objects = studio.setup(a.width, a.samples)
    lamp = next(ob for ob in sc.objects if ob.name.startswith("Fill"))
    def draw(step, layer):
        view = step.view
        cam = sc.camera
        pos, x, y = view.camera()
        cam.data.lens, cam.data.shift_x, cam.data.shift_y = view.lens, x, y
        cam.matrix_world = Matrix.Translation(U*Vector(pos)) @ Matrix(view.basis()).transposed().to_4x4()
        count = 0
        cards = {}
        for obj, r in objects:
            m = transfer(r, step, layer)
            obj.hide_render = obj.hide_viewport = m is None
            if m is not None:
                obj.matrix_world = matrix(m)
                count += 1
                if r["id"] in ("PCB_CPU_U2_Case", "PCB_CPU_U1_Case", "PCB_ISP_U1_Case", "Head_Flex_Image", "Head_Flex_Bridge", "PCB_Sensor_U1_Pixel"):
                    cards[r["id"]] = list(obj.matrix_world.translation)
        if count < 2:
            raise ValueError((step, layer))
        power, x, y, z, ev = step.light
        lamp.data.energy = power
        position(lamp, (x,y,z), (-.07, 0., .74))
        sc.view_settings.exposure = ev
        return dict(count=count, pieces=cards)
    capture(a, program(), sc, draw, [Path(__file__), ROOT/"cad/board_relay.py", ROOT/"blender/card_camera.py",
                                   ROOT/"blender/card_studio.py", ROOT/"blender/shot_design.py",
                                   *[WORK / key / file for key in studio.DOCS for file in ("assembly.npz","assembly.json")]])


if __name__ == "__main__":
    render(options())
