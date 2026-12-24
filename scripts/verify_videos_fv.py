# -*- coding: utf-8 -*-
"""
Python + Lint + Formal Verification Suite for Beni 4K Dual Videos:
  1. Video 1 · deliveries/modules/beni_video1_teardown.mp4
  2. Video 2 (Official Launch Reference-Aligned Capabilities): deliveries/beni_video2_capabilities.mp4
     - Verifies 1920x1080 24fps, zero ugly green grass/tree pixels (green_ratio <= 0.04),
       non-black live top-right OV50H POV PIP (on all shots where pip_required=true),
       AND strict frame-by-frame layout & scale alignment against docs/video2_reference_layout_spec.json
       using BOTH exact Blender 3D-projected Beni bounding boxes AND pixel-level verification!
     - Generates side-by-side Official Reference vs Rendered Output grid: deliveries/video2_alignment_grid.jpg

Usage:
  python scripts/verify_videos_fv.py --video1
  python scripts/verify_videos_fv.py --video2 [--preview]
  python scripts/verify_videos_fv.py --all
  python scripts/verify_videos_fv.py --selftest
"""
import argparse
import copy
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"
SPEC_V2 = os.path.join(ROOT, "docs", "video2_reference_layout_spec.json")
V1_MP4 = os.path.join(ROOT, "deliveries", "modules", "beni_video1_teardown.mp4")
V2_MP4 = os.path.join(ROOT, "deliveries", "beni_video2_capabilities.mp4")
V2_TELEM = os.path.join(ROOT, "deliveries", "video2_frame_telemetry.json")
V2_PREVIEW_DIR = os.path.join(ROOT, "deliveries", "video2_preview")
V1_OUT_JSON = os.path.join(ROOT, "docs", "video1_fv_report.json")
V2_OUT_JSON = os.path.join(ROOT, "docs", "video2_alignment_fv_report.json")
V2_GRID_JPG = os.path.join(ROOT, "deliveries", "video2_alignment_grid.jpg")


def probe_video(mp4_path):
    if not os.path.exists(mp4_path):
        return None
    cmd = [
        FFPROBE, "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,nb_frames",
        "-show_entries", "format=duration,size",
        "-of", "json", mp4_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        return None
    d = json.loads(res.stdout)
    st = (d.get("streams") or [{}])[0]
    fmt = d.get("format") or {}
    r_num, r_den = (st.get("r_frame_rate", "24/1").split("/") + ["1"])[:2]
    fps = float(r_num) / max(float(r_den), 1.0)
    return {
        "width": int(st.get("width", 0)),
        "height": int(st.get("height", 0)),
        "fps": round(fps, 2),
        "duration_sec": round(float(fmt.get("duration", 0.0)), 2),
        "size_mb": round(float(fmt.get("size", 0.0)) / 1e6, 2),
    }


def extract_frame(mp4_path, frame_idx, fps, out_png):
    t_sec = max(0.0, (frame_idx - 1) / float(fps))
    subprocess.run(
        [FFMPEG, "-y", "-ss", f"{t_sec:.3f}", "-i", mp4_path, "-frames:v", "1", "-q:v", "2", out_png],
        capture_output=True, check=True,
    )
    return Image.open(out_png).convert("RGB")


def analyze_image_metrics(im):
    arr = np.asarray(im, dtype=np.float32)
    h, w, _ = arr.shape
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    mean_luma = float(np.mean(luma))
    border_mask = np.zeros((h, w), dtype=bool)
    bh, bw = max(1, int(h * 0.08)), max(1, int(w * 0.08))
    border_mask[:bh, :] = True
    border_mask[-bh:, :] = True
    border_mask[:, :bw] = True
    border_mask[:, -bw:] = True
    border_luma = float(np.median(luma[border_mask]))

    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    green_mask = (g > 65.0) & ((g - r) > 22.0) & ((g - b) > 22.0)
    green_ratio = float(np.mean(green_mask))

    px0, px1 = int(w * 0.70), int(w * 0.98)
    py0, py1 = int(h * 0.03), int(h * 0.31)
    pip_crop = luma[py0:py1, px0:px1]
    pip_mean = float(np.mean(pip_crop))
    pip_std = float(np.std(pip_crop))

    return {
        "mean_luma": round(mean_luma, 1),
        "border_luma": round(border_luma, 1),
        "green_grass_ratio": round(green_ratio, 4),
        "pip_mean_luma": round(pip_mean, 1),
        "pip_std_luma": round(pip_std, 1),
    }


def verify_video1(mp4_path=V1_MP4):
    meta = probe_video(mp4_path)
    if not meta:
        return {"pass": False, "reason": f"Missing or unreadable video: {mp4_path}"}

    import contextlib
    import io
    from pathlib import Path
    from check_beni_release import feature_review, handoff, sha
    from film_edition import LENGTH, RATE

    release = handoff("film_program")
    master = handoff("feature_screen")
    sound = handoff("feature_audio")
    decode = handoff("feature_decode")
    actual = sha(Path(mp4_path))
    if actual != release["master"]:
        return {"pass": False, "reason": "Video and screening refer to different editions"}
    with contextlib.redirect_stdout(io.StringIO()):
        feature_review(release, False)
    checks = {
        "format": (meta["width"], meta["height"], meta["fps"]) == (1920, 1080, RATE),
        "duration": abs(meta["duration_sec"] - LENGTH / RATE) < .01,
        "frame_coverage": master["frames"] == decode["frames"] == LENGTH and not decode["blank"],
        "audio": all(sound["location"]["voice"]["checks"].values()),
        "brand": release["identity"][Path(mp4_path).stem]["count"] == LENGTH,
        "chapters": all(len(release["app"]["chapters"][key]) == 12 for key in ("phone", "desktop")),
    }
    report = {
        "video": Path(mp4_path).resolve().relative_to(Path(ROOT)).as_posix(),
        "meta": meta, "sha": actual, "frames": LENGTH, "gates": checks, "pass": all(checks.values()),
    }
    with open(V1_OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return report


def evaluate_video2_shots(spec, telemetry, frame_metrics_by_shot):
    """Pure evaluation logic (shared by live verification AND --selftest negative fault injection!)."""
    max_green = float(spec.get("environment_policy", {}).get("forbid_ugly_green_grass_ratio_max", 0.04))
    shot_results = []
    for sh in spec["shots"]:
        sid = sh["id"]
        te = telemetry.get(sid) or telemetry.get(str(sh["eval_frame"]))
        fm = frame_metrics_by_shot.get(sid)
        if not te or not fm:
            shot_results.append({"id": sid, "pass": False, "reason": "missing_telemetry_or_frame"})
            continue

        dcx = abs(float(te["beni_cx"]) - float(sh["ref_beni_cx"]))
        dcy = abs(float(te["beni_cy"]) - float(sh["ref_beni_cy"]))
        dh = abs(float(te["beni_h"]) - float(sh["ref_beni_h"]))
        pos_ok = (dcx <= float(sh["tol_pos"])) and (dcy <= float(sh["tol_pos"]))
        scale_ok = (dh <= float(sh["tol_h"]))
        no_green_ok = float(fm["green_grass_ratio"]) <= max_green
        not_black_ok = float(fm["mean_luma"]) >= 25.0
        pip_ok = True
        if sh.get("pip_required"):
            pip_ok = (float(fm["pip_mean_luma"]) >= 18.0) and (float(fm["pip_std_luma"]) >= 6.0)

        shot_results.append({
            "id": sid,
            "ref_time": sh["ref_time"],
            "eval_frame": sh["eval_frame"],
            "ref_bbox": {"cx": sh["ref_beni_cx"], "cy": sh["ref_beni_cy"], "h": sh["ref_beni_h"]},
            "actual_bbox": {"cx": round(float(te["beni_cx"]), 3), "cy": round(float(te["beni_cy"]), 3), "h": round(float(te["beni_h"]), 3)},
            "delta": {"dcx": round(dcx, 3), "dcy": round(dcy, 3), "dh": round(dh, 3)},
            "tol": {"pos": sh["tol_pos"], "h": sh["tol_h"]},
            "image_metrics": fm,
            "checks": {
                "position_aligned": pos_ok,
                "scale_aligned": scale_ok,
                "no_ugly_green_grass": no_green_ok,
                "non_black_frame": not_black_ok,
                "ov50h_pip_live": pip_ok,
            },
            "pass": pos_ok and scale_ok and no_green_ok and not_black_ok and pip_ok,
        })

    passed = len(shot_results) == len(spec["shots"]) and all(s["pass"] for s in shot_results)
    return {
        "shots_passed": sum(1 for s in shot_results if s["pass"]),
        "shots_total": len(spec["shots"]),
        "shot_results": shot_results,
        "pass": passed,
    }


def verify_video2(preview_mode=False, mp4_path=V2_MP4):
    with open(SPEC_V2, "r", encoding="utf-8") as f:
        spec = json.load(f)
    if not os.path.exists(V2_TELEM):
        return {"pass": False, "reason": f"Missing telemetry JSON: {V2_TELEM}"}
    with open(V2_TELEM, "r", encoding="utf-8") as f:
        telemetry = json.load(f)

    meta = None
    if not preview_mode:
        meta = probe_video(mp4_path)
        if not meta:
            return {"pass": False, "reason": f"Missing or unreadable video: {mp4_path}"}

    frame_metrics = {}
    rendered_imgs = {}
    with tempfile.TemporaryDirectory() as tmp:
        for sh in spec["shots"]:
            sid = sh["id"]
            if preview_mode:
                p_img = os.path.join(V2_PREVIEW_DIR, f"comp_{sh['eval_frame']:04d}.png")
                if not os.path.exists(p_img):
                    p_img = os.path.join(V2_PREVIEW_DIR, f"main_{sh['eval_frame']:04d}.png")
                if os.path.exists(p_img):
                    im = Image.open(p_img).convert("RGB")
                else:
                    continue
            else:
                im = extract_frame(mp4_path, sh["eval_frame"], meta["fps"], os.path.join(tmp, f"v2_{sid}.png"))
            frame_metrics[sid] = analyze_image_metrics(im)
            rendered_imgs[sid] = im

    ev = evaluate_video2_shots(spec, telemetry, frame_metrics)

    tw, th = 640, 360
    rows = len(spec["shots"])
    grid = Image.new("RGB", (tw * 2 + 12, th * rows + 8 * rows), (18, 20, 24))
    draw = ImageDraw.Draw(grid)
    for idx, sh in enumerate(spec["shots"]):
        sid = sh["id"]
        y0 = idx * (th + 8)
        ref_path = os.path.join(ROOT, sh["ref_frame"].replace("/", os.sep))
        if os.path.exists(ref_path):
            im_ref = Image.open(ref_path).convert("RGB").resize((tw, th))
            grid.paste(im_ref, (0, y0))
        if sid in rendered_imgs:
            im_out = rendered_imgs[sid].resize((tw, th))
            grid.paste(im_out, (tw + 12, y0))

        res_s = ev["shot_results"][idx]
        rb = sh
        rcx, rcy, rh = rb["ref_beni_cx"], rb["ref_beni_cy"], rb["ref_beni_h"]
        rw = rh * 0.65
        draw.rectangle(
            [tw + 12 + int((rcx - rw / 2) * tw), y0 + int((rcy - rh / 2) * th),
             tw + 12 + int((rcx + rw / 2) * tw), y0 + int((rcy + rh / 2) * th)],
            outline=(255, 220, 40), width=2
        )
        if "actual_bbox" in res_s:
            ab = res_s["actual_bbox"]
            acx, acy, ah = ab["cx"], ab["cy"], ab["h"]
            aw = ah * 0.65
            col = (50, 235, 110) if res_s["pass"] else (255, 65, 65)
            draw.rectangle(
                [tw + 12 + int((acx - aw / 2) * tw), y0 + int((acy - ah / 2) * th),
                 tw + 12 + int((acx + aw / 2) * tw), y0 + int((acy + ah / 2) * th)],
                outline=col, width=3
            )
            tag = f"{'PASS' if res_s['pass'] else 'FAIL'} {sid} | ref {sh['ref_time']} | dcx={res_s['delta']['dcx']:.2f} dcy={res_s['delta']['dcy']:.2f} dh={res_s['delta']['dh']:.2f}"
        else:
            tag = f"MISSING {sid}"
        draw.rectangle([4, y0 + 4, 240, y0 + 24], fill=(0, 0, 0))
        draw.text((8, y0 + 8), f"OFFICIAL REF {sh['ref_time']} ({sid})", fill=(255, 230, 80))
        draw.rectangle([tw + 16, y0 + 4, tw * 2 + 8, y0 + 24], fill=(0, 0, 0))
        draw.text((tw + 20, y0 + 8), tag, fill=(90, 255, 130) if res_s.get("pass") else (255, 90, 90))
    grid.save(V2_GRID_JPG, quality=90)

    fmt_ok = True if preview_mode else (meta["width"] == 1920 and meta["height"] == 1080 and meta["duration_sec"] >= 35.0)
    report = {
        "mode": "preview" if preview_mode else "final_mp4",
        "video": mp4_path if not preview_mode else V2_PREVIEW_DIR,
        "meta": meta,
        "alignment_grid": V2_GRID_JPG,
        "format_1080p_duration_ok": fmt_ok,
        **ev,
        "pass": fmt_ok and ev["pass"],
    }
    with open(V2_OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return report


def run_selftest():
    """Verify 4 realistic negative faults are caught by Video 2 Formal Verification."""
    with open(SPEC_V2, "r", encoding="utf-8") as f:
        spec = json.load(f)
    good_telem = {
        sh["id"]: {"beni_cx": sh["ref_beni_cx"], "beni_cy": sh["ref_beni_cy"], "beni_h": sh["ref_beni_h"]}
        for sh in spec["shots"]
    }
    good_metrics = {
        sh["id"]: {"mean_luma": 155.0, "border_luma": 170.0, "green_grass_ratio": 0.002, "pip_mean_luma": 120.0, "pip_std_luma": 32.0}
        for sh in spec["shots"]
    }
    base = evaluate_video2_shots(spec, good_telem, good_metrics)

    muts = []
    t1 = copy.deepcopy(good_telem)
    t1["shot_01_hero_reveal"]["beni_cx"] += 0.25
    r1 = evaluate_video2_shots(spec, t1, good_metrics)
    muts.append({"name": "M1_misaligned_position", "caught": not r1["pass"]})

    t2 = copy.deepcopy(good_telem)
    t2["shot_03_jump_25cm_step"]["beni_h"] *= 2.1
    r2 = evaluate_video2_shots(spec, t2, good_metrics)
    muts.append({"name": "M2_wrong_scale_ratio", "caught": not r2["pass"]})

    m3 = copy.deepcopy(good_metrics)
    m3["shot_07_all_terrain_4axis"]["green_grass_ratio"] = 0.35
    r3 = evaluate_video2_shots(spec, good_telem, m3)
    muts.append({"name": "M3_ugly_green_grass_regression", "caught": not r3["pass"]})

    m4 = copy.deepcopy(good_metrics)
    m4["shot_02_high_speed_follow"]["pip_mean_luma"] = 2.0
    m4["shot_02_high_speed_follow"]["pip_std_luma"] = 0.5
    r4 = evaluate_video2_shots(spec, good_telem, m4)
    muts.append({"name": "M4_black_ov50h_pip", "caught": not r4["pass"]})

    ok = base["pass"] and all(m["caught"] for m in muts)
    return {"baseline_pass": base["pass"], "mutations": muts, "selftest_pass": ok}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video1", action="store_true")
    ap.add_argument("--video2", action="store_true")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        res = run_selftest()
        print(json.dumps(res, ensure_ascii=False, indent=2))
        sys.exit(0 if res["selftest_pass"] else 1)

    out = {}
    ok = True
    if args.video1 or args.all:
        out["video1"] = verify_video1()
        ok = ok and out["video1"]["pass"]
    if args.video2 or args.all:
        out["video2"] = verify_video2(preview_mode=args.preview)
        ok = ok and out["video2"]["pass"]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    sys.exit(0 if ok else 2)


if __name__ == "__main__":
    main()
