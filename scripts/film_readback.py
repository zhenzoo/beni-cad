import sys
from pathlib import Path
from subprocess import check_output
import json
import cv2
import numpy as np
import continuity_media as media
from film_brand import MARK, ORIGIN, SIGNATURE, TITLES, contrast, visible
from check_beni_release import opening_pixels, validate_layout

BASE = media.AS_BUILT / "rev12/baseline"


def timestamps(path, frames):
    raw = check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "packet=pts_time", "-of", "json", str(path)])
    pts = np.sort([float(s["pts_time"]) for s in json.loads(raw)["packets"]])
    if len(pts) != frames or np.max(abs(pts-np.arange(frames)/24)) > .000002:
        raise ValueError(("video clock", path.name))


def mark_coverage(movie, count, clean=None):
    name = movie.stem
    if name not in TITLES or media.sha(MARK) != SIGNATURE:
        raise ValueError(("company mark", name))
    ref = media.video_frames(clean) if clean else None
    data = []
    errors = []
    changes = []
    last = None
    still = None
    for i, img in enumerate(media.video_frames(movie)):
        if i == 0:
            still = img.copy()
        hit = contrast(img, name)
        visible(hit)
        data.append(hit)
        gray = cv2.cvtColor(cv2.resize(img[:, 560:], (240, 192), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        if last is not None:
            changes.append((i, round(float(cv2.absdiff(gray, last).mean()), 4)))
        last = gray
        if ref:
            raw = next(ref)
            diff = cv2.absdiff(raw, img)
            diff[:206, :764] = 0
            errors.append(float(diff.mean()))
    if len(data) != count or ref is not None and next(ref, None) is not None:
        raise ValueError(("frame count", name, len(data), count))
    if ref and (max(errors) > 2. or not np.array_equal(media.audio(clean), media.audio(movie))):
        raise ValueError(("preservation", name, max(errors)))
    old = media.get(BASE / "film_program.json")["opening"][name]
    layout = compare_layout(name, still, old)
    weak = {k: min(d[k] for d in data) for k in data[0]}
    mistakes = {}
    for key, y, x, b, r in [("logo", 40, 79, 114, 153), ("letters", 40, 170, 114, 402),
                              ("cn", 40, 440, 78, 604), ("product", 81, 441, 116, 532),
                              ("unit", 81, 538, 115, 632)]:
        test = still.copy()
        test[y:b, x:r] = still[20, 20]
        damaged = contrast(test, name)
        if damaged[key] >= 55 or np.array_equal(still, test):
            raise ValueError(("bad control", name, key))
        try:
            visible(damaged)
        except ValueError as exc:
            if exc.args[0][0] != "brand contrast":
                raise
            mistakes[key] = damaged[key]
        else:
            raise ValueError(("unseen defect", name, key))
    return dict(sha=media.sha(movie), official=ORIGIN, logo_sha=SIGNATURE, count=len(data), minimum=weak,
                removed=mistakes, opening=layout, change=sorted(changes, key=lambda pair: -pair[1])[:15],
                max_body_mae=round(max(errors), 4) if errors else None, audio_equal=bool(ref) if ref else None)


def without_mark(frame):
    copy = frame.copy()
    copy[:129, :648] = frame[129:130, :648]
    return copy


def compare_layout(name, still, old):
    args = (old["from_title"], old["from_model"], name in ("04-body", "06-head"))
    layout = opening_pixels(without_mark(still), *args)
    if name == "02-flex":
        prior = next(media.video_frames(BASE / (name+".mp4")))
        legacy = opening_pixels(prior, *args)
        if legacy != old:
            raise ValueError(("opening reference", name))
        validate_layout({name: legacy})
        body = opening_pixels(without_mark(prior), *args)
        layout["label_reference"] = body["title"]
        if abs(layout["model"]-body["model"])>2 or abs(layout["gap"]-body["gap"])>3:
            raise ValueError(("flex silhouette", layout))
    validate_layout({name: layout})
    return layout


def review(job, preserve=False):
    folder = media.safe_job(job)
    doc = media.get(folder / "verification.json")
    movie = folder / (doc["name"]+".mp4")
    if media.sha(movie) != doc["sha"]:
        raise ValueError("changed file")
    timestamps(movie, doc["frames"])
    proof = mark_coverage(movie, doc["frames"], BASE / movie.name if preserve else None)
    proof["baseline"] = media.sha(BASE / movie.name)
    proof["source"] = media.sha(Path(__file__))
    media.dump(folder / "mark.json", proof)
    print(proof, flush=True)
    return proof


if __name__ == "__main__":
    cv2.setNumThreads(2)
    review(sys.argv[1], "--same" in sys.argv)
