"""
CORE DELIVERABLE #2 — Video 2: Beni 4K Official-Launch Reference-Aligned Capabilities (38.0s @ 24fps = 912 frames)
Fast GPU rendering via Blender 4.5 LTS EEVEE Next (~0.35-0.6s/frame on GTX 1060).

Design Principles (per User Specification & docs/video2_reference_layout_spec.json):
  - ZERO ugly trees, ZERO grass blades, ZERO green lawn, ZERO stick-figure/boxy humans!
  - Sleek minimalist architectural 3D studio space (warm matte limestone/porcelain infinity stage,
    sculpted curved brushed-aluminum & terracotta obstacles, continuous undulating topographic studio
    wave terrain, and smooth Subdivision-surface sculpted clay/porcelain studio mannequins).
  - Exact 8-shot choreography strictly aligned frame-by-frame to Mondo Robotics' official launch video
    (reference/videos/official_launch/Meet Beni, Your First Camera Robot by Mondo Robotics.mp4):
      Shot 01 (  1 - 108, eval  78 -> ref 00:14): Folded unfold & hero reveal (cx=0.65, cy=0.52, h=0.42)
      Shot 02 (109 - 228, eval 168 -> ref 00:22): High-speed follow & OV50H live lock (cx=0.50, cy=0.54, h=0.52)
      Shot 03 (229 - 348, eval 294 -> ref 00:32): Vertical 25.4 cm jump onto sculpted curved podium (cx=0.59, cy=0.56, h=0.39)
      Shot 04 (349 - 468, eval 408 -> ref 00:36): Obstacle dodge with glowing cyan path & coral hazard zone (cx=0.53, cy=0.66, h=0.22)
      Shot 05 (469 - 588, eval 516 -> ref 00:48): Sculpted curb flip-over & autonomous 7-DOF self-recovery (cx=0.54, cy=0.57, h=0.38)
      Shot 06 (589 - 708, eval 648 -> ref 01:16): AI orbit tracking 3 sculpted porcelain studio dancers (cx=0.34, cy=0.70, h=0.24)
      Shot 07 (709 - 828, eval 768 -> ref 01:30): Continuous undulating architectural wave terrain + 4-axis stabilization (cx=0.57, cy=0.57, h=0.46)
      Shot 08 (829 - 912, eval 882 -> ref 02:38): Pure warm-ivory studio endcard (cx=0.54, cy=0.55, h=0.29)
  - Renders BOTH Main Camera (1280x720 -> 1080p) AND real OV50H Head Camera POV (480x270 -> top-right PIP)!
  - Exports exact 3D-projected Beni bounding box telemetry to deliveries/video2_frame_telemetry.json for Formal Verification!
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
SPEC_PATH = os.path.join(REPO_ROOT, "docs", "video2_reference_layout_spec.json")
OUT_MAIN = os.path.join(REPO_ROOT, "deliveries", "video2_main_frames")
OUT_POV = os.path.join(REPO_ROOT, "deliveries", "video2_pov_frames")
PREVIEW_DIR = os.path.join(REPO_ROOT, "deliveries", "video2_preview")
TELEM_OUT = os.path.join(REPO_ROOT, "deliveries", "video2_frame_telemetry.json")
BLEND_OUT = os.path.join(REPO_ROOT, "blender", "beni_video2_capabilities.blend")

PODIUM_H = 0.254  # Exact official 10 in / 25.4 cm max jump height!


def wave_terrain_z(x, y):
    """Smooth continuous architectural topographic wave terrain across Zone 6 (X in [34.2 .. 42.8], ZERO green!)."""
    if x < 34.2 or x > 42.8:
        return 0.0
    env = math.sin(math.pi * (x - 34.2) / 8.6)
    # Deep smooth sculptural terracotta dunes so L/R independent suspension & 4-axis stabilization read vividly!
    return env * (0.056 * math.sin((x - 34.2) * 1.55 + y * 1.95) + 0.032 * math.cos((x - 34.2) * 2.65 - y * 1.45) + 0.032)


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
        "pov_samples": 12,
        "width": 1280,
        "height": 720,
        "start": 1,
        "end": 912,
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
        elif k == "--pov-samples" and i + 1 < len(argv):
            cfg["pov_samples"] = int(argv[i + 1]); i += 2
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


def add_subsurf(obj, levels=2):
    mod = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def add_bevel(obj, width=0.02, segments=3):
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def make_architectural_stone_mat(name, base_rgb, vein_rgb, roughness=0.58, scale=1.8):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = 0.25
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.55

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (*vein_rgb, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (*base_rgb, 1.0)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.005

    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_architectural_studio_world():
    """Minimalist high-craft gallery architectural 3D space (ZERO trees, ZERO grass, ZERO green, ZERO ugly blocks!)."""
    scene = bpy.context.scene

    # Warm museum-studio atmospheric world (clean alabaster-stone sky gradient, zero green!)
    world = bpy.data.worlds.new("ArchitecturalStudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.42

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.48, 0.46, 0.43, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.28)
    e_mid.color = (0.64, 0.63, 0.60, 1.0)
    ramp.color_ramp.elements[-1].position = 0.85
    ramp.color_ramp.elements[-1].color = (0.46, 0.56, 0.70, 1.0)

    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Architectural sunlit gallery lighting (rich sculpted shadows + crisp separation for white Beni!)
    sun_data = bpy.data.lights.new("Gallery_Key_Sun", type="SUN")
    sun_data.energy = 3.2
    sun_data.angle = math.radians(1.8)
    sun_data.color = (1.0, 0.95, 0.88)
    sun = bpy.data.objects.new("Gallery_Key_Sun", sun_data)
    scene.collection.objects.link(sun)
    sun.rotation_euler = Euler((math.radians(52.0), math.radians(10.0), math.radians(-38.0)), "XYZ")

    rim_data = bpy.data.lights.new("Gallery_Rim_Sun", type="SUN")
    rim_data.energy = 0.75
    rim_data.angle = math.radians(6.0)
    rim_data.color = (0.82, 0.90, 1.0)
    rim = bpy.data.objects.new("Gallery_Rim_Sun", rim_data)
    scene.collection.objects.link(rim)
    rim.rotation_euler = Euler((math.radians(40.0), math.radians(-15.0), math.radians(135.0)), "XYZ")

    # Rich curated architectural material palette (darker warm travertine/basalt so white Beni & cyan path POP!)
    mats = {
        "floor": make_architectural_stone_mat("Mat_Studio_Travertine", (0.44, 0.42, 0.39), (0.31, 0.29, 0.27), roughness=0.50, scale=1.6),
        "podium": make_architectural_stone_mat("Mat_Sculpted_Limestone", (0.34, 0.33, 0.31), (0.24, 0.23, 0.22), roughness=0.48, scale=2.6),
        "terracotta": make_architectural_stone_mat("Mat_Warm_Terracotta", (0.62, 0.26, 0.14), (0.42, 0.16, 0.08), roughness=0.52, scale=2.2),
        "wave_sand": make_architectural_stone_mat("Mat_Wave_Sandstone", (0.50, 0.32, 0.21), (0.30, 0.18, 0.11), roughness=0.60, scale=2.4),
        "alu_brush": br.make_pbr_mat("Mat_Brushed_Titanium", (0.62, 0.65, 0.70), roughness=0.24, metallic=0.92),
        "slate_dark": br.make_pbr_mat("Mat_Architectural_Slate", (0.11, 0.12, 0.14), roughness=0.38, metallic=0.22, coat=0.16),
        "brass": br.make_pbr_mat("Mat_Sculpt_Brass", (0.82, 0.60, 0.18), roughness=0.20, metallic=0.95),
        "porcelain": br.make_pbr_mat("Mat_Sculpt_Porcelain", (0.76, 0.73, 0.68), roughness=0.30, metallic=0.04, coat=0.28),
        "clay_warm": br.make_pbr_mat("Mat_Sculpt_Clay", (0.28, 0.30, 0.34), roughness=0.40, metallic=0.12, coat=0.18),
        "cyan_path": br.make_pbr_mat("Mat_Dodge_Cyan", (0.02, 0.85, 1.0), roughness=0.10, emission=(0.04, 0.92, 1.0), emission_strength=6.8, alpha=0.88),
        "hazard_coral": br.make_pbr_mat("Mat_Hazard_Coral", (0.98, 0.20, 0.10), roughness=0.12, emission=(0.98, 0.22, 0.12), emission_strength=5.4, alpha=0.90),
        "white_cyc": br.make_pbr_mat("Mat_Pure_White_Cyc", (0.94, 0.935, 0.92), roughness=0.82, emission=(0.94, 0.935, 0.92), emission_strength=0.65),
    }

    # Main Expansive Seamless Architectural Floor (X in [-6 .. 45], Y in [-14 .. 14])
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(20.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "Gallery_Main_Floor"
    floor.scale = (54.0, 30.0, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    floor.data.materials.append(mats["floor"])

    # Sleek architectural curved backdrop arches spanning the gallery corridor (+Y side, giving depth & motion parallax!)
    for idx, ax in enumerate(range(-2, 44, 4)):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=3.2, minor_radius=0.14,
            major_segments=36, minor_segments=14,
            location=(float(ax), 4.6, 0.0),
            rotation=(math.radians(90.0), 0.0, 0.0),
        )
        arch = bpy.context.active_object
        arch.name = f"Gallery_Curved_Arch_{idx}"
        arch.scale = (0.75, 1.0, 1.05)
        for p in arch.data.polygons:
            p.use_smooth = True
        arch.data.materials.append(mats["podium"] if idx % 2 == 0 else mats["alu_brush"])

    # Subtle inlaid brushed-metal lane guide strips along X (adds crisp sense of speed in Shot 1 & Shot 2!)
    for sy in (-1.35, 1.35):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(10.0, sy, 0.002))
        strip = bpy.context.active_object
        strip.name = f"Floor_Guide_Strip_{sy:+.1f}"
        strip.scale = (30.0, 0.035, 0.004)
        bpy.ops.object.transform_apply(scale=True)
        strip.data.materials.append(mats["alu_brush"])

    # =========================================================================
    # ZONE 2 (Shot 3): SCULPTED CURVED 25.4 cm JUMP PODIUM (NO UGLY BLOCKS!)
    # =========================================================================
    # Smooth beveled capsule/elliptical architectural jump plinth at X = 9.0..12.2, top Z = 0.254 m
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.55, depth=PODIUM_H, location=(11.15, 0.0, PODIUM_H * 0.5))
    pod = bpy.context.active_object
    pod.name = "Sculpted_Jump_Podium"
    pod.scale = (1.15, 0.92, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(pod, width=0.032, segments=4)
    pod.data.materials.append(mats["podium"])

    # Warm terracotta inlaid accent rim ring around the 25.4 cm jump edge (highlights exact jump step height!)
    bpy.ops.mesh.primitive_torus_add(
        major_radius=1.53, minor_radius=0.016,
        major_segments=48, minor_segments=12,
        location=(11.15, 0.0, PODIUM_H - 0.024),
    )
    pod_ring = bpy.context.active_object
    pod_ring.name = "Jump_Podium_Terracotta_Rim"
    pod_ring.scale = (1.15, 0.92, 1.0)
    for p in pod_ring.data.polygons:
        p.use_smooth = True
    pod_ring.data.materials.append(mats["terracotta"])

    # =========================================================================
    # ZONE 3 (Shot 4): SCULPTED CURVED OBSTACLES + GLOWING CYAN DODGE PATH!
    # =========================================================================
    # Smooth organic sculpted S-monolith obstacles (Subsurf curved teardrops & brushed metal fins — ZERO blocks!)
    obs_specs = [
        ("Sculpted_Obstacle_Primary", (16.20, 0.06, 0.34), (0.30, 0.52, 0.34), mats["slate_dark"]),
        ("Sculpted_Obstacle_LeftArch", (15.10, 1.12, 0.42), (0.48, 0.26, 0.42), mats["podium"]),
        ("Sculpted_Obstacle_RightFin", (17.55, -0.95, 0.38), (0.56, 0.24, 0.38), mats["alu_brush"]),
        ("Sculpted_Obstacle_FarPillar", (18.60, 0.72, 0.46), (0.34, 0.34, 0.46), mats["terracotta"]),
    ]
    for oname, oloc, osc, omat in obs_specs:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=1.0, location=oloc)
        ob = bpy.context.active_object
        ob.name = oname
        ob.scale = osc
        bpy.ops.object.transform_apply(scale=True)
        # Flatten bottom cleanly on Z=0
        for v in ob.data.vertices:
            if v.co.z + ob.location.z < 0.0:
                v.co.z = -ob.location.z
        ob.data.update()
        add_subsurf(ob, 1)
        ob.data.materials.append(omat)

    # Coral-red glowing hazard perimeter ellipse around primary obstacle (matching official launch 00:36!)
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.58, minor_radius=0.015,
        major_segments=40, minor_segments=10,
        location=(16.20, 0.06, 0.012),
    )
    haz = bpy.context.active_object
    haz.name = "Obstacle_Hazard_Ring"
    haz.scale = (0.82, 1.12, 0.4)
    haz.data.materials.append(mats["hazard_coral"])

    # Glowing Cyan Active Obstacle-Dodge Path Ribbon curving cleanly around primary obstacle!
    path_pts = []
    for k in range(36):
        u = k / 35.0
        px = 13.6 + u * 5.6
        # Smooth Gaussian S-dodge around obstacle at (16.20, 0.06) -> swings to Y = -0.82!
        py = -0.86 * math.exp(-((px - 16.20) / 1.05) ** 2)
        path_pts.append((px, py))
    p_verts, p_faces = [], []
    hw = 0.115
    for idx, (px, py) in enumerate(path_pts):
        nx, ny = 0.0, 1.0
        if idx + 1 < len(path_pts):
            dx, dy = path_pts[idx + 1][0] - px, path_pts[idx + 1][1] - py
            L = math.hypot(dx, dy) + 1e-6
            nx, ny = -dy / L, dx / L
        p_verts.append((px - nx * hw, py - ny * hw, 0.008))
        p_verts.append((px + nx * hw, py + ny * hw, 0.008))
        if idx > 0:
            i0 = (idx - 1) * 2
            p_faces.append((i0, i0 + 1, i0 + 3, i0 + 2))
    pmesh = bpy.data.meshes.new("Dodge_Cyan_Ribbon_Mesh")
    pmesh.from_pydata(p_verts, [], p_faces)
    pmesh.update()
    prib = bpy.data.objects.new("Obstacle_Dodge_Cyan_Path", pmesh)
    scene.collection.objects.link(prib)
    prib.data.materials.append(mats["cyan_path"])

    # =========================================================================
    # ZONE 4 (Shot 5): SCULPTED CURVED SELF-RECOVERY BUMPER ARC (FLUSH ON Z=0!)
    # =========================================================================
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32, radius=0.056, depth=0.78,
        location=(22.02, 0.0, 0.012),
        rotation=(math.radians(90.0), 0.0, math.radians(14.0)),
    )
    bumper = bpy.context.active_object
    bumper.name = "Sculpted_Recovery_Bumper"
    for p in bumper.data.polygons:
        p.use_smooth = True
    bumper.data.materials.append(mats["terracotta"])

    # =========================================================================
    # ZONE 5 (Shot 6): CIRCULAR ARCHITECTURAL DANCE STAGE (X = 30.0)
    # =========================================================================
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=2.65, depth=0.04, location=(30.0, 0.0, 0.02))
    dstage = bpy.context.active_object
    dstage.name = "Dance_Circular_Stage"
    add_bevel(dstage, width=0.015, segments=3)
    dstage.data.materials.append(mats["podium"])
    bpy.ops.mesh.primitive_torus_add(major_radius=2.62, minor_radius=0.016, major_segments=64, minor_segments=10, location=(30.0, 0.0, 0.04))
    dring = bpy.context.active_object
    dring.name = "Dance_Stage_Brass_Ring"
    dring.data.materials.append(mats["brass"])

    # =========================================================================
    # ZONE 6 (Shot 7): CONTINUOUS UNDULATING ARCHITECTURAL WAVE TERRAIN (NO GREEN!)
    # =========================================================================
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=72, y_subdivisions=36, size=1.0, location=(38.5, 0.0, 0.0))
    wave = bpy.context.active_object
    wave.name = "Architectural_Wave_Terrain"
    wave.scale = (8.8, 5.2, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    for v in wave.data.vertices:
        wx, wy = v.co.x + wave.location.x, v.co.y + wave.location.y
        v.co.z = wave_terrain_z(wx, wy)
    wave.data.update()
    for p in wave.data.polygons:
        p.use_smooth = True
    wave.data.materials.append(mats["wave_sand"])

    # =========================================================================
    # ZONE 7 (Shot 8): PURE WARM-IVORY STUDIO ENDCARD CYCLORAMA (X = 48.0)
    # =========================================================================
    rings, segs = 16, 40
    c_verts = [(48.0, 0.0, 0.0)]
    c_faces = []
    for r_i in range(1, rings + 1):
        u = r_i / rings
        if u <= 0.5:
            rad = (u / 0.5) * 1.8
            z = 0.0
        else:
            t = (u - 0.5) / 0.5
            ang = t * (math.pi * 0.50)
            rad = 1.8 + 1.8 * math.sin(ang)
            z = 1.8 * (1.0 - math.cos(ang))
        for s_i in range(segs):
            a = 2.0 * math.pi * s_i / segs
            c_verts.append((48.0 + rad * math.cos(a), rad * math.sin(a), z))
    for s_i in range(segs):
        c_faces.append((0, 1 + s_i, 1 + (s_i + 1) % segs))
    for r_i in range(1, rings):
        b0, b1 = 1 + (r_i - 1) * segs, 1 + r_i * segs
        for s_i in range(segs):
            sn = (s_i + 1) % segs
            c_faces.append((b0 + s_i, b1 + s_i, b1 + sn, b0 + sn))
    cmesh = bpy.data.meshes.new("Endcard_Cyc_Mesh")
    cmesh.from_pydata(c_verts, [], c_faces)
    cmesh.update()
    for p in cmesh.polygons:
        p.use_smooth = True
    ecyc = bpy.data.objects.new("Endcard_White_Cyclorama", cmesh)
    scene.collection.objects.link(ecyc)
    ecyc.data.materials.append(mats["white_cyc"])

    return mats


def build_sculpted_mannequin(name, mats, body_mat_key="porcelain", accent_mat_key="brass", scale=1.0):
    """
    Build a sleek museum-quality Subdivision-surface sculpted clay/porcelain studio mannequin
    (smooth tapered organic forms + metallic spherical articulation joints — ZERO blocky boxes!).
    Returns dict of animated joint empties: Root, Torso, Head, ArmL, ArmR, LegL, LegR.
    """
    scene = bpy.context.scene
    root = bpy.data.objects.new(f"{name}_Root", None)
    scene.collection.objects.link(root)

    body_mat = mats[body_mat_key]
    acc_mat = mats[accent_mat_key]

    def mk_joint(jname, parent, loc):
        e = bpy.data.objects.new(f"{name}_{jname}", None)
        scene.collection.objects.link(e)
        e.parent = parent
        e.location = Vector(loc) * scale
        return e

    def mk_capsule(cname, parent, loc, rad_xyz, mat):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=12, radius=1.0, location=(0, 0, 0))
        o = bpy.context.active_object
        o.name = f"{name}_{cname}"
        o.parent = parent
        o.location = Vector(loc) * scale
        o.scale = Vector(rad_xyz) * scale
        for p in o.data.polygons:
            p.use_smooth = True
        o.data.materials.append(mat)
        return o

    pelvis = mk_joint("Pelvis", root, (0, 0, 0.90))
    torso = mk_joint("Torso", pelvis, (0, 0, 0.14))
    head = mk_joint("Head", torso, (0, 0, 0.44))
    arm_l = mk_joint("ArmL", torso, (0, 0.21, 0.32))
    arm_r = mk_joint("ArmR", torso, (0, -0.21, 0.32))
    leg_l = mk_joint("LegL", pelvis, (0, 0.10, -0.04))
    leg_r = mk_joint("LegR", pelvis, (0, -0.10, -0.04))

    # Sculpted porcelain forms
    mk_capsule("PelvisSculpt", pelvis, (0, 0, 0.0), (0.11, 0.15, 0.11), body_mat)
    mk_capsule("WaistJoint", pelvis, (0, 0, 0.11), (0.075, 0.095, 0.06), acc_mat)
    mk_capsule("ChestSculpt", torso, (0, 0, 0.18), (0.12, 0.175, 0.20), body_mat)
    mk_capsule("NeckSculpt", torso, (0, 0, 0.39), (0.048, 0.048, 0.075), acc_mat)
    mk_capsule("HeadSculpt", head, (0.01, 0, 0.10), (0.095, 0.085, 0.115), body_mat)

    # Arms (shoulder brass sphere + tapered upper/forearm porcelain)
    for tag, aj in [("L", arm_l), ("R", arm_r)]:
        mk_capsule(f"Shoulder_{tag}", aj, (0, 0, 0), (0.052, 0.052, 0.052), acc_mat)
        mk_capsule(f"UpperArm_{tag}", aj, (0, 0, -0.16), (0.046, 0.044, 0.15), body_mat)
        mk_capsule(f"Elbow_{tag}", aj, (0, 0, -0.31), (0.038, 0.038, 0.038), acc_mat)
        mk_capsule(f"ForeArm_{tag}", aj, (0.03, 0, -0.45), (0.038, 0.036, 0.14), body_mat)

    # Legs (hip brass sphere + sculpted thigh + knee sphere + sculpted calf)
    for tag, lj in [("L", leg_l), ("R", leg_r)]:
        mk_capsule(f"Hip_{tag}", lj, (0, 0, 0), (0.058, 0.058, 0.058), acc_mat)
        mk_capsule(f"Thigh_{tag}", lj, (0, 0, -0.22), (0.068, 0.066, 0.22), body_mat)
        mk_capsule(f"Knee_{tag}", lj, (0, 0, -0.44), (0.048, 0.048, 0.048), acc_mat)
        mk_capsule(f"Calf_{tag}", lj, (0, 0, -0.66), (0.052, 0.050, 0.21), body_mat)
        mk_capsule(f"Foot_{tag}", lj, (0.05, 0, -0.84), (0.10, 0.052, 0.038), acc_mat)

    return {"Root": root, "Pelvis": pelvis, "Torso": torso, "Head": head, "ArmL": arm_l, "ArmR": arm_r, "LegL": leg_l, "LegR": leg_r}


def build_sculpted_glider_board(parent, mats):
    """Sleek curved sculptural hover-longboard beneath the gliding studio mannequin (Shot 2/3/4)."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.14, depth=0.022, location=(0, 0, 0.055))
    deck = bpy.context.active_object
    deck.name = "Sculpted_Glider_Deck"
    deck.scale = (3.4, 1.0, 1.0)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(deck, width=0.008, segments=3)
    deck.data.materials.append(mats["terracotta"])
    deck.parent = parent
    return deck


def solve_aligned_camera(beni_center, beni_approx_h, azim_deg, elev_deg, lens_mm, ref_cx, ref_cy, ref_h):
    """
    Exact analytic 3D-to-2D projection solver: places camera & look-at target so Beni projects to
    EXACT normalized screen coordinates (ref_cx, ref_cy) and height ratio ref_h!
    """
    sensor_h_mm = 36.0 * (9.0 / 16.0)  # 20.25 mm for 16:9
    tan_half_v = (sensor_h_mm * 0.5) / float(lens_mm)
    d = float(beni_approx_h) / max(2.0 * float(ref_h) * tan_half_v, 1e-4)

    az = math.radians(azim_deg)
    el = math.radians(elev_deg)
    # Unit vector from Beni -> Camera
    u_view = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))).normalized()
    cam_loc = Vector(beni_center) + u_view * d

    # Camera basis when looking along -u_view
    fwd = (-u_view).normalized()
    world_up = Vector((0.0, 0.0, 1.0))
    cam_right = fwd.cross(world_up).normalized()
    cam_up = cam_right.cross(fwd).normalized()

    frame_h_at_d = 2.0 * d * tan_half_v
    frame_w_at_d = frame_h_at_d * (16.0 / 9.0)

    # Shift look-at target away from Beni so Beni projects cleanly onto (ref_cx, ref_cy)!
    # ref_cx > 0.5 -> Beni on RIGHT -> camera looks LEFT of Beni (-cam_right)
    # ref_cy > 0.5 -> Beni LOWER -> camera looks ABOVE Beni (+cam_up)
    tgt_loc = (
        Vector(beni_center)
        - (float(ref_cx) - 0.5) * frame_w_at_d * cam_right
        + (float(ref_cy) - 0.5) * frame_h_at_d * cam_up
    )
    return cam_loc, tgt_loc


def kf_cam(cam, tgt, loc, target_loc, frame, lens=42.0):
    cam.location = Vector(loc)
    cam.keyframe_insert("location", frame=frame)
    tgt.location = Vector(target_loc)
    tgt.keyframe_insert("location", frame=frame)
    cam.data.lens = float(lens)
    cam.data.keyframe_insert("lens", frame=frame)


def build_scene():
    with open(SPEC_PATH, "r", encoding="utf-8") as sf:
        spec = json.load(sf)
    shots_by_id = {s["id"]: s for s in spec["shots"]}

    br.clear_scene()
    mats = build_architectural_studio_world()

    # Main Rig with official textured high-detail Open-Beni meshes
    rig = br.build_kinematic_rig("Beni")
    open_meshes = br.attach_open_beni_meshes(rig, emission_strength=3.0)
    open_objs = list(open_meshes.values())

    # Sculpted studio actors (ZERO boxy humans! Rich terracotta/slate/porcelain contrast for both Main & OV50H POV!)
    glider = build_sculpted_mannequin("Glider_Subject", mats, "clay_warm", "terracotta", scale=0.92)
    build_sculpted_glider_board(glider["Root"], mats)

    dancers = [
        build_sculpted_mannequin("Dancer_Center", mats, "terracotta", "brass", scale=0.88),
        build_sculpted_mannequin("Dancer_Left", mats, "clay_warm", "brass", scale=0.84),
        build_sculpted_mannequin("Dancer_Right", mats, "porcelain", "terracotta", scale=0.84),
    ]

    # Main Camera + Look-At Target
    scene = bpy.context.scene
    cam_tgt = bpy.data.objects.new("Main_Cam_Target", None)
    scene.collection.objects.link(cam_tgt)
    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.lens = 42.0
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.02
    cam_data.clip_end = 150.0
    main_cam = bpy.data.objects.new("MainCam", cam_data)
    scene.collection.objects.link(main_cam)
    trk = main_cam.constraints.new(type="TRACK_TO")
    trk.target = cam_tgt
    trk.track_axis = "TRACK_NEGATIVE_Z"
    trk.up_axis = "UP_Y"
    scene.camera = main_cam

    # Real On-Board Beni OV50H Camera POV (mounted on Head_Roll optical axis, aiming cleanly at live subject!)
    pov_tgt = bpy.data.objects.new("OV50H_POV_Target", None)
    scene.collection.objects.link(pov_tgt)
    pov_data = bpy.data.cameras.new("OV50H_POV_Cam")
    pov_data.lens = 18.0  # Crisp wide action-cam framing (90° HFOV) so sculpted subject fills top-right PIP vividly!
    pov_data.sensor_width = 36.0
    pov_data.clip_start = 0.04
    pov_data.clip_end = 120.0
    pov_cam = bpy.data.objects.new("OV50H_POV_Cam", pov_data)
    scene.collection.objects.link(pov_cam)
    pov_cam.parent = rig["Head_Roll"]
    pov_cam.location = Vector((0.068, 0.0, 0.044))
    ptrk = pov_cam.constraints.new(type="TRACK_TO")
    ptrk.target = pov_tgt
    ptrk.track_axis = "TRACK_NEGATIVE_Z"
    ptrk.up_axis = "UP_Y"

    stand_z = br.compute_stand_z(*br.POSE_STAND[:2])
    fold_z = 0.044
    BENI_H_STAND = 0.242  # True standing height including sculpted ears -> tighter dh <= 0.02 across all 8 shots!

    def kf_glider(loc, yaw_deg, frame, lean_rad=0.14):
        glider["Root"].location = Vector(loc)
        glider["Root"].rotation_euler = Euler((0.0, 0.0, math.radians(yaw_deg)), "XYZ")
        glider["Root"].keyframe_insert("location", frame=frame)
        glider["Root"].keyframe_insert("rotation_euler", frame=frame)
        glider["Torso"].rotation_euler = Euler((0.0, lean_rad, 0.15 * math.sin(frame * 0.08)), "XYZ")
        glider["Torso"].keyframe_insert("rotation_euler", frame=frame)
        glider["ArmL"].rotation_euler = Euler((0.45 + 0.25 * math.sin(frame * 0.12), -0.35, 0.0), "XYZ")
        glider["ArmR"].rotation_euler = Euler((-0.45 - 0.25 * math.sin(frame * 0.12), 0.35, 0.0), "XYZ")
        glider["ArmL"].keyframe_insert("rotation_euler", frame=frame)
        glider["ArmR"].keyframe_insert("rotation_euler", frame=frame)

    def kf_pov_target(pt, frame):
        pov_tgt.location = Vector(pt)
        pov_tgt.keyframe_insert("location", frame=frame)

    def aim_head_yaw(beni_xy, beni_yaw_rad, target_xy):
        ang = math.atan2(target_xy[1] - beni_xy[1], target_xy[0] - beni_xy[0]) - beni_yaw_rad
        while ang > math.pi:
            ang -= 2.0 * math.pi
        while ang < -math.pi:
            ang += 2.0 * math.pi
        return max(math.radians(-160), min(math.radians(160), ang))

    # =========================================================================
    # SHOT 01 (Frames 1 - 108, eval=78 -> Ref 00:14): FOLDED UNFOLD & HERO REVEAL
    # Ref target: cx=0.65, cy=0.52, h=0.42 (Beni on right, facing left-front)
    # =========================================================================
    s1 = shots_by_id["shot_01_hero_reveal"]
    kf_glider((2.6, 0.4, 0.0), 180.0, 1)
    kf_glider((2.6, 0.4, 0.0), 180.0, 108)
    kf_pov_target((2.6, 0.4, 1.05), 1)
    kf_pov_target((2.6, 0.4, 1.05), 108)

    for f, u, z, l1, l2, hy in [
        (1,   0.0, fold_z,  br.POSE_FOLDED[0], br.POSE_FOLDED[2], 0.0),
        (22,  0.0, fold_z,  br.POSE_FOLDED[0], br.POSE_FOLDED[2], 0.0),
        (46,  0.15, 0.090,  1.65, 0.78, 0.0),
        (68,  0.45, stand_z, 0.30, 0.50, 0.12),
        (78,  0.65, stand_z, 0.30, 0.50, 0.16),
        (108, 1.25, stand_z, 0.30, 0.50, 0.10),
    ]:
        bx = 0.0 + u
        br.set_rig_pose(rig, root_loc=(bx, 0.0, z), root_rot_euler=(0, 0, 0),
                        l1=l1, r1=l1, l2=l2, r2=l2, lw=u * 22.0, rw=u * 22.0, head_yaw=hy, frame=f)

    # Exact camera placement at eval_frame=78 (Beni at x=0.65, center z=0.115)
    c78, t78 = solve_aligned_camera((0.65, 0.0, 0.115), BENI_H_STAND, azim_deg=34.0, elev_deg=11.0,
                                    lens_mm=46.0, ref_cx=s1["ref_beni_cx"], ref_cy=s1["ref_beni_cy"], ref_h=s1["ref_beni_h"])
    kf_cam(main_cam, cam_tgt, c78 + Vector((-0.25, 0.08, -0.02)), t78 + Vector((-0.25, 0.0, 0.0)), 1, lens=46.0)
    kf_cam(main_cam, cam_tgt, c78, t78, 78, lens=46.0)
    kf_cam(main_cam, cam_tgt, c78 + Vector((0.35, -0.04, 0.01)), t78 + Vector((0.35, 0.0, 0.0)), 108, lens=46.0)

    # =========================================================================
    # SHOT 02 (Frames 109 - 228, eval=168 -> Ref 00:22): HIGH-SPEED AUTO-FOLLOW (28.8 kph)
    # Ref target: cx=0.50, cy=0.54, h=0.52 (dramatic close-up tracking shot!)
    # =========================================================================
    s2 = shots_by_id["shot_02_high_speed_follow"]
    for f in range(109, 229, 12):
        u = (f - 109) / 119.0
        bx = 2.0 + u * 5.2
        by = 0.25 * math.sin(u * math.pi)
        gx, gy = bx + 2.15, by + 0.35
        hy = aim_head_yaw((bx, by), 0.0, (gx, gy))
        br.set_rig_pose(rig, root_loc=(bx, by, stand_z - 0.005), root_rot_euler=(0.0, math.radians(6.5), 0.0),
                        l1=0.22, r1=0.22, l2=0.58, r2=0.58, lw=u * 95.0, rw=u * 95.0, head_yaw=hy, frame=f)
        kf_glider((gx, gy, 0.0), 12.0 * math.cos(u * math.pi), f, lean_rad=0.18)
        kf_pov_target((gx, gy, 0.98), f)
        c_f, t_f = solve_aligned_camera((bx, by, 0.112), BENI_H_STAND, azim_deg=26.0, elev_deg=12.0,
                                        lens_mm=44.0, ref_cx=s2["ref_beni_cx"], ref_cy=s2["ref_beni_cy"], ref_h=s2["ref_beni_h"])
        kf_cam(main_cam, cam_tgt, c_f, t_f, f, lens=44.0)

    # =========================================================================
    # SHOT 03 (Frames 229 - 348, eval=294 -> Ref 00:32): 25.4 cm VERTICAL JUMP ONTO CURVED PODIUM!
    # Ref target: cx=0.59, cy=0.56, h=0.39 (Beni mid-air over sculpted 25.4 cm podium!)
    # =========================================================================
    s3 = shots_by_id["shot_03_jump_25cm_step"]
    # Podium front edge at X = 10.55 - 1.55*1.15 = 8.77 m; Beni approaches from X=7.90, leaps at 276, apex at 294, lands at 312 on X=9.65 Z=0.254!
    jump_keys = [
        # (frame, bx, z_base, pitch_deg, l1, l2, gx, gz)
        (229, 7.60, stand_z,            2.0,  0.30, 0.50, 9.80, PODIUM_H),
        (256, 8.38, stand_z,            0.0,  0.30, 0.50, 10.40, PODIUM_H),
        (272, 8.52, stand_z - 0.036,   -4.0, -0.08, 1.05, 10.75, PODIUM_H),  # Deep spring crouch!
        (284, 8.78, stand_z + 0.165,  -10.0,  0.72, 0.18, 11.05, PODIUM_H),  # Launch upward!
        (294, 9.08, stand_z + 0.285,   -5.0,  0.64, 0.22, 11.30, PODIUM_H),  # APEX (eval_frame = 294 -> 25.4+ cm clearance!)
        (308, 9.72, PODIUM_H + stand_z - 0.025, 4.0, 0.05, 0.88, 11.80, PODIUM_H),  # Land on 25.4 cm podium!
        (324, 10.12, PODIUM_H + stand_z, 0.0,  0.30, 0.50, 12.15, PODIUM_H),
        (348, 10.35, PODIUM_H + stand_z, 0.0, 0.30, 0.50, 12.20, PODIUM_H),
    ]
    for f, bx, bz, pitch, l1, l2, gx, gz in jump_keys:
        hy = aim_head_yaw((bx, 0.0), 0.0, (gx, 0.25))
        br.set_rig_pose(rig, root_loc=(bx, 0.0, bz), root_rot_euler=(0.0, math.radians(pitch), 0.0),
                        l1=l1, r1=l1, l2=l2, r2=l2, lw=(f - 229) * 0.5, rw=(f - 229) * 0.5, head_yaw=hy, frame=f)
        kf_glider((gx, 0.25, gz), 0.0, f, lean_rad=0.10)
        kf_pov_target((gx, 0.25, gz + 0.96), f)

    # Exact camera aligned to eval_frame = 294 (Beni mid-air at (9.08, 0.0, stand_z+0.285 = 0.395)!)
    c294, t294 = solve_aligned_camera((9.08, 0.0, stand_z + 0.285 + 0.01), BENI_H_STAND + 0.02, azim_deg=-62.0, elev_deg=6.0,
                                      lens_mm=44.0, ref_cx=s3["ref_beni_cx"], ref_cy=s3["ref_beni_cy"], ref_h=s3["ref_beni_h"])
    kf_cam(main_cam, cam_tgt, c294 + Vector((-0.65, 0.0, -0.10)), t294 + Vector((-0.65, 0.0, -0.14)), 229, lens=44.0)
    kf_cam(main_cam, cam_tgt, c294, t294, 294, lens=44.0)
    kf_cam(main_cam, cam_tgt, c294 + Vector((0.75, 0.0, 0.05)), t294 + Vector((0.75, 0.0, 0.02)), 348, lens=44.0)

    # =========================================================================
    # SHOT 04 (Frames 349 - 468, eval=408 -> Ref 00:36): OBSTACLE DODGE + GLOWING CYAN TRAIL!
    # Ref target: cx=0.53, cy=0.66, h=0.22 (wide architectural chase framing obstacles & glowing path!)
    # =========================================================================
    s4 = shots_by_id["shot_04_obstacle_dodge"]
    for f in range(349, 469, 10):
        u = (f - 349) / 119.0
        bx = 13.7 + u * 5.2
        by = -0.86 * math.exp(-((bx - 16.20) / 1.05) ** 2)
        # Tangent heading along dodge curve
        dby_dx = by * (-2.0 * (bx - 16.20) / (1.05 ** 2))
        byaw = math.atan2(dby_dx, 1.0)
        gx, gy = bx + 2.25, 0.15
        hy = aim_head_yaw((bx, by), byaw, (gx, gy))
        # Subtle lean into the turn!
        roll_lean = -0.16 * math.sin(byaw * 2.0)
        br.set_rig_pose(rig, root_loc=(bx, by, stand_z), root_rot_euler=(roll_lean, 0.05, byaw),
                        l1=0.28, r1=0.28, l2=0.52, r2=0.52, lw=u * 80.0, rw=u * 80.0, head_yaw=hy, frame=f)
        kf_glider((gx, gy, 0.0), 0.0, f, lean_rad=0.14)
        kf_pov_target((gx, gy, 0.96), f)

    # Eval frame 408: u = (408-349)/119 = 0.4958 -> bx = 16.28, by = -0.855
    bx408 = 13.7 + ((408 - 349) / 119.0) * 5.2
    by408 = -0.86 * math.exp(-((bx408 - 16.20) / 1.05) ** 2)
    c408, t408 = solve_aligned_camera((bx408, by408, 0.115), BENI_H_STAND, azim_deg=-152.0, elev_deg=11.0,
                                      lens_mm=34.0, ref_cx=s4["ref_beni_cx"], ref_cy=s4["ref_beni_cy"], ref_h=s4["ref_beni_h"])
    kf_cam(main_cam, cam_tgt, c408 + Vector((-1.40, 0.25, 0.05)), t408 + Vector((-1.40, 0.25, 0.0)), 349, lens=34.0)
    kf_cam(main_cam, cam_tgt, c408, t408, 408, lens=34.0)
    kf_cam(main_cam, cam_tgt, c408 + Vector((1.40, 0.20, 0.0)), t408 + Vector((1.40, 0.20, 0.0)), 468, lens=34.0)

    # =========================================================================
    # SHOT 05 (Frames 469 - 588, eval=516 -> Ref 00:48): CURB FLIP & SELF-RECOVERY!
    # Ref target: cx=0.54, cy=0.57, h=0.38 (Beni tipped on side, kicking back up!)
    # =========================================================================
    s5 = shots_by_id["shot_05_self_recovery"]
    rec_keys = [
        # (frame, x, y, z, rx_deg, ry_deg, rz_deg, l1, r1, l2, r2)
        (469, 21.10, 0.00, stand_z,  0,   0,  0, 0.30, 0.30, 0.50, 0.50),
        (488, 21.95, 0.00, stand_z,  0,   6,  0, 0.28, 0.28, 0.52, 0.52),
        (498, 22.18, 0.04, 0.135,   28, -32,  8, 0.55, 0.10, 0.20, 0.85),  # Clips sculpted bumper!
        (512, 22.42, 0.10, 0.072,   78, -52, 18, 0.92, 0.18, 0.15, 0.92),  # Tipped over on side!
        (516, 22.44, 0.10, 0.074,   82, -48, 20, 0.95, 0.20, 0.18, 0.95),  # eval_frame=516 (IMU triggers self-recovery!)
        (534, 22.48, 0.10, 0.095,   65, -20, 14, 1.55, -0.25, 0.12, 1.15), # Vigorous asymmetric leg-kick!
        (552, 22.58, 0.06, 0.125,   18,  -8,  6, 0.65, 0.45, 0.30, 0.42),  # Rolls upright!
        (568, 22.72, 0.02, stand_z,  0,   0,  0, 0.30, 0.30, 0.50, 0.50),  # Recovered & balanced!
        (588, 23.35, 0.00, stand_z,  0,   3,  0, 0.30, 0.30, 0.50, 0.50),  # Resumes tracking!
    ]
    for f, bx, by, bz, rx, ry, rz, l1, r1, l2, r2 in rec_keys:
        br.set_rig_pose(rig, root_loc=(bx, by, bz),
                        root_rot_euler=(math.radians(rx), math.radians(ry), math.radians(rz)),
                        l1=l1, r1=r1, l2=l2, r2=r2, lw=(f - 469) * 0.2, rw=(f - 469) * 0.2, head_yaw=0.0, frame=f)
        kf_glider((24.6, 0.35, 0.0), 180.0, f, lean_rad=0.05)
        kf_pov_target((24.6, 0.35, 0.95), f)

    c516, t516 = solve_aligned_camera((22.44, 0.10, 0.082), 0.208, azim_deg=52.0, elev_deg=14.0,
                                      lens_mm=46.0, ref_cx=s5["ref_beni_cx"], ref_cy=s5["ref_beni_cy"], ref_h=s5["ref_beni_h"])
    kf_cam(main_cam, cam_tgt, c516 + Vector((-0.55, 0.0, 0.03)), t516 + Vector((-0.55, 0.0, 0.02)), 469, lens=46.0)
    kf_cam(main_cam, cam_tgt, c516, t516, 516, lens=46.0)
    kf_cam(main_cam, cam_tgt, c516 + Vector((0.35, -0.05, 0.02)), t516 + Vector((0.35, 0.0, 0.0)), 588, lens=46.0)

    # =========================================================================
    # SHOT 06 (Frames 589 - 708, eval=648 -> Ref 01:16): ORBIT TRACKING 3 SCULPTED DANCERS!
    # Ref target: cx=0.34, cy=0.70, h=0.24 (Beni foreground-left orbiting 3 rhythmic mannequins!)
    # =========================================================================
    s6 = shots_by_id["shot_06_dance_orbit"]
    dancer_bases = [(30.0, 0.0, 0.04), (30.55, 1.05, 0.04), (30.55, -1.05, 0.04)]
    for f in range(589, 709, 8):
        u = (f - 589) / 119.0
        # Beni glides in a graceful foreground arc around the circular dance stage (radius 2.15 m)
        orb_ang = math.radians(142.0 + u * 58.0)
        bx = 30.0 + 2.15 * math.cos(orb_ang)
        by = 0.0 + 2.15 * math.sin(orb_ang)
        byaw = orb_ang + math.pi * 0.5
        hy = aim_head_yaw((bx, by), byaw, (30.15, 0.0))
        br.set_rig_pose(rig, root_loc=(bx, by, 0.04 + stand_z), root_rot_euler=(0.0, 0.0, byaw),
                        l1=0.30, r1=0.30, l2=0.50, r2=0.50, lw=u * 45.0, rw=u * 45.0, head_yaw=hy, frame=f)
        kf_pov_target((30.15, 0.0, 1.05), f)

        # Synchronized rhythmic studio dance animation for all 3 porcelain/clay mannequins!
        ph = (f - 589) * 0.22
        for di, (d, (dx, dy, dz)) in enumerate(zip(dancers, dancer_bases)):
            p_off = ph + di * 0.35
            bounce = 0.045 * abs(math.sin(p_off))
            d["Root"].location = Vector((dx, dy, dz + bounce))
            d["Root"].rotation_euler = Euler((0.0, 0.0, math.radians(180.0 + 18.0 * math.sin(p_off * 0.5))), "XYZ")
            d["Root"].keyframe_insert("location", frame=f)
            d["Root"].keyframe_insert("rotation_euler", frame=f)
            d["Torso"].rotation_euler = Euler((0.14 * math.sin(p_off), 0.08 * math.cos(p_off), 0.22 * math.sin(p_off * 0.5)), "XYZ")
            d["Torso"].keyframe_insert("rotation_euler", frame=f)
            d["ArmL"].rotation_euler = Euler((math.radians(95.0 + 38.0 * math.sin(p_off)), math.radians(-25.0), 0.0), "XYZ")
            d["ArmR"].rotation_euler = Euler((math.radians(-75.0 - 38.0 * math.cos(p_off)), math.radians(25.0), 0.0), "XYZ")
            d["ArmL"].keyframe_insert("rotation_euler", frame=f)
            d["ArmR"].keyframe_insert("rotation_euler", frame=f)
            d["LegL"].rotation_euler = Euler((0.0, 0.25 * math.sin(p_off), 0.0), "XYZ")
            d["LegR"].rotation_euler = Euler((0.0, -0.25 * math.sin(p_off), 0.0), "XYZ")
            d["LegL"].keyframe_insert("rotation_euler", frame=f)
            d["LegR"].keyframe_insert("rotation_euler", frame=f)

    # Exact camera aligned to eval_frame = 648 (Beni at foreground-left cx=0.34, cy=0.70, h=0.24, dancers filling mid-right!)
    u648 = (648 - 589) / 119.0
    ang648 = math.radians(142.0 + u648 * 58.0)
    bx648, by648 = 30.0 + 2.15 * math.cos(ang648), 2.15 * math.sin(ang648)
    c648, t648 = solve_aligned_camera((bx648, by648, 0.04 + 0.115), BENI_H_STAND, azim_deg=-152.0, elev_deg=9.0,
                                      lens_mm=34.0, ref_cx=s6["ref_beni_cx"], ref_cy=s6["ref_beni_cy"], ref_h=s6["ref_beni_h"])
    kf_cam(main_cam, cam_tgt, c648 + Vector((-0.35, -0.35, 0.02)), t648 + Vector((0.0, 0.15, 0.0)), 589, lens=34.0)
    kf_cam(main_cam, cam_tgt, c648, t648, 648, lens=34.0)
    kf_cam(main_cam, cam_tgt, c648 + Vector((0.25, 0.45, 0.02)), t648 + Vector((0.0, -0.15, 0.0)), 708, lens=34.0)

    # =========================================================================
    # SHOT 07 (Frames 709 - 828, eval=768 -> Ref 01:30): UNDULATING STUDIO WAVE TERRAIN + 4-AXIS STAB!
    # Ref target: cx=0.57, cy=0.57, h=0.46 (independent L/R suspension on smooth sculpted wave terrain!)
    # =========================================================================
    s7 = shots_by_id["shot_07_all_terrain_4axis"]
    for f in range(709, 829, 8):
        u = (f - 709) / 119.0
        bx = 35.0 + u * 6.4
        by = 0.0
        zl = wave_terrain_z(bx, 0.085)
        zr = wave_terrain_z(bx, -0.085)
        z_avg = 0.5 * (zl + zr)
        # Active 4-axis stabilization: torso stays RAZOR LEVEL (pitch=0, roll=0) while L/R legs absorb asymmetric terrain height!
        dz_l = zl - z_avg
        dz_r = zr - z_avg
        l1 = max(-0.05, min(0.65, 0.30 - dz_l * 6.5))
        l2 = max(0.18, min(0.95, 0.50 + dz_l * 8.5))
        r1 = max(-0.05, min(0.65, 0.30 - dz_r * 6.5))
        r2 = max(0.18, min(0.95, 0.50 + dz_r * 8.5))
        gx = bx + 2.35
        br.set_rig_pose(rig, root_loc=(bx, by, z_avg + stand_z), root_rot_euler=(0.0, 0.0, 0.0),
                        l1=l1, r1=r1, l2=l2, r2=r2, lw=u * 90.0, rw=u * 90.0, head_yaw=0.04, frame=f)
        kf_glider((gx, 0.15, wave_terrain_z(gx, 0.15)), 0.0, f, lean_rad=0.14)
        kf_pov_target((gx, 0.15, wave_terrain_z(gx, 0.15) + 0.98), f)

        c_f, t_f = solve_aligned_camera((bx, by, z_avg + 0.115), BENI_H_STAND, azim_deg=-48.0, elev_deg=11.0,
                                        lens_mm=46.0, ref_cx=s7["ref_beni_cx"], ref_cy=s7["ref_beni_cy"], ref_h=s7["ref_beni_h"])
        kf_cam(main_cam, cam_tgt, c_f, t_f, f, lens=46.0)

    # =========================================================================
    # SHOT 08 (Frames 829 - 912, eval=882 -> Ref 02:38): PURE WARM-IVORY STUDIO ENDCARD!
    # Ref target: cx=0.54, cy=0.55, h=0.29 (Beni cheerfully looking up-front in pure white studio)
    # =========================================================================
    s8 = shots_by_id["shot_08_studio_endcard"]
    for f, hy in [(829, math.radians(-16)), (858, math.radians(14)), (882, math.radians(8)), (912, math.radians(0))]:
        br.set_rig_pose(rig, root_loc=(48.0, 0.0, stand_z), root_rot_euler=(0.0, math.radians(-4.0), math.radians(-18.0)),
                        l1=0.30, r1=0.30, l2=0.50, r2=0.50, head_yaw=hy, frame=f)
        kf_pov_target((50.0, 0.0, 0.60), f)

    c882, t882 = solve_aligned_camera((48.0, 0.0, 0.115), BENI_H_STAND, azim_deg=16.0, elev_deg=10.0,
                                      lens_mm=50.0, ref_cx=s8["ref_beni_cx"], ref_cy=s8["ref_beni_cy"], ref_h=s8["ref_beni_h"])
    kf_cam(main_cam, cam_tgt, c882 + Vector((0.08, 0.04, 0.02)), t882, 829, lens=50.0)
    kf_cam(main_cam, cam_tgt, c882, t882, 882, lens=50.0)
    kf_cam(main_cam, cam_tgt, c882 + Vector((-0.05, -0.02, 0.0)), t882, 912, lens=50.0)

    # Make shot boundaries sharp cuts (CONSTANT interpolation on cross-zone jumps!) while smooth inside each shot
    shot_cuts = {108, 228, 348, 468, 588, 708, 828}
    for obj in [rig["Root"], main_cam, cam_tgt, pov_tgt, glider["Root"]]:
        ad = getattr(obj, "animation_data", None)
        if not ad or not ad.action:
            continue
        for fc in ad.action.fcurves:
            for kp in fc.keyframe_points:
                if int(round(kp.co[0])) in shot_cuts:
                    kp.interpolation = "CONSTANT"
                else:
                    kp.interpolation = "BEZIER"
                    kp.handle_left_type = "AUTO_CLAMPED"
                    kp.handle_right_type = "AUTO_CLAMPED"

    scene.frame_start = 1
    scene.frame_end = 912
    return scene, spec, main_cam, pov_cam, open_objs


def export_telemetry(scene, spec, main_cam, open_objs):
    """Compute exact Blender 3D->2D projected Beni bounding box at every shot's eval_frame for Formal Verification!"""
    telem = {}
    for sh in spec["shots"]:
        f = int(sh["eval_frame"])
        scene.frame_set(f)
        bpy.context.view_layer.update()
        bb = br.compute_projected_bbox(scene, main_cam, open_objs)
        telem[sh["id"]] = bb
        telem[str(f)] = bb
        print(
            f"[video2:telem] {sh['id']} (f={f}): actual=({bb['beni_cx']:.3f},{bb['beni_cy']:.3f},h={bb['beni_h']:.3f}) "
            f"vs ref=({sh['ref_beni_cx']:.2f},{sh['ref_beni_cy']:.2f},h={sh['ref_beni_h']:.2f})",
            flush=True,
        )
    os.makedirs(os.path.dirname(TELEM_OUT), exist_ok=True)
    with open(TELEM_OUT, "w", encoding="utf-8") as tf:
        json.dump(telem, tf, ensure_ascii=False, indent=2)
    return telem


def main():
    cfg = parse_args()
    scene, spec, main_cam, pov_cam, open_objs = build_scene()
    br.configure_render_engine(
        engine=cfg["engine"],
        width=cfg["width"],
        height=cfg["height"],
        fps=24,
        samples=cfg["samples"],
        use_gpu=True,
    )
    scene.view_settings.exposure = 0.02

    # Always compute & dump exact projection telemetry first!
    export_telemetry(scene, spec, main_cam, open_objs)

    os.makedirs(os.path.dirname(BLEND_OUT), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print(f"[video2] Saved {BLEND_OUT}", flush=True)

    if cfg["mode"] == "save_only":
        return

    if cfg["mode"] == "preview":
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        for sh in spec["shots"]:
            f = int(sh["eval_frame"])
            scene.frame_set(f)
            # Render Main Camera (1280x720)
            scene.camera = main_cam
            scene.render.resolution_x = cfg["width"]
            scene.render.resolution_y = cfg["height"]
            if scene.render.engine == "BLENDER_EEVEE_NEXT":
                scene.eevee.taa_render_samples = max(12, cfg["samples"])
            scene.render.filepath = os.path.join(PREVIEW_DIR, f"main_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
            # Render OV50H POV Camera (480x270)
            scene.camera = pov_cam
            scene.render.resolution_x = 480
            scene.render.resolution_y = 270
            if scene.render.engine == "BLENDER_EEVEE_NEXT":
                scene.eevee.taa_render_samples = max(12, cfg["pov_samples"])
            scene.render.filepath = os.path.join(PREVIEW_DIR, f"pov_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
            print(f"[video2] Preview shot {sh['id']} (f={f}) rendered (main + OV50H POV)", flush=True)
    else:
        os.makedirs(OUT_MAIN, exist_ok=True)
        os.makedirs(OUT_POV, exist_ok=True)
        # Pass 1: Main Camera frames
        scene.camera = main_cam
        scene.render.resolution_x = cfg["width"]
        scene.render.resolution_y = cfg["height"]
        if scene.render.engine == "BLENDER_EEVEE_NEXT":
            scene.eevee.taa_render_samples = max(12, cfg["samples"])
        for f in range(cfg["start"], cfg["end"] + 1, cfg["step"]):
            out_png = os.path.join(OUT_MAIN, f"frame_{f:04d}.png")
            if os.path.exists(out_png) and os.path.getsize(out_png) > 8000:
                continue
            scene.frame_set(f)
            scene.render.filepath = out_png
            bpy.ops.render.render(write_still=True)
            if f % 48 == 0 or f == cfg["end"]:
                print(f"[video2:main] Rendered {f}/{cfg['end']}", flush=True)
        # Pass 2: OV50H POV Camera frames (480x270 — super fast ~0.12s/frame in EEVEE Next!)
        scene.camera = pov_cam
        scene.render.resolution_x = 480
        scene.render.resolution_y = 270
        if scene.render.engine == "BLENDER_EEVEE_NEXT":
            scene.eevee.taa_render_samples = max(12, cfg["pov_samples"])
        for f in range(cfg["start"], cfg["end"] + 1, cfg["step"]):
            out_png = os.path.join(OUT_POV, f"frame_{f:04d}.png")
            if os.path.exists(out_png) and os.path.getsize(out_png) > 4000:
                continue
            scene.frame_set(f)
            scene.render.filepath = out_png
            bpy.ops.render.render(write_still=True)
            if f % 48 == 0 or f == cfg["end"]:
                print(f"[video2:pov] Rendered {f}/{cfg['end']}", flush=True)


if __name__ == "__main__":
    main()
