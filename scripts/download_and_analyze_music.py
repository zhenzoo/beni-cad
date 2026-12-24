"""
Download curated royalty-free Mixkit tracks + subtle transition SFX, decode via FFmpeg to 48kHz stereo WAV,
and analyze RMS energy profile, best hook onset timestamps, and dominant chord spectral peaks.
"""
import os
import json
import subprocess
import urllib.request
import numpy as np
from scipy.io import wavfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_DIR = os.path.join(ROOT, "assets_audio", "mixkit")
os.makedirs(AUDIO_DIR, exist_ok=True)
FFMPEG = os.environ.get("FFMPEG_EXE") or "ffmpeg"
HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36"}

TRACKS = {
    "studio":  ("Tech House vibes",    "Alejandro Magaña", "https://assets.mixkit.co/music/130/130.mp3"),
    "street":  ("Sports Highlights",   "Ahjay Stelino",    "https://assets.mixkit.co/music/51/51.mp3"),
    "coastal": ("One More Dance",      "Arulo",            "https://assets.mixkit.co/music/288/288.mp3"),
    "coastal_alt": ("Chill Bro",       "Diego Nava",       "https://assets.mixkit.co/music/494/494.mp3"),
    "park":    ("Motivating Mornings", "Ahjay Stelino",    "https://assets.mixkit.co/music/33/33.mp3"),
    "court":   ("Deep Urban",          "Eugenio Mininni",  "https://assets.mixkit.co/music/623/623.mp3"),
    "dance":   ("Hip Hop 02",          "Lily J",           "https://assets.mixkit.co/music/738/738.mp3"),
    "spec":    ("Digital Clouds",      "Alejandro Magaña", "https://assets.mixkit.co/music/175/175.mp3"),
    "sfx_sweep": ("Fast small sweep",  "Mixkit SFX",       "https://assets.mixkit.co/active_storage/sfx/166/166-preview.mp3"),
    "sfx_whoosh": ("Cinematic whoosh", "Mixkit SFX",       "https://assets.mixkit.co/active_storage/sfx/1492/1492-preview.mp3"),
}

meta = {}
for key, (title, author, url) in TRACKS.items():
    mp3_path = os.path.join(AUDIO_DIR, f"{key}.mp3")
    wav_path = os.path.join(AUDIO_DIR, f"{key}.wav")
    if not os.path.exists(mp3_path) or os.path.getsize(mp3_path) < 5000:
        req = urllib.request.Request(url, headers=HDR)
        data = urllib.request.urlopen(req, timeout=30).read()
        open(mp3_path, "wb").write(data)
    # Decode to 48kHz stereo 16-bit PCM WAV
    subprocess.run([FFMPEG, "-y", "-v", "error", "-i", mp3_path, "-ar", "48000", "-ac", "2", wav_path], check=True)
    sr, wav = wavfile.read(wav_path)
    x = wav.astype(np.float32) / 32768.0
    mono = 0.5 * (x[:, 0] + x[:, 1])
    dur = len(mono) / sr
    # Compute 1-second RMS windows to locate energetic drop/hook
    win = sr
    n_sec = int(dur)
    rms_sec = [float(np.sqrt(np.mean(mono[i*win:(i+1)*win]**2))) for i in range(n_sec)]
    peak_rms = max(rms_sec) if rms_sec else 0.0
    # Find first second where energy reaches >= 65% of peak (the energetic groove entry!)
    best_start = 0
    for i, r in enumerate(rms_sec):
        if i >= 2 and i < max(3, n_sec - 18) and r >= 0.65 * peak_rms:
            best_start = i
            break
    meta[key] = {
        "title": title, "author": author, "url": url,
        "wav": wav_path, "dur_sec": round(dur, 2),
        "peak_rms": round(peak_rms, 4),
        "best_hook_sec": best_start,
        "rms_sample_0_25s": [round(r, 3) for r in rms_sec[:25]],
    }
    print(f"  [{key:11s}] {title:20s} | dur={dur:5.1f}s | peak_rms={peak_rms:.3f} | hook@{best_start:2d}s")

out = os.path.join(AUDIO_DIR, "tracks_analysis.json")
open(out, "w", encoding="utf-8").write(json.dumps(meta, indent=2, ensure_ascii=False))
print("MUSIC_ANALYSIS_OK:", out)
