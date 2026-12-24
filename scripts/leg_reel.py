from pathlib import Path
import sys
import cv2
import numpy as np
from chapter_reel import sequence, dependencies, BASE
import leg_sequence as leg
import drive_sequence as drive
import continuity_media as media
from film_brand import Labels, brand, lockup

HOLD = {428:13, 453:13, 572:12}


def render(job):
    name = "02-leg"
    src = media.safe_job("legFinal01")
    file = src / "verification.json"
    original = media.get(file)
    paths = [media.ROOT/key for key in original["sources"]]
    for p, h in zip(paths, original["sources"].values()):
        if p != Path(leg.__file__) and media.sha(p) != h:
            raise ValueError(("stale input", p.name))
    if original["sha"] != media.sha(BASE / (name + ".mp4")):
        raise ValueError("version")
    folder = media.safe_job(job)
    folder.mkdir(exist_ok=True)
    w = leg.w
    leg.facts()
    a,b = drive.open_layers(["legAll01"], "legA", "legB", w.SAMPLES)
    paths.append(leg.validate_cable(a,b,folder))
    indices = []
    positions = {}
    for i in range(w.SAMPLES):
        row = a[i][1]
        w.seating(row["old"],row["new"])
        if i in HOLD:
            if i in (428, 453):
                if row["layer"] != "board" or not {leg.m.VIEWER, w.PAD, w.SWITCH} <= set(row["visible"]):
                    raise ValueError(("board context", i))
                for key in (leg.m.VIEWER,w.SWITCH):
                    x,y = row["pixels"][key]
                    if not (670 < x < 1870 and 100 < y < 1020):
                        raise ValueError(("board framing", key,x,y))
            elif row["layer"] != "rotor" or abs(row["rotor"] + 2*np.pi) > .03:
                raise ValueError("stop before motor settles")
        positions[i] = len(indices)
        indices.extend([i]*(1+HOLD.get(i,0)))
    if set(np.diff(indices)) != {0,1} or len(positions) != w.SAMPLES:
        raise ValueError("camera skip")
    rows = [a[i][1] for i in indices]
    report = drive.mechanics(rows)
    report["timing"] = {k:[positions[k],v] for k,v in HOLD.items()}
    report["rejected"] = drive.mutants()
    proof = folder / "mechanics.json"
    media.dump(proof,report)
    print("checked", report["frames"], report["timing"], flush=True)
    lockup(name)
    def finish(k):
        i = indices[k]
        raw,st = drive.expose(a,b,i)
        img = drive.finish(raw,.81)
        drive.flag(img,636,.886)
        return brand(leg.titles(Labels(i,img),st)[0],name)
    wave = leg.sound(rows,positions)
    paths.extend((Path(__file__),file,proof,BASE/(name+".mp4")))
    media.author(job,name,sequence(finish,len(indices)),wave,len(indices),dependencies(paths),bt=True)


if __name__ == "__main__":
    cv2.setNumThreads(1)
    render(sys.argv[1])
