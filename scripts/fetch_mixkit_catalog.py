"""
Fetch full Mixkit royalty-free music catalog (title, author, tags, exact MP3 URL) across all Beni demo scene moods
+ Mixkit transition sound effects (whoosh / swell / shimmer) for natural audio rack-focus accents.
"""
import os
import re
import json
import html as hlib
import urllib.request

CATS = [
    ("studio_tech",    "https://mixkit.co/free-stock-music/electronic/"),
    ("street_action",  "https://mixkit.co/free-stock-music/driving/"),
    ("coastal_sunset", "https://mixkit.co/free-stock-music/mood/chill/"),
    ("coastal_summer", "https://mixkit.co/free-stock-music/tag/summer/"),
    ("park_sports",    "https://mixkit.co/free-stock-music/sports/"),
    ("court_upbeat",   "https://mixkit.co/free-stock-music/mood/upbeat/"),
    ("dance_hiphop",   "https://mixkit.co/free-stock-music/hip-hop/"),
    ("spec_clean",     "https://mixkit.co/free-stock-music/tag/tech/"),
]

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"}

def fetch_music(url):
    req = urllib.request.Request(url, headers=HDR)
    txt = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
    # Split by audio-player cards
    blocks = txt.split('data-audio-player-preview-url-value="')
    items = []
    seen = set()
    for b in blocks[1:]:
        mp3 = b.split('"', 1)[0]
        if not mp3.endswith(".mp3") or mp3 in seen:
            continue
        seen.add(mp3)
        chunk = b[:2200]
        m_title = re.search(r'item-grid-card__title[^>]*>\s*([^<]+?)\s*<', chunk)
        m_auth  = re.search(r'item-grid-music-preview__author[^>]*>\s*([^<]+?)\s*<', chunk)
        tags = [hlib.unescape(t.strip()) for t in re.findall(r'item-grid-music-preview__tag[^>]*>\s*([^<]+?)\s*<', chunk)]
        items.append({
            "title": hlib.unescape(m_title.group(1).strip()) if m_title else "?",
            "author": hlib.unescape(m_auth.group(1).strip()) if m_auth else "?",
            "tags": tags[:5],
            "mp3": mp3,
        })
    return items

catalog = {}
for key, url in CATS:
    try:
        items = fetch_music(url)
        catalog[key] = items[:8]
        print(f"=== {key} ({len(items)} found) ===")
        for it in items[:5]:
            print(f"  {it['title']:28s} | {it['author']:22s} | {','.join(it['tags'])} | {it['mp3']}")
    except Exception as e:
        print(f"[{key}] ERR: {e}")

# Also check Mixkit transition SFX (soft whoosh / swoosh)
try:
    req = urllib.request.Request("https://mixkit.co/free-sound-effects/transition/", headers=HDR)
    txt = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
    sfx = []
    for b in txt.split('data-audio-player-preview-url-value="')[1:12]:
        u = b.split('"', 1)[0]
        m_t = re.search(r'item-grid-card__title[^>]*>\s*([^<]+?)\s*<', b[:1500])
        if u.endswith(".mp3") or u.endswith(".wav"):
            sfx.append({"title": hlib.unescape(m_t.group(1).strip()) if m_t else "?", "url": u})
    catalog["transition_sfx"] = sfx
    print("=== transition_sfx ===")
    for s in sfx[:6]:
        print(f"  {s['title']:32s} | {s['url']}")
except Exception as e:
    print("[transition_sfx] ERR:", e)

out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reference", "mixkit_catalog.json")
open(out, "w", encoding="utf-8").write(json.dumps(catalog, indent=2, ensure_ascii=False))
print("SAVED:", out)
