import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import stat
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[1]
FRAMES = ROOT / "deliveries/video1_frames"
LOCAL = FRAMES / "engineering"
MAP = FRAMES / ".engineering-root.json"
PROBES = ("drive09/blender_motion.json", "pack09/fit_inside.json", "assembly02/publication.json")


def require(value, error):
    if not value:
        raise ValueError(error)


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def clean(name):
    p = PureWindowsPath(name)
    require(bool(p.parts) and not p.anchor and ".." not in p.parts and
            all(":" not in q and q == q.rstrip(". ") for q in p.parts), "relative identifier")
    return Path(*p.parts)


def check_base(base, bindings):
    require(base.is_absolute() and base.name == "engineering" and base != LOCAL and
            not str(base).startswith(("//", "\\\\")), "archive location")
    require(base.is_dir(), "archive offline")
    require(base == base.resolve(strict=True) and not base.is_relative_to(FRAMES)
            and not FRAMES.is_relative_to(base), "archive boundary")
    require(set(bindings) == set(PROBES), "incomplete archive identity")
    for name in PROBES:
        target = base / name
        require(target.is_file() and target == target.resolve(strict=True) and
                sha(target) == bindings[name], "wrong archive identity")
    return base


@lru_cache(maxsize=1)
def archive():
    if not os.path.lexists(MAP):
        return LOCAL
    require(MAP.is_file() and MAP.resolve(strict=True) == MAP, "invalid map")
    state = json.loads(MAP.read_bytes())
    require(state["schema"] == 1, "unsupported map")
    return check_base(Path(state["root"]), state["anchors"])


def stored(path):
    path = Path(path)
    if path.is_relative_to(ROOT):
        return clean(path.relative_to(ROOT)).as_posix()
    rel = clean(path.relative_to(archive()))
    return (LOCAL.relative_to(ROOT) / rel).as_posix()


def source(name):
    rel = clean(name)
    prefix = LOCAL.relative_to(ROOT)
    if rel.is_relative_to(prefix):
        return archive() / rel.relative_to(prefix)
    return ROOT / rel


def input_path(path):
    path = Path(path)
    if path.is_relative_to(LOCAL) and path != LOCAL:
        rel = clean(path.relative_to(LOCAL))
        if not os.path.lexists(LOCAL / rel.parts[0]):
            return archive() / rel
    return path


def frame(name):
    return source(FRAMES.relative_to(ROOT) / clean(name))


def frame_id(path):
    return Path(stored(path)).relative_to(FRAMES.relative_to(ROOT)).as_posix()


def frame_files():
    def fail(error):
        raise error
    top = archive()
    for base in ([FRAMES] if top == LOCAL else [FRAMES, top]):
        for d, children, leaves in os.walk(base, followlinks=False, onerror=fail):
            folder = Path(d)
            if folder == FRAMES and top != LOCAL:
                children[:] = [n for n in children if n != LOCAL.name]
            children.sort()
            for name in children:
                p = folder / name
                require(not p.is_symlink() and not getattr(p.lstat(), "st_file_attributes", 0) & 1024, "linked directory")
            for name in sorted(leaves):
                p = folder / name
                if p == MAP:
                    continue
                info = p.lstat()
                require(stat.S_ISREG(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 1024, "linked file")
                yield p, frame_id(p), info


def read_receipt(base, proof):
    require(not os.path.lexists(LOCAL), "original directory still present")
    before, guard, done = [json.loads((proof / name).read_bytes()) for name in
                           ("transfer-start.json", "verified-move-guard.json", "transfer-done.json")]
    journal = proof / "move-journal.jsonl"
    require(sha(journal) == guard["log_hash"] and guard["to_volume"] == base.drive and
            guard["from_volume"] == LOCAL.drive, "journal or volume")
    items = [json.loads(ln) for ln in journal.read_bytes().splitlines()]
    require(len(items) == len(before["files"]) == done["paths"] == guard["files"], "moved count")
    receipt = {name: (size, ts, digest) for name, size, ts, digest in items}
    require(set(receipt) == set(before["files"]), "moved names")
    require(sum(row[0] for row in receipt.values()) == guard["total"] == done["bytes"], "moved size")
    refs = {n: receipt[n][-1] for n in PROBES}
    check_base(base, refs)
    found = {}
    dirs = set()
    groups = defaultdict(list)
    old = defaultdict(list)
    def fail(error):
        raise error
    for folder, children, leaves in os.walk(base, followlinks=False, onerror=fail):
        for name in children + leaves:
            p = Path(folder) / name
            rel = p.relative_to(base).as_posix()
            st = p.lstat()
            require(not getattr(st, "st_file_attributes", 0) & 1024, "reparse point")
            if stat.S_ISDIR(st.st_mode):
                dirs.add(rel)
                continue
            require(stat.S_ISREG(st.st_mode) and st.st_ino > 0 and rel in receipt, "wrong file")
            size, ts, ino, links = before["files"][rel]
            require(receipt[rel][:2] == (size, ts) == (st.st_size, st.st_mtime_ns)
                    and links == st.st_nlink, "moved metadata")
            groups[st.st_ino].append(rel)
            old[ino].append(rel)
            found[rel] = st.st_size
    require(set(receipt) == set(found) and set(before["dirs"]) == dirs and len(dirs) == done["dirs"], "moved coverage")
    canonical = lambda g: {tuple(sorted(keys)) for keys in g.values()}
    require(canonical(old) == canonical(groups) and len(groups) == done["distinct"]
            and len(found) - len(groups) == guard["links"], "changed link groups")
    same = defaultdict(list)
    for name in sorted(receipt):
        same[Path(name).name].append(name)
    pair = next(names for names in same.values() if len({receipt[n][2] for n in names}) > 1)
    versions = [pair[0], next(n for n in pair if receipt[n][2] != receipt[pair[0]][2])]
    links = next(x for x in groups.values() if len(x) > 1)
    check = list(dict.fromkeys([items[0][0], items[-1][0], *PROBES, *links, *versions,
                                "drive09/transmission.blend", "flex01/knee_section.blend", "pack09/assembly.FCStd"]))
    for item in check:
        require(sha(base / item) == receipt[item][2], "readback digest")
    print("readback", check)
    print("paths", len(found), "directories", len(dirs), "bytes", sum(found.values()),
          "objects", len(groups), "links", dict(Counter(len(v) for v in groups.values())))
    return dict(schema=1, root=str(base), anchors=refs, journal=guard["log_hash"])


def register(base, proof):
    data = read_receipt(base, proof)
    if not os.path.lexists(MAP):
        with MAP.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
    archive.cache_clear()
    require(json.loads(MAP.read_bytes()) == data and archive() == base, "another archive registered")


def selftest():
    root = archive()
    for name in PROBES:
        path = root / name
        raw = (LOCAL.relative_to(ROOT) / name).as_posix()
        require(source(raw) == path == source(raw.replace("/", "\\")) and stored(path) == raw, "stable id")
        if not (LOCAL / Path(name).parts[0]).exists():
            require(input_path(LOCAL / name) == path, "baseline source")
        require(frame(frame_id(path)) == path, "frame path")
    require(source("deliveries/modules/08-assembly.mp4") == ROOT / "deliveries/modules/08-assembly.mp4" and
            frame("presentation/motion.npz") == FRAMES / "presentation/motion.npz" and
            frame("engineering2/assembly.json") == FRAMES / "engineering2/assembly.json", "unrelated paths")
    def reject(tag, fn):
        try:
            fn()
        except ValueError as e:
            require(str(e) == tag, "wrong rejection")
            return
        raise AssertionError(tag)
    for invalid in ("../same.png", "engineering/../same.png", "/abs.png", "x:rel/file.png",
                    "a/../file", "engineering/a:alt", ".. /same.png"):
        reject("relative identifier", lambda: frame(invalid))
    reject("archive offline", lambda: check_base(ROOT / ".absent-volume/engineering", {}))
    if root != LOCAL:
        anchors = json.loads(MAP.read_bytes())["anchors"]
        reject("wrong archive identity", lambda: check_base(root, {**anchors, PROBES[1]: "0" * 64}))
        reject("incomplete archive identity", lambda: check_base(root, {PROBES[0]: anchors[PROBES[0]]}))
    print("source", root, "original", LOCAL.is_dir(), "registered", MAP.is_file())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--register", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if args.register:
        require(args.receipt is not None, "verified receipt required")
        register(args.register, args.receipt)
    if args.selftest:
        selftest()
    if not args.register and not args.selftest:
        print(archive())
