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
from review import Reject, must, checks, stream
from review_program import tone_check
from inspect_sections import coded

FILM = "A13-from-model-to-circuit.mp4"
CUES = [0, 15, 25, 33, 41, 50, 57, 67, 79, 89, 99, 115, 122]
TOPICS = ["从模型到电路", "实拍改掉了旧假设", "先画原理图", "第 14 路怎样接通", "两边一起画错",
          "沿主控板找到前脸灯", "灯板信号慢在哪里", "电池后还有一块板", "先做断电测绘板",
          "独立试板测 5 V 输入", "载板怎样分配 3 A", "回流脚仍然超限", "导出，再装回去检查"]
PAIRS = [
    ("matrix", 12., 15., 0., 1.),
    ("open", 30.75, 32.875, 1., 0.),
    ("swapped", 39., 41., 1., 0.),
    ("taper", 101.5, 105.5, 0., 1.)
]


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
    i = cuts["swap"]
    a, b = (i - 6) * BLOCK, (i + 6) * BLOCK
    try:
        tone_check(x[a:b], y[a + BLOCK:b + BLOCK], i)
    except Reject as ex:
        if ex.args[0][0] != "listen":
            raise
        return dict(aligned=levels, delayed_frame=i, shifted=round(ex.args[0][2], 6), score=audio["sha"])
    raise ValueError("undetected audio delay")


def regions(movie, head):
    focus = {head + round(t * FPS) for _, a, b, _, _ in PAIRS for t in (a, b)}
    select = "+".join(f"eq(n\\,{i})" for i in sorted(focus))
    with stream(movie, "select=" + select + ",crop=960:900:840:80,format=rgb24") as p:
        data = p.communicate()[0]
    ensure(p.returncode == 0 and len(data) == len(focus) * 900 * 960 * 3, "missing crop")
    pixels = np.frombuffer(data, np.uint8).reshape(len(focus), 900, 960, 3)
    values = {}
    for (key, *_), a, b in zip(PAIRS, pixels[::2], pixels[1::2], strict=True):
        diff = np.max(np.abs(a.astype(int) - b), axis=-1)
        values[key] = int(np.count_nonzero(diff > 35))
    return values


def observe(rows, head, content):
    def at(t):
        return rows[head + round(t * FPS)]

    def seen(t, *labels):
        r = at(t)
        line = " ".join(v for label, v, size, alpha, rect in r["text"] if alpha >= .65)
        must(all(q in line for q in labels), "caption", t, (labels, line))
        return r["findings"]

    for cue, title in zip(CUES, TOPICS, strict=True):
        seen(cue - head / FPS, title)
    pairs = {}
    for field, start, end, v, u in PAIRS:
        a, b = at(start), at(end)
        i, j = (head + round(t * FPS) for t in (start, end))
        states = [a["findings"][field], b["findings"][field]]
        gap = max(float(np.abs(np.subtract(r["projection"], a["projection"])).max()) for r in rows[i:j+1])
        must(gap < 1e-6, "view", i, (field, gap))
        must(np.allclose(states, [v, u], atol=.001), "state", i, (field, states))
        pairs[field] = dict(frames=[i, j], states=states, projection_error=gap)
    counts = content["bus"]["counts"]
    seen(6.5, "FreeCAD + Blender", "主控板和影像板", f"{counts['legacy']} → {counts['unique']} 条",
         f"增加 {counts['new']} 条")
    seen(12., "拆机图 28", "单排 27 针", "两排，各 20 个触点")
    seen(15., "双排候选件", "仍待测")
    seen(21.7, "JF27 工具试板", "14 14 T14", "schematic(path, case)", 'pcb(path, case, source["lands"])')
    traces = [seen(28.75, "J1.14 → J2.14", "0.16 mm", "8.00 mm", "27 路全部布通"),
              seen(30.75, "删除 T14，检出断线"), seen(32.875, "补回铜线，重新通过"),
              seen(39., "同步交换 J2 的 14、15 脚", "KiCad 内检未报错", "LibrePCB 内检未报错", "查出两处错脚"),
              seen(41., "恢复针序，逐脚吻合")]
    seen(49.5, "BND182", "JEL", "JE ", "17 脚", "待实机测绘")
    bus = content["bus"]
    seen(53.5, f"{bus['ns'][0]:.0f} ns，超过 300 ns", "1.8 V、200 pF")
    seen(57.75, "1.6 kΩ", f"降至 {bus['ns'][1]:.0f} ns", f"{bus['trials']} 组边界试算",
         f"{bus['fail'][0]} 组不合格 → {bus['fail'][1]} 组")
    bay = seen(70.75, "先取下电池", "18 芯", "每根线做什么还未知")
    probe = seen(79.25, "Map18", "14 14 M14", "第 14 个测点", "不预设 USB 针序")
    seen(83.75, "SenseC", "R3 1 kΩ", "C1 2.2 µF", "未接原机")
    a, b = content["probe"]["peak"]
    sense = seen(90., "100 µs", "1 ms", f"{a:.2f} → {b:.2f} mA")
    supply = content["power"]
    seen(97.5, "X5Bench", f"{len(supply['rail'])} 个触点", "300 mA", "独立载板")
    for t, v in zip((101.5, 105.5), supply["hot"], strict=True):
        seen(t, f"{v:.2f} mA", "1.0 Ω → 1.1 Ω", "3 A、70 ℃", "2,048 种")
    held = seen(112.5, "90 mΩ", "10 mΩ", "260 脚", "20 ℃", f"{supply['return_ma']:.2f} mA", "暂停放行")
    turns = sum(item["turns"] for item in content["boards"].values())
    seen(120.5, "Gerber", "Excellon", "IPC-2581", "STEP → FreeCAD", f"{turns} 处贴装角度")
    seen(128., "原机针序、接触电阻", "未通电，未放行生产")
    must(bay["pack"] > 50 and bay["service"] == probe["map18"] == sense["sense"] == held["limit"] == 1.,
         "subject", 112.5, held)
    return dict(pairs=pairs, signals=[[q["routed"], q["copper"], q["swapped"]] for q in traces])


def expected():
    from circuit_records import records
    from circuit_geometry import SOLIDS, verify_source
    reference, _ = records()
    verify_source(read(SOLIDS))
    prev = read(SOURCE / "A12.json")["content"]
    photo = "reference/beni-product-research/media/images/28-img14.jpg"
    reference["contacts"] = dict(old=prev["old_jf"], observed=prev["matrix"],
                                 photo=read(SOURCE / "A12.json")["inputs"][photo], assigned=False)
    return reference


def verify_trace(m, ref):
    info = m["content"]
    must(m["code"] == "A13" and m["name"] == FILM and m["dimensions"] == [WIDTH, HEIGHT]
         and m["fps"] == FPS and m["picture"]["decoded"] == m["seconds"] * FPS == sum(m["motion"]["stages"].values()),
         "identity", 0, m["code"])
    must(set(info) == set(ref), "fields", 0, list(info))
    for where, value in ref.items():
        must(value == info[where], where, 0, info[where])
    source = m["inputs"]
    must(source["reference/beni-product-research/media/images/28-img14.jpg"] == info["contacts"]["photo"],
         "source", 0, "photo")
    must(info["contacts"]["assigned"] is False and all(v is False for v in info["release"].values()),
         "hold", 0, "release")
    closure = m["continuity"]
    must(closure["signals"] == [[27, 1., 0.], [26, 0., 0.], [27, 1., 0.], [27, 1., 1.], [27, 1., 0.]],
         "copper", 0, closure["signals"])
    seen = closure["pairs"]
    must(set(seen) == set(closure["pixels"]) == {p[0] for p in PAIRS}, "pairs", 0, list(seen))
    for field, a, b, x, y in PAIRS:
        pair = seen[field]
        must(pair["frames"] == [m["intro"] + round(t * FPS) for t in (a, b)] and 0 <= pair["projection_error"] < 1e-6
             and np.allclose(pair["states"], [x, y], atol=.001), "view", a, field)
        must(100 < closure["pixels"][field] < 960 * 900, "pixels", a, field)
    sync = m["sync"]
    phases = set(m["motion"]["stages"]) - {"cover"}
    must(set(sync["aligned"]) == phases and .94 < min(sync["aligned"].values())
         and max(sync["aligned"].values()) <= 1. and sync["shifted"] <= .94, "sync", 0, "audio")


def inject(m, ref):
    tests = {"release": ("content", "release", "energize", True),
             "source": ("inputs", "reference/beni-product-research/media/images/28-img14.jpg",
                        m["inputs"]["reference/beni-product-research/media/images/27-img12.jpg"]),
             "contacts": ("content", "contacts", "observed", [1, 27]),
             "coupon": ("content", "coupon", "fault", 1, 3, "T13"),
             "probe": ("content", "probe", "channels", 27),
             "bus": ("content", "bus", "fail", 0, 0),
             "power": ("content", "power", "return_ma", m["content"]["power"]["bound"]),
             "boards": ("content", "boards", "SenseC", "turns", 0),
             "copper": ("continuity", "signals", 1, 0, 27),
             "view": ("continuity", "pairs", "swapped", "projection_error", .1),
             "sync": ("sync", "aligned", "swap", .65),
             "pixels": ("continuity", "pixels", "open", 0)}
    for label, change in tests.items():
        bad = deepcopy(m)
        node = bad
        for key in change[:-2]:
            node = node[key]
        node[change[-2]] = change[-1]
        ensure(bad != m, "empty test " + label)
        try:
            verify_trace(bad, ref)
        except Reject as ex:
            if ex.args[0][0] != label:
                raise
        else:
            raise ValueError("missed " + label)
    return sorted(tests)


def verify_circuit(doc, deep):
    m = read(SOURCE / "A13.json")
    movie = PUBLISHED / FILM
    must(digest(movie) == m["sha256"] and movie.stat().st_size == m["bytes"], "file", 0, movie.name)
    ref = expected()
    verify_trace(m, ref)
    must(inject(m, ref) == m["counterexamples"], "test", 0, "replay")
    url = "../deliveries/modules/" + FILM
    ensure(len(doc.select(f'#film a[href="{url}"]')) == len(doc.select('#film a[href="assets/engineering/A13.json"]')) == 1,
           "review links")
    page = BeautifulSoup((ROOT / "docs/RESEARCH-020-beni-eda.html").read_text("utf8"), "html.parser")
    ensure(page.select_one("#reel13 #circuitFilm")["src"] == url and
           [float(r["data-seek"]) for r in page.select("#reel13 button[data-seek]")] == CUES, "chapter controls")
    if deep:
        coded(movie, m["picture"]["decoded"])
        must(regions(movie, m["intro"]) == m["continuity"]["pixels"], "pixels", 0, "replay")
    print("A13", m["picture"]["decoded"], "frames", len(PAIRS), "pairs", "min audio",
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
    m["continuity"]["pixels"] = regions(movie, st["head"])
    starts = [(r["key"], i) for i, r in enumerate(rows) if i > 0 and r["key"] != rows[i-1]["key"]]
    ensure([k for k, i in starts] == st["phases"] + ["closing"], "repeated scenes")
    m["sync"] = synchronize(movie, edition, dict(starts), st["frames"])
    m["checks"]["review_circuit.py"] = digest(Path(__file__))
    m["inputs"] = st["inputs"]
    ref = expected()
    verify_trace(m, ref)
    m["counterexamples"] = inject(m, ref)
    dump(edition / "A13.json", m)
    print(m["continuity"], m["sync"], m["counterexamples"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("take")
    build(DIR / cli.parse_args().take)
