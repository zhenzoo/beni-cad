from dataclasses import replace
from functools import lru_cache
from pathlib import Path
import math
from film_edition import DATA,SHOTS,BRIDGES,RATE,ROOT,get
from camera_relay import route,reveal
from shot_design import View,ease,mix

SIZE = dict(BRIDGES.values())
EDGES = {label:(prev,list(SHOTS)[list(SHOTS).index(prev)+1]) for prev,(label,n) in BRIDGES.items()}
OFFSET = (-740.,-638.,0.)
FADE = {
    "widen": ("road",(3,17,"human")),
    "orbit": ("human",(8,24,"studio")),
    "approach": ("studio",(28,43,"front")),
    "torso": ("sensor",(10,24,"optic"),(28,43,"chest")),
    "field": ("stereo",(6,21,"chest"),(32,46,"human")),
    "listen": ("human",(6,22,"port")),
    "board": ("shell",(18,34,"outside"),(51,67,"circuit"),(68,81,"isp")),
    "bench": ("road",(2,16,"layout")),
}
PEOPLE = {
    "widen":lambda j:4.285+(j-SIZE["widen"])/RATE,
    "orbit":lambda j:4.755+(j+1)/RATE,
    "field":lambda j:(80+j-SIZE["field"])/RATE,
    "listen":lambda j:(122+j)/RATE,
}
SET = {"human":"runner","road":"street","layout":"table"}


def V(a,e,x,y,z,h,l,u=1180.,v=540.):
    return View(a,e,(x,y,z),h,u,v,l)


def shift(v,vector):
    return replace(v,target=tuple(c+d for c,d in zip(v.target,vector)))


@lru_cache(None)
def track(job):
    return get(DATA/job/"shots.json")["frames"]


@lru_cache(None)
def street():
    return get(DATA/"road.json")["shots"]


@lru_cache(None)
def original(name,j):
    if SHOTS[name].unit=="road":
        return street()[name]["sequence"][j]
    src = get(DATA/"cut02"/(name+".json"))["jobs"]
    key = f"{name}_{j:04d}"
    for job in reversed(src):
        if key in track(job):
            return track(job)[key]["readback"]
    raise KeyError((name,j))


def focus(name,j):
    return View(**original(name,j)["view"])


@lru_cache(None)
def path(group):
    a,b = EDGES[group]
    first = focus(a,SHOTS[a].frames-1)
    last = focus(b,0)
    if group=="widen":
        first = shift(first,(-street()["stand"]["sequence"][-1]["wheel"][0],0.,0.))
        keys = [(15,V(-14,9,13,0,111,341,65,1170,535)),
                (34,V(53,6,4,0,230,772,54,1230,652)),
                (49,V(91,2.8,0,0,685,1710,44,1335,540))]
    elif group=="orbit":
        keys = [(12,V(50,9,7,0,131,397,47,1232,534)),
                (35,V(-36,14,15,0,118,352,56,1050,519)),
                (58,V(-122,10,16,0,145,385,54,809,487))]
    elif group=="approach":
        keys = [(13,V(-131,9,14,0,141,368,55,862,512)),
                (32,V(-76,14,18,0,137,281,64,1113,543)),
                (47,V(-36,11,41,-4,169,154,76,1191,549))]
    elif group=="torso":
        keys = [(14,V(-3,2,55,0,176.65,22,94,1220)),
                (29,V(-9,4,63,0,176.65,51,96,1193)),
                (45,V(-21,9,48,0,168,134,93,1170)),
                (60,V(-26,9,25,0,125,258,88,1154,536)),
                (69,V(-24,9,25,0,119,253,87,1156,539)),
                (85,V(-13,7,66,0,93,100,86,1207,542))]
    elif group=="field":
        keys = [(14,V(32,-12,60,0,86,113,93,1188,558)),
                (31,V(34,6,26,0,109,236,74,1180)),
                (45,V(61,8,12,0,111,320,60,1173,548)),
                (63,V(119,4,0,0,127,449,37,1346,632)),
                (78,V(144,1.8,0,0,125,505,31,1432,679))]
    elif group=="listen":
        last = replace(last,az=last.az+360.)
        keys = [(7,V(79,8,1,0,121,348,44,1236,551)),
                (19,V(75,15,8,0,161,215,58,1221,564))]
    elif group=="board":
        first = focus("pdm",0)
        keys = [(13,V(-94,68,34,27,204,25,105,1182)),
                (31,V(-99,58,18,10,193,104,92,1187)),
                (45,V(-111,38,12,0,177,179,90,1164,541)),
                (52,V(-117,33,12,0,177,177,91,1166,542)),
                (69,V(-127,24,17,0,176,104,98,1161,555)),
                (82,V(-126,22,31,0,177,53,111,1149,566))]
    elif group=="bench":
        first = shift(first,OFFSET)
        keys = [(15,V(-44,14,-717,-624,112,380,69,1133,536)),
                (35,V(-67,32,-379,-415,72,598,71,969,544)),
                (51,V(-80,48,116,-211,19,396,82,1072,528)),
                (66,V(-75,40,198,-170,4,92,95,1185,516)),
                (79,V(-73,26,191,-181,2,22,94,1216,529))]
    else:
        raise KeyError(group)
    return [(-1,first),*keys,(SIZE[group],last)]


def angle(group,j):
    if group=="widen":
        return original("scale",0)["head"]
    if group=="orbit":
        return mix(original("scale",41)["head"],original("follow",0)["angle"],ease(j,9,59))
    if group=="approach":
        return original("follow",47)["angle"]
    if group=="field":
        t = PEOPLE[group](j)
        return ease(j,27,68)*math.atan2(-.926+.049*t,13.25064-2.74*t)
    if group=="listen":
        start = original("step",41)["head"]
        end = original("ears",0)["yaw"]
        return end+(start-end)*math.exp(-1.09*(j+1))
    return 0.


def stage_rows():
    rows = {}
    for group,n in SIZE.items():
        for j in range(n):
            view = route(j,path(group))
            modes,a = reveal(FADE[group],j)
            for i,mode in enumerate(modes):
                g = group+("B" if i else "A")
                row = dict(group=g,local=j,view=view.__dict__,mode=mode,alpha=a,
                           head=angle(group,j),moment=PEOPLE[group](j) if mode=="human" else None)
                rows[g,j] = row
    for j in [*range(8),*range(40,48)]:
        g = "monitor"
        rows[g,j] = dict(group=g,local=j,view=focus("follow",j).__dict__,mode="studio",
                         alpha=ease(j,-1,8)*(1.-ease(j,39,48)),head=original("follow",j)["angle"],moment=None)
    return rows


def select(kind,sample):
    rows = stage_rows()
    selected = []
    for (g,j),r in rows.items():
        if SET.get(r["mode"],"macro")!=kind:
            continue
        if not sample or j in sample.get(g,()):
            selected.append(r)
    if not selected:
        raise ValueError((kind,sample))
    return selected


def sources():
    files = [Path(__file__),ROOT/"cad/camera_relay.py",ROOT/"cad/film_edition.py",ROOT/"blender/shot_design.py",DATA/"road.json"]
    for name in {k for ends in EDGES.values() for k in ends}:
        if SHOTS[name].unit=="road":
            continue
        cut = DATA/"cut02"/(name+".json")
        files.append(cut)
        files.extend(DATA/k/"shots.json" for k in get(cut)["jobs"])
    return sorted(set(files))
