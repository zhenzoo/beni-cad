import argparse
import numpy as np
import json,math,sys
from PIL import Image,ImageDraw
from scipy.io import wavfile
from leg_cut import ROOT,WORK,line,framed,CHALK,STEEL,SILVER,AA,score,envelope,export
from beni_audio import db,rms,FS,digest,SOURCES
from body_camera import at,FPS,N
from shot_design import ease


def moment(t):
    return at(round(t*FPS))


def lettering(f,debug=False,probe=None):
    t=f.t
    def spot(x,y,z):return f.view.project((x,y,z))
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
    a=envelope(t,-.18,15.04,.16,.24)
    if not getattr(f,"brand",False):
        write(line("BENI   /   04","mono",31,STEEL,.49),left,78,a)
    write(framed("Body *core*"),left,155,a)
    write(line("机身模组","cb",68,CHALK,-.69),left,249,a)
    def note(start,end,en,cn,spec,where=None,y=578):
        extra=getattr(f,"cue",None)
        if extra and en!=extra[0]:return
        r=extra[-1] if extra else envelope(t,start,end,.19,.17)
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
    note(-.12,2.12,"STEREO VISION","前置双目","640 × 480   /   60.07 mm",spot(72.39,-30.035,-16.),626)
    note(2.125,3.09,"SLIDE OUT","双侧解锁","14.4 V   /   31.83 Wh",None,694)
    note(4.18,4.98,"SERVICE COVER","松开后盖","M2",None,702)
    note(4.98,5.98,"POWER BOARD","机身配电板","BC-2   /   9 PIN",spot(-39.16,5.12,28.83),429)
    note(6.,7.34,"CONTROLLER","控制器","CMS32C030",spot(-34.94,10.82,6.97),542)
    note(7.36,8.56,"COPPER","第一层铜箔","70 µm",None,613)
    note(8.60,10.0,"USB POWER","充电管理","IP2369",spot(-31.88,0.,6.98),526)
    note(10.055,11.95,"STEREO LINK","双目软排线","20 PIN   /   CSI-2",spot(4.,8.54,-34.68),531)
    note(12.03,12.97,"REASSEMBLY","后盖复装","BC-2",None,698)
    note(14.00,15.07,"BATTERY","电池归位","I0982A   /   4S",None,689)
    notice=envelope(t,4.97,11.995,.15,.15)
    write(line("器件选型与电路为工程推演","cn",30,STEEL,.18),left,963,notice)
    if getattr(f,"cue",None):note(0.,0.,*f.cue[:-1])
    if probe is not None:probe("text",bounds,1.)
    return layer


def soundtrack(path,timeline=None):
    t,bed=score(N/FPS,10.5,.057) if timeline is None else timeline.bed(10.5,.057)
    rng=np.random.default_rng(874)
    foley=np.zeros((t.size,2),np.float64)
    def click(start,freq,amp,decay,lr):
        k0=round((start if timeline is None else timeline.beat(start))*FS)
        u=t[:int(.16*FS)]
        v=(np.sin(2*math.pi*u*freq)+.45*np.sin(2*math.pi*u*freq*2.73+1.)+.5*rng.normal(size=len(u))*np.exp(-u*380))*np.exp(-decay*u)
        foley[k0:k0+len(u)]+=amp*v[:,None]*np.sqrt([.5-lr*.42,.5+lr*.42])
    for j,n in enumerate((-.46,.53)):
        click(2.437+j*.016,562+150*j,.097,64,n)
        click(2.663+j*.022,435+94*j,.113,57,n)
        click(3.22+j*.032,491+56*j,.064,72,n)
        click(4.117+j*.012,877+142*j,.058,87,n)
        click(12.91+j*.032,901+97*j,.056,67,n)
        click(14.413+j*.027,647+94*j,.095,57,n)
    for start,dur,amp,freq in [(1.92,.34,.012,910),(2.58,.98,.028,2408),(3.89,1.31,.019,646),(7.30,.656,.012,2878),(8.42,.327,.014,540),(9.855,.694,.015,738),(12.03,.99,.015,651),(13.23,1.017,.025,2317)]:
        from scipy.signal import butter,sosfilt
        if timeline is not None:start,dur=timeline.sweep(start,dur)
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
    if timeline is not None:return mix
    filename=path/"core.wav"
    wavfile.write(filename,FS,np.rint(mix*32767.).astype("<i2"))
    spec=json.loads((SOURCES/"tracks_analysis.json").read_text("utf8"))["spec"]
    report=dict(source={k:spec[k] for k in ("title","author","url")},licence="https://mixkit.co/license/",
        source_sha256=digest(SOURCES/"spec.wav"),mix_sha256=digest(filename),
        effects=["latch pair","fastener return","reassembly","rail slide","editorial transitions"],music_db=db(rms(bed)),fx_db=db(rms(foley)))
    return filename,report,mix


def reveal(source):
    import cv2
    def position(i):
        return np.array([at(i).view.project((x,y,z)) for x in (-39.,-34.) for y in (-24.,22.) for z in (-26.,20.)])
    if max(np.abs(position(i)-position(173)).max() for i in range(174,192))>1.e-3:
        raise ValueError("camera mismatch")
    a,b=[cv2.imread(str(source/f"{i:04}.png")).astype('f4') for i in (173,191)]
    if a.shape!=b.shape or np.abs(a-b).mean()<1.:raise ValueError("copper plates")
    h,w=a.shape[:2]
    k=np.linspace(0.,.94,w,dtype='f4')[None,:]+np.linspace(0.,.06,h,dtype='f4')[:,None]
    for i in range(174,191):
        m=np.clip((ease((i-173)/18.)*1.20-k)/.2,0.,1.)[:,:,None]
        m*=m*(3.-2.*m)
        image=np.rint(a+(b-a)*m).astype("u1")
        if not cv2.imwrite(str(source/f"{i:04}.png"),image,[cv2.IMWRITE_PNG_COMPRESSION,1]):raise IOError(i)


def review(job):
    from studio_screening import inspect,fingerprint
    from leg_cut import frame
    movie=ROOT/"deliveries/modules/04-body.mp4"
    src=WORK/job
    if json.loads((src/"body_readback.json").read_text("utf8"))["mp4"]!=fingerprint(movie):raise ValueError("stale")
    def draw(raw,i):return frame(raw,moment(i/FPS),draw=lettering)
    inspect(movie,N,FPS,src,[0,26,46,57,66,75,88,93,103,112,124,131,137,146,156,173,180,184,191,203,207,215,239,245,263,278,291,304,316,326,341,359],src/"core",draw)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--input",default="core")
    p.add_argument("--output",default="04-body.mp4")
    p.add_argument("--proof",type=int,nargs="+")
    p.add_argument("--audio",action="store_true")
    p.add_argument("--review",action="store_true")
    args=p.parse_args()
    if args.review:
        review(args.job)
    else:
        if not args.audio and (not args.proof or any(173<i<191 for i in args.proof)):reveal(WORK/args.job/args.input)
        export(args,moment,lettering,soundtrack,N,"body",FPS)
