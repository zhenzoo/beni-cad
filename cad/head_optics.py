from dataclasses import replace
from functools import lru_cache
from math import cos, sin, radians, ceil
from head_relay import passes, STORY, View, route, get


def optical(s):
    return (s.name == "slot" and s.j < 36 or s.name == "front" and s.j >= 52 or
            s.name == "glass" or s.name == "light" and s.j <= 14 or
            s.name == "speaker" and 22 <= s.j <= 56 or s.name == "yaw" and 26 <= s.j <= 61 or
            s.name == "close" and s.j >= 10)


def box(s):
    a = radians(s.lift)
    x,y = s.view.project((55.3*cos(a),55.3*sin(a),68.75))
    r = 1080./s.view.height_mm
    if s.name=="light":
        x,y = s.view.project((48.,0.,68.75))
        q = ceil(11.6*r+22.)
    else:
        q = ceil(7.42*r+17.)
    return (round(x),round(y),q)


@lru_cache(None)
def optics():
    result = []
    for s in passes():
        if not optical(s):
            continue
        x,y,q = box(s)
        if not (q < x < 1920-q and -q+16 < y < 1080+q-16):
            continue
        sides = tuple(layer for layer in s.faces if layer in ("shell","lens","elements"))
        if sides:
            result.append(replace(s,faces=sides))
    return tuple(result)


@lru_cache(None)
def crops(macro):
    def center(s):
        x,y,q = box(s)
        return replace(s,view=replace(s.view,u=s.view.u+960-x,v=s.view.v+540-y))
    return tuple(center(s) for s in optics() if (box(s)[2]>128)==macro)


@lru_cache(None)
def turn():
    seed = [s for s in passes() if s.name=="yaw"][-1]
    end = View(**get(STORY/"rotor"/"0721.json")["view"])
    return tuple(replace(seed, name="align", j=j, view=route(j,[(0,seed.view),(8,end)])) for j in range(1,8))
