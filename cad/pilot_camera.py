from dataclasses import asdict, dataclass
import math
from pilot_common import Parts, Part, V, X, Y, axial, cuboid, group, radiused


@dataclass(frozen=True)
class Stack:
    axis: float = 68.75
    width: float = 16.
    core: float = .70
    sensor_back: float = 39.53
    ear_start: float = 41.57
    ear_end: float = 44.05
    axis_bore: float = 6.382
    rear_clearance: float = 6.54
    glass_x: float = 56.18
    cover: float = .30
    clear_w: float = 16.72
    clear_h: float = 12.68
    collar_w: float = 18.16
    collar_h: float = 13.56
    terminal_pitch: float = .30
    fpc_radius: float = 1.85
    fpc_thickness: float = .105
    fpc_width: float = 9.55
    bend_floor: float = 63.61

    @property
    def height(self):
        return self.width * 689 / 697

    def image(self, u, v):
        return (u - 637.5) * self.width / 697., self.axis + (v - 631.5) * self.width / 697.


def field_guard(r, g):
    y, z, depth = 0., g.axis, g.glass_x
    for k, name, first, last, mat, rgb, movement in [
        ("SeatBond", "基座胶环", 54.93, 55.02, "PSA", "353e46", "fixed"),
        ("GuardFrame", "前框 · 矩形通光孔", 55.02, depth - .10, "AL6061", "1d2329", "fixed"),
        ("ChangeSeal", "镜片可替换胶环", depth - .10, depth, "PSA", "202c32", "lift"),
        ("ChangeGlass", "独立平保护片", depth, depth + g.cover, "D263", "90b8c4", "lift")]:
        s = radiused(first, last, y, z, g.collar_w, g.collar_h, 1.16)
        if k != "ChangeGlass":
            s = s.cut(radiused(first - .02, last + .02, y, z, g.clear_w, g.clear_h, .62))
        r.add(k, name, s, mat, rgb, "candidate", "Head_Prime_Escutcheon", movement)
    r.record("window", dict(raw="Research §1.3 · cut away after abrasion", material="SCHOTT D 263 T eco",
                            inner_x=depth, outer_x=depth + g.cover, clear_yz=[g.clear_w, g.clear_h], n_d=1.5231,
                            coating_assumed=False, sealing_claim=False, field_tested=False))


def stems(r, g):
    x, end, z = g.ear_start, g.ear_end, g.axis
    carrier = radiused(x, end, 0., z, g.width, g.height, 1.09)
    guide = radiused(end, 47.02, 0., z, 2 * (g.width * .758), g.height, 1.24)
    mounts = []
    for i, (u, v, u1, v1, u2, v2) in enumerate([
        (193., 638., 193., 409., 111., 298.), (1061., 632., 1065., 861., 1142., 970.)]):
        y0, z0 = g.image(u, v)
        y1, z1 = g.image(u1, v1)
        y2, z2 = g.image(u2, v2)
        h = abs(z2 - z0) + g.width * 110 / 697
        w = abs(y2) - g.width / 2 + .46
        ear = radiused(x, end, y2 + (w / 2 if not i else -w / 2), z2 + (h / 2 if not i else -h / 2), w, h, 1.31)
        cut = axial(x - .05, end + .05, y0, z0, .94)
        if i:
            loc = axial(x - .05, end + .05, y1, z1, .66)
        else:
            loc = radiused(x - .05, end + .05, y1, z1, 1.76, 1.35, .675)
            loc.rotate(V(x, y1, z1), X, 20)
        carrier = carrier.fuse(ear).cut(cut).cut(loc)
        boss = axial(x - 1.31, x, y0, z0, 1.455)
        recess = cuboid(x - 1.41, x - .70, y0 - .26, y0 + .26, z0 - .91, z0 + .91).fuse(
            cuboid(x - 1.41, x - .70, y0 - .91, y0 + .91, z0 - .26, z0 + .26))
        screw = boss.cut(recess).fuse(axial(x, x + 5., y0, z0, .8))
        guide = guide.cut(axial(end - .02, x + 5.26, y0, z0, .81))
        tip = axial(x + .35, end, y1, z1, .575)
        guide = guide.fuse(tip)
        r.add("PrimeTie" + str(i + 1), "侧耳 · M1.6 螺钉包络", screw, "SS304", "84878b", "candidate",
              "CameraLug", "screw")
        mounts.append(dict(photo_main=[u, v], photo_locator=[u1, v1], axis=[y0, z0], locator=[y1, z1],
                           locator_form="round" if i else "oblique_slot"))
    r.recipes.update(guide=guide, relief=axial(end - .04, 47.15, 0., z, g.rear_clearance), stems=[])
    guide = guide.cut(r.recipes["relief"]).removeSplitter()
    joints = []
    for side in (-1., 1.):
        r.recipes["stems"].append(radiused(47.02, 50.83, side * 8.38, z, 1.15, 10.2, .37))
        guide = guide.fuse(r.recipes["stems"][-1])
        joints.append(radiused(50.83, 50.93, side * 8.38, z, 1.15, 10.2, .37))
    guide = guide.removeSplitter()
    r.add("CameraSeatFilm", "前框内缘 · 双侧接合面", group(joints), "PSA", "777266", "candidate", "Head_Prime_Escutcheon")
    r.recipes.update(ears=carrier, bore=axial(x - .05, end + .15, 0., z, g.axis_bore))
    carrier = carrier.cut(r.recipes["bore"]).removeSplitter()
    r.add("CameraLug", "主摄 · 非对称双耳与斜槽", carrier, "AL6061", "202326", "candidate", "Head_Prime_Carrier",
          "camera", ["Head_Prime_Carrier"] + [f"Head_Prime_M14_{n}" for n in range(1, 5)])
    r.add("CameraRegister", "镜头座 · 一圆一槽定位", guide, "AL6061", "414850", "candidate", "Head_Prime_Barrel")
    r.record("linkage", dict(photo="27-img12.jpg", scale_mm_px=g.width / 697., pixel_bounds=[289, 287, 986, 976],
                             measured_width_mm=None, design_width=g.width, method="rear view rotated to downward flex",
                             y_axis_pixels="+u", z_axis_pixels="+v", hardware=mounts, outer_datum_unconfirmed=True))


def sensor(r, g):
    z, x = g.axis, g.sensor_back
    card = radiused(x, x + g.core, 0., z, g.width, g.height, .29)
    removed = ["PCB_Sensor_Core", "PCB_Sensor_Vias"] + [f"PCB_Sensor_Copper_{n:02d}" for n in range(1, 9)]
    removed += ["PCB_Sensor_" + a + "_" + b for a in ("Mask", "Lands") for b in "FB"]
    removed += ["PCB_Sensor_" + s for s in ("Set_B_joint_Wet", "Set_B_term_Term", "Set_F_joint_Wet", "Set_F_C_Case",
                                            "Set_F_C_Cap", "Set_B_C_Case", "Set_B_C_Cap", "JF_Case", "JF_Latch", "JF_Fingers")]
    r.add("CameraCore", "成像基板 · 尺度候选", card, "FR4", "303736", "candidate", "PCB_Sensor_Core", "camera", removed)
    for side in (-1, 1):
        key = "Plus" if side > 0 else "Minus"
        a = [side * (g.width / 2 - .96), side * g.width / 2]
        foot = cuboid(x + g.core, x + g.core + .04, min(a), max(a), z - 5.5, z + 5.5)
        pillar = cuboid(x + g.core + .04, g.ear_start, min(a), max(a), z - 5.5, z + 5.5)
        r.add(key + "Seat", "主摄板侧支承", pillar, "AL6061", "41454b", "candidate", "CameraLug", "camera")
        r.add(key + "Tape", "侧支承绝缘胶", foot, "PSA", "a4977d", "candidate", "CameraCore", "camera")
    for tag, name, a, b, w, h, mat, color in [
        ("CamAttach", "感光封装 · 接合面", x + g.core, 40.27, 10.74, 8.28, "SAC", "989c9a"),
        ("CamDieFoot", "感光封装 · 底垫", 40.27, 40.312, 10.74, 8.28, "CU", "9a784b"),
        ("CamPackage", "感光封装 · 继承焦面", 40.312, 40.454, 10.94, 8.48, "LCP", "252d32"),
        ("CamPixel", "靶面 · 继承原光轴", 40.454, 40.462, 9.84412, 7.43096, "SILICON", "326986")]:
        peers = {"CamDieFoot": ["PCB_Sensor_U1_DiePad"], "CamPackage": ["PCB_Sensor_U1_Case"], "CamPixel": ["PCB_Sensor_U1_Pixel"]}
        r.add(tag, name, radiused(a, b, 0, z, w, h, .10), mat, color, "datum", "PCB_Sensor_U1_Pixel", "camera", peers.get(tag, []))


def bend_profile(points, radius, offset):
    result = []
    unit = lambda q: q / q.Length
    p0 = None
    for a, b, c in zip(points, points[1:], points[2:]):
        f, t = unit(b - a), unit(c - b)
        turn = unit(f.cross(t))
        length = radius * math.tan(math.acos(f.dot(t)) * .5)
        if length >= min((b - a).Length, (c - b).Length) * .5:
            raise ValueError("FPC straight too short")
        v, w = b - f * length, b + t * length
        centre = v + turn.cross(f) * radius
        if p0 is None:
            p0 = a + Y.cross(f) * offset
        v += Y.cross(f) * offset
        w += Y.cross(t) * offset
        mid = centre + unit(v + w - centre * 2.) * (v - centre).Length
        result.append(Part.makeLine(p0, v))
        result.append(Part.Arc(v, mid, w).toShape())
        p0 = w
    result.append(Part.makeLine(p0, c + Y.cross(t) * offset))
    return result


def ribbon(p, radius, a, b, y, width):
    left = bend_profile(p, radius, a)
    right = bend_profile(p, radius, b)
    v = lambda e: e.Vertexes[0].Point
    w = lambda e: e.Vertexes[-1].Point
    last = Part.makeLine(w(left[-1]), w(right[-1]))
    first = Part.makeLine(v(right[0]), v(left[0]))
    for e in right:
        e.reverse()
    outline = Part.Wire(left + [last] + list(reversed(right)) + [first])
    shape = Part.Face(outline).extrude(Y * width)
    shape.translate(V(0, y - width / 2, 0))
    return shape


def harness(r, g):
    f = g.fpc_thickness / 2
    x = g.sensor_back - .10 - f
    z = 72.38
    path = [V(x, 0., 68.9), V(x, 0., g.bend_floor), V(28.85, 0., g.bend_floor),
            V(21.84, 0., z), V(13.58, 0., z)]
    fpc = ribbon(path, g.fpc_radius, -f, f, 0., g.fpc_width)
    r.add("CameraTail", "PF00024-02 · 弯折包络", fpc, "PI", "423935", "candidate", "CameraCore", "camera",
          ["Head_Flex_Image", "Head_Flex_Image_Lanes", "Head_Flex_Image_Seal"])
    bottom = cuboid(x + f, g.sensor_back, -4.625, 4.625, 66.59, 68.9)
    r.add("CameraBond", "板端固定片", bottom, "PSA", "bbbcb9", "candidate", "CameraCore", "camera")
    n = 20
    width = (n - 1) * g.terminal_pitch + 2.21
    cx, cz, top = 15.48, 71.08, z - f
    border = cuboid(cx - 1.17, cx + 1.17, -width / 2, width / 2, cz, top)
    keep = cuboid(cx - .85, cx + .85, -width / 2 + .47, width / 2 - .47, cz - .1, top + .1)
    border = border.cut(keep)
    spacer = cuboid(cx - .31, cx + .31, -3.19, 3.19, cz, top)
    r.add("CameraBTB", "双列接口 · 仅占位", group([border, spacer]), "LCP", "252b2c", "candidate", "PCB_ISP_Core", "fixed",
          ["PCB_ISP_JF_Case", "PCB_ISP_JF_Fingers", "PCB_ISP_JF_Latch"])
    sites = []
    for sign in (-1, 1):
        for index in range(n):
            y = (index - (n - 1) * .5) * g.terminal_pitch
            u = cx + sign * .53
            sites.append(cuboid(u - .125, u + .125, y - .074, y + .074, cz, top))
    r.add("CameraContacts", "可见位置 · 每排二十处", group(sites), "CU", "d4a551", "candidate", "CameraBTB")
    r.record("contacts", dict(photo="28-img14.jpg", markings=["PF00024-02", "LT2634", "Camera Core"],
                              observed_array=[2, n], spacing_design_only_mm=g.terminal_pitch, electrical_count=None,
                              path_xz=[[v.x, v.z] for v in path], radius=g.fpc_radius, stack_mm=g.fpc_thickness,
                              old_reference="Sensor.JF and ISP.JF · 27 contacts at 0.4 mm", installed_mapping=None,
                              compatibility="replace both interfaces before fab", internal_copper=None))


def build(g=Stack()):
    r = Parts("Camera")
    r.record("layout", asdict(g))
    field_guard(r, g)
    stems(r, g)
    sensor(r, g)
    harness(r, g)
    return r
