import os
import json
import time
import base64
import asyncio
import subprocess
import urllib.request
import websockets

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "file:///" + os.path.join(ROOT, "web", "index.html").replace("\\", "/")
SHOT_DIR = os.path.join(ROOT, "scripts", "verify_shots")
os.makedirs(SHOT_DIR, exist_ok=True)
EDGE = os.environ.get("EDGE_EXE") or os.path.join(os.environ.get("ProgramFiles(x86)") or os.environ["ProgramFiles"], "Microsoft", "Edge", "Application", "msedge.exe")
PROFILE = os.path.join(SHOT_DIR, "_edge_profile")
PORT = 9337

async def run_verify():
    proc = subprocess.Popen([
        EDGE, "--headless=new", f"--remote-debugging-port={PORT}",
        f"--user-data-dir={PROFILE}", "--window-size=1600,960",
        "--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl",
        "--disable-gpu-sandbox", "--no-first-run", "--no-default-browser-check",
        "about:blank"
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ws_url = None
        for _ in range(40):
            try:
                data = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=2).read())
                pages = [x for x in data if x.get("type") == "page"]
                if pages:
                    ws_url = pages[0]["webSocketDebuggerUrl"]
                    break
            except Exception:
                await asyncio.sleep(0.25)
        if not ws_url:
            raise RuntimeError("Edge CDP failed to start")

        errors = []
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
                        errors.append("EX: " + json.dumps(msg["params"].get("exceptionDetails", {}).get("text")))
                    elif msg.get("method") == "Runtime.consoleAPICalled":
                        p = msg["params"]
                        if p.get("type") == "error":
                            errors.append("CONSOLE_ERR: " + " ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", [])))

            async def eval_js(expr):
                r = await send("Runtime.evaluate", {"expression": expr, "returnByValue": True})
                return r.get("result", {}).get("value")

            async def snap(fname):
                r = await send("Page.captureScreenshot", {"format": "png"})
                open(os.path.join(SHOT_DIR, fname), "wb").write(base64.b64decode(r["data"]))

            await send("Page.enable")
            await send("Runtime.enable")
            await send("Emulation.setDeviceMetricsOverride", {"width": 1600, "height": 960, "deviceScaleFactor": 1, "mobile": False})
            await send("Page.navigate", {"url": URL})

            # Wait up to 25s for loading overlay to hide
            loaded = False
            for _ in range(100):
                st = await eval_js("document.getElementById('loading-overlay') && document.getElementById('loading-overlay').style.display")
                if st == "none":
                    loaded = True
                    break
                await asyncio.sleep(0.25)
            await asyncio.sleep(0.9)

            await snap("01_solid_3d.png")

            # Shot 2: 22% transparent shell + clicked part popup + 20% explode
            await eval_js("presetOpacity(22); setExplode(18); document.getElementById('rng-explode').value=18; selectPart('Sunrise_X5_SoC_Heatsink');")
            await asyncio.sleep(0.6)
            await snap("02_transparent_popup.png")

            # Shot 3: FreeCAD Street Scene + Stairs + Offroad wheels + Live 4K 155 deg PiP
            await eval_js("closePartPopup(); setExplode(0); document.getElementById('rng-explode').value=0; presetOpacity(100); setWheelType('offroad'); setAction('stairs'); toggleCameraMode();")
            await asyncio.sleep(1.3)
            await snap("03_street_physics_pip.png")

            # Shot 4: Tab 2 Spec Sheet + verify all 32 images loaded
            await eval_js("switchTab('spec');")
            await asyncio.sleep(0.8)
            img_stats = await eval_js("""(() => {
              const imgs = Array.from(document.querySelectorAll('#view-spec img'));
              const broken = imgs.filter(i => !i.complete || i.naturalWidth === 0).map(i => i.getAttribute('src'));
              return { total: imgs.length, broken };
            })()""")
            await snap("04_spec_sheet.png")

            stats3d = await eval_js("""(() => ({
              partCount: partNodes.size,
              jointsReady: Object.fromEntries(Object.entries(joints).map(([k,v]) => [k, !!v])),
              hudSpeed: document.getElementById('hud-speed').textContent,
              hudHeight: document.getElementById('hud-height').textContent
            }))()""")

            print("VERIFY_RESULT=" + json.dumps({
                "loaded": loaded, "errors": errors, "img_stats": img_stats, "stats3d": stats3d
            }, ensure_ascii=False, indent=2))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=4)
        except Exception:
            proc.kill()

asyncio.run(run_verify())
