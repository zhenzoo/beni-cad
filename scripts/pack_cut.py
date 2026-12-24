import argparse
import numpy as np
import math
import json
from PIL import Image,ImageDraw
from scipy.io import wavfile
from leg_cut import line,framed,CHALK,STEEL,SILVER,AA,score,motion_sound,envelope,export
from beni_audio import db,rms,FS,digest,SOURCES,ramp
from pack_sequence import frame_at,FPS,N,OFF
from shot_design import ease
from pack_profile import LATCH_TRAVEL,CONTACT


def moment(t):
    return frame_at(t)


def lettering(f,debug=False,probe=None):
    t=f.t
    def spot(x,y,z):
        return f.view.project((OFF+x-f.withdraw,y,z+37.5))
    layer=Image.new("RGBA",(1920*AA,1080*AA))
    pen=ImageDraw.Draw(layer)
    left=86
    bounds=[]
    def write(letters,x,y,alpha=1.):
        if alpha<.01:return
        if alpha<1.:
            letters=letters.copy()
            letters.putalpha(letters.getchannel("A").point(lambda v:round(v*alpha)))
        layer.alpha_composite(letters,(round(x*AA),round(y*AA)))
        bounds.append((x,y,x+letters.width/AA,y+letters.height/AA))
    def stem(start,tip,reach,second=None):
        x,y=start
        px,py=tip
        corner=min(px-40,x+max(37,(px-x)*.34))
        path=[(x,y),(corner,y),(px,py)]
        def pathdraw(points):
            for size,col in [(4.,(243,242,235,round(188*reach))),(1.45,(17,20,22,round(249*reach)))]:
                pen.line([(round(xx*AA),round(yy*AA)) for xx,yy in points],fill=col,width=round(size*AA),joint="curve")
        if second is not None:
            pathdraw([(corner,y),second])
        pathdraw(path)
        for xp,yp in [tip]+([second] if second else []):
            for radius,col in [(6.,(246,243,236,round(221*reach))),(4.,(17,20,22,round(255*reach)))]:
                pen.ellipse([(round((xp-radius)*AA),round((yp-radius)*AA)),(round((xp+radius)*AA),round((yp+radius)*AA))],fill=col)
    a=envelope(t,-.16,14.55,.16,.2)
    write(line("BENI   /   I0982A","mono",31,STEEL,.49),left,78,a)
    write(framed("Battery *pack*"),left,155,a)
    write(line("电池模组","cb",68,CHALK,-.69),left,249,a)
    def note(start,end,en,cn,spec,where=None,y=578):
        r=envelope(t,start,end,.19,.17)
        if r<=.002:return
        enrow=line(en,"bold",36,CHALK,.44)
        cnrow=line(cn,"cn",42,CHALK)
        data=line(spec,"mono",37,SILVER,.12)
        write(enrow,left,y,r)
        write(cnrow,left,y+50,r)
        write(data,left,y+108,r)
        if where:
            start=left+max(enrow.width,cnrow.width)/AA+43
            if debug:print(round(t,3),en,tuple(round(n) for n in where),round(start))
            if where[0]<start+53 or not 25<where[1]<1053:raise ValueError((t,where))
            if probe is not None:probe(en,where,r)
            stem((start,y+66),where,r)
    note(-.12,1.32,"ENERGY","标称能量","31.83 Wh")
    note(1.36,3.42,"PINCH RELEASE","双侧解锁","2 × 1.72 mm",spot(14.4,-31.35+f.stroke,-3.8))
    note(3.53,4.64,"SLIDE OUT","沿导轨取出","63 × 51 × 75 mm",None,670)
    note(4.64,6.42,"CONTACTS","电池接口","9 PIN",spot(50.26,-6.15,CONTACT-.68),654)
    note(6.88,9.22,"SERIES PACK","四节串联","4 × 18650",spot(35.,9.65,1.04),625)
    note(9.28,10.87,"CHARGE LEVEL","四格电量指示","4 × LED",spot(3.05,15.,19.85),465)
    note(10.92,12.8,"FUEL GAUGE","电量计与保护","BQ40Z50-R2",spot(2.68,2.61,-4.15),629)
    note(12.99,14.52,"NOMINAL","标称电压与容量","14.4 V  /  2210 mAh",None,677)
    notice=max(envelope(t,6.37,13.,.15,.19),envelope(t,1.36,3.4,.16,.19))
    write(line("结构推演" if t<4.0 else "电芯与保护电路为工程推演","cn",29,STEEL,.18),left,961,notice)
    if probe is not None:probe("text",bounds,1.)
    return layer


def soundtrack(path):
    t,bed=score(N/FPS,35.9,.055)
    rng=np.random.default_rng(478)
    foley=np.zeros((t.size,2),np.float64)
    def click(start,freq,amp,decay,lr):
        k0=round(start*FS)
        u=t[:int(.16*FS)]
        v=(np.sin(2*math.pi*u*freq)+.45*np.sin(2*math.pi*u*freq*2.73+1.)+.5*rng.normal(size=len(u))*np.exp(-u*380))*np.exp(-decay*u)
        foley[k0:k0+len(u)]+=amp*v[:,None]*np.sqrt([.5-lr*.42,.5+lr*.42])
    for j,n in enumerate((-.46,.53)):
        click(1.892+j*.026,625+230*j,.115,64,n)
        click(2.016+j*.022,346+94*j,.167,52,n)
        click(2.951+j*.018,491+56*j,.084,72,n)
    click(2.378,1435,.067,93,.28)
    click(2.409,1663,.053,82,.21)
    for start,dur,amp,freq in [(2.24,.95,.031,2200),(3.78,.64,.016,440),(8.61,.99,.015,412),(12.43,.79,.012,614)]:
        from scipy.signal import butter,sosfilt
        k0=round(start*FS)
        u=t[:round(dur*FS)]
        n=rng.normal(size=len(u))
        z=sosfilt(butter(2,freq,fs=FS,output="sos"),n)
        z/=np.sqrt(np.mean(z*z))
        w=np.sin(math.pi*u/dur)**1.75
        v=(w*amp*z)[:,None]*np.sqrt(np.stack((.18+.59*u/dur,.82-.59*u/dur),axis=1))
        foley[k0:k0+len(u)]+=v
    mix=bed+foley
    mix*=min(.13/np.sqrt(np.mean(mix*mix)),.86/np.max(np.abs(mix)),.061/np.sqrt(np.mean(mix*mix)))
    filename=path/"pack.wav"
    wavfile.write(filename,FS,np.rint(mix*32767.).astype("<i2"))
    spec=json.loads((SOURCES/"tracks_analysis.json").read_text("utf8"))["spec"]
    report=dict(source={k:spec[k] for k in ("title","author","url")},licence="https://mixkit.co/license/",
        source_sha256=digest(SOURCES/"spec.wav"),mix_sha256=digest(filename),
        effects=["latch pair","spring return","sensor tongue","rail slide","editorial transitions"],music_db=db(rms(bed)),fx_db=db(rms(foley)))
    return filename,report,mix


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--input",default="film")
    p.add_argument("--output",default="03-battery.mp4")
    p.add_argument("--proof",type=int,nargs="+")
    p.add_argument("--audio",action="store_true")
    export(p.parse_args(),moment,lettering,soundtrack,N,"pack",FPS)
