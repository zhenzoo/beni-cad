import os
import subprocess

ffmpeg = os.environ.get("FFMPEG_EXE") or "ffmpeg"
video = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reference", "videos", "kpopRC_teardown", "kpoprc_teardown.mp4")
out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "assets", "evidence", "teardown")
os.makedirs(out_dir, exist_ok=True)

# 1. High-res key stills (1280px wide JPG, sharp & fast for web + vision)
stills = [
    ("00_unbox_0050.jpg", 50),
    ("01_front_battery_0135.jpg", 95),
    ("02_jump_0140.jpg", 100),
    ("03_wheels_compare_0220.jpg", 140),
    ("04_head_eyes_lens_0500.jpg", 300),
    ("05_rear_shell_screws_0555.jpg", 355),
    ("06_main_pcb_fpc_0625.jpg", 385),
    ("07_fpc_routing_0655.jpg", 415),
    ("08_dual_motors_cavity_0755.jpg", 475),
    ("09_belt_drive_open_0800.jpg", 480),
    ("10_dual_motors_wiring_0805.jpg", 485),
    ("11_leg_arm_profile_0830.jpg", 510),
    ("12_motor_stator_teeth_0835.jpg", 515),
    ("13_driver_pcb_0850.jpg", 530),
    ("14_head_neck_camera_0855.jpg", 535),
    ("15_head_top_vents_0910.jpg", 550),
    ("16_full_knolling_0920.jpg", 560),
    ("17_belt_and_leg_0925.jpg", 565),
]

for fname, sec in stills:
    dst = os.path.join(out_dir, fname)
    subprocess.run([
        ffmpeg, "-y", "-ss", str(sec), "-i", video,
        "-frames:v", "1", "-vf", "scale=1280:-1", "-q:v", "2", dst
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(f"STILLS_OK: {len(stills)}")

# 2. Compact crisp looping GIFs (palettegen + paletteuse) for end-to-end spec sheet
gifs = [
    ("clip_jump.gif", 98.5, 3.0),
    ("clip_highspeed.gif", 169.0, 3.0),
    ("clip_stairs.gif", 593.0, 3.5),
    ("clip_motors_internal.gif", 474.0, 4.0),
]

for fname, start, dur in gifs:
    dst = os.path.join(out_dir, fname)
    vf = "fps=10,scale=440:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=128[p];[s1][p]paletteuse=dither=bayer"
    subprocess.run([
        ffmpeg, "-y", "-ss", str(start), "-t", str(dur), "-i", video,
        "-vf", vf, "-loop", "0", dst
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"GIF_OK: {fname} ({os.path.getsize(dst)//1024} KB)")
