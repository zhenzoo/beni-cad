import os
import sys
import json
import math

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAD_DIR = os.path.join(ROOT, "cad")
MFG_DIR = os.path.join(CAD_DIR, "mfg_parts")
MODEL_DIR = os.path.join(ROOT, "web", "assets", "models")
os.makedirs(MODEL_DIR, exist_ok=True)
os.makedirs(MFG_DIR, exist_ok=True)
if CAD_DIR not in sys.path:
    sys.path.insert(0, CAD_DIR)

import FreeCAD as App
import Part
import Import

from params import *
from pcb_lib import PcbLayerCatalog
from mod_chassis import build_chassis
from mod_electronics import build_electronics
from mod_head import build_head
from mod_legs import build_hip_drive_in_base, build_leg_side


CMF_PALETTE = {
    "SOLDER_BLACK": {"label":"机身配电板黑色油墨","hex":"#212020","roughness":.328,"metalness":.063},
    "AL_CURRENT": {"label":"铝集流片","hex":"#bdbcbc","roughness":0.267,"metalness":0.882},
    "PET_SKIN": {"label":"钴蓝 PET 电芯绝缘套膜","hex":"#1d61bf","roughness":0.336,"metalness":0.008},
    "NI_STEEL": {"label":"镀镍拉深钢壳","hex":"#b1b7bc","roughness":0.204,"metalness":0.932},
    "CELL_PP": {"label":"聚烯烃绝缘隔离层","hex":"#f0eacf","roughness":0.62,"metalness":0.003},
    "MICA_PAPER": {"label":"云母复合隔热片","hex":"#c0b7a3","roughness":0.715,"metalness":0.009},
    "MICRO_PU": {"label":"闭孔缓冲泡棉","hex":"#454a50","roughness":0.713,"metalness":0.006},
    "PPA_FRAME": {"label":"扬声器 PPA 盆架","hex":"#24272a","roughness":0.41,"metalness":0.01},
    "PEEK_CONE": {"label":"PEEK 音膜","hex":"#35373b","roughness":0.272,"metalness":0.025},
    "EPTFE": {"label":"膨体聚四氟乙烯膜","hex":"#ededed","roughness":0.77,"metalness":0.01},
    "BOARD_INK": {"label":"白色阻焊标识","hex":"#edeada","roughness":0.485,"metalness":0.002},
    "SMD_EMITTER": {"label":"黄绿色发光芯片","hex":"#cae54a","roughness":0.28,"metalness":0.004},
    "POTTING_GEL": {"label":"硅胶局部包封","hex":"#3f4149","roughness":0.398,"metalness":0.008},
    "LCP_SOCKET": {"label":"玻纤增强 LCP","hex":"#26272f","roughness":0.348,"metalness":0.023},
    "SPRING_WIRE": {"label": "回火弹簧钢", "hex": "#747675", "roughness": 0.23, "metalness": 0.84},
    "BLACK_ALU": {"label": "黑色阳极氧化铝", "hex": "#292c32", "roughness": 0.32, "metalness": 0.67},
    "GROMMET": {"label": "黑色弹性护线套", "hex": "#212426", "roughness": 0.66, "metalness": 0.02},
    "PA6_NATURAL": {"label": "白色增强尼龙", "hex": "#e8e7e2", "roughness": 0.43, "metalness": 0.02},
    "PC_ABS_WHITE":     {"label": "细腻磨砂白 PC+ABS / SLA韧性树脂",  "hex": "#eceef1", "roughness": 0.48, "metalness": 0.04},
    "PA6_GF30":         {"label": "PA6-GF30 30%玻纤增强尼龙骨架",     "hex": "#cfd5dc", "roughness": 0.58, "metalness": 0.06},
    "PC_ABS_CHARCOAL":  {"label": "炭黑高韧 PA12/PC-ABS 护甲",        "hex": "#23272e", "roughness": 0.56, "metalness": 0.08},
    "PC_ABS_ORANGE":    {"label": "Mondo 活力橙红 PC+ABS",           "hex": "#e84a27", "roughness": 0.36, "metalness": 0.06},
    "ALU_6061":         {"label": "6061-T6 喷砂阳极氧化铝合金 (CNC)", "hex": "#c8ced6", "roughness": 0.30, "metalness": 0.82},
    "STEEL_BEARING":    {"label": "304 不锈钢紧固件 / GCr15 轴承钢",  "hex": "#aeb6bf", "roughness": 0.22, "metalness": 0.92},
    "COPPER_COIL":      {"label": "高纯度漆包紫铜绕组",               "hex": "#c86d3b", "roughness": 0.28, "metalness": 0.88},
    "BRASS":            {"label": "H59 滚花热熔黄铜螺母 / 镀金触点",  "hex": "#d4a63a", "roughness": 0.24, "metalness": 0.90},
    "PCB_FR4":          {"label": "阻焊绿/深蓝多层沉金 FR-4 PCBA",    "hex": "#0f6e49", "roughness": 0.38, "metalness": 0.20},
    "LIION_CELL":       {"label": "18650 浸液卷芯等效体",   "hex": "#715648", "roughness": 0.32, "metalness": 0.18},
    "CU_ED": {"label":"电解铜箔","hex":"#be6839","roughness":0.314,"metalness":0.88},
    "SAC305": {"label":"无铅焊料","hex":"#a9afb2","roughness":0.294,"metalness":0.864},
    "SMD_MLCC": {"label":"叠层陶瓷","hex":"#b5996c","roughness":0.314,"metalness":0.024},
    "METAL_FILM": {"label":"厚膜电阻","hex":"#242326","roughness":0.539,"metalness":0.133},
    "TIN_PLATE": {"label":"镀锡端头","hex":"#b7b9b9","roughness":0.261,"metalness":0.878},
    "ENIG": {"label":"沉金焊盘","hex":"#dca451","roughness":0.291,"metalness":0.905},
    "SOLDER_GREEN": {"label":"感光阻焊油墨","hex":"#08543d","roughness":0.353,"metalness":0.032},
    "PCB_GLASS": {"label":"玻璃纤维环氧板","hex":"#a29e61","roughness":0.511,"metalness":0.058},
    "FERRITE_MN": {"label":"屏蔽功率电感","hex":"#514d48","roughness":0.481,"metalness":0.15},
    "TIM_PAD": {"label":"绝缘导热垫","hex":"#627683","roughness":0.577,"metalness":0.018},
    "BOND_FILM":        {"label":"环氧胶层","hex":"#ab7652","roughness":0.42,"metalness":0.001},
    "WINDING":          {"label":"漆包紫铜绕组","hex":"#db7d42","roughness":0.235,"metalness":0.87},
    "BLACK_OXIDE":      {"label":"发黑钢螺钉","hex":"#29292c","roughness":0.30,"metalness":0.85},
    "INDEX_INK":        {"label":"红色移印油墨","hex":"#d93425","roughness":0.39,"metalness":0.001},
    "RUBBER_TIRE":      {"label":"深炭灰硫化橡胶","hex":"#38393c","roughness":0.56,"metalness":0.006},
    "OPTICAL_GLASS":    {"label": "多层防反射镀膜光学玻璃",           "hex": "#16243d", "roughness": 0.06, "metalness": 0.15},
    "JACKET_GRAY": {"label":"石墨灰 ETFE 线皮","hex":"#646978","roughness":0.48,"metalness":0.002},
    "JACKET_INK": {"label":"碳黑 ETFE 线皮","hex":"#151820","roughness":0.48,"metalness":0.002},
    "JACKET_RED": {"label":"朱红 ETFE 线皮","hex":"#b53528","roughness":0.48,"metalness":0.002},
    "JACKET_TEAL": {"label":"湖蓝 ETFE 线皮","hex":"#436d78","roughness":0.48,"metalness":0.002},
    "JACKET_PEARL": {"label":"米白 ETFE 线皮","hex":"#dedacf","roughness":0.48,"metalness":0.002},
    "SILICONE_WIRE":    {"label": "四芯绞合信号线束",                 "hex": "#1d8a7a", "roughness": 0.62, "metalness": 0.05},
    "FPC_POLYIMIDE":    {"label": "黑色 EMI 屏蔽聚酰亚胺 FPC",        "hex": "#1b1f26", "roughness": 0.38, "metalness": 0.18},
    "PI_ROLL_FILM":     {"label":"琥珀色绝缘覆盖膜","hex":"#693410","roughness":.376,"metalness":.025},
    "TIMING_BELT":      {"label": "氯丁橡胶玻璃纤维齿形同步带",       "hex": "#1c1f24", "roughness": 0.82, "metalness": 0.02},
    "LED_EYE_EMISSIVE": {"label": "乳白柔光 PC 扩散罩 (RGBW LED)",    "hex": "#e0f2fe", "roughness": 0.22, "metalness": 0.02, "emissive": "#7dd3fc"},
    "NICKEL_STRIP":     {"label": "0.15mm 纯镍电池点焊汇流片",        "hex": "#dce2e8", "roughness": 0.20, "metalness": 0.94},
    "INSULATOR_GREEN":  {"label": "0.25mm 青稞纸正极防短路绝缘垫圈",  "hex": "#1f8a4c", "roughness": 0.72, "metalness": 0.02},
    "IC_PACKAGE":       {"label": "环氧树脂 BGA/QFN/SOT 芯片封装",    "hex": "#191c22", "roughness": 0.42, "metalness": 0.12},
    "CONN_IVORY":       {"label": "PA9T UL94V-0 连接器壳体 (JST/ZIF)","hex": "#efe8d8", "roughness": 0.46, "metalness": 0.04},
    "CONN_YELLOW":      {"label": "Amass XT30 阻燃黄大电流壳体",      "hex": "#e5b812", "roughness": 0.42, "metalness": 0.05},
    "SILICONE_SEAL":    {"label": "Shore 60A 防水密封圈 / 防磨护套",  "hex": "#d94f2a", "roughness": 0.74, "metalness": 0.02},
    "SILICON_STEEL":    {"label": "0.20mm 叠压硅钢片定子铁芯",        "hex": "#646f7a", "roughness": 0.34, "metalness": 0.86},
    "MAGNET_N52":       {"label": "镀镍 N52SH 瓦形钕铁硼磁钢",        "hex": "#9aa4b0", "roughness": 0.22, "metalness": 0.92},
}

MFG_EXPORT_PARTS = {
    "Front_Torso_Shell", "Rear_Service_Cover", "Chest_Protection_Plate",
    "Main_Structural_Frame", "Central_Hip_Motor_Bracket", "Battery_Bay_Housing",
    "Hip_Bearing_Clamp_Left", "Head_Upper_Shell", "Head_Lower_Shell",
    "Thigh_Outer_Shell_Left", "Thigh_Service_Cover_Left", "Shin_Metal_Link_Left",
}


class PartRegistry:
    def __init__(self, doc):
        self.doc = doc
        self.items = []
        self.shapes = {}
        self.objs = {}

    def add_part(
        self,
        group,
        name,
        shape,
        zh_name,
        subsystem,
        material,
        mount,
        spec_anchor,
        explode=(0, 0, 0),
        is_outer_shell=False,
        ref_ids=None,
        joint_type=None,
        mating_targets=None,
        load_bearing=False,
        start_connector=None,
        end_connector=None,
    ):
        if shape is None or shape.isNull():
            raise RuntimeError(f"Null shape for {name}")
        shape.tessellate(1.0)
        obj = self.doc.addObject("Part::Feature", name)
        obj.Shape = shape
        obj.Label = name
        group.addObject(obj)

        mat_info = MATERIALS.get(material, MATERIALS["PC_ABS_WHITE"])
        pattern=name.startswith("Wheel_") and "_Tread_" in name
        if pattern:
            points,triangles=shape.tessellate(.023)
            bb=App.BoundBox()
            for point in points:
                bb.add(point)
        else:
            bb=shape.optimalBoundingBox(False,False)
        vol_mm3 = float(shape.Volume)
        dens_g_cm3 = float(mat_info["density_g_cm3"])
        mass_g = vol_mm3 * (dens_g_cm3 * 1e-3)
        cmf = CMF_PALETTE.get(material, CMF_PALETTE["PC_ABS_WHITE"])

        obj.addProperty("App::PropertyString", "MaterialKey", "Engineering", "Material library key").MaterialKey = material
        obj.addProperty("App::PropertyString", "MaterialName", "Engineering", "Standard engineering material").MaterialName = mat_info["std_name"]
        obj.addProperty("App::PropertyFloat", "Density_g_cm3", "Engineering", "Material density (g/cm^3)").Density_g_cm3 = dens_g_cm3
        if mat_info["E_MPa"] is not None:
            obj.addProperty("App::PropertyFloat", "YoungsModulus_MPa", "Engineering", "Young's modulus (MPa)").YoungsModulus_MPa = float(mat_info["E_MPa"])
        if mat_info["nu"] is not None:
            obj.addProperty("App::PropertyFloat", "PoissonRatio", "Engineering", "Poisson's ratio").PoissonRatio = float(mat_info["nu"])
        if mat_info["yield_MPa"] is not None:
            obj.addProperty("App::PropertyFloat", "YieldStrength_MPa", "Engineering", "Yield strength (MPa)").YieldStrength_MPa = float(mat_info["yield_MPa"])
        obj.addProperty("App::PropertyString", "MfgProcess", "Engineering", "Manufacturing process").MfgProcess = mat_info["process"]
        obj.addProperty("App::PropertyFloat", "Mass_g", "Engineering", "Computed CAD mass (g)").Mass_g = round(mass_g, 7)
        obj.addProperty("App::PropertyString", "FastenerInterface", "Engineering", "Assembly & fastening spec").FastenerInterface = mount
        obj.addProperty("App::PropertyString", "ReferenceIDs", "Engineering", "Verified reference_catalog.json IDs").ReferenceIDs = ",".join(ref_ids or [])
        obj.addProperty("App::PropertyString", "JointType", "Engineering", "Mechanical joint classification").JointType = joint_type or ""

        self.shapes[name] = shape
        self.objs[name] = obj
        rec = {
            "id": name,
            "zh_name": zh_name,
            "subsystem": subsystem,
            "material_key": material,
            "material_std": mat_info["std_name"],
            "density_g_cm3": dens_g_cm3,
            "E_MPa": mat_info["E_MPa"],
            "yield_MPa": mat_info["yield_MPa"],
            "mfg_process": mat_info["process"],
            "cmf": cmf,
            "mount": mount,
            "spec_anchor": spec_anchor,
            "explode": list(explode),
            "is_outer_shell": is_outer_shell,
            "parent_group": group.Name,
            "top_module": getattr(self, "group_to_module", {}).get(group.Name, group.Name),
            "dims_mm": [round(bb.XLength, 2), round(bb.YLength, 2), round(bb.ZLength, 2)],
            "bounds_method": "tessellation 0.023 mm" if pattern else "BRep optimal",
            "volume_mm3": round(vol_mm3, 6),
            "mass_g": round(mass_g, 7),
            "solid_count": len(shape.Solids),
            "face_count": len(shape.Faces),
            "valid": bool(shape.isValid()),
            "ref_ids": list(ref_ids) if ref_ids else [],
            "joint_type": joint_type,
            "mating_targets": list(mating_targets) if mating_targets else [],
            "load_bearing": bool(load_bearing),
        }
        if start_connector:
            rec["start_connector"] = start_connector
        if end_connector:
            rec["end_connector"] = end_connector
        self.items.append(rec)
        return obj


def main():
    doc = App.newDocument("Beni_4K_Engineering_Prototype_SSOT")
    reg = PartRegistry(doc)

    # Modular Independent-Disassembly Assembly Tree (8 Top-Level Removable Modules + Exact Open-Beni URDF Joint Frames!)
    root = doc.addObject("App::Part", "Beni_Root")

    mod_shells = doc.addObject("App::Part", "Mod_01_Main_Housing_Shells")
    mod_shells.Label = "Mod_01_Main_Housing_Shells"
    root.addObject(mod_shells)

    mod_battery = doc.addObject("App::Part", "Mod_02_Battery_Pack")
    mod_battery.Label = "Mod_02_Battery_Pack"
    root.addObject(mod_battery)

    mod_frame = doc.addObject("App::Part", "Mod_03_Chassis_Frame_And_Bay")
    mod_frame.Label = "Mod_03_Chassis_Frame_And_Bay"
    root.addObject(mod_frame)

    mod_elec = doc.addObject("App::Part", "Mod_04_Torso_Power_Electronics")
    mod_elec.Label = "Mod_04_Torso_Power_Electronics"
    root.addObject(mod_elec)

    mod_head = doc.addObject("App::Part", "Mod_05_Head_Gimbal_Module")
    mod_head.Label = "Mod_05_Head_Gimbal_Module"
    mod_head.Placement = App.Placement(App.Vector(0, 0, NECK_Z), App.Rotation())
    root.addObject(mod_head)

    mod_hip_motor = doc.addObject("App::Part", "Mod_06_Central_Hip_Motor_Module")
    mod_hip_motor.Label = "Mod_06_Central_Hip_Motor_Module"
    root.addObject(mod_hip_motor)

    mod_left_leg = doc.addObject("App::Part", "Mod_07_Left_Leg_Assembly")
    mod_left_leg.Label = "Mod_07_Left_Leg_Assembly"
    root.addObject(mod_left_leg)

    mod_right_leg = doc.addObject("App::Part", "Mod_08_Right_Leg_Assembly")
    mod_right_leg.Label = "Mod_08_Right_Leg_Assembly"
    root.addObject(mod_right_leg)

    rot_l1 = App.Rotation(App.Vector(0, -1, 0), math.degrees(L1_STAND_RAD))
    rot_l2 = App.Rotation(App.Vector(0, -1, 0), math.degrees(L2_STAND_RAD))

    l1_group = doc.addObject("App::Part", "Left_Thigh_L1")
    l1_group.Placement = App.Placement(App.Vector(0, HIP_Y, 0), rot_l1)
    mod_left_leg.addObject(l1_group)

    l2_group = doc.addObject("App::Part", "Left_Shin_L2")
    l2_group.Placement = App.Placement(App.Vector(THIGH_L_X, THIGH_L_Y, 0), rot_l2)
    l1_group.addObject(l2_group)

    lw_group = doc.addObject("App::Part", "Left_Wheel_LW")
    lw_group.Placement = App.Placement(App.Vector(0, SHIN_L_Y, SHIN_L_Z), App.Rotation())
    l2_group.addObject(lw_group)

    r1_group = doc.addObject("App::Part", "Right_Thigh_R1")
    r1_group.Placement = App.Placement(App.Vector(0, -HIP_Y, 0), rot_l1)
    mod_right_leg.addObject(r1_group)

    r2_group = doc.addObject("App::Part", "Right_Shin_R2")
    r2_group.Placement = App.Placement(App.Vector(THIGH_L_X, -THIGH_L_Y, 0), rot_l2)
    r1_group.addObject(r2_group)

    rw_group = doc.addObject("App::Part", "Right_Wheel_RW")
    rw_group.Placement = App.Placement(App.Vector(0, -SHIN_L_Y, SHIN_L_Z), App.Rotation())
    r2_group.addObject(rw_group)

    reg.group_to_module = {
        "Mod_01_Main_Housing_Shells": "Mod_01_Main_Housing_Shells",
        "Mod_02_Battery_Pack": "Mod_02_Battery_Pack",
        "Mod_03_Chassis_Frame_And_Bay": "Mod_03_Chassis_Frame_And_Bay",
        "Mod_04_Torso_Power_Electronics": "Mod_04_Torso_Power_Electronics",
        "Mod_05_Head_Gimbal_Module": "Mod_05_Head_Gimbal_Module",
        "Mod_06_Central_Hip_Motor_Module": "Mod_06_Central_Hip_Motor_Module",
        "Mod_07_Left_Leg_Assembly": "Mod_07_Left_Leg_Assembly",
        "Left_Thigh_L1": "Mod_07_Left_Leg_Assembly",
        "Left_Shin_L2": "Mod_07_Left_Leg_Assembly",
        "Left_Wheel_LW": "Mod_07_Left_Leg_Assembly",
        "Mod_08_Right_Leg_Assembly": "Mod_08_Right_Leg_Assembly",
        "Right_Thigh_R1": "Mod_08_Right_Leg_Assembly",
        "Right_Shin_R2": "Mod_08_Right_Leg_Assembly",
        "Right_Wheel_RW": "Mod_08_Right_Leg_Assembly",
    }

    import time
    t0 = time.time()
    # Build all 8 independent removable modules with synchronized multi-layer PCB catalog
    pcb_catalog = PcbLayerCatalog()
    build_chassis(reg, mod_shells, mod_frame, mod_hip_motor, mod_elec)
    print(f"[build_beni] chassis done ({time.time()-t0:.1f}s, {len(reg.items)} parts)", flush=True)
    build_electronics(reg, mod_elec, mod_battery, mod_frame, mod_shells, pcb_catalog)
    print(f"[build_beni] electronics+battery done ({time.time()-t0:.1f}s, {len(reg.items)} parts)", flush=True)
    build_hip_drive_in_base(reg, mod_hip_motor, mod_left_leg, mod_right_leg)
    print(f"[build_beni] hip_drive done ({time.time()-t0:.1f}s, {len(reg.items)} parts)", flush=True)
    build_head(reg, mod_head, pcb_catalog)
    print(f"[build_beni] head done ({time.time()-t0:.1f}s, {len(reg.items)} parts)", flush=True)
    build_leg_side(reg, l1_group, l2_group, lw_group, "Left", 1, pcb_catalog)
    build_leg_side(reg, r1_group, r2_group, rw_group, "Right", -1, pcb_catalog)
    print(f"[build_beni] legs done ({time.time()-t0:.1f}s, {len(reg.items)} parts)", flush=True)

    doc.recompute()

    invalid_parts = [i["id"] for i in reg.items if not i["valid"]]
    std_mass_g = sum(i["mass_g"] for i in reg.items if i["subsystem"] != "wheel_offroad")
    off_mass_g = sum(i["mass_g"] for i in reg.items if i["subsystem"] != "wheel_std")

    # Helper to transform any part into true world coordinates for cross-module interference auditing!
    world_cache = {}
    def world_shape(pname):
        if pname in world_cache:
            return world_cache[pname]
        obj = reg.objs[pname]
        sh = obj.Shape.copy()
        gpl = obj.getGlobalPlacement()
        parent_pl = gpl.multiply(obj.Placement.inverse())
        if not parent_pl.isIdentity():
            sh.transformShape(parent_pl.toMatrix(), True)
        world_cache[pname] = sh
        return sh

    # Key world-space mating interference spot checks (with exact AABB + distToShape pre-screen!)
    check_pairs = [
        ("Front_Torso_Shell", "Rear_Service_Cover"),
        ("Head_Upper_Shell", "Head_Lower_Shell"),
        ("Thigh_Outer_Shell_Left", "Thigh_Service_Cover_Left"),
        ("Battery_18650_Cell_1", "Battery_Pack_Housing"),
        ("Battery_18650_Cell_1", "Battery_18650_Cell_2"),
        ("Battery_Pack_Housing", "PDB_Carrier_Board"),
        ("Compute_Mainboard_X5", "Head_Upper_Shell"),
        ("Body_IMU_Adapter_Board", "Stereo_Vision_Bar"),
        ("Head_A350_ISP_Board", "Head_Lower_Shell"),
        ("Battery_QuickRelease_Latch", "Battery_Pack_Housing"),
        ("Battery_QuickRelease_Latch", "Battery_Bay_Housing"),
        ("Hip_Timing_Belt_Left", "Main_Structural_Frame"),
        ("Hip_Timing_Belt_Right", "Main_Structural_Frame"),
        ("Hip_Driven_Pulley_Left", "Main_Structural_Frame"),
        ("Hip_Driven_Pulley_Right", "Main_Structural_Frame"),
        ("Hip_Drive_Motor_Left", "Hip_Driven_Pulley_Left"),
        ("Hip_Drive_Motor_Right", "Hip_Driven_Pulley_Right"),
        ("Knee_Coaxial_Motor_Rotor_Left", "Hip_Driven_Pulley_Left"),
        ("Knee_Coaxial_Motor_Rotor_Right", "Hip_Driven_Pulley_Right"),
        ("Central_Hip_Motor_Bracket", "Stereo_Vision_Bar"),
        ("Shin_Metal_Link_Left", "Thigh_Outer_Shell_Left"),
        ("Shin_Metal_Link_Right", "Thigh_Outer_Shell_Right"),
    ]
    # Key world-space mating interference spot checks (exact face-AABB pre-screen + OCCT boolean common, avoiding slow B-spline distToShape!)
    face_bb_cache = {}
    def get_face_bbs(pname, shape):
        if pname not in face_bb_cache:
            face_bb_cache[pname] = [
                (f.BoundBox.XMin, f.BoundBox.XMax, f.BoundBox.YMin, f.BoundBox.YMax, f.BoundBox.ZMin, f.BoundBox.ZMax)
                for f in shape.Faces
            ]
        return face_bb_cache[pname]

    def has_face_bb_overlap(a, sa, b, sb, tol=0.02):
        # Filter faces against the OTHER solid's overall bbox first (O(Fa+Fb)), then compare active pairs
        ba, bb = sa.BoundBox, sb.BoundBox
        fa = [r for r in get_face_bbs(a, sa) if not (r[1] < bb.XMin - tol or r[0] > bb.XMax + tol or r[3] < bb.YMin - tol or r[2] > bb.YMax + tol or r[5] < bb.ZMin - tol or r[4] > bb.ZMax + tol)]
        if not fa:
            return False
        fb = [r for r in get_face_bbs(b, sb) if not (r[1] < ba.XMin - tol or r[0] > ba.XMax + tol or r[3] < ba.YMin - tol or r[2] > ba.YMax + tol or r[5] < ba.ZMin - tol or r[4] > ba.ZMax + tol)]
        if not fb:
            return False
        for ax0, ax1, ay0, ay1, az0, az1 in fa:
            for bx0, bx1, by0, by1, bz0, bz1 in fb:
                if not (ax1 < bx0 - tol or bx1 < ax0 - tol or ay1 < by0 - tol or by1 < ay0 - tol or az1 < bz0 - tol or bz1 < az0 - tol):
                    return True
        return False

    interferences = {}
    for a, b in check_pairs:
        if a in reg.objs and b in reg.objs:
            try:
                sa, sb = world_shape(a), world_shape(b)
                ba, bb = sa.BoundBox, sb.BoundBox
                if (ba.XMax < bb.XMin - 0.01 or bb.XMax < ba.XMin - 0.01 or
                    ba.YMax < bb.YMin - 0.01 or bb.YMax < ba.YMin - 0.01 or
                    ba.ZMax < bb.ZMin - 0.01 or bb.ZMax < ba.ZMin - 0.01):
                    interferences[f"{a}__vs__{b}"] = 0.0
                elif not has_face_bb_overlap(a, sa, b, sb) and not sa.isInside(sb.Solids[0].CenterOfMass, 0.05, True) and not sb.isInside(sa.Solids[0].CenterOfMass, 0.05, True):
                    interferences[f"{a}__vs__{b}"] = 0.0
                else:
                    t_ov = time.time()
                    print(f"[build_beni]   overlap check {a} ({len(sa.Faces)}f) vs {b} ({len(sb.Faces)}f)...", flush=True)
                    ov = sa.common(sb).Volume
                    interferences[f"{a}__vs__{b}"] = round(float(ov), 2)
                    print(f"[build_beni]     -> ov={interferences[f'{a}__vs__{b}']} mm3 ({time.time()-t_ov:.2f}s)", flush=True)
            except Exception as e:
                interferences[f"{a}__vs__{b}"] = f"err:{e}"
    print(f"[build_beni] interferences done ({time.time()-t0:.1f}s)", flush=True)

    fcstd_path = os.path.join(CAD_DIR, "beni_assembly.FCStd")
    step_path = os.path.join(CAD_DIR, "beni_assembly.step")
    glb_path = os.path.join(MODEL_DIR, "beni_full.glb")
    manifest_path = os.path.join(MODEL_DIR, "parts_manifest.json")
    pcb_layers_path = os.path.join(MODEL_DIR, "pcb_layers.json")

    doc.saveAs(fcstd_path)
    Import.export([root], step_path)

    # Single-pass smart GLB tessellation right before export (FCStd & STEP above stay 100% analytical B-Rep!)
    for item in reg.items:
        pid = item["id"]
        obj = doc.getObject(pid)
        if obj and hasattr(obj, "Shape"):
            if any(k in pid for k in ("Balls", "Spring", "ORing", "Fasteners", "Inserts", "Harness")):
                obj.Shape.tessellate(4.0)
            elif item.get("is_outer_shell") or "Board" in pid or "Battery_Pack" in pid:
                obj.Shape.tessellate(0.8)
            else:
                obj.Shape.tessellate(1.6)

    Import.export([root], glb_path)

    with open(pcb_layers_path, "w", encoding="utf-8") as f:
        json.dump(pcb_catalog.to_dict(), f, ensure_ascii=False, indent=2)

    # Export individual manufacturing-ready STEP files (SLA/MJF/CNC)
    mfg_files = []
    for pname in sorted(MFG_EXPORT_PARTS):
        if pname in reg.objs:
            out_stp = os.path.join(MFG_DIR, f"{pname}.step")
            Part.export([reg.objs[pname]], out_stp)
            mfg_files.append(f"cad/mfg_parts/{pname}.step")

    manifest = {
        "model": "Mondo Robotics Beni 4K (LZA5211) — Modular Engineering Prototype SSOT v3",
        "freecad_version": ".".join(App.Version()[:3]),
        "part_count": len(reg.items),
        "top_modules": [
            "Mod_01_Main_Housing_Shells",
            "Mod_02_Battery_Pack",
            "Mod_03_Chassis_Frame_And_Bay",
            "Mod_04_Torso_Power_Electronics",
            "Mod_05_Head_Gimbal_Module",
            "Mod_06_Central_Hip_Motor_Module",
            "Mod_07_Left_Leg_Assembly",
            "Mod_08_Right_Leg_Assembly",
        ],
        "invalid_parts": invalid_parts,
        "cad_mass_std_wheels_g": round(std_mass_g, 1),
        "cad_mass_offroad_wheels_g": round(off_mass_g, 1),
        "official_mass_g": 1800.0,
        "mfg_step_files": mfg_files,
        "joint_defaults": {
            "base_stand_z_mm": BASE_STAND_Z,
            "neck_z_mm": NECK_Z,
            "hip_y_mm": HIP_Y,
            "thigh_x_mm": THIGH_L_X,
            "thigh_y_mm": THIGH_L_Y,
            "shin_y_mm": SHIN_L_Y,
            "shin_z_mm": SHIN_L_Z,
            "l1_stand_rad": L1_STAND_RAD,
            "l2_stand_rad": L2_STAND_RAD,
            "std_wheel_r_mm": STD_WHEEL_D / 2.0,
            "offroad_wheel_r_mm": OFFROAD_WHEEL_D / 2.0,
        },
        "perf": PERF,
        "interference_checks_mm3": interferences,
        "parts": reg.items,
    }
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    # Inject native FreeCAD 1.1 GuiDocument.xml so all real parts open visible with CMF colors
    from apply_fcstd_gui import inject_gui_document
    gui_res = inject_gui_document(fcstd_path, manifest_path)

    print("BUILD_BENI_SUMMARY=" + json.dumps({
        "parts": len(reg.items),
        "invalid": invalid_parts,
        "mass_std_g": round(std_mass_g, 1),
        "mass_off_g": round(off_mass_g, 1),
        "fcstd_kb": round(os.path.getsize(fcstd_path) / 1024, 1),
        "step_kb": round(os.path.getsize(step_path) / 1024, 1),
        "glb_kb": round(os.path.getsize(glb_path) / 1024, 1),
        "mfg_steps": len(mfg_files),
        "gui_visible_parts": gui_res["visible_real_objects"],
        "interferences": interferences,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
