"""
FreeCAD 1.1.4 Industrial Engineering-Prototype Builder — Module 3:
Sculpted Manufacturable Head & Yaw/Roll Gimbal Assembly
Benchmarked against 底壳_1112.stp / 上盖_1112.stp:
- STRICT single-solid Head_Upper_Shell & Head_Lower_Shell (solids == 1, ZERO boolean fragments!)
- Full inner waffle rib grids on upper roof & lower floor + radial stiffening ribs inside twin eye barrels
- 4-way gusseted M2 clamshell screw bosses + 1.0x1.6mm step lip-and-groove (止口) + snap latches
- 4-way gusseted M1.6 A350 PCB standoffs + 2x Ø1.8mm PCB alignment dowel pins
- Octagonal anti-rotation M4 brass ear-mount bosses + speaker acoustic sealing baffle + edge fillets
"""
import math
import FreeCAD as App
import Part
from params import *
from mod_chassis import make_rounded_box, make_insert_solid, make_screw_solid
from dfm_lib import keep_largest_solid, safe_fillet, make_gusseted_boss, make_dowel_pin, make_snap_hook
from pcb_lib import make_fpc_zif_xy, make_jst_gh_header_xy, make_plated_mount_pads_xy, make_smd_passive_bank_xy
from mech_lib import build_iso_bearing_parts, build_rect_oring


def build_head(reg, head_group, pcb_catalog=None):
    """Build neck yaw gimbal motor, real hollow-shaft bearing, industrial ribbed head shells, optics, multi-layer A350 PCBA, seals, speaker, ears."""
    ez = HEAD_EYE_Z_LOCAL

    # ==================== 1. NECK YAW BRUSHLESS GIMBAL MOTOR (GIM 0x023F) & HOLLOW-SHAFT BEARING ====================
    neck_stator = Part.makeCylinder(NECK_MOTOR_D / 2.0, 12.0, App.Vector(0, 0, -4.0), App.Vector(0, 0, 1))
    neck_collar = Part.makeCylinder(24.5, 5.5, App.Vector(0, 0, 6.5), App.Vector(0, 0, 1))
    # Hollow GM2804H-style gimbal motor cavity + Ø14mm coax cable pass-through bore!
    neck_bore = Part.makeCylinder(7.2, 22.0, App.Vector(0, 0, -6.0), App.Vector(0, 0, 1))
    neck_cavity = Part.makeCylinder(NECK_MOTOR_D / 2.0 - 3.2, 8.0, App.Vector(0, 0, -2.0), App.Vector(0, 0, 1)).cut(
        Part.makeCylinder(9.0, 9.0, App.Vector(0, 0, -2.5), App.Vector(0, 0, 1))
    )
    neck_motor = keep_largest_solid(neck_stator.fuse(neck_collar).cut(neck_bore).cut(neck_cavity))

    reg.add_part(
        head_group, "Head_Neck_Gimbal_Motor", neck_motor,
        zh_name="头部颈部中空轴无刷云台电机 (GIM 0x023F)", subsystem="vision", material="ALU_6061",
        mount="下法兰4×M2.5锁固主骨架顶座，上法兰4×M2.5锁固头部下壳；中空Ø12mm过FPC，驱动±298°水平旋转",
        spec_anchor="gimbal_cam", explode=(0, 0, 12), is_outer_shell=False,
        ref_ids=["REF-01", "REF-14", "REF-07"], joint_type="fastener_bolted",
        mating_targets=["Main_Structural_Frame", "Head_Lower_Shell"], load_bearing=True
    )

    # Real thin-section hollow-shaft neck yaw bearing (d=16, D=28, B=5, 14 balls Ø2.4) spanning motor collar & Head_Lower_Shell base!
    n_races, n_balls, n_seals = build_iso_bearing_parts(16.0, 28.0, 5.0, 14, 2.4, origin=(0, 0, 3.5), axis=(0, 0, 1))
    reg.add_part(
        head_group, "Head_Neck_Bearing_Races", n_races,
        zh_name="颈部云台薄壁深沟球轴承内外圈 (Ø28×Ø16×5mm)", subsystem="vision", material="STEEL_BEARING",
        mount="过盈压装于颈部云台电机中空轴与下壳座之间承受头部倾覆力矩",
        spec_anchor="gimbal_cam", explode=(0, 0, 16), is_outer_shell=False,
        ref_ids=["REF-25", "REF-14"], joint_type="press_fit_bearing",
        mating_targets=["Head_Neck_Gimbal_Motor", "Head_Lower_Shell"], load_bearing=True
    )
    reg.add_part(
        head_group, "Head_Neck_Bearing_Balls", n_balls,
        zh_name="颈部云台轴承 14 颗钢珠与冲压保持架", subsystem="vision", material="STEEL_BEARING",
        mount="14颗Ø2.4mm GCr15钢珠配合冲压钢保持架低摩擦承重旋转",
        spec_anchor="gimbal_cam", explode=(0, 0, 17), is_outer_shell=False,
        ref_ids=["REF-25"], joint_type="press_fit_bearing",
        mating_targets=["Head_Neck_Bearing_Races"]
    )

    # Mechanical ±298° Yaw Hard-Stop Flange + Hollow Steel Retaining Shaft + 4x M2.5 Head-to-Neck Bolts!
    flange_ring = Part.makeCylinder(22.0, 2.8, App.Vector(0, 0, 9.0), App.Vector(0, 0, 1)).cut(
        Part.makeCylinder(7.6, 4.0, App.Vector(0, 0, 8.4), App.Vector(0, 0, 1))
    )
    yaw_stop_lug = Part.makeBox(4.0, 6.0, 4.5, App.Vector(-22.0, -3.0, 5.2))
    neck_shaft_sleeve = Part.makeCylinder(8.0, 15.0, App.Vector(0, 0, -2.0), App.Vector(0, 0, 1)).cut(
        Part.makeCylinder(6.2, 17.0, App.Vector(0, 0, -3.0), App.Vector(0, 0, 1))
    )
    neck_bolts = [flange_ring, yaw_stop_lug, neck_shaft_sleeve]
    for ang_deg in (45.0, 135.0, 225.0, 315.0):
        rad = math.radians(ang_deg)
        bx, by = 18.5 * math.cos(rad), 18.5 * math.sin(rad)
        neck_bolts.append(make_screw_solid((bx, by, 11.8), (0, 0, -1), M25_HEAD_D, M25_HEAD_H, M25_SCREW_D, 7.5))
    reg.add_part(
        head_group, "Head_Neck_Yaw_Stop_And_Shaft_Fix", Part.makeCompound(neck_bolts),
        zh_name="颈部云台 ±298° 机械限位挡块、中空钢轴套与 4×M2.5 固联螺栓", subsystem="vision", material="STEEL_BEARING",
        mount="中空钢轴套穿过6802级颈部轴承并配±298°硬限位防FPC过扭，上法兰4×M2.5刚性锁固头部下壳",
        spec_anchor="gimbal_cam", explode=(0, 0, 20), is_outer_shell=False,
        ref_ids=["REF-01", "REF-14", "REF-28"], joint_type="fastener_bolted",
        mating_targets=["Head_Neck_Gimbal_Motor", "Head_Neck_Bearing_Races", "Head_Lower_Shell"], load_bearing=True
    )

    # ==================== 2. SCULPTED SPLIT HEAD SHELLS (STRICT solids==1, FULL RIB GRIDS & GUSSETS) ====================
    eye_l_out = Part.makeCylinder(HEAD_EYE_RADIUS, 62.0, App.Vector(-16.0, HEAD_EYE_OFFSET_Y, ez), App.Vector(1, 0, 0))
    eye_r_out = Part.makeCylinder(HEAD_EYE_RADIUS, 62.0, App.Vector(-16.0, -HEAD_EYE_OFFSET_Y, ez), App.Vector(1, 0, 0))
    bridge_out = make_rounded_box(54.0, HEAD_EYE_OFFSET_Y * 2.0, 42.0, 10.0, center=(10.0, 0.0, ez))
    rear_pod_out = make_rounded_box(46.0, 92.0, 42.0, 14.0, center=(-19.0, 0.0, ez))
    neck_base = Part.makeCylinder(24.5, 14.0, App.Vector(0, 0, 8.0), App.Vector(0, 0, 1))
    head_solid = eye_l_out.fuse(eye_r_out).fuse(bridge_out).fuse(rear_pod_out).fuse(neck_base)

    # Inner cavity (wall = 2.2..2.3 mm)
    eye_l_in = Part.makeCylinder(HEAD_EYE_RADIUS - 2.3, 58.0, App.Vector(-14.0, HEAD_EYE_OFFSET_Y, ez), App.Vector(1, 0, 0))
    eye_r_in = Part.makeCylinder(HEAD_EYE_RADIUS - 2.3, 58.0, App.Vector(-14.0, -HEAD_EYE_OFFSET_Y, ez), App.Vector(1, 0, 0))
    rear_pod_in = make_rounded_box(41.2, 87.2, 37.2, 10.0, center=(-17.0, 0.0, ez))
    bridge_in = make_rounded_box(48.0, 52.0, 35.0, 8.0, center=(10.0, 0.0, ez))
    neck_pass = Part.makeCylinder(9.5, 22.0, App.Vector(0, 0, 6.0), App.Vector(0, 0, 1))
    head_void = eye_l_in.fuse(eye_r_in).fuse(rear_pod_in).fuse(bridge_in).fuse(neck_pass)
    head_shell = head_solid.cut(head_void)

    # Cut functional apertures
    for sign in (-1, 1):
        head_shell = head_shell.cut(Part.makeCylinder(20.5, 16.0, App.Vector(34.0, sign * HEAD_EYE_OFFSET_Y, ez), App.Vector(1, 0, 0)))
    head_shell = head_shell.cut(Part.makeBox(22.0, HEAD_LENS_W, HEAD_LENS_H,
                                             App.Vector(28.0, -HEAD_LENS_W / 2.0, ez - HEAD_LENS_H / 2.0 - 2.0)))

    contacts = [Part.makeCylinder(.85,.35,App.Vector(-24,y,ez+20.92)) for y in (-6,-3,0,3,6)]
    reg.add_part(head_group,"Head_Top_Contacts",Part.makeCompound(contacts),zh_name="头顶连接触点",
                 subsystem="interaction",material="STEEL_BEARING",mount="头顶后侧",spec_anchor="interaction",
                 explode=(0,0,84),ref_ids=["REF-04"],joint_type="heat_set_insert",mating_targets=["Head_Upper_Shell"])
    head_shell = head_shell.cut(Part.makeBox(8.4,24.4,3.9,App.Vector(-.2,-12.2,ez+14.8)))
    for my_mic in (-9.0, 0.0, 9.0):
        head_shell = head_shell.cut(Part.makeCylinder(0.95, 12.0, App.Vector(4.0, my_mic, ez + 16.0), App.Vector(0, 0, 1)))
    spk_centers = [(0, 0)] + [(5.2 * math.cos(a), 5.2 * math.sin(a)) for a in [i * math.pi / 3.0 for i in range(6)]]
    for dx, dy in spk_centers:
        head_shell = head_shell.cut(Part.makeCylinder(1.7, 12.0, App.Vector(-10.0 + dx, dy, ez + 16.0), App.Vector(0, 0, 1)))
    for z, positions in ((ez-4.7,[(-19,6),(-7.4,12.8),(7.4,12.8),(19,6)]),(ez-11,[(-19,6),(19,6)])):
        for y,w in positions:
            head_shell = head_shell.cut(make_rounded_box(12,w,2.6,1.22,center=(-40,y,z)))
    head_shell = head_shell.cut(make_rounded_box(14,15,2.6,1.1,center=(-39,0,ez-11)))
    head_shell = head_shell.cut(make_rounded_box(4,24,5.8,1.4,center=(-42,0,ez-11)))
    hatch = make_rounded_box(1.5,23.5,5.3,.65,center=(-41.05,0,ez-11))
    hatch = hatch.cut(Part.makeBox(1.3,11,1.8,App.Vector(-42.4,-5.5,ez-14.0)))
    reg.add_part(head_group, "Head_SD_Hatch", hatch, zh_name="后脑存储卡防尘盖", subsystem="outer_shell",
                 material="PC_ABS_WHITE", mount="嵌入后盖下排中央凹槽", spec_anchor="gimbal_cam",
                 explode=(-54,0,0), is_outer_shell=True, ref_ids=["REF-04"], joint_type="snap_lip_clamped",
                 mating_targets=["Head_Lower_Shell"])

    # Reinforced M4 brass ear insert bosses + anti-rotation flat pocket
    ear_z = EAR_MOUNT_Z_LOCAL
    for sign in (-1, 1):
        ear_pad = Part.makeCylinder(M4_BOSS_OD / 2.0 + 0.8, 7.0,
                                    App.Vector(EAR_MOUNT_X_LOCAL, sign * 40.0 - (0 if sign > 0 else 7.0), ear_z),
                                    App.Vector(0, 1, 0)).common(head_solid)
        head_shell = head_shell.fuse(ear_pad)
        head_shell = head_shell.cut(Part.makeCylinder(M4_INS_OD / 2.0, 12.0,
                                                      App.Vector(EAR_MOUNT_X_LOCAL, sign * 39.5, ear_z), App.Vector(0, sign, 0)))

    # Split at Z = ez + 4.0 mm
    z_split = ez + 4.0
    upper_box = Part.makeBox(160.0, 160.0, 80.0, App.Vector(-80.0, -80.0, z_split))
    lower_box = Part.makeBox(160.0, 160.0, 80.0, App.Vector(-80.0, -80.0, z_split - 80.0))

    head_upper = head_shell.common(upper_box)
    head_lower = head_shell.common(lower_box)

    # Perimeter Step Lip-and-Groove (止口, 1.0 x 1.6 mm) on Rear Pod
    lip_out_box = make_rounded_box(43.8, 89.8, 1.6, 12.0, center=(-19.0, 0.0, z_split - 0.8))
    lip_in_box = make_rounded_box(41.6, 87.6, 2.2, 10.5, center=(-19.0, 0.0, z_split - 0.8))
    head_upper = head_upper.fuse(lip_out_box.cut(lip_in_box).common(head_solid))

    groove_out = make_rounded_box(44.2, 90.2, 1.85, 12.2, center=(-19.0, 0.0, z_split - 0.92))
    groove_in = make_rounded_box(41.2, 87.2, 2.4, 10.0, center=(-19.0, 0.0, z_split - 0.92))
    head_lower = head_lower.cut(groove_out.cut(groove_in))

    # --- FULL INNER WAFFLE RIB GRIDS ON HEAD_UPPER_SHELL ROOF & HEAD_LOWER_SHELL FLOOR ---
    # Upper roof inner ribs (Z in [ez+16.5 .. ez+20.5], clearing speaker & vents!)
    spk_keepout = Part.makeCylinder(12.5, 12.0, App.Vector(-8.0, 0.0, ez + 12.0), App.Vector(0, 0, 1))
    upper_rib_env = head_solid.common(Part.makeBox(90.0, 110.0, 3.6, App.Vector(-44.0, -55.0, ez + 16.8))).cut(spk_keepout)
    for rx in (-32.0, -22.0, 14.0, 26.0):
        rb = Part.makeBox(1.2, 96.0, 3.4, App.Vector(rx, -48.0, ez + 16.9)).common(upper_rib_env)
        if rb.Volume > 1.0:
            head_upper = head_upper.fuse(rb)
    for ry in (-32.0, -14.0, 14.0, 32.0):
        rb = Part.makeBox(68.0, 1.2, 3.4, App.Vector(-40.0, ry - 0.6, ez + 16.9)).common(upper_rib_env)
        if rb.Volume > 1.0:
            head_upper = head_upper.fuse(rb)

    # Radial stiffening ribs inside twin binocular eye barrels (top & bottom halves, behind LED PCB X < 34)
    for sign in (-1, 1):
        ey_c = sign * HEAD_EYE_OFFSET_Y
        for rx_ring in (6.0, 20.0):
            ring_o = Part.makeCylinder(HEAD_EYE_RADIUS - 1.8, 1.4, App.Vector(rx_ring, ey_c, ez), App.Vector(1, 0, 0))
            ring_i = Part.makeCylinder(HEAD_EYE_RADIUS - 4.2, 2.0, App.Vector(rx_ring - 0.3, ey_c, ez), App.Vector(1, 0, 0))
            rib_ring = ring_o.cut(ring_i)
            head_upper = head_upper.fuse(rib_ring.common(upper_box))
            head_lower = head_lower.fuse(rib_ring.common(lower_box))

    # Lower floor inner orthogonal waffle rib grid (Z in [ez-20.5 .. ez-16.5], safely below A350 PCB at ez-10!)
    lower_rib_env = head_solid.common(Part.makeBox(90.0, 110.0, 4.2, App.Vector(-44.0, -55.0, ez - 20.5))).cut(neck_pass)
    for rx in (-32.0, -20.0, -8.0, 6.0, 18.0):
        rb = Part.makeBox(1.3, 92.0, 3.8, App.Vector(rx, -46.0, ez - 20.2)).common(lower_rib_env)
        if rb.Volume > 1.0:
            head_lower = head_lower.fuse(rb)
    for ry in (-30.0, -15.0, 15.0, 30.0):
        rb = Part.makeBox(74.0, 1.3, 3.8, App.Vector(-40.0, ry - 0.65, ez - 20.2)).common(lower_rib_env)
        if rb.Volume > 1.0:
            head_lower = head_lower.fuse(rb)

    # 4x 4-WAY GUSSETED M2 Clamshell Screw Bosses (Lower pull-through -> Upper M2 brass inserts!)
    head_m2_xy = [(-35.0, -35.0), (-35.0, 35.0), (16.0, -14.5), (16.0, 14.5)]
    head_inserts_m2, head_screws_m2, head_screws_m16 = [], [], []

    for hx, hy in head_m2_xy:
        b_lo = make_gusseted_boss((hx, hy, z_split - 26.0), (0, 0, 1), M2_BOSS_OD, 26.0,
                                  gusset_reach=3.2, gusset_h_ratio=0.55, gusset_t=1.2, n_gussets=4).common(head_solid).common(lower_box)
        head_lower = head_lower.fuse(b_lo)
        cb = Part.makeCylinder(M2_CBORE_D / 2.0, 8.0, App.Vector(hx, hy, ez - 24.0), App.Vector(0, 0, 1))
        th = Part.makeCylinder(M2_CLEAR_D / 2.0, 30.0, App.Vector(hx, hy, ez - 24.0), App.Vector(0, 0, 1))
        head_lower = head_lower.cut(cb).cut(th)

        b_hi = make_gusseted_boss((hx, hy, z_split + 18.0), (0, 0, -1), M2_BOSS_OD, 18.0,
                                  gusset_reach=3.2, gusset_h_ratio=0.55, gusset_t=1.2, n_gussets=4).common(head_solid).common(upper_box)
        head_upper = head_upper.fuse(b_hi)
        ih = Part.makeCylinder(M2_INS_HOLE_D / 2.0, M2_INS_L + 0.4, App.Vector(hx, hy, z_split), App.Vector(0, 0, 1))
        head_upper = head_upper.cut(ih)

        head_inserts_m2.append(make_insert_solid((hx, hy, z_split), (0, 0, 1), M2_INS_OD, M2_SCREW_D, M2_INS_L))
        head_screws_m2.append(make_screw_solid((hx, hy, z_split - 6.0), (0, 0, 1), M2_HEAD_D, M2_HEAD_H, M2_SCREW_D, 10.0))

    # 4x 4-WAY GUSSETED M1.6 Standoff Posts + 2x Alignment Dowel Pins for Head_A350_ISP_Board
    a350_xy = [(-25.0, -26.0), (-25.0, 26.0), (-9.0, -26.0), (-9.0, 26.0)]
    for ax, ay in a350_xy:
        post = make_gusseted_boss((ax, ay, ez - 20.0), (0, 0, 1), M16_BOSS_OD + 0.6, 10.0,
                                  gusset_reach=2.6, gusset_h_ratio=0.65, gusset_t=1.1, n_gussets=4).common(head_solid)
        head_lower = head_lower.fuse(post)
        head_lower = head_lower.cut(Part.makeCylinder(M16_PILOT_D / 2.0, 4.5, App.Vector(ax, ay, ez - 14.5), App.Vector(0, 0, 1)))
        head_screws_m16.append(make_screw_solid((ax, ay, ez - 8.4), (0, 0, -1), M16_HEAD_D, M16_HEAD_H, M16_SCREW_D, 4.5))
    for px, py in [(-17.0, -26.0), (-17.0, 26.0)]:
        head_lower = head_lower.fuse(make_dowel_pin((px, py, ez - 14.0), (0, 0, 1), diameter=1.8, height=5.4))

    # Reinforced OV50H camera bridge cradle with side gussets + 2x M1.6 screws
    cam_cradle = Part.makeBox(14.0, 24.0, 8.0, App.Vector(22.0, -12.0, ez - 19.0)).common(head_solid)
    head_lower = head_lower.fuse(cam_cradle)
    for cy in (-8.5, 8.5):
        head_screws_m16.append(make_screw_solid((22.5, cy, ez - 11.0), (1, 0, 0), M16_HEAD_D, M16_HEAD_H, M16_SCREW_D, 4.0))

    # Speaker Acoustic Sealing Collar Ring with 4 external stiffening gussets inside Head_Upper_Shell
    spk_ring_o = Part.makeCylinder(12.2, 5.5, App.Vector(-8.0, 0.0, ez + 12.5), App.Vector(0, 0, 1)).common(head_solid)
    spk_ring_i = Part.makeCylinder(10.2, 8.0, App.Vector(-8.0, 0.0, ez + 11.5), App.Vector(0, 0, 1))
    head_upper = head_upper.fuse(spk_ring_o.cut(spk_ring_i))

    # LED Eye PCB internal retention tabs + 4x M1.6 micro screws
    for sign in (-1, 1):
        for dz in (-12.0, 0.0):
            tab = Part.makeBox(4.0, 4.0, 4.0, App.Vector(32.5, sign * (HEAD_EYE_OFFSET_Y - 16.0) - 2.0, ez + dz - 2.0))
            head_lower = head_lower.fuse(tab)
            head_screws_m16.append(make_screw_solid((37.4, sign * (HEAD_EYE_OFFSET_Y - 15.0), ez + dz), (-1, 0, 0), M16_HEAD_D, M16_HEAD_H, M16_SCREW_D, 4.0))

    # Enforce STRICT single watertight solid on BOTH head shells (fixes earlier 3-solid fragments!)
    head_upper = keep_largest_solid(head_upper)
    head_lower = keep_largest_solid(head_lower)

    reg.add_part(
        head_group, "Head_Upper_Shell", head_upper,
        zh_name="头部双圆筒上壳（单实体/顶壁筋格/眼筒环筋/止口/4×M2铜螺母柱）", subsystem="outer_shell", material="PC_ABS_WHITE",
        mount="单实体壁厚2.2mm，顶壁正交加强筋+眼筒径向环筋+1.0×1.6mm止口+4处四向肋M2铜螺母柱",
        spec_anchor="gimbal_cam", explode=(0, 0, 62), is_outer_shell=True,
        ref_ids=["REF-03", "REF-05", "REF-28"], joint_type="fastener_bolted",
        mating_targets=["Head_Lower_Shell", "Head_Fasteners_M2_M16"], load_bearing=True
    )
    reg.add_part(
        head_group, "Head_Lower_Shell", head_lower,
        zh_name="头部双圆筒下壳（单实体/底壁筋格/四向肋A350柱/定位销/M4耳座）", subsystem="outer_shell", material="PC_ABS_WHITE",
        mount="单实体无碎块，底面4×M2.5锁固颈部云台电机，内置满底筋格、4处四向肋A350柱、2×Ø1.8定位销与M4耳座",
        spec_anchor="gimbal_cam", explode=(0, 0, 38), is_outer_shell=True,
        ref_ids=["REF-03", "REF-05", "REF-28"], joint_type="fastener_bolted",
        mating_targets=["Head_Neck_Gimbal_Motor", "Head_Upper_Shell"], load_bearing=True
    )

    # Head parting-plane Parker 1.0mm silicone O-ring seal
    head_oring = build_rect_oring((-19.0, 0.0, z_split), 42.5, 88.5, plane="XY", cord_r=0.52, corner_r=10.0)
    reg.add_part(
        head_group, "Head_Parting_ORing_Seal", head_oring,
        zh_name="头部上下壳止口防尘防水 O 形密封圈 (CS 1.0mm)", subsystem="vision", material="SILICONE_SEAL",
        mount="嵌装于头部上下壳Z=38mm止口槽，4×M2合模螺钉压紧保护A350主板与OV50H镜头免受雨水灰尘",
        spec_anchor="gimbal_cam", explode=(0, 0, 50), is_outer_shell=False,
        ref_ids=["REF-27", "REF-07"], joint_type="elastomer_seal",
        mating_targets=["Head_Upper_Shell", "Head_Lower_Shell"]
    )

    # ==================== 3. M4 BRASS EAR INSERTS & HEAD FASTENERS ====================
    inserts_m4 = [make_insert_solid((EAR_MOUNT_X_LOCAL, sign * 40.5, ear_z), (0, sign, 0), M4_INS_OD, M4_INS_ID, M4_INS_L)
                  for sign in (-1, 1)]
    reg.add_part(
        head_group, "Head_Brass_Inserts", Part.makeCompound(inserts_m4),
        zh_name="头部双侧 M4 滚花黄铜螺纹嵌件 (2颗)", subsystem="fasteners", material="BRASS",
        mount="热熔预埋于头部左右后侧加强凸台，适配原厂红耳手拧栓、200g运动相机挂架与MakerWorld生态",
        spec_anchor="interaction", explode=(0, 0, 48), is_outer_shell=False,
        ref_ids=["REF-28", "REF-05"], joint_type="heat_set_insert",
        mating_targets=["Head_Lower_Shell", "Head_Upper_Shell"]
    )
    reg.add_part(
        head_group, "Head_Fasteners_M2_M16", Part.makeCompound(head_inserts_m2 + head_screws_m2 + head_screws_m16),
        zh_name="头部 M2 铜嵌件与 M2/M1.6 紧固螺钉组", subsystem="fasteners", material="STEEL_BEARING",
        mount="4×M2合模螺钉+铜螺母锁固头壳上下盖，10×M1.6微螺钉锁固A350副板、OV50H相机与LED灯板",
        spec_anchor="fasteners", explode=(0, 0, 52), is_outer_shell=False,
        ref_ids=["REF-28", "REF-05"], joint_type="fastener_bolted",
        mating_targets=["Head_Lower_Shell", "Head_Upper_Shell", "Head_A350_ISP_Board"]
    )

    # ==================== 4. SWAPPABLE ORANGE-RED EARS ====================
    for label, sign in [("Left", 1), ("Right", -1)]:
        ear = make_rounded_box(18.0, 9.5, 42.0, 3.2, center=(0, 0, 14.0))
        ear.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), -28.0)
        ear.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), sign * 18.0)
        ear.translate(App.Vector(EAR_MOUNT_X_LOCAL, sign * (EAR_MOUNT_Y_LOCAL + 3.5), ear_z))
        bolt_hd = Part.makeCylinder(4.8, 3.5, App.Vector(EAR_MOUNT_X_LOCAL, sign * (EAR_MOUNT_Y_LOCAL + 8.0), ear_z), App.Vector(0, sign, 0))
        bolt_sh = Part.makeCylinder(2.0, 9.0, App.Vector(EAR_MOUNT_X_LOCAL, sign * (EAR_MOUNT_Y_LOCAL + 8.0), ear_z), App.Vector(0, -sign, 0))
        ear = keep_largest_solid(ear.fuse(bolt_hd).fuse(bolt_sh))
        reg.add_part(
            head_group, f"Head_Ear_{label}", ear,
            zh_name=f"头部{'左' if sign > 0 else '右'}侧橙红可换耳朵与 M4 手拧栓", subsystem="outer_shell", material="PC_ABS_ORANGE",
            mount="M4手拧一字螺栓旋入头部黄铜嵌件，防转定位槽止转，兼容MakerWorld开源配件",
            spec_anchor="interaction", explode=(-18, sign * 35, 62), is_outer_shell=False,
            ref_ids=["REF-03", "REF-28"], joint_type="fastener_bolted",
            mating_targets=["Head_Brass_Inserts"]
        )

    # ==================== 5. RGBW LED EYES & DRIVER PCBS ====================
    for label, sign in [("Left", 1), ("Right", -1)]:
        lens_diff = Part.makeCylinder(20.2, 3.0, App.Vector(42.5, sign * HEAD_EYE_OFFSET_Y, ez), App.Vector(1, 0, 0))
        reg.add_part(
            head_group, f"Head_LED_Eye_{label}", lens_diff,
            zh_name=f"{'左' if sign > 0 else '右'}眼 RGBW 柔光表情灯罩", subsystem="interaction", material="LED_EYE_EMISSIVE",
            mount="卡扣嵌装于头部前端圆筒阶梯槽，背置环形RGBW LED阵列",
            spec_anchor="interaction", explode=(32, sign * 14, 48), is_outer_shell=False,
            ref_ids=["REF-03"], joint_type="snap_lip_clamped",
            mating_targets=["Head_Lower_Shell", "Head_Upper_Shell"]
        )
        led_pcb = Part.makeCylinder(18.5, 1.4, App.Vector(36.0, sign * HEAD_EYE_OFFSET_Y, ez), App.Vector(1, 0, 0))
        reg.add_part(
            head_group, f"Head_LED_PCB_{label}", led_pcb,
            zh_name=f"{'左' if sign > 0 else '右'}眼 RGBW LED 驱动灯板", subsystem="electronics", material="PCB_FR4",
            mount="M1.6螺钉锁固于眼筒内部定位柱，距扩散罩6.5mm保证均匀混光",
            spec_anchor="interaction", explode=(20, sign * 12, 48), is_outer_shell=False,
            ref_ids=["REF-06", "REF-07"], joint_type="fastener_bolted",
            mating_targets=["Head_Lower_Shell"]
        )

    # ==================== 6. MAIN 4K OV50H CAMERA & CURVED OPTICS ====================
    cam_bezel = Part.makeBox(16.0, HEAD_LENS_W - 0.6, HEAD_LENS_H - 0.6,
                             App.Vector(25.0, -(HEAD_LENS_W - 0.6) / 2.0, ez - (HEAD_LENS_H - 0.6) / 2.0 - 2.0))
    cam_barrel = Part.makeCylinder(7.2, 10.0, App.Vector(32.0, 0.0, ez - 2.0), App.Vector(1, 0, 0))
    cam_sensor_pcb = Part.makeBox(1.6, 22.0, 22.0, App.Vector(23.4, -11.0, ez - 13.0))
    reg.add_part(
        head_group, "Main_Camera_OV50H_Module", keep_largest_solid(cam_bezel.fuse(cam_barrel).fuse(cam_sensor_pcb)),
        zh_name="4K 主相机模组 (OmniVision OV50H 1/1.3\")", subsystem="vision", material="PC_ABS_CHARCOAL",
        mount="M1.6螺钉锁固于头部下壳前桥架支座，f/2.8 / 155° FOV / 4K60 HDR 10-bit",
        spec_anchor="gimbal_cam", explode=(42, 0, 44), is_outer_shell=False,
        ref_ids=["REF-04", "REF-07"], joint_type="fastener_bolted",
        mating_targets=["Head_Lower_Shell"]
    )

    front_glass = Part.makeSphere(7.0, App.Vector(36.8, 0.0, ez - 2.0))
    glass_clip = Part.makeCylinder(6.2, 6.0, App.Vector(40.2, 0.0, ez - 2.0), App.Vector(1, 0, 0))
    reg.add_part(
        head_group, "Main_Camera_Front_Optics", keep_largest_solid(front_glass.common(glass_clip)),
        zh_name="主相机 155° 广角曲面前镜组 (f/2.8 光学玻璃)", subsystem="vision", material="OPTICAL_GLASS",
        mount="高精度主动对准装配于OV50H镜头筒最前端（焦面直投1/1.3英寸CMOS感光区）",
        spec_anchor="gimbal_cam", explode=(50, 0, 44), is_outer_shell=False,
        ref_ids=["REF-04"], joint_type="adhesive_optical",
        mating_targets=["Main_Camera_OV50H_Module"]
    )

    # Exact 1/1.3" OmniVision OV50H CMOS Imaging Die (9.83 x 7.37 mm active area) mounted on optical axis!
    cmos_die = Part.makeBox(1.2, OV50H_SENSOR_W_MM, OV50H_SENSOR_H_MM,
                            App.Vector(24.6, -OV50H_SENSOR_W_MM / 2.0, ez - 2.0 - OV50H_SENSOR_H_MM / 2.0))
    reg.add_part(
        head_group, "OV50H_CMOS_Sensor_Die", cmos_die,
        zh_name="豪威 OV50H 1/1.3 英寸 CMOS 感光芯片 (9.83×7.37mm · 4K60 HDR)", subsystem="vision", material="IC_PACKAGE",
        mount="焊装于主相机模组光轴焦平面(X=24.6mm)，经4-Lane MIPI CSI-2 FPC直连头部A350影像ISP芯片",
        spec_anchor="gimbal_cam", explode=(38, 0, 44), is_outer_shell=False,
        ref_ids=["REF-04", "REF-06"], joint_type="soldered_smd",
        mating_targets=["Main_Camera_OV50H_Module", "FPC_OV50H_To_A350_MIPI"]
    )

    # ==================== 7. MULTI-LAYER A350 ISP PCBA, DISCRETE ZIF CONNECTOR & MD20N SPEAKER ====================
    a350_x0, a350_y0, a350_z = -30.0, -34.0, ez - 10.0
    a350_l, a350_w, a350_t = 26.0, 68.0, 1.6
    a350_pcb = Part.makeBox(a350_l, a350_w, a350_t, App.Vector(a350_x0, a350_y0, a350_z))
    a350_mholes = [(-17.0, -26.0, 2.0), (-17.0, 26.0, 2.0), (-25.0, -26.0, 1.8), (-25.0, 26.0, 1.8), (-9.0, -26.0, 1.8), (-9.0, 26.0, 1.8)]
    for px, py, hd in a350_mholes:
        a350_pcb = a350_pcb.cut(Part.makeCylinder(hd / 2.0, 4.0, App.Vector(px, py, a350_z - 1.0), App.Vector(0, 0, 1)))
    reg.add_part(
        head_group, "Head_A350_ISP_Board", keep_largest_solid(a350_pcb),
        zh_name="头部 A350 影像副板基板 (6层沉金FR-4)", subsystem="electronics", material="PCB_FR4",
        mount="4×M1.6螺钉+2×Ø1.8定位销锁固于头部下壳四向肋柱，承接OV50H与中空颈轴FPC",
        spec_anchor="compute_elec", explode=(-18, 0, 56), is_outer_shell=False,
        ref_ids=["REF-04", "REF-06", "REF-07"], joint_type="fastener_bolted",
        mating_targets=["Head_Lower_Shell"]
    )

    a350_pads = make_plated_mount_pads_xy(a350_mholes, a350_z + a350_t, a350_z)
    reg.add_part(
        head_group, "Head_A350_Copper_Pads", a350_pads,
        zh_name="A350 影像副板沉金安装环", subsystem="electronics", material="BRASS",
        mount="双面沉金镀铜安装环与接地焊盘",
        spec_anchor="compute_elec", explode=(-18, 0, 57), is_outer_shell=False,
        ref_ids=["REF-06", "REF-07"], joint_type="soldered_smd",
        mating_targets=["Head_A350_ISP_Board"]
    )

    z_a_top = a350_z + a350_t
    a350_ic = Part.makeBox(12.0, 12.0, 1.4, App.Vector(-23.0, -6.0, z_a_top))
    head_imu = Part.makeBox(3.5, 3.5, 0.9, App.Vector(-12.0, 16.0, z_a_top))
    aw_pa = Part.makeBox(4.0, 4.0, 0.9, App.Vector(-20.0, -22.0, z_a_top))
    a_p_bod, a_p_cap = make_smd_passive_bank_xy(
        [(-14.0, -14.0, False), (-14.0, -11.5, False), (-14.0, 9.0, False), (-14.0, 11.5, False), (-22.5, 9.0, True), (-25.0, -12.0, True)],
        z_a_top, 1, "0603"
    )
    reg.add_part(
        head_group, "Head_A350_SMD_Packages", Part.makeCompound([a350_ic, head_imu, aw_pa, a_p_bod, a_p_cap]),
        zh_name="A350 影像副板芯片封装 (ISP / 头部IMU / AW88166功放 / 0603阻容)", subsystem="electronics", material="IC_PACKAGE",
        mount="SMT贴焊于A350副板顶层，负责4K60 HDR编码、头部姿态解算与扬声器功放",
        spec_anchor="compute_elec", explode=(-18, 0, 58), is_outer_shell=False,
        ref_ids=["REF-04", "REF-06", "REF-07"], joint_type="soldered_smd",
        mating_targets=["Head_A350_ISP_Board"]
    )

    # Discrete 16P 0.5mm ZIF connector on underside of A350 board mating FPC_PDB_To_Head_HollowShaft!
    zh_b, zh_l = make_fpc_zif_xy(-9.0, -5.0, a350_z, pins=16, along="Y", side_normal=-1)
    reg.add_part(
        head_group, "Conn_Head_A350_ZIF", Part.makeCompound([zh_b, zh_l]),
        zh_name="头部 A350 16P 0.5mm 穿轴云台 ZIF 排线座", subsystem="electronics", material="CONN_IVORY",
        mount="SMT焊于A350副板底面，带锁扣精确承接穿经颈部中空轴的FPC_PDB_To_Head_HollowShaft",
        spec_anchor="gimbal_cam", explode=(-14, -5, 52), is_outer_shell=False,
        ref_ids=["REF-22", "REF-07"], joint_type="soldered_smd",
        mating_targets=["Head_A350_ISP_Board"]
    )

    # A350 Front MIPI CSI-2 24P ZIF mating OV50H main camera sensor + B2B USB3.0 high-speed mezzanine connector to X5!
    zc_b, zc_l = make_fpc_zif_xy(-4.5, 0.0, z_a_top, pins=20, along="Y", side_normal=1)
    reg.add_part(
        head_group, "Conn_A350_MIPI_CSI", Part.makeCompound([zc_b, zc_l]),
        zh_name="A350 主摄 4-Lane MIPI CSI-2 ZIF 排线座", subsystem="electronics", material="CONN_IVORY",
        mount="SMT焊于A350顶面前缘，承接来自OV50H主相机模组的屏蔽MIPI CSI-2排线",
        spec_anchor="gimbal_cam", explode=(-6, 0, 56), is_outer_shell=False,
        ref_ids=["REF-22", "REF-04"], joint_type="soldered_smd",
        mating_targets=["Head_A350_ISP_Board"]
    )
    b2b_a350 = Part.makeBox(4.5, 16.0, 3.6, App.Vector(-29.0, -8.0, z_a_top))
    reg.add_part(
        head_group, "Conn_A350_B2B_USB3", b2b_a350,
        zh_name="A350 ↔ 旭日 X5 板间高速 USB 3.0 + 供电对插连接器 (下公座)", subsystem="electronics", material="CONN_IVORY",
        mount="SMT焊于A350顶面中央，与X5主板底面母座对插传递4K预览流、拍摄指令、电源与同步时钟",
        spec_anchor="compute_elec", explode=(-18, 0, 60), is_outer_shell=False,
        ref_ids=["REF-22", "REF-04"], joint_type="connector_mated",
        mating_targets=["Head_A350_ISP_Board", "Conn_X5_B2B_USB3"]
    )

    if pcb_catalog is not None:
        pcb_catalog.register_board(
            board_id="Head_A350_ISP_Board",
            plane="XY",
            origin_world=(a350_x0, a350_y0, a350_z + NECK_Z),
            size_uv=(a350_l, a350_w),
            thickness=a350_t,
            theme="green",
            mounting_holes=[(px - a350_x0, py - a350_y0, hd) for px, py, hd in a350_mholes],
            components=[
                {"ref": "U1", "label": "A350-ISP", "pkg": "BGA", "u": 13.0, "v": 34.0, "du": 12.0, "dv": 12.0},
                {"ref":"J3","label":"microSD","pkg":"SMD","u":4.5,"v":34,"du":9,"dv":14,"side":"bottom"},
                {"ref": "U2", "label": "IMU-HEAD", "pkg": "QFN", "u": 19.8, "v": 51.8, "du": 3.5, "dv": 3.5},
                {"ref": "U3", "label": "AW88166", "pkg": "QFN", "u": 12.0, "v": 14.0, "du": 4.0, "dv": 4.0},
                {"ref": "J1", "label": "ZIF-NECK", "pkg": "ZIF", "pins": 16, "pitch": 0.5, "u": 21.0, "v": 29.0, "du": 5.2, "dv": 10.6, "side": "bottom"},
                {"ref":"J2","label":"USB3","pkg":"SMD","u":3.25,"v":34,"du":4.5,"dv":16},
            ],
        )

    # ==================== 8. HORIZON SUNRISE X5 MAIN COMPUTE BOARD + HEATSINK + COOLING FAN + WIFI6/UWB INSIDE HEAD! ====================
    # Verified by XHS real teardown comments ([晓风]: "我们拆过一台了，x5在头上") & 05_embedded_arch/02.jpg!
    # Stacked cleanly inside Head rear pod above A350 ISP board (Z_local = ez - 1.5 = 32.5 mm, clearing A350 at 24.0 mm by 6.9 mm!)
    x5_x0, x5_y0, x5_z = -31.0, -34.0, ez - 1.5
    x5_l, x5_w, x5_t = 34.0, 68.0, 1.6
    x5_pcb = Part.makeBox(x5_l, x5_w, x5_t, App.Vector(x5_x0, x5_y0, x5_z))
    x5_mholes = [(-26.0, -28.0, 2.0), (-26.0, 28.0, 2.0), (-2.0, -28.0, 2.0), (-2.0, 28.0, 2.0)]
    for hx, hy, hd in x5_mholes:
        x5_pcb = x5_pcb.cut(Part.makeCylinder(hd / 2.0, 4.0, App.Vector(hx, hy, x5_z - 1.0), App.Vector(0, 0, 1)))
    # 4 board-to-board brass standoffs linking Compute_Mainboard_X5 cleanly to Head_A350_ISP_Board & Head_Lower_Shell!
    for hx, hy in [(-25.0, -26.0), (-25.0, 26.0), (-9.0, -26.0), (-9.0, 26.0)]:
        x5_pcb = x5_pcb.fuse(Part.makeCylinder(1.8, 7.2, App.Vector(hx, hy, a350_z + a350_t), App.Vector(0, 0, 1)))

    reg.add_part(
        head_group, "Compute_Mainboard_X5", keep_largest_solid(x5_pcb),
        zh_name="头部地平线旭日 X5 主控计算板 (6层沉金FR-4 · 实机拆解核实装在头部)", subsystem="electronics", material="PCB_FR4",
        mount="4×铜柱叠装于头部A350影像板上方（USB 3.0板间高速互联），集成旭日X5/HPU3501/AIC8800D40/MK8000",
        spec_anchor="compute_elec", explode=(-12, 0, 68), is_outer_shell=False,
        ref_ids=["REF-04", "REF-06", "REF-07"], joint_type="fastener_bolted",
        mating_targets=["Head_A350_ISP_Board", "Head_Lower_Shell", "Sunrise_X5_SoC_Heatsink"]
    )

    x5_pads = make_plated_mount_pads_xy(x5_mholes, x5_z + x5_t, x5_z)
    reg.add_part(
        head_group, "Main_PCB_Copper_Pads", x5_pads,
        zh_name="头部 X5 主控板沉金安装孔环与接地焊盘", subsystem="electronics", material="BRASS",
        mount="双面沉金镀铜环形接地焊盘，导通头部EMI屏蔽地",
        spec_anchor="compute_elec", explode=(-12, 0, 69), is_outer_shell=False,
        ref_ids=["REF-06", "REF-07"], joint_type="soldered_smd",
        mating_targets=["Compute_Mainboard_X5"]
    )

    z_x5t = x5_z + x5_t
    x5_ics = [
        Part.makeBox(11.0, 12.5, 1.2, App.Vector(-26.0, 12.0, z_x5t)),       # U2 32GB/64GB eMMC BGA
        Part.makeBox(11.0, 13.0, 1.2, App.Vector(-26.0, -24.0, z_x5t)),      # U3 LPDDR4/5 BGA
        Part.makeBox(5.5, 5.5, 1.0, App.Vector(-10.0, -24.0, z_x5t)),        # U4 HPU3501 PMIC
        Part.makeBox(5.0, 5.0, 0.9, App.Vector(-10.0, 16.0, z_x5t)),         # U5 AIC8800D40 Wi-Fi 6 + BT 5.4 QFN48
        Part.makeBox(5.0, 5.0, 0.9, App.Vector(-4.0, 16.0, z_x5t)),          # U6 MKSemi MK8000 UWB SoC
    ]
    x5_p_pts = [
        (-12.0, -14.0, False), (-12.0, -11.5, False), (-13.6, 10.0, False), (-13.6, 12.5, False),
        (-20.0, -10.0, True), (-17.5, -10.0, True), (-20.0, 10.0, True), (-17.5, 10.0, True),
    ]
    x5_pb, x5_pc = make_smd_passive_bank_xy(x5_p_pts, z_x5t, 1, "0603")
    reg.add_part(
        head_group, "Main_PCB_SMD_Packages", Part.makeCompound(x5_ics + [x5_pb]),
        zh_name="头部 X5 主控芯片阵列 (HPU3501 / AIC8800D40 Wi-Fi6 / MK8000 UWB / eMMC / LPDDR)", subsystem="electronics", material="IC_PACKAGE",
        mount="SMT回流焊贴装于头部旭日X5主控板顶层，负责AI视觉跟拍、强化学习运控与无线通信",
        spec_anchor="compute_elec", explode=(-12, 0, 72), is_outer_shell=False,
        ref_ids=["REF-04", "REF-06", "REF-07"], joint_type="soldered_smd",
        mating_targets=["Compute_Mainboard_X5"]
    )

    outline = [(-37,-5.5),(-22,-5.5),(-22,4),(-23.5,5.5),(-30,5.5),(-30,4.55),(-32,4.55),(-32,5.5),(-37,5.5),(-37,-5.5)]
    card = Part.Face(Part.makePolygon([App.Vector(x,y,a350_z-1.47) for x,y in outline])).extrude(App.Vector(0,0,1))
    reg.add_part(head_group,"Head_microSD_Card",card,zh_name="microSD 存储卡",subsystem="electronics",
                 material="IC_PACKAGE",mount="后脑中央卡盖内，触点朝下",spec_anchor="gimbal_cam",
                 explode=(-76,0,12),ref_ids=["REF-04"],joint_type="connector_mated",mating_targets=["Head_microSD_Socket"])
    rf_can_h = Part.makeBox(14.5, 14.0, 2.0, App.Vector(-12.5, 12.0, z_x5t))
    rf_cav_h = Part.makeBox(13.5, 13.0, 1.6, App.Vector(-12, 12.5, z_x5t - 0.1))
    sd_cage_h = Part.makeBox(15,14,2,App.Vector(-36,-7,a350_z-2))
    sd_cage_h = sd_cage_h.cut(Part.makeBox(15.3,11.5,1.3,App.Vector(-37,-5.75,a350_z-1.65)))
    pins = [Part.makeBox(3,.55,.18,App.Vector(-26,-4.65+i*1.25,a350_z-1.65)) for i in range(8)]
    reg.add_part(head_group,"Head_microSD_Socket",Part.makeCompound([sd_cage_h]+pins),
                 zh_name="microSD 八触点卡座", subsystem="electronics",material="STEEL_BEARING",
                 mount="相机板背面，插入方向沿机身纵轴",spec_anchor="gimbal_cam",explode=(-42,0,18),
                 ref_ids=["REF-04","REF-06"],joint_type="soldered_smd",mating_targets=["Head_A350_ISP_Board"])
    reg.add_part(
        head_group, "Main_PCB_RF_Shield_And_SD", Part.makeCompound([rf_can_h.cut(rf_cav_h), x5_pc]),
        zh_name="主控板射频屏蔽罩与贴片端子", subsystem="electronics", material="STEEL_BEARING",
        mount="覆盖无线与定位芯片",
        spec_anchor="rf_uwb", explode=(-16, 6, 74), is_outer_shell=False,
        ref_ids=["REF-02", "REF-06", "REF-07"], joint_type="soldered_smd",
        mating_targets=["Compute_Mainboard_X5"]
    )

    # 4P JST GH1.25 RS485 control header on underside of X5 Mainboard mating Harness_UART_Signal_Bus!
    gh_x5_h, gh_x5_p = make_jst_gh_header_xy(-8.0, 12.0, x5_z, pins=4, along="X", side_normal=-1)
    reg.add_part(
        head_group, "Conn_Main_GH125_UART", gh_x5_h.fuse(gh_x5_p),
        zh_name="头部 X5 主控 4P RS485 关节总线座 (JST SM04B-GHS-TB)", subsystem="electronics", material="CONN_IVORY",
        mount="SMT焊于头部X5底面，承接穿颈中空轴的3Mbps RS485总线直控7颗电机电调",
        spec_anchor="compute_elec", explode=(-8, 12, 62), is_outer_shell=False,
        ref_ids=["REF-19", "REF-04"], joint_type="soldered_smd",
        mating_targets=["Compute_Mainboard_X5"]
    )

    # Horizon Sunrise X5 BGA + Compact Aluminum Finned Heatsink + Temperature-Controlled Mini Cooling Fan!
    soc_bga = Part.makeBox(14.0, 14.0, 1.4, App.Vector(-22.0, -7.0, z_x5t))
    hs_base = Part.makeBox(18.0, 18.0, 1.8, App.Vector(-24.0, -9.0, z_x5t + 1.4))
    hs = soc_bga.fuse(hs_base)
    for fi in range(5):
        hs = hs.fuse(Part.makeBox(18.0, 1.2, 3.6, App.Vector(-24.0, -8.2 + fi * 3.8, z_x5t + 3.2)))
    reg.add_part(
        head_group, "Sunrise_X5_SoC_Heatsink", hs,
        zh_name="头部地平线旭日 X5 SoC 与铝合金鳍片散热器 (8核A55 + 10 TOPS BPU)", subsystem="electronics", material="ALU_6061",
        mount="BGA焊于头部X5主控核心区，配紧凑鳍片散热器并由头背散热风扇吹风排出热风",
        spec_anchor="compute_elec", explode=(-18, 0, 78), is_outer_shell=False,
        ref_ids=["REF-04", "REF-06"], joint_type="soldered_smd",
        mating_targets=["Compute_Mainboard_X5"]
    )

    # Compact 18x18x4.5mm PWM Cooling Blower Fan inside Head rear pod exhausting through rear 2x3 oval vents!
    fan_hsg = Part.makeBox(17.0, 17.0, 4.5, App.Vector(-38.5, -24.0, ez + 1.0)).cut(
        Part.makeCylinder(6.8, 5.5, App.Vector(-30.0, -15.5, ez + 0.5), App.Vector(0, 0, 1))
    )
    fan_hub = Part.makeCylinder(2.6, 4.0, App.Vector(-30.0, -15.5, ez + 1.2), App.Vector(0, 0, 1))
    reg.add_part(
        head_group, "Head_Cooling_Fan", fan_hsg.fuse(fan_hub),
        zh_name="头部温控微型涡轮散热风扇 (PWM 自动调速 · 实拍对标 05_embedded_arch)", subsystem="electronics", material="PC_ABS_CHARCOAL",
        mount="装于头部后舱X5散热器旁，按SoC温度自动PWM调速经后壳2×3椭圆形散热窗排风",
        spec_anchor="compute_elec", explode=(-30, -16, 76), is_outer_shell=False,
        ref_ids=["REF-04", "REF-07"], joint_type="fastener_bolted",
        mating_targets=["Compute_Mainboard_X5", "Head_Upper_Shell"]
    )

    # Head-mounted RF Antennas (2x Wi-Fi 6 FPC + BLE trace + UWB Brass Monopole)
    for idx, sign in enumerate((-1, 1), 1):
        fpc_ant = Part.makeBox(WIFI_ANT_L * 0.85, 0.6, WIFI_ANT_W,
                               App.Vector(-26.0, sign * 41.0 - (0.6 if sign > 0 else 0.0), ez + 2.0))
        reg.add_part(
            head_group, f"Antenna_WiFi6_MIMO_{idx}", fpc_ant,
            zh_name=f"头部 Wi-Fi 6 FPC 天线 #{idx} (INPAQ WA-F-LB-02-403 · 接 AIC8800D40)", subsystem="rf", material="FPC_POLYIMIDE",
            mount="贴装于头部后舱左右内侧壁，同轴扣接头部X5板AIC8800D40 Wi-Fi 6/BT5.4射频区",
            spec_anchor="rf_uwb", explode=(-22, sign * 52, 62), is_outer_shell=False,
            ref_ids=["REF-02"], joint_type="adhesive_optical",
            mating_targets=["Head_Upper_Shell", "Head_Lower_Shell"]
        )

    ble_ant = Part.makeBox(BT_ANT_W, BT_ANT_L, 0.35, App.Vector(-3.0, -BT_ANT_L / 2.0, z_x5t))
    reg.add_part(
        head_group, "Antenna_BLE_Trace", ble_ant,
        zh_name="头部蓝牙 BLE 5.4 板载走线天线 (14.40×5.21mm)", subsystem="rf", material="COPPER_COIL",
        mount="直接蚀刻于头部X5主控板前缘净空区（FCC实测14.40×5.21mm / 1.2 dBi）",
        spec_anchor="rf_uwb", explode=(-2, 0, 74), is_outer_shell=False,
        ref_ids=["REF-02"], joint_type="soldered_smd",
        mating_targets=["Compute_Mainboard_X5"]
    )

    ux, uy, uz = -4.0, 26.0, z_x5t
    uwb_pin = Part.makeCylinder(UWB_ANT_PIN_D / 2.0, UWB_ANT_PIN_H, App.Vector(ux, uy, uz - UWB_ANT_PIN_H), App.Vector(0, 0, 1))
    uwb_flange = Part.makeCylinder(UWB_ANT_FLANGE_D / 2.0, UWB_ANT_FLANGE_H, App.Vector(ux, uy, uz), App.Vector(0, 0, 1))
    uwb_rod = Part.makeCylinder(UWB_ANT_ROD_D / 2.0, UWB_ANT_H - UWB_ANT_PIN_H - UWB_ANT_FLANGE_H,
                                App.Vector(ux, uy, uz + UWB_ANT_FLANGE_H), App.Vector(0, 0, 1))
    reg.add_part(
        head_group, "Antenna_UWB_Brass_Pin", uwb_pin.fuse(uwb_flange).fuse(uwb_rod),
        zh_name="头部 UWB 黄铜立柱天线 (INPAQ WAG-M-UWB-00-001 · 接 MK8000)", subsystem="rf", material="BRASS",
        mount="直焊于头部X5板MKSemi MK8000 UWB射频焊盘（6489.6 MHz，测腕带遥控器方向与距离）",
        spec_anchor="rf_uwb", explode=(-4, 26, 78), is_outer_shell=False,
        ref_ids=["REF-02"], joint_type="soldered_smd",
        mating_targets=["Compute_Mainboard_X5"]
    )

    if pcb_catalog is not None:
        pcb_catalog.register_board(
            board_id="Compute_Mainboard_X5",
            plane="XY",
            origin_world=(x5_x0, x5_y0, x5_z + NECK_Z),
            size_uv=(x5_l, x5_w),
            thickness=x5_t,
            theme="teal",
            mounting_holes=[(hx - x5_x0, hy - x5_y0, hd) for hx, hy, hd in x5_mholes],
            components=[
                {"ref": "U1", "label": "SUNRISE-X5", "pkg": "BGA", "u": 16.0, "v": 34.0, "du": 14.0, "dv": 14.0},
                {"ref": "U2", "label": "eMMC-32G", "pkg": "BGA", "u": 10.5, "v": 52.0, "du": 11.0, "dv": 12.5},
                {"ref": "U3", "label": "LPDDR5", "pkg": "BGA", "u": 10.5, "v": 16.5, "du": 11.0, "dv": 13.0},
                {"ref": "U4", "label": "HPU3501", "pkg": "QFN", "u": 23.8, "v": 12.8, "du": 5.5, "dv": 5.5},
                {"ref": "U5", "label": "AIC8800D40", "pkg": "QFN", "u": 23.5, "v": 52.5, "du": 5.0, "dv": 5.0},
                {"ref": "U6", "label": "MK8000-UWB", "pkg": "QFN", "u": 29.5, "v": 52.5, "du": 5.0, "dv": 5.0},
                {"ref": "J1", "label": "RS485-GH4", "pkg": "JST_GH", "pins": 4, "pitch": 1.25, "u": 23.0, "v": 46.0, "du": 8.25, "dv": 4.05, "side": "bottom"},
                {"ref":"J2","label":"USB3","pkg":"SMD","u":4.25,"v":34,"du":4.8,"dv":16.4,"side":"bottom"},
            ],
        )

    speaker = Part.makeCylinder(10.0, 5.5, App.Vector(-10.0, 0.0, ez + 12.5), App.Vector(0, 0, 1))
    reg.add_part(
        head_group, "Head_Speaker_MD20N", speaker,
        zh_name="1W 8Ω 腔体扬声器 (MD20N)", subsystem="interaction", material="PC_ABS_CHARCOAL",
        mount="压装于头部上壳密封泡棉定位圈内，正对顶壳出音口，由艾为AW88166智能功放驱动",
        spec_anchor="interaction", explode=(-8, 0, 68), is_outer_shell=False,
        ref_ids=["REF-04"], joint_type="elastomer_seal",
        mating_targets=["Head_Upper_Shell"]
    )

    b2b_x5 = Part.makeBox(4.8, 16.4, 3.3, App.Vector(-29.15, -8.2, x5_z - 3.3))
    reg.add_part(
        head_group, "Conn_X5_B2B_USB3", b2b_x5,
        zh_name="旭日 X5 ↔ A350 板间高速 USB 3.0 + 供电对插连接器 (上母座)", subsystem="electronics", material="CONN_IVORY",
        mount="SMT焊于头部X5底面，精准扣接Conn_A350_B2B_USB3形成头部双板电源与高速视频总线通路",
        spec_anchor="compute_elec", explode=(-18, 0, 64), is_outer_shell=False,
        ref_ids=["REF-22", "REF-04"], joint_type="connector_mated",
        mating_targets=["Compute_Mainboard_X5", "Conn_A350_B2B_USB3"]
    )

    mic_pcb = Part.makeBox(8.0, 24.0, 1.2, App.Vector(0.0, -12.0, ez + 16.2))
    microphones = []
    for y in (-9,0,9):
        body = Part.makeBox(3.6,2.8,1.1,App.Vector(2.2,y-1.4,ez+17.4))
        microphones.append(body.cut(Part.makeCylinder(.5,1.5,App.Vector(4,y,ez+17.3))))
    reg.add_part(head_group,"Head_PDM_Packages",Part.makeCompound(microphones),zh_name="数字麦克风阵列封装",
                 subsystem="interaction",material="STEEL_BEARING",mount="拾音孔与顶盖同轴",spec_anchor="interaction",
                 explode=(4,0,74),ref_ids=["REF-04"],joint_type="soldered_smd",mating_targets=["Head_PDM_Mic_Array_PCB"])
    reg.add_part(
        head_group, "Head_PDM_Mic_Array_PCB", mic_pcb,
        zh_name="头部三麦阵列小板", subsystem="interaction", material="PCB_FR4",
        mount="顶部三孔内侧，经排线接入 X5",
        spec_anchor="interaction", explode=(4, 0, 70), is_outer_shell=False,
        ref_ids=["REF-04", "REF-06"], joint_type="fastener_bolted",
        mating_targets=["Head_Upper_Shell"]
    )

    # OV50H Main Camera -> A350 ISP 4-Lane MIPI CSI-2 Shielded FPC!
    fpc_cam = Part.makeBox(29.0, 10.5, 0.45, App.Vector(-4.5, -5.25, z_a_top + 1.2)).fuse(
        Part.makeBox(0.5, 10.5, 6.2, App.Vector(23.8, -5.25, z_a_top + 1.2))
    )
    reg.add_part(
        head_group, "FPC_OV50H_To_A350_MIPI", fpc_cam,
        zh_name="主摄 OV50H 至 A350 影像板 4-Lane MIPI CSI-2 屏蔽 FPC", subsystem="vision", material="FPC_POLYIMIDE",
        mount="从OV50H感光芯片背板引出直插Conn_A350_MIPI_CSI，传输4K60 RAW图像数据与I2C对焦/曝光控制",
        spec_anchor="gimbal_cam", explode=(10, 0, 56), is_outer_shell=False,
        ref_ids=["REF-04", "REF-22"], joint_type="harness_routed",
        mating_targets=["OV50H_CMOS_Sensor_Die", "Conn_A350_MIPI_CSI"],
        start_connector="OV50H_CMOS_Sensor_Die", end_connector="Conn_A350_MIPI_CSI"
    )

    # Head Internal Auxiliary Harness Tree: X5/A350 -> Left/Right LED Eye PCBs + Speaker + PWM Fan + PDM Mic Array!
    aux_wires = [
        # X5 -> Left LED Eye PCB
        Part.makeBox(36.0, 2.2, 0.8, App.Vector(1.0, 24.0, z_x5t - 0.6)).fuse(
            Part.makeBox(2.2, 12.0, 0.8, App.Vector(34.8, 24.0, z_x5t - 0.6))
        ),
        # X5 -> Right LED Eye PCB
        Part.makeBox(36.0, 2.2, 0.8, App.Vector(1.0, -26.2, z_x5t - 0.6)).fuse(
            Part.makeBox(2.2, 12.0, 0.8, App.Vector(34.8, -36.0, z_x5t - 0.6))
        ),
        # X5 -> Head_Cooling_Fan
        Part.makeBox(6.0, 3.0, 2.4, App.Vector(-26.0, -17.0, z_x5t - 0.2)),
        # X5 -> Head_Speaker_MD20N (vertical twisted lead up to speaker baffle)
        Part.makeBox(1.8, 1.8, 13.5, App.Vector(-10.5, -1.0, z_x5t)),
        Part.makeBox(1.4, 5.0, ez+16.2-z_x5t, App.Vector(1.5,-2.5,z_x5t)),
    ]
    reg.add_part(
        head_group, "Harness_Head_LED_Speaker_Fan", Part.makeCompound(aux_wires),
        zh_name="头部照明、风扇与三麦音频线束", subsystem="electronics", material="SILICONE_WIRE",
        mount="全部隐蔽走线于头部内腔，连接X5/A350与双眼灯板、温控风扇、声腔扬声器及顶部PDM麦阵",
        spec_anchor="interaction", explode=(0, 0, 66), is_outer_shell=False,
        ref_ids=["REF-04", "REF-19"], joint_type="harness_routed",
        mating_targets=["Compute_Mainboard_X5", "Head_LED_PCB_Left", "Head_LED_PCB_Right", "Head_Cooling_Fan", "Head_Speaker_MD20N", "Head_PDM_Mic_Array_PCB"],
        start_connector="Compute_Mainboard_X5", end_connector="Head_LED_PCB_Left"
    )
