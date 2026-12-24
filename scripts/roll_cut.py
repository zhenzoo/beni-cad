import argparse
import numpy as np
import math
import json
from PIL import Image,ImageDraw
from scipy.io import wavfile
from leg_cut import line,framed,CHALK,STEEL,SILVER,AA,score,motion_sound,envelope,export
from beni_audio import db,rms,FS,digest,SOURCES,ramp
from knee_section import frame_at,FPS,N
from roll_path import section_at,LENGTH,BASE,CENTERS


def moment(t):
    f=frame_at(t)
    f.t=t
    return f


def lettering(f,debug=False):
    t=f.t
    q=section_at(np.array([3.85/(BASE+f.knee)]),f.knee)[0][0]
    target=f.view.project((q[0],CENTERS["GND"],q[1]))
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
    a=envelope(t,-.15,8.02,.15,.23)
    write(line("BENI    /    FPC","mono",30,STEEL,.48),left,78,a)
    write(framed("Knee *flex*"),left,159,a)
    write(line("跨膝柔板","cb",66,CHALK,-.66),left,252,a)
    sub=a*envelope(t,1.18,7.96,.25,.25)
    write(line("KNEE ANGLE","bold",34,CHALK,.29),left,447,sub)
    write(line("膝关节转角","cn",41,CHALK),left,491,sub)
    angle=math.degrees(f.knee)
    write(line(f"{angle:+.1f}°","mono",49,SILVER,.08),left,547,sub)
    en=line("COILED LENGTH","bold",34,CHALK,.29)
    write(en,left,711,sub)
    write(line("卷绕段长度","cn",41,CHALK),left,756,sub)
    write(line(f"{LENGTH:.1f} mm","mono",40,SILVER,.08),left,812,sub)
    if sub>.01:
        start=left+en.width/AA+30
        if target[0]<start+30 or not 0<target[1]<1080:raise ValueError((t,target))
        stem((start,774),target,sub)
    write(line("布线推演","cn",29,STEEL,.38),left,966,.95*a)
    if debug:print(t,target,angle)
    return layer


def soundtrack(path):
    t,bed=score(N/FPS,28.25,.052)
    keys=[moment(i/120) for i in range(round(N/FPS*120)+1)]
    foley=motion_sound(t,keys,1/120.)
    foley*=(1.-ramp(t,7.45,7.88))[:,None]
    mix=bed+foley
    mix*=min(1.,.85/np.max(np.abs(mix)))
    filename=path/"roll.wav"
    wavfile.write(filename,FS,np.rint(mix*32767.).astype("<i2"))
    spec=json.loads((SOURCES/"tracks_analysis.json").read_text("utf8"))["spec"]
    report=dict(source={k:spec[k] for k in ("title","author","url")},licence="https://mixkit.co/license/",
        source_sha256=digest(SOURCES/"spec.wav"),mix_sha256=digest(filename),
        effects=["kinematic actuator","spring sleeve","editorial transitions"],music_db=db(rms(bed)),fx_db=db(rms(foley)))
    return filename,report,mix


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--input",default="film")
    p.add_argument("--output",default="02-flex.mp4")
    p.add_argument("--proof",type=int,nargs="+")
    p.add_argument("--audio",action="store_true")
    export(p.parse_args(),moment,lettering,soundtrack,N,"roll",FPS)
