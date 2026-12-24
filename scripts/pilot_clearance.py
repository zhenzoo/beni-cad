import argparse
from collections import Counter
from pathlib import Path
import json
import itertools
import numpy as np

from drive_fit import mf, manifold
from engineering_paths import sha

ROOT = Path(__file__).resolve().parents[1]


def solid(f, tag):
    if sha(f) != tag["digest"]:
        raise ValueError(("stale facet data", f))
    count = tag["facets"]
    data = np.fromfile(f, offset=84, dtype=np.dtype([("n", "<3f"), ("v", "<9f"), ("tag", "<u2")]))
    if len(data) != count or f.stat().st_size != 84 + count * 50:
        raise ValueError(("binary STL count", f, count, len(data)))
    v, i = np.unique(data["v"].reshape(-1, 3), axis=0, return_inverse=True)
    i = i.reshape(-1, 3)
    obj = manifold(v, i)
    err = str(obj.status())
    if obj.status() != mf.Error.NoError or obj.volume() <= 0.:
        return None, err
    return obj, err


def box_distance(first, second):
    low = np.maximum(first[0], second[0])
    high = np.minimum(first[1], second[1])
    return np.linalg.norm(np.maximum(0., low - high))


def review(root, output):
    read = lambda p: json.loads(p.read_bytes())
    data = read(output / "pairs.json")
    record = read(root / "stack.json")
    if sha(root / "BeniStudy.FCStd") != data["assembly"] or data["assembly"] != record["check"]["sha"]:
        raise ValueError("wrong assembly")
    a = data["bounds"]
    changed = set(record["parts"])
    intact = set(a) - changed
    if set(data["changed"]) != changed or len(a) != record["visible"]:
        raise ValueError("wrong part inventory")
    pairs = [tuple(row) for row in data["pairs"]]
    candidates = itertools.chain(itertools.product(changed, intact), itertools.combinations(sorted(changed), 2))
    required = {pair for pair in candidates if box_distance(*(a[k] for k in pair)) < data["guard_mm"]}
    if set(pairs) != required or len(required) != len(pairs):
        raise ValueError("incomplete neighbourhood")
    objects = {}
    problems = {}
    for k, tag in data["objects"].items():
        body, status = solid(output / "facets" / tag["file"], tag)
        if body is None:
            problems[k] = status
            continue
        objects[k] = body
    status = Counter()
    near, review, omitted = [], [], []
    for first, second in pairs:
        if first in problems or second in problems:
            omitted.append([first, second])
            status["invalid"] += 1
            continue
        l, r = objects[first], objects[second]
        if box_distance(np.reshape(l.bounding_box(), (2, 3)), np.reshape(r.bounding_box(), (2, 3))) >= data["guard_mm"]:
            status["box_separated"] += 1
            continue
        dist = l.min_gap(r, data["guard_mm"])
        if dist >= data["guard_mm"]:
            status["screen_separated"] += 1
            continue
        ov = 0.
        if dist < 1.e-5:
            cross = l ^ r
            if cross.status() != mf.Error.NoError:
                omitted.append([first, second])
                status["boolean_error"] += 1
                continue
            ov = abs(cross.volume())
        if not np.isfinite(dist + ov):
            raise ValueError("invalid result")
        if ov > 1.e-7:
            status["suspected"] += 1
            review.append([first, second, ov])
        else:
            status["close"] += 1
            near.append([first, second, dist])
    if sum(status.values()) != len(pairs):
        raise ValueError("incomplete pair classification")
    result = dict(assembly=data["assembly"], counts=status, unchanged=len(intact), revised=len(changed),
                  guard_mm=data["guard_mm"], broad_pairs=len(pairs), cross_space=data["cross_space"],
                  close_mm=near, suspected_mm3=review, bad_mesh=problems, unresolved=omitted,
                  scope="Single saved pose, changed vs installed and changed vs changed. STL screen, verify contacts in BRep.",
                  release=False)
    (output / "screen.json").write_text(json.dumps(result, indent=2, allow_nan=False), "utf8")
    print(status, problems, review[:20], flush=True)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("--root", type=Path, default=ROOT / "deliveries/prototype/mechanics")
    args = p.parse_args()
    review(args.root, args.directory)
