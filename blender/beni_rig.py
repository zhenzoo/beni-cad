"""
Shared Blender 4.5 LTS Rig, PBR Material Library & Asset Loader for Beni 4K Camera Robot.

Combines:
1. Official Mondo-Robotics/Open-Beni high-detail visual meshes (VIS_*_VIS.obj) + official baked PBR
   textures (beni_white.png, tex_beni_normal.png, tex_beni_orm.png, tex_beni_emissive.png) with exact
   MuJoCo refpos/refquat transforms into the 7-DOF kinematic tree.
2. True-to-hardware 151-part FreeCAD internal B-Rep assembly (web/assets/models/beni_full.glb) mapped
   onto the exact same 7-DOF kinematic joints (Base, Head_Yaw, L1/L2/LW, R1/R2/RW) with upgraded
   cinema-grade Principled BSDF materials.

Coordinate system: Blender Z-up, meters. Robot +X = Forward, +Y = Left, +Z = Up.
"""

import math
import os
import bpy
from mathutils import Vector, Quaternion, Euler, Matrix

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OPEN_BENI_DIR = os.path.join(REPO_ROOT, "reference", "repos", "Open-Beni", "assets", "beni_base")
OPEN_BENI_MESH_DIR = os.path.join(OPEN_BENI_DIR, "meshes")
OPEN_BENI_TEX_DIR = os.path.join(OPEN_BENI_DIR, "textures")
FREECAD_GLB = os.path.join(REPO_ROOT, "web", "assets", "models", "beni_full.glb")

# Official MuJoCo refpos & refquat (w, x, y, z) from beni.xml
OPEN_BENI_SPECS = {
    "BASE": {
        "file": "VIS_base_link_00_BASE_VIS.obj",
        "parent": "Base",
        "refpos": (0.0, 0.11, 0.0),
        "refquat": (0.707106781187, -0.707106781187, 0.0, 0.0),
        "subdiv": 1,
    },
    "HEAD": {
        "file": "VIS_head_00_HEAD_VIS.obj",
        "parent": "Head_Roll",
        "refpos": (0.0, 0.1469, 0.0),
        "refquat": (0.707106781187, -0.707106781187, 0.0, 0.0),
        "subdiv": 1,
    },
    "L1": {
        "file": "VIS_L1_Link_00_L1_VIS.obj",
        "parent": "L1_Joint",
        "refpos": (0.0, 0.11, -0.048),
        "refquat": (0.69916673425, -0.69916673425, -0.10566871684, 0.10566871684),
        "subdiv": 1,
    },
    "L2": {
        "file": "VIS_L2_Link_00_L1_VIS.obj",
        "parent": "L2_Joint",
        "refpos": (-0.0668735542388, 0.0893135855337, -0.072),
        "refquat": (0.651288474746, -0.651288474746, -0.275360350565, 0.275360350565),
        "subdiv": 0,
    },
    "LW": {
        "file": "VIS_LW_Link_00_LW_VIS.obj",
        "parent": "LW_Joint",
        "refpos": (-0.0130718474213, 0.0370605823327, -0.08),
        "refquat": (0.651288474746, -0.651288474746, -0.275360350565, 0.275360350565),
        "subdiv": 0,
    },
    "R1": {
        "file": "VIS_R1_Link_00_R1_VIS.obj",
        "parent": "R1_Joint",
        "refpos": (0.0, 0.11, 0.048),
        "refquat": (0.69916673425, -0.69916673425, -0.10566871684, 0.10566871684),
        "subdiv": 1,
    },
    "R2": {
        "file": "VIS_R2_Link_00_R2_VIS.obj",
        "parent": "R2_Joint",
        "refpos": (-0.0668735542388, 0.0893135855337, 0.072),
        "refquat": (0.651288474746, -0.651288474746, -0.275360350565, 0.275360350565),
        "subdiv": 0,
    },
    "RW": {
        "file": "VIS_RW_Link_00_RW_VIS.obj",
        "parent": "RW_Joint",
        "refpos": (-0.0130718474213, 0.0370605823327, 0.08),
        "refquat": (0.651288474746, -0.651288474746, -0.275360350565, 0.275360350565),
        "subdiv": 0,
    },
}

# Verified kinematics constants (meters)
HIP_Y = 0.048
THIGH_X = -0.070
THIGH_Y = 0.024
SHIN_Y = 0.008
SHIN_Z = -0.075
NECK_Z = 0.0369
WHEEL_RADIUS = 0.0385  # Official wheel outer radius (~38.5 mm)

# Canonical poses (L1, R1, L2, R2) in radians around (0, -1, 0)
POSE_STAND = (0.30, 0.30, 0.50, 0.50)       # Base Z = 0.110 m
POSE_FOLDED = (3.25, 3.25, 1.08, 1.08)      # Thighs swung forward-horizontal, shins tucked back along torso sides!
POSE_CROUCH = (-0.08, -0.08, 1.05, 1.05)    # Pre-jump deep compression
POSE_EXTEND = (0.72, 0.72, 0.18, 0.18)      # Mid-jump full extension


def configure_render_engine(engine="CYCLES", width=1920, height=1080, fps=30, samples=48, use_gpu=True):
    """Configure Blender 4.5 render engine with GPU acceleration & AgX cinematic color management."""
    scene = bpy.context.scene
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    if engine.upper() == "CYCLES":
        scene.render.engine = "CYCLES"
        scene.cycles.samples = samples
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.05
        scene.cycles.use_denoising = True
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        if hasattr(scene.cycles, "denoising_prefilter"):
            scene.cycles.denoising_prefilter = "FAST"
        scene.cycles.max_bounces = 3
        scene.cycles.diffuse_bounces = 2
        scene.cycles.glossy_bounces = 2
        scene.cycles.transmission_bounces = 2
        scene.cycles.transparent_max_bounces = 4
        scene.cycles.caustics_reflective = False
        scene.cycles.caustics_refractive = False
        scene.cycles.use_persistent_data = True
        if use_gpu:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            activated = False
            for dev_type in ("OPTIX", "CUDA"):
                try:
                    prefs.compute_device_type = dev_type
                    prefs.get_devices()
                    gpus = [d for d in prefs.devices if d.type != "CPU"]
                    if gpus:
                        for d in prefs.devices:
                            d.use = (d.type != "CPU")
                        scene.cycles.device = "GPU"
                        if dev_type == "OPTIX":
                            try:
                                scene.cycles.denoiser = "OPTIX"
                            except Exception:
                                pass
                        activated = True
                        print(f"[beni_rig] Cycles GPU enabled: {dev_type} ({[g.name for g in gpus]})")
                        break
                except Exception as e:
                    print(f"[beni_rig] {dev_type} probe failed: {e}")
            if not activated:
                scene.cycles.device = "CPU"
                print("[beni_rig] Falling back to Cycles CPU")
    else:
        try:
            scene.render.engine = "BLENDER_EEVEE_NEXT"
        except Exception:
            scene.render.engine = "BLENDER_EEVEE"
        scene.eevee.taa_render_samples = max(4, samples)
        scene.eevee.use_raytracing = False
        scene.eevee.use_shadows = True
        if hasattr(scene.eevee, "shadow_ray_count"):
            scene.eevee.shadow_ray_count = 1
        if hasattr(scene.eevee, "shadow_step_count"):
            scene.eevee.shadow_step_count = 6
        if hasattr(scene.eevee, "use_gtao"):
            scene.eevee.use_gtao = True
        print(f"[beni_rig] EEVEE Next FAST GPU enabled ({samples} TAA samples)")

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = 0.0
    return scene


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def compute_stand_z(l1_rad, l2_rad, wheel_r=WHEEL_RADIUS):
    """Exact base_link Z height so wheels kiss Z=0 floor cleanly for any symmetric (L1, L2)."""
    # L1 rotates (-0.070, 0, 0) around (0, -1, 0) -> dz1 = -0.070 * sin(L1)
    dz1 = THIGH_X * math.sin(l1_rad)
    # L2 rotates (0, 0, -0.075) around (0, -1, 0) by (L1 + L2) -> dz2 = -0.075 * cos(L1 + L2)
    dz2 = SHIN_Z * math.cos(l1_rad + l2_rad)
    wheel_z_in_base = dz1 + dz2
    # Torso belly bottom is at -0.0395 m in base frame; never sink torso below floor!
    return max(0.042, -(wheel_z_in_base - wheel_r))


def make_open_beni_material(name="Mat_OpenBeni_Official", emission_strength=2.6, alpha=1.0):
    """Create official Open-Beni PBR material using baked albedo, ORM, normal & emissive maps."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (250, 0)
    bsdf.inputs["Alpha"].default_value = alpha
    bsdf.inputs["Coat Weight"].default_value = 0.18
    bsdf.inputs["Coat Roughness"].default_value = 0.22
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Base Color (beni_white.png)
    tex_col = nt.nodes.new("ShaderNodeTexImage")
    tex_col.location = (-450, 260)
    tex_col.image = bpy.data.images.load(os.path.join(OPEN_BENI_TEX_DIR, "beni_white.png"), check_existing=True)
    tex_col.image.colorspace_settings.name = "sRGB"
    nt.links.new(tex_col.outputs["Color"], bsdf.inputs["Base Color"])

    # ORM (R=AO, G=Roughness, B=Metallic)
    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.location = (-450, 0)
    tex_orm.image = bpy.data.images.load(os.path.join(OPEN_BENI_TEX_DIR, "tex_beni_orm.png"), check_existing=True)
    tex_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.location = (-120, 0)
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # Normal map
    tex_nrm = nt.nodes.new("ShaderNodeTexImage")
    tex_nrm.location = (-450, -260)
    tex_nrm.image = bpy.data.images.load(os.path.join(OPEN_BENI_TEX_DIR, "tex_beni_normal.png"), check_existing=True)
    tex_nrm.image.colorspace_settings.name = "Non-Color"
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.location = (-100, -260)
    nrm_node.inputs["Strength"].default_value = 0.85
    nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    # Emissive map (glowing eyes & status LEDs!)
    tex_emi = nt.nodes.new("ShaderNodeTexImage")
    tex_emi.location = (-450, -520)
    tex_emi.image = bpy.data.images.load(os.path.join(OPEN_BENI_TEX_DIR, "tex_beni_emissive.png"), check_existing=True)
    tex_emi.image.colorspace_settings.name = "sRGB"
    nt.links.new(tex_emi.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = emission_strength

    return mat


def make_pbr_mat(name, base_color, roughness=0.35, metallic=0.0, coat=0.0, emission=(0, 0, 0), emission_strength=0.0, alpha=1.0, ior=1.45):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["IOR"].default_value = ior
    bsdf.inputs["Alpha"].default_value = alpha
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.15
    if emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def build_kinematic_rig(name_prefix="Beni", collection=None):
    """Create exact 7-DOF kinematic empty hierarchy matching Open-Beni beni.xml."""
    if collection is None:
        collection = bpy.context.scene.collection

    def mk_empty(ename, parent=None, loc=(0, 0, 0)):
        obj = bpy.data.objects.new(f"{name_prefix}_{ename}", None)
        obj.empty_display_type = "PLAIN_AXES"
        obj.empty_display_size = 0.02
        collection.objects.link(obj)
        if parent is not None:
            obj.parent = parent
        obj.location = Vector(loc)
        obj.rotation_mode = "XYZ"
        return obj

    root = mk_empty("Root", None, (0, 0, compute_stand_z(*POSE_STAND[:2])))
    base = mk_empty("Base", root, (0, 0, 0))
    head_yaw = mk_empty("Head_Yaw", base, (0, 0, NECK_Z))
    head_roll = mk_empty("Head_Roll", head_yaw, (0, 0, 0))

    l1 = mk_empty("L1_Joint", base, (0, HIP_Y, 0))
    l2 = mk_empty("L2_Joint", l1, (THIGH_X, THIGH_Y, 0))
    lw = mk_empty("LW_Joint", l2, (0, SHIN_Y, SHIN_Z))

    r1 = mk_empty("R1_Joint", base, (0, -HIP_Y, 0))
    r2 = mk_empty("R2_Joint", r1, (THIGH_X, -THIGH_Y, 0))
    rw = mk_empty("RW_Joint", r2, (0, -SHIN_Y, SHIN_Z))

    return {
        "Root": root,
        "Base": base,
        "Head_Yaw": head_yaw,
        "Head_Roll": head_roll,
        "L1_Joint": l1,
        "L2_Joint": l2,
        "LW_Joint": lw,
        "R1_Joint": r1,
        "R2_Joint": r2,
        "RW_Joint": rw,
    }


def set_rig_pose(rig, root_loc=None, root_rot_euler=None, root_quat=None,
                 l1=0.30, r1=0.30, l2=0.50, r2=0.50, lw=0.0, rw=0.0,
                 head_yaw=0.0, head_roll=0.0, frame=None):
    """Apply joint angles (MuJoCo convention: leg axes=(0,-1,0), head_yaw=+Z, head_roll=+X)."""
    if root_loc is not None:
        rig["Root"].location = Vector(root_loc)
    if root_quat is not None:
        rig["Root"].rotation_mode = "QUATERNION"
        rig["Root"].rotation_quaternion = Quaternion(root_quat)
    elif root_rot_euler is not None:
        rig["Root"].rotation_mode = "XYZ"
        rig["Root"].rotation_euler = Euler(root_rot_euler, "XYZ")

    # Axis (0, -1, 0) rotation by theta == Euler Y = -theta
    rig["L1_Joint"].rotation_euler = Euler((0.0, -l1, 0.0), "XYZ")
    rig["L2_Joint"].rotation_euler = Euler((0.0, -l2, 0.0), "XYZ")
    rig["LW_Joint"].rotation_euler = Euler((0.0, -lw, 0.0), "XYZ")
    rig["R1_Joint"].rotation_euler = Euler((0.0, -r1, 0.0), "XYZ")
    rig["R2_Joint"].rotation_euler = Euler((0.0, -r2, 0.0), "XYZ")
    rig["RW_Joint"].rotation_euler = Euler((0.0, -rw, 0.0), "XYZ")
    rig["Head_Yaw"].rotation_euler = Euler((0.0, 0.0, head_yaw), "XYZ")
    rig["Head_Roll"].rotation_euler = Euler((head_roll, 0.0, 0.0), "XYZ")

    if frame is not None:
        if root_loc is not None:
            rig["Root"].keyframe_insert("location", frame=frame)
        if root_quat is not None:
            rig["Root"].keyframe_insert("rotation_quaternion", frame=frame)
        elif root_rot_euler is not None:
            rig["Root"].keyframe_insert("rotation_euler", frame=frame)
        for k in ("L1_Joint", "L2_Joint", "LW_Joint", "R1_Joint", "R2_Joint", "RW_Joint", "Head_Yaw", "Head_Roll"):
            rig[k].keyframe_insert("rotation_euler", frame=frame)


def attach_open_beni_meshes(rig, collection=None, per_part_materials=False, emission_strength=2.6):
    """Import all 8 official Open-Beni textured OBJ meshes and transform into exact link local frames."""
    if collection is None:
        collection = bpy.context.scene.collection

    shared_mat = None if per_part_materials else make_open_beni_material("Mat_OpenBeni_Official", emission_strength=emission_strength)
    meshes = {}

    for key, spec in OPEN_BENI_SPECS.items():
        path = os.path.join(OPEN_BENI_MESH_DIR, spec["file"])
        # Import raw OBJ coordinates (forward_axis='Y', up_axis='Z' preserves raw OBJ (x,y,z) 1:1!)
        # Wait: Blender's wm.obj_import with forward_axis='NEGATIVE_Z', up_axis='Y' rotates +90 X!
        # Setting forward_axis='Y', up_axis='Z' leaves raw OBJ (x,y,z) untouched so we apply exact refpos/refquat!
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=path, forward_axis="Y", up_axis="Z")
        new_objs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
        if not new_objs:
            raise RuntimeError(f"Failed to import {path}")
        obj = new_objs[0]
        obj.name = f"OpenBeni_{key}"

        # Move to target collection
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        collection.objects.link(obj)

        # Transform vertices directly into exact link local frame: v_local = q_ref^-1 * (v_obj - p_ref)
        p_ref = Vector(spec["refpos"])
        q_ref_inv = Quaternion(spec["refquat"]).conjugated()
        me = obj.data
        for v in me.vertices:
            v.co = q_ref_inv @ (v.co - p_ref)
        me.update()

        # Clean smooth shading + edge-preserving bevel/subdiv
        for poly in me.polygons:
            poly.use_smooth = True

        # Assign official PBR material
        mat = make_open_beni_material(f"Mat_OpenBeni_{key}", emission_strength=emission_strength) if per_part_materials else shared_mat
        me.materials.clear()
        me.materials.append(mat)

        # Parent to kinematic joint
        obj.parent = rig[spec["parent"]]
        obj.location = Vector((0, 0, 0))
        obj.rotation_euler = Euler((0, 0, 0), "XYZ")
        meshes[key] = obj

    return meshes


def build_studio_material_map():
    """High-realism studio PBR material upgrades for FreeCAD GLB internal parts."""
    return {
        "matte_white": make_pbr_mat("Mat_Beni_White", (0.85, 0.86, 0.85), roughness=0.34, metallic=0.0, coat=0.22),
        "charcoal": make_pbr_mat("Mat_Beni_Charcoal", (0.045, 0.048, 0.055), roughness=0.40, metallic=0.10, coat=0.08),
        "pa6_frame": make_pbr_mat("Mat_PA6_GF30", (0.09, 0.10, 0.12), roughness=0.52, metallic=0.06),
        "alu_6061": make_pbr_mat("Mat_Alu_6061", (0.74, 0.76, 0.80), roughness=0.20, metallic=0.94),
        "steel": make_pbr_mat("Mat_Steel_304", (0.60, 0.63, 0.67), roughness=0.16, metallic=0.97),
        "copper": make_pbr_mat("Mat_Copper_Coil", (0.86, 0.36, 0.11), roughness=0.22, metallic=0.96),
        "brass": make_pbr_mat("Mat_Brass_Insert", (0.82, 0.60, 0.16), roughness=0.24, metallic=0.94),
        "pcb_black": make_pbr_mat("Mat_PCB_Black", (0.025, 0.045, 0.035), roughness=0.28, metallic=0.14, coat=0.40),
        "pcb_green": make_pbr_mat("Mat_PCB_Green", (0.03, 0.24, 0.09), roughness=0.26, metallic=0.10, coat=0.40),
        "ic_chip": make_pbr_mat("Mat_IC_Black", (0.035, 0.038, 0.042), roughness=0.34, metallic=0.06),
        "cell_blue": make_pbr_mat("Mat_18650_Blue", (0.04, 0.28, 0.76), roughness=0.24, metallic=0.14, coat=0.45),
        "fpc_black": make_pbr_mat("Mat_FPC_Black", (0.045, 0.038, 0.032), roughness=0.34, metallic=0.22, coat=0.18),
        "belt_rubber": make_pbr_mat("Mat_Belt_Rubber", (0.035, 0.036, 0.040), roughness=0.68, metallic=0.0),
        "tire_rubber": make_pbr_mat("Mat_Tire_Rubber", (0.055, 0.058, 0.064), roughness=0.72, metallic=0.0),
        "orange_accent": make_pbr_mat("Mat_Mondo_Orange", (0.88, 0.16, 0.03), roughness=0.28, metallic=0.0, coat=0.28),
        "optical_glass": make_pbr_mat("Mat_Lens_Glass", (0.03, 0.09, 0.22), roughness=0.04, metallic=0.12, coat=0.92),
        "led_white": make_pbr_mat("Mat_Eye_Glow", (0.90, 0.96, 1.0), roughness=0.15, emission=(0.70, 0.88, 1.0), emission_strength=3.4),
        "led_green": make_pbr_mat("Mat_SOC_Green", (0.08, 0.92, 0.30), roughness=0.15, emission=(0.12, 1.0, 0.36), emission_strength=4.8),
        "conn_ivory": make_pbr_mat("Mat_Conn_Ivory", (0.82, 0.78, 0.68), roughness=0.40, metallic=0.0),
        "nickel": make_pbr_mat("Mat_Nickel_Bus", (0.78, 0.80, 0.82), roughness=0.18, metallic=0.95),
        "barley_green": make_pbr_mat("Mat_Barley_Paper", (0.10, 0.48, 0.22), roughness=0.72, metallic=0.0),
        "signal_cyan": make_pbr_mat("Mat_Signal_Cyan", (0.04, 0.76, 1.0), roughness=0.10, emission=(0.06, 0.85, 1.0), emission_strength=8.0),
        "power_amber": make_pbr_mat("Mat_Power_Amber", (1.0, 0.56, 0.05), roughness=0.10, emission=(1.0, 0.60, 0.06), emission_strength=7.5),
    }


def classify_freecad_material(name, mats):
    """Map FreeCAD part name to upgraded photorealistic studio PBR material."""
    n = name.lower()
    if "eye_diffuser" in n or "led_ring" in n or "led_eye" in n:
        return mats["led_white"]
    if "soc_led" in n:
        return mats["led_green"]
    if "battery_18650_cell" in n:
        return mats["cell_blue"]
    if "barley_paper" in n:
        return mats["barley_green"]
    if "nickel_bus" in n:
        return mats["nickel"]
    if "copper" in n or "stator" in n or "winding" in n or "coil" in n:
        return mats["copper"]
    if "brass" in n or "gold" in n or "uwb" in n or "9pin" in n:
        return mats["brass"]
    if "lens" in n or "glass" in n or "ov50h" in n:
        return mats["optical_glass"]
    if "head_ear" in n or "accent" in n:
        return mats["orange_accent"]
    if "tire" in n or "gasket" in n or "grommet" in n or "seal" in n:
        return mats["tire_rubber"]
    if "belt" in n:
        return mats["belt_rubber"]
    if "fpc" in n:
        return mats["fpc_black"]
    if "smd" in n or "ic_" in n or "heatsink" in n:
        return mats["ic_chip"] if "heatsink" not in n else mats["alu_6061"]
    if "pcb" in n or "board" in n or "bms" in n or "pdb" in n or "esc" in n or "a350" in n:
        return mats["pcb_black"] if ("pdb" in n or "bms" in n or "imu" in n) else mats["pcb_green"]
    if "conn_" in n:
        return mats["conn_ivory"]
    if "pulley" in n or "shin" in n or "clamp" in n or "crank" in n or "bracket" in n or "tensioner" in n or "clutch" in n or "starspline" in n:
        return mats["alu_6061"]
    if "bearing" in n or "shaft" in n or "spring" in n or "screw" in n or "fastener" in n or "circlip" in n or "dock_charging" in n:
        return mats["steel"]
    if "motor" in n or "fan" in n or "speaker" in n or "stereo_vision_bar" in n or "fcc_id" in n or "magnet" in n:
        return mats["charcoal"]
    if "main_structural_frame" in n or "holder" in n or "chest_protection" in n:
        return mats["pa6_frame"]
    if "shell" in n or "cover" in n or "housing" in n or "latch" in n or "button" in n or "rim" in n or "hub_cap" in n or "pushrod" in n:
        return mats["matte_white"]
    return mats["charcoal"]


def import_freecad_internals(rig, collection=None, mats=None):
    """
    Import FreeCAD GLB (built in FreeCAD stand pose: base=(0,0,0), L1=R1=0.30, L2=R2=0.50, mm -> m)
    and reparent every internal part cleanly into its true kinematic joint in `rig` so joints articulate!
    """
    if collection is None:
        collection = bpy.context.scene.collection
    if mats is None:
        mats = build_studio_material_map()

    # First put rig in exact FreeCAD build pose (Root at (0,0,0), L1=R1=0.30, L2=R2=0.50)
    saved_root_loc = rig["Root"].location.copy()
    saved_root_rot = rig["Root"].rotation_euler.copy()
    set_rig_pose(rig, root_loc=(0, 0, 0), root_rot_euler=(0, 0, 0),
                 l1=0.30, r1=0.30, l2=0.50, r2=0.50, lw=0.0, rw=0.0, head_yaw=0.0, head_roll=0.0)
    bpy.context.view_layer.update()

    if not os.path.exists(FREECAD_GLB):
        bundle_js = os.path.join(REPO_ROOT, "web", "assets", "models", "models_bundle.js")
        if os.path.exists(bundle_js):
            import base64, re
            txt = open(bundle_js, "r", encoding="utf-8").read()
            m = re.search(r'window\.BENI_GLB_B64\s*=\s*"([^"]+)"', txt)
            if m:
                os.makedirs(os.path.dirname(FREECAD_GLB), exist_ok=True)
                with open(FREECAD_GLB, "wb") as gf:
                    gf.write(base64.b64decode(m.group(1)))
                print(f"[beni_rig] Unpacked {FREECAD_GLB} from models_bundle.js")

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=FREECAD_GLB)
    new_objs = [o for o in bpy.data.objects if o not in before]

    mesh_objs = [o for o in new_objs if o.type == "MESH"]
    empty_objs = [o for o in new_objs if o.type != "MESH"]

    # Determine scale: FreeCAD GLB exported by our build_beni.py uses meters (let's auto-verify bbox!)
    max_coord = 0.0
    for o in mesh_objs:
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            max_coord = max(max_coord, abs(wc.x), abs(wc.y), abs(wc.z))
    scale_factor = 0.001 if max_coord > 5.0 else 1.0
    print(f"[beni_rig] Imported {len(mesh_objs)} FreeCAD GLB meshes (max_coord={max_coord:.3f}, scale={scale_factor})")

    # Compute joint world inverse matrices at stand pose (base at origin!)
    # Note: FreeCAD build_beni.py places base_link at Z=0 (not +0.11) — check Z center of Front_Torso_Shell!
    z_offset = 0.0
    for o in mesh_objs:
        if "Front_Torso_Shell" in o.name:
            zs = [(o.matrix_world @ Vector(c)).z * scale_factor for c in o.bound_box]
            z_mid = 0.5 * (min(zs) + max(zs))
            if abs(z_mid - 0.11) < 0.03:
                z_offset = -0.11
            break
    print(f"[beni_rig] FreeCAD Z-offset alignment: {z_offset:+.4f} m")

    # Load parts_manifest.json for exact parent_group & subsystem lookup!
    import json
    manifest_path = os.path.join(REPO_ROOT, "web", "assets", "models", "parts_manifest.json")
    manifest_by_id = {}
    if os.path.exists(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as mf:
            mdata = json.load(mf)
            for item in mdata.get("parts", []):
                manifest_by_id[item["id"]] = item

    group_to_joint = {
        "Base_Body": "Base",
        "Mod_01_Main_Housing_Shells": "Base",
        "Mod_02_Battery_Pack": "Base",
        "Mod_03_Chassis_Frame_And_Bay": "Base",
        "Mod_04_Torso_Power_Electronics": "Base",
        "Mod_05_Head_Gimbal_Module": "Head_Roll",
        "Mod_06_Central_Hip_Motor_Module": "Base",
        "Mod_07_Left_Leg_Assembly": "Base",
        "Mod_08_Right_Leg_Assembly": "Base",
        "Head_Yaw_Group": "Head_Roll",
        "Left_Thigh_L1": "L1_Joint",
        "Left_Shin_L2": "L2_Joint",
        "Left_Wheel_LW": "LW_Joint",
        "Right_Thigh_R1": "R1_Joint",
        "Right_Shin_R2": "R2_Joint",
        "Right_Wheel_RW": "RW_Joint",
    }

    # Classify which kinematic link owns each FreeCAD mesh
    def pick_joint_key(name):
        cid = name.split(".")[0]
        if cid in manifest_by_id:
            pg = manifest_by_id[cid].get("parent_group", "Base_Body")
            if pg in group_to_joint:
                return group_to_joint[pg]
        if any(k in cid for k in ("Head_", "Compute_Mainboard_X5", "Main_PCB_", "Conn_Main_GH125", "Sunrise_X5",
                                  "Antenna_", "OV50H", "Eye_", "Ear_", "Mic_", "Speaker_")):
            return "Head_Roll"
        if "_Left" in cid or "Left_" in cid:
            if any(k in cid for k in ("Wheel_", "Tire_", "Rim_", "StarSpline")):
                return "LW_Joint"
            if any(k in cid for k in ("Shin_", "Link_Left", "Pushrod_Left")):
                return "L2_Joint"
            if any(k in cid for k in ("Hip_Main_Bearing", "Hip_Bearing_Clamp", "Hip_Belt_Tensioner", "Central_Hip_Motor", "Hip_Drive_Motor", "Hip_Timing_Belt")):
                return "Base"
            return "L1_Joint"
        if "_Right" in cid or "Right_" in cid:
            if any(k in cid for k in ("Wheel_", "Tire_", "Rim_", "StarSpline")):
                return "RW_Joint"
            if any(k in cid for k in ("Shin_", "Link_Right", "Pushrod_Right")):
                return "R2_Joint"
            if any(k in cid for k in ("Hip_Main_Bearing", "Hip_Bearing_Clamp", "Hip_Belt_Tensioner", "Central_Hip_Motor", "Hip_Drive_Motor", "Hip_Timing_Belt")):
                return "Base"
            return "R1_Joint"
        return "Base"

    parts = {}
    for o in mesh_objs:
        # Bake world transform into mesh data (scaled & Z-aligned to Base=origin)
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = Matrix.Identity(4)

        jkey = pick_joint_key(o.name)
        joint_obj = rig[jkey]
        inv_joint = joint_obj.matrix_world.inverted()

        # Transform vertices: glTF world -> scale + z_offset -> joint local
        me = o.data
        for v in me.vertices:
            pw = mw @ v.co
            pw = Vector((pw.x * scale_factor, pw.y * scale_factor, pw.z * scale_factor + z_offset))
            v.co = inv_joint @ pw
        me.update()

        # Clean smooth shading for cylindrical/curved geometry
        for poly in me.polygons:
            poly.use_smooth = True

        # Move to collection & parent cleanly
        for c in list(o.users_collection):
            c.objects.unlink(o)
        collection.objects.link(o)
        o.parent = joint_obj
        o.location = Vector((0, 0, 0))
        o.rotation_euler = Euler((0, 0, 0), "XYZ")

        # Upgrade PBR material (give outer shells unique copies so alpha can animate independently!)
        base_mat = classify_freecad_material(o.name, mats)
        me.materials.clear()
        me.materials.append(base_mat)

        clean_name = o.name.split(".")[0]
        parts[clean_name] = o

    # Remove leftover glTF empty wrappers
    for e in empty_objs:
        bpy.data.objects.remove(e, do_unlink=True)

    # Restore root location
    rig["Root"].location = saved_root_loc
    rig["Root"].rotation_euler = saved_root_rot
    bpy.context.view_layer.update()
    return parts


def make_alpha_animatable(obj, unique_name=None):
    """Clone an object's material so its Principled BSDF Alpha can be smoothly animated."""
    if not obj or not obj.data or not obj.data.materials:
        return None
    src = obj.data.materials[0]
    mat = src.copy()
    mat.name = unique_name or f"{src.name}_{obj.name}"
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "DITHERED"
    obj.data.materials[0] = mat
    return mat


def keyframe_alpha(mat, alpha, frame):
    if mat is None or not mat.use_nodes:
        return
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf and "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
        bsdf.inputs["Alpha"].keyframe_insert("default_value", frame=frame)


def keyframe_visibility(objs, visible, frame):
    for o in objs:
        if o is None:
            continue
        o.hide_render = not visible
        o.hide_viewport = not visible
        o.keyframe_insert("hide_render", frame=frame)
        o.keyframe_insert("hide_viewport", frame=frame)


def smooth_fcurves(obj_or_mat):
    """Set smooth Bezier interpolation on all F-curves."""
    ad = getattr(obj_or_mat, "animation_data", None)
    if not ad or not ad.action:
        return
    for fc in ad.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"


def make_microduck_ghost_switchable(obj, group_ghost_node_map, group_tag):
    """
    Upgrade an object's material so it can smoothly dissolve between:
      Ghost_Factor = 0.0 -> Crisp full-color PBR solid
      Ghost_Factor = 1.0 -> Microduck translucent graphite technical line-art / X-ray ghost!
    All parts sharing `group_tag` get driven cleanly together when keyframing the returned Value nodes.
    """
    if not obj or not obj.data or not obj.data.materials:
        return None
    src = obj.data.materials[0]
    mat = src.copy()
    mat.name = f"MD_{group_tag}_{src.name}_{obj.name}"
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "DITHERED"
    nt = mat.node_tree
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not out or not bsdf:
        obj.data.materials[0] = mat
        return mat

    # Microduck technical X-ray ghost shader: crisp graphite Fresnel contour lines + subtle translucent glass interior
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.42
    ramp_alpha = nt.nodes.new("ShaderNodeValToRGB")
    ramp_alpha.color_ramp.elements[0].position = 0.0
    ramp_alpha.color_ramp.elements[0].color = (0.055, 0.055, 0.055, 1.0)
    e_mid = ramp_alpha.color_ramp.elements.new(0.68)
    e_mid.color = (0.14, 0.14, 0.14, 1.0)
    ramp_alpha.color_ramp.elements[-1].position = 0.92
    ramp_alpha.color_ramp.elements[-1].color = (0.72, 0.72, 0.72, 1.0)

    ramp_col = nt.nodes.new("ShaderNodeValToRGB")
    ramp_col.color_ramp.elements[0].position = 0.0
    ramp_col.color_ramp.elements[0].color = (0.78, 0.78, 0.76, 1.0)
    ramp_col.color_ramp.elements[-1].position = 0.78
    ramp_col.color_ramp.elements[-1].color = (0.16, 0.17, 0.19, 1.0)

    ghost_bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    ghost_bsdf.inputs["Roughness"].default_value = 0.42
    ghost_bsdf.inputs["Metallic"].default_value = 0.05
    nt.links.new(lw.outputs["Facing"], ramp_alpha.inputs["Fac"])
    nt.links.new(lw.outputs["Facing"], ramp_col.inputs["Fac"])
    nt.links.new(ramp_col.outputs["Color"], ghost_bsdf.inputs["Base Color"])
    nt.links.new(ramp_alpha.outputs["Color"], ghost_bsdf.inputs["Alpha"])

    val = nt.nodes.new("ShaderNodeValue")
    val.name = "Ghost_Factor"
    val.outputs[0].default_value = 0.0

    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(val.outputs[0], mix_sh.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(ghost_bsdf.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    obj.data.materials[0] = mat
    group_ghost_node_map.setdefault(group_tag, []).append((mat, val))
    return mat


def keyframe_ghost_group(group_ghost_node_map, group_tag, factor, frame):
    """Animate Microduck ghost/line-art factor (0.0=solid PBR, 1.0=translucent line-art ghost) for an entire module."""
    for mat, val in group_ghost_node_map.get(group_tag, []):
        val.outputs[0].default_value = float(factor)
        val.outputs[0].keyframe_insert("default_value", frame=frame)


def compute_projected_bbox(scene, cam_obj, mesh_objs):
    """Compute exact normalized screen bounding box (cx, cy from top=0, h, w) of mesh_objs in cam_obj."""
    from bpy_extras.object_utils import world_to_camera_view
    xs, ys = [], []
    for o in mesh_objs:
        if o is None or o.hide_render:
            continue
        mw = o.matrix_world
        verts = o.data.vertices
        step = max(1, len(verts) // 180)
        for vi in range(0, len(verts), step):
            v = verts[vi]
            co_ndc = world_to_camera_view(scene, cam_obj, mw @ v.co)
            if co_ndc.z > 0.01:
                xs.append(float(co_ndc.x))
                ys.append(float(1.0 - co_ndc.y))  # convert Blender bottom=0 to image top=0!
    if not xs:
        return {"beni_cx": -1.0, "beni_cy": -1.0, "beni_w": 0.0, "beni_h": 0.0}
    xmin, xmax = max(0.0, min(xs)), min(1.0, max(xs))
    ymin, ymax = max(0.0, min(ys)), min(1.0, max(ys))
    return {
        "beni_cx": round(0.5 * (xmin + xmax), 4),
        "beni_cy": round(0.5 * (ymin + ymax), 4),
        "beni_w": round(max(0.0, xmax - xmin), 4),
        "beni_h": round(max(0.0, ymax - ymin), 4),
    }
