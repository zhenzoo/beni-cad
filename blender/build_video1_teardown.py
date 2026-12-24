"""
CORE DELIVERABLE #1 — Video 1: Beni 4K Microduck-Style Modular Teardown (36.0s @ 24fps = 864 frames)
Fast GPU rendering via Blender 4.5 LTS EEVEE Next (~0.35-0.6s/frame on GTX 1060).

Microduck Visual Language (matched to reference/microdock_x/video.mp4):
  - Warm off-white paper studio infinity sweep (#F4F3EE), soft floor shadow, zero dark void
  - Active module rendered in razor-sharp solid PBR while all other modules dissolve to
    translucent graphite Fresnel technical linework / X-ray ghost
  - 6-Act Choreography (864 frames @ 24 fps = 36.0 s):
      Act 1 (  1 -  96): Hero reveal & folded -> 7-DOF standing unfold
      Act 2 ( 97 - 228): Open the head (Mod_05 solid; shells ghost; X5 + A350 + OV50H + neck stop highlighted)
      Act 3 (229 - 372): Power in the body (Mod_02 + Mod_04 solid; rest ghosted; detachable white battery
                         pulls out exposing 9-pin blades, housing ghosts revealing 4x18650 + BMS + copper leads;
                         animated cyan/amber vascular power & signal pulses)
      Act 4 (373 - 540): Symmetric wheel-leg & belt/4-bar drivetrain (Mod_06 + Mod_07/08 core solid; rest ghosted;
                         twin central hip motors -> 16:88 belt + tensioner -> 88T pulley -> coaxial knee motor ->
                         CNC crank + spring pushrod + shin rocker -> 10-tooth star-spline wheel pull-apart)
      Act 5 (541 - 660): Full 8-module 3D exploded view ("Up, and apart.") -> crisp reassembly ("Back on its wheels.")
      Act 6 (661 - 864): Orthographic flat-lay knolling of ALL real CAD modules + two tidy horizontal rows of
                         M2.5/M2/M1.6 screws, DIN 6325 shear dowels, brass inserts & bearings on warm paper!
                         (Frames 745-816 seamlessly hold paper backdrop for crisp 6-PCB gallery & wiring schematic overlays)
"""

import json
import math
import os
import sys
import bpy
from mathutils import Vector, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import beni_rig as br

REPO_ROOT = br.REPO_ROOT
OUT_ROOT = os.path.join(REPO_ROOT, "deliveries", "video1_frames")
PREVIEW_DIR = os.path.join(REPO_ROOT, "deliveries", "video1_preview")
BLEND_OUT = os.path.join(REPO_ROOT, "blender", "beni_video1_teardown.blend")
MANIFEST_PATH = os.path.join(REPO_ROOT, "web", "assets", "models", "parts_manifest.json")


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    cfg = {
        "mode": "preview",
        "engine": "EEVEE",
        "samples": 16,
        "width": 1280,
        "height": 720,
        "start": 1,
        "end": 864,
        "step": 1,
    }
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == "--mode" and i + 1 < len(argv):
            cfg["mode"] = argv[i + 1]; i += 2
        elif k == "--engine" and i + 1 < len(argv):
            cfg["engine"] = argv[i + 1]; i += 2
        elif k == "--samples" and i + 1 < len(argv):
            cfg["samples"] = int(argv[i + 1]); i += 2
        elif k == "--width" and i + 1 < len(argv):
            cfg["width"] = int(argv[i + 1]); i += 2
        elif k == "--height" and i + 1 < len(argv):
            cfg["height"] = int(argv[i + 1]); i += 2
        elif k == "--start" and i + 1 < len(argv):
            cfg["start"] = int(argv[i + 1]); i += 2
        elif k == "--end" and i + 1 < len(argv):
            cfg["end"] = int(argv[i + 1]); i += 2
        elif k == "--step" and i + 1 < len(argv):
            cfg["step"] = int(argv[i + 1]); i += 2
        else:
            i += 1
    return cfg


def build_microduck_paper_studio():
    """Warm off-white Microduck editorial paper infinity cyclorama (#F4F3EE) + clean 3-point softbox lighting."""
    scene = bpy.context.scene

    # Warm paper studio world
    world = bpy.data.worlds.new("MicroduckPaperWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.945, 0.935, 0.905, 1.0)
    bg.inputs["Strength"].default_value = 0.88

    # Seamless curved paper studio floor (flat center radius 1.5m curving gently upward)
    rings = 22
    segs = 48
    verts = [(0.0, 0.0, 0.0)]
    faces = []
    for r_i in range(1, rings + 1):
        u = r_i / rings
        if u <= 0.48:
            rad = (u / 0.48) * 1.45
            z = 0.0
        else:
            t = (u - 0.48) / 0.52
            ang = t * (math.pi * 0.50)
            rad = 1.45 + 1.55 * math.sin(ang)
            z = 1.55 * (1.0 - math.cos(ang))
        for s_i in range(segs):
            a = 2.0 * math.pi * s_i / segs
            verts.append((rad * math.cos(a), rad * math.sin(a), z))

    for s_i in range(segs):
        s_next = (s_i + 1) % segs
        faces.append((0, 1 + s_i, 1 + s_next))
    for r_i in range(1, rings):
        b0 = 1 + (r_i - 1) * segs
        b1 = 1 + r_i * segs
        for s_i in range(segs):
            s_next = (s_i + 1) % segs
            faces.append((b0 + s_i, b1 + s_i, b1 + s_next, b0 + s_next))

    cyc_mesh = bpy.data.meshes.new("Microduck_Cyclorama_Mesh")
    cyc_mesh.from_pydata(verts, [], faces)
    cyc_mesh.update()
    for poly in cyc_mesh.polygons:
        poly.use_smooth = True
    cyc = bpy.data.objects.new("Microduck_Cyclorama", cyc_mesh)
    scene.collection.objects.link(cyc)

    mat_paper = bpy.data.materials.new("Mat_Microduck_Paper")
    mat_paper.use_nodes = True
    fnt = mat_paper.node_tree
    fnt.nodes.clear()
    out = fnt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.945, 0.935, 0.905, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85
    bsdf.inputs["Specular IOR Level"].default_value = 0.08
    # Gentle self-illumination keeps border paper bright (#F3F2EC) while center still receives crisp soft shadows!
    bsdf.inputs["Emission Color"].default_value = (0.945, 0.935, 0.905, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 0.28
    fnt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    cyc.data.materials.append(mat_paper)

    # Dedicated warm paper table for Act 6 orthographic flat-lay knolling (at X=+5.0 m)
    bpy.ops.mesh.primitive_plane_add(size=3.2, location=(5.0, 0.0, 0.0))
    knoll_plane = bpy.context.active_object
    knoll_plane.name = "FlatLay_Paper_Table"
    knoll_plane.data.materials.append(mat_paper)

    def add_area_light(name, loc, rot_deg, energy, sx, sy, color=(1.0, 0.99, 0.97), shadow=True):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.shape = "RECTANGLE"
        ldata.size = sx
        ldata.size_y = sy
        ldata.color = color
        if hasattr(ldata, "use_shadow"):
            ldata.use_shadow = shadow
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        scene.collection.objects.link(lobj)
        lobj.location = Vector(loc)
        lobj.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
        return lobj

    # Main studio lighting (2 crisp shadow casters + 2 shadowless fill/rims -> 2x faster EEVEE Next + cleaner Microduck look!)
    add_area_light("Light_Overhead_Softbox", (0.0, 0.0, 1.35), (0, 0, 0), 34.0, 1.3, 1.3, (1.0, 0.99, 0.96), shadow=True)
    add_area_light("Light_Key_FrontLeft", (0.85, 0.68, 0.72), (48, 0, 132), 30.0, 0.75, 0.55, (1.0, 0.98, 0.95), shadow=True)
    add_area_light("Light_Rim_BackRight", (-0.75, -0.78, 0.62), (56, 0, -45), 22.0, 0.95, 0.55, (0.93, 0.96, 1.0), shadow=False)
    add_area_light("Light_Fill_FrontRight", (0.65, -0.82, 0.40), (70, 0, 42), 14.0, 0.80, 0.60, (0.98, 0.98, 1.0), shadow=False)
    # Flat-lay raking directional key light -> crisp delicate studio shadow under EVERY white shell & tiny screw!
    add_area_light("Light_FlatLay_Key", (5.48, -0.52, 0.82), (30, -30, 0), 42.0, 0.55, 0.45, (1.0, 0.98, 0.95), shadow=True)
    add_area_light("Light_FlatLay_Fill", (4.72, 0.42, 1.15), (-14, 12, 0), 14.0, 1.4, 1.0, (0.95, 0.97, 1.0), shadow=False)


def create_cameras():
    scene = bpy.context.scene
    target = bpy.data.objects.new("Cam_Target", None)
    target.location = Vector((0.0, 0.0, 0.115))
    scene.collection.objects.link(target)

    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 48.0
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.01
    cam_data.clip_end = 50.0
    cam = bpy.data.objects.new("StudioCam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = Vector((0.46, 0.38, 0.24))

    c = cam.constraints.new(type="TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"

    # Orthographic overhead camera for Act 6 Microduck flat-lay knolling!
    ortho_data = bpy.data.cameras.new("FlatLayOrthoCam")
    ortho_data.type = "ORTHO"
    ortho_data.ortho_scale = 1.08
    ortho_data.clip_start = 0.05
    ortho_data.clip_end = 10.0
    ortho_cam = bpy.data.objects.new("FlatLayOrthoCam", ortho_data)
    scene.collection.objects.link(ortho_cam)
    ortho_cam.location = Vector((5.0, 0.0, 1.20))
    ortho_cam.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")

    scene.camera = cam
    return cam, target, ortho_cam


def kf_cam(cam, target, loc, tgt, frame, lens=48.0):
    cam.location = Vector(loc)
    cam.keyframe_insert("location", frame=frame)
    target.location = Vector(tgt)
    target.keyframe_insert("location", frame=frame)
    cam.data.lens = lens
    cam.data.keyframe_insert("lens", frame=frame)


def build_pulse_orb(name, parent, mat, radius=0.0036):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=radius, location=(0, 0, 0))
    orb = bpy.context.active_object
    orb.name = name
    orb.parent = parent
    orb.data.materials.clear()
    orb.data.materials.append(mat)
    return orb


def animate_pulse_path(orb, points, start_f, end_f, loops=2):
    orb.hide_render = True
    orb.hide_viewport = True
    orb.keyframe_insert("hide_render", frame=max(1, start_f - 1))
    orb.keyframe_insert("hide_viewport", frame=max(1, start_f - 1))
    orb.hide_render = False
    orb.hide_viewport = False
    orb.keyframe_insert("hide_render", frame=start_f)
    orb.keyframe_insert("hide_viewport", frame=start_f)

    dur = max(6, (end_f - start_f) // max(1, loops))
    for lp in range(loops):
        t0 = start_f + lp * dur
        for idx, pt in enumerate(points):
            frac = idx / max(1, len(points) - 1)
            f = int(round(t0 + frac * (dur - 2)))
            orb.location = Vector(pt)
            orb.keyframe_insert("location", frame=f)

    orb.hide_render = True
    orb.hide_viewport = True
    orb.keyframe_insert("hide_render", frame=end_f + 1)
    orb.keyframe_insert("hide_viewport", frame=end_f + 1)


def build_flatlay_knolling_stage(parts, mats):
    """
    Build Microduck's iconic orthographic flat-lay knolling showcase at X=+5.0m:
      - Top 4 rows: Real duplicated Beni CAD shells, chassis, battery cells, PCBs, motors, pulleys,
        belts, CNC shins, cranks, pushrods, bearings & wheels neatly arranged in crisp aligned rows
      - Bottom 2 rows: Neat horizontal Microduck rows of real 3D M2.5/M2/M1.6 socket screws,
        Ø3x8mm DIN 6325 hardened steel shear dowel pins, knurled brass heat-set inserts & circlips!
    """
    scene = bpy.context.scene
    knoll_root = bpy.data.objects.new("FlatLay_Knolling_Root", None)
    knoll_root.location = Vector((5.0, 0.0, 0.0))
    scene.collection.objects.link(knoll_root)

    # Curated ordered rows of real Beni CAD parts (placed cleanly on Z=0 table!)
    row_specs = [
        # Row 0 (top, y=+0.155): Outer shells, frame, battery bay & wheels
        (0.155, [
            ("Front_Torso_Shell", (90, 0, 0), 0.72),
            ("Rear_Service_Cover", (90, 0, 0), 0.72),
            ("Main_Structural_Frame", (90, 0, 0), 0.72),
            ("Battery_Bay_Housing", (90, 0, 0), 0.78),
            ("Head_Upper_Shell", (0, 0, 0), 0.72),
            ("Head_Lower_Shell", (0, 0, 0), 0.72),
            ("Wheel_Standard_Tire_Left", (90, 0, 0), 0.85),
            ("Wheel_Standard_Tire_Right", (90, 0, 0), 0.85),
        ]),
        # Row 1 (y=+0.055): Thigh shells, battery housing + 4x18650 cells + BMS, stereo bar
        (0.055, [
            ("Thigh_Outer_Shell_Left", (90, 0, 0), 0.78),
            ("Thigh_Outer_Shell_Right", (90, 0, 0), 0.78),
            ("Thigh_Service_Cover_Left", (90, 0, 0), 0.78),
            ("Thigh_Service_Cover_Right", (90, 0, 0), 0.78),
            ("Battery_Pack_Housing", (0, 0, 0), 0.82),
            ("Battery_18650_Cell_1", (0, 90, 0), 0.95),
            ("Battery_18650_Cell_2", (0, 90, 0), 0.95),
            ("Battery_18650_Cell_3", (0, 90, 0), 0.95),
            ("Battery_18650_Cell_4", (0, 90, 0), 0.95),
            ("Stereo_Vision_Bar", (90, 0, 0), 0.85),
        ]),
        # Row 2 (y=-0.032): 6 PCBs + OV50H optics + speaker + fan + heatsink
        (-0.032, [
            ("Compute_Mainboard_X5", (0, 0, 0), 0.95),
            ("Head_A350_ISP_Board", (0, 0, 0), 0.95),
            ("PDB_Carrier_Board", (0, 90, 0), 0.95),
            ("Battery_BMS_PCB", (0, 0, 0), 1.05),
            ("Body_IMU_Adapter_Board", (0, 0, 0), 1.05),
            ("Leg_FOC_ESC_Board_Left", (90, 0, 0), 1.05),
            ("Leg_FOC_ESC_Board_Right", (90, 0, 0), 1.05),
            ("OV50H_Lens_Barrel", (0, 90, 0), 1.15),
            ("Sunrise_X5_SoC_Heatsink", (0, 0, 0), 1.0),
            ("Head_Speaker_MD20N", (0, 0, 0), 1.05),
            ("Head_Cooling_Fan", (0, 0, 0), 1.05),
        ]),
        # Row 3 (y=-0.105): Complete Symmetric Mechanical Drivetrain (Hip motors, belts, 88T pulleys, coaxial knee motors, cranks, springs, CNC shins, star-spline hubs)
        (-0.105, [
            ("Hip_Drive_Motor_Left", (90, 0, 0), 0.92),
            ("Hip_Drive_Motor_Right", (90, 0, 0), 0.92),
            ("Hip_Timing_Belt_Left", (90, 0, 0), 0.82),
            ("Hip_Timing_Belt_Right", (90, 0, 0), 0.82),
            ("Hip_Driven_Pulley_Left", (90, 0, 0), 0.85),
            ("Hip_Driven_Pulley_Right", (90, 0, 0), 0.85),
            ("Knee_Coaxial_Motor_Rotor_Left", (90, 0, 0), 0.92),
            ("Knee_Coaxial_Motor_Rotor_Right", (90, 0, 0), 0.92),
            ("Knee_Spring_Suspension_Left", (90, 0, 0), 0.95),
            ("Knee_Spring_Suspension_Right", (90, 0, 0), 0.95),
            ("Shin_Metal_Link_Left", (90, 0, 0), 0.88),
            ("Shin_Metal_Link_Right", (90, 0, 0), 0.88),
            ("Wheel_Hub_Shaft_Left", (0, 0, 0), 1.10),
            ("Wheel_Hub_Shaft_Right", (0, 0, 0), 1.10),
        ]),
    ]

    for y_row, items in row_specs:
        valid_items = [(pid, rot, sc) for pid, rot, sc in items if pid in parts]
        n = len(valid_items)
        if n == 0:
            continue
        span_x = 0.82
        knoll_white_mat = br.make_pbr_mat("Mat_Knoll_WarmPearl", (0.76, 0.77, 0.76), roughness=0.38, metallic=0.02, coat=0.18)
        for i, (pid, rot_deg, sc) in enumerate(valid_items):
            src = parts[pid]
            dup = src.copy()
            dup.data = src.data.copy()
            dup.name = f"Knoll_{pid}"
            dup.parent = knoll_root
            scene.collection.objects.link(dup)

            # Reset to pure crisp solid PBR material (warm pearl tint for white shells so they pop crisply off #F4F3EE paper!)
            dup.data.materials.clear()
            m_cls = br.classify_freecad_material(pid, mats)
            dup.data.materials.append(knoll_white_mat if m_cls == mats["matte_white"] else m_cls)

            # Center mesh vertices around local geometric centroid, apply display rotation & scale, rest flush on Z=0
            me = dup.data
            if len(me.vertices) > 0:
                xs = [v.co.x for v in me.vertices]
                ys = [v.co.y for v in me.vertices]
                zs = [v.co.z for v in me.vertices]
                cx, cy, cz = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs))
                rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix()
                for v in me.vertices:
                    p = (v.co - Vector((cx, cy, cz))) * sc
                    v.co = rot_m @ p
                me.update()
                z_min = min(v.co.z for v in me.vertices)
            else:
                z_min = 0.0

            x_pos = -span_x * 0.5 + (i + 0.5) * (span_x / n)
            dup.location = Vector((x_pos, y_row, -z_min + 0.001))
            dup.rotation_euler = Euler((0, 0, 0), "XYZ")
            dup.scale = Vector((1, 1, 1))

    # =========================================================================
    # BOTTOM MICRODUCK FASTENER ROWS (y = -0.175 & y = -0.212):
    # Real 3D screws (head + shank), DIN 6325 shear dowels, brass heat-set inserts & steel bearings!
    # =========================================================================
    def add_screw(name, x, y, shank_len, shank_r, head_r, head_h, mat):
        # Aligned horizontally along -Y (Microduck vertical screw-comb orientation in top-down view!)
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=shank_r, depth=shank_len, location=(x, y - shank_len * 0.5, head_r))
        sh = bpy.context.active_object
        sh.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0), "XYZ")
        bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=head_r, depth=head_h, location=(x, y + head_h * 0.5, head_r))
        hd = bpy.context.active_object
        hd.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0), "XYZ")
        for o in (sh, hd):
            o.data.materials.clear()
            o.data.materials.append(mat)
            o.parent = knoll_root
        sh.name = f"{name}_shank"
        hd.name = f"{name}_head"

    # Row A (y = -0.168): 28x M2.5x8 stainless screws + 8x DIN 6325 Ø3x8 hardened steel shear dowels (bold editorial legibility!)
    n_row_a = 36
    for i in range(n_row_a):
        x = -0.37 + i * (0.74 / (n_row_a - 1))
        if i < 28:
            add_screw(f"Knoll_M25_{i}", x, -0.168, 0.017, 0.0022, 0.0044, 0.0036, mats["steel"])
        else:
            bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.0028, depth=0.018, location=(x, -0.176, 0.0030))
            pin = bpy.context.active_object
            pin.name = f"Knoll_Dowel_{i}"
            pin.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0), "XYZ")
            pin.data.materials.append(mats["steel"])
            pin.parent = knoll_root

    # Row B (y = -0.208): 22x M1.6 micro black oxide screws + 14x M2.5 knurled brass heat-set inserts + 4x bearings
    n_row_b = 40
    for i in range(n_row_b):
        x = -0.37 + i * (0.74 / (n_row_b - 1))
        if i < 22:
            add_screw(f"Knoll_M16_{i}", x, -0.208, 0.013, 0.0017, 0.0034, 0.0028, mats["charcoal"])
        elif i < 36:
            bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.0035, depth=0.0095, location=(x, -0.212, 0.0036))
            ins = bpy.context.active_object
            ins.name = f"Knoll_BrassInsert_{i}"
            ins.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0), "XYZ")
            ins.data.materials.append(mats["brass"])
            ins.parent = knoll_root
        else:
            bpy.ops.mesh.primitive_torus_add(
                major_radius=0.0062, minor_radius=0.0021,
                major_segments=20, minor_segments=10,
                location=(x + 0.003, -0.212, 0.0024)
            )
            brg = bpy.context.active_object
            brg.name = f"Knoll_Bearing_{i}"
            brg.data.materials.append(mats["steel"])
            brg.parent = knoll_root

    return knoll_root


def build_scene():
    br.clear_scene()
    build_microduck_paper_studio()
    cam, cam_tgt, ortho_cam = create_cameras()
    mats = br.build_studio_material_map()

    rig = br.build_kinematic_rig("Beni")
    parts = br.import_freecad_internals(rig, mats=mats)

    # Load parts_manifest.json for exact top_module membership!
    manifest_by_id = {}
    if os.path.exists(MANIFEST_PATH):
        with open(MANIFEST_PATH, "r", encoding="utf-8") as mf:
            for item in json.load(mf).get("parts", []):
                manifest_by_id[item["id"]] = item

    # Hide optional off-road wheels in standard teardown assembly
    for pid, obj in parts.items():
        if "offroad" in pid.lower():
            obj.hide_render = True
            obj.hide_viewport = True

    # Build flat-lay knolling showcase BEFORE converting main rig parts to ghost-switchable shaders
    build_flatlay_knolling_stage(parts, mats)

    # Classify every standard part into fine Microduck ghost-highlight groups matching the 8 FreeCAD modules!
    ghost_map = {}
    groups = {
        "shells": [],
        "bat_shell": [],
        "bat_core": [],
        "frame": [],
        "elec": [],
        "head_shell": [],
        "head_core": [],
        "hip_motor": [],
        "l_leg_shell": [],
        "l_leg_core": [],
        "r_leg_shell": [],
        "r_leg_core": [],
    }
    for pid, obj in parts.items():
        if "offroad" in pid.lower():
            continue
        tm = manifest_by_id.get(pid, {}).get("top_module", "")
        if tm == "Mod_01_Main_Housing_Shells":
            tag = "shells"
        elif tm == "Mod_02_Battery_Pack":
            tag = "bat_shell" if pid in ("Battery_Pack_Housing", "Battery_QuickRelease_Latch", "Battery_Pack_Gasket") else "bat_core"
        elif tm == "Mod_03_Chassis_Frame_And_Bay":
            tag = "frame"
        elif tm == "Mod_04_Torso_Power_Electronics":
            tag = "elec"
        elif tm == "Mod_05_Head_Gimbal_Module":
            tag = "head_shell" if pid in ("Head_Upper_Shell", "Head_Lower_Shell", "Head_Front_Faceplate", "Head_Ear_Left", "Head_Ear_Right") else "head_core"
        elif tm == "Mod_06_Central_Hip_Motor_Module":
            tag = "hip_motor"
        elif tm == "Mod_07_Left_Leg_Assembly":
            tag = "l_leg_shell" if pid in ("Thigh_Outer_Shell_Left", "Thigh_Service_Cover_Left") else "l_leg_core"
        elif tm == "Mod_08_Right_Leg_Assembly":
            tag = "r_leg_shell" if pid in ("Thigh_Outer_Shell_Right", "Thigh_Service_Cover_Right") else "r_leg_core"
        else:
            tag = "frame"
        groups[tag].append(obj)
        br.make_microduck_ghost_switchable(obj, ghost_map, tag)

    ALL_TAGS = list(groups.keys())

    def set_ghost_state(frame, solid_tags, custom_factors=None):
        custom = custom_factors or {}
        for t in ALL_TAGS:
            fac = custom.get(t, 0.0 if t in solid_tags else 1.0)
            br.keyframe_ghost_group(ghost_map, t, fac, frame)

    def kf_move(objs, delta_xyz, frame):
        for o in objs:
            if o is None:
                continue
            o.location = Vector(delta_xyz)
            o.keyframe_insert("location", frame=frame)

    p = lambda name: parts.get(name)
    head_upper_group = [o for o in (p("Head_Upper_Shell"), p("Head_Ear_Left"), p("Head_Ear_Right")) if o]
    head_front_plate = [o for o in (p("Head_Front_Faceplate"), p("Eye_Diffuser_Left"), p("Eye_Diffuser_Right")) if o]
    bat_all = groups["bat_shell"] + groups["bat_core"]
    l_knee_pull = [o for o in (p("Knee_Coaxial_Motor_Rotor_Left"), p("Knee_Motor_Copper_Stator_Left"), p("Leg_FOC_ESC_Board_Left")) if o]
    l_wheel_pull = [o for k, o in parts.items() if ("Wheel_Standard" in k or "Wheel_Hub_Cap" in k) and "Left" in k]
    r_wheel_pull = [o for k, o in parts.items() if ("Wheel_Standard" in k or "Wheel_Hub_Cap" in k) and "Right" in k]

    # Vascular pulse orbs (cyan = data/ISP/control, amber = 14.8V 4S power)
    orbs_pwr = [build_pulse_orb(f"Pulse_Power_{i}", rig["Base"], mats["power_amber"], 0.0038) for i in range(4)]
    orbs_sig = [build_pulse_orb(f"Pulse_Data_{i}", rig["Base"], mats["signal_cyan"], 0.0034) for i in range(3)]
    br.keyframe_visibility(orbs_pwr + orbs_sig, False, 1)

    stand_z = br.compute_stand_z(*br.POSE_STAND[:2])
    fold_z = 0.044

    # Initialize all part offsets = 0 & all solid at frame 1
    all_std_objs = [o for lst in groups.values() for o in lst]
    kf_move(all_std_objs, (0, 0, 0), 1)
    set_ghost_state(1, ALL_TAGS)

    # =========================================================================
    # ACT 1 (Frames 1 - 96): HERO REVEAL & FOLDED -> STANDING UNFOLD
    # =========================================================================
    br.set_rig_pose(rig, root_loc=(0, 0, fold_z), root_rot_euler=(0, 0, 0),
                    l1=br.POSE_FOLDED[0], r1=br.POSE_FOLDED[1],
                    l2=br.POSE_FOLDED[2], r2=br.POSE_FOLDED[3], head_yaw=0.0, frame=1)
    br.set_rig_pose(rig, root_loc=(0, 0, fold_z), root_rot_euler=(0, 0, 0),
                    l1=br.POSE_FOLDED[0], r1=br.POSE_FOLDED[1],
                    l2=br.POSE_FOLDED[2], r2=br.POSE_FOLDED[3], head_yaw=0.0, frame=20)
    br.set_rig_pose(rig, root_loc=(0, 0, 0.090), root_rot_euler=(0, math.radians(-7), 0),
                    l1=1.70, r1=1.70, l2=0.78, r2=0.78, head_yaw=0.0, frame=48)
    br.set_rig_pose(rig, root_loc=(0, 0, stand_z), root_rot_euler=(0, 0, 0),
                    l1=0.30, r1=0.30, l2=0.50, r2=0.50, head_yaw=0.0, frame=72)
    br.set_rig_pose(rig, root_loc=(0, 0, stand_z), root_rot_euler=(0, 0, 0),
                    l1=0.30, r1=0.30, l2=0.50, r2=0.50, head_yaw=math.radians(22), frame=86)
    br.set_rig_pose(rig, root_loc=(0, 0, stand_z), root_rot_euler=(0, 0, 0),
                    l1=0.30, r1=0.30, l2=0.50, r2=0.50, head_yaw=0.0, frame=96)

    # Slight right-of-center Microduck framing leaving bottom-left clean for editorial typography!
    kf_cam(cam, cam_tgt, (0.48, 0.34, 0.18), (-0.015, -0.025, 0.095), 1, lens=48.0)
    kf_cam(cam, cam_tgt, (0.50, 0.38, 0.25), (-0.010, -0.030, 0.125), 72, lens=48.0)
    kf_cam(cam, cam_tgt, (0.44, 0.42, 0.26), (-0.010, -0.025, 0.135), 96, lens=50.0)

    # =========================================================================
    # ACT 2 (Frames 97 - 228): OPEN THE HEAD — X5 + A350 + OV50H + NECK STOP
    # Rest of robot fades to crisp Microduck translucent graphite linework!
    # =========================================================================
    set_ghost_state(96, ALL_TAGS)
    set_ghost_state(112, ["head_core", "head_shell"])
    kf_move(head_upper_group, (0, 0, 0), 104)
    kf_move(head_front_plate, (0, 0, 0), 104)
    kf_move(head_upper_group, (0.0, 0.0, 0.048), 132)
    kf_move(head_front_plate, (0.048, 0.0, 0.0), 132)
    # Then head shell itself ghosts softly (0.92) so Sunrise X5 + A350 ISP + OV50H + hollow neck stand out like Microduck t=7s!
    set_ghost_state(136, ["head_core", "head_shell"])
    set_ghost_state(152, ["head_core"], custom_factors={"head_shell": 0.92})

    # Clean exterior orbit around head (never clipping top edge or passing through center!)
    kf_cam(cam, cam_tgt, (0.44, 0.34, 0.25), (0.0, -0.015, 0.175), 124, lens=48.0)
    kf_cam(cam, cam_tgt, (0.38, -0.32, 0.24), (0.0, 0.012, 0.172), 178, lens=50.0)
    kf_cam(cam, cam_tgt, (-0.36, -0.28, 0.24), (0.0, 0.010, 0.168), 210, lens=50.0)

    # Demonstrate ±298° neck yaw rotation while internals are exposed
    br.set_rig_pose(rig, root_loc=(0, 0, stand_z), l1=0.30, r1=0.30, l2=0.50, r2=0.50, head_yaw=0.0, frame=156)
    br.set_rig_pose(rig, root_loc=(0, 0, stand_z), l1=0.30, r1=0.30, l2=0.50, r2=0.50, head_yaw=math.radians(48), frame=184)
    br.set_rig_pose(rig, root_loc=(0, 0, stand_z), l1=0.30, r1=0.30, l2=0.50, r2=0.50, head_yaw=math.radians(-32), frame=208)
    br.set_rig_pose(rig, root_loc=(0, 0, stand_z), l1=0.30, r1=0.30, l2=0.50, r2=0.50, head_yaw=0.0, frame=226)

    # Re-close head smoothly
    kf_move(head_upper_group, (0.0, 0.0, 0.048), 212)
    kf_move(head_front_plate, (0.048, 0.0, 0.0), 212)
    kf_move(head_upper_group, (0, 0, 0), 228)
    kf_move(head_front_plate, (0, 0, 0), 228)

    # =========================================================================
    # ACT 3 (Frames 229 - 372): POWER IN THE BODY & BATTERY VASCULAR CHAIN
    # Detachable Mod_02_Battery_Pack pulls out showing 9-pin mating connector,
    # battery shell fades to ghost revealing 4x18650 + BMS + internal copper leads,
    # animated amber/cyan pulses flow along BC-2 PDB -> legs & head!
    # =========================================================================
    set_ghost_state(228, ["head_core"], custom_factors={"head_shell": 0.92})
    set_ghost_state(244, ["elec", "bat_shell", "bat_core"])

    # Clean wide exterior orbit along +Y side (NEVER crossing through (0,0)!)
    kf_cam(cam, cam_tgt, (-0.46, 0.36, 0.23), (-0.020, -0.018, 0.115), 248, lens=48.0)
    # Battery pack slides smoothly rearward (-X) out of Battery_Bay_Housing, revealing 9-pin connector!
    kf_move(bat_all, (0, 0, 0), 252)
    kf_move(bat_all, (-0.068, 0.0, 0.0), 282)
    # Ghost the white battery pack shell -> exposes 4x18650 blue cells + nickel busbars + 4S BMS + 9-pin copper leads!
    set_ghost_state(282, ["elec", "bat_shell", "bat_core"])
    set_ghost_state(296, ["elec", "bat_core"], custom_factors={"bat_shell": 0.94})

    kf_cam(cam, cam_tgt, (-0.28, 0.44, 0.22), (-0.025, -0.012, 0.115), 308, lens=48.0)
    # Slide battery back in & engage 9-pin blades -> trigger full vascular electrical pulse flow!
    kf_move(bat_all, (-0.068, 0.0, 0.0), 314)
    kf_move(bat_all, (0, 0, 0), 336)
    kf_cam(cam, cam_tgt, (0.14, 0.48, 0.21), (0.0, -0.015, 0.115), 336, lens=48.0)
    kf_cam(cam, cam_tgt, (0.42, 0.36, 0.21), (0.0, -0.018, 0.115), 364, lens=48.0)

    # Vascular electrical pulses (14.8V amber: Battery -> 9-Pin -> PDB -> Hip/Knee/Wheel; Cyan: X5 <-> PDB <-> Stereo/IMU)
    animate_pulse_path(orbs_pwr[0], [(-0.048, 0.0, -0.010), (-0.020, 0.0, 0.018), (-0.010, 0.0, -0.008), (0.039, 0.024, -0.012)], 320, 368, loops=2)
    animate_pulse_path(orbs_pwr[1], [(-0.048, 0.0, -0.010), (-0.020, 0.0, 0.018), (-0.010, 0.0, -0.008), (0.039, -0.024, -0.012)], 320, 368, loops=2)
    animate_pulse_path(orbs_pwr[2], [(-0.010, 0.0, -0.008), (0.0, 0.048, 0.0), (-0.055, 0.068, -0.025), (-0.025, 0.080, -0.075)], 322, 368, loops=2)
    animate_pulse_path(orbs_pwr[3], [(-0.010, 0.0, -0.008), (0.0, -0.048, 0.0), (-0.055, -0.068, -0.025), (-0.025, -0.080, -0.075)], 322, 368, loops=2)
    animate_pulse_path(orbs_sig[0], [(0.0, 0.0, 0.062), (0.0, 0.0, 0.025), (-0.010, 0.0, -0.008), (0.015, 0.0, -0.034), (0.054, 0.0, 0.006)], 318, 368, loops=2)
    animate_pulse_path(orbs_sig[1], [(0.054, 0.0, 0.006), (0.015, 0.0, -0.034), (-0.010, 0.0, -0.008), (0.0, 0.0, 0.062)], 324, 368, loops=2)
    animate_pulse_path(orbs_sig[2], [(0.0, 0.0, 0.062), (0.0, 0.0, 0.020), (0.039, 0.024, -0.012)], 324, 368, loops=2)

    # =========================================================================
    # ACT 4 (Frames 373 - 540): SYMMETRIC WHEEL-LEG & BELT / 4-BAR DRIVETRAIN
    # Mod_06 (Hip motors + belts) + Mod_07/08 core solid; torso/head/battery ghosted!
    # =========================================================================
    set_ghost_state(372, ["elec", "bat_core"], custom_factors={"bat_shell": 0.94})
    set_ghost_state(388, ["hip_motor", "l_leg_core", "r_leg_core"], custom_factors={"l_leg_shell": 0.92, "r_leg_shell": 0.92})

    kf_cam(cam, cam_tgt, (0.14, 0.46, 0.16), (-0.01, 0.045, 0.095), 392, lens=54.0)
    # Live leg articulation demonstrating hip belt + 4-bar crank/spring pushrod/shin rocker + wheel rotation!
    br.set_rig_pose(rig, root_loc=(0, 0, stand_z), l1=0.30, r1=0.30, l2=0.50, r2=0.50, lw=0.0, rw=0.0, frame=394)
    br.set_rig_pose(rig, root_loc=(0, 0, stand_z), l1=0.60, r1=0.60, l2=0.14, r2=0.14, lw=1.6, rw=1.6, frame=420)
    br.set_rig_pose(rig, root_loc=(0, 0, stand_z), l1=0.08, r1=0.08, l2=0.82, r2=0.82, lw=3.2, rw=3.2, frame=446)
    br.set_rig_pose(rig, root_loc=(0, 0, stand_z), l1=0.30, r1=0.30, l2=0.50, r2=0.50, lw=4.2, rw=4.2, frame=466)

    # Axial pull-apart of Left Coaxial Knee Motor + Left/Right Quick-Release Star-Spline Wheels!
    kf_move(l_knee_pull, (0, 0, 0), 466)
    kf_move(l_wheel_pull, (0, 0, 0), 466)
    kf_move(r_wheel_pull, (0, 0, 0), 466)
    kf_move(l_knee_pull, (0.0, -0.045, 0.0), 490)
    kf_move(l_wheel_pull, (0.0, 0.048, 0.0), 490)
    kf_move(r_wheel_pull, (0.0, -0.048, 0.0), 490)

    kf_cam(cam, cam_tgt, (0.42, 0.28, 0.18), (0.0, 0.0, 0.095), 494, lens=50.0)
    kf_cam(cam, cam_tgt, (0.46, -0.34, 0.20), (0.0, 0.0, 0.100), 524, lens=50.0)

    kf_move(l_knee_pull, (0.0, -0.045, 0.0), 516)
    kf_move(l_wheel_pull, (0.0, 0.048, 0.0), 516)
    kf_move(r_wheel_pull, (0.0, -0.048, 0.0), 516)
    kf_move(l_knee_pull, (0, 0, 0), 538)
    kf_move(l_wheel_pull, (0, 0, 0), 538)
    kf_move(r_wheel_pull, (0, 0, 0), 538)

    # =========================================================================
    # ACT 5 (Frames 541 - 660): "Up, and apart." -> "Back on its wheels."
    # All 8 Modules return to crisp solid PBR, explode cleanly, then snap back!
    # =========================================================================
    set_ghost_state(540, ["hip_motor", "l_leg_core", "r_leg_core"], custom_factors={"l_leg_shell": 0.92, "r_leg_shell": 0.92})
    set_ghost_state(554, ALL_TAGS)

    explode_vectors = {
        "shells":      (0.048,  0.000,  0.024),
        "bat_shell":   (-0.082, 0.000, -0.010),
        "bat_core":    (-0.115, 0.000, -0.010),
        "frame":       (0.000,  0.000,  0.000),
        "elec":        (0.000,  0.000, -0.036),
        "head_shell":  (0.000,  0.000,  0.088),
        "head_core":   (0.000,  0.000,  0.048),
        "hip_motor":   (0.058,  0.000, -0.018),
        "l_leg_shell": (0.000,  0.082,  0.010),
        "l_leg_core":  (0.000,  0.046,  0.000),
        "r_leg_shell": (0.000, -0.082,  0.010),
        "r_leg_core":  (0.000, -0.046,  0.000),
    }
    for tag, vec in explode_vectors.items():
        kf_move(groups[tag], (0, 0, 0), 556)
        kf_move(groups[tag], vec, 588)
        kf_move(groups[tag], vec, 616)
        kf_move(groups[tag], (0, 0, 0), 642)

    kf_cam(cam, cam_tgt, (0.66, 0.50, 0.30), (-0.01, -0.015, 0.135), 560, lens=40.0)
    kf_cam(cam, cam_tgt, (0.72, -0.48, 0.32), (-0.01, -0.010, 0.145), 606, lens=38.0)
    kf_cam(cam, cam_tgt, (0.50, 0.38, 0.24), (-0.01, -0.020, 0.120), 656, lens=48.0)

    # =========================================================================
    # ACT 6 (Frames 661 - 864): ORTHOGRAPHIC FLAT-LAY KNOLLING + SCREW ROWS!
    # Switch active scene camera cleanly to FlatLayOrthoCam via timeline markers!
    # =========================================================================
    scene = bpy.context.scene
    scene.timeline_markers.clear()
    m1 = scene.timeline_markers.new("Cam_Studio", frame=1)
    m1.camera = cam
    m2 = scene.timeline_markers.new("Cam_FlatLay", frame=661)
    m2.camera = ortho_cam

    # Gentle horizontal zoom/drift on flat-lay knolling (661-744 & 817-864); 745-816 slides cleanly over paper for PCB + Wiring overlays!
    ortho_cam.location = Vector((5.0, 0.02, 1.20))
    ortho_cam.data.ortho_scale = 1.06
    ortho_cam.keyframe_insert("location", frame=661)
    ortho_cam.data.keyframe_insert("ortho_scale", frame=661)

    ortho_cam.location = Vector((5.0, -0.01, 1.20))
    ortho_cam.data.ortho_scale = 0.96
    ortho_cam.keyframe_insert("location", frame=740)
    ortho_cam.data.keyframe_insert("ortho_scale", frame=740)

    # Pan cleanly onto empty warm paper side during PCB gallery & Wiring schematic (745-816) so 2D graphics sit on pure paper!
    ortho_cam.location = Vector((6.20, 0.0, 1.20))
    ortho_cam.data.ortho_scale = 0.96
    ortho_cam.keyframe_insert("location", frame=746)
    ortho_cam.keyframe_insert("location", frame=814)

    # Glide back onto full flat-lay knolling + screw rows for Microduck finale (817-864)!
    ortho_cam.location = Vector((5.0, -0.005, 1.20))
    ortho_cam.data.ortho_scale = 0.98
    ortho_cam.keyframe_insert("location", frame=822)
    ortho_cam.data.keyframe_insert("ortho_scale", frame=822)
    ortho_cam.location = Vector((5.0, -0.005, 1.20))
    ortho_cam.data.ortho_scale = 0.95
    ortho_cam.keyframe_insert("location", frame=864)
    ortho_cam.data.keyframe_insert("ortho_scale", frame=864)

    # Smooth F-curves on camera & rig
    for obj in list(rig.values()) + [cam, cam_tgt, ortho_cam]:
        br.smooth_fcurves(obj)

    scene.frame_start = 1
    scene.frame_end = 864
    return scene


def main():
    cfg = parse_args()
    scene = build_scene()
    br.configure_render_engine(
        engine=cfg["engine"],
        width=cfg["width"],
        height=cfg["height"],
        fps=24,
        samples=cfg["samples"],
        use_gpu=True,
    )
    # Balanced Microduck warm paper exposure (+0.10 keeps #F2F1EC border luma ~224 while giving crisp depth on white shells!)
    scene.view_settings.exposure = 0.10

    os.makedirs(os.path.dirname(BLEND_OUT), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print(f"[video1] Saved {BLEND_OUT}", flush=True)

    if cfg["mode"] == "save_only":
        return

    if cfg["mode"] == "preview":
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        preview_frames = [12, 72, 132, 178, 282, 336, 420, 494, 598, 650, 700, 845]
        for f in preview_frames:
            scene.frame_set(f)
            # Explicitly apply timeline marker camera in headless batch!
            scene.camera = bpy.data.objects["FlatLayOrthoCam"] if f >= 661 else bpy.data.objects["StudioCam"]
            scene.render.filepath = os.path.join(PREVIEW_DIR, f"preview_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
            print(f"[video1] Preview frame {f} -> {scene.render.filepath}", flush=True)
    else:
        os.makedirs(OUT_ROOT, exist_ok=True)
        for f in range(cfg["start"], cfg["end"] + 1, cfg["step"]):
            out_png = os.path.join(OUT_ROOT, f"frame_{f:04d}.png")
            if os.path.exists(out_png) and os.path.getsize(out_png) > 10000:
                continue
            scene.frame_set(f)
            scene.camera = bpy.data.objects["FlatLayOrthoCam"] if f >= 661 else bpy.data.objects["StudioCam"]
            scene.render.filepath = out_png
            bpy.ops.render.render(write_still=True)
            if f % 48 == 0 or f == cfg["end"]:
                print(f"[video1] Rendered frame {f}/{cfg['end']}", flush=True)


if __name__ == "__main__":
    main()
