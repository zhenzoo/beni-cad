import json
from pathlib import Path
from functools import lru_cache
import cv2
import numpy as np
import continuity_media as media
from camera_relay import jobs, label, ease
from chapter_reel import dependencies, sequence, BASE
from drive_sound import score
from film_brand import brand, lockup

REV = media.AS_BUILT / "rev12"


def load_pass(job, path, partial=False):
    src = REV / job
    ticket = src / "render.json"
    data = media.get(ticket)
    config = data["setting"]
    paths = [ticket, Path(__file__)]
    if config["resolution"] != 1920 or config["samples"] < 9:
        raise ValueError(("picture size", job))
    for file, digest in config["sources"].items():
        p = media.ROOT / file
        if media.sha(p) != digest:
            raise ValueError(("source mismatch", file))
        paths.append(p)
    keys = {}
    maximum = 0.
    for s, side, face in jobs(path):
        k = label(s, side)
        if partial and k not in data["frames"]:
            continue
        record = data["frames"][k]
        file = src / record["file"]
        if not 0 <= record["aim_error"] < .04 or record["layer"] != face:
            raise ValueError(("camera or layer", k))
        if not record["state"] or record["pose"] != json.loads(json.dumps(s.raw())) or media.sha(file) != record["sha"]:
            raise ValueError(("render mismatch", k))
        keys[k] = file
        maximum = max(maximum, record["aim_error"])
    if not partial and (keys.keys() != data["frames"].keys() or not keys):
        raise ValueError(("incomplete reel", job))
    print("registered", job, len(keys), round(maximum, 5), flush=True)
    def develop(s):
        front = media.raw((keys[label(s, 0)],))
        if len(s.faces) == 1:
            return front
        return media.reveal(front, media.raw((keys[label(s, 1)],)), s.weight, 1.45)
    return develop, paths, data["frames"]


def entrance(n):
    import entry_sequence as e
    tag = f"entry{n}all"
    count = e.t.ACTIVE[n]
    a, b = e.open_layers([tag], f"e{n}A", f"e{n}B", count)
    src = media.TAKES / tag / "shots.json"
    sources = [Path(e.__file__), Path(e.t.__file__), src, *[media.ROOT/k for k in media.get(src)["sources"]]]
    for side, items in enumerate((a, b)):
        for i, item in items.items():
            e.register(n, i, item, side)
    for i in a:
        path, _ = e.originals(n, i)
        if path:
            sources.append(path)
    def develop(i):
        pic, meta = e.expose(a, b, i)
        path, alpha = e.originals(n, i)
        if path:
            if n == 7 and media.get(path.with_suffix(".json")) != e.t.timeline()[i]:
                raise ValueError("earlier action")
            other = cv2.imread(str(path))
            interp = cv2.INTER_CUBIC if n == 7 else cv2.INTER_LANCZOS4
            pic = e.reveal(pic, cv2.resize(other, (1920, 1080), interpolation=interp), alpha, 1.34)
        return pic, e.t.profile(n, i)
    return develop, sources


class Timing:
    def __init__(self, n, shots):
        from module_entry import PREFIX, ACTIVE
        self.prefix = PREFIX[n]
        self.duration = (ACTIVE[n]+len(shots))/24
        self.points = [-self.prefix, *[s.clock for s in shots]]
        self.frames = [0, *range(ACTIVE[n], ACTIVE[n]+len(shots))]
        if np.min(np.diff(self.points)) < 0:
            raise ValueError("reverse time")
        self.unit = n

    def bed(self, offset, gain):
        return score(self.duration, offset-self.prefix/24, gain)

    def beat(self, start):
        return np.interp(24*start, self.points, self.frames)/24

    def sweep(self, start, duration):
        t = self.beat(start)
        end = self.beat(start+duration)
        return t, min(max(duration, (end-t)*.86), 2.25, self.duration-t)


def original_frame(n, module, s):
    import entry_sequence as e
    f = module.at(s["previous"])
    f.view = e.shift(s["camera"], -np.array(e.t.offset()))
    if not f.f:
        f.t = .18*(1.-ease(s["clock"], e.t.PREFIX[n]-12, e.t.PREFIX[n]))
    return f


def titles(module, pic, f):
    import leg_cut
    f.brand = True
    def probe(name, tip, opacity):
        if name == "text":
            if any(x < 44 or y < 136 or u > 747 or v > 1034 for x,y,u,v in tip):
                raise ValueError((f.t, tip))
        elif not (100 <= tip[0] <= 1910 and 25 < tip[1] < 1053):
            raise ValueError(("endpoint", name, f.t, tip))
    return leg_cut.frame(pic, f, draw=lambda x,d: module.lettering(x, d, probe))


def plate(n, job, source, module, plan, caption, here, timing=Timing, partial=False):
    import entry_sequence as e
    from beni_audio import SOURCES
    name = e.t.LABELS[n]
    count = e.t.ACTIVE[n]
    folder = {4: "trunk01/core", 5: "head01/signal"}[n]
    shots = plan.program()
    evidence = plan.verify()
    intro, opening = entrance(n)
    reel, paths, data = load_pass(source, shots, partial)
    route = media.WORK / folder
    raw = {s.j: route / f"{s.j:04}.png" for s in shots if not s.faces}
    paths.extend([*opening, *raw.values(), Path(here), Path(module.__file__), Path(plan.__file__),
                  e.ROOT / "scripts/leg_cut.py", e.ROOT / "scripts/drive_sequence.py", e.ROOT / "scripts/drive_sound.py",
                  BASE / (name+".mp4"), SOURCES / "spec.wav"])
    lockup(name)
    def develop(i):
        if i < count:
            pic, state = intro(i)
            f = original_frame(n, module, state)
        else:
            s = shots[i-count]
            pic = reel(s) if s.faces else cv2.imread(str(raw[s.j]), cv2.IMREAD_COLOR)
            f = caption(s)
        return brand(titles(module, pic, f), name)
    if partial:
        return develop
    total = count + len(shots)
    wave = module.soundtrack(None, timing(n, shots))
    result = media.author(job, name, sequence(develop, total), wave, total, dependencies(paths), bt=True)
    bridge = []
    for i, s in enumerate(shots):
        if i == 0 or shots[i-1].name != s.name:
            bridge.append([count+i, s.name, round(s.clock, 3), round(result["delta"][count+i], 4)])
    media.dump(media.OUT / job / "route.json", dict(sha=result["sha"], take=source, cuts=bridge,
                                                   geometry=evidence, images=len(data), count=total))
    print("route", bridge, flush=True)
