from dataclasses import dataclass
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"cad"),str(ROOT/"blender")]
from feature_timeline import SHOTS, RATE, FRAMES, DATA, get, sha

NAME = "beni_video1_teardown"
BRIDGES = {
    "stand": ("widen",64),
    "scale": ("orbit",74),
    "follow": ("approach",62),
    "silicon": ("torso",94),
    "depth": ("field",87),
    "step": ("listen",33),
    "pdm": ("board",92),
    "recover": ("bench",90),
}
PAUSE = {
    "window":{23:12}, "glass":{18:12,51:15}, "silicon":{29:18},
    "depth":{13:18,29:14}, "pdm":{41:12},
    "isp":{28:16}, "x5":{30:16}, "keep":{22:12}, "yaw":{16:14},
    "pack":{43:16}, "supply":{37:16}, "socket":{21:12},
    "switch":{33:14}, "belt":{29:12}, "gear":{29:12}, "spring":{11:12},
    "hub":{13:14,40:16}, "attach":{30:12}, "pinch":{28:12}, "swap":{53:11},
    "screws":{58:12}, "inventory":{56:15},
}


@dataclass(frozen=True)
class Frame:
    scene: str
    j: int
    hold: int = 0

    @property
    def old(self):
        return SHOTS[self.scene].start+self.j if self.scene in SHOTS else None


def splice():
    film, mapping, marks = [], [], {}
    for name,shot in SHOTS.items():
        marks[name] = len(film)
        for j in range(shot.frames):
            mapping.append(len(film))
            n = PAUSE.get(name,{}).get(j,0)
            film.extend(Frame(name,j,t) for t in range(n+1))
        if name=="pdm":
            marks["exit"] = len(film)
            film.extend(Frame("exit",j) for j in range(shot.frames-2,-1,-1))
        if name in BRIDGES:
            label,n = BRIDGES[name]
            marks[label] = len(film)
            film.extend(Frame(label,j) for j in range(n))
    if len(mapping)!=FRAMES or [row.old for row in film if row.old is not None and not row.hold]!=list(range(FRAMES)):
        raise ValueError("source coverage")
    if len(film)!=FRAMES+sum(n for _,n in BRIDGES.values())+SHOTS["pdm"].frames-1+sum(sum(d.values()) for d in PAUSE.values()):
        raise ValueError("timing")
    return film,mapping,marks


FILM, MAP, MARK = splice()
LENGTH = len(FILM)
START_FIELD = MARK["step"]-80


def stamp(name,j=0):
    src = SHOTS[name]
    if not 0<=j<=src.frames:
        raise IndexError((name,j))
    if j==src.frames:
        return MAP[src.end-1]+1+PAUSE.get(name,{}).get(j-1,0)
    lo = int(j)
    return MAP[src.start+lo]+(j-lo)


def timecode(n):
    return f"{n//(60*RATE):02d}:{n//RATE%60:02d}"


def chapters(names):
    return [[timecode(MARK[k])+"　"+title, MARK[k]] for k,title in names]


def events():
    return dict(length=LENGTH,rate=RATE,source_frames=FRAMES,marks=MARK,source_map=MAP,
                original={k:[v.start,v.end] for k,v in SHOTS.items()},pauses=PAUSE,bridges=BRIDGES,
                source=sha(Path(__file__)),timeline=sha(ROOT/"cad/feature_timeline.py"))


if __name__=="__main__":
    print(LENGTH,LENGTH/RATE,MARK)
