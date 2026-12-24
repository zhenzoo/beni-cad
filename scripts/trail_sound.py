import math
import numpy as np
from scipy import signal
from beni_audio import FS, rms, ramp
from drive_sound import score
from running_sound import session
from trail_finish import FIRST, LAST, HIT, HOME, N, REST


def mix(film,first,change,centers):
    n = len(film)
    t,bed = score(n/24.,41.705,.051)
    score_old,original,fx,md = session()
    lead = np.arange(len(t))/2000.
    a = min(len(fx),len(t),2000*369)
    bed[:a] = original[:a]+(bed[:a]-original[:a])*ramp(lead[:a],348.,369.)[:,None]
    shock = np.zeros_like(bed)
    shock[:a] = fx[:a]*(1.-ramp(lead[:a],358.,368.))[:,None]
    dip = ramp(lead,first+FIRST-14,first+FIRST-1)*(1.-ramp(lead,first+LAST+2,first+LAST+10))
    dip += ramp(lead,first+HIT-8,first+HIT)*(1.-ramp(lead,first+HIT+32,first+HOME))
    bed *= 10.**(-6.3*dip[:,None]/20.)
    rng = np.random.default_rng(240707)
    accents = []
    def noise(n,lo,hi):
        s = signal.sosfilt(signal.butter(3,(lo,hi),btype="bandpass",fs=FS,output="sos"),rng.standard_normal(n))
        return s/max(rms(s),1.e-9)
    def put(i,y,p):
        j = round(i*2000.)
        for delay,ratio in ((0,1.),(1474,.086),(3227,.024)):
            z = j+delay
            if z>=len(shock):
                continue
            block = shock[z:min(z+len(y),len(shock))]
            block += np.sqrt([1.-p,1.+p])*ratio*y[:len(block),None]
            p *= -.52
    def impact(f,who,pitch,gain,decay=.049,pan=.11):
        x = np.arange(round(decay*6.2*FS))/FS
        z = math.tau*pitch*(x+.0045*(1.-np.exp(-x/.004)))
        hit = np.minimum(x/.0013,1.)*np.exp(-x/decay)
        a = .85*np.sin(z)+.21*np.sin(2.01*z)+.12*np.sin(4.11*z)
        a += .25*noise(len(x),pitch*1.06,pitch*7.)+.116*noise(len(x),910.,4570.)*np.exp(-x/.013)
        put(f,gain*a*hit,pan)
        accents.append([f,who])
    def friction(start,end,series,f0,r):
        f = np.arange(round(end-start))
        time = np.arange(len(f)*2000)/2000.
        speed = np.interp(time,f,[max(.0,abs(a["speed"])) for a in series])
        trigger = np.interp(time,f,[float(min(a["bottom"])<.3) for a in series])
        grip = trigger*np.clip(speed/1.12,0.,1.)**.43
        if r==50:
            truth = np.interp(time,f,[x["xy"][0] for x in series])
            dirt = ramp(truth,1540.,1750.)*(1.-ramp(truth,2580.,2830.))
            grass = ramp(truth,320.,530.)*(1.-ramp(truth,5210.,5420.))*(1.-dirt)
        else:
            dirt = grass = 0.
        floor = (.007+.009*dirt+.005*grass)*noise(len(time),83.,600.)
        grains = (.002+.016*dirt+.009*grass)*noise(len(time),910.,5130.)
        sp = np.cumsum(math.tau*(f0+43.*speed)/FS)
        rotor = (.0062*np.sin(sp)+.004*np.sin(sp*2.023)+.004*noise(len(time),232.,1457.))
        split = .74+.26*np.sin(np.cumsum(speed*226./FS))
        rub = grip*(floor+grains*split)+rotor*np.clip(.78*speed,0.,1.)
        put(start,rub*ramp(time,0.,5.)*(1.-ramp(time,f[-1]-7.,f[-1])),.13)
    friction(356.,change,film[356:change],110.,40)
    for i,stamp in enumerate(centers):
        impact(stamp,"release" if i<2 else "seat",[445.,841.,613.,341.][i],[.074,.058,.081,.106][i],.021)
    friction(first,first+HIT,film[first:first+HIT],101.,50)
    impact(first+FIRST-2,"preload",274.,.108,.029)
    impact(first+LAST,"kerb",91.,.263,.057)
    impact(first+LAST+2,"travel",152.,.113,.024)
    impact(first+HIT,"wall",138.,.252,.036,.33)
    impact(first+HIT+.28,"housing",687.,.086,.023,.28)
    tumble = film[first+HIT:]
    at_rest = next(i for i,k in enumerate(tumble) if k["q"][2]>2.14)
    rise = next(i for i,k in enumerate(tumble) if i>at_rest+10 and min(k["bottom"])<.04)
    impact(first+HIT+at_rest,"rest",121.,.198,.046,-.06)
    impact(first+HIT+at_rest+4,"settle",181.,.069,.025)
    impact(first+HIT+rise,"righting",95.,.203,.052)
    impact(first+HOME-21,"servo",346.,.069,.02)
    span = np.arange((HOME-HIT)*2000)/2000.
    power = ramp(span,40.,48.)*(1.-ramp(span,63.,71.))
    motor = .013*np.sin(np.cumsum(math.tau*(102.+130.*power)/FS))+.008*noise(len(span),335.,1482.)
    put(first+HIT,motor*power,.12)
    result = bed+shock
    if np.max(abs(result))>.84:
        raise ArithmeticError(("peak",np.max(abs(result))))
    return result,accents
