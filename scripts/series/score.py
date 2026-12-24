from __future__ import annotations
import argparse
from functools import lru_cache
import math
import os
from pathlib import Path

from scipy.io import wavfile
from scipy import signal
from stage_mesh import WORK, FPS, np, read, digest, dump, ensure

SR=48000
PI=2.*math.pi
CHORDS=(
    (38,50,57,64,66,69),(33,52,57,61,64,71),(35,50,57,61,66,69),(31,50,57,59,62,69),
    (30,49,57,61,64,69),(31,47,54,59,62,66),(38,50,57,61,64,69),(33,50,55,59,64,69))
THEMES=((3,4,5,2,3),(5,3,2,4,3),(3,2,4,5,4),(4,2,3,5,2),(2,4,5,3,4))
CUES={"row","seat","ok","fail","focus","servo","rise","wheel","thud","spring","glass","air","tap","pulse","soft","contact"}


def grid(d):
    return np.arange(round(d*SR),dtype="f4")/SR


def freq(midi):
    return 440.*2**((midi-69.)/12.)


def rms(x):
    return float(np.sqrt(np.mean(x*x,dtype=np.float64)))


def db(n):
    return round(20.*math.log10(max(n,1.e-12)),3)


def norm(x):
    return x/max(.001,np.abs(x).max())


def smooth(t):
    v=np.clip(t,0.,1.)
    return v*v*(3.-2.*v)


@lru_cache(128)
def tone(note,kind):
    length={"air":8.,"pluck":2.55,"bass":3.,"lead":3.95,"touch":.98}[kind]
    t=grid(length)
    phase=PI*freq(note)*t
    if kind=="air":
        drift=.23*np.sin(PI*.201*t)
        u=.45*np.sin(phase+drift)+.38*np.sin(phase*1.0021-.12)+.11*np.sin(phase*1.998-.6*drift)
        return u*smooth(t/1.66)*smooth((length-t)/3.85)
    if kind=="bass":
        u=np.sin(phase+.25*np.exp(-22*t))+.27*np.sin(phase*2.)+.09*np.sin(3.*phase)
        return u*smooth(t/.04)*np.exp(-1.08*t)*smooth((length-t)/.64)
    k={"pluck":2.83,"lead":1.37,"touch":6.35}[kind]
    m=.83*np.exp(-11.*t)*np.sin(2.*phase)
    u=np.sin(phase+m)+.25*np.sin(phase*2.007)*np.exp(-2*t)+.085*np.sin(phase*3.012)*np.exp(-8*t)
    return u*smooth(t/.006)*np.exp(-k*t)*smooth((length-t)/.51)


def grain(rng,t,lo,hi):
    z=signal.sosfilt(signal.butter(2,[lo,hi],btype="band",fs=SR,output="sos"),rng.normal(size=len(t))).astype("f4")
    return z/max(1.e-6,rms(z))


def bed(duration,number,cues):
    rng=np.random.default_rng(20261215+number)
    mix=np.zeros((round(duration*SR),2),dtype="f4")
    def add(x,start,level,pan=.0,room=True):
        n=round(start*SR)
        def put(i,k,v):
            j=max(0,-i)
            stop=min(len(x),len(mix)-i)
            if stop<=j:
                return
            l,r=math.sqrt(.5-v*.478),math.sqrt(.5+v*.478)
            mix[i+j:i+stop,0]+=x[j:stop]*(k*l)
            mix[i+j:i+stop,1]+=x[j:stop]*(k*r)
        put(n,level,pan)
        if room:
            put(n+4311,level*.087,-pan)
            put(n+11863,level*.064,-.74*pan)
            put(n+17922,level*.106,-.94*pan)
            put(n+31260,level*.058,pan)
    beat=60./(88.+(number*5%14))
    bar=4.*beat
    base=(number-1)%4
    t=grid(.72)
    pulse=np.sin(PI*(49*t+1.59*(1.-np.exp(-42.*t))))*np.exp(-12.8*t)*smooth(t/.004)
    dust=grain(rng,t,1700,6200)*np.exp(-71*t)*smooth(t/.0023)
    soft=grain(rng,t,440,1800)*np.exp(-38*t)*smooth(t/.003)
    for i in range(-1,math.ceil(duration/bar)):
        start=i*bar
        chord=CHORDS[(i//2+base)%8]
        flavor=(i//4+number)%5
        phrase=THEMES[flavor]
        if i%2==0 or i==-1:
            for j,note in enumerate(chord[1:]):
                add(tone(note,"air"),start-.65+j*.082,.062 if j<=2 else .04,(j-2)*.32)
        add(tone(chord[0],"bass"),start,.09,-.06)
        if i%8 not in (6,7):
            add(tone(chord[0]+12,"bass"),start+beat*2.62,.037,.1)
        intensity=(.98,.83,.66,.78,1.,.85,.49,.72)[i%8]
        if i>=0:
            for pos in (0.,2. if i%4 else 2.5):
                add(pulse,start+pos*beat,.079*intensity,room=False)
            if i%8 not in (0,7):
                for pos in (.5,1.5,2.5,3.5):
                    add(dust,start+pos*beat,.012*intensity,rng.uniform(-.39,.39),False)
                add(soft,start+beat*3,.011*intensity,-.18,False)
        for j,pos in enumerate((0.,.75,1.5,2.5,3.25)):
            if i%4==3 and j in (2,3,4) or i%8 in (1,5) and j==1 or i<0:
                continue
            pitch=chord[phrase[(j+i//8)%5]]
            if i%8>=4 and j in (0,3):
                pitch+=12
            add(tone(pitch,"lead" if j==0 else "pluck"),start+pos*beat,
                (.047 if j==0 else .028)*intensity,float(np.sin((i+j)*1.5)*.49))
    def event(kind,at):
        ensure(kind in CUES and 0<=at<duration,("unknown sound cue",kind,at,duration))
        j=(int(at/(2.*bar))+base)%8
        chord=CHORDS[j]
        pan=.26
        if kind in ("focus","ok","glass","rise"):
            for i,n in enumerate((chord[2],chord[4],chord[5])):
                add(tone(n+12,"touch"),at+i*.115,.042,pan-.24*i)
        if kind in ("fail","pulse"):
            for i,n in enumerate((52,49) if kind=="fail" else (50,57)):
                add(tone(n,"touch"),at+i*.156,.094,pan)
                add(tone(n-12,"bass"),at+i*.156,.039,-.1)
        if kind in ("seat","row","tap","contact"):
            delay=0 if kind=="row" else .064
            for i,gain in enumerate((.066,.035) if delay else (.035,)):
                note=tone(chord[4]+(0 if i else 12),"touch")
                add(note,at+i*delay,gain,pan)
                add(soft,at+i*delay,gain*.54,pan)
        if kind in ("focus","servo","wheel","air","soft","spring","rise"):
            d={"servo":1.56,"wheel":2.08,"spring":.51,"soft":.79}.get(kind,1.27)
            v=grid(d)
            a=np.sin(math.pi*v/d)**2
            whirr=grain(rng,v,190,1260)*.68+grain(rng,v,1600,4530)*.08
            if kind in ("servo","spring","wheel"):
                whirr+=np.sin(PI/SR*np.cumsum(160.+260.*a,dtype=np.float64))*.59
            add(whirr*a,at-.2*d,.016,.36)
        if kind in ("thud","contact"):
            add(pulse,at,.145,.12)
            add(soft,at+.008,.044,.19)
    for name,sec in cues:
        event(name,float(sec))
    end=duration-2.5
    for k,n in enumerate((50,57,64,66)):
        add(tone(n,"lead"),end+.135*k,.054,k*.3-.44)
    opening=round(.26*SR)
    tail=round(1.64*SR)
    mix[:opening]*=smooth(np.linspace(0.,1.,opening))[:,None]
    mix[-tail:]*=smooth(np.linspace(1.,0.,tail))[:,None]
    dry_rms=rms(mix)
    mix*=.057/max(1.e-6,dry_rms)
    np.tanh(mix*.99,out=mix)
    ensure(np.isfinite(mix).all() and .04<rms(mix)<.07 and abs(mix).max()<.83,"score levels")
    return mix


def write(path,mix):
    wavfile.write(str(path),SR,np.rint(32767*mix).astype("i2"))
    levels=dict(samples=len(mix),rms_db=db(rms(mix)),peak_db=db(float(np.abs(mix).max())),sha=digest(path))
    print(path.name,levels["samples"],levels["rms_db"],levels["peak_db"],flush=True)
    return levels


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("mix")
    args=parser.parse_args()
    d=WORK/"takes"/args.folder
    stamp=read(d/"stamp.json")
    to=d/args.mix
    to.mkdir(exist_ok=True)
    target=to/"score.wav"
    ensure(not target.exists(),"mix already exists")
    levels=write(target,bed(stamp["frames"]/FPS,int(stamp["code"][-2:]),stamp["cues"]))
    dump(to/"audio.json",dict(source=digest(Path(__file__)),**levels))
