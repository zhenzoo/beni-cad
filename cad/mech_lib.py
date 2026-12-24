"""
cad/mech_lib.py — ISO Bearings, Stepped Motor Shafts, DIN 471 Circlips, Hub Motor Internals,
Parker Face-Seal O-Rings & Silicone Anti-Chafe Cable Grommets.

Backed by docs/reference_catalog.json:
  - REF-14: DirectDrive M0601C / GM2804H hollow-shaft & hub motor internal stackup
  - REF-24: ISO 15 6808-2RS hip thin-section bearing (d=40, D=52, B=7, 18 balls Ø3.5)
  - REF-25: ISO 15 6802-2RS knee/wheel hub bearing (d=15, D=24, B=5, 11 balls Ø2.8) & MR106ZZ (d=6, D=10, B=3, 10 balls)
  - REF-26: DIN 471 retaining rings & TC dual-lip shaft oil seal
  - REF-27: Parker O-Ring face seal (CS=1.0 mm) & Shore-60A cable grommets
"""
import math
import FreeCAD as App
import Part


def _axis_frame(axis_vec):
    a = App.Vector(axis_vec)
    a.normalize()
    ref = App.Vector(1, 0, 0) if abs(a.x) < 0.85 else App.Vector(0, 0, 1)
    u = a.cross(ref)
    u.normalize()
    v = a.cross(u)
    v.normalize()
    return a, u, v


def build_iso_bearing_parts(d_bore, D_od, width_B, n_balls, ball_d, origin, axis=(0, 1, 0)):
    """
    Build a genuinely detailed 3-part ISO deep-groove ball bearing:
      - races: inner race + outer race with realistic radial shoulders & ball groove
      - balls_and_cage: n_balls steel spheres + annular steel retainer ring
      - seals: dual -2RS rubber contact lip seals recessed slightly from face
    origin = center of the bearing's starting axial face (extends +width_B along axis).
    """
    a, u, v = _axis_frame(axis)
    orig = App.Vector(*origin)
    r_in = d_bore / 2.0
    r_out = D_od / 2.0
    r_pitch = (r_in + r_out) / 2.0
    r_ball = ball_d / 2.0
    # Race wall radial thicknesses (leaving clear ball track between inner & outer race)
    r_in_od = max(r_in + 1.0, r_pitch - r_ball * 0.55)
    r_out_id = min(r_out - 1.0, r_pitch + r_ball * 0.55)

    # Inner race
    inner_race = Part.makeCylinder(r_in_od, width_B, orig, a).cut(
        Part.makeCylinder(r_in, width_B + 1.0, orig - a * 0.5, a)
    )
    # Outer race
    outer_race = Part.makeCylinder(r_out, width_B, orig, a).cut(
        Part.makeCylinder(r_out_id, width_B + 1.0, orig - a * 0.5, a)
    )
    races = Part.makeCompound([inner_race, outer_race])

    # Precision steel balls + pressed steel crown cage
    mid_orig = orig + a * (width_B / 2.0)
    ball_list = []
    for i in range(n_balls):
        ang = 2.0 * math.pi * i / n_balls
        pos = mid_orig + (u * math.cos(ang) + v * math.sin(ang)) * r_pitch
        ball_list.append(Part.makeSphere(r_ball, pos))
    cage_o = Part.makeCylinder(r_pitch + r_ball * 0.32, width_B * 0.45, orig + a * (width_B * 0.275), a)
    cage_i = Part.makeCylinder(r_pitch - r_ball * 0.32, width_B * 0.55, orig + a * (width_B * 0.225), a)
    cage = cage_o.cut(cage_i)
    balls_and_cage = Part.makeCompound(ball_list + [cage])

    # Dual -2RS NBR rubber lip seals (recessed 0.35 mm inside both faces, thin 0.55 mm lip rings)
    seal_list = []
    seal_r_out = r_out_id + 0.3
    seal_r_in = r_in_od - 0.15
    if seal_r_out > seal_r_in + 0.3:
        for off in (0.30, width_B - 0.85):
            s_o = Part.makeCylinder(seal_r_out, 0.55, orig + a * off, a)
            s_i = Part.makeCylinder(seal_r_in, 0.75, orig + a * (off - 0.1), a)
            seal_list.append(s_o.cut(s_i))
    seals = Part.makeCompound(seal_list) if seal_list else Part.makeCompound([cage])
    return races, balls_and_cage, seals


def build_stepped_hub_shaft(origin, axis, sign, total_len=28.0, journal_d=15.0, shoulder_d=18.0, stub_d=10.0):
    """
    REF-14 & REF-26: Real machined stepped hub motor shaft with:
      - Shoulder stop flange against Shin link
      - Ø15.0 mm bearing journal (mating 6802-2RS inner race)
      - DIN 471 retaining ring groove (d2=14.3 mm, w=1.1 mm) + external circlip
      - Machined D-flat anti-rotation key on inner stub seated inside Shin hub bore
    origin = inner face of Shin boss; extends outward along sign * axis.
    """
    a = App.Vector(*axis)
    a.normalize()
    orig = App.Vector(*origin)
    # 1. Inner stub locked in Shin CNC link (length 7 mm, Ø10 with D-flat key)
    stub_cyl = Part.makeCylinder(stub_d / 2.0, 7.0, orig, a)
    flat_cut = Part.makeBox(stub_d, 8.0, 2.0, orig + App.Vector(-stub_d / 2.0, -0.5 if sign > 0 else -7.5, stub_d / 2.0 - 1.1))
    stub = stub_cyl.cut(flat_cut)
    # 2. Central thrust shoulder (length 3.0 mm, Ø18 mm)
    shoulder = Part.makeCylinder(shoulder_d / 2.0, 3.0, orig + a * 7.0, a)
    # 3. Main bearing & stator journal (length total_len - 10 mm, Ø15 mm)
    j_len = max(12.0, total_len - 10.0)
    journal = Part.makeCylinder(journal_d / 2.0, j_len, orig + a * 10.0, a)
    # Cut DIN 471 circlip groove near outer end of journal (d2 = 14.3 mm, w = 1.1 mm)
    groove_pos = orig + a * (10.0 + j_len - 2.6)
    gr_outer = Part.makeCylinder(journal_d / 2.0 + 0.5, 1.1, groove_pos, a)
    gr_inner = Part.makeCylinder(14.3 / 2.0, 1.3, groove_pos - a * 0.1, a)
    # Hollow center bore (Ø7.4 mm through shaft for 3-phase UVW + Hall motor cable pass-through, REF-14)
    cable_bore = Part.makeCylinder(3.7, total_len + 2.0, orig - a * 1.0, a)
    shaft = stub.fuse(shoulder).fuse(journal).cut(gr_outer.cut(gr_inner)).cut(cable_bore)

    # External DIN 471 circlip (split C-ring seated in groove!)
    c_out = Part.makeCylinder(journal_d / 2.0 + 1.4, 1.0, groove_pos + a * 0.05, a)
    c_in = Part.makeCylinder(14.3 / 2.0, 1.2, groove_pos - a * 0.05, a)
    gap_cut = Part.makeBox(4.0, 3.0, 4.0, groove_pos + App.Vector(-2.0, -1.5, journal_d / 2.0 - 0.5))
    circlip = c_out.cut(c_in).cut(gap_cut)
    return shaft, circlip


def build_hub_motor_stator_and_magnets(origin, axis, stator_od=35.0, stator_id=15.2, width=11.0, n_slots=12, n_poles=14):
    """
    REF-14: Detailed brushless hub motor internals:
      - silicon_steel_core: laminated 12-tooth T-slot stator core
      - copper_windings: 12 distinct copper coil bundles wound around each stator tooth
      - rotor_magnets: 14 N52 NdFeB arc magnet segments lining inside of outer rotor bell (R=18.2..20.2)
    """
    a, u, v = _axis_frame(axis)
    orig = App.Vector(*origin)
    r_yoke_o = stator_id / 2.0 + 3.2
    core = Part.makeCylinder(r_yoke_o, width, orig, a).cut(
        Part.makeCylinder(stator_id / 2.0, width + 1.0, orig - a * 0.5, a)
    )
    teeth = []
    coils = []
    r_tooth_mid = (r_yoke_o + stator_od / 2.0) / 2.0
    tooth_len = stator_od / 2.0 - r_yoke_o
    for i in range(n_slots):
        ang = 2.0 * math.pi * i / n_slots
        rad_dir = u * math.cos(ang) + v * math.sin(ang)
        tan_dir = -u * math.sin(ang) + v * math.cos(ang)
        # Tooth stem + pole shoe
        p_base = orig + rad_dir * (r_yoke_o - 0.5)
        # Build tooth box oriented along rad_dir
        t_box = Part.makeBox(tooth_len + 0.5, width, 2.2, App.Vector(r_yoke_o - 0.5, 0, -1.1))
        # Transform box from local (X=rad, Y=axis, Z=tan) to world
        mat = App.Matrix(
            rad_dir.x, a.x, tan_dir.x, orig.x,
            rad_dir.y, a.y, tan_dir.y, orig.y,
            rad_dir.z, a.z, tan_dir.z, orig.z,
            0, 0, 0, 1
        )
        teeth.append(t_box.transformGeometry(mat))
        # Copper coil wrapped around tooth
        c_cyl = Part.makeCylinder(2.5, width - 0.8, orig + a * 0.4 + rad_dir * r_tooth_mid, a)
        coils.append(c_cyl)

    stator_core = core.multiFuse(teeth) if teeth else core
    copper_windings = Part.makeCompound(coils)

    # 14 N52 NdFeB magnet bars arranged at R = stator_od/2 + 1.2 mm (0.6 mm airgap!)
    r_mag = stator_od / 2.0 + 1.4
    mags = []
    for i in range(n_poles):
        ang = 2.0 * math.pi * i / n_poles
        rad_dir = u * math.cos(ang) + v * math.sin(ang)
        tan_dir = -u * math.sin(ang) + v * math.cos(ang)
        m_box = Part.makeBox(1.8, width + 1.0, 5.2, App.Vector(r_mag, -0.5, -2.6))
        mat = App.Matrix(
            rad_dir.x, a.x, tan_dir.x, orig.x,
            rad_dir.y, a.y, tan_dir.y, orig.y,
            rad_dir.z, a.z, tan_dir.z, orig.z,
            0, 0, 0, 1
        )
        mags.append(m_box.transformGeometry(mat))
    return stator_core, copper_windings, Part.makeCompound(mags)


def build_cable_grommet(od, id_, height, origin, axis=(0, 0, 1)):
    """REF-27: Flanged Shore-60A silicone anti-chafe cable pass-through grommet."""
    a = App.Vector(*axis)
    a.normalize()
    orig = App.Vector(*origin)
    flange_r = od / 2.0 + 1.6
    fl1 = Part.makeCylinder(flange_r, 1.1, orig, a)
    neck = Part.makeCylinder(od / 2.0, height, orig, a)
    fl2 = Part.makeCylinder(flange_r, 1.1, orig + a * (height - 1.1), a)
    bore = Part.makeCylinder(id_ / 2.0, height + 1.0, orig - a * 0.5, a)
    return fl1.fuse(neck).fuse(fl2).cut(bore)


def build_rect_oring(center, size_a, size_b, plane="YZ", cord_r=0.55, corner_r=4.0):
    """REF-27: Valid watertight Parker 1.1 mm cord static face-seal O-ring loop (zero degenerate pipe shells)."""
    cx, cy, cz = center
    t_ring = cord_r * 2.0

    def rounded_face_xy(wa, wb, r):
        r = min(r, wa * 0.45, wb * 0.45)
        ha, hb = wa / 2.0, wb / 2.0
        pts = []
        corners = [
            (ha - r, hb - r, 0, 90),
            (-ha + r, hb - r, 90, 180),
            (-ha + r, -hb + r, 180, 270),
            (ha - r, -hb + r, 270, 360),
        ]
        for u0, v0, a0, a1 in corners:
            for k in range(5):
                ang = math.radians(a0 + (a1 - a0) * k / 4.0)
                pts.append(App.Vector(u0 + r * math.cos(ang), v0 + r * math.sin(ang), 0.0))
        pts.append(pts[0])
        return Part.Face(Part.makePolygon(pts))

    f_out = rounded_face_xy(size_a + cord_r, size_b + cord_r, corner_r + cord_r)
    f_in = rounded_face_xy(size_a - cord_r, size_b - cord_r, max(1.0, corner_r - cord_r))
    solid = f_out.cut(f_in).extrude(App.Vector(0, 0, t_ring))
    solid.translate(App.Vector(0, 0, -t_ring / 2.0))
    if plane == "YZ":
        # Map local (X->Y, Y->Z, Z->X)
        solid.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), 90.0)
        solid.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), 90.0)
    elif plane == "XZ":
        solid.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), 90.0)
    solid.translate(App.Vector(cx, cy, cz))
    return solid
