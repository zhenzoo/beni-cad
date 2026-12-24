import os
import sys
import urllib.request

out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reference", "fcc")
os.makedirs(out_dir, exist_ok=True)

urls = {
    "id_label.pdf": "https://fccid.io/2BXIE-LZA5211/Label/ID-Label-and-Location-9694879.pdf",
    "ant_gain_1.pdf": "https://fccid.io/2BXIE-LZA5211/Test-Report/Antenna-Gain-Info-9683546.pdf",
    "ant_gain_bt_wifi.pdf": "https://fccid.io/2BXIE-LZA5211/Test-Report/Antenna-Gain-Info-Bluetooth-WiFi-9694820.pdf",
    "ant_gain_wbt.pdf": "https://fccid.io/2BXIE-LZA5211/Test-Report/Antenna-Gain-Info-WBT-9694877.pdf",
    "rf_exposure.pdf": "https://fccid.io/2BXIE-LZA5211/RF-Exposure-Info/RF-Exposure-Info-9694878.pdf",
    "test_wbt.pdf": "https://fccid.io/2BXIE-LZA5211/Test-Report/Test-Report-WBT-9696732.pdf",
    "test_5g_wlan.pdf": "https://fccid.io/2BXIE-LZA5211/Test-Report/Test-Report-5G-WLAN-9694832.pdf",
    "test_ble_24g.pdf": "https://fccid.io/2BXIE-LZA5211/Test-Report/Test-Report-BLE-2-4G-WLAN-9694792.pdf",
}

proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy else {}))
opener.addheaders = [
    ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"),
    ("Referer", "https://fccid.io/2BXIE-LZA5211"),
]

for name, url in urls.items():
    dst = os.path.join(out_dir, name)
    if os.path.exists(dst) and os.path.getsize(dst) > 1000:
        print(f"CACHED {name}: {os.path.getsize(dst)} bytes")
        continue
    try:
        with opener.open(url, timeout=25) as r:
            data = r.read()
            if data[:4] == b"%PDF":
                with open(dst, "wb") as f:
                    f.write(data)
                print(f"OK {name}: {len(data)} bytes")
            else:
                print(f"NOT_PDF {name}: len={len(data)} head={data[:120]!r}")
    except Exception as e:
        print(f"ERR {name}: {e}")
