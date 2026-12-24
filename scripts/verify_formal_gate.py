"""
Formal Verification & Mechanical Gate Suite (V3) for Beni 4K Dual-Tab CAD + 5 Official Scenes + Spec HTML
Run normal gate:
  python scripts/verify_formal_gate.py
Run negative-case selftest (proves gates actually fail on injected defects):
  python scripts/verify_formal_gate.py --selftest
Exit code: 0 = ALL GATES PASS, 1 = DEFECTS FOUND
"""
import os
import re
import sys
import json
import time
import math
import base64
import shutil
import asyncio
import argparse
import tempfile
import subprocess
import urllib.request
import websockets

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_HTML = os.path.join(ROOT, "web", "index.html")
SHOT_DIR = os.path.join(ROOT, "scripts", "verify_shots_v3")
REPORT_JSON = os.path.join(ROOT, "docs", "formal_verification_report.json")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F9FF"
    "\U0001FA00-\U0001FAFF"
    "\u2600-\u26FF"
    "\u2700-\u27BF"
    "]",
    flags=re.UNICODE,
)


async def run_gate(html_path, take_shots=True, port=9345):
    os.makedirs(SHOT_DIR, exist_ok=True)
    profile_dir = tempfile.mkdtemp(prefix="beni_gate_edge_")
    url = "file:///" + os.path.abspath(html_path).replace("\\", "/")

    proc = subprocess.Popen([
        EDGE, "--headless=new", f"--remote-debugging-port={port}",
        f"--user-data-dir={profile_dir}", "--window-size=1600,960",
        "--use-gl=angle", "--use-angle=d3d11", "--ignore-gpu-blocklist",
        "--no-first-run", "--no-default-browser-check",
        "about:blank"
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    checks = []

    def record(gate_id, ok, detail):
        checks.append({"gate": gate_id, "pass": bool(ok), "detail": detail})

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
            raise RuntimeError("Headless Edge CDP failed to launch")

        js_errors = []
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
                    if msg.get("method") == "Runtime.exceptionThrown":
                        js_errors.append("EXC: " + str(msg["params"].get("exceptionDetails", {}).get("text")))
                    elif msg.get("method") == "Runtime.consoleAPICalled":
                        p = msg["params"]
                        if p.get("type") == "error":
                            js_errors.append("ERR: " + " ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", [])))

            async def eval_js(expr):
                r = await send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
                if "exceptionDetails" in r:
                    raise RuntimeError(f"JS eval error: {r['exceptionDetails']}")
                return r.get("result", {}).get("value")

            async def snap(fname):
                if not take_shots:
                    return
                r = await send("Page.captureScreenshot", {"format": "png"})
                open(os.path.join(SHOT_DIR, fname), "wb").write(base64.b64decode(r["data"]))

            async def wait_env_ready():
                for _ in range(80):
                    rdy = await eval_js("window.__BENI_VERIFY__.getState().envReady")
                    if rdy:
                        return True
                    await asyncio.sleep(0.1)
                return False

            await send("Page.enable")
            await send("Runtime.enable")
            await send("Emulation.setDeviceMetricsOverride", {"width": 1600, "height": 960, "deviceScaleFactor": 1, "mobile": False})
            await send("Page.navigate", {"url": url})

            loaded = False
            for _ in range(120):
                try:
                    st = await eval_js("window.__BENI_VERIFY__ ? window.__BENI_VERIFY__.getState().loaded : false")
                    if st:
                        loaded = True
                        break
                except Exception as e:
                    js_errors.append(f"POLL_EXC: {e}")
                await asyncio.sleep(0.25)
            await asyncio.sleep(0.4)
            record("G0_page_and_glb_loaded", loaded, {"loaded": loaded, "js_errors": js_errors[:10]})
            if not loaded:
                return checks, js_errors

            await snap("01_studio_with_topright_maincam.png")

            # ========== GATE 1: Zero Emoji UI Lint ==========
            ui_text = await eval_js("""(() => {
              const els = document.querySelectorAll('button, h1, h2, th, .vp-badge, .hud-bar, .brand, .sec-label, .mod-nav-item');
              return Array.from(els).map(e => e.textContent || '').join(' | ');
            })()""")
            found_emojis = sorted(set(EMOJI_RE.findall(ui_text or "")))
            record("G1_zero_emoji_ui", len(found_emojis) == 0, {"found_emojis": found_emojis})

            # ========== GATE 2: Editorial Style & Anti-AI-Slop Lint ==========
            style_audit = await eval_js(r"""(() => {
              const bodyCs = getComputedStyle(document.body);
              const h1Cs = getComputedStyle(document.querySelector('.spec-header h1'));
              const hudValCs = getComputedStyle(document.querySelector('.hud-item .hv'));
              const popupCs = getComputedStyle(document.querySelector('.part-popup'));
              const allCss = Array.from(document.styleSheets).map(s => {
                try { return Array.from(s.cssRules).map(r => r.cssText).join(' '); } catch { return ''; }
              }).join(' ');
              const hasBluePurpleGrad = /linear-gradient[^;]*(#2563eb|#3b82f6|#7c3aed|rgb\(37,\s*99|rgb\(124,\s*58)/i.test(allCss);
              return {
                bodyBg: bodyCs.backgroundColor,
                h1Font: h1Cs.fontFamily,
                hudMonoFont: hudValCs.fontFamily,
                popupRadius: popupCs.borderRadius,
                popupShadow: popupCs.boxShadow,
                hasBluePurpleGrad
              };
            })()""")
            style_ok = (
                style_audit["bodyBg"] not in ("rgb(0, 0, 0)", "rgb(255, 255, 255)")
                and not style_audit["hasBluePurpleGrad"]
                and ("serif" in style_audit["h1Font"].lower() or "georgia" in style_audit["h1Font"].lower() or "song" in style_audit["h1Font"].lower())
                and ("mono" in style_audit["hudMonoFont"].lower() or "consolas" in style_audit["hudMonoFont"].lower())
                and style_audit["popupShadow"] == "none"
                and style_audit["popupRadius"] in ("0px", "1px", "2px")
            )
            record("G2_editorial_style_anti_slop", style_ok, style_audit)

            # ========== GATE 3: Simplified HUD & Removed LED Swatches ==========
            hud_audit = await eval_js(r"""(() => {
              const items = Array.from(document.querySelectorAll('#hud-bar .hud-item'));
              const text = document.getElementById('hud-bar').textContent || '';
              const ledCount = document.querySelectorAll('.led-dot, .led-swatches').length;
              const streetBtnText = document.getElementById('env-street').textContent.trim();
              return {
                hudCount: items.length,
                hasSpeed: !!document.getElementById('hud-speed'),
                hasHeight: !!document.getElementById('hud-height'),
                hasJoints: !!document.getElementById('hud-joints'),
                hasBattery: /4S|BATTERY|电池|15\.8 V/i.test(text),
                hasStatus: /STATUS|路段/i.test(text),
                ledCount,
                streetBtnText
              };
            })()""")
            hud_ok = (
                hud_audit["hudCount"] == 3
                and hud_audit["hasSpeed"] and hud_audit["hasHeight"] and hud_audit["hasJoints"]
                and not hud_audit["hasBattery"] and not hud_audit["hasStatus"]
                and hud_audit["ledCount"] == 0
                and hud_audit["streetBtnText"] == "街景"
            )
            record("G3_simplified_hud_no_led_and_street_label", hud_ok, hud_audit)

            # ========== GATE 4: Pure Studio (No PiP) + Top-Right 15% Real Main Cam & HybridFlow 3.0 in Scenes ==========
            studio_pip = (await eval_js("window.__BENI_VERIFY__.getState()"))["pip"]
            await eval_js("document.getElementById('env-street').click();")
            await wait_env_ready()
            await asyncio.sleep(0.15)
            pip0 = (await eval_js("window.__BENI_VERIFY__.getState()"))["pip"]

            # Test Zoom controls
            await eval_js("document.getElementById('zoom-15').click();")
            z15 = (await eval_js("window.__BENI_VERIFY__.getState()"))["camZoom"]
            await eval_js("document.getElementById('zoom-2').click();")
            z20 = (await eval_js("window.__BENI_VERIFY__.getState()"))["camZoom"]
            await eval_js("document.getElementById('zoom-1').click();")

            # Quantitative HybridFlow 3.0 stabilization check during speed-bump rolling!
            await eval_js("document.getElementById('act-bounce').click();")
            await asyncio.sleep(0.05)
            raw_pitches, stab_pitches = [], []
            for _ in range(14):
                await eval_js("window.__BENI_VERIFY__.stepSim(0.03, 3)")
                s = await eval_js("window.__BENI_VERIFY__.getState()")
                raw_pitches.append(s["pip"]["rawPitchDeg"])
                stab_pitches.append(s["pip"]["stabPitchDeg"])
            raw_span = max(raw_pitches) - min(raw_pitches)
            stab_span = max(stab_pitches) - min(stab_pitches)

            # Verify authentic fall tilt passes through during 'recover'
            await eval_js("document.getElementById('act-recover').click(); window.__BENI_VERIFY__.stepSim(0.03, 32);")
            fall_st = await eval_js("window.__BENI_VERIFY__.getState()")
            fall_tilt_deg = abs(fall_st["pip"]["stabPitchDeg"])

            pip_ok = (
                (not studio_pip["visible"])
                and pip0["visible"]
                and pip0["top"] < 40 and pip0["rightGap"] < 40
                and 11.0 <= pip0["vpAreaPct"] <= 20.0
                and z15 == 1.5 and z20 == 2.0
                and stab_span <= raw_span + 0.5
                and fall_tilt_deg >= 12.0
            )
            record("G4_top_right_main_cam_and_hybridflow", pip_ok, {
                "studio_pip_hidden": not studio_pip["visible"],
                "pip_layout": pip0, "z15": z15, "z20": z20,
                "bounce_raw_pitch_span_deg": round(raw_span, 2),
                "bounce_stab_pitch_span_deg": round(stab_span, 2),
                "recover_fall_tilt_deg": round(fall_tilt_deg, 2),
            })

            # ========== GATE 5: All 6 FreeCAD Environments + Dynamic Actors ==========
            env_specs = [
                ("studio",  "01_studio_final.png"),
                ("street",  "02_scene_street_dark.png"),
                ("coastal", "03_scene_coastal_skate.png"),
                ("park",    "04_scene_park_run.png"),
                ("court",   "05_scene_court.png"),
                ("dance",   "06_scene_dance.png"),
            ]
            env_results = {}
            all_envs_ok = True
            for env_id, shot_name in env_specs:
                await eval_js(f"document.getElementById('env-{env_id}').click();")
                rdy = await wait_env_ready()
                await eval_js("window.__BENI_VERIFY__.stepSim(0.03, 25)")
                await asyncio.sleep(0.25)
                st = await eval_js("window.__BENI_VERIFY__.getState()")
                await snap(shot_name)
                ok = rdy and st["envMode"] == env_id and st["activeEnvMeshCount"] > 0 and st["inFrustum"] and st["camera"]["aboveGround"] >= 0.04
                if env_id == "park":
                    ok = ok and st["wheelType"] == "offroad"
                env_results[env_id] = {
                    "ok": ok, "ready": rdy, "meshes": st["activeEnvMeshCount"],
                    "inFrustum": st["inFrustum"], "wheelType": st["wheelType"],
                    "beniPos": [st["phys"]["x"], st["phys"]["y"], st["phys"]["z"]],
                    "headYawDeg": st["phys"]["headYawDeg"],
                }
                if not ok:
                    all_envs_ok = False
            record("G5_all_6_freecad_environments_and_actors", all_envs_ok, env_results)

            # ========== GATE 6: Formal Verification of ALL 10 Motion Behaviors ==========
            await eval_js("document.getElementById('env-street').click();")
            await wait_env_ready()
            motion_specs = [
                ("idle",         False, 1.0),
                ("full_demo",    True,  22.0),
                ("sprint",       True,  5.0),
                ("jump",         True,  4.2),
                ("stairs",       True,  5.5),
                ("obstacle",     True,  4.0),
                ("bounce",       True,  4.0),
                ("reverse",      True,  4.0),
                ("reverse_head", True,  5.5),
                ("recover",      True,  4.5),
                ("tour",         True,  8.5),
            ]
            total_clip_frames = 0
            for act, must_auto_idle, max_sim_s in motion_specs:
                await eval_js(f"document.getElementById('act-{act}').click();")
                await asyncio.sleep(0.06)
                samples = []
                returned_idle = False
                steps_per_sample = 3 if act in ("full_demo", "jump", "obstacle", "bounce") else 6
                dt = 0.03
                n_samples = int(max_sim_s / (steps_per_sample * dt)) + 2
                for k in range(n_samples):
                    st = await eval_js("window.__BENI_VERIFY__.getState()")
                    samples.append(st)
                    if st.get("clippingObstacle"):
                        total_clip_frames += 1
                    if must_auto_idle and k > 2 and st["phys"]["action"] == "idle":
                        returned_idle = True
                        break
                    await eval_js(f"window.__BENI_VERIFY__.stepSim({dt}, {steps_per_sample})")

                all_in_frustum = all(s["inFrustum"] for s in samples)
                all_above_ground = all(s["camera"]["aboveGround"] >= 0.04 for s in samples)
                no_abyss = all(s["phys"]["y"] >= -0.02 and s["phys"]["y"] < 2.0 for s in samples)
                no_clip = not any(s.get("clippingObstacle") for s in samples)
                max_vx = max(s["phys"]["vx"] for s in samples)
                min_vx = min(s["phys"]["vx"] for s in samples)
                max_y = max(s["phys"]["y"] for s in samples)
                min_x = min(s["phys"]["x"] for s in samples)
                max_x = max(s["phys"]["x"] for s in samples)
                max_yaw = max(abs(s["phys"]["headYawDeg"]) for s in samples)
                street_ok = True
                if act in ("full_demo", "sprint", "stairs", "obstacle", "bounce", "reverse", "reverse_head", "tour"):
                    street_ok = all(s["streetVisible"] and s["streetMeshCount"] > 0 for s in samples)

                kin_ok = True
                if act == "full_demo":      kin_ok = (max_vx >= 5.5 and min_vx <= -1.5 and max_y >= 0.35 and max_x >= 11.2 and max_yaw >= 155.0)
                elif act == "sprint":       kin_ok = (max_vx >= 5.5 and (max_x - min_x) >= 1.5)
                elif act == "jump":         kin_ok = (max_y >= 0.30 and (max_x - min_x) < 0.08)
                elif act == "stairs":       kin_ok = (max_y >= 0.36 and max_x >= 6.8)
                elif act == "obstacle":     kin_ok = (max_y >= 0.30 and max_x >= 8.2)
                elif act == "bounce":       kin_ok = (max_x >= 3.5 and all(s["phys"]["grounded"] for s in samples))
                elif act == "reverse":      kin_ok = (min_vx <= -1.5 and max_yaw < 15.0)
                elif act == "reverse_head": kin_ok = (min_vx <= -1.5 and max_yaw >= 155.0)
                elif act == "recover":      kin_ok = ((max_x - min_x) < 0.08)
                elif act == "tour":         kin_ok = (max_x >= 8.3 and max_vx >= 5.5)

                ok = all_in_frustum and all_above_ground and no_abyss and no_clip and street_ok and kin_ok and ((not must_auto_idle) or returned_idle)
                record(f"G6_motion_{act}", ok, {
                    "samples": len(samples), "all_in_frustum": all_in_frustum,
                    "all_above_ground": all_above_ground, "no_clip": no_clip, "kin_ok": kin_ok,
                    "returned_idle": returned_idle if must_auto_idle else "n/a",
                    "peak_vx": round(max_vx, 2), "min_vx": round(min_vx, 2),
                    "peak_y_m": round(max_y, 3), "max_head_yaw_deg": round(max_yaw, 1),
                })

            # Also test full_demo at exact recording timestep (dt=0.042) so recording can NEVER stall on stairs/barriers!
            await eval_js("document.getElementById('act-full_demo').click();")
            rec_done = False
            rec_max_x = -9.0
            rec_min_vx = 0.0
            rec_max_yaw = 0.0
            rec_clip = 0
            for k in range(220):
                await eval_js("window.__BENI_VERIFY__.stepSim(0.042, 3)")
                s = await eval_js("window.__BENI_VERIFY__.getState()")
                rec_max_x = max(rec_max_x, s["phys"]["x"])
                rec_min_vx = min(rec_min_vx, s["phys"]["vx"])
                rec_max_yaw = max(rec_max_yaw, abs(s["phys"]["headYawDeg"]))
                if s.get("clippingObstacle"): rec_clip += 1
                if k > 20 and s["phys"]["action"] == "idle":
                    rec_done = True
                    break
            record("G12_zero_obstacle_clipping", total_clip_frames == 0 and rec_clip == 0 and rec_done and rec_max_x >= 11.2 and rec_max_yaw >= 155.0, {
                "total_clip_frames": total_clip_frames, "rec_dt042_clip": rec_clip,
                "rec_dt042_done": rec_done, "rec_dt042_max_x": round(rec_max_x, 2),
                "rec_dt042_min_vx": round(rec_min_vx, 2), "rec_dt042_max_yaw": round(rec_max_yaw, 1)
            })

            # ========== GATE 7: Independent Dual Reset Buttons ==========
            await eval_js("document.getElementById('act-sprint').click(); window.__BENI_VERIFY__.stepSim(0.03, 18); setExplode(35); camera.position.set(6.0, 2.5, 4.0); controls.update();")
            await eval_js("document.getElementById('btn-reset-cam').click();")
            after_cam = await eval_js("window.__BENI_VERIFY__.getState()")
            cam_reset_ok = after_cam["inFrustum"] and after_cam["phys"]["action"] == "sprint" and after_cam["camera"]["dist"] < 3.0

            await eval_js("document.getElementById('btn-reset-beni').click();")
            after_beni = await eval_js("window.__BENI_VERIFY__.getState()")
            beni_reset_ok = (
                after_beni["phys"]["action"] == "idle"
                and abs(after_beni["phys"]["x"]) < 0.01
                and abs(after_beni["phys"]["vx"]) < 0.01
                and after_beni["inFrustum"]
            )
            record("G7_dual_reset_camera_and_beni", cam_reset_ok and beni_reset_ok, {
                "cam_reset_ok": cam_reset_ok, "beni_reset_ok": beni_reset_ok,
            })

            # ========== GATE 8: Assembly Opacity, Explode & Non-Overlapping Part Popup ==========
            await eval_js("document.getElementById('env-studio').click(); document.getElementById('op-25').click(); setExplode(18); selectPart('Sunrise_X5_SoC_Heatsink');")
            await asyncio.sleep(0.25)
            await snap("07_studio_transparent_popup_no_overlap.png")
            asm_chk = await eval_js("""(() => {
              const pop = document.getElementById('part-popup');
              const pip = document.getElementById('pip-frame');
              const pr = pop.getBoundingClientRect();
              const cr = pip.getBoundingClientRect();
              const popOpen = pop.classList.contains('open');
              const popTitle = document.getElementById('pp-title').textContent;
              const overlaps = !(pr.right < cr.left || pr.left > cr.right || pr.bottom < cr.top || pr.top > cr.bottom);
              const st = window.__BENI_VERIFY__.getState();
              document.getElementById('op-100').click();
              document.getElementById('btn-reset-beni').click();
              closePartPopup();
              return { popOpen, popTitle, overlapsMainCam: overlaps, partCount: st.partCount };
            })()""")
            record("G8_assembly_controls_and_non_overlapping_popup",
                   asm_chk["popOpen"] and ("Sunrise X5" in asm_chk["popTitle"] or "旭日 X5" in asm_chk["popTitle"]) and not asm_chk["overlapsMainCam"] and asm_chk["partCount"] >= 140,
                   asm_chk)

            # ========== GATE 14: Stage 23 Engineering Inspection Modes (Cavity Isolation, 3-Axis Slicer, CalculiX 3D FEM Heatmap) ==========
            await eval_js("document.getElementById('env-studio').click();")
            await asyncio.sleep(0.2)
            # 1) Single-Part Isolated Cavity Inspection
            await eval_js("document.getElementById('iso-front').click();")
            await asyncio.sleep(0.35)
            iso_front_st = await eval_js("window.__BENI_VERIFY__.getState()")
            iso_banner_vis = await eval_js("document.getElementById('iso-banner').classList.contains('visible')")
            await snap("08_isolated_front_shell_cavity.png")

            await eval_js("document.getElementById('iso-frame').click();")
            await asyncio.sleep(0.30)
            iso_frame_st = await eval_js("window.__BENI_VERIFY__.getState()")
            await snap("09_isolated_main_frame.png")

            await eval_js("document.getElementById('iso-head').click();")
            await asyncio.sleep(0.30)
            await snap("10_isolated_head_shells.png")

            await eval_js("document.getElementById('iso-thigh').click();")
            await asyncio.sleep(0.30)
            await snap("11_isolated_thigh_and_cover.png")

            await eval_js("document.getElementById('iso-all').click();")
            await asyncio.sleep(0.20)
            iso_exit_st = await eval_js("window.__BENI_VERIFY__.getState()")
            iso_banner_off = not (await eval_js("document.getElementById('iso-banner').classList.contains('visible')"))

            # 2) Real-Time 3-Axis Cross-Section Slicer
            await eval_js("window.__BENI_VERIFY__.setSlice('x', 0); window.__BENI_VERIFY__.setOrbitPose(0.29, 0.18, 0.24, 0.0, 0.12, 0.0);")
            await asyncio.sleep(0.30)
            slc_x_st = await eval_js("window.__BENI_VERIFY__.getState()")
            await snap("12_cross_section_x_slice.png")

            await eval_js("window.__BENI_VERIFY__.setSlice('y', 0); window.__BENI_VERIFY__.setOrbitPose(0.06, 0.16, 0.34, 0.0, 0.12, 0.0);")
            await asyncio.sleep(0.30)
            slc_y_st = await eval_js("window.__BENI_VERIFY__.getState()")
            await snap("13_cross_section_y_slice.png")

            await eval_js("document.getElementById('slc-off').click();")
            await asyncio.sleep(0.15)
            slc_off_st = await eval_js("window.__BENI_VERIFY__.getState()")

            # 3) CalculiX 3D FEM Stress Heatmap (2.5G & 1G)
            await eval_js("document.getElementById('fem-25g').click();")
            await asyncio.sleep(0.35)
            fem25_st = await eval_js("window.__BENI_VERIFY__.getState()")
            fem25_leg = await eval_js("document.getElementById('fem-legend').classList.contains('visible')")
            await snap("14_fem_2p5g_3d_heatmap.png")

            await eval_js("document.getElementById('fem-1g').click();")
            await asyncio.sleep(0.30)
            fem1_st = await eval_js("window.__BENI_VERIFY__.getState()")
            await snap("15_fem_1g_3d_heatmap.png")

            await eval_js("document.getElementById('fem-off').click(); document.getElementById('btn-cad-edges').classList.contains('active') && document.getElementById('btn-cad-edges').click();")
            await asyncio.sleep(0.15)
            fem_off_st = await eval_js("window.__BENI_VERIFY__.getState()")
            fem_leg_off = not (await eval_js("document.getElementById('fem-legend').classList.contains('visible')"))

            g14_ok = (
                iso_front_st["isolateMode"] == "front" and iso_front_st["cadEdgesOn"] and iso_banner_vis
                and iso_frame_st["isolateMode"] == "frame"
                and iso_exit_st["isolateMode"] == "all" and iso_banner_off
                and slc_x_st["sliceAxis"] == "x" and slc_y_st["sliceAxis"] == "y" and slc_off_st["sliceAxis"] == "off"
                and fem25_st["femMode"] == "25g" and fem25_st["femMeshCount"] >= 9 and fem25_leg
                and fem1_st["femMode"] == "1g"
                and fem_off_st["femMode"] == "off" and fem_leg_off
            )
            record("G14_cad_engineering_viewer_modes", g14_ok, {
                "iso_front": iso_front_st["isolateMode"], "cad_edges_auto_on": iso_front_st["cadEdgesOn"],
                "iso_exit_clean": iso_exit_st["isolateMode"] == "all" and iso_banner_off,
                "slice_x_y_off": [slc_x_st["sliceAxis"], slc_y_st["sliceAxis"], slc_off_st["sliceAxis"]],
                "fem_25g_1g_off": [fem25_st["femMode"], fem1_st["femMode"], fem_off_st["femMode"]],
                "fem_mesh_count": fem25_st["femMeshCount"], "fem_legend_toggle": fem25_leg and fem_leg_off,
            })

            # ========== GATE 9: Tab 2 Spec Nav Speed (< 260 ms) ==========
            await eval_js("document.getElementById('btn-tab-spec').click();")
            await asyncio.sleep(0.2)
            mod_ids = await eval_js("Array.from(document.querySelectorAll('.mod-nav-item')).map(a => a.dataset.targetMod)")
            nav_timings = []
            for mid_id in mod_ids:
                t_start = time.perf_counter()
                await eval_js(f"document.querySelector('.mod-nav-item[data-target-mod=\"{mid_id}\"]').click();")
                arrived = False
                elapsed_ms = 0.0
                for _ in range(40):
                    await asyncio.sleep(0.015)
                    pos_diff = await eval_js(f"""(() => {{
                      const c = document.getElementById('spec-scroll');
                      const el = document.getElementById('mod-{mid_id}');
                      const diff = Math.abs(el.getBoundingClientRect().top - c.getBoundingClientRect().top - 48);
                      const atBottom = (c.scrollTop + c.clientHeight >= c.scrollHeight - 4);
                      return {{ diff, atBottom, animRunning: scrollAnimId !== null }};
                    }})()""")
                    elapsed_ms = (time.perf_counter() - t_start) * 1000.0
                    if not pos_diff["animRunning"] and (pos_diff["diff"] < 40 or pos_diff["atBottom"]):
                        arrived = True
                        break
                nav_timings.append({"mod": mid_id, "arrived": arrived, "ms": round(elapsed_ms, 1)})
            nav_ok = len(nav_timings) == 12 and all(x["arrived"] and x["ms"] <= 260 for x in nav_timings)
            record("G9_spec_nav_speed_and_accuracy", nav_ok, {"timings": nav_timings})

            # ========== GATE 10: 10-Module Spec, 54-Item BOM, 7-Case FEM & Uncropped Media ==========
            spec_audit = await eval_js(r"""(() => {
              const rows = Array.from(document.querySelectorAll('#spec-tbody tr'));
              const modules = Array.from(document.querySelectorAll('#spec-tbody td.col-module'));
              const bomRows = Array.from(document.querySelectorAll('#bom-tbody tr'));
              const femRows = Array.from(document.querySelectorAll('#fem-tbody tr'));
              const links = Array.from(document.querySelectorAll('#spec-tbody a.src-link, #bom-tbody a.bom-src'));
              const badLinks = links.filter(a => !/^https?:\/\//.test(a.getAttribute('href') || '')).map(a => a.getAttribute('href'));
              const allHrefs = links.map(a => a.getAttribute('href') || '');
              const requiredDomains = ['github.com/Mondo-Robotics/Open-Beni', 'github.com/k5njm/open_ineb', 'fccid.io/2BXIE-LZA5211', 'youtube.com/watch?v=Ds3sKpndzTA', 'makerworld.com', 'mondorobotics.com'];
              const missingDomains = requiredDomains.filter(d => !allHrefs.some(h => h.includes(d)));
              const specCells = Array.from(document.querySelectorAll('#spec-tbody td.col-spec'));
              const forbiddenWords = specCells.filter(td => /(估算|推演|猜测|约莫)/.test(td.textContent)).map(td => td.textContent.slice(0, 40));

              const imgs = Array.from(document.querySelectorAll('#view-spec img'));
              const brokenImgs = [], distortedImgs = [];
              for (const im of imgs) {
                const src = im.getAttribute('src');
                if (!im.complete || im.naturalWidth === 0 || im.naturalHeight === 0) { brokenImgs.push(src); continue; }
                const rect = im.getBoundingClientRect();
                const natR = im.naturalWidth / im.naturalHeight;
                const renR = rect.width / Math.max(1, rect.height);
                const err = Math.abs(renR - natR) / natR;
                const objFit = getComputedStyle(im).objectFit;
                if (err > 0.03 || objFit === 'cover') {
                  distortedImgs.push({ src, natR: +natR.toFixed(3), renR: +renR.toFixed(3), errPct: +(err * 100).toFixed(2), objFit });
                }
              }
              return { moduleCount: modules.length, rowCount: rows.length, bomCount: bomRows.length, femCount: femRows.length, linkCount: links.length, badLinks, missingDomains, forbiddenWords, imgTotal: imgs.length, brokenImgs, distortedImgs };
            })()""")
            spec_ok = (
                spec_audit["moduleCount"] == 10 and spec_audit["rowCount"] == 26
                and spec_audit["bomCount"] == 54 and spec_audit["femCount"] >= 7
                and len(spec_audit["badLinks"]) == 0 and len(spec_audit["missingDomains"]) == 0
                and len(spec_audit["forbiddenWords"]) == 0 and spec_audit["imgTotal"] >= 20
                and len(spec_audit["brokenImgs"]) == 0 and len(spec_audit["distortedImgs"]) == 0
            )
            record("G10_spec_format_multisource_and_uncropped_media", spec_ok, spec_audit)

            # ========== GATE 13: FreeCAD Structural Lint & CalculiX 3D FEM Gate ==========
            lint_path = os.path.join(ROOT, "docs", "cad_structural_lint_report.json")
            lint_ok = False
            lint_detail = {"error": "missing_report"}
            if os.path.exists(lint_path):
                lr = json.loads(open(lint_path, "r", encoding="utf-8").read())
                lint_ok = bool(
                    lr.get("overall_passed")
                    and lr.get("brep_and_materials", {}).get("passed")
                    and lr.get("mfg_single_solid", {}).get("passed")
                    and lr.get("mfg_single_solid", {}).get("parts_checked") == 12
                    and lr.get("connectivity", {}).get("passed")
                    and lr.get("interferences", {}).get("passed")
                    and lr.get("fem_static_analysis", {}).get("passed")
                    and lr.get("fem_static_analysis", {}).get("cases_passed", 0) >= 7
                    and lr.get("fem_static_analysis", {}).get("cases_passed") == lr.get("fem_static_analysis", {}).get("cases_total")
                )
                lint_detail = {
                    "overall_passed": lr.get("overall_passed"),
                    "parts": lr.get("brep_and_materials", {}).get("total_parts"),
                    "mfg_single_solid": f'{lr.get("mfg_single_solid", {}).get("parts_checked", 0) - len(lr.get("mfg_single_solid", {}).get("failures", []))}/{lr.get("mfg_single_solid", {}).get("parts_checked", 0)}',
                    "floating": lr.get("connectivity", {}).get("floating_parts"),
                    "interference_failures": len(lr.get("interferences", {}).get("failures", [])),
                    "fem_passed": f'{lr.get("fem_static_analysis", {}).get("cases_passed")}/{lr.get("fem_static_analysis", {}).get("cases_total")}',
                    "min_sf_p99": lr.get("fem_static_analysis", {}).get("min_safety_factor_p99"),
                }
            record("G13_cad_structural_fem_pass", lint_ok, lint_detail)

            # ========== GATE 11: Zero Runtime JS Errors ==========
            record("G11_zero_js_runtime_errors", len(js_errors) == 0, {"js_errors": js_errors})

    finally:
        proc.terminate()
        try:
            proc.wait(timeout=4)
        except Exception:
            proc.kill()
        shutil.rmtree(profile_dir, ignore_errors=True)

    return checks, js_errors


async def run_selftest():
    """Negative-case selftest: inject 3 real defects into a temp copy and verify gates catch ALL 3!"""
    orig_txt = open(DEFAULT_HTML, "r", encoding="utf-8").read()
    tmp_html = os.path.join(ROOT, "web", "_selftest_mutated.html")
    mutated = orig_txt
    assert "<span>待机自平衡</span>" in mutated
    mutated = mutated.replace("<span>待机自平衡</span>", "<span>🔥待机自平衡</span>", 1)
    assert "width: 100%; height: auto; display: block; object-fit: contain;" in mutated
    mutated = mutated.replace("width: 100%; height: auto; display: block; object-fit: contain;", "width: 100%; height: 80px; display: block; object-fit: cover;", 1)
    assert "if (hopIdx >= 2 && PHYS.grounded) {\n      finishActionToIdle();" in mutated
    mutated = mutated.replace("if (hopIdx >= 2 && PHYS.grounded) {\n      finishActionToIdle();", "if (hopIdx >= 2 && PHYS.grounded) {\n      /* broken */", 1)

    open(tmp_html, "w", encoding="utf-8").write(mutated)
    try:
        checks, _ = await run_gate(tmp_html, take_shots=False, port=9349)
        by_id = {c["gate"]: c for c in checks}
        caught = {
            "emoji_caught": not by_id["G1_zero_emoji_ui"]["pass"],
            "gif_crop_caught": not by_id["G10_spec_format_multisource_and_uncropped_media"]["pass"],
            "jump_auto_idle_caught": not by_id["G6_motion_jump"]["pass"],
        }
        all_caught = all(caught.values())
        print("SELFTEST_RESULT=" + json.dumps({"all_caught": all_caught, "caught": caught}, ensure_ascii=False))
        return 0 if all_caught else 1
    finally:
        if os.path.exists(tmp_html):
            os.remove(tmp_html)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        sys.exit(asyncio.run(run_selftest()))

    checks, js_errors = asyncio.run(run_gate(DEFAULT_HTML, take_shots=True, port=9345))
    passed = sum(1 for c in checks if c["pass"])
    failed = [c for c in checks if not c["pass"]]
    report = {
        "target": DEFAULT_HTML,
        "total_gates": len(checks),
        "passed": passed,
        "failed_count": len(failed),
        "all_pass": len(failed) == 0,
        "gates": checks,
    }
    open(REPORT_JSON, "w", encoding="utf-8").write(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"FORMAL_GATE_SUMMARY: {passed}/{len(checks)} PASSED (failed={len(failed)})")
    for c in checks:
        mark = "PASS" if c["pass"] else "FAIL"
        print(f"  [{mark}] {c['gate']}")
        if not c["pass"]:
            print("        DETAIL:", json.dumps(c["detail"], ensure_ascii=False)[:400])
    sys.exit(0 if len(failed) == 0 else 1)


if __name__ == "__main__":
    main()
