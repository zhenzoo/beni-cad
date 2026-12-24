"""
Deterministic 4-Part Storyboard HD Demo Video Recorder for Mondo Robotics Beni 4K
Uses headless Edge CDP (D3D11 WebGL, 1600x900 16:9) + stepped simulation + direct FFmpeg H.264 pipe.
Storyboard:
  Part 1 (Studio): Default -> Smooth orbit right -> Overhead top-down -> Brisk shell opacity 100%->0%
                   -> Orbit rear to front -> Exploded assembly view -> Restore
  Part 2 (Street): Switch to Street -> Crisp highlights of core actions (sprint, jump, stairs, obstacle,
                   bounce, reverse, reverse_head, recover)
  Part 3 (Scenes): Switch through Coastal Skate, Grass Park Run, Sports Court, Dance Stage (highlighting
                   live top-right 15% OV50H HybridFlow 3.0 main camera feed)
  Part 4 (Spec):   Switch to Tab 2 Module Spec Sheet -> Natural human-paced browsing from Ch.1,
                   zooming 3 key figures/GIFs with readable pauses & snappy sidebar jump.
Output: deliveries/beni_4k_demo.mp4
"""
import os
import sys
import json
import math
import time
import base64
import shutil
import asyncio
import tempfile
import subprocess
import urllib.request
import websockets

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML_PATH = os.path.join(ROOT, "web", "index.html")
OUT_DIR = os.path.join(ROOT, "deliveries")
OUT_MP4 = os.path.join(OUT_DIR, "beni_4k_demo_video.mp4")
TIMELINE_JSON = os.path.join(OUT_DIR, "demo_timeline.json")
EDGE = os.environ.get("EDGE_EXE") or os.path.join(os.environ.get("ProgramFiles(x86)") or os.environ["ProgramFiles"], "Microsoft", "Edge", "Application", "msedge.exe")
FFMPEG = os.environ.get("FFMPEG_EXE") or "ffmpeg"

WIDTH, HEIGHT = 1600, 900
FPS = 24
DT = 1.0 / FPS


def ease_in_out(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def spherical_to_pos(r, az_deg, el_deg, tgt=(0.0, 0.12, 0.0)):
    az = math.radians(az_deg)
    el = math.radians(el_deg)
    x = tgt[0] + r * math.cos(el) * math.cos(az)
    y = tgt[1] + r * math.sin(el)
    z = tgt[2] + r * math.cos(el) * math.sin(az)
    return x, y, z


async def record_demo():
    os.makedirs(OUT_DIR, exist_ok=True)
    profile_dir = tempfile.mkdtemp(prefix="beni_rec_edge_")
    port = 9368
    url = "file:///" + os.path.abspath(HTML_PATH).replace("\\", "/")

    edge_proc = subprocess.Popen([
        EDGE, "--headless=new", f"--remote-debugging-port={port}",
        f"--user-data-dir={profile_dir}", f"--window-size={WIDTH},{HEIGHT}",
        "--use-gl=angle", "--use-angle=d3d11", "--ignore-gpu-blocklist",
        "--disable-renderer-backgrounding", "--disable-background-timer-throttling",
        "--no-first-run", "--no-default-browser-check",
        "about:blank"
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ff_log_path = os.path.join(ROOT, "scripts", "ffmpeg_rec.log")
    ff_log = open(ff_log_path, "wb")
    ff_proc = subprocess.Popen([
        FFMPEG, "-y",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(FPS), "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "fast",
        "-movflags", "+faststart",
        OUT_MP4
    ], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ff_log)

    frame_count = 0
    t0 = time.perf_counter()

    try:
        ws_url = None
        for _ in range(50):
            try:
                data = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=2).read())
                pages = [x for x in data if x.get("type") == "page"]
                if pages:
                    ws_url = pages[0]["webSocketDebuggerUrl"]
                    break
            except Exception:
                await asyncio.sleep(0.2)
        if not ws_url:
            raise RuntimeError("Headless Edge CDP failed to launch for recording")

        mid = 0
        async with websockets.connect(ws_url, max_size=50 * 1024 * 1024) as ws:
            async def send(method, params=None):
                nonlocal mid
                mid += 1
                cid = mid
                await ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
                while True:
                    msg = json.loads(await ws.recv())
                    if msg.get("id") == cid:
                        if "error" in msg:
                            raise RuntimeError(f"CDP error {method}: {msg['error']}")
                        return msg.get("result", {})

            async def eval_js(expr):
                r = await send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
                if "exceptionDetails" in r:
                    raise RuntimeError(f"JS eval error: {r['exceptionDetails']}")
                return r.get("result", {}).get("value")

            async def wait_env_ready():
                for _ in range(100):
                    if await eval_js("window.__BENI_VERIFY__.getState().envReady"):
                        return
                    await asyncio.sleep(0.08)

            async def grab_frame(step_sim=True, sim_dt=DT):
                nonlocal frame_count
                if step_sim:
                    await eval_js(f"window.__BENI_VERIFY__.stepSim({sim_dt:.5f}, 1); window.__BENI_VERIFY__.renderNow();")
                else:
                    await eval_js("window.__BENI_VERIFY__.renderNow();")
                res = await send("Page.captureScreenshot", {"format": "jpeg", "quality": 92})
                ff_proc.stdin.write(base64.b64decode(res["data"]))
                frame_count += 1
                if frame_count % 200 == 0:
                    print(f"  ...captured {frame_count} frames ({frame_count/FPS:.1f}s) wall={time.perf_counter()-t0:.1f}s", flush=True)

            async def hold_frames(sec, step_sim=True, sim_dt=DT):
                n = max(1, int(round(sec * FPS)))
                for _ in range(n):
                    await grab_frame(step_sim=step_sim, sim_dt=sim_dt)

            await send("Page.enable")
            await send("Runtime.enable")
            await send("Emulation.setDeviceMetricsOverride", {"width": WIDTH, "height": HEIGHT, "deviceScaleFactor": 1, "mobile": False})
            await send("Page.navigate", {"url": url})

            for _ in range(120):
                if await eval_js("window.__BENI_VERIFY__ ? window.__BENI_VERIFY__.getState().loaded : false"):
                    break
                await asyncio.sleep(0.2)

            # Preload all 5 FreeCAD official scenes upfront so scene switches during recording are 100% instant!
            await eval_js("Promise.all(['street','coastal','park','court','dance'].map(k => ensureSceneLoaded(k)))")
            # Freeze internal clock delta during deterministic stepping so animation doesn't double-step!
            await eval_js("clock.getDelta = () => 0;")

            cues = []
            def mark_cue(name):
                cues.append({"scene": name, "frame": frame_count, "sec": round(frame_count / FPS, 4)})

            print("Recording Part 1: Engineering Inspection Studio (Front-Right -> Front-Left -> Side -> Overhead -> Disassembly)...", flush=True)
            mark_cue("studio")
            await eval_js("setEnv('studio'); resetBeni(); setShellOpacity(100); setExplode(0);")
            # 1a. Start directly from Front-Right hero angle (az=+36 deg, el=18 deg, r=0.50m; pure studio, no PiP!)
            p0 = spherical_to_pos(0.50, 36.0, 18.0)
            await eval_js(f"window.__BENI_VERIFY__.setOrbitPose({p0[0]:.4f},{p0[1]:.4f},{p0[2]:.4f}, 0,0.12,0)")
            await hold_frames(0.8)

            # 1b. Smoothly slide across front from Front-Right (+36°) -> Front (0°) -> Front-Left (-42°)
            n1 = int(2.3 * FPS)
            for i in range(n1):
                u = ease_in_out((i + 1) / n1)
                x, y, z = spherical_to_pos(0.50, 36.0 - 78.0 * u, 18.0 + 3.0 * u)
                await eval_js(f"window.__BENI_VERIFY__.setOrbitPose({x:.4f},{y:.4f},{z:.4f}, 0,0.12,0)")
                await grab_frame()

            # 1c. Glide from Front-Left (-42°) around to side (-115°) and pull smoothly up to Overhead Top-Down (el=80°)
            n2 = int(2.4 * FPS)
            for i in range(n2):
                u = ease_in_out((i + 1) / n2)
                x, y, z = spherical_to_pos(0.50 + 0.05 * u, -42.0 - 76.0 * u, 21.0 + 59.0 * u)
                await eval_js(f"window.__BENI_VERIFY__.setOrbitPose({x:.4f},{y:.4f},{z:.4f}, 0,0.12,0)")
                await grab_frame()
            await hold_frames(0.4)

            # 1d. Briskly drag shell opacity slider 100% -> 0% while easing down to 40 deg elevation (rear-side angle)
            n3 = int(1.5 * FPS)
            for i in range(n3):
                u = ease_in_out((i + 1) / n3)
                op = int(round(100 * (1.0 - u)))
                x, y, z = spherical_to_pos(0.53, -118.0 - 48.0 * u, 80.0 - 40.0 * u)
                await eval_js(f"setShellOpacity({op}); window.__BENI_VERIFY__.setOrbitPose({x:.4f},{y:.4f},{z:.4f}, 0,0.12,0)")
                await grab_frame()
            await hold_frames(0.5)

            # 1e. Orbit smoothly around rear (-166°) all the way back to Front-Right (+32°) revealing full internals!
            n4 = int(2.9 * FPS)
            for i in range(n4):
                u = ease_in_out((i + 1) / n4)
                x, y, z = spherical_to_pos(0.50, -166.0 - 162.0 * u, 40.0 - 18.0 * u)
                await eval_js(f"window.__BENI_VERIFY__.setOrbitPose({x:.4f},{y:.4f},{z:.4f}, 0,0.12,0)")
                await grab_frame()

            # 1f. Smoothly expand into Full Exploded Assembly View (0% -> 88%)!
            n5 = int(2.2 * FPS)
            for i in range(n5):
                u = ease_in_out((i + 1) / n5)
                op = int(round(50 * u))
                ex = int(round(88 * u))
                x, y, z = spherical_to_pos(0.50 + 0.16 * u, -328.0 + 20.0 * u, 22.0 + 8.0 * u)
                await eval_js(f"setShellOpacity({op}); setExplode({ex}); window.__BENI_VERIFY__.setOrbitPose({x:.4f},{y:.4f},{z:.4f}, 0,0.13,0)")
                await grab_frame()
            await hold_frames(1.3)

            # Restore clean solid shell before Street
            await eval_js("setShellOpacity(100); setExplode(0);")

            print("Recording Part 2: Street Scene — 1-Take Continuous Full Parkour Sequence...", flush=True)
            mark_cue("street")
            await eval_js("setEnv('street');")
            await wait_env_ready()
            await hold_frames(0.6)
            # Trigger the brand-new 1-click continuous full demo & record smoothly until it self-completes to idle!
            await eval_js("setAction('full_demo');")
            max_p2_frames = int(22.5 * FPS)
            idle_tail = 0
            p2_max_x = -9.0
            p2_min_vx = 0.0
            p2_max_yaw = 0.0
            p2_done = False
            for _ in range(max_p2_frames):
                await grab_frame(step_sim=True, sim_dt=0.042)
                st_now = await eval_js("window.__BENI_VERIFY__.getState().phys")
                p2_max_x = max(p2_max_x, st_now["x"])
                p2_min_vx = min(p2_min_vx, st_now["vx"])
                p2_max_yaw = max(p2_max_yaw, abs(st_now["headYawDeg"]))
                if st_now["action"] == "idle":
                    idle_tail += 1
                    if idle_tail >= int(0.75 * FPS):
                        p2_done = True
                        break
            print(f"  [Part 2 Summary] done={p2_done} max_x={p2_max_x:.2f} min_vx={p2_min_vx:.2f} max_yaw={p2_max_yaw:.1f}", flush=True)
            assert p2_done and p2_max_x >= 11.0 and p2_min_vx <= -1.5 and p2_max_yaw >= 155.0, (
                f"Part 2 full_demo did not complete all 7 phases! done={p2_done} max_x={p2_max_x} min_vx={p2_min_vx} max_yaw={p2_max_yaw}"
            )

            print("Recording Part 3: Official Scenes + Live Top-Right Main Camera...", flush=True)
            for env_id, dur in [("coastal", 6.0), ("park", 5.5), ("court", 5.5), ("dance", 6.2)]:
                mark_cue(env_id)
                await eval_js(f"setEnv('{env_id}');")
                await wait_env_ready()
                # Pre-settle gimbal lock onto actor so top-right live cam tracks cleanly from frame 1
                await eval_js("window.__BENI_VERIFY__.stepSim(0.03, 18)")
                await hold_frames(dur, step_sim=True, sim_dt=0.042)

            print("Recording Part 4: Natural Editorial Spec Sheet Walkthrough...", flush=True)
            mark_cue("spec")
            await eval_js("switchTab('spec'); document.getElementById('spec-scroll').scrollTop = 0;")
            await hold_frames(1.5, step_sim=False)

            # Zoom first core figure in Ch.1 (Official 3-view / Knolling)
            await eval_js("document.querySelector('#mod-chassis .ev-card')?.click();")
            await hold_frames(1.6, step_sim=False)
            await eval_js("closeLightbox();")
            await hold_frames(0.4, step_sim=False)

            # Smooth human-like scroll down to Locomotion (Ch.2) showing uncropped GIFs
            start_s = await eval_js("document.getElementById('spec-scroll').scrollTop")
            loc_y = await eval_js("Math.max(0, document.getElementById('spec-scroll').scrollTop + document.getElementById('mod-locomotion').getBoundingClientRect().top - document.getElementById('spec-scroll').getBoundingClientRect().top - 48)")
            n_sc1 = int(1.6 * FPS)
            for i in range(n_sc1):
                u = ease_in_out((i + 1) / n_sc1)
                await eval_js(f"document.getElementById('spec-scroll').scrollTop = {start_s + (loc_y - start_s) * u:.1f};")
                await grab_frame(step_sim=False)
            await hold_frames(1.8, step_sim=False)

            # Click to zoom a teardown/GIF evidence card in Locomotion
            await eval_js("document.querySelector('tr[data-mod=\"locomotion\"] .ev-card')?.click();")
            await hold_frames(1.7, step_sim=False)
            await eval_js("closeLightbox();")
            await hold_frames(0.4, step_sim=False)

            # Click left sidebar nav to jump snappily to Ch.5 Compute & PCB Teardown
            await eval_js("document.querySelector('.mod-nav-item[data-target-mod=\"compute\"]').click();")
            await hold_frames(1.6, step_sim=False)

            # Zoom PCB / Sunrise X5 teardown image
            await eval_js("document.querySelector('tr[data-mod=\"compute\"] .ev-card')?.click();")
            await hold_frames(1.7, step_sim=False)
            await eval_js("closeLightbox();")
            await hold_frames(0.8, step_sim=False)

    finally:
        if ff_proc.stdin:
            try:
                ff_proc.stdin.close()
            except Exception:
                pass
        ff_rc = ff_proc.wait(timeout=30)
        ff_log.close()
        ff_err = open(ff_log_path, "r", encoding="utf-8", errors="ignore").read() if os.path.exists(ff_log_path) else ""
        edge_proc.terminate()
        try:
            edge_proc.wait(timeout=4)
        except Exception:
            edge_proc.kill()
        shutil.rmtree(profile_dir, ignore_errors=True)

    elapsed = time.perf_counter() - t0
    if ff_rc != 0:
        raise RuntimeError(f"FFmpeg failed rc={ff_rc}: {ff_err[-800:]}")
    size_mb = os.path.getsize(OUT_MP4) / (1024 * 1024)
    total_sec = frame_count / FPS
    for idx, c in enumerate(cues):
        c["end_sec"] = cues[idx + 1]["sec"] if idx + 1 < len(cues) else round(total_sec, 4)
        c["dur_sec"] = round(c["end_sec"] - c["sec"], 4)
    open(TIMELINE_JSON, "w", encoding="utf-8").write(json.dumps({
        "fps": FPS, "width": WIDTH, "height": HEIGHT,
        "frames": frame_count, "total_sec": round(total_sec, 4),
        "segments": cues
    }, indent=2))
    print(f"DEMO_VIDEO_OK: {OUT_MP4} | frames={frame_count} | dur={total_sec:.2f}s | size={size_mb:.2f} MB | wall={elapsed:.1f}s", flush=True)
    print("TIMELINE_SAVED:", TIMELINE_JSON, flush=True)


if __name__ == "__main__":
    asyncio.run(record_demo())
