"""
FreeCAD 1.1.4 Engineering-Prototype Parametric Builder — Module 4:
Manufacturable 7-DOF Reverse-Joint Wheel-Leg Drivetrain
Exact URDF joint frames from Mondo-Robotics/Open-Beni beni.urdf:
- L1/R1 Hip Joint at (0, ±48.0, 0) in Base_Body frame
- L2/R2 Knee Joint at (-70.0, ±24.0, 0) in Thigh_L1/R1 frame
- LW/RW Wheel Joint at (0, ±8.0, -75.0) in Shin_L2/R2 frame

Upgrades for Engineering Prototype DFM/DFA:
- Thigh split into PA6-GF30 Load-Bearing Structural Core (with ribs, hip bolt circle, knee clevis)
  + PC/ABS Side Service Cover (with 0.9x1.5 mm step lip & 4x M2 counterbored screws + brass inserts)
- CNC 6061-T6 Shin Link with I-beam weight-relief pockets & stiffener ribs
- Discrete M2.5 hip/knee bolts, M2 service-cover inserts/screws, M1.6 ESC board screws
"""
import math
import FreeCAD as App
import Part
from params import *
from dfm_lib import keep_largest_solid, safe_fillet, safe_chamfer, make_gusseted_boss
from mod_chassis import make_rounded_box, make_insert_solid, make_screw_solid
from mech_lib import build_iso_bearing_parts, build_stepped_hub_shaft, build_hub_motor_stator_and_magnets, build_cable_grommet
from pcb_lib import make_jst_gh_header_yz, make_smd_passive_bank_xy


from hip_input import hip_inputs as build_hip_drive_in_base
from hip_output import output
from shop import Assembly

def assemble_layers(a,s,w,catalog,stages):
    if "skin" in stages:
        from leg_shell import dress_leg
        dress_leg(a,s)
    if "hub" in stages:
        from wheel_hub import add_hub
        add_hub(s)
    if "wheel" in stages:
        from wheel_set import wheels
        wheels(s,w)
    if "power" in stages:
        from leg_power import populate
        populate(a,s,catalog)


def build_leg_side(reg, thigh_group, shin_group, wheel_group, label, sign, pcb_catalog=None):
    """Build one complete high-fidelity leg side (Thigh L1/R1 -> Shin L2/R2 -> Hub Motor -> Wheels LW/RW)."""
    cn = "左" if sign > 0 else "右"

    a=Assembly(reg,thigh_group,label,sign)
    output(a)

    # 4. Manufacturable PA6-GF30 Load-Bearing Thigh Core + Removable PC/ABS Side Service Cover!
    # Main structural core spans Y = sign * [5.0 .. 21.5] mm; Knee U-clevis embraces Shin at Y_thigh = sign * 24.0!
    th_hip_boss = Part.makeCylinder(22.0, 16.5, App.Vector(0, 5.0 if sign > 0 else -21.5, 0), App.Vector(0, 1, 0))
    # True double-ear U-clevis fork at rear knee (X=-70, Y_thigh = sign * 24.0):
    # Inner ear [13.5 .. 19.6], Outer ear [28.4 .. 33.5], bridged at front (X in [-60..-54]) so Shin rotates freely with 0.00 mm3 overlap!
    ear_in = Part.makeCylinder(14.5, 6.1, App.Vector(THIGH_L_X, 13.5 if sign > 0 else -19.6, 0), App.Vector(0, 1, 0))
    ear_out = Part.makeCylinder(14.5, 5.1, App.Vector(THIGH_L_X, 28.4 if sign > 0 else -33.5, 0), App.Vector(0, 1, 0))
    clevis_bridge = make_rounded_box(16.0, 20.0, 22.0, 3.0, center=(THIGH_L_X + 16.0, sign * 23.5, 0.0))
    th_arm = make_rounded_box(66.0, 14.6, 32.0, 7.0, center=(-32.0, sign * 12.3, 0.0))
    thigh_core = th_hip_boss.fuse(th_arm).fuse(clevis_bridge).fuse(ear_in).fuse(ear_out)

    # Cut clean Shin knuckle clearance pocket between clevis ears (Y_thigh in [19.6 .. 28.4], R = 12.0 mm + full swing arc)
    shin_slot_cyl = Part.makeCylinder(12.2, 8.8, App.Vector(THIGH_L_X, 19.6 if sign > 0 else -28.4, 0), App.Vector(0, 1, 0))
    shin_slot_down = Part.makeBox(34.0, 8.8, 32.0, App.Vector(THIGH_L_X - 15.0, 19.6 if sign > 0 else -28.4, -30.0))
    # Cut clean underside rocker-lug swing relief notch (Z in [-28..-7.2], Y_thigh in [7.5..20.5]) so CNC shin offset rocker clears ear_in with 0.0 mm3 overlap!
    rocker_relief = Part.makeBox(30.0, 13.0, 20.8, App.Vector(THIGH_L_X - 12.0, 7.5 if sign > 0 else -20.5, -28.0))
    thigh_core = thigh_core.cut(shin_slot_cyl).cut(shin_slot_down).cut(rocker_relief)

    # Recessed suspension & ESC cavity opening toward outer face (+sign Y) so service cover encloses it cleanly!
    ch_cut = Part.makeBox(42.0, 11.5, 20.0,
                          App.Vector(-54.0, 8.5 if sign > 0 else -20.0, -10.0))
    thigh_core = thigh_core.cut(ch_cut)

    # Internal K-truss + transverse stiffener ribs inside thigh core backing wall (Z = -10..+10, thickness 1.5 mm)
    rib_y0 = 6.5 if sign > 0 else -8.9
    for rx in (-20.0, -32.0, -44.0):
        rib = Part.makeBox(1.5, 2.4, 19.2, App.Vector(rx, rib_y0, -9.6))
        thigh_core = thigh_core.fuse(rib)
    # K-truss diagonal stiffening braces on backing wall (left & right chevron)
    for cx_d, ang_d in [(-26.0, 38.0), (-26.0, -38.0), (-38.0, 38.0), (-38.0, -38.0)]:
        diag = Part.makeBox(13.0, 2.2, 1.4, App.Vector(cx_d - 6.5, rib_y0, -0.7))
        diag.rotate(App.Vector(cx_d, rib_y0, 0.0), App.Vector(0, 1, 0), ang_d)
        diag = diag.common(Part.makeBox(40.0, 4.0, 19.2, App.Vector(-52.0, rib_y0 - 0.5, -9.6)))
        if diag.Volume > 1.0:
            thigh_core = thigh_core.fuse(diag)

    # Radial stiffening gussets reinforcing the rear knee U-clevis bridge transition
    for gz in (-8.0, 8.0):
        cgus = Part.makeBox(14.0, 18.0, 1.8, App.Vector(THIGH_L_X + 6.0, 14.0 if sign > 0 else -32.0, gz - 0.9))
        cgus = cgus.cut(shin_slot_cyl).cut(shin_slot_down)
        if cgus.Volume > 1.0:
            thigh_core = thigh_core.fuse(cgus)

    # Rear knee clevis bore Ø8.0 mm through BOTH inner & outer clevis ears
    knee_bore = Part.makeCylinder(4.0, 26.0, App.Vector(THIGH_L_X, 11.0 if sign > 0 else -37.0, 0), App.Vector(0, 1, 0))
    thigh_core = thigh_core.cut(knee_bore)

    # 4x 4-WAY GUSSETED M2 brass heat-set insert bosses around thigh outer face perimeter (for Side Service Cover!)
    cover_m2_xz = [(-18.0, 11.5), (-18.0, -11.5), (-50.0, 11.5), (-50.0, -11.5)]
    leg_fasteners = []
    for cx, cz in cover_m2_xz:
        gb = make_gusseted_boss((cx, sign * 19.6, cz), (0, -sign, 0), M2_BOSS_OD, 5.2,
                                gusset_reach=2.6, gusset_h_ratio=0.70, gusset_t=1.1, n_gussets=4)
        gb = gb.common(Part.makeBox(68.0, 15.0, 32.0, App.Vector(-66.0, 5.0 if sign > 0 else -20.0, -16.0)))
        thigh_core = thigh_core.fuse(gb)
        ih = Part.makeCylinder(M2_INS_HOLE_D / 2.0, M2_INS_L,
                               App.Vector(cx, sign * 19.6, cz), App.Vector(0, -sign, 0))
        thigh_core = thigh_core.cut(ih)
        leg_fasteners.append(make_insert_solid((cx, sign * 19.6, cz), (0, -sign, 0), M2_INS_OD, M2_SCREW_D, M2_INS_L))
        leg_fasteners.append(make_screw_solid((cx, sign * 22.6, cz), (0, -sign, 0), M2_HEAD_D, M2_HEAD_H, M2_SCREW_D, 7.0))



    # 2x M1.6 ESC mounting standoff bosses integrated into Thigh_Outer_Shell backing wall (Y=8.0..13.8) + screws!
    for ex in (-41.0, -25.0):
        esc_boss = Part.makeCylinder(M16_BOSS_OD / 2.0, 5.8, App.Vector(ex, 8.0 if sign > 0 else -13.8, -5.0), App.Vector(0, 1, 0))
        esc_boss = esc_boss.cut(Part.makeCylinder(M16_PILOT_D / 2.0, 5.0, App.Vector(ex, 9.2 if sign > 0 else -14.2, -5.0), App.Vector(0, 1, 0)))
        thigh_core = thigh_core.fuse(esc_boss)
        leg_fasteners.append(make_screw_solid((ex, sign * 15.8, -5.0), (0, -sign, 0), M16_HEAD_D, M16_HEAD_H, M16_SCREW_D, 4.0))

    thigh_core = keep_largest_solid(thigh_core)
    thigh_core = safe_fillet(thigh_core, 0.8, lambda e: (
        e.Length >= 15.0 and abs(e.CenterOfMass.z) > 10.0
    ), max_edges=18)

    reg.add_part(
        thigh_group, f"Thigh_Outer_Shell_{label}", thigh_core,
        zh_name=f"{cn}大腿 PA6-GF30 K型桁架主承力壳（四向肋铜柱/双耳膝叉/圆角）", subsystem="outer_shell", material="PA6_GF30",
        mount="单实体K型内加强筋+4处四向肋M2铜螺母柱+双耳加强膝叉，前端4×M2.5锁固髋大带轮",
        spec_anchor="locomotion", explode=(-10, sign * 42, 0), is_outer_shell=True,
        ref_ids=["REF-10", "REF-11", "REF-28"], joint_type="fastener_bolted",
        mating_targets=[f"Hip_Driven_Pulley_{label}", f"Thigh_Service_Cover_{label}", f"Knee_Bearing_Races_{label}"], load_bearing=True
    )

    # 4b. Removable PC/ABS Side Service Cover (with step lip 止口, internal cross-waffle ribs & 4x M2 counterbores!)
    cov_plate = make_rounded_box(42.0, 3.0, 29.0, 5.5, center=(-33.5, sign * 21.3, 0.0))
    cov_lip_o = make_rounded_box(40.6, 1.4, 19.2, 2.5, center=(-33.0, sign * 19.1, 0.0))
    cov_lip_i = make_rounded_box(38.2, 2.0, 16.8, 2.0, center=(-33.0, sign * 19.1, 0.0))
    thigh_cover = cov_plate.fuse(cov_lip_o.cut(cov_lip_i))
    # Internal cross-hatched waffle ribs on cover inner face (Y in [18.4..19.9], safely clearing Leg_FOC_ESC_Board at 17.3!)
    cov_rib_y = 18.4 if sign > 0 else -19.9
    for rx in (-44.0, -36.0, -28.0, -20.0):
        thigh_cover = thigh_cover.fuse(Part.makeBox(1.1, 1.5, 16.0, App.Vector(rx, cov_rib_y, -8.0)))
    for rz in (-4.5, 4.5):
        thigh_cover = thigh_cover.fuse(Part.makeBox(36.0, 1.5, 1.1, App.Vector(-50.0, cov_rib_y, rz - 0.55)))
    # Subtract exact Thigh_Core solid so overlap is guaranteed 0.000 mm3!
    thigh_cover = thigh_cover.cut(thigh_core)
    for cx, cz in cover_m2_xz:
        cb = Part.makeCylinder(M2_CBORE_D / 2.0, 2.2, App.Vector(cx, sign * 23.0, cz), App.Vector(0, -sign, 0))
        th = Part.makeCylinder(M2_CLEAR_D / 2.0, 6.0, App.Vector(cx, sign * 23.4, cz), App.Vector(0, -sign, 0))
        thigh_cover = thigh_cover.cut(cb).cut(th)
    thigh_cover = keep_largest_solid(thigh_cover)

    reg.add_part(
        thigh_group, f"Thigh_Service_Cover_{label}", thigh_cover,
        zh_name=f"{cn}大腿外侧检修护盖（单实体/十字筋格/止口/4×M2沉头孔）", subsystem="outer_shell", material="PC_ABS_WHITE",
        mount="单实体十字内加强筋格+0.9×1.5mm阶梯止口+4×M2沉头螺钉锁入大腿主壳铜螺母",
        spec_anchor="locomotion", explode=(-10, sign * 58, 0), is_outer_shell=True,
        ref_ids=["REF-05", "REF-11", "REF-28"], joint_type="fastener_bolted",
        mating_targets=[f"Thigh_Outer_Shell_{label}", f"Leg_Fasteners_{label}"]
    )

    reg.add_part(
        thigh_group, f"Leg_Fasteners_{label}", Part.makeCompound(leg_fasteners),
        zh_name=f"{cn}腿紧固螺钉与热熔铜螺母组 (M2.5/M2/M1.6)", subsystem="fasteners", material="STEEL_BEARING",
        mount="锁固髋大带轮(4×M2.5)、大腿检修盖(4×M2+铜螺母)与3路FOC电调板(2×M1.6)",
        spec_anchor="fasteners", explode=(-10, sign * 64, 0), is_outer_shell=False,
        ref_ids=["REF-28", "REF-05"], joint_type="fastener_bolted",
        mating_targets=[f"Thigh_Outer_Shell_{label}", f"Thigh_Service_Cover_{label}", f"Leg_FOC_ESC_Board_{label}"]
    )

    from suspension import linkage
    linkage(a,Assembly(reg,shin_group,label,sign))
    c_l2,s_l2=math.cos(L2_STAND_RAD),math.sin(L2_STAND_RAD)

    lid = Part.makeBox(112,24,48,App.Vector(-87,sign*26-12,-24))
    lid = lid.makeFillet(8,lid.Edges)
    cavity = Part.makeBox(109,28,45,App.Vector(-85.5,sign*22.5-14,-22.5))
    cavity = cavity.makeFillet(6.5,cavity.Edges)
    lid = lid.cut(cavity)
    lid = lid.cut(Part.makeBox(56,20,39,App.Vector(-95,14 if sign>0 else -34,-46)))
    lid = lid.cut(Part.makeCylinder(7.1,8,App.Vector(-70,sign*32,0),App.Vector(0,sign,0)))
    lid = lid.cut(Part.makeCylinder(1.9,8,App.Vector(9,sign*32,12),App.Vector(0,sign,0)))
    lid = lid.cut(make_rounded_box(24,2,25,0.9,center=(2,sign*38,2)))
    flap = make_rounded_box(23.6,.94,24.6,.45,center=(2,sign*37.47,2))
    flap = flap.cut(Part.makeCylinder(1.9,8,App.Vector(9,sign*32,12),App.Vector(0,sign,0)))
    lid = lid.cut(thigh_core)
    reg.add_part(thigh_group,f"Thigh_Fairing_{label}",Part.makeCompound([lid,flap]),zh_name=f"{cn}大腿外侧整流罩与检修口",
                 subsystem="outer_shell",material="PC_ABS_WHITE",mount="覆盖承力骨架，保留膝轴与检修口",spec_anchor="locomotion",
                 explode=(0,sign*62,0),is_outer_shell=True,ref_ids=["REF-12"],joint_type="snap_lip_clamped",
                 mating_targets=[f"Thigh_Outer_Shell_{label}"])
    # Compute exact wheel hub motor stator center in Thigh local frame via rot_l2!
    hub_shin_y = sign * (SHIN_L_Y - 1.5)  # inside hollow hub shaft bore
    hub_x_t = THIGH_L_X - SHIN_L_Z * s_l2
    hub_y_t = sign * THIGH_L_Y + hub_shin_y
    hub_z_t = SHIN_L_Z * c_l2
    mid_shin_x = THIGH_L_X - (SHIN_L_Z * 0.5) * s_l2
    mid_shin_z = (SHIN_L_Z * 0.5) * c_l2
    wheel_wire_pts = [
        App.Vector(0.0, -sign * 15.0, 0.0),         # enters from Knee_Motor_Copper_Stator hollow core
        App.Vector(0.0, sign * 11.0, 0.0),          # exits hollow coaxial shaft cleanly into thigh
        App.Vector(-24.0, sign * 12.2, 7.5),
        App.Vector(-24.0, sign * 15.7, -1.5),
        App.Vector(-40.0, sign * 13.1, 6.0),
        App.Vector(-52.0, sign * 12.8, 7.5),
        App.Vector(THIGH_L_X + 3.0, sign * 18.5, 4.5),  # protective loop through knee window (kpopRC #073!)
        App.Vector(mid_shin_x, sign * (THIGH_L_Y - 2.5), mid_shin_z),  # along CNC shin inner channel
        App.Vector(hub_x_t, hub_y_t, hub_z_t),      # exits hollow Wheel_Hub_Shaft inside stator cavity
        App.Vector(THIGH_L_X - (SHIN_L_Z + 12.0) * s_l2, sign * (THIGH_L_Y + 9.5), (SHIN_L_Z + 12.0) * c_l2),  # terminates directly on Wheel_Hub_Motor_Core copper winding pad!
    ]
    w_curve = Part.BSplineCurve()
    w_curve.interpolate(wheel_wire_pts)
    w_spine = Part.Wire([w_curve.toShape()])
    w_tan = w_curve.tangent(w_curve.FirstParameter)[0]
    w_prof = Part.Wire([Part.Circle(wheel_wire_pts[0], w_tan, 0.85).toShape()])
    wheel_harness = w_spine.makePipeShell([w_prof], True, True)
    reg.add_part(
        thigh_group, f"Harness_Thigh_To_Wheel_{label}", wheel_harness,
        zh_name=f"{cn}腿穿轴至轮毂电机 4 芯电源+RS485 隐蔽线束 (绕膝护窗进中空轮轴)", subsystem="electronics", material="SILICONE_WIRE",
        mount="经同轴膝电机中空轴穿出，沿大腿上部线槽绕膝关节护窗(对标kpopRC #073)沿小腿入Ø7.4mm中空轮毂钢轴直连绕组",
        spec_anchor="compute_elec", explode=(-14, sign * 46, 4), is_outer_shell=False,
        ref_ids=["REF-14", "REF-19", "REF-04"], joint_type="harness_routed",
        mating_targets=[f"Leg_FOC_ESC_Board_{label}", f"Knee_Motor_Copper_Stator_{label}", f"Wheel_Hub_Shaft_{label}", f"Wheel_Hub_Motor_Core_{label}"],
        start_connector=f"Knee_Motor_Copper_Stator_{label}", end_connector=f"Wheel_Hub_Motor_Core_{label}"
    )


    # 6. Leg Built-in 3-Axis FOC ESC Multi-Layer PCBA seated flush on thigh backing ribs (Y=±13.8)!
    esc_y = 13.8 if sign > 0 else -15.6
    leg_esc = Part.makeBox(24.0, 1.8, 14.0, App.Vector(-44.0, esc_y, -7.0))
    for ex in (-41.0, -25.0):
        leg_esc = leg_esc.cut(Part.makeCylinder(0.9, 3.0, App.Vector(ex, esc_y - 0.5, -5.0), App.Vector(0, 1, 0)))
    reg.add_part(
        thigh_group, f"Leg_FOC_ESC_Board_{label}", leg_esc,
        zh_name=f"{cn}腿 3 路 FOC 电机电调板基板 (DRV8316 / 4层2oz沉金)", subsystem="electronics", material="PCB_FR4",
        mount="两颗 M1.6 固定于大腿内壁，三相驱动与母线去耦",
        spec_anchor="compute_elec", explode=(-10, sign * 52, 6), is_outer_shell=False,
        ref_ids=["REF-23", "REF-09", "REF-06"], joint_type="fastener_bolted",
        mating_targets=[f"Thigh_Outer_Shell_{label}", f"Leg_Fasteners_{label}"]
    )
    def package(u, v, w, h, d):
        y = esc_y + 1.8 if sign > 0 else esc_y - d
        return Part.makeBox(w, d, h, App.Vector(-44 + u - w/2, y, -7 + v - h/2))
    population = [
        ("U1", "DRV8316", "QFN", 12, 6, 5, 5, 1),
        ("Q1", "PHA", "SOT", 4.6, 11, 3.3, 3.3, .9),
        ("Q2", "PHB", "SOT", 9.1, 11, 3.3, 3.3, .9),
        ("Q3", "PHC", "SOT", 17.6, 11, 3.3, 3.3, .9),
        ("J1", "UART-GH", "JST_GH", 20, 5.9, 5, 4, 1.8),
        ("C1", "DC LINK", "SMD", 7, 2, 4, 2.5, 1.2)
    ]
    esc_smds = [package(*row[3:]) for row in population]
    reg.add_part(
        thigh_group, f"Leg_ESC_SMD_Packages_{label}", Part.makeCompound(esc_smds),
        zh_name=f"{cn}腿 FOC 电调板功率芯片组 (DRV8316 + 三相MOSFET + 储能电容)", subsystem="electronics", material="IC_PACKAGE",
        mount="回流焊于FOC电调板厚铜面，输出高带宽三相正弦FOC电流驱动轮毂与膝电机",
        spec_anchor="compute_elec", explode=(-10, sign * 54, 6), is_outer_shell=False,
        ref_ids=["REF-23", "REF-06"], joint_type="soldered_smd",
        mating_targets=[f"Leg_FOC_ESC_Board_{label}"]
    )
    if pcb_catalog is not None:
        pcb_catalog.register_board(
            board_id=f"Leg_FOC_ESC_Board_{label}",
            plane="XZ",
            origin_world=(-44.0, esc_y, -7.0),
            size_uv=(24.0, 14.0),
            thickness=1.8,
            theme="red",
            mounting_holes=[(3.0, 2.0, 1.8), (19.0, 2.0, 1.8)],
            components=[dict(ref=r, label=l, pkg=p, u=u, v=v, du=w, dv=h, height=d)
                        for r,l,p,u,v,w,h,d in population],
        )

    # ==================== SHIN (L2_Link / R2_Link, local origin = knee pivot (0,0,0), wheel at (0, ±8, -75)) ====================
    # 7. CNC 6061-T6 I-Beam Metal Shin Link + Integral Offset Knee Rocker Clevis Lug (r_rocker = 14.99 mm!)
    sh_top = Part.makeCylinder(10.5, 8.0, App.Vector(0, -4.0, 0), App.Vector(0, 1, 0))
    sh_bar = make_rounded_box(17.0, 8.0, 76.0, 3.5, center=(0.0, 0.0, SHIN_L_Z / 2.0))
    # Integral CNC offset rocker lug extending inboard to local Y = -sign * 13.0 (world thigh Y = sign * 11.0) at (KNEE_ROCKER_SHIN_X, KNEE_ROCKER_SHIN_Z)
    rocker_y_start = -15.5 if sign > 0 else 2.5
    rocker_bridge = Part.makeBox(9.5, 13.0, 7.5, App.Vector(KNEE_ROCKER_SHIN_X - 4.75, rocker_y_start, KNEE_ROCKER_SHIN_Z - 3.75))
    rocker_eye = Part.makeCylinder(4.6, 5.2, App.Vector(KNEE_ROCKER_SHIN_X, (-15.6 if sign > 0 else 10.4), KNEE_ROCKER_SHIN_Z), App.Vector(0, 1, 0))
    rocker_bore = Part.makeCylinder(2.1, 18.0, App.Vector(KNEE_ROCKER_SHIN_X, -18.0 if sign > 0 else 0.0, KNEE_ROCKER_SHIN_Z), App.Vector(0, 1, 0))
    w_pod_y = -6.0 if sign > 0 else -14.0
    w_pod = Part.makeCylinder(WHEEL_MOTOR_OD / 2.0, WHEEL_MOTOR_W, App.Vector(0, w_pod_y, SHIN_L_Z), App.Vector(0, 1, 0))
    w_cup_y = (w_pod_y + 4.5) if sign > 0 else (w_pod_y - 0.5)
    w_cup_cut = Part.makeCylinder(19.5, 16.0, App.Vector(0, w_cup_y, SHIN_L_Z), App.Vector(0, 1, 0))
    shin_assy = sh_top.fuse(sh_bar).fuse(rocker_bridge).fuse(rocker_eye).cut(rocker_bore).fuse(w_pod.cut(w_cup_cut))
    for pocket_z in (-21.0, -45.0):
        p_out = make_rounded_box(9.5, 2.5, 16.0, 2.0, center=(0.0, 3.0, pocket_z))
        p_in = make_rounded_box(9.5, 2.5, 16.0, 2.0, center=(0.0, -3.0, pocket_z))
        shin_assy = shin_assy.cut(p_out).cut(p_in)
    shin_assy = shin_assy.cut(Part.makeCylinder(3.4, 14.0, App.Vector(0, -7.0, -33.0), App.Vector(0, 1, 0)))
    for i in range(3):
        ang = math.radians(i * 120.0 + 30.0)
        mx, mz = 14.5 * math.cos(ang), SHIN_L_Z + 14.5 * math.sin(ang)
        shin_assy = shin_assy.cut(Part.makeCylinder(M2_CLEAR_D / 2.0, 24.0, App.Vector(mx, w_pod_y - 2.0, mz), App.Vector(0, 1, 0)))
    sh_bore = Part.makeCylinder(4.0, 15.0, App.Vector(0, -7.5, 0), App.Vector(0, 1, 0))
    shin_assy = shin_assy.cut(sh_bore)
    shin_assy = keep_largest_solid(shin_assy)
    shin_assy = safe_chamfer(shin_assy, 0.5, lambda e: e.Length >= 14.0, max_edges=20)

    reg.add_part(
        shin_group, f"Shin_Metal_Link_{label}", shin_assy,
        zh_name=f"{cn}小腿 CNC 6061-T6 倒角工字减重连杆与轮端电机座", subsystem="drivetrain", material="ALU_6061",
        mount="CNC 6061-T6工字双减重槽+中性轴Ø6.8减重孔+0.5mm全轮廓倒角+3×M2轮毂电机座（有效长75.0mm）",
        spec_anchor="locomotion", explode=(-18, sign * 48, -22), is_outer_shell=False,
        ref_ids=["REF-10", "REF-12", "REF-14"], joint_type="press_fit_bearing",
        mating_targets=[f"Knee_Bearing_Races_{label}", f"Wheel_Hub_Shaft_{label}", f"Wheel_Hub_Stator_Core_{label}"], load_bearing=True
    )

    # ==================== 8. HIGH-FIDELITY WHEEL HUB MOTOR INTERNALS (REF-14, REF-25, REF-26) ====================
    # 8a. Machined Stepped Steel Hub Shaft (D-flat anti-rotation stub + Ø18 thrust shoulder + Ø15 bearing journal + DIN 471 circlip!)
    sh_orig_y = -4.0 if sign > 0 else 4.0
    hub_shaft, hub_circlip = build_stepped_hub_shaft(
        origin=(0.0, sh_orig_y, SHIN_L_Z), axis=(0, sign, 0), sign=sign,
        total_len=27.0, journal_d=15.0, shoulder_d=15.0, stub_d=10.0
    )
    reg.add_part(
        shin_group, f"Wheel_Hub_Shaft_{label}", hub_shaft,
        zh_name=f"{cn}轮毂电机阶梯钢主轴 (Ø15轴承颈 / D型防转扁位 / 卡簧槽)", subsystem="drivetrain", material="STEEL_BEARING",
        mount="D型扁位止转锁入小腿CNC轴座，Ø18轴肩轴向定位，Ø15精密轴颈支撑ISO 6802-2RS轴承并承接轮毂",
        spec_anchor="locomotion", explode=(-18, sign * 52, -22), is_outer_shell=False,
        ref_ids=["REF-14", "REF-26"], joint_type="shaft_keyed_circlip",
        mating_targets=[f"Shin_Metal_Link_{label}", f"Wheel_Hub_Bearing_Races_{label}", f"Wheel_Hub_Stator_Core_{label}"], load_bearing=True
    )
    reg.add_part(
        shin_group, f"Wheel_Hub_Circlip_DIN471_{label}", hub_circlip,
        zh_name=f"{cn}轮毂主轴 DIN 471 外卡簧 (d1=15mm)", subsystem="drivetrain", material="STEEL_BEARING",
        mount="卡入阶梯主轴Ø14.3×1.1mm标准卡簧槽，轴向锁止轮毂轴承与转子防止高速脱出",
        spec_anchor="locomotion", explode=(-18, sign * 58, -22), is_outer_shell=False,
        ref_ids=["REF-26"], joint_type="shaft_keyed_circlip",
        mating_targets=[f"Wheel_Hub_Shaft_{label}"]
    )

    # 8b. Real ISO 15 6802-2RS Wheel Hub Bearing (d=15, D=24, B=5, 11 steel balls + cage + 2RS seals!)
    wb_y = 15.35 if sign > 0 else -20.35
    wb_races, wb_balls, wb_seals = build_iso_bearing_parts(15.0, 24.0, 5.0, 11, 2.8, origin=(0, wb_y, SHIN_L_Z), axis=(0, 1, 0))
    reg.add_part(
        shin_group, f"Wheel_Hub_Bearing_Races_{label}", wb_races,
        zh_name=f"{cn}轮毂 ISO 6802-2RS 深沟球轴承内外圈 (Ø24×Ø15×5mm)", subsystem="drivetrain", material="STEEL_BEARING",
        mount="内圈套于Ø15阶梯主轴并由DIN 471卡簧锁止，外圈压入轮毂转子承担整机静动载荷",
        spec_anchor="locomotion", explode=(-18, sign * 55, -22), is_outer_shell=False,
        ref_ids=["REF-25", "REF-14"], joint_type="press_fit_bearing",
        mating_targets=[f"Wheel_Hub_Shaft_{label}", f"Wheel_StarSpline_Clutch_{label}"], load_bearing=True
    )
    reg.add_part(
        shin_group, f"Wheel_Hub_Bearing_Balls_{label}", wb_balls,
        zh_name=f"{cn}轮毂轴承 11 颗 GCr15 钢珠与保持架", subsystem="drivetrain", material="STEEL_BEARING",
        mount="11颗Ø2.8mm精密钢珠配合保持架承受8 m/s高速滚动与跳跃落地冲击",
        spec_anchor="locomotion", explode=(-18, sign * 56, -22), is_outer_shell=False,
        ref_ids=["REF-25"], joint_type="press_fit_bearing",
        mating_targets=[f"Wheel_Hub_Bearing_Races_{label}"]
    )

    # 8c. 12-Slot Laminated Silicon Steel Stator + 12 Copper Windings + 14 N52 NdFeB Arc Magnets + TC Oil Seal (Exact Mirror Symmetry!)
    st_y = 4.5 if sign > 0 else -15.0
    st_core, st_cu, rot_mags = build_hub_motor_stator_and_magnets(
        origin=(0, st_y, SHIN_L_Z), axis=(0, 1, 0), stator_od=34.0, stator_id=15.2, width=10.5, n_slots=12, n_poles=14
    )
    reg.add_part(
        shin_group, f"Wheel_Hub_Stator_Core_{label}", st_core,
        zh_name=f"{cn}轮毂电机 12 槽叠压硅钢定子铁芯", subsystem="drivetrain", material="SILICON_STEEL",
        mount="0.20mm低损硅钢片叠压热套于阶梯轴定子颈，3×M2锁固于小腿端盖",
        spec_anchor="locomotion", explode=(-18, sign * 53, -22), is_outer_shell=False,
        ref_ids=["REF-14"], joint_type="fastener_bolted",
        mating_targets=[f"Wheel_Hub_Shaft_{label}", f"Shin_Metal_Link_{label}"]
    )
    reg.add_part(
        shin_group, f"Wheel_Hub_Motor_Core_{label}", st_cu,
        zh_name=f"{cn}轮毂无刷电机 12 槽高纯紫铜绕组", subsystem="drivetrain", material="COPPER_COIL",
        mount="高槽满率绕制于12齿硅钢定子铁芯（±0.60 N·m / 8 m/s）",
        spec_anchor="locomotion", explode=(-18, sign * 54, -22), is_outer_shell=False,
        ref_ids=["REF-14"], joint_type="integral_mold_core",
        mating_targets=[f"Wheel_Hub_Stator_Core_{label}"]
    )
    # Add 0.85 mm steel flux back-iron rotor ring coupling the 14 N52 magnets directly to Wheel_Standard_Hub drive rim (exact Y-mirror!)
    flux_y0 = 4.5 if sign > 0 else -17.5
    flux_ring = Part.makeCylinder(20.65, 13.0, App.Vector(0, flux_y0, SHIN_L_Z), App.Vector(0, 1, 0)).cut(
        Part.makeCylinder(19.8, 14.0, App.Vector(0, flux_y0 - 0.5, SHIN_L_Z), App.Vector(0, 1, 0))
    )
    reg.add_part(
        shin_group, f"Wheel_Hub_Rotor_Magnets_{label}", Part.makeCompound([rot_mags, flux_ring]),
        zh_name=f"{cn}轮毂外转子 14 极 N52SH 瓦形磁钢与导磁钢环", subsystem="drivetrain", material="MAGNET_N52",
        mount="14片N52SH弧形磁钢粘接于外转子导磁钢环内壁并与快拆驱动盘同轴耦合，气隙0.6mm",
        spec_anchor="locomotion", explode=(-18, sign * 60, -22), is_outer_shell=False,
        ref_ids=["REF-14"], joint_type="adhesive_optical",
        mating_targets=[f"Wheel_StarSpline_Clutch_{label}"]
    )

    tc_y = 21.45 if sign > 0 else -22.85
    tc_seal = Part.makeCylinder(12.0, 1.4, App.Vector(0, tc_y, SHIN_L_Z), App.Vector(0, 1, 0)).cut(
        Part.makeCylinder(7.5, 5.0, App.Vector(0, tc_y - 0.5, SHIN_L_Z), App.Vector(0, 1, 0))
    )
    reg.add_part(
        shin_group, f"Wheel_Hub_OilSeal_TC_{label}", tc_seal,
        zh_name=f"{cn}轮毂主轴 TC 薄唇骨架油封 (ID15×OD24×1.4mm)", subsystem="drivetrain", material="SILICONE_SEAL",
        mount="压装于轮毂端盖轴承外侧，防止草地泥水与细沙侵入轮毂轴承与绕组腔",
        spec_anchor="locomotion", explode=(-18, sign * 61, -22), is_outer_shell=False,
        ref_ids=["REF-26", "REF-27"], joint_type="elastomer_seal",
        mating_targets=[f"Wheel_Hub_Shaft_{label}", f"Wheel_Hub_Bearing_Races_{label}"]
    )

    # 8d. REAL 10-TOOTH RADIAL STAR-SPLINE QUICK-RELEASE WHEEL HUB CLUTCH + 3 COUNTERSUNK SCREWS (verified luoboyi_03 & user_img_05!)
    cl_y = 17.5 if sign > 0 else -23.
    clutch_disc = Part.makeCylinder(19.,5.5,App.Vector(0,cl_y,SHIN_L_Z),App.Vector(0,1,0))
    sleeve = Part.makeCylinder(13.,2.3,App.Vector(0,sign*15.25,SHIN_L_Z),App.Vector(0,sign,0))
    bore = Part.makeCylinder(12.,9.,App.Vector(0,sign*15,SHIN_L_Z),App.Vector(0,sign,0))
    clutch = clutch_disc.fuse(sleeve).cut(bore)
    # 10 radial dog-clutch spline teeth protruding around perimeter (exact match to luoboyi_03!)
    for ti in range(10):
        tooth = Part.makeBox(4.8, 5.5, 3.2, App.Vector(15.5, cl_y, SHIN_L_Z - 1.6))
        tooth.rotate(App.Vector(0, cl_y, SHIN_L_Z), App.Vector(0, 1, 0), ti * 36.0)
        clutch = clutch.fuse(tooth)
    # 3 countersunk motor end-cover screw bores (matching luoboyi_03 & comment fxjp!)
    for si in range(3):
        ang = math.radians(si * 120.0 + 30.0)
        sx_h, sz_h = 8.5 * math.cos(ang), SHIN_L_Z + 8.5 * math.sin(ang)
        clutch = clutch.cut(Part.makeCylinder(2.1, 7.0, App.Vector(sx_h, cl_y - 0.8, sz_h), App.Vector(0, 1, 0)))
    reg.add_part(
        shin_group, f"Wheel_StarSpline_Clutch_{label}", keep_largest_solid(clutch),
        zh_name=f"{cn}轮毂 10 齿灰色星形花键快拆驱动盘 (含 3 颗电机端面沉头孔)", subsystem="drivetrain", material="PA6_GF30",
        mount="3×M2沉头螺钉直锁于轮毂电机外转子端面，10齿径向星形花键配合静音/越野轮内嵌旋锁拨杆免工具快拆",
        spec_anchor="locomotion", explode=(-18, sign * 63, -22), is_outer_shell=False,
        ref_ids=["REF-01", "REF-14"], joint_type="snap_lip_clamped",
        mating_targets=[f"Wheel_Hub_Bearing_Races_{label}", f"Wheel_Hub_Rotor_Magnets_{label}", f"Wheel_Standard_Hub_{label}"]
    )

    # ==================== SWAPPABLE WHEELS (LW_Link / RW_Link) ====================
    wc_y = sign * WHEEL_CENTER_Y_OFF

    def build_wheel_solid(outer_d, width, is_offroad):
        r_out = outer_d / 2.0
        r_rim = 27.0 if not is_offroad else 30.0
        y0 = wc_y - width / 2.0
        tire_o = Part.makeCylinder(r_out - (2.5 if is_offroad else 0.8), width, App.Vector(0, y0, 0), App.Vector(0, 1, 0))
        tire_i = Part.makeCylinder(r_rim, width + 2.0, App.Vector(0, y0 - 1.0, 0), App.Vector(0, 1, 0))
        tire = tire_o.cut(tire_i)

        axis = App.Vector(0, 1, 0)
        center = App.Vector(0, wc_y, 0)
        tire = tire.makeFillet(2.1, [e for e in tire.Edges if e.Length > (r_out - 4) * math.tau])
        treads = []
        if is_offroad:
            stud = Part.makeBox(3.1, 4.7, 4.9, App.Vector(46.9, -2.35, -2.45))
            stud = stud.makeChamfer(.78, stud.Edges)
            for j in range(5):
                for k in range(36):
                    lug = stud.copy()
                    lug.translate(App.Vector(0, wc_y + 4.75*(j-2), 0))
                    lug.rotate(center, axis, 10*k + 5*(j%2))
                    treads.append(lug)
        else:
            for k in range(56):
                lug = Part.makeBox(1.1, width-4.2, 2.5, App.Vector(38.9, y0+2.1, -1.25))
                lug = lug.makeChamfer(.38, lug.Edges)
                lug.rotate(center, axis, 360*k/56)
                treads.append(lug)
        tire_full = Part.makeCompound([tire] + treads)
        normal = App.Vector(0, sign, 0)
        def disc(r, a, b):
            return Part.makeCylinder(r, b-a, center + normal*a, normal)
        lip = width/2 - .8
        rim = disc(r_rim, -lip, lip).cut(disc(r_rim-2.5, -lip-1, lip+1))
        rim = rim.makeFillet(.64, rim.Edges)
        backing = disc(r_rim-1.5, 3.1, 4.5)
        ring = disc(r_rim-3.2, 4.5, lip-.5).cut(disc(r_rim-5.1, 4.4, lip))
        inset = disc(r_rim-5.1, lip-2.6, lip-.5)
        cap = ring.fuse(inset).removeSplitter()
        def slit(angle, spread):
            p = center + normal*4.1
            vertices = [p + App.Vector(r*math.cos(math.radians(a)),0,r*math.sin(math.radians(a)))
                        for r,a in [(2.8,angle-spread),(r_rim+9,angle-spread),(r_rim+9,angle+spread),(2.8,angle+spread)]]
            return Part.Face(Part.makePolygon(vertices+[vertices[0]])).extrude(normal*12)
        cap = cap.cut(slit(-24,21)).cut(slit(156,1.3))
        cap = cap.fuse(disc(3.1, 4.5, lip-.1)).removeSplitter()
        if not cap.isValid():
            raise ValueError("Invalid pinch-lock geometry")
        socket = disc(22.8, -3.4, 3.1).cut(disc(19.15,-4.7,3.3))
        for j in range(10):
            keyway = Part.makeBox(3,7,3.6,App.Vector(18.8,wc_y-3.5,-1.8))
            keyway.rotate(center,axis,j*36)
            socket = socket.cut(keyway)
        hub_full = Part.makeCompound([rim, backing, cap, socket])
        return tire_full, hub_full

    std_tire, std_hub = build_wheel_solid(STD_WHEEL_D, STD_WHEEL_W, is_offroad=False)
    reg.add_part(
        wheel_group, f"Wheel_Standard_Tire_{label}", std_tire,
        zh_name=f"{cn}标准静音橡胶胎 (Ø80mm)", subsystem="wheel_std", material="RUBBER_TIRE",
        mount="细纹静音胎与旋锁轮圈配合",
        spec_anchor="locomotion", explode=(-18, sign * 72, -26), is_outer_shell=False,
        ref_ids=["REF-01", "REF-08"], joint_type="ground_contact",
        mating_targets=[f"Wheel_Standard_Hub_{label}"]
    )
    reg.add_part(
        wheel_group, f"Wheel_Standard_Hub_{label}", std_hub,
        zh_name=f"{cn}标准快拆轮毂与夹捏旋盖", subsystem="wheel_std", material="PC_ABS_WHITE",
        mount="捏合外盖旋转解锁，驱动盘保留在轮轴上",
        spec_anchor="locomotion", explode=(-18, sign * 66, -26), is_outer_shell=False,
        ref_ids=["REF-01", "REF-14"], joint_type="snap_lip_clamped",
        mating_targets=[f"Wheel_Standard_Tire_{label}", f"Wheel_StarSpline_Clutch_{label}"], load_bearing=True
    )

    off_tire, off_hub = build_wheel_solid(OFFROAD_WHEEL_D, OFFROAD_WHEEL_W, is_offroad=True)
    reg.add_part(
        wheel_group, f"Wheel_OffRoad_Tire_{label}", off_tire,
        zh_name=f"{cn}越野大钉橡胶胎 (Ø100mm)", subsystem="wheel_offroad", material="RUBBER_TIRE",
        mount="五排交错圆角胎块",
        spec_anchor="locomotion", explode=(-18, sign * 78, -26), is_outer_shell=False,
        ref_ids=["REF-01"], joint_type="ground_contact",
        mating_targets=[f"Wheel_OffRoad_Hub_{label}"]
    )
    reg.add_part(
        wheel_group, f"Wheel_OffRoad_Hub_{label}", off_hub,
        zh_name=f"{cn}越野快拆轮毂与夹捏旋盖", subsystem="wheel_offroad", material="PC_ABS_WHITE",
        mount="兼容同款快拆卡口，免工具与标准静音轮互换",
        spec_anchor="locomotion", explode=(-18, sign * 72, -26), is_outer_shell=False,
        ref_ids=["REF-01"], joint_type="snap_lip_clamped",
        mating_targets=[f"Wheel_OffRoad_Tire_{label}", f"Wheel_StarSpline_Clutch_{label}"]
    )
