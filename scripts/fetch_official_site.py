import os
import re
import json
import urllib.request

proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy else {}))
opener.addheaders = [("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36")]

ref_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reference", "official")
os.makedirs(ref_dir, exist_ok=True)

def fetch(url):
    with opener.open(url, timeout=25) as r:
        return r.read().decode("utf-8", errors="ignore")

# 1. Support page -> PDF links
sup_html = fetch("https://www.mondorobotics.com/pages/support/product-tutorials")
pdfs = sorted(set(re.findall(r'https?://[^\s"\'<>]+\.pdf(?:\?[^\s"\'<>]*)?', sup_html, re.I)))
print("SUPPORT_PDFS:", json.dumps(pdfs, indent=2))
for i, u in enumerate(pdfs):
    fname = os.path.basename(u.split("?")[0]) or f"doc_{i}.pdf"
    dst = os.path.join(ref_dir, fname)
    try:
        with opener.open(u, timeout=30) as r:
            b = r.read()
            if b[:4] == b"%PDF":
                open(dst, "wb").write(b)
                print(f"SAVED_PDF {fname}: {len(b)} bytes")
    except Exception as e:
        print(f"ERR_PDF {u}: {e}")

# 2. Product page -> save html + extract text around specs
prod_html = fetch("https://www.mondorobotics.com/products/beni-camera-robot")
open(os.path.join(ref_dir, "beni_product.html"), "w", encoding="utf-8").write(prod_html)
print("PROD_HTML_BYTES:", len(prod_html))

# Extract spec-like tables or JSON blocks
# Strip scripts/styles for readable text
clean = re.sub(r'<script.*?</script>', '\n', prod_html, flags=re.S|re.I)
clean = re.sub(r'<style.*?</style>', '\n', clean, flags=re.S|re.I)
clean = re.sub(r'<[^>]+>', '\n', clean)
lines = [re.sub(r'\s+', ' ', ln).strip() for ln in clean.splitlines()]
lines = [ln for ln in lines if ln]
open(os.path.join(ref_dir, "beni_product_text.txt"), "w", encoding="utf-8").write("\n".join(lines))
print("PROD_TEXT_LINES:", len(lines))
# Print lines around "Specifications" or "Dimensions"
for idx, ln in enumerate(lines):
    if any(k in ln.lower() for k in ["dimensions", "weight", "battery", "camera", "sensor", "speed", "jump", "specs"]):
        print(f"[L{idx}] {ln}")
        if idx > 500:
            break
