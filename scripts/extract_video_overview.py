import os
import subprocess
from PIL import Image, ImageDraw, ImageFont

ffmpeg = os.environ.get("FFMPEG_EXE") or "ffmpeg"
video = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reference", "videos", "kpopRC_teardown", "kpoprc_teardown.mp4")
frames_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reference", "videos", "kpopRC_frames", "every5s")
sheets_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reference", "videos", "kpopRC_frames", "sheets")
audio_mp3 = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reference", "videos", "kpopRC_teardown", "kpoprc_audio.mp3")

os.makedirs(frames_dir, exist_ok=True)
os.makedirs(sheets_dir, exist_ok=True)

# 1. Extract audio mp3
if not os.path.exists(audio_mp3):
    subprocess.run([ffmpeg, "-y", "-i", video, "-vn", "-acodec", "libmp3lame", "-q:a", "4", audio_mp3], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("AUDIO_OK:", os.path.getsize(audio_mp3))

# 2. Extract 1 frame every 5 seconds at 640px wide
subprocess.run([
    ffmpeg, "-y", "-i", video,
    "-vf", "fps=1/5,scale=480:-1",
    "-q:v", "4",
    os.path.join(frames_dir, "f_%03d.jpg")
], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

imgs = sorted(f for f in os.listdir(frames_dir) if f.endswith(".jpg"))
print("EXTRACTED_FRAMES:", len(imgs))

# 3. Build 5x6 contact sheets with mm:ss timestamps
cols, rows = 5, 6
per_sheet = cols * rows
if imgs:
    sample = Image.open(os.path.join(frames_dir, imgs[0]))
    tw, th = sample.size
    for s_idx in range(0, len(imgs), per_sheet):
        chunk = imgs[s_idx:s_idx + per_sheet]
        sheet = Image.new("RGB", (cols * tw, rows * th), (20, 20, 20))
        draw = ImageDraw.Draw(sheet)
        for i, fn in enumerate(chunk):
            im = Image.open(os.path.join(frames_dir, fn))
            r, c = divmod(i, cols)
            x, y = c * tw, r * th
            sheet.paste(im, (x, y))
            # f_001 -> ~2.5s (actually fps=1/5 takes center or start: index 0 -> ~2.5s; label exact (idx)*5s)
            sec = (s_idx + i) * 5
            label = f"{sec//60:02d}:{sec%60:02d} ({sec}s)"
            draw.rectangle([x+4, y+4, x+145, y+26], fill=(0, 0, 0))
            draw.text((x+8, y+8), label, fill=(255, 230, 0))
        out_p = os.path.join(sheets_dir, f"sheet_{s_idx//per_sheet + 1}.jpg")
        sheet.save(out_p, quality=85)
        print("SHEET:", out_p)
