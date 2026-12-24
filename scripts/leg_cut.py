import sys
import math
import json
import subprocess
import argparse
import numpy as np
import cv2
from pathlib import Path
from functools import lru_cache
from PIL import Image,ImageDraw
from scipy.io import wavfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender"),str(ROOT/"cad")]
from shot_type import line,typeset,AA
from shot_design import envelope,ease
from leg_film import moment,CUTS,FPS,FRAMES,LENGTH
from kinematics import REST,SEAT,PIN_Y,DRIVE
from rig_motion import xyz
from drive_sound import score,motion_sound
from beni_audio import db,rms,FS,digest,SOURCES
from drive_fit import WORK

CHALK=(248,244,235)
SILVER=(205,212,219)
STEEL=(193,202,214)
TITLES=[
    ("Wheel *leg*","轮腿总成"),
    ("Belt *drive*","髋部传动"),
    ("Knee","膝关节"),
    ("Motor *control*","轮端驱动"),
    ("Outer *rotor*","外转子电机"),
    ("Pinch *to release*","捏合解锁"),
    ("Change *wheels*","换装越野轮"),
    ("Reattach","回装锁止")]
LEGENDS=[
    ("Hip joint","髋关节","同轴安装"),
    ("Timing belt","同步带","16 T  /  88 T"),
    ("Coil spring","压缩弹簧",""),
    ("Motor driver","三相驱动","DRV8316R"),
    ("Magnet ring","永磁转子","12 槽  /  14 极"),
    ("Release tabs","双斜捏片","向内转动"),
    ("Tire diameter","轮胎外径","80 → 100 mm"),
    ("Drive keys","端面键","三组对插")]


def projection(f):
    def local(tag,p):
        return f.view.project(xyz(f.frames[tag],p))
    if f.shot==0:
        return f.view.project(xyz(f.place("Thigh_Hip_Cup_Left","thigh"),(3,11,-12)))
    if f.shot==1:
        x,z,*_=DRIVE.point(DRIVE.big_arc*.45,.38)
        return f.view.project((x,25.57,z))
    if f.shot==2:
        d=SEAT+f.state.spring_length*.275
        return local("rod",(REST.proximal[0]+math.cos(REST.angle)*d,PIN_Y+2.87,REST.proximal[1]+math.sin(REST.angle)*d))
    if f.shot==3:
        return local("shin",(2.65,-9.72,-75+3.35))
    if f.shot==4:
        q=f.place("Wheel_Hub_Rotor_Magnets_Left","hub")
        ori=np.array([0.,0.,-75.])
        return f.view.project(xyz(q,ori)+np.array([19.95,2.,3.]))
    if f.shot==5:
        return [f.view.project(xyz(f.place("Wheel_Standard_Grip_"+s+"_Left","wheel"),p)) for s,p in
            [("A",(1.45,27.2,20.5)),("B",(-1.45,27.2,20.5))]]
    return None


def head(f):
    t=f.t
    shot=f.shot
    title,zh=TITLES[shot]
    en,zh2,metric=LEGENDS[shot]
    if shot==2:metric=f"{f.state.spring_length:.1f} mm"
    return title,zh,en,zh2,metric


@lru_cache(90)
def framed(s):
    return typeset(tuple((word,"r" if i%2==0 else "i",89,-.9,CHALK) for i,word in enumerate(s.split("*"))))


def lettering(f,debug=False):
    t=f.t
    j=f.shot
    title,zh,en,cn,spec=head(f)
    in_t=CUTS[j]
    out_t=CUTS[j+1]
    anchor=projection(f)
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
    a=envelope(t,in_t-.03,out_t+.025,.154,.119)
    dy=8*(1-a)
    if j==1:a*=envelope(t,3.12,4.916,.16,.15)
    tag="BENI    /    "+str(j+1).zfill(2)
    write(line(tag,"mono",30,STEEL,.48),left,78,a)
    write(framed(title),left,159+dy,a)
    write(line(zh,"cb",66,CHALK,-.66),left,252+dy,a)
    sub_delay=[.61,.66,.09,.74,.52,.04,.03,.02][j]
    sub=envelope(t,in_t+sub_delay,out_t-.015,.17,.126)
    label_y=[710,661,711,674,701,627,685,694][j]
    main=line(en.upper(),"bold",34,CHALK,.29)
    zh_line=line(cn,"cn",41,CHALK)
    metric=line(spec,"mono" if all(ord(c)<128 or c in "→×" for c in spec) else "cn",35,SILVER,.08)
    x1=left+max(main.width,zh_line.width,metric.width)/AA+33
    if j==2:x1=left+354
    if j<=5 and sub>.008:
        p2=None
        if j==5:
            anchor,p2=anchor
            if t<14.5:p2=None
        if j==1:
            sub*=1-ease(t,4.66,4.86)
        if sub>.01 and anchor[0]>x1+45:
            stem((x1,label_y+63),anchor,sub,p2)
    write(main,left,label_y,sub)
    write(zh_line,left,label_y+45,sub)
    write(metric,left,label_y+106,sub)
    note={1:"传动比推算",2:"模型长度",3:"电路设计推演",4:"绕组设计推演"}.get(j,"轮腿结构复原")
    write(line(note,"cn",29,STEEL,.38),left,966,.95*a)
    if any(u<0 or v<0 or r>1920 or b>1080 for u,v,r,b in bounds):
        raise ValueError((j,bounds))
    if debug:
        print(round(t,3),j,anchor,round(x1),round(max((b[2] for b in bounds),default=0)))
    return layer


def frame(raw,f,w=1920,h=1080,debug=False,draw=lettering):
    if raw.shape[:2]!=(h,w):
        raw=cv2.resize(raw,(w,h),interpolation=cv2.INTER_LANCZOS4)
    g=np.clip((.384-np.arange(w)/w)/.202,0.,1.)
    v=(1.-.37*g**2*(3.-2*g)).astype("f4")[None,:,None]
    art=cv2.resize(np.asarray(draw(f,debug)),(w,h),interpolation=cv2.INTER_AREA)
    opacity=art[:,:,3:4].astype("f4")/255.
    return np.rint(raw*v*(1.-opacity)+art[:,:,2::-1]*opacity).astype("u1")


def soundtrack(path):
    t,bed=score(LENGTH,9.20,.047)
    keys=[moment(min(18.9999,i/120)) for i in range(LENGTH*120+1)]
    foley=motion_sound(t,keys,1/120.)
    rng=np.random.default_rng(892)
    def pan(x):return np.sqrt([.5-x*.42,.5+x*.42])
    def tap(at,pitch,tail,gain,x):
        u=np.maximum(t-at,0.)
        env=(1.-np.exp(-2100*u))*np.exp(-u/tail)
        a=np.sin(2*np.pi*u*pitch)+.23*np.sin(2*np.pi*u*2.432*pitch)
        sample=gain*(a*env+rng.standard_normal(len(u))*.54*env**3)
        return sample[:,None]*pan(x)
    for args in [(.72,245,.019,.031,.4),(2.56,376,.023,.053,.2),(8.09,527,.014,.033,.24),
        (11.,280,.023,.019,.5),(13.58,432,.026,.043,.35),(14.93,895,.022,.066,-.15),
        (15.07,673,.023,.046,.18),(15.68,258,.021,.035,.35),(17.12,162,.048,.054,.35),
        (17.81,832,.013,.06,.22),(17.93,710,.024,.051,.28),(18.78,135,.037,.04,.07)]:
        foley+=tap(*args)
    speed=np.interp(t,np.arange(len(keys))/120.,np.abs(np.gradient([f.offset for f in keys]))*120.)
    rub=np.convolve(rng.standard_normal(len(t)),np.hanning(70)/35,"same")
    foley+=np.minimum(speed/440.,1.)[:,None]*rub[:,None]*pan(.55)*.131
    mix=bed+foley
    mix*=min(1.,.85/np.max(np.abs(mix)))
    filename=path/"leg.wav"
    wavfile.write(filename,FS,np.rint(mix*32767.).astype("<i2"))
    spec=json.loads((SOURCES/"tracks_analysis.json").read_text("utf8"))["spec"]
    report=dict(source={k:spec[k] for k in ("title","author","url")},licence="https://mixkit.co/license/",
        source_sha256=digest(SOURCES/"spec.wav"),mix_sha256=digest(filename),
        effects=["simulated gears","load-dependent spring","grip catches","rubber slide"],music_db=db(rms(bed)),fx_db=db(rms(foley)))
    return filename,report,mix


def export(args,moment=moment,caption=lettering,soundtrack=soundtrack,frames=FRAMES,receipt="leg",fps=FPS):
    path=WORK/args.job
    source=path/args.input
    out=path/"grade"
    out.mkdir(exist_ok=True)
    if args.proof:
        for n in args.proof:
            file=source/f"{n:04}.png"
            bgr=cv2.imread(str(file))
            if bgr is not None:
                cv2.imwrite(str(out/file.name),frame(bgr,moment(n/fps),1280,720,True,caption))
        return
    audio,info,wave=soundtrack(path)
    if args.audio:
        print(info)
        return
    dest=ROOT/"deliveries/modules"/args.output
    cmd=["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","bgr24","-s:v","1920x1080","-r",str(fps),"-i","pipe:0","-i",str(audio),
         "-c:v","libx264","-threads","4","-preset","veryfast","-crf","15","-pix_fmt","yuv420p","-c:a","aac","-b:a","224k","-ar","48000","-movflags","+faststart",str(dest)]
    enc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    cv2.setNumThreads(3)
    try:
        for n in range(frames):
            import time
            fn=source/f"{n:04}.png"
            first=time.monotonic()
            while not (fn.exists() and (n+1==frames or (source/f"{n+1:04}.png").exists())) and time.monotonic()-first<30:
                time.sleep(.25)
            raw=cv2.imread(str(fn))
            if raw is None:raise FileNotFoundError(n)
            enc.stdin.write(frame(raw,moment(n/fps),draw=caption).tobytes())
            if n%24==0:print("Composited",n,flush=True)
    finally:
        enc.stdin.close()
        ret=enc.wait()
    if ret:raise ValueError(ret)
    decoded=subprocess.check_output(["ffmpeg","-v","error","-i",str(dest),"-map","0:a:0","-f","f32le","-"])
    decoded=np.frombuffer(decoded,"<f4").reshape(-1,2).astype(float)
    z=min(len(wave),len(decoded))
    v=cv2.VideoCapture(str(dest))
    count=0
    while v.grab():count+=1
    v.release()
    info.update(frames=count,mp4=digest(dest),rms_db=db(rms(decoded)),peak_db=db(np.abs(decoded).max()),
        difference_db=db(rms(wave[:z]-decoded[:z]),rms(wave[:z])),samples=len(decoded))
    print(info)
    if abs(len(wave)-len(decoded))>1024 or info["difference_db"]>-17.5 or count!=frames or info["peak_db"]>-.55 or not -28<info["rms_db"]<-20:
        raise RuntimeError("Output length or audio discrepancy")
    (path/f"{receipt}_readback.json").write_text(json.dumps(info,ensure_ascii=False,indent=1),"utf8")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--input",default="rush")
    p.add_argument("--output",default="02-leg.mp4")
    p.add_argument("--proof",type=int,nargs="+")
    p.add_argument("--audio",action="store_true")
    export(p.parse_args())
