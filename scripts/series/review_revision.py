from __future__ import annotations
from copy import deepcopy
from pathlib import Path
import argparse
import subprocess

import numpy as np
from bs4 import BeautifulSoup
from scipy.io import wavfile

from assemble_program import SOURCE, PUBLISHED, BLOCK, HZ
from encode import DIR, take
from stage_mesh import ROOT, FPS, HEIGHT, WIDTH, digest, read, dump, ensure
from review import Reject, must, checks
from review_program import tone_check
from inspect_sections import coded

MECH = ROOT / "deliveries/prototype/mechanics"
FILM = "A12-inside-the-bay.mp4"
SECTION = SOURCE / "A12/sections.json"
PAIRS = [
    ("housing", 20., 22.5, 0., 1.),
    ("card", 49.25, 51.75, 0., 1.),
    ("camera_new", 115.75, 118., 0., 1.),
    ("jf_original", 132.75, 136., 1., 0.)
]
CUES = [0, 25, 51, 79, 116, 130, 146, 160]


def synchronize(movie, source, cuts, frames):
    hz, x = wavfile.read(source / "score.wav", mmap=True)
    audio = read(source / "audio.json")
    must(hz == HZ and x.shape == (frames * BLOCK, 2) and audio["sha"] == digest(source / "score.wav"),
         "pcm", 0, x.shape)
    raw = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(movie),
                                   "-vn", "-f", "s16le", "-"])
    y = np.frombuffer(raw, "<i2").reshape(-1, 2)
    must(0 <= len(y) - len(x) < 1024, "padding", 0, len(y))
    levels = {}
    for key, i in cuts.items():
        a, b = (i - 6) * BLOCK, (i + 6) * BLOCK
        levels[key] = tone_check(x[a:b], y[a:b], i)
    i = cuts["grip"]
    a, b = (i - 6) * BLOCK, (i + 6) * BLOCK
    try:
        tone_check(x[a:b], y[a + BLOCK:b + BLOCK], i)
    except Reject as ex:
        if ex.args[0][0] != "listen":
            raise
        return dict(aligned=levels, delayed_frame=i, shifted=round(ex.args[0][2], 6), score=audio["sha"])
    raise ValueError("undetected audio delay")


def observe(rows, head, content):
    def at(t):
        return rows[head + int(round(t * FPS))]
    def seen(t, *words):
        r = at(t)
        line = " ".join(v for label, v, size, alpha, rect in r["text"] if alpha >= .65)
        must(all(q in line for q in words), "caption", t, (words, line))
        return r["findings"]
    compare = {}
    for field, start, end, v, u in PAIRS:
        a, b = at(start), at(end)
        values = [a["findings"][field], b["findings"][field]]
        i = head + round(start * FPS)
        j = head + round(end * FPS)
        gap = max(float(np.abs(np.subtract(r["projection"], a["projection"])).max()) for r in rows[i:j+1])
        must(gap < 1e-6, "view", i, (field, gap))
        must(abs(values[0]-v) < .01 and abs(values[1]-u) < .01, "version", i, (field, values))
        compare[field] = dict(frames=[i, j], states=values, projection_error=gap)
    half = seen(9., "0.86 mm", "锁钩仍会挂住")
    early = seen(12.333, "1.72 mm", "12.0 mm")
    must(half["pack"] == 0 and half["pressed"] == .86 and abs(early["pack"]-content["release_after"]) < .001,
         "latch", 9, half)
    for i, row in enumerate(rows):
        r = row["findings"]
        if "segment" not in r:
            continue
        if .001 < r["pack"] < content["release_after"]-.001:
            must(r["pressed"] >= 1.719, "locked", i, r)
        if 96.5 < r["segment"] < 101.9 and "keeper" in r:
            must(r["keeper"] == r["gauge"]-52 == 0, "stowed", i, r)
        if "bezel_alpha" in r and any("已移出" in q and alpha > .37 for _, q, _, alpha, rect in row["text"]):
            must(r["bezel_alpha"] < .01, "bezel", i, r["bezel_alpha"])
    seen(20., "九触点电源座")
    seen(22.5, "新增独立小板", "候选")
    seen(40., f"{content['flex_count']} 路", "功能待测")
    v = content["interference"]
    seen(51.75, f"{content['board_mm']:.3f} mm", f"{v['CrossBoard']['solid_mm3']:.2f} mm³")
    seen(58., "16 个位置")
    seen(70.75, f"{content['initial']:+.2f} → {content['revised']:+.2f} mm",
         f"{content['tested']:,} 组试算中，{content['feasible']} 组满足假设公差")
    old = seen(79., f"{v['CrossHand']['solid_mm3']:.2f} mm³", "未计软组织压缩")
    new = seen(85., f"{content['index_end']:.2f} mm", f"{content['finger_mm']:.3f} mm", "12 → 22 mm")
    must(old["gauge"] == new["gauge"] == 0 and [old["hand_width"], new["hand_width"]] == content["grip"]
         and old["grip_alpha"] == [1., 0.] and new["grip_alpha"] == [0., 1.], "grip", 79, old)
    seen(95., "已移出", "断电", "针序")
    seen(115.75, "四角固定")
    seen(118., "双耳交错", "孔距待测", f"{content['measurements']:.2f} px")
    seen(128., f"{content['old_jf']} 位", "旧模型")
    seen(136., "2 排 × 20 位", "间距和针序仍待实测")
    failed = seen(144.75, "与主控板冲突")
    passed = seen(150.8, f"{content['pressed']:.3f} mm", "实际焊盘待核")
    must(failed["board_access"] > 13 and passed["board_access"] == 0, "press", 150.8, passed)
    seen(161., f"{content['ray_count']} 条光线", "估算",
         *(f"{100*f:.1f}%" for f in content["ray_fraction"].values()))
    return dict(pairs=compare, grips=[q["grip_alpha"] for q in (old, new)])

def verify_trace(m):
    info = m["content"]
    stack = read(MECH / "stack.json")
    sections = read(SECTION)
    access = read(MECH / "assembly/access.json")
    interfaces = read(MECH / "checks/interfaces.json")
    camera = interfaces["camera"]
    service = interfaces["service"]
    must(m["code"] == "A12" and m["name"] == FILM and m["dimensions"] == [WIDTH, HEIGHT]
         and m["fps"] == FPS and m["picture"]["decoded"] == m["seconds"] * FPS == sum(m["motion"]["stages"].values()),
         "identity", 0, m["code"])
    must(info["assembly"] == stack["check"]["sha"] == sections["native"] == digest(MECH / "BeniStudy.FCStd")
         and info["roll"] == stack["master"] and info["current"] == sections["paths"] == digest(MECH / "assembly/access.json"),
         "solid", 0, "assembly")
    must(info["measured"] is stack["measured"] is False and info["released"] is stack["release"] is access["release"] is False
         and info["pinout"] is access["placement"]["service_electrical_map"] is None, "unmeasured", 0, "map")
    must(info["grip"] == sections["grip_mm"] and info["interference"] == sections["witnesses"]
         and info["board_mm"] == access["paths"]["checks"]["card_to_card"]["min_gap_mm"]
         and info["pressed"] == access["paths"]["checks"]["seat_before_cpu"]["min_gap_mm"]
         and info["finger_mm"] == access["paths"]["checks"]["P95_neck"]["min_gap_mm"]
         and info["index_end"] == sections["samples"][0][1] and info["release_after"] == access["placement"]["release_after_mm"]
         and info["insertion"] == access["placement"]["fingertip_from_socket_mm"], "tooling", 0, "B-rep")
    must(info["revision"] == 815 and info["old_jf"] == len(camera["old_jf"]["ISP"]["pins"]) == 27
         and info["matrix"] == [2, 20] and len(sections["contacts"]) == 40
         and info["measurements"] == camera["worst_centre_fit_px"] and info["flex_count"] == len(sections["pads"]) == 18
         and info["tested"] == service["samples"] and info["feasible"] == service["feasible"]
         and info["initial"] == service["first"]["worst_mm"] and info["revised"] == service["best"]["worst_mm"],
         "interface", 0, info["matrix"])
    closure = m["continuity"]
    seen = closure["pairs"]
    must(set(seen) == {v[0] for v in PAIRS} and closure["grips"] == [[1., 0.], [0., 1.]], "compare", 0, list(seen))
    for field, a, b, x, y in PAIRS:
        pair = seen[field]
        must(pair["frames"] == [m["intro"] + round(t * FPS) for t in (a, b)] and 0 <= pair["projection_error"] < 1e-6
             and np.allclose(pair["states"], [x, y], atol=.01), "view", a, field)
    sync = m["sync"]
    expected = set(m["motion"]["stages"]) - {"cover"}
    must(set(sync["aligned"]) == expected and .94 < min(sync["aligned"].values()) <= 1.
         and sync["shifted"] <= .94, "sync", 0, "chapter audio")


def inject(m):
    tests = {"unmeasured": ("content", "pinout", [1, 2]), "solid": ("content", "assembly", m["content"]["roll"]),
             "interface": ("content", "matrix", [1, 27]), "view": ("continuity", "pairs", "card", "projection_error", .1),
             "tooling": ("content", "finger_mm", m["content"]["index_end"]), "sync": ("sync", "aligned", "grip", .65),
             "compare": ("continuity", "grips", 0, [0., 1.])}
    for label, change in tests.items():
        bad = deepcopy(m)
        node = bad
        for key in change[:-2]:
            node = node[key]
        node[change[-2]] = change[-1]
        ensure(bad != m, "empty test " + label)
        try:
            verify_trace(bad)
        except Reject as ex:
            if ex.args[0][0] != label:
                raise
        else:
            raise ValueError("missed " + label)
    return sorted(tests)


def verify_revision(doc, deep):
    m = read(SOURCE / "A12.json")
    movie = PUBLISHED / FILM
    must(digest(movie) == m["sha256"] and movie.stat().st_size == m["bytes"], "file", 0, movie.name)
    verify_trace(m)
    must(inject(m) == m["counterexamples"], "test", 0, "replay")
    url = "../deliveries/modules/" + FILM
    ensure(len(doc.select(f'#film a[href="{url}"]')) == len(doc.select('#film a[href="assets/engineering/A12.json"]')) == 1,
           "review links")
    page = BeautifulSoup((ROOT / "docs/RESEARCH-030-beni-evidence.html").read_text("utf8"), "html.parser")
    ensure(page.select_one("#assembly #revisionFilm")["src"] == url and
           [float(r["data-seek"]) for r in page.select("#reel12 button[data-seek]")] == CUES, "chapter controls")
    if deep:
        coded(movie, m["picture"]["decoded"])
    print("A12", m["picture"]["decoded"], "frames", len(PAIRS), "pairs", "min audio",
          min(m["sync"]["aligned"].values()), "negative", m["counterexamples"])
    return FILM


def build(d):
    st, _ = take(d)
    edition = d / "final"
    movie = edition / FILM
    m = read(edition / "review.json")
    ensure(m["sha256"] == digest(movie) and m["input"] == st["take"] and st["replay"] == m["content"], "take")
    for path, sha in st["inputs"].items():
        ensure(digest(ROOT / path) == sha, path)
    rows = []
    for a, b in st["chunks"]:
        source = d / f"{a:06}.json"
        ensure(digest(source) == read(source.with_suffix(".done"))["hashes"][".json"], source.name)
        rows.extend(read(source))
    ensure(checks(rows, st) == m["motion"], "camera replay")
    m["continuity"] = observe(rows, st["head"], m["content"])
    starts = [(r["key"], i) for i, r in enumerate(rows) if i > 0 and r["key"] != rows[i-1]["key"]]
    ensure([k for k, i in starts] == st["phases"] + ["closing"], "repeated scenes")
    m["sync"] = synchronize(movie, edition, dict(starts), st["frames"])
    m["checks"]["review_revision.py"] = digest(Path(__file__))
    m["inputs"] = st["inputs"]
    verify_trace(m)
    m["counterexamples"] = inject(m)
    dump(edition / "A12.json", m)
    print(m["continuity"], m["sync"], m["counterexamples"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("take")
    build(DIR / cli.parse_args().take)
