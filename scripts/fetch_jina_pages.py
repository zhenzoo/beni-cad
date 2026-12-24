import os
import urllib.request

# Load JINA_API_KEY from VIBECODING_ROOT/.env without printing it
jina_key = os.environ.get("JINA_API_KEY", "")
if not jina_key:
    root = os.environ.get("VIBECODING_ROOT")
    env_path = os.path.join(root, ".env") if root else None
    if env_path and os.path.isfile(env_path):
        for ln in open(env_path, encoding="utf-8", errors="ignore"):
            ln = ln.strip()
            if ln.startswith("JINA_API_KEY="):
                jina_key = ln.split("=", 1)[1].strip().strip('"').strip("'")
                break

proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy else {}))

out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reference", "official")
os.makedirs(out, exist_ok=True)

targets = [
    ("official_beni.md", "https://r.jina.ai/https://www.mondorobotics.com/products/beni-camera-robot"),
    ("official_battery.md", "https://r.jina.ai/https://www.mondorobotics.com/products/beni-battery"),
    ("makerworld_beni.md", "https://r.jina.ai/https://makerworld.com/en/collections/37985353-beni-parts"),
    ("roboatlas_beni.md", "https://r.jina.ai/https://www.roboatlas.ai/en-US/companies/mondo-robotics"),
]

for fname, url in targets:
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0",
        **({"Authorization": f"Bearer {jina_key}"} if jina_key else {})
    })
    try:
        with op.open(req, timeout=30) as r:
            txt = r.read().decode("utf-8", errors="ignore")
        open(os.path.join(out, fname), "w", encoding="utf-8").write(txt)
        print(f"OK {fname}: {len(txt)} chars")
    except Exception as e:
        print(f"ERR {fname}: {e}")
