"""
Mondo Robotics Beni 4K Camera Robot (Model LZA5211 / Platform LZ100)
Engineering-Prototype Single Source of Truth Parametric Dimensions & Material Library
(Units: mm, kg, rad, MPa, g/cm^3)

Primary datums locked to verified sources:
- Official kinematics & link frames: Mondo-Robotics/Open-Beni (beni.urdf / beni.xml)
- Official exterior & accessory specs: mondorobotics.com (166x215x218 mm, 1.8 kg, wheels Ø80/Ø100, battery 63x51x75 mm / 267g)
- FCC 2BXIE-LZA5211 factory drawings: ID label 60.2x36.4 mm, Wi-Fi FPC 30.1x10.1x0.13 mm + 65mm RF1.13,
  BT trace 14.40x5.21 mm, UWB brass monopole Ø2.5x7.0 mm
- Community reverse-engineering: k5njm/open_ineb (Sunrise X5, A350, OV50H, 2x SC035HGS 60.07 mm baseline,
  7x Cortex-M ESCs, IP2369 45W PD, NB401 STM32 BMS, MKSemi UWB, AW88166 + MD20N speaker)
- Physical teardown: YouTube kpopRC Ds3sKpndzTA (central twin belt-drive hip motors, coaxial outrunner knee motors,
  spring-loaded leg linkage, BC-2 E466435 PDB with 9-pin blade connector, twin wide FPC channels)
- Reference DFM/DFA Shell Benchmark: 底壳_1112.stp / 上盖_1112.stp (wall 2.0-2.5 mm, ribs 1.2-1.5 mm,
  lip-and-groove 0.8-1.0 mm, M2 OD3.2x4.0-4.8 mm knurled brass heat-set inserts, counterbored pull-through bosses)
"""

import math
import kinematics as K

# Coordinate Convention (FreeCAD Z-up, Robot +X = Forward, +Y = Left, +Z = Up)
# Origin (0, 0, 0) = base_link hip-axis centerline origin.
BASE_STAND_Z = 110.0

# ==================== DFM / DFA ENGINEERING PROTOTYPE STANDARDS ====================
# Derived directly from reference shells (底壳_1112.stp / 上盖_1112.stp) & SLA/MJF/CNC best practices
SHELL_WALL = 2.2           # Outer shell wall thickness (PC+ABS / SLA Tough Resin / PA12-MJF)
FRAME_WALL = 3.0           # Inner load-bearing skeleton wall thickness (PA6-GF30)
RIB_THICK = 1.4            # Strengthening rib thickness (~60% of outer wall to avoid sink/warp)
LIP_THICK = 1.0            # Shell-to-shell step lip (止口) radial wall thickness
LIP_DEPTH = 1.8            # Shell-to-shell step lip overlap depth
FIT_CLEARANCE = 0.20       # 3D-print (SLA/MJF) & injection assembly clearance

# Standardized 4-Tier Fastener & Knurled Brass Heat-Set Insert Specs (mm)
# Tier 1: Primary Structural & Drivetrain (M2.5 ISO 4762 SHCS)
M25_SCREW_D = 2.5
M25_CLEAR_D = 2.8          # Clearance hole
M25_CBORE_D = 5.2          # Counterbore for SHCS head (Ø4.5 head + clearance)
M25_HEAD_D  = 4.5
M25_HEAD_H  = 2.2
M25_INS_OD  = 3.8          # Knurled brass insert OD (M2.5x4.5xOD3.8)
M25_INS_HOLE_D = 3.5       # Plastic boss pilot hole for heat-set press-in
M25_INS_L   = 4.5
M25_BOSS_OD = 6.8          # Boss outer diameter (>= 1.5 mm wall around insert)

# Tier 2: Enclosures & Major PCBs (M2 ISO 7380 BHCS / ISO 4762, exact match to 底壳_1112 Ø3.2 inserts!)
M2_SCREW_D  = 2.0
M2_CLEAR_D  = 2.3          # Clearance hole
M2_CBORE_D  = 4.4          # Counterbore (matches 底壳_1112 Ø4.4 mm!)
M2_HEAD_D   = 3.8
M2_HEAD_H   = 1.6
M2_INS_OD   = 3.2          # Knurled brass insert OD (exact match to 底壳_1112 9x Ø3.2x4.8!)
M2_INS_HOLE_D = 3.0
M2_INS_L    = 4.0
M2_BOSS_OD  = 5.8          # Boss outer diameter (matches 底壳_1112 Ø5.0-6.0 mm!)

# Tier 3: Micro-Optics / LED / ESC Sub-Boards (M1.6, exact match to 底壳_1112 Ø1.36 pilot holes!)
M16_SCREW_D = 1.6
M16_PILOT_D = 1.36         # Direct thread-forming / micro-insert pilot hole
M16_HEAD_D  = 3.0
M16_HEAD_H  = 1.2
M16_BOSS_OD = 3.6          # Exact match to 上盖_1112 Ø3.5 mm micro-bosses!

# Tier 4: External MakerWorld Head Ear & Action Cam Mounts (M4)
M4_INS_OD   = 6.0
M4_INS_ID   = 3.3
M4_INS_L    = 6.0
M4_BOSS_OD  = 9.6

# ==================== 1. TORSO / BASE LINK ENVELOPE ====================
TORSO_X_MIN = -82.0
TORSO_X_MAX = 68.0
TORSO_LEN = TORSO_X_MAX - TORSO_X_MIN  # 150.0 mm
TORSO_W = 86.0          # Total outer body width between hip boss faces (Y = ±43 mm)
TORSO_H = 78.0          # Z from -39.0 to +39.0 mm
TORSO_SPLIT_X = -22.0   # X plane where Front_Torso_Shell meets Rear_Service_Cover via step lip

# ==================== 2. FRONT STEREO OBSTACLE AVOIDANCE ====================
STEREO_X = 67.0
STEREO_BASELINE = 60.07
STEREO_Y = STEREO_BASELINE / 2.0  # ±30.035 mm
STEREO_Z = -16.0                  # Matches beni.xml depth_front Z = -0.016 m
STEREO_LENS_OD = 12.6
STEREO_BAR_LEN = 74.0
STEREO_BAR_W = 11.0
STEREO_BAR_H = 14.0

# ==================== 3. REMOVABLE 4S SMART BATTERY PACK ====================
BAT_L = 51.0            # Along X (depth)
BAT_W = 63.0            # Along Y (width)
BAT_H = 75.0            # Along Z (height)
BAT_X_CENTER = -56.0    # Rear bay center X: spans [-81.5, -30.5]
BAT_Z_CENTER = 2.0      # Spans [-35.5, +39.5]
CELL_18650_D = 18.6
CELL_18650_H = 65.2
FCC_LABEL_H = 60.2
FCC_LABEL_W = 36.4

# ==================== 4. INTERNAL ELECTRONICS STACK ====================
from datum_board import PDB_X,PDB_T,PDB_MOUNTS,PDB_W,PDB_H,PDB_Z_CENTER,PDB_MIN

MAIN_PCB_L = 58.0       # Along X: spans [4.0, 62.0]
MAIN_PCB_W = 66.0       # Along Y: spans [-33.0, +33.0]
MAIN_PCB_T = 1.6
MAIN_PCB_Z = 16.0       # Horizontal upper deck inside torso, fixed to 4 M2 brass standoffs

# FCC Verified Antennas (Exact mm)
WIFI_ANT_L = 30.1       # INPAQ WA-F-LB-02-403 (2x MIMO)
WIFI_ANT_W = 10.1
WIFI_ANT_T = 0.25
WIFI_COAX_LEN = 65.0
BT_ANT_L = 14.40        # On-board FR4 trace
BT_ANT_W = 5.21
UWB_ANT_H = 7.00        # INPAQ WAG-M-UWB-00-001 brass monopole
UWB_ANT_ROD_D = 2.00
UWB_ANT_FLANGE_D = 2.50
UWB_ANT_FLANGE_H = 0.50
UWB_ANT_PIN_D = 1.00
UWB_ANT_PIN_H = 1.50

# ==================== 5. HEAD & GIMBAL ASSEMBLY ====================
NECK_Z = 36.9
NECK_MOTOR_D = 42.0
NECK_MOTOR_H = 16.0
HEAD_EYE_RADIUS = 23.0
HEAD_EYE_OFFSET_Y = 34.5
HEAD_EYE_Z_LOCAL = 34.0
HEAD_SPLIT_Z_LOCAL = 34.0  # Upper / Lower head shell parting plane with lip-and-groove!
HEAD_LEN = 88.0
HEAD_LENS_W = 20.0
HEAD_LENS_H = 18.0
EAR_MOUNT_X_LOCAL = -22.0
EAR_MOUNT_Y_LOCAL = 46.0
EAR_MOUNT_Z_LOCAL = 36.0

# ==================== 6. 7-DOF WHEELED-LEGGED KINEMATICS (EXACT URDF) ====================
HIP_Y = 48.0            # L1 at (0, +48, 0), R1 at (0, -48, 0)
THIGH_L_X = -K.L1
THIGH_L_Y = 24.0
SHIN_L_Y = 8.0
SHIN_L_Z = -K.L2
WHEEL_CENTER_Y_OFF = 13.0  # Total wheel track = 2*(48+24+8+13) = 186.0 mm

L1_STAND_RAD = K.STAND_HIP
L2_STAND_RAD = K.STAND_KNEE

CENTRAL_HIP_MOTOR_D = 28.0
CENTRAL_HIP_MOTOR_L = 18.0
HIP_MOTOR_X, HIP_MOTOR_Z = K.DRIVE.axis
HIP_PINION_D = K.DRIVE.small * 2
HIP_DRIVEN_PULLEY_D = K.DRIVE.large * 2
HIP_DRIVEN_PULLEY_W = 7.0
HIP_BELT_Y_IN = K.BELT_ORIGIN
HIP_BEARING_OD = 52.0
HIP_BEARING_ID = 40.0
HIP_BEARING_W = 7.0
KNEE_MOTOR_OD = 44.0
KNEE_MOTOR_W = 14.0
KNEE_CRANK_X, KNEE_CRANK_Z = K.REST.input_pin
KNEE_ROCKER_SHIN_X, KNEE_ROCKER_SHIN_Z = K.ARM
KNEE_PUSHROD_Y_THIGH = K.PIN_Y
WHEEL_MOTOR_OD = 44.0
WHEEL_MOTOR_W = 20.0

OV50H_SENSOR_W_MM = 9.83    # 1/1.3" CMOS active width (mm)
OV50H_SENSOR_H_MM = 7.37    # 1/1.3" CMOS active height (mm)
OV50H_DFOV_DEG = 155.0
OV50H_HFOV_DEG = 120.0
OV50H_F_STOP = 2.8
OV50H_RES_PX = (3840, 2160)

STD_WHEEL_D = 80.0
STD_WHEEL_W = 21.8
OFFROAD_WHEEL_D = 100.0
OFFROAD_WHEEL_W = 26.0

# ==================== 7. REAL STRUCTURAL ENGINEERING MATERIAL LIBRARY ====================
# Used directly inside FreeCAD objects (custom Material properties) AND CalculiX FEM solver!
# Units: density_g_cm3 (g/cm^3), E_MPa (Young's modulus), nu (Poisson's ratio), yield_MPa (Yield/Ultimate strength)
MATERIALS = {
    "AL_CURRENT": {"std_name":"Aluminium collector tab, candidate","density_g_cm3":2.7,"E_MPa":None,"yield_MPa":None,"nu":None,"process":"冲切、焊接"},
    "PET_SKIN": {"std_name":"PET outer sleeve, candidate","density_g_cm3":1.38,"E_MPa":None,"yield_MPa":None,"nu":None,"process":"套膜收缩，端口压边"},
    "NI_STEEL": {"std_name":"Nickel plated steel can, candidate","density_g_cm3":7.86,"E_MPa":None,"yield_MPa":None,"nu":None,"process":"拉深镀镍，环口卷封"},
    "CELL_PP": {"std_name":"Polyolefin spacer, candidate","density_g_cm3":0.93,"E_MPa":None,"yield_MPa":None,"nu":None,"process":"卷绕隔离，封口环压紧"},
    "MICA_PAPER": {"std_name":"Mica dielectric laminate, candidate","density_g_cm3":1.95,"E_MPa":None,"yield_MPa":None,"nu":None,"process":"裁片，避让泄压位"},
    "MICRO_PU": {"std_name":"Closed cell urethane foam, candidate","density_g_cm3":0.38,"E_MPa":None,"yield_MPa":None,"nu":None,"process":"压缩定位，背胶贴附"},
    "PPA_FRAME": {"std_name":"PPA PA6T/66-GF30, T2300EG6 density assumption","density_g_cm3":1.39,"E_MPa":None,"yield_MPa":None,"nu":None,"process":"玻纤增强聚酰胺精密模塑"},
    "PEEK_CONE": {"std_name":"PEEK film, APTIV 1000 density assumption","density_g_cm3":1.30,"E_MPa":None,"yield_MPa":None,"nu":None,"process":"聚醚醚酮薄膜热压成形"},
    "EPTFE": {"std_name":"Expanded PTFE vent membrane, candidate","density_g_cm3":0.68,"E_MPa":None,"yield_MPa":None,"nu":None,"process":"周向胶环贴合"},
    "BOARD_INK": {"std_name":"White legend ink, candidate","density_g_cm3":1.2,"E_MPa":None,"yield_MPa":None,"nu":None,"process":"丝网印刷与固化"},
    "SMD_EMITTER": {"std_name":"Diffused yellow green LED, candidate","density_g_cm3":1.78,"E_MPa":None,"yield_MPa":None,"nu":None,"process":"导电胶固晶，硅胶封装"},
    "POTTING_GEL": {"std_name":"Insulating silicone potting gel, candidate","density_g_cm3":1.27,"E_MPa":None,"yield_MPa":None,"nu":None,"process":"端子背面定量灌封"},
    "LCP_SOCKET": {"std_name":"Glass-filled liquid crystal polymer, candidate","density_g_cm3":1.68,"E_MPa":None,"yield_MPa":None,"nu":None,"process":"薄壁嵌件注塑"},
    "PC_ABS_WHITE": {
        "std_name": "PC+ABS (Cycoloy C2950 / SLA Tough Resin)",
        "density_g_cm3": 1.18, "E_MPa": 2400.0, "nu": 0.38, "yield_MPa": 55.0,
        "process": "SLA/MJF 3D打印 · 量产注塑",
    },
    "PA6_GF30": {
        "std_name": "PA6-GF30 (30% Glass-Filled Nylon Structural)",
        "density_g_cm3": 1.36, "E_MPa": 8500.0, "nu": 0.36, "yield_MPa": 130.0,
        "process": "SLS PA12-GF / CNC / 注塑",
    },
    "PC_ABS_CHARCOAL": {
        "std_name": "PA12 / PC-ABS Charcoal Armor",
        "density_g_cm3": 1.18, "E_MPa": 2200.0, "nu": 0.38, "yield_MPa": 50.0,
        "process": "FDM/MJF 打印 · 官方开源STL",
    },
    "PC_ABS_ORANGE": {
        "std_name": "PC+ABS Mondo Orange Accent",
        "density_g_cm3": 1.18, "E_MPa": 2400.0, "nu": 0.38, "yield_MPa": 55.0,
        "process": "SLA/FDM 打印 · 注塑",
    },
    "ALU_6061": {
        "std_name": "Aluminum 6061-T6 (Anodized Structural)",
        "density_g_cm3": 2.70, "E_MPa": 68900.0, "nu": 0.33, "yield_MPa": 276.0,
        "process": "CNC 3/5 轴精密加工",
    },
    "GROMMET": {
        "std_name": "Black silicone, design assumption",
        "density_g_cm3": 1.18, "E_MPa": 4.0, "nu": 0.49, "yield_MPa": 6.0,
        "process": "模压",
    },
    "PA6_NATURAL": {
        "std_name": "Natural PA6 GF30, design assumption",
        "density_g_cm3": 1.36, "E_MPa": 8500.0, "nu": 0.33, "yield_MPa": 130.0,
        "process": "注塑",
    },
    "SPRING_WIRE": {
        "std_name": "Tempered spring wire, design assumption",
        "density_g_cm3": 7.85, "E_MPa": 205000.0, "nu": 0.30, "yield_MPa": 1200.0,
        "process": "冷卷、去应力与表面处理",
    },
    "BLACK_ALU": {
        "std_name": "Black-anodized aluminum 6061-T6",
        "density_g_cm3": 2.70, "E_MPa": 68900.0, "nu": 0.33, "yield_MPa": 276.0,
        "process": "铣削与黑色阳极氧化",
    },
    "STEEL_BEARING": {
        "std_name": "304 Stainless Steel / GCr15 Bearing Steel",
        "density_g_cm3": 7.85, "E_MPa": 200000.0, "nu": 0.30, "yield_MPa": 520.0,
        "process": "标准外购 OTS (ISO 4762/7380)",
    },
    "COPPER_COIL": {
        "std_name": "C11000 Copper Winding & Stator Stack",
        "density_g_cm3": 8.40, "E_MPa": 115000.0, "nu": 0.34, "yield_MPa": 210.0,
        "process": "定制电机绕组外购",
    },
    "BRASS": {
        "std_name": "H59 Free-Machining Brass (Inserts & Contacts)",
        "density_g_cm3": 8.50, "E_MPa": 100000.0, "nu": 0.34, "yield_MPa": 250.0,
        "process": "滚花热熔嵌件 / 精密车削外购",
    },
    "CU_ED": {"std_name":"Electrodeposited copper foil","density_g_cm3":8.96,"E_MPa":112000,"yield_MPa":70,"nu":0.31,"process":"层压及蚀刻"},
    "SAC305": {"std_name":"Sn96.5 Ag3 Cu0.5","density_g_cm3":7.38,"E_MPa":51000,"yield_MPa":31,"nu":0.31,"process":"印锡及回流焊"},
    "SMD_MLCC": {"std_name":"MLCC X7R","density_g_cm3":5.61,"E_MPa":116000,"yield_MPa":None,"nu":0.31,"process":"共烧及镀端"},
    "METAL_FILM": {"std_name":"Thick film chip resistor","density_g_cm3":3.65,"E_MPa":81000,"yield_MPa":None,"nu":0.31,"process":"丝网印刷及烧结"},
    "TIN_PLATE": {"std_name":"Ni barrier matte tin finish","density_g_cm3":7.3,"E_MPa":50000,"yield_MPa":15,"nu":0.31,"process":"镍底镀锡"},
    "ENIG": {"std_name":"Cu Ni Au plated landing","density_g_cm3":8.9,"E_MPa":108000,"yield_MPa":None,"nu":0.31,"process":"化镍浸金"},
    "SOLDER_BLACK": {"std_name":"LPI carbon black","density_g_cm3":1.44,"E_MPa":2800,"yield_MPa":None,"nu":.31,"process":"感光阻焊，局部选择涂覆"},
    "SOLDER_GREEN": {"std_name":"LPI satin green","density_g_cm3":1.44,"E_MPa":2800,"yield_MPa":None,"nu":0.31,"process":"网印曝光固化"},
    "PCB_GLASS": {"std_name":"Tg170 FR4 laminate","density_g_cm3":1.84,"E_MPa":21000,"yield_MPa":None,"nu":0.31,"process":"六层压合"},
    "FERRITE_MN": {"std_name":"Shielded power choke","density_g_cm3":4.42,"E_MPa":81000,"yield_MPa":None,"nu":0.31,"process":"模压绕组"},
    "TIM_PAD": {"std_name":"Dielectric thermal silicone","density_g_cm3":2.38,"E_MPa":3.5,"yield_MPa":None,"nu":0.31,"process":"背胶模切贴合"},
    "PCB_FR4": {
        "std_name": "FR-4 Tg170 Multilayer PCBA",
        "density_g_cm3": 2.15, "E_MPa": 18000.0, "nu": 0.18, "yield_MPa": 240.0,
        "process": "SMT 多层沉金 PCBA",
    },
    "LIION_CELL": {
        "std_name": "18650 wound core and absorbed electrolyte, bulk density estimate",
        "density_g_cm3": 2.37, "E_MPa": None, "nu": None, "yield_MPa": None,
        "process": "隔膜卷绕，电解液浸润",
    },
    "BOND_FILM": {
        "std_name":"Structural epoxy bond line, design assumption",
        "density_g_cm3":1.23, "E_MPa":None, "nu":None, "yield_MPa":None,
        "process":"定厚刮胶与定位固化",
    },
    "WINDING": {
        "std_name":"Enamelled copper conductor, design assumption",
        "density_g_cm3":8.96, "E_MPa":110000., "nu":.34, "yield_MPa":None,
        "process":"成形绕制、浸漆、去漆焊接",
    },
    "BLACK_OXIDE": {
        "std_name":"Blackened steel fasteners, design assumption",
        "density_g_cm3":7.85, "E_MPa":205000., "nu":.30, "yield_MPa":520.,
        "process":"冷镦、滚丝、发黑",
    },
    "INDEX_INK": {
        "std_name":"Pigmented pad-print ink, design assumption",
        "density_g_cm3":1.15, "E_MPa":None, "nu":None, "yield_MPa":None,
        "process":"移印",
    },
    "RUBBER_TIRE": {
        "std_name":"Carbon-black filled vulcanised rubber, design assumption",
        "density_g_cm3":1.12, "E_MPa":None, "nu":.49, "yield_MPa":None,
        "process":"模压硫化",
    },
    "OPTICAL_GLASS": {
        "std_name": "AR-Coated Optical Crown Glass",
        "density_g_cm3": 2.50, "E_MPa": 70000.0, "nu": 0.22, "yield_MPa": 80.0,
        "process": "光学冷加工 + AA 对准",
    },
    "JACKET_GRAY": {"std_name":"ETFE 石墨灰","density_g_cm3":1.72,"E_MPa":980,"yield_MPa":None,"nu":0.42,"process":"多股铜芯挤出绝缘" },
    "JACKET_INK": {"std_name":"ETFE 碳黑","density_g_cm3":1.72,"E_MPa":980,"yield_MPa":None,"nu":0.42,"process":"多股铜芯挤出绝缘" },
    "JACKET_RED": {"std_name":"ETFE 朱红","density_g_cm3":1.72,"E_MPa":980,"yield_MPa":None,"nu":0.42,"process":"多股铜芯挤出绝缘" },
    "JACKET_TEAL": {"std_name":"ETFE 湖蓝","density_g_cm3":1.72,"E_MPa":980,"yield_MPa":None,"nu":0.42,"process":"多股铜芯挤出绝缘" },
    "JACKET_PEARL": {"std_name":"ETFE 米白","density_g_cm3":1.72,"E_MPa":980,"yield_MPa":None,"nu":0.42,"process":"多股铜芯挤出绝缘" },
    "SILICONE_WIRE": {
        "std_name": "Tinned Copper Silicone Harness",
        "density_g_cm3": 2.10, "E_MPa": 1500.0, "nu": 0.40, "yield_MPa": 40.0,
        "process": "定制线束加工",
    },
    "PI_ROLL_FILM": {
        "std_name": "Unshielded polyimide cover film",
        "density_g_cm3": 1.42, "E_MPa": 2760.0, "nu": .34, "yield_MPa": 69.0,
        "process": "动态段等厚绝缘膜，圆弧端补强",
        "source": "https://www.dupont.com/content/dam/electronics/amer/us/en/electronics/public/documents/en/EI-10206-Kapton-HN-Data-Sheet.pdf",
    },
    "FPC_POLYIMIDE": {
        "std_name": "EMI-Shielded Polyimide FPC",
        "density_g_cm3": 1.50, "E_MPa": 3200.0, "nu": 0.35, "yield_MPa": 90.0,
        "process": "挠性电路板加工",
    },
    "TIMING_BELT": {
        "std_name": "Neoprene Fiberglass-Cord Timing Belt",
        "density_g_cm3": 1.20, "E_MPa": 1800.0, "nu": 0.42, "yield_MPa": 65.0,
        "process": "标准同步带外购",
    },
    "LED_EYE_EMISSIVE": {
        "std_name": "Milky Diffuser Polycarbonate (Optical PC)",
        "density_g_cm3": 1.20, "E_MPa": 2300.0, "nu": 0.38, "yield_MPa": 60.0,
        "process": "光学扩散注塑 / 磨砂树脂",
    },
    "NICKEL_STRIP": {
        "std_name": "Pure Nickel 200 (0.15 mm Battery Busbar Strip)",
        "density_g_cm3": 8.89, "E_MPa": 204000.0, "nu": 0.31, "yield_MPa": 148.0,
        "process": "冲压镍带 + 精密点焊",
    },
    "INSULATOR_GREEN": {
        "std_name": "Vulcanized fibre electrical insulation (0.25 mm)",
        "density_g_cm3": 1.35, "E_MPa": 3000.0, "nu": 0.35, "yield_MPa": 55.0,
        "process": "模切自粘绝缘垫片",
    },
    "IC_PACKAGE": {
        "std_name": "Epoxy Mold Compound (QFN / BGA / SOT IC Package)",
        "density_g_cm3": 1.95, "E_MPa": 16000.0, "nu": 0.25, "yield_MPa": 120.0,
        "process": "SMT 芯片封装",
    },
    "CONN_IVORY": {
        "std_name": "PA9T UL94V-0 High-Temp Connector Housing (JST/Hirose)",
        "density_g_cm3": 1.42, "E_MPa": 6500.0, "nu": 0.36, "yield_MPa": 95.0,
        "process": "精密连接器注塑 (JST/Hirose)",
    },
    "CONN_YELLOW": {
        "std_name": "PA66 UL94V-0 High-Current Power Plug (Amass XT30)",
        "density_g_cm3": 1.14, "E_MPa": 3200.0, "nu": 0.38, "yield_MPa": 75.0,
        "process": "大电流连接器注塑 (Amass XT30)",
    },
    "SILICONE_SEAL": {
        "std_name": "Shore 60A Silicone / NBR70 Gasket & Grommet",
        "density_g_cm3": 1.22, "E_MPa": 12.0, "nu": 0.48, "yield_MPa": 10.0,
        "process": "硅胶模压密封圈 / 防磨护套",
    },
    "SILICON_STEEL": {
        "std_name": "0.20 mm Laminated Electrical Silicon Steel (Stator)",
        "density_g_cm3": 7.65, "E_MPa": 195000.0, "nu": 0.29, "yield_MPa": 380.0,
        "process": "硅钢片叠压定子铁芯",
    },
    "MAGNET_N52": {
        "std_name": "Ni-Cu-Ni Plated NdFeB N52SH Arc Magnet",
        "density_g_cm3": 7.50, "E_MPa": 160000.0, "nu": 0.24, "yield_MPa": 80.0,
        "process": "烧结钕铁硼瓦形磁钢",
    },
}

# Backwards-compatible density lookup (kg/mm^3 = g/cm^3 * 1e-6)
DENSITY = {k: v["density_g_cm3"] * 1e-6 for k, v in MATERIALS.items()}

# Target performance limits
PERF = {
    "max_speed_mps": 8.0,
    "max_jump_m": 0.250,
    "step_height_m": 0.15,
    "obstacle_height_m": 0.20,
    "total_mass_kg": 1.80,
    "hip_torque_nm": 1.375,
    "knee_torque_nm": 3.60,
    "wheel_torque_nm": 0.60,
    "head_yaw_limit_rad": 5.20,
    "camera_fov_deg": 155.0,
}
