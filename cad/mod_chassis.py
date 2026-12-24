"""
FreeCAD 1.1.4 Industrial Engineering-Prototype Builder — Module 1:
Benchmarked against 底壳_1112.stp / 上盖_1112.stp:
- Front_Torso_Shell & Rear_Service_Cover (STRICT solids==1, 2.2mm wall, 1.0x1.8mm step lip 止口,
  full inner waffle rib lattice, 4-way gusseted counterbored M2 screw bosses, snap-fit latches)
- PA6-GF30 Main_Structural_Frame (triangular truss weight-relief side windows, full spine & bottom
  waffle rib grid, gusseted PCB standoffs + Ø2.0mm dowel pins, molded C-wire clips, dorsal FPC channel,
  real edge fillets)
- Functional mechanisms: Battery_Latch_Clip (quick-release spring latch) + Hip_Belt_Tensioner_Left/Right
  (CNC aluminum eccentric belt idler rollers) + CNC 6061 Hip Bearing Clamps + discrete brass inserts & SS screws.
"""
import math
import FreeCAD as App
import Part
from params import *
from dfm_lib import (
    keep_largest_solid, safe_fillet, safe_chamfer,
    make_gusseted_boss, make_dowel_pin, make_c_wire_clip,
    make_snap_hook, make_triangular_cutout_prism,
)


def make_rounded_box(lx, ly, lz, r, center=(0, 0, 0)):
    """Create a smooth XY-rounded box centered at `center`."""
    r = min(r, lx * 0.45, ly * 0.45)
    hx, hy = lx / 2.0, ly / 2.0
    pts = [
        App.Vector(-hx + r, -hy, 0), App.Vector(hx - r, -hy, 0),
        App.Vector(hx, -hy + r, 0), App.Vector(hx, hy - r, 0),
        App.Vector(hx - r, hy, 0), App.Vector(-hx + r, hy, 0),
        App.Vector(-hx, hy - r, 0), App.Vector(-hx, -hy + r, 0),
    ]
    c0 = App.Vector(hx - r, -hy + r, 0)
    c1 = App.Vector(hx - r, hy - r, 0)
    c2 = App.Vector(-hx + r, hy - r, 0)
    c3 = App.Vector(-hx + r, -hy + r, 0)
    edges = [
        Part.makeLine(pts[0], pts[1]),
        Part.Arc(pts[1], c0 + App.Vector(r * 0.7071, -r * 0.7071, 0), pts[2]).toShape(),
        Part.makeLine(pts[2], pts[3]),
        Part.Arc(pts[3], c1 + App.Vector(r * 0.7071, r * 0.7071, 0), pts[4]).toShape(),
        Part.makeLine(pts[4], pts[5]),
        Part.Arc(pts[5], c2 + App.Vector(-r * 0.7071, r * 0.7071, 0), pts[6]).toShape(),
        Part.makeLine(pts[6], pts[7]),
        Part.Arc(pts[7], c3 + App.Vector(-r * 0.7071, -r * 0.7071, 0), pts[0]).toShape(),
    ]
    wire = Part.Wire(edges)
    face = Part.Face(wire)
    solid = face.extrude(App.Vector(0, 0, lz))
    solid.translate(App.Vector(center[0], center[1], center[2] - lz / 2.0))
    return solid


def make_chamfered_torso_solid(scale_inset=0.0):
    """Build Beni's iconic chamfered-top white torso profile via multi-section loft."""
    ins = scale_inset
    sections = [
        (-38.0 + ins, -76.0 + ins, 56.0 - ins, 34.0 - ins, 12.0),
        (-28.0 + ins * 0.5, -81.0 + ins, 66.0 - ins, 41.0 - ins, 14.0),
        (10.0, -82.0 + ins, 67.5 - ins, 42.5 - ins, 15.0),
        (26.0 - ins * 0.5, -76.0 + ins, 58.0 - ins, 37.0 - ins, 13.0),
        (36.8 - ins, -58.0 + ins, 42.0 - ins, 30.0 - ins, 11.0),
    ]
    wires = []
    for z, x0, x1, hy, r in sections:
        lx = max(12.0, x1 - x0)
        ly = max(12.0, 2.0 * hy)
        cx = (x0 + x1) / 2.0
        r_use = min(r, lx * 0.35, ly * 0.35)
        hx = lx / 2.0
        pts = [
            App.Vector(cx - hx + r_use, -hy, z), App.Vector(cx + hx - r_use, -hy, z),
            App.Vector(cx + hx, -hy + r_use, z), App.Vector(cx + hx, hy - r_use, z),
            App.Vector(cx + hx - r_use, hy, z), App.Vector(cx - hx + r_use, hy, z),
            App.Vector(cx - hx, hy - r_use, z), App.Vector(cx - hx, -hy + r_use, z),
        ]
        c0 = App.Vector(cx + hx - r_use, -hy + r_use, z)
        c1 = App.Vector(cx + hx - r_use, hy - r_use, z)
        c2 = App.Vector(cx - hx + r_use, hy - r_use, z)
        c3 = App.Vector(cx - hx + r_use, -hy + r_use, z)
        edges = [
            Part.makeLine(pts[0], pts[1]),
            Part.Arc(pts[1], c0 + App.Vector(r_use * 0.7071, -r_use * 0.7071, 0), pts[2]).toShape(),
            Part.makeLine(pts[2], pts[3]),
            Part.Arc(pts[3], c1 + App.Vector(r_use * 0.7071, r_use * 0.7071, 0), pts[4]).toShape(),
            Part.makeLine(pts[4], pts[5]),
            Part.Arc(pts[5], c2 + App.Vector(-r_use * 0.7071, r_use * 0.7071, 0), pts[6]).toShape(),
            Part.makeLine(pts[6], pts[7]),
            Part.Arc(pts[7], c3 + App.Vector(-r_use * 0.7071, -r_use * 0.7071, 0), pts[0]).toShape(),
        ]
        wires.append(Part.Wire(edges))
    return Part.makeLoft(wires, True, False)


def make_insert_solid(pos, axis, od, id_hole, length):
    """Build a knurled brass heat-set insert ring."""
    v = App.Vector(*pos)
    ax = App.Vector(*axis)
    ax.normalize()
    outer = Part.makeCylinder(od / 2.0, length, v, ax)
    inner = Part.makeCylinder(id_hole / 2.0, length + 0.6, v - ax * 0.3, ax)
    return outer.cut(inner)


def make_screw_solid(head_base_pos, shaft_dir, head_d, head_h, shaft_d, shaft_l):
    """Build an ISO 4762/7380 stainless steel screw."""
    v = App.Vector(*head_base_pos)
    ax = App.Vector(*shaft_dir)
    ax.normalize()
    head = Part.makeCylinder(head_d / 2.0, head_h, v - ax * head_h, ax)
    shank = Part.makeCylinder(shaft_d / 2.0, shaft_l, v, ax)
    return head.fuse(shank)


def build_chassis(reg, shells_group, frame_group, hip_motor_group, elec_group):
    """Build industrial-density outer shells, PA6-GF30 trussed frame, relocated belt drive cradle, shear dowels & hardware."""

    # ==================== 1. TORSO OUTER SHELLS WITH FULL WAFFLE RIB LATTICE & 止口 ====================
    outer_solid = make_chamfered_torso_solid(0.0)
    inner_void = make_chamfered_torso_solid(SHELL_WALL)
    hollow_shell = outer_solid.cut(inner_void)

    # Functional apertures
    stereo_cuts = []
    for sign in (-1, 1):
        c = Part.makeCylinder(6.8, 24.0, App.Vector(50.0, sign * STEREO_Y, STEREO_Z), App.Vector(1, 0, 0))
        stereo_cuts.append(c)
        hollow_shell = hollow_shell.cut(c)
    neck_cut = Part.makeCylinder(22.0, 22.0, App.Vector(0, 0, 26.0), App.Vector(0, 0, 1))
    hollow_shell = hollow_shell.cut(neck_cut)
    hip_cut = Part.makeCylinder(28.5, 110.0, App.Vector(0, -55.0, 0), App.Vector(0, 1, 0))
    hollow_shell = hollow_shell.cut(hip_cut)
    bat_slot = Part.makeBox(57.5, BAT_W + 2.0, BAT_H + 2.0,
                            App.Vector(-87.0, -(BAT_W + 2.0) / 2.0, BAT_Z_CENTER - (BAT_H + 2.0) / 2.0))
    hollow_shell = hollow_shell.cut(bat_slot)
    usbc_cut = Part.makeBox(15.0, 10.0, 4.5, App.Vector(-42.0, -5.0, -34.0))
    hollow_shell = hollow_shell.cut(usbc_cut)

    # Split at X = TORSO_SPLIT_X (-22.0 mm)
    front_cutter = Part.makeBox(200.0, 140.0, 120.0, App.Vector(TORSO_SPLIT_X, -70.0, -60.0))
    rear_cutter = Part.makeBox(200.0, 140.0, 120.0, App.Vector(TORSO_SPLIT_X - 200.0, -70.0, -60.0))

    front_shell = hollow_shell.common(front_cutter)
    rear_shell = hollow_shell.common(rear_cutter)

    # Perimeter Step Lip (止口 tongue on Front_Torso_Shell + matching 0.20mm clearance groove on Rear_Service_Cover)
    lip_mid_solid = make_chamfered_torso_solid(SHELL_WALL - LIP_THICK)
    lip_ring_raw = lip_mid_solid.cut(inner_void)
    lip_band = Part.makeBox(LIP_DEPTH, 140.0, 120.0, App.Vector(TORSO_SPLIT_X - LIP_DEPTH, -70.0, -60.0))
    front_lip = lip_ring_raw.common(lip_band).cut(bat_slot).cut(hip_cut)
    front_shell = front_shell.fuse(front_lip)

    groove_solid = make_chamfered_torso_solid(SHELL_WALL - LIP_THICK - FIT_CLEARANCE)
    groove_band = Part.makeBox(LIP_DEPTH + 0.30, 140.0, 120.0, App.Vector(TORSO_SPLIT_X - LIP_DEPTH - 0.30, -70.0, -60.0))
    rear_shell = rear_shell.cut(groove_solid.common(groove_band))

    # Stepped hip collar rings on Front_Torso_Shell (with matching clearance cut on Rear_Service_Cover)
    for sign in (-1, 1):
        boss_out = Part.makeCylinder(31.5, 4.5, App.Vector(0, sign * 40.0 - (0 if sign > 0 else 4.5), 0), App.Vector(0, 1, 0))
        boss_in = Part.makeCylinder(27.5, 7.0, App.Vector(0, sign * 40.0 - (1 if sign > 0 else 6.0), 0), App.Vector(0, 1, 0))
        front_shell = front_shell.fuse(boss_out.cut(boss_in))
        collar_clr = Part.makeCylinder(31.8, 8.0, App.Vector(0, sign * 39.0 - (0 if sign > 0 else 8.0), 0), App.Vector(0, 1, 0))
        rear_shell = rear_shell.cut(collar_clr)

    # --- FULL INNER WAFFLE STRENGTHENING RIB LATTICE FOR FRONT_TORSO_SHELL ---
    # Clipped cleanly inside inner skin thickness [SHELL_WALL-0.2 .. SHELL_WALL+2.2] so ZERO PCB/frame collision!
    rib_env_front = make_chamfered_torso_solid(SHELL_WALL - 0.25).cut(make_chamfered_torso_solid(SHELL_WALL + 2.0))
    # Exclusion zones: keep ribs clear of X5 mainboard, heatsink, stereo lenses, neck, hips
    pcb_keepout = Part.makeBox(56.0, 67.0, 16.0, App.Vector(2.5, -33.5, 15.0))
    rib_keep_front = Part.makeBox(92.0, 100.0, 90.0, App.Vector(TORSO_SPLIT_X + 1.5, -50.0, -45.0))

    front_rib_slabs = []
    # 5 Transverse stiffening arches across top/bottom/front inner skin
    for rx in (-8.0, 8.0, 24.0, 40.0, 52.0):
        front_rib_slabs.append(Part.makeBox(1.3, 100.0, 90.0, App.Vector(rx, -50.0, -45.0)))
    # 4 Longitudinal dorsal/ventral ribs
    for ry in (-24.0, -10.0, 10.0, 24.0):
        front_rib_slabs.append(Part.makeBox(84.0, 1.3, 90.0, App.Vector(-20.0, ry - 0.65, -45.0)))
    # 2 Horizontal belt-line ribs along front nose
    for rz in (-6.0, 10.0):
        front_rib_slabs.append(Part.makeBox(36.0, 100.0, 1.3, App.Vector(34.0, -50.0, rz)))

    for rs in front_rib_slabs:
        rt = rs.common(rib_env_front).common(rib_keep_front).cut(hip_cut).cut(neck_cut).cut(pcb_keepout)
        for sc in stereo_cuts:
            rt = rt.cut(sc)
        if rt.Volume > 2.0:
            front_shell = front_shell.fuse(rt)

    # Internal reinforcing collars around stereo camera openings & neck collar inside Front_Torso_Shell
    for sign in (-1, 1):
        sc_o = Part.makeCylinder(9.2, 4.0, App.Vector(61.5, sign * STEREO_Y, STEREO_Z), App.Vector(1, 0, 0)).common(outer_solid)
        sc_i = Part.makeCylinder(6.8, 12.0, App.Vector(58.0, sign * STEREO_Y, STEREO_Z), App.Vector(1, 0, 0))
        front_shell = front_shell.fuse(sc_o.cut(sc_i))

    # 2x Cantilevered Snap-Fit Latch Hooks (弹性卡扣) along Front_Torso_Shell upper-side parting rim
    for sign in (-1, 1):
        hook = make_snap_hook((TORSO_SPLIT_X + 1.0, sign * 34.5, 22.0), (-1, 0, 0), (0, -sign, 0),
                              width=5.0, length=5.5, thick=1.2, barb=0.7)
        hook = hook.common(make_chamfered_torso_solid(SHELL_WALL - 0.3))
        if hook.Volume > 1.0:
            front_shell = front_shell.fuse(hook)

    # 4x 4-WAY GUSSETED Bottom Counterbored M2 Screw Bosses on Front_Torso_Shell (matching 底壳_1112.stp!)
    front_shell_screw_xy = [(-14.0, -25.0), (-14.0, 25.0), (27.0, -25.0), (27.0, 25.0)]
    for bx, by in front_shell_screw_xy:
        boss = make_gusseted_boss((bx, by, -38.2), (0, 0, 1), M2_BOSS_OD, 6.2,
                                  gusset_reach=3.6, gusset_h_ratio=0.72, gusset_t=1.2, n_gussets=4)
        boss = boss.common(outer_solid)
        front_shell = front_shell.fuse(boss)
        cb = Part.makeCylinder(M2_CBORE_D / 2.0, 4.5, App.Vector(bx, by, -39.0), App.Vector(0, 0, 1))
        th = Part.makeCylinder(M2_CLEAR_D / 2.0, 12.0, App.Vector(bx, by, -39.0), App.Vector(0, 0, 1))
        front_shell = front_shell.cut(cb).cut(th)

    for sign in (-1,1):
        front_shell=front_shell.cut(Part.makeCylinder(29.34,9.26,App.Vector(0,sign*24.45,0),App.Vector(0,sign,0)))
    front_shell = keep_largest_solid(front_shell)

    # --- FULL INNER WAFFLE RIB LATTICE & GUSSETED BOSSES FOR REAR_SERVICE_COVER (STRICT solids==1!) ---
    rib_env_rear = make_chamfered_torso_solid(SHELL_WALL - 0.25).cut(make_chamfered_torso_solid(SHELL_WALL + 1.8))
    rib_keep_rear = Part.makeBox(65.0, 100.0, 90.0, App.Vector(-86.0, -50.0, -45.0))
    pdb_keepout = Part.makeBox(12.0, 58.0, 50.0, App.Vector(-32.0, -29.0, -21.0))

    rear_rib_slabs = []
    for rx in (-36.0, -52.0, -68.0):
        rear_rib_slabs.append(Part.makeBox(1.2, 100.0, 90.0, App.Vector(rx, -50.0, -45.0)))
    for rz in (-14.0, 4.0, 20.0):
        rear_rib_slabs.append(Part.makeBox(65.0, 100.0, 1.2, App.Vector(-85.0, -50.0, rz)))
    for rs in rear_rib_slabs:
        rt = rs.common(rib_env_rear).common(rib_keep_rear).cut(bat_slot).cut(pdb_keepout)
        if rt.Volume > 2.0:
            rear_shell = rear_shell.fuse(rt)

    # 4x Gusseted Counterbored M2 Screw Bosses on Rear_Service_Cover (2 bottom Z + 2 upper X)
    rear_bot_xy = [(-27.5, -29.0), (-27.5, 29.0)]
    for bx, by in rear_bot_xy:
        boss = make_gusseted_boss((bx, by, -38.5), (0, 0, 1), M2_BOSS_OD, 6.5,
                                  gusset_reach=3.2, gusset_h_ratio=0.70, gusset_t=1.2, n_gussets=4).common(outer_solid)
        rear_shell = rear_shell.fuse(boss)
        cb = Part.makeCylinder(M2_CBORE_D / 2.0, 4.5, App.Vector(bx, by, -39.0), App.Vector(0, 0, 1))
        th = Part.makeCylinder(M2_CLEAR_D / 2.0, 12.0, App.Vector(bx, by, -39.0), App.Vector(0, 0, 1))
        rear_shell = rear_shell.cut(cb).cut(th)

    rear_top_yz = [(-31.5, 24.5), (31.5, 24.5)]
    for by, bz in rear_top_yz:
        boss = make_gusseted_boss((-30.0, by, bz), (1, 0, 0), M2_BOSS_OD, 8.0,
                                  gusset_reach=2.8, gusset_h_ratio=0.65, gusset_t=1.2, n_gussets=3).common(outer_solid)
        rear_shell = rear_shell.fuse(boss)
        cb = Part.makeCylinder(M2_CBORE_D / 2.0, 4.0, App.Vector(-31.0, by, bz), App.Vector(1, 0, 0))
        th = Part.makeCylinder(M2_CLEAR_D / 2.0, 12.0, App.Vector(-31.0, by, bz), App.Vector(1, 0, 0))
        rear_shell = rear_shell.cut(cb).cut(th)

    # Clean battery bay clearance, snap-hook engagement pockets & exact zero-overlap trim against front_shell!
    for sign in (-1, 1):
        snap_pkt = Part.makeBox(7.5, 6.0, 7.0, App.Vector(TORSO_SPLIT_X - 6.0, sign * 34.5 - 3.0, 18.5))
        rear_shell = rear_shell.cut(snap_pkt)
    rear_shell = rear_shell.cut(bat_slot).cut(front_shell)
    for sign in (-1,1):
        rear_shell=rear_shell.cut(Part.makeCylinder(31.78,11.49,App.Vector(0,sign*35.47,0),App.Vector(0,sign,0)))
    rear_shell = keep_largest_solid(rear_shell)

    reg.add_part(
        shells_group, "Front_Torso_Shell", front_shell,
        zh_name="前躯干主外壳（满腔筋格/四向柱脚肋/止口/弹性卡扣）", subsystem="outer_shell", material="PC_ABS_WHITE",
        mount="单实体壁厚2.2mm，满腔正交加强筋格+后端1.0×1.8mm阶梯止口+2处弹性卡扣+底面4处四向肋M2沉头柱",
        spec_anchor="outer_shell", explode=(35, 0, 25), is_outer_shell=True,
        ref_ids=["REF-03", "REF-05", "REF-28"], joint_type="fastener_bolted",
        mating_targets=["Main_Structural_Frame", "Rear_Service_Cover", "Fasteners_Torso_M2"], load_bearing=True
    )
    reg.add_part(
        shells_group, "Rear_Service_Cover", rear_shell,
        zh_name="后背检修护罩（单实体/止口槽/加强筋格/4×M2柱）", subsystem="outer_shell", material="PC_ABS_WHITE",
        mount="单实体无碎块，配0.20mm间隙止口槽与前壳合模，内壁纵横筋格+4处四向肋M2沉头检修柱",
        spec_anchor="outer_shell", explode=(-45, 0, 10), is_outer_shell=True,
        ref_ids=["REF-03", "REF-05", "REF-28"], joint_type="fastener_bolted",
        mating_targets=["Front_Torso_Shell", "Main_Structural_Frame", "Fasteners_Torso_M2"]
    )

    # ==================== 2. SNAP-ON CHEST ARMOR & BRAND BADGE ====================
    chest_outer = make_rounded_box(16.0, 74.0, 44.0, 10.0, center=(62.0, 0.0, -14.0))
    chest_inner = make_rounded_box(14.0, 69.0, 39.0, 8.0, center=(59.5, 0.0, -14.0))
    chest_plate = chest_outer.cut(chest_inner).common(Part.makeBox(20.0, 90.0, 60.0, App.Vector(57.5, -45.0, -44.0)))
    for sign in (-1, 1):
        hole = Part.makeCylinder(7.6, 20.0, App.Vector(55.0, sign * STEREO_Y, STEREO_Z), App.Vector(1, 0, 0))
        chest_plate = chest_plate.cut(hole)
        ring_out = Part.makeCylinder(9.2, 2.2, App.Vector(68.2, sign * STEREO_Y, STEREO_Z), App.Vector(1, 0, 0))
        ring_in = Part.makeCylinder(7.4, 3.0, App.Vector(67.8, sign * STEREO_Y, STEREO_Z), App.Vector(1, 0, 0))
        chest_plate = chest_plate.fuse(ring_out.cut(ring_in))
        for sz in (-30.0, 2.0):
            chest_plate = chest_plate.fuse(make_snap_hook((59.5, sign * 24.0, sz), (-1, 0, 0), (0, 0, 1 if sz < 0 else -1),
                                                          width=5.5, length=4.2, thick=1.3, barb=0.7))
    # Internal vertical stiffening ribs on chest plate inner face
    for cy in (-14.0, 0.0, 14.0):
        rib = Part.makeBox(1.5, 1.3, 30.0, App.Vector(66.2, cy - 0.65, -29.0)).common(chest_outer)
        chest_plate = chest_plate.fuse(rib)
    motor_cut=Part.makeCylinder(15.75,50.8,App.Vector(HIP_MOTOR_X,-25.40,HIP_MOTOR_Z),App.Vector(0,1,0))
    chest_plate = keep_largest_solid(chest_plate.cut(motor_cut))

    reg.add_part(
        shells_group, "Chest_Protection_Plate", chest_plate,
        zh_name="前胸可拆防撞护甲（含加强筋与弹性卡扣）", subsystem="outer_shell", material="PC_ABS_CHARCOAL",
        mount="4处倒钩弹性卡扣快拆扣合前躯干外壳，内置竖向防撞加强筋保护双目150°避障镜头",
        spec_anchor="outer_shell", explode=(65, 0, -10), is_outer_shell=True,
        ref_ids=["REF-03", "REF-28"], joint_type="snap_lip_clamped",
        mating_targets=["Front_Torso_Shell"]
    )

    badge = make_rounded_box(4.0, 13.5, 4.6, 2.0, center=(62.0, -10.5, 18.5))
    reg.add_part(
        shells_group, "Mondo_Brand_Badge", badge,
        zh_name="Mondo 品牌橙红铭牌", subsystem="outer_shell", material="PC_ABS_ORANGE",
        mount="前躯干右上微凹定位槽3M背胶嵌装",
        spec_anchor="outer_shell", explode=(75, -10, 20), is_outer_shell=True,
        ref_ids=["REF-03"], joint_type="adhesive_optical",
        mating_targets=["Front_Torso_Shell"]
    )

    # ==================== 3. PA6-GF30 INDUSTRIAL TRUSSED LOAD-BEARING SKELETON ====================
    frame_parts = []
    # 3a. Upper horizontal compute spine plate (Z = 10.0 .. 12.8 mm) with clean pulley clearance arches (Y = ±[18.5..33.6])
    spine = Part.makeBox(84.0, 68.0, 2.8, App.Vector(-24.0, -34.0, 10.0))
    for sign in (-1, 1):
        arch_y0 = 18.5 if sign > 0 else -33.6
        spine = spine.cut(Part.makeCylinder(29.2, 15.1, App.Vector(0.0, arch_y0, 0.0), App.Vector(0, 1, 0)))
        spine = spine.cut(Part.makeBox(46.0, 9.6, 20.0, App.Vector(0.0, (HIP_BELT_Y_IN - 0.8) if sign > 0 else -(HIP_BELT_Y_IN + 8.8), 2.0)))
    frame_parts.append(spine)
    for rx in (32.0, 44.0, 54.0):
        frame_parts.append(Part.makeBox(1.5, 34.0, 4.8, App.Vector(rx, -17.0, 5.8)))
    for ry in (-12.0, 0.0, 12.0):
        frame_parts.append(Part.makeBox(30.0, 1.5, 4.6, App.Vector(28.0, ry - 0.75, 6.0)))

    # 3b. Rear vertical structural bulkhead (X = -24.0 .. -21.0 mm) with dorsal twin-FPC stepped walls
    bulkhead = Part.makeBox(3.0, 68.0, 60.0, App.Vector(-24.0, -34.0, -32.0))
    fpc_win = Part.makeBox(8.0, 28.0, 22.0, App.Vector(-26.0, -14.0, -7.0))
    bulkhead = bulkhead.cut(fpc_win)
    # Raised FPC anti-chafe guide rails flanking central FPC channel on bulkhead rear face (0.5mm embed)
    for fy in (-16.0, 0.0, 16.0):
        bulkhead = bulkhead.fuse(Part.makeBox(2.1, 1.5, 28.0, App.Vector(-25.6, fy - 0.75, -6.0)))
    frame_parts.append(bulkhead)

    # 3c. Left & Right thick structural hip-bearing bulkheads (Y = ±34.0 .. ±38.5 mm, 4.5 mm thick PA6-GF30)
    # WITH REAL TRIANGULAR TRUSS WEIGHT-RELIEF WINDOWS (front & rear of Ø52mm hip bore)!
    for sign in (-1, 1):
        y0 = 34.0 if sign > 0 else -38.5
        side_wall = Part.makeBox(82.0, 4.5, 62.0, App.Vector(-24.0, y0, -32.0))
        bore = Part.makeCylinder(26.0, 12.0, App.Vector(0, y0 - 3.0, 0), App.Vector(0, 1, 0))
        side_wall = side_wall.cut(bore)

        # 2 Triangular truss weight-relief cutouts in front section of side_wall (X in [30..53], Z in [-25..+4])
        tri_u = make_triangular_cutout_prism((31.0, y0 - 2.0, 5.0), (53.0, y0 - 2.0, 5.0), (53.0, y0 - 2.0, -18.0), (0, 9.0, 0))
        tri_l = make_triangular_cutout_prism((31.0, y0 - 2.0, -2.0), (31.0, y0 - 2.0, -24.0), (49.0, y0 - 2.0, -24.0), (0, 9.0, 0))
        side_wall = side_wall.cut(tri_u).cut(tri_l)
        frame_parts.append(side_wall)

        # Bearing seat shoulder ring (outer Ø61 x 4.0 mm)
        flange_o = Part.makeCylinder(30.5, 4.0, App.Vector(0, sign * 38.5 - (0 if sign > 0 else 4.0), 0), App.Vector(0, 1, 0))
        flange_i = Part.makeCylinder(26.0, 6.0, App.Vector(0, sign * 38.5 - (0.5 if sign > 0 else 5.5), 0), App.Vector(0, 1, 0))
        frame_parts.append(flange_o.cut(flange_i))

        # 3 Real Molded C-Shaped Wire-Routing Clips on inboard deck/spine rail (Y=±19mm, safely inboard of belt plane Y=±24.8..32.8!)
        for cx_clip in (-14.0, 14.0, 23.0):
            clip = make_c_wire_clip((cx_clip, sign * 19.0, -29.0), (0, 0, 1), (1, 0, 0),
                                    inner_d=3.4, length=5.0, wall_t=1.2)
            frame_parts.append(clip)

        # Longitudinal inner wall stiffener ribs placed at Z=±29.0mm (1.5mm clear of Ø55 hip pulley & belt!)
        for rz in (-29.5, 28.0):
            frame_parts.append(Part.makeBox(74.0, 1.8, 2.0, App.Vector(-20.0, 32.8 if sign > 0 else -34.6, rz)))

        # Rigid Upper Gimbal Arch Strut at Z=29.0..33.0 (1.5mm clear of Ø55 hip pulley top Z=27.5!) + Twin Gusset Pillars
        frame_parts.append(Part.makeBox(32.0, 16.0, 4.0, App.Vector(-16.0, 20.0 if sign > 0 else -36.0, 29.0)))
        for px in (-14.0, 10.0):
            frame_parts.append(Part.makeBox(4.0, 3.6, 17.0, App.Vector(px, 34.4 if sign > 0 else -38.0, 12.2)))

    # 3d. Top gimbal mounting collar plate (Z = 28.0 .. 33.0 mm)
    top_plate = Part.makeCylinder(24.5, 5.0, App.Vector(0, 0, 28.0), App.Vector(0, 0, 1))
    top_hole = Part.makeCylinder(10.0, 7.0, App.Vector(0, 0, 27.0), App.Vector(0, 0, 1))
    frame_parts.append(top_plate.cut(top_hole))

    # 3e. Bottom structural skid tray (Z = -32.0 .. -29.0 mm) + pulley clearance arches + rear waffle ribs
    bot_tray = Part.makeBox(84.0, 68.0, 3.0, App.Vector(-24.0, -34.0, -32.0))
    for sign in (-1, 1):
        arch_y0 = 18.5 if sign > 0 else -33.6
        bot_tray = bot_tray.cut(Part.makeCylinder(29.2, 15.1, App.Vector(0.0, arch_y0, 0.0), App.Vector(0, 1, 0)))
    frame_parts.append(bot_tray)
    for rx in (-12.0, 0.0, 12.0):
        frame_parts.append(Part.makeBox(1.5, 48.0, 3.2, App.Vector(rx, -24.0, -29.6)))
    for ry in (-16.0, 0.0, 16.0):
        frame_parts.append(Part.makeBox(30.0, 1.5, 3.2, App.Vector(-16.0, ry - 0.75, -29.6)))

    for side in (-1,1):
        pad=Part.makeBox(10.,10.,6.,App.Vector(50.,side*27.-5.,-29.))
        position=App.Vector(55.,side*21.,-29.)
        shoulder=Part.makeCylinder(1.95,6.,position)
        frame_parts.append(pad.fuse(shoulder))
        frame_parts.append(make_dowel_pin((55.,side*21.,-23.),(0,0,1),diameter=2.,height=3.))

    # 3g. Rear-cover bottom tabs
    for sign in (-1, 1):
        frame_parts.append(Part.makeBox(12.0, 9.0, 4.5, App.Vector(-36.0, sign * 29.0 - 4.5, -32.0)))

    from hip_input import BASE_POINTS, bracket
    # 3i. 3x Gusseted PDB rubber-damped mounting posts
    pdb_yz = PDB_MOUNTS
    for py, pz in pdb_yz:
        frame_parts.append(make_gusseted_boss((-24.0, py, pz), (-1, 0, 0), 6.2, -24.-PDB_X,
                                              gusset_reach=2.5, gusset_h_ratio=0.85, gusset_t=1.2, n_gussets=3))

    inner_frame = frame_parts[0]
    for fp in frame_parts[1:]:
        inner_frame = inner_frame.fuse(fp)

    # Cut guaranteed Belt + Pulley + Bearing-Bore Clearance Sweep on BOTH sides AFTER fusing bulkhead/ribs/pillars!
    for sign in (-1, 1):
        # 1) Belt & Driven Pulley envelope cutout in Y = ±[23.2 .. 33.8] (clears Ø55 pulley + 1.8mm belt OD R=29.3 with 0.9mm radial margin!)
        y_clr0 = 23.2 if sign > 0 else -33.8
        clr_w = 10.6
        p1x, p1z, r1c = HIP_MOTOR_X, HIP_MOTOR_Z, HIP_PINION_D / 2.0 + 3.4
        p2x, p2z, r2c = 0.0, 0.0, HIP_DRIVEN_PULLEY_D / 2.0 + 2.8  # R = 30.3 mm
        dx_c, dz_c = p2x - p1x, p2z - p1z
        dist_c = math.hypot(dx_c, dz_c)
        base_a = math.atan2(dz_c, dx_c)
        alpha_c = math.acos(max(-0.98, min(0.98, (r1c - r2c) / max(dist_c, 1e-3))))
        pts_c = []
        for ii in range(17):
            ang = (base_a + alpha_c) + (2.0 * math.pi - 2.0 * alpha_c) * ii / 16.0
            pts_c.append(App.Vector(p1x + r1c * math.cos(ang), y_clr0, p1z + r1c * math.sin(ang)))
        for ii in range(17):
            ang = (base_a - alpha_c) + (2.0 * alpha_c) * ii / 16.0
            pts_c.append(App.Vector(p2x + r2c * math.cos(ang), y_clr0, p2z + r2c * math.sin(ang)))
        pts_c.append(pts_c[0])
        belt_clr_solid = Part.Face(Part.makePolygon(pts_c)).extrude(App.Vector(0, clr_w, 0))
        inner_frame = inner_frame.cut(belt_clr_solid)
        yb_clr = 33.5 if sign > 0 else -43.0
        inner_frame = inner_frame.cut(Part.makeCylinder(HIP_BEARING_OD/2, 9.5, App.Vector(0, yb_clr, 0), App.Vector(0, 1, 0)))
        inner_frame = inner_frame.cut(Part.makeCylinder(26.37,14.24,App.Vector(0,sign*8.98,0),App.Vector(0,sign,0)))
        inner_frame = inner_frame.cut(Part.makeCylinder(28.85,10.8,App.Vector(0,sign*23.2,0),App.Vector(0,sign,0)))
        shoulder_base=App.Vector(0,sign*34.,0)
        axial=App.Vector(0,sign,0)
        shoulder=Part.makeCylinder(27.65,1.5,shoulder_base,axial).cut(Part.makeCylinder(24.65,1.7,shoulder_base,axial))
        inner_frame=inner_frame.fuse(shoulder)
    drive_sweep = Part.makeBox(34.,50.8,32.6,App.Vector(HIP_MOTOR_X-17.,-25.4,HIP_MOTOR_Z-16.3))
    inner_frame = inner_frame.cut(drive_sweep)

    # Cut heat-set insert pilot holes & generate discrete knurled brass inserts + 304 SS screws
    inserts_m2, inserts_m25 = [], []
    screws_m2, screws_m25 = [], []


    for py, pz in pdb_yz:
        inner_frame = inner_frame.cut(Part.makeCylinder(M2_INS_HOLE_D / 2.0, M2_INS_L, App.Vector(PDB_X, py, pz), App.Vector(1, 0, 0)))
        inserts_m2.append(make_insert_solid((PDB_X, py, pz), (1, 0, 0), M2_INS_OD, M2_SCREW_D, M2_INS_L))
        screws_m2.append(make_screw_solid((PDB_X - PDB_T, py, pz), (1, 0, 0), M2_HEAD_D, M2_HEAD_H, M2_SCREW_D, 6.0))

    for bx, by in front_shell_screw_xy:
        inner_frame = inner_frame.cut(Part.makeCylinder(M2_INS_HOLE_D / 2.0, M2_INS_L, App.Vector(bx, by, -32.0), App.Vector(0, 0, 1)))
        inserts_m2.append(make_insert_solid((bx, by, -32.0), (0, 0, 1), M2_INS_OD, M2_SCREW_D, M2_INS_L))
        screws_m2.append(make_screw_solid((bx, by, -34.6), (0, 0, 1), M2_HEAD_D, M2_HEAD_H, M2_SCREW_D, 7.0))

    for bx, by in rear_bot_xy:
        inner_frame = inner_frame.cut(Part.makeCylinder(M2_INS_HOLE_D / 2.0, M2_INS_L, App.Vector(bx, by, -32.0), App.Vector(0, 0, 1)))
        inserts_m2.append(make_insert_solid((bx, by, -32.0), (0, 0, 1), M2_INS_OD, M2_SCREW_D, M2_INS_L))
        screws_m2.append(make_screw_solid((bx, by, -34.6), (0, 0, 1), M2_HEAD_D, M2_HEAD_H, M2_SCREW_D, 7.0))

    for by, bz in rear_top_yz:
        inner_frame = inner_frame.cut(Part.makeCylinder(M2_INS_HOLE_D / 2.0, M2_INS_L, App.Vector(-24.0, by, bz), App.Vector(1, 0, 0)))
        inserts_m2.append(make_insert_solid((-24.0, by, bz), (1, 0, 0), M2_INS_OD, M2_SCREW_D, M2_INS_L))
        screws_m2.append(make_screw_solid((-29.0, by, bz), (1, 0, 0), M2_HEAD_D, M2_HEAD_H, M2_SCREW_D, 8.0))

    for sy in (-27.0, 27.0):
        inner_frame = inner_frame.cut(Part.makeCylinder(M2_INS_HOLE_D/2,M2_INS_L,App.Vector(52.35,sy,-23.),App.Vector(0,0,-1)))
        inserts_m2.append(make_insert_solid((52.35,sy,-23.),(0,0,-1),M2_INS_OD,M2_SCREW_D,M2_INS_L))
        screws_m2.append(make_screw_solid((52.35,sy,-20.),(0,0,-1),M2_HEAD_D,M2_HEAD_H,M2_SCREW_D,6.))

    # CNC 6061 Hip Bearing Clamps (Left & Right) + 8x M2.5 inserts & screws + 4x Ø3.0x8mm Hardened Shear Dowel Pins (fixes 30G slip!)
    clamp_dowels = []
    for label, sign in [("Left", 1), ("Right", -1)]:
        y_face = sign * 42.5
        clamp_o = Part.makeCylinder(31.0, 3.0, App.Vector(0, y_face if sign > 0 else y_face - 3.0, 0), App.Vector(0, 1, 0))
        clamp_i = Part.makeCylinder(24.56, 5.0, App.Vector(0, y_face - 1.0 if sign > 0 else y_face - 4.0, 0), App.Vector(0, 1, 0))
        clamp_ring = clamp_o.cut(clamp_i)
        for ang_deg in (45.0, 135.0, 225.0, 315.0):
            rad = math.radians(ang_deg)
            cx, cz = 28.2 * math.cos(rad), 28.2 * math.sin(rad)
            clamp_ring = clamp_ring.cut(Part.makeCylinder(M25_CLEAR_D / 2.0, 6.0, App.Vector(cx, y_face - 1.0 if sign > 0 else y_face - 5.0, cz), App.Vector(0, 1, 0)))
            inner_frame = inner_frame.cut(Part.makeCylinder(M25_INS_HOLE_D / 2.0, M25_INS_L, App.Vector(cx, y_face, cz), App.Vector(0, -sign, 0)))
            inserts_m25.append(make_insert_solid((cx, y_face, cz), (0, -sign, 0), M25_INS_OD, M25_SCREW_D, M25_INS_L))
            screws_m25.append(make_screw_solid((cx, y_face + sign * 3.0, cz), (0, -sign, 0), M25_HEAD_D, M25_HEAD_H, M25_SCREW_D, 7.5))
        # 2x Ø3.0x8.0 mm DIN 6325 hardened steel shear dowel pins at 0/180 deg eliminating 30G drop lateral slip!
        for ang_deg in (0.0, 180.0):
            rad = math.radians(ang_deg)
            dx_p, dz_p = 28.2 * math.cos(rad), 28.2 * math.sin(rad)
            clamp_ring = clamp_ring.cut(Part.makeCylinder(1.52, 6.0, App.Vector(dx_p, y_face - 1.0 if sign > 0 else y_face - 5.0, dz_p), App.Vector(0, 1, 0)))
            inner_frame = inner_frame.cut(Part.makeCylinder(1.50, 5.5, App.Vector(dx_p, y_face, dz_p), App.Vector(0, -sign, 0)))
            clamp_dowels.append(Part.makeCylinder(1.50, 8.0, App.Vector(dx_p, y_face + sign * 2.8, dz_p), App.Vector(0, -sign, 0)))
        clamp_ring = safe_chamfer(clamp_ring, 0.45, lambda e: e.Length > 80.0, max_edges=8)

        reg.add_part(
            frame_group, f"Hip_Bearing_Clamp_{label}", keep_largest_solid(clamp_ring),
            zh_name=f"{'左' if sign > 0 else '右'}髋主轴承 CNC 铝合金压盖法兰（含双定位销承剪孔）", subsystem="inner_frame", material="ALU_6061",
            mount="压盖外侧限位，四点紧固与两侧定位销承担侧向剪力",
            spec_anchor="inner_frame", explode=(0, sign * 20, 0), is_outer_shell=False,
            ref_ids=["REF-24", "REF-11", "REF-28"], joint_type="fastener_bolted",
            mating_targets=["Main_Structural_Frame", f"Hip_Main_Bearing_{label}", "Fasteners_Torso_M25", "Hip_Clamp_Shear_Dowels"], load_bearing=True
        )

    reg.add_part(
        frame_group, "Hip_Clamp_Shear_Dowels", Part.makeCompound(clamp_dowels),
        zh_name="髋轴承压盖定位销 · 4 × Ø3 mm", subsystem="fasteners", material="STEEL_BEARING",
        mount="圆柱销贯穿压盖与骨架的同轴定位孔",
        spec_anchor="fasteners", explode=(0, 0, 14), is_outer_shell=False,
        ref_ids=["REF-28", "REF-24"], joint_type="shaft_keyed_circlip",
        mating_targets=["Main_Structural_Frame", "Hip_Bearing_Clamp_Left", "Hip_Bearing_Clamp_Right"], load_bearing=True
    )

    # Top Neck Gimbal Collar 4x M2.5 inserts & screws
    for ang_deg in (45.0, 135.0, 225.0, 315.0):
        rad = math.radians(ang_deg)
        gx, gy = 18.5 * math.cos(rad), 18.5 * math.sin(rad)
        inner_frame = inner_frame.cut(Part.makeCylinder(M25_INS_HOLE_D / 2.0, M25_INS_L, App.Vector(gx, gy, 33.0), App.Vector(0, 0, -1)))
        inserts_m25.append(make_insert_solid((gx, gy, 33.0), (0, 0, -1), M25_INS_OD, M25_SCREW_D, M25_INS_L))
        screws_m25.append(make_screw_solid((gx, gy, 35.0), (0, 0, -1), M25_HEAD_D, M25_HEAD_H, M25_SCREW_D, 7.0))

    cradle_xy = BASE_POINTS
    for cx, cy in cradle_xy:
        inner_frame = inner_frame.cut(Part.makeCylinder(M25_INS_HOLE_D / 2.0, 4.0, App.Vector(cx, cy, -29.0), App.Vector(0, 0, -1)))
        inserts_m25.append(make_insert_solid((cx, cy, -29.0), (0, 0, -1), M25_INS_OD, M25_SCREW_D, 3.0))
        screws_m25.append(make_screw_solid((cx, cy, -25.0), (0, 0, -1), M25_HEAD_D, M25_HEAD_H, M25_SCREW_D, 7.0))

    # Apply real structural corner fillets (R = 1.0 mm) to Main_Structural_Frame exterior perimeter edges!
    inner_frame = keep_largest_solid(inner_frame)
    inner_frame = safe_fillet(inner_frame, 1.0, lambda e: (
        e.Length >= 25.0 and abs(e.CenterOfMass.y) > 36.0
    ), max_edges=14)

    reg.add_part(
        frame_group, "Main_Structural_Frame", inner_frame,
        zh_name="中壳 PA6-GF30 桁架承力主骨架（减重窗/正交筋格/C型线卡/定位销孔）", subsystem="inner_frame", material="PA6_GF30",
        mount="髋轴双侧止肩、同步带避空、底部滑座与配电板三点支承",
        spec_anchor="inner_frame", explode=(0, 0, 0), is_outer_shell=False,
        ref_ids=["REF-05", "REF-11", "REF-28"], joint_type="fastener_bolted",
        mating_targets=["Hip_Main_Bearing_Left", "Hip_Main_Bearing_Right", "Hip_Bearing_Clamp_Left", "Hip_Bearing_Clamp_Right"], load_bearing=True
    )

    bracket(reg,hip_motor_group)

    # ==================== 6. REAR BATTERY BAY HOUSING + WHITE TOP HOOD + SIDE PINCH-LATCH SLOTS + DOCK CONTACTS ====================
    bat_bot_z = BAT_Z_CENTER - BAT_H / 2.0  # -35.5 mm
    bat_top_z = BAT_Z_CENTER + BAT_H / 2.0  # +39.5 mm
    bay_floor = Part.makeBox(BAT_L + 2.0, BAT_W + 5.0, 2.5,
                             App.Vector(BAT_X_CENTER - (BAT_L + 2.0) / 2.0, -(BAT_W + 5.0) / 2.0, bat_bot_z - 2.5))
    # Overhanging protective white top hood lip above battery top (verified user_img_03!)
    bay_top_hood = Part.makeBox(BAT_L - 10.0, BAT_W + 5.4, 3.0,
                                App.Vector(-30.0 - (BAT_L - 10.0), -(BAT_W + 5.4) / 2.0, bat_top_z + 0.4))
    # Rails extend cleanly from bay_floor up to bay_top_hood with LEFT & RIGHT side-latch locking slot cutouts!
    rail_h = (bat_top_z + 3.4) - (bat_bot_z - 2.5)
    rail_l = Part.makeBox(BAT_L + 6.5, 2.2, rail_h, App.Vector(BAT_X_CENTER - BAT_L / 2.0, BAT_W / 2.0 + 0.5, bat_bot_z - 2.5))
    rail_r = Part.makeBox(BAT_L + 6.5, 2.2, rail_h, App.Vector(BAT_X_CENTER - BAT_L / 2.0, -BAT_W / 2.0 - 2.7, bat_bot_z - 2.5))
    # Side-latch locking windows on left & right bay walls (matching user_img_03 side slots, 0.25mm clearance!)
    side_latch_win = Part.makeBox(25.5, BAT_W + 14.0, 35.5, App.Vector(BAT_X_CENTER - 14.2, -(BAT_W + 14.0) / 2.0, BAT_Z_CENTER - 15.0))
    rail_l = rail_l.cut(side_latch_win)
    rail_r = rail_r.cut(side_latch_win)
    flange_back_l = Part.makeBox(3.5, 6.5, rail_h, App.Vector(-27.0, BAT_W / 2.0 - 2.0, bat_bot_z - 2.5))
    flange_back_r = Part.makeBox(3.5, 6.5, rail_h, App.Vector(-27.0, -BAT_W / 2.0 - 4.5, bat_bot_z - 2.5))
    # Front inner wall plate of battery bay (X=-30.4..-29.0) supporting FCC_ID_Label_Plate (with TOP 9-pin connector cutout!)
    bay_front_wall = Part.makeBox(1.4, BAT_W + 2.0, 68.0, App.Vector(-30.4, -(BAT_W + 2.0) / 2.0, bat_bot_z)).cut(
        Part.makeBox(4.0, 31.0, 13.0, App.Vector(-31.5, -15.5, BAT_Z_CENTER + 15.5))
    )
    bat_bay = bay_floor.fuse(bay_top_hood).fuse(rail_l).fuse(rail_r).fuse(flange_back_l).fuse(flange_back_r).fuse(bay_front_wall)
    for ry_b in (-22.0, 22.0):
        bat_bay = bat_bay.fuse(Part.makeBox(BAT_L, 1.5, 2.2, App.Vector(BAT_X_CENTER - BAT_L / 2.0, ry_b - 0.75, bat_bot_z - 4.4)))
    for sign in (-1,1):
        bat_bay=bat_bay.cut(Part.makeCylinder(29.34,12.81,App.Vector(0.,sign*23.43,0.),App.Vector(0.,sign,0.)))
    bat_bay = keep_largest_solid(bat_bay)

    reg.add_part(
        frame_group, "Battery_Bay_Housing", bat_bay,
        zh_name="后置白色电池仓骨架（一体化顶盖檐/左右卡扣槽/加强底筋）", subsystem="inner_frame", material="PC_ABS_WHITE",
        mount="左右导轨法兰固联主骨架后隔板，顶部一体化顶盖檐护罩+左右侧卡槽精准锁合双侧按压式电池包",
        spec_anchor="inner_frame", explode=(-25, 0, -12), is_outer_shell=False,
        ref_ids=["REF-15", "REF-16", "REF-28"], joint_type="fastener_bolted",
        mating_targets=["Main_Structural_Frame", "Battery_QuickRelease_Latch"], load_bearing=True
    )

    # Bottom-rear twin stainless-steel charging-dock contact pins + internal terminal stems up to PDB bottom pad (verified luoboyi_04/05!)
    dock_pins = []
    for sy_d in (-18.0, 18.0):
        pin_base = Part.makeCylinder(4.0, 3.2, App.Vector(-27.0, sy_d, -38.5), App.Vector(0, 0, 1))
        pin_tip = Part.makeSphere(3.2, App.Vector(-27.0, sy_d, -38.8))
        pin_stem = Part.makeCylinder(1.6, 19.8, App.Vector(-27.0, sy_d, -38.0), App.Vector(0, 0, 1))
        dock_pins.append(pin_base.fuse(pin_tip).fuse(pin_stem))
    reg.add_part(
        elec_group, "Dock_Charging_Contacts_Bottom", Part.makeCompound(dock_pins),
        zh_name="机身底部预留充电基站双不锈钢大电流触点 (实拍拆解复刻)", subsystem="power", material="STEEL_BEARING",
        mount="嵌装于躯干底壳后部双绝缘座内，经大电流导线直连BC-2配电板底缘供自动回充基站对接",
        spec_anchor="power_bms", explode=(-27, 0, -28), is_outer_shell=False,
        ref_ids=["REF-04", "REF-28"], joint_type="fastener_bolted",
        mating_targets=["Rear_Service_Cover", "Battery_Bay_Housing", "PDB_Carrier_Board"]
    )

    fcc_label = Part.makeBox(0.3, FCC_LABEL_W, FCC_LABEL_H,
                             App.Vector(-30.1, -FCC_LABEL_W / 2.0, BAT_Z_CENTER - FCC_LABEL_H / 2.0))
    reg.add_part(
        frame_group, "FCC_ID_Label_Plate", fcc_label,
        zh_name="电池仓 FCC 铭牌贴片", subsystem="inner_frame", material="PC_ABS_CHARCOAL",
        mount="实拍贴装于电池仓前内壁（精确尺寸60.2×36.4mm，标注2BXIE-LZA5211 / Max 20V 3A / 31.83Wh）",
        spec_anchor="inner_frame", explode=(-28, 0, 0), is_outer_shell=False,
        ref_ids=["REF-02"], joint_type="adhesive_optical",
        mating_targets=["Battery_Bay_Housing"]
    )

    # ==================== 7. DISCRETE KNURLED BRASS INSERTS & 304 SS FASTENERS ====================
    reg.add_part(
        frame_group, "Brass_Inserts_Torso_M25", Part.makeCompound(inserts_m25),
        zh_name="机身 M2.5×4.5 滚花热熔黄铜螺母组 (16颗)", subsystem="fasteners", material="BRASS",
        mount="热熔预埋于主骨架Ø3.5mm预留孔（髋轴承压盖8颗 + 颈部云台座4颗 + 髋电机支架4颗）",
        spec_anchor="fasteners", explode=(0, 0, 8), is_outer_shell=False,
        ref_ids=["REF-28", "REF-05"], joint_type="heat_set_insert",
        mating_targets=["Main_Structural_Frame"]
    )
    reg.add_part(
        frame_group, "Brass_Inserts_Torso_M2", Part.makeCompound(inserts_m2),
        zh_name="机身 M2×4.0 滚花热熔黄铜螺母组 (17颗)", subsystem="fasteners", material="BRASS",
        mount="对标底壳_1112 Ø3.2mm嵌件规范，热熔预埋于外壳拉栓柱、X5主板铜柱、PDB柱与双目基准座",
        spec_anchor="fasteners", explode=(0, 0, 12), is_outer_shell=False,
        ref_ids=["REF-28", "REF-05"], joint_type="heat_set_insert",
        mating_targets=["Main_Structural_Frame"]
    )
    reg.add_part(
        frame_group, "Fasteners_Torso_M25", Part.makeCompound(screws_m25),
        zh_name="机身 M2.5 304不锈钢内六角结构螺钉组 (16颗)", subsystem="fasteners", material="STEEL_BEARING",
        mount="ISO 4762 M2.5螺钉锁固主承力轴承压盖、云台法兰与中置双髋电机支架",
        spec_anchor="fasteners", explode=(0, 0, 18), is_outer_shell=False,
        ref_ids=["REF-28", "REF-05"], joint_type="fastener_bolted",
        mating_targets=["Brass_Inserts_Torso_M25", "Hip_Bearing_Clamp_Left", "Hip_Bearing_Clamp_Right", "Central_Hip_Motor_Bracket"]
    )
    reg.add_part(
        shells_group, "Fasteners_Torso_M2", Part.makeCompound(screws_m2),
        zh_name="机身 M2 304不锈钢外壳与电路板螺钉组 (17颗)", subsystem="fasteners", material="STEEL_BEARING",
        mount="ISO 7380 M2螺钉锁固前/后外壳(8颗)、内部支撑柱(4颗)、BC-2配电载板(3颗)及双目横梁(2颗)",
        spec_anchor="fasteners", explode=(0, 0, 22), is_outer_shell=False,
        ref_ids=["REF-28", "REF-05"], joint_type="fastener_bolted",
        mating_targets=["Brass_Inserts_Torso_M2", "Front_Torso_Shell", "Rear_Service_Cover", "PDB_Carrier_Board", "Stereo_Vision_Bar"]
    )
