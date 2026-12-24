import sys
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic
import cv2
import numpy as np
from scipy.io import wavfile
import continuity_media as media
import drive_sequence as drive
from film_brand import Labels, MARK, brand, lockup

REELS = {
    "01-transmission": ("driveFinal01", "drive", ("driveOpen01", "driveCore01")),
    "08-assembly": ("asFinal01", "body", ("assemAll01", "asService01")),
    "02-leg": ("legFinal01", "leg", ("legAll01",)),
    "02-flex": ("bendFinal01", "bend", ("bendAll01",)),
}
BASE = media.AS_BUILT / "rev12/baseline"


def sequence(fn, n, threads=3):
    with ThreadPoolExecutor(threads) as pool:
        waiting = deque()
        for i in range(n):
            waiting.append(pool.submit(fn, i))
            if len(waiting) >= threads+2:
                yield waiting.popleft().result()
        while waiting:
            yield waiting.popleft().result()


def original(name):
    job, k, tags = REELS[name]
    path = media.OUT / job
    record = media.get(path / "verification.json")
    if media.sha(BASE / (name + ".mp4")) != record["sha"] or media.sha(path / "print.wav") != record["wav"]:
        raise ValueError(("previous edition", job))
    files = [media.ROOT / key for key in record["sources"]]
    for file, expected in zip(files, record["sources"].values()):
        if file.name != "assembly_sequence.py" and media.checksum(file) != expected:
            raise ValueError(("source", file.name))
    rate, wave = wavfile.read(path / "print.wav")
    if rate != media.FS or wave.dtype != np.int16:
        raise ValueError("sound")
    print("reopen", name, record["frames"], flush=True)
    if k == "body":
        import assembly_sequence as assemble
        main, other = assemble.selected(tags)
        def card(pic, state, i):
            return assemble.plate(pic, state, i, Labels)
    else:
        main, other = drive.open_layers(tags, k + "A", k + "B", record["frames"])
        if k == "drive":
            caption = drive.captions
            first, second = drive.open_layers(["driveShift01"], "driveA", "driveB", record["frames"], True)
            if first.keys() != set(range(35)) or second.keys() != first.keys():
                raise ValueError("opening geometry")
            main.update(first)
            other.update(second)
        elif k == "bend":
            from bend_sequence import titles as caption
        elif k == "leg":
            from leg_sequence import titles as caption
        else:
            raise ValueError(k)
        def card(pic, state, i):
            img = drive.finish(pic, .81)
            drive.flag(img, 636, .886)
            return caption(Labels(i, img), state)[0]
    print("registered", name, len(main), len(other), flush=True)
    lockup(name)
    def develop(i):
        raw, row = drive.expose(main, other, i)
        return brand(card(raw, row, i), name)
    return develop, len(main), wave.astype("f4")/32767, files + [path / "print.wav", path / "verification.json"]


def dependencies(paths):
    return list(dict.fromkeys([*paths, MARK, Path(__file__), Path(__file__).with_name("film_brand.py")]))


def render(name, job):
    start = monotonic()
    fn, n, wave, src = original(name)
    before = media.get(media.OUT / REELS[name][0] / "verification.json")
    result = media.author(job, name, sequence(fn, n), wave, n, dependencies(src), bt=True)
    if result["wav"] != before["wav"]:
        raise ValueError("sound replay changed")
    print("done", name, round(monotonic()-start, 1), flush=True)


if __name__ == "__main__":
    cv2.setNumThreads(1)
    render(*sys.argv[1:])
