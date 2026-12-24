from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import numpy as np
from scipy import signal
from beni_audio import FS, ramp, rms, capture, verify
from drive_sound import score
import head_relay as plan
import head_optics as lens


@dataclass(frozen=True)
class Cue:
    key: str
    j: int
    shot: object = None


@lru_cache(None)
def program():
    result = []
    path = plan.passes()
    def run(key):
        result.extend(Cue(key,s.j,s) for s in path if s.name==key)
    def show(key,n):
        result.extend(Cue(key,j,result[-1].shot) for j in range(n))
    def raw(key,i,j,held=()):
        stride = 1 if i<j else -1
        for u in range(i,j+stride,stride):
            result.extend([Cue(key,u)]*(1+dict(held).get(u,0)))
    raw("entry",0,125,[(125,12)])
    run("slot")
    raw("card",72,155,[(148,12)])
    raw("shut",154,98)
    run("front")
    show("watch",13)
    raw("camera",185,218,[(212,15)])
    run("glass")
    raw("group",219,281,[(251,9)])
    run("light")
    show("rays",68)
    run("sensor")
    show("image",62)
    run("chip")
    show("a350",40)
    run("stack")
    show("x5",40)
    run("skin")
    show("hear",144)
    for s in path:
        if s.name=="hole":
            result.append(Cue("hole",s.j,s))
            if s.j==52:
                show("inlet",15)
    raw("mic",591,647,[(642,13)])
    raw("seal",646,591)
    run("tube")
    show("duct",34)
    run("membrane")
    show("film",39)
    run("surface")
    run("speaker")
    raw("cone",683,720,[(714,15)])
    raw("seat",719,683)
    run("yaw")
    result.extend(Cue("align",s.j,s) for s in lens.turn())
    raw("rotor",721,790,[(754,13)])
    run("close")
    raw("tail",791,863)
    return tuple(result)


def idx(key,j=None):
    return next(i for i,c in enumerate(program()) if c.key==key and (j==None or c.j==j))


def cuts():
    seq = program()
    return [(i,c.key) for i,c in enumerate(seq) if not i or c.key!=seq[i-1].key]


def sound():
    n = len(program())
    t,dry = score(n/24.,7.71,.051)
    start = idx("hear")
    span = slice(start*2000,(start+144)*2000)
    on = start/24
    duck = ramp(t,on-1.39,on)*(1.-ramp(t,on+6.,on+1.9+6.))
    bed = dry*10.**(-16.*duck[:,None]/20.)
    steps,md = capture(6*FS)
    fx = np.zeros_like(bed)
    rng = np.random.default_rng(20419)
    def click(when,gain,pitch,balance=.21):
        j = when*2000
        x = np.arange(10080)/FS
        env = np.minimum(x/.0006,1.)*np.exp(-x/.0166)
        impulse = .62*np.sin(2*np.pi*x*pitch)+.28*np.sin(2*np.pi*x*pitch*2.091)+.13*np.sin(2*np.pi*x*pitch*4.19)
        data = env*(impulse+.403*env*rng.normal(0,1,len(x)))
        fx[j:j+len(x)] += gain*data[:,None]*np.sqrt([1.-balance,1.+balance])
    for key,tick,power,pitch in [
            ("card",103,.052,342),("card",105,.017,612),("card",118,.069,911),("card",121,.037,1337),
            ("shut",117,.037,965),("shut",99,.026,563),("group",248,.021,480),("group",281,.014,517),
            ("mic",631,.018,740),("seal",597,.018,665),("seat",686,.021,421)]:
        click(idx(key,tick),power,pitch)
    for key,a,b,lo,hi,gain in [
            ("entry",62,90,148,843,.0032),("slot",2,51,140,810,.0032),("card",119,143,527,5307,.0047),
            ("shut",143,119,501,4824,.0039),("rotor",723,754,127,742,.0061),("rotor",756,789,131,788,.0057),
            ("tail",792,819,132,812,.0043)]:
        left,right = idx(key,a),idx(key,b)
        r = slice(left*2000,right*2000)
        u = np.arange((right-left)*2000)/((right-left)*2000)
        noise = signal.sosfilt(signal.butter(2,(lo,hi),btype="bandpass",fs=FS,output="sos"),rng.standard_normal(len(u)))
        pulse = 30.*u*u*(1.-u)**2
        coil = np.sin(np.cumsum(2.*np.pi*(64.+pulse*117.)/FS))
        fx[r] += gain*(pulse*(.43*noise/rms(noise)+.28*coil))[:,None]*np.sqrt([.76,1.24])
    out = bed+fx
    out[span] += steps
    parts = dry[span].copy(),bed[span].copy(),steps
    proof = verify(out[span],*parts)
    if not all(proof["checks"].values()) or np.max(np.abs(out))>.84:
        raise ValueError(("hearing",proof))
    return out,span,parts,md
