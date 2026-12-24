from dataclasses import replace
from math import dist
import numpy as np
from functools import lru_cache
from camera_relay import Step, View, route, ease, reveal, monotone
import body_camera as body
from pack_profile import LATCH_TRAVEL

FRONT = (-.756, 68., -1.54, -2.64, .45)
POWER = (-.246, *FRONT[1:])
FOIL = (-.996, *FRONT[1:])
CARD = (-.18, *FRONT[1:])
UNDER = (-.12, 160., -1., -1., -2.24)


def mix(a, b, t):
    return tuple(x+(y-x)*t for x,y in zip(a,b))


def service(p):
    q = body.at(p)
    q.service = True
    q.stroke = LATCH_TRAVEL * (ease(p, 54., 60.)-ease(p, 75., 81.))
    q.out = monotone(p, [(62.,0.), (75.,51.), (83.,72.), (95.,202.), (104.,356.)])
    q.screw = ease(p, 81., 100.)
    q.dock = ease(p, 88., 105.)
    q.tray = ease(p, 94., 115.)
    q.bay = ease(p, 104., 128.)
    return q


def pose(s, layer):
    if layer == "service":
        q = service(s.lift)
    else:
        q = body.at({"foil":205, "power":135, "board":232, "under":270, "back":288}[layer])
    q.view = s.view
    return q


def attachment(r, q):
    tag = r.get("motion","base")
    latch = tag.startswith(("tab_", "return_"))
    if not getattr(q, "service", False):
        return body.placement(r,q) if body.fixture(r,q) else None
    if latch or tag in ("pack","button"):
        if q.out >= 355.999:
            return None
        m = body.move(-q.out,0.,0.)
        if latch:
            side = {"Left":1., "Right":-1.}[tag.split("_")[1]]
            if tag.startswith("tab_"):
                m[1,3] = -side*q.stroke
            else:
                m[1,1] = 1.-q.stroke/7.19
                m[1,3] = side*22.96*q.stroke/7.19
        return m
    if tag == "bay" and q.sub == "base" and q.bay < .99999:
        return body.move(-144.*q.bay, -295.*ease(q.bay, .19, 1.), -55.*q.bay)
    if tag in ("pan_screw", "dock_screw"):
        value = q.screw if tag == "pan_screw" else q.dock
        if q.sub == "base" and value < .99999:
            m = body.placement(r,q)
            m[:3,3] += np.asarray(r["detail"]["axis"])*(312. if r["detail"]["axis"][1] > .8 else 180.)*value**3
            return m
    if tag == "belly" and q.sub=="base" and q.tray < .99999:
        return body.move(0., 0., -245.*q.tray)
    return body.placement(r,q) if body.fixture(r,q) else None


@lru_cache(None)
def program():
    frames = []
    def take(lo, hi, extra=0, pause=None):
        for k in range(lo,hi+1):
            f = Step("core",k,float(k),body.at(k).view)
            frames.extend([f]*(1+(extra if k == (hi if pause is None else pause) else 0)))
    def arc(name, a, b, n, middle, doors, lights, rotation=0.):
        keys = [(0, body.at(a).view), *middle, (n,replace(body.at(b).view,az=body.at(b).view.az+rotation))]
        for j in range(1,n):
            faces,w = reveal(doors,j)
            power = lights[0]
            for start,end,target in lights[1:]:
                power = mix(power,target,ease(j,start,end))
            frames.append(Step(name,j,a+(b-a)*j/n,route(j,keys),faces,w,light=power))

    take(0,50,15,44)
    entry = [
        (0, body.at(50).view),
        (22, View(-9., 9., (11.,0.,-2.), 162., 1180.,530.,75.)),
        (49, View(-64., 17., (-4.,0.,0.), 178., 1185.,535.,79.)),
        (79, View(-132., 15., (-24.,-2.,0.), 147., 1166.,517.,77.)),
        (104, View(-126., 7., (-72.,-27.,-2.), 68., 1140.,531.,99.)),
        (126, View(-124., 7., (-76.6,-31.,-2.), 62., 1147.,533.,105.)),
        (143, View(-126., 11., (-77.,-20.,-4.), 99., 1142.,519.,93.)),
        (169, body.at(83).view),
        (195, body.at(103).view),
        (220, View(208.,9.,(-39.,0.,-3.), 169., 1080.,496.,81.)),
        (246, View(195.,6.,(-36.,1.,0.), 143., 1125.,513.,85.)),
        (268, body.at(128).view)]
    entry = [(i,replace(v,az=v.az-360.) if v.az > 180. else v) for i,v in entry]
    index = [(0,50.),(80,51.),(105,53.),(120,54.),(133,60.),(142,62.),(169,83.),(196,103.),(216,110.),(247,123.),(268,128.)]
    for j in range(1,268):
        p = monotone(j,index)
        light = mix(FRONT,POWER,ease(j,235,264))
        frames.append(Step("rear", j, p, route(j,entry), ("service",),lift=p,light=light))
    take(128,135,16,130)
    for j in range(1,30):
        p = 135.+17.*j/30.
        v = route(j, [(0,body.at(135).view),(30,body.at(152).view)])
        frames.append(Step("control",j,p,v,("power",),light=POWER))
    take(152,173,10,163)
    take(174,205,13,193)
    arc("reverse",205,206,93,[
        (24,View(178.,11.,(-33.4,0.,1.),95.,1161.,532.,97.)),
        (43,View(140.,17.,(-33.4,0.,0.),91.,1162.,537.,102.)),
        (69,View(43.,13.,(-33.4,0.,1.),81.,1171.,527.,109.))],
        ("foil",(1,19,"power"),(22,40,"board")), (FOIL,(1,20,POWER),(27,49,CARD)))
    take(206,240,9,233)
    arc("belly",240,241,97,[
        (22,View(-13.,-6.,(-33.5,0.,1.),87.,1161.,530.,99.)),
        (48,View(-93.,-23.,(-33.5,0.,-2.),105.,1134.,529.,92.)),
        (74,View(-169.,-24.,(-33.,0.,-5.),141.,1123.,526.,88.))],
        ("board",(60,79,"under")), (CARD,(47,80,UNDER)), -360.)
    take(241,287,11,278)
    arc("casing",287,288,62,[
        (19,View(192.,-67.,(13.,0.,-26.),173.,1150.,518.,90.)),
        (40,View(207.,-32.,(-20.,0.,-16.),193.,1146.,513.,81.))],
        ("under",(29,53,"back")), (UNDER,(25,54,FRONT)))
    take(288,288,7)
    timeline = [(0,128.), (27,117.), (49,104.), (72,85.), (92,69.), (104,62.), (116,58.), (127,50.)]
    for j in range(1,127):
        p = monotone(j,timeline)
        original = min(358.95, 288.+(128.-p)/1.086)
        v = route(j,[(0,body.at(288).view),(32,body.at(299).view),
                     (57,body.at(314).view),(95,body.at(340).view),(127,body.at(359).view)])
        frames.append(Step("return", j, original, v, ("service",), lift=p, light=FRONT))
    take(359,359,15)
    return tuple(frames)


def verify():
    result = {}
    seq = program()
    for i, s in enumerate(seq):
        if i:
            a = seq[i-1]
            v,w = s.view, a.view
            delta = (abs((v.az-w.az+180.)%360.-180.),abs(v.elevation-w.elevation),
                     dist(v.target,w.target),abs(v.height_mm/w.height_mm-1.))
            if max(delta[:2])>6.1 or delta[2]>5. or delta[3]>.105 or s.clock < a.clock:
                raise ValueError(("route",s.name,s.j,delta))
        if s.name == "rear" and 102<=s.j<=141:
            q = service(s.lift)
            spot = s.view.project((-76.6-q.out,-31.49+q.stroke,-2.05))
            if not 970<spot[0]<1350 or not 440<spot[1]<620:
                raise ValueError(("grip visibility",s.j,spot))
        if s.faces == ("service",):
            q = service(s.lift)
            if 0 < q.out < 50 and abs(q.stroke-LATCH_TRAVEL)>1.e-7:
                raise ValueError("early slide")
            for direction,sign in (("Left",1.),("Right",-1.)):
                m = attachment(dict(motion="tab_"+direction),q)
                if m is not None and (abs(m[1,3]+sign*q.stroke)>.0001 or abs(m[0,3]+q.out)>.0001):
                    raise ValueError("latch separation")
            if s.name=="rear" and s.j in (116,131,139,151,162):
                result[s.j] = {"frame":i+60, "inward":q.stroke, "back":q.out}
    if len(result)!=5 or result[139]["back"] or result[139]["inward"] != LATCH_TRAVEL or result[162]["back"]<50.:
        raise ValueError(result)
    return result
