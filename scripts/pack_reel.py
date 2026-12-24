import sys
from pathlib import Path
import cv2
import numpy as np
from scipy.io import wavfile
import opening_sequence as op
import battery_open as pack
import pack_cut as cut
from chapter_reel import sequence, dependencies, BASE
from film_brand import brand, lockup
from continuity_media import ROOT, OUT, get, sha, read, raw, reveal, author, FS

NAME = "03-battery"


def capture():
    prior = OUT / "packFinal02"
    doc = get(prior / "verification.json")
    source = BASE / (NAME + ".mp4")
    if doc["sha"] != sha(source) or doc["wav"] != sha(prior/"print.wav"):
        raise ValueError("battery edition")
    inputs = [ROOT/key for key in doc["sources"]]
    for path, h in zip(inputs, doc["sources"].values()):
        if sha(path) != h:
            raise ValueError(("source",path))
    tags = "packShiftA01", "packShiftB01"
    op.signatures(tags)
    pack.projection()
    main = read("packA03","battery")
    whole = read("packB02","batteryfull")
    for tag,kind,into in zip(tags,("battery","batteryfull"),(main,whole)):
        latest = read(tag,kind)
        if set(latest) != set(range(op.trim.PACK[-1])):
            raise ValueError("opening shift")
        into.update(latest)
    cuts = [pack.BASE / "selected" / f"{i:04}.png" for i in range(cut.N)]
    inputs.extend((Path(__file__),source,prior/"print.wav",prior/"verification.json",*cuts))
    rate, signal = wavfile.read(prior/"print.wav")
    if rate != FS or signal.dtype != np.int16 or cut.N+pack.PACK != doc["frames"]:
        raise ValueError("audio edit")
    lockup(NAME)
    def develop(i):
        if i < pack.PACK:
            p = op.trim.battery(i,True)
            pic = raw(main[i])
            if p["opacity"]:
                for side,layer in ((True,main),(False,whole)):
                    data = layer[i][1]
                    shot = op.trim.battery(i,side)["view"]
                    if data["view"] != op.json.loads(op.json.dumps(shot)):
                        raise ValueError(("view",i,side))
                pic = reveal(pic,raw(whole[i]),p["opacity"])
            plate = pack.textplate(i if i>=58 else 0)
        else:
            k = i-pack.PACK
            pic = cv2.imread(str(cuts[k]))
            state = cut.moment(k/cut.FPS)
            plate = cut.lettering(state)
            if 2.03 <= state.t <= 2.24:
                if state.stroke != cut.LATCH_TRAVEL or state.withdraw != 0.:
                    raise ValueError("latch order")
                if not np.allclose([state.frames[x][1,3] for x in ("tab_Left","tab_Right")],[-state.stroke,state.stroke]):
                    raise ValueError("latch travel")
        plate.paste((0,0,0,0),(0,0,plate.width,129*cut.AA))
        return brand(op.frame(pic,i,draw=lambda f,d:plate),NAME)
    return develop,signal.astype("f4")/32767,doc,inputs


def render(job):
    develop,wave,doc,inputs = capture()
    info = author(job, NAME, sequence(develop,doc["frames"]), wave,doc["frames"],dependencies(inputs))
    if info["wav"] != doc["wav"] or info["delta"][pack.PACK] > 3.:
        raise ValueError("pack splice")


if __name__ == "__main__":
    cv2.setNumThreads(1)
    render(sys.argv[1])
