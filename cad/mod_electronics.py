"""
cad/mod_electronics.py — High-Fidelity Electronics Stack, Multi-Layer PCBA,
Datasheet Connectors, True Connector-to-Connector Harnesses, Anti-Chafe Grommets & Seals.

Benchmarked against REF-06 (robotics-lab-app.vercel.app) & REF-07 (OBSBOT TC101S Engineer Assembly).
Delegates 4S 18650 smart battery pack to cad/mod_battery.py.
"""
import FreeCAD as App
import Part
from params import *
from pcb_lib import (
    make_jst_gh_header_xy,
    make_jst_gh_header_yz,
    make_fpc_zif_xy,
    make_fpc_zif_yz,
    make_usbc_16p_xy,
    make_xt30_pw_yz,
    make_plated_mount_pads_xy,
    make_smd_passive_bank_xy,
)
from mech_lib import build_cable_grommet, build_rect_oring
from mod_battery import build_battery_pack


def make_swept_wire(points, radius):
    """Sweep a circular cable along a smooth 3D BSpline."""
    vecs = [App.Vector(*p) for p in points]
    curve = Part.BSplineCurve()
    curve.interpolate(vecs)
    spine = Part.Wire([curve.toShape()])
    tangent = curve.tangent(curve.FirstParameter)[0]
    circle = Part.Circle(vecs[0], tangent, radius)
    prof = Part.Wire([circle.toShape()])
    return spine.makePipeShell([prof], True, True)


def make_fpc_ribbon(points, width, thickness=0.35):
    """Build a flat swept FPC ribbon along 3D path points (width along Y)."""
    vecs = [App.Vector(*p) for p in points]
    curve = Part.BSplineCurve()
    curve.interpolate(vecs)
    spine = Part.Wire([curve.toShape()])
    t0 = curve.tangent(curve.FirstParameter)[0]
    y_axis = App.Vector(0, 1, 0)
    n_axis = t0.cross(y_axis)
    if n_axis.Length < 1e-4:
        n_axis = App.Vector(1, 0, 0)
    n_axis.normalize()
    hw = width / 2.0
    ht = thickness / 2.0
    p0 = vecs[0]
    c1 = p0 - y_axis * hw - n_axis * ht
    c2 = p0 + y_axis * hw - n_axis * ht
    c3 = p0 + y_axis * hw + n_axis * ht
    c4 = p0 - y_axis * hw + n_axis * ht
    prof = Part.makePolygon([c1, c2, c3, c4, c1])
    return spine.makePipeShell([prof], True, True)


def stereo_carrier():
    bar = Part.makeBox(STEREO_BAR_W, STEREO_BAR_LEN, STEREO_BAR_H,
                       App.Vector(STEREO_X - STEREO_BAR_W - 2.0, -STEREO_BAR_LEN / 2.0, STEREO_Z - STEREO_BAR_H / 2.0))
    for sign in (-1, 1):
        barrel = Part.makeCylinder(STEREO_LENS_OD / 2.0, 8.5,
                                   App.Vector(STEREO_X - 4.0, sign * STEREO_Y, STEREO_Z), App.Vector(1, 0, 0))
        lug = Part.makeBox(9.0, 9.0, 3.0, App.Vector(50.5, sign * 27.0 - 4.5, -23.0))
        bar = bar.fuse(barrel).fuse(lug)
        bar=bar.cut(Part.makeCylinder(1.12,4.2,App.Vector(52.35,sign*27.,-23.5)))
    for sy_d in (-21.0, 21.0):
        bar = bar.cut(Part.makeCylinder(1.1, 6.0, App.Vector(55.0, sy_d, -24.0), App.Vector(0, 0, 1)))
    return bar


def build_electronics(reg, elec_group, battery_group, frame_group, shells_group, pcb_catalog):
    """Build PDB, Stereo Bar, Body IMU, Real 4S Battery Pack (in Mod_02), Connectors, Vascular Harnesses & Seals."""

    from datum_board import rear_laminate
    pdb_w_use,pdb_h_use=PDB_W,PDB_H
    pdb_y0,pdb_z0=PDB_MIN
    pdb=rear_laminate()
    pdb_mholes=[(y,z,2.4) for y,z in PDB_MOUNTS]

    # 9-pin battery connector plastic shroud at TOP-CENTER of rear (-X) face (verified luoboyi_05 & user_img_02!) + 4 EMI pads
    pin9_z = BAT_Z_CENTER + 16.5  # +18.5 mm (top-center mating white battery top-front receptacle!)
    conn_housing = Part.makeBox(6.5, 28.0, 9.5, App.Vector(PDB_X - PDB_T - 6.5, -14.0, pin9_z))
    socket = Part.makeBox(6.4,25,7.1,App.Vector(PDB_X-PDB_T-7,-12.5,pin9_z+1.2))
    pdb_full = pdb.fuse(conn_housing.cut(socket))
    for py, pz in [(-14.0, 8.0), (14.0, 8.0), (-8.0, -8.0), (12.0, -8.0)]:
        pad = Part.makeBox(1.5, 6.0, 7.5, App.Vector(PDB_X - PDB_T - 1.5, py - 3.0, pz - 3.75))
        pdb_full = pdb_full.fuse(pad)

    reg.add_part(
        elec_group, "PDB_Carrier_Board", pdb_full,
        zh_name="主电源配电与电机载板 (BC-2 E466435 · CMS32C030 + IP2369 45W PD)", subsystem="electronics", material="PCB_FR4",
        mount="3×M2减震螺钉锁固于主骨架后隔板；后侧顶部集成USB-C与9针刀片电池座，左右侧直插L-HIP/L-KNEE/R-HIP/R-KNEE/GIM线束并点灰胶防脱",
        spec_anchor="compute_elec", explode=(-32, 0, 12), is_outer_shell=False,
        ref_ids=["REF-04", "REF-06", "REF-07"], joint_type="fastener_bolted",
        mating_targets=["Main_Structural_Frame", "Battery_9Pin_Blade_Contacts"]
    )

    # Top-center USB-C 45W PD charging port right above 9-pin battery connector (verified luoboyi_05!)
    uc_sh, uc_tg = make_usbc_16p_xy(PDB_X - PDB_T - 3.5, 0.0, pdb_z0 + pdb_h_use - 0.8, side_normal=1)
    reg.add_part(
        elec_group, "Conn_Main_USBC_16P", Part.makeCompound([uc_sh, uc_tg]),
        zh_name="机身背部顶置 16P USB-C 45W PD 快充口 (HRO TYPE-C-31-M-12 · 实拍复刻)", subsystem="electronics", material="STEEL_BEARING",
        mount="焊于BC-2电源板顶部正中（9针电池座正上方，实拍luoboyi_05），对接IP2369 45W PD快充与调试",
        spec_anchor="compute_elec", explode=(-32, 0, 22), is_outer_shell=False,
        ref_ids=["REF-23", "REF-02"], joint_type="soldered_smd",
        mating_targets=["PDB_Carrier_Board"]
    )

    # PDB Discrete SMD Power Stage (CMS32C030 Power MCU, Injoinic IP2369 45W PD, Dual Buck-Boost Inductors, MOSFETs)
    pdb_smds = [
        Part.makeBox(2.8, 6.5, 6.5, App.Vector(PDB_X, -11.0, 5.0)),   # 4.7uH Shielded Power Inductor L1
        Part.makeBox(2.8, 6.5, 6.5, App.Vector(PDB_X, 4.5, 5.0)),     # 4.7uH Shielded Power Inductor L2
        Part.makeBox(1.2, 5.0, 6.0, App.Vector(PDB_X, -10.0, -4.0)),  # Power MOSFET Q1
        Part.makeBox(1.2, 5.0, 6.0, App.Vector(PDB_X, -2.5, -4.0)),   # Power MOSFET Q2
        Part.makeBox(1.2, 5.0, 6.0, App.Vector(PDB_X, 5.0, -4.0)),    # Power MOSFET Q3
        Part.makeBox(1.1, 7.0, 7.0, App.Vector(PDB_X, -9.0, 12.0)),   # Injoinic IP2369 45W PD QFN60
        Part.makeBox(1.1, 6.0, 6.0, App.Vector(PDB_X, 4.0, 12.0)),    # Cmsemicon CMS32C030 Power MCU
    ]
    banks = [(-6,12,3,1),(10,7,2,3),(-2,-1,2,4),(18,-9,1,3)]
    passives = []
    footprints = []
    for cy,cz,nx,ny in banks:
        for a in range(nx):
            for b in range(ny):
                y,z = cy+2.5*a,cz+1.45*b
                passives.append(Part.makeBox(.83,2,1,App.Vector(PDB_X-PDB_T-.83,y-1,z-.5)))
                footprints.append(dict(ref=f"C{len(passives)}",label="MLCC",pkg="SMD",u=y-pdb_y0,v=z-pdb_z0,du=2,dv=1,side="bottom"))
    reg.add_part(elec_group,"PDB_MLCC_Banks",Part.makeCompound(passives),zh_name="背板贴片电容组",
                 subsystem="electronics",material="CONN_IVORY",mount="配电板电池侧",spec_anchor="compute_elec",
                 explode=(-50,0,0),ref_ids=["REF-04"],joint_type="soldered_smd",mating_targets=["PDB_Carrier_Board"])
    reg.add_part(
        elec_group, "PDB_SMD_Packages", Part.makeCompound(pdb_smds),
        zh_name="BC-2 配电载板功率器件组 (CMS32C030/IP2369 45W PD/双屏蔽电感/MOSFET)", subsystem="electronics", material="IC_PACKAGE",
        mount="回流焊贴装于BC-2顶层2oz厚铜功率区并涂覆黑色防潮三防胶",
        spec_anchor="compute_elec", explode=(-29, 0, 12), is_outer_shell=False,
        ref_ids=["REF-04", "REF-06", "REF-23"], joint_type="soldered_smd",
        mating_targets=["PDB_Carrier_Board"]
    )

    # PDB Discrete Datasheet Connectors (XT30 Motor Power Bus, Bottom Twin Belly ZIFs, Top Neck ZIF, Left/Right GH1.25 RS485 Headers)
    xt_l_hsg, xt_l_pin = make_xt30_pw_yz(PDB_X, 20.0, 13.0, normal_x=1)
    xt_r_hsg, xt_r_pin = make_xt30_pw_yz(PDB_X, -20.0, 13.0, normal_x=1)
    reg.add_part(
        elec_group, "Conn_PDB_XT30_Power", Part.makeCompound([xt_l_hsg, xt_l_pin, xt_r_hsg, xt_r_pin]),
        zh_name="BC-2 左右大电流电机母线座 (2×Amass XT30PW-M)", subsystem="electronics", material="CONN_YELLOW",
        mount="直焊于BC-2载板前侧大电流区（15A持续/30A峰值），输出左右髋膝轮电机电源",
        spec_anchor="compute_elec", explode=(-28, 0, 14), is_outer_shell=False,
        ref_ids=["REF-20", "REF-04"], joint_type="soldered_smd",
        mating_targets=["PDB_Carrier_Board"]
    )

    gh_pdb_solids = []
    for sign in (-1, 1):
        for pz in (0.0, -9.0):
            h_g, p_g = make_jst_gh_header_yz(PDB_X, sign * 22.0, pz, pins=4, normal_x=1)
            gh_pdb_solids.append(h_g.fuse(p_g))
    reg.add_part(
        elec_group, "Conn_PDB_GH125_UART", Part.makeCompound(gh_pdb_solids),
        zh_name="BC-2 3 路 RS485 关节总线排座 (L-HIP/L-KNEE/R-HIP/R-KNEE/GIM)", subsystem="electronics", material="CONN_IVORY",
        mount="SMT贴焊于BC-2左右边缘并点灰胶加固，3Mbps串行总线对接7颗凌鸥LKS32MC07x电机端驱",
        spec_anchor="compute_elec", explode=(-28, 0, 10), is_outer_shell=False,
        ref_ids=["REF-19", "REF-04"], joint_type="soldered_smd",
        mating_targets=["PDB_Carrier_Board"]
    )

    # Bottom-edge Twin Belly FPC ZIF connectors (verified luoboyi_04 & luoboyi_05!)
    zif_m_b, zif_m_l = make_fpc_zif_yz(PDB_X, 9.5, -16.0, pins=20, normal_x=1)
    reg.add_part(
        elec_group, "Conn_PDB_ZIF_Main", Part.makeCompound([zif_m_b, zif_m_l]),
        zh_name="BC-2 底部宽排线 ZIF 座 (通前双目避障相机板 · 实拍复刻)", subsystem="electronics", material="CONN_IVORY",
        mount="SMT焊于BC-2底缘左侧并点灰胶固定，引出宽黑FPC沿躯干底腹直达前双目避障板",
        spec_anchor="stereo_vision", explode=(-28, 10, -14), is_outer_shell=False,
        ref_ids=["REF-22", "REF-07"], joint_type="soldered_smd",
        mating_targets=["PDB_Carrier_Board"]
    )
    zif_imu_b, zif_imu_l = make_fpc_zif_yz(PDB_X, -9.5, -16.0, pins=14, normal_x=1)
    reg.add_part(
        elec_group, "Conn_PDB_ZIF_BodyIMU", Part.makeCompound([zif_imu_b, zif_imu_l]),
        zh_name="BC-2 底部机身 IMU 排线 ZIF 座 (通 PP000003-03 · 实拍复刻)", subsystem="electronics", material="CONN_IVORY",
        mount="SMT焊于BC-2底缘右侧并点灰胶固定，引出黑FPC沿底腹连接机身姿态IMU小板",
        spec_anchor="compute_elec", explode=(-28, -10, -14), is_outer_shell=False,
        ref_ids=["REF-22", "REF-07"], joint_type="soldered_smd",
        mating_targets=["PDB_Carrier_Board"]
    )
    zif_h_b, zif_h_l = make_fpc_zif_yz(PDB_X, -10.0, 22.0, pins=20, normal_x=1)
    reg.add_part(
        elec_group, "Conn_PDB_ZIF_Head", Part.makeCompound([zif_h_b, zif_h_l]),
        zh_name="BC-2 至头部 X5/A350 穿中空轴 20P ZIF 排线座", subsystem="electronics", material="CONN_IVORY",
        mount="SMT焊于BC-2顶缘，经颈部Ø12mm中空轴向头部地平线X5与A350供送双目/IMU/电源与RS485总线",
        spec_anchor="compute_elec", explode=(-28, -10, 16), is_outer_shell=False,
        ref_ids=["REF-22", "REF-07"], joint_type="soldered_smd",
        mating_targets=["PDB_Carrier_Board"]
    )

    # 9 Gold-plated blade pins inside PDB TOP-CENTER battery connector (Z = +18.5..+26.5!)
    pins = [
        Part.makeBox(5.5, 0.8, 5.5, App.Vector(PDB_X - PDB_T - 6.0, -10.0 + i * 2.5 - 0.4, pin9_z + 2.0))
        for i in range(9)
    ]
    reg.add_part(
        elec_group, "Battery_9Pin_Blade_Contacts", Part.makeCompound(pins),
        zh_name="顶置 9 针镀金电池刀片公座触点 (实拍复刻 luoboyi_05)", subsystem="power", material="BRASS",
        mount="直焊于BC-2配电载板顶部正中（USB-C口下方），盲插对接白色电池包前上9针镀金母弹片",
        spec_anchor="power_bms", explode=(-36, 0, 12), is_outer_shell=False,
        ref_ids=["REF-04", "REF-18"], joint_type="connector_mated",
        mating_targets=["PDB_Carrier_Board", "Conn_Battery_9Pin_Receptacle", "Battery_9Pin_Female_Contacts"]
    )

    # Register PDB in pcb_layers.json
    pcb_catalog.register_board(
        board_id="PDB_Carrier_Board",
        plane="YZ",
        origin_world=(PDB_X - PDB_T, pdb_y0, pdb_z0),
        size_uv=(pdb_w_use, pdb_h_use),
        thickness=PDB_T,
        theme="black",
        mounting_holes=[(hy - pdb_y0, hz - pdb_z0, hd) for hy, hz, hd in pdb_mholes],
        components=footprints+[
            {"ref": "U1", "label": "IP2369-45W", "pkg": "QFN", "u": 21.5, "v": 34.5, "du": 7.0, "dv": 7.0},
            {"ref": "U2", "label": "CMS32C030", "pkg": "QFN", "u": 34.0, "v": 34.0, "du": 6.0, "dv": 6.0},
            {"ref": "L1", "label": "4.7uH", "pkg": "SMD", "u": 19.0, "v": 25.0, "du": 6.5, "dv": 6.5},
            {"ref": "L2", "label": "4.7uH", "pkg": "SMD", "u": 35.0, "v": 25.0, "du": 6.5, "dv": 6.5},
            {"ref": "Q1", "label": "MOS-A", "pkg": "SOT", "u": 19.5, "v": 16.0, "du": 5.0, "dv": 6.0},
            {"ref": "Q2", "label": "MOS-B", "pkg": "SOT", "u": 27.0, "v": 16.0, "du": 5.0, "dv": 6.0},
            {"ref": "Q3", "label": "MOS-C", "pkg": "SOT", "u": 34.5, "v": 16.0, "du": 5.0, "dv": 6.0},
            {"ref": "J1", "label": "ZIF-STEREO", "pkg": "ZIF", "pins": 20, "pitch": 0.5, "u": 36.5, "v": 5.0, "du": 12.6, "dv": 5.2},
            {"ref": "J2", "label": "ZIF-IMU", "pkg": "ZIF", "pins": 14, "pitch": 0.5, "u": 17.5, "v": 5.0, "du": 9.6, "dv": 5.2},
            {"ref": "J3", "label": "ZIF-HEAD", "pkg": "ZIF", "pins": 20, "pitch": 0.5, "u": 17.0, "v": 41.5, "du": 12.6, "dv": 5.2},
            {"ref": "J4", "label": "BAT-9P", "pkg": "BLADE", "pins": 9, "pitch": 2.5, "u": 27.0, "v": 40.0, "du": 24.0, "dv": 6.0, "side": "bottom"},
        ],
    )

    # ==================== 2. BODY IMU ADAPTER BOARD (PP000003-03, REAL RETAIL TEARDOWN luoboyi_04!) ====================
    # Note: Horizon Sunrise X5 Mainboard + Heatsink + Fan + Wi-Fi 6 + UWB have been relocated to HEAD (mod_head.py) per real teardown!
    imu_x0, imu_y0, imu_z = 12.0, -14.0, -29.2
    imu_pcb = Part.makeBox(14.0, 18.0, 1.4, App.Vector(imu_x0, imu_y0, imu_z))
    imu_ic = Part.makeBox(3.2, 3.2, 0.9, App.Vector(imu_x0 + 5.4, imu_y0 + 7.4, imu_z - 0.9))
    reg.add_part(
        elec_group, "Body_IMU_Adapter_Board", imu_pcb.fuse(imu_ic),
        zh_name="机身底腹姿态 IMU 转接板 (PP000003-03 · BMI270/ICM-42670 · 实拍复刻)", subsystem="electronics", material="PCB_FR4",
        mount="2×M2内六角螺钉锁固于躯干底壳中后部（实拍luoboyi_04），经黑FPC回传机身平衡姿态至头部X5",
        spec_anchor="compute_elec", explode=(15, -5, -24), is_outer_shell=False,
        ref_ids=["REF-04", "REF-06"], joint_type="fastener_bolted",
        mating_targets=["Main_Structural_Frame", "Conn_BodyIMU_ZIF"]
    )
    zbi_b, zbi_l = make_fpc_zif_xy(imu_x0 + 2.0, imu_y0 + 4.5, imu_z, pins=14, along="Y", side_normal=-1)
    reg.add_part(
        elec_group, "Conn_BodyIMU_ZIF", Part.makeCompound([zbi_b, zbi_l]),
        zh_name="机身 IMU 小板 14P 0.5mm ZIF 排线座", subsystem="electronics", material="CONN_IVORY",
        mount="SMT焊于机身IMU小板（点透明硅胶防脱），对接来自BC-2底缘的右侧黑FPC",
        spec_anchor="compute_elec", explode=(15, -5, -25), is_outer_shell=False,
        ref_ids=["REF-22", "REF-04"], joint_type="soldered_smd",
        mating_targets=["Body_IMU_Adapter_Board"]
    )

    bar=stereo_carrier()
    reg.add_part(
        elec_group, "Stereo_Vision_Bar", bar,
        zh_name="前双目避障总成 (2×SC035HGS / 精确60.07mm基线)", subsystem="vision", material="PC_ABS_CHARCOAL",
        mount="2×M2螺钉+Ø2.0定位销锁固于主骨架前下刚性基准座，后置24P ZIF座引出MIPI FPC",
        spec_anchor="stereo_vision", explode=(50, 0, -14), is_outer_shell=False,
        ref_ids=["REF-04", "REF-07"], joint_type="fastener_bolted",
        mating_targets=["Main_Structural_Frame", "Conn_Stereo_ZIF"]
    )

    # Discrete ZIF connector on top/rear of Stereo Vision Bar (exact mate for FPC_Stereo_MIPI!)
    zst_b, zst_l = make_fpc_zif_xy(57.0, 0.0, STEREO_Z + STEREO_BAR_H / 2.0, pins=24, along="Y", side_normal=1)
    reg.add_part(
        elec_group, "Conn_Stereo_ZIF", Part.makeCompound([zst_b, zst_l]),
        zh_name="双目避障板 24P 0.5mm MIPI ZIF 排线座", subsystem="vision", material="CONN_IVORY",
        mount="SMT焊于双目模组顶部背板，对接主控板Conn_Main_ZIF_Stereo",
        spec_anchor="stereo_vision", explode=(50, 0, -10), is_outer_shell=False,
        ref_ids=["REF-22", "REF-04"], joint_type="soldered_smd",
        mating_targets=["Stereo_Vision_Bar"]
    )

    st_glass = [
        Part.makeCylinder(4.6, 2.0, App.Vector(STEREO_X + 3.2, sign * STEREO_Y, STEREO_Z), App.Vector(1, 0, 0))
        for sign in (-1, 1)
    ]
    reg.add_part(
        elec_group, "Stereo_Vision_Lenses", Part.makeCompound(st_glass),
        zh_name="双目避障多层镀膜鱼眼镜组", subsystem="vision", material="OPTICAL_GLASS",
        mount="出厂AA主动对准胶合于双目SC035HGS镜头筒前端并经Kalibr标定",
        spec_anchor="stereo_vision", explode=(58, 0, -14), is_outer_shell=False,
        ref_ids=["REF-04"], joint_type="adhesive_optical",
        mating_targets=["Stereo_Vision_Bar"]
    )

    # ==================== 4. REAL 4S 18650 CELL-LEVEL WHITE SMART BATTERY PACK (INDEPENDENT Mod_02) ====================
    build_battery_pack(reg, battery_group, pcb_catalog)

    # ==================== 5. TRUE CONNECTOR-TO-CONNECTOR 3D HARNESSES & BELLY FPCs (verified luoboyi_04/05!) ====================
    # 5a. Belly FPC #1: PDB bottom-left -> Front Stereo Vision Bar (Conn_PDB_ZIF_Main -> Conn_Stereo_ZIF along torso belly!)
    fpc_stereo = make_fpc_ribbon([
        (PDB_X + 1.0, 9.5, -16.0),
        (-16.0, 9.5, -28.0),
        (12.0, 7.5, -29.0),
        (42.0, 3.0, -25.0),
        (57.0, 0.0, STEREO_Z + STEREO_BAR_H / 2.0 + 0.5),
    ], width=11.5, thickness=0.35)
    reg.add_part(
        elec_group, "FPC_Stereo_MIPI", fpc_stereo,
        zh_name="底腹宽黑双目 20P MIPI 屏蔽 FPC 排线 (实拍复刻 luoboyi_04)", subsystem="vision", material="FPC_POLYIMIDE",
        mount="从BC-2底缘左ZIF座引出，紧贴躯干底腹走线直插前双目SC035HGS避障板",
        spec_anchor="stereo_vision", explode=(18, 6, -26), is_outer_shell=False,
        ref_ids=["REF-04", "REF-22"], joint_type="harness_routed",
        mating_targets=["Conn_PDB_ZIF_Main", "Conn_Stereo_ZIF"],
        start_connector="Conn_PDB_ZIF_Main", end_connector="Conn_Stereo_ZIF"
    )

    # 5b. Belly FPC #2: PDB bottom-right -> Body IMU Adapter Board (Conn_PDB_ZIF_BodyIMU -> Conn_BodyIMU_ZIF along torso belly!)
    fpc_body_imu = make_fpc_ribbon([
        (PDB_X + 1.0, -9.5, -16.0),
        (-15.0, -9.5, -28.0),
        (0.0, -9.5, -29.8),
        (14.0, -9.5, -29.5),
    ], width=8.0, thickness=0.35)
    reg.add_part(
        elec_group, "FPC_PDB_To_Mainboard", fpc_body_imu,
        zh_name="底腹机身 IMU 14P 屏蔽 FPC 排线 (实拍复刻 luoboyi_04)", subsystem="electronics", material="FPC_POLYIMIDE",
        mount="从BC-2底缘右ZIF座引出，紧贴躯干底腹直插机身姿态IMU转接板(PP000003-03)",
        spec_anchor="compute_elec", explode=(-4, -9, -26), is_outer_shell=False,
        ref_ids=["REF-04", "REF-07", "REF-22"], joint_type="harness_routed",
        mating_targets=["Conn_PDB_ZIF_BodyIMU", "Conn_BodyIMU_ZIF"],
        start_connector="Conn_PDB_ZIF_BodyIMU", end_connector="Conn_BodyIMU_ZIF"
    )

    # 5c. Hollow-Neck Coaxial FPC: PDB top -> Head X5/A350 Stack (Conn_PDB_ZIF_Head -> Conn_Head_A350_ZIF via Neck Bore!)
    fpc_head_coax = make_fpc_ribbon([
        (PDB_X + 1.0, -10.0, 22.0),
        (-18.0, -9.0, 29.5),
        (-6.0, -4.0, 33.0),
        (0.0, 0.0, NECK_Z + 1.0),         # passes cleanly through Ø14 mm hollow neck motor shaft + silicone grommet!
        (0.0, 0.0, NECK_Z + 14.0),
        (-4.0, -3.0, NECK_Z + 22.0),
        (-9.0, -5.0, NECK_Z + HEAD_EYE_Z_LOCAL - 9.5),
    ], width=8.0, thickness=0.35)
    reg.add_part(
        elec_group, "FPC_PDB_To_Head_HollowShaft", fpc_head_coax,
        zh_name="穿颈中空轴 20P 高柔主干 FPC (双目+IMU+电源直通头部 X5)", subsystem="electronics", material="FPC_POLYIMIDE",
        mount="从Conn_PDB_ZIF_Head穿经硅胶防磨护套与颈部中空轴直连头部X5/A350主控，支持±298°旋转防割",
        spec_anchor="gimbal_cam", explode=(-5, -8, 42), is_outer_shell=False,
        ref_ids=["REF-07", "REF-14", "REF-22"], joint_type="harness_routed",
        mating_targets=["Conn_PDB_ZIF_Head", "Conn_Head_A350_ZIF", "Grommet_Neck_Coax"],
        start_connector="Conn_PDB_ZIF_Head", end_connector="Conn_Head_A350_ZIF"
    )

    # 5d. Left & Right Hip Motor Power + RS485 Harnesses (Conn_PDB_XT30_Power -> relocated Hip_Drive_Motor_Left/Right at X=+39.0!)
    # Routed strictly inboard (|Y| <= 19 mm) well clear of timing belt plane (Y = ±[24.8..32.8])!
    for label, sign in [("Left", 1), ("Right", -1)]:
        w_red = make_swept_wire([
            (PDB_X + 3.5, sign * 20.0, 13.0),
            (-14.0, sign * 17.5, 9.0),
            (10.0, sign * 16.0, 7.5),
            (28.0, sign * 15.0, 2.0),
            (HIP_MOTOR_X, sign * 13.0, HIP_MOTOR_Z + 1.5),
        ], 1.10)
        w_blk = make_swept_wire([
            (PDB_X + 3.5, sign * 20.0, 11.0),
            (-14.0, sign * 16.0, 6.5),
            (10.0, sign * 14.5, 5.0),
            (28.0, sign * 13.5, -0.5),
            (HIP_MOTOR_X, sign * 11.0, HIP_MOTOR_Z + 0.5),
        ], 1.10)
        reg.add_part(
            elec_group, f"Harness_Motor_Power_{label}", Part.makeCompound([w_red, w_blk]),
            zh_name=f"{'左' if sign > 0 else '右'}侧 16AWG 高柔硅胶髋电机电源与 RS485 线束 (内腔防割走线)", subsystem="electronics", material="PC_ABS_ORANGE",
            mount="从Conn_PDB_XT30_Power引出，沿中脊内侧安全线槽（远离同步带≥5mm）接入前移无刷髋电机与LKS32MC07x尾驱",
            spec_anchor="compute_elec", explode=(-6, sign * 12, -16), is_outer_shell=False,
            ref_ids=["REF-20", "REF-08", "REF-09"], joint_type="harness_routed",
            mating_targets=["Conn_PDB_XT30_Power", f"Hip_Drive_Motor_{label}"],
            start_connector="Conn_PDB_XT30_Power", end_connector=f"Hip_Drive_Motor_{label}"
        )

        # 5d-2. PDB -> Coaxial Knee Motor Power + RS485 4-Wire Harness (closes PDB L-KNEE/R-KNEE -> Knee_Motor_Copper_Stator!)
        w_knee = make_swept_wire([
            (PDB_X + 2.5, sign * 22.0, -9.0),
            (-18.5, sign * 20.5, -7.0),
            (-11.0, sign * 19.0, -3.5),
            (-4.0, sign * 21.5, -1.0),
            (0.0, sign * 23.0, 0.0),
        ], 0.90)
        reg.add_part(
            elec_group, f"Harness_PDB_To_Knee_Motor_{label}", w_knee,
            zh_name=f"{'左' if sign > 0 else '右'}侧同轴膝驱动电机 4 芯电源+RS485 线束 (L/R-KNEE)", subsystem="electronics", material="SILICONE_WIRE",
            mount="从BC-2 L-KNEE/R-KNEE锁扣排座引出，经内腔安全净空直入同轴六辐膝电机中空定子芯与尾驱板",
            spec_anchor="compute_elec", explode=(-8, sign * 18, -6), is_outer_shell=False,
            ref_ids=["REF-19", "REF-04", "REF-09"], joint_type="harness_routed",
            mating_targets=["Conn_PDB_GH125_UART", f"Knee_Motor_Copper_Stator_{label}"],
            start_connector="Conn_PDB_GH125_UART", end_connector=f"Knee_Motor_Copper_Stator_{label}"
        )

    # 5d-3. Bottom Charging Dock Contacts -> PDB Power Leads (verified luoboyi_04!)
    dock_leads = []
    for sy_d in (-18.0, 18.0):
        dock_leads.append(make_swept_wire([
            (-27.0, sy_d, -22.0),
            (-25.8, sy_d * 0.95, -19.5),
            (PDB_X - 0.5, sy_d * 0.92, -16.5),
        ], 0.95))
    reg.add_part(
        elec_group, "Harness_Dock_To_PDB", Part.makeCompound(dock_leads),
        zh_name="底腹充电基站双触点至 BC-2 配电板 16AWG 硅胶充电线束", subsystem="power", material="PC_ABS_ORANGE",
        mount="实拍对标luoboyi_04，将底部双充电基站触点焊柱经阻燃硅胶线接入BC-2 IP2369 45W快充回路",
        spec_anchor="power_bms", explode=(-26, 0, -22), is_outer_shell=False,
        ref_ids=["REF-04", "REF-20"], joint_type="harness_routed",
        mating_targets=["Dock_Charging_Contacts_Bottom", "PDB_Carrier_Board"],
        start_connector="Dock_Charging_Contacts_Bottom", end_connector="PDB_Carrier_Board"
    )

    # 5d-4. PDB GIM Port -> Head Neck Yaw Gimbal Motor Harness!
    gim_wire = make_swept_wire([
        (PDB_X + 2.5, -22.0, 0.0),
        (-16.0, -18.0, 14.0),
        (-8.0, -12.0, 26.0),
        (-4.0, -8.0, 32.5),
        (-2.0, -6.0, NECK_Z - 1.5),
    ], 0.80)
    reg.add_part(
        elec_group, "Harness_PDB_To_Neck_Motor", gim_wire,
        zh_name="BC-2 GIM 口至颈部云台转头电机 4 芯电源+RS485 线束", subsystem="electronics", material="SILICONE_WIRE",
        mount="从BC-2右侧GIM排座引出，沿上脊内侧穿颈护套边缘直连颈部中空轴云台无刷电机尾驱",
        spec_anchor="gimbal_cam", explode=(-8, -14, 24), is_outer_shell=False,
        ref_ids=["REF-19", "REF-04"], joint_type="harness_routed",
        mating_targets=["Conn_PDB_GH125_UART", "Head_Neck_Gimbal_Motor"],
        start_connector="Conn_PDB_GH125_UART", end_connector="Head_Neck_Gimbal_Motor"
    )

    # 5e. 4-Wire Twisted RS485 Control Bus Harness (Conn_PDB_GH125_UART -> Head Compute_Mainboard_X5 via Neck Bore!)
    uart_wire = make_swept_wire([
        (PDB_X + 2.5, 22.0, 0.0),
        (-16.0, 18.0, 14.0),
        (-6.0, 8.0, 30.0),
        (1.0, 2.0, NECK_Z + 4.0),
        (1.0, 2.0, NECK_Z + 20.0),
        (-8.0, 12.0, NECK_Z + HEAD_EYE_Z_LOCAL - 3.0),
    ], 0.75)
    reg.add_part(
        elec_group, "Harness_UART_Signal_Bus", uart_wire,
        zh_name="4 芯绞合 3Mbps RS485 关节控制总线 (穿颈通头部 X5)", subsystem="electronics", material="SILICONE_WIRE",
        mount="两端压接JST GHR-04V-S带锁扣插头，从BC-2穿颈直连头部X5主控板下发7路电机力矩指令",
        spec_anchor="compute_elec", explode=(0, 14, 24), is_outer_shell=False,
        ref_ids=["REF-19", "REF-04", "REF-09"], joint_type="harness_routed",
        mating_targets=["Conn_PDB_GH125_UART", "Conn_Main_GH125_UART"],
        start_connector="Conn_PDB_GH125_UART", end_connector="Conn_Main_GH125_UART"
    )

    # ==================== 7. ANTI-CHAFE SILICONE GROMMETS & WATERPROOF PARTING O-RING (REF-27 & REF-07) ====================
    grommet_neck = build_cable_grommet(od=20.4, id_=11.6, height=6.5, origin=(0.0, 0.0, 31.8), axis=(0, 0, 1))
    reg.add_part(
        frame_group, "Grommet_Neck_Coax", grommet_neck,
        zh_name="颈部中空轴云台排线硅胶防磨护套 (Shore 60A / Ø20.4×Ø11.6)", subsystem="chassis", material="SILICONE_SEAL",
        mount="嵌装于主骨架顶座Ø20mm颈孔与云台电机中空轴接口，防止±298°连续旋转割伤16P同轴FPC",
        spec_anchor="gimbal_cam", explode=(0, 0, 18), is_outer_shell=False,
        ref_ids=["REF-27", "REF-07"], joint_type="elastomer_seal",
        mating_targets=["Main_Structural_Frame", "Head_Neck_Gimbal_Motor"]
    )

    for label, sign in [("Left", 1), ("Right", -1)]:
        gr_hip = build_cable_grommet(od=8.0, id_=4.8, height=5.0, origin=(-21.0, sign * 33.0, 10.0), axis=(0, sign, 0))
        reg.add_part(
            frame_group, f"Grommet_Torso_Hip_{label}", gr_hip,
            zh_name=f"{'左' if sign > 0 else '右'}髋电机出线孔防磨防尘硅胶护套", subsystem="chassis", material="SILICONE_SEAL",
            mount="卡入主骨架两侧墙过线孔（X=-21,Y=±34,Z=10），消除电机三相线与PA6-GF30玻纤壁摩擦并防进尘",
            spec_anchor="locomotion", explode=(0, sign * 18, 6), is_outer_shell=False,
            ref_ids=["REF-27", "REF-08"], joint_type="elastomer_seal",
            mating_targets=["Main_Structural_Frame"]
        )

    torso_oring = build_rect_oring((TORSO_SPLIT_X, 0.0, 0.0), TORSO_W - 5.5, TORSO_H - 5.5, plane="YZ", cord_r=0.55, corner_r=10.0)
    reg.add_part(
        shells_group, "Torso_Parting_ORing_Seal", torso_oring,
        zh_name="机身前后壳合模止口防水 O 形密封圈 (Parker CS 1.1mm)", subsystem="chassis", material="SILICONE_SEAL",
        mount="嵌装于前后壳X=-22mm止口槽内（静态压缩率22%），与8×M2合模螺钉协同防泼溅进灰",
        spec_anchor="chassis", explode=(-22, 0, 0), is_outer_shell=False,
        ref_ids=["REF-27", "REF-05"], joint_type="elastomer_seal",
        mating_targets=["Front_Torso_Shell", "Rear_Service_Cover"]
    )
