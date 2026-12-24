import argparse
import numpy as np
import json,math,sys
from PIL import Image,ImageDraw
from scipy.io import wavfile
from leg_cut import ROOT,WORK,line,framed,CHALK,STEEL,SILVER,AA,score,envelope,export
from beni_audio import db,rms,FS,digest,SOURCES
from card_camera import at,FPS,N,TEST
from shot_design import ease


def moment(t):
    return at(round(t*FPS))


def lettering(f,debug=False,probe=None):
    t=f.t
    def spot(x,y,z):return f.view.project((x,y,z))
    ramp=np.clip((850.-np.arange(1920*AA)/AA)/570.,0.,1.)
    alpha=np.uint8(191.*ramp*ramp*(3.-2.*ramp))
    layer=Image.new("RGBA",(1920*AA,1080*AA),(11,17,23))
    layer.putalpha(Image.fromarray(alpha[None,:]).resize(layer.size,Image.Resampling.NEAREST))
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
    a=envelope(t,-.18,20.07,.16,.24)
    if not getattr(f,"brand",False):
        write(line("BENI   /   05","mono",31,STEEL,.49),left,78,a)
    write(framed("Chip *stack*"),left,155,a)
    write(line("板卡堆叠","cb",68,CHALK,-.69),left,249,a)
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
            if where[0]<start+53 or where[0]>1885 or not 25<where[1]<1053:raise ValueError((t,where))
            if probe is not None:probe(en,where,r)
            stem((start,y+66),where,r)
    def show(i,j,en,cn,spec,pt=None,y=612):note(i/FPS,j/FPS,en,cn,spec,spot(*pt) if pt is not None else None,y)
    show(-6,27,"SENSOR STACK","主摄与双板","CMOS  /  ISP  /  AI")
    show(37,76,"IMAGE SENSOR","主摄感光面","1/1.3″   ·   50 MP",(40.53,-3.7,68.8),559)
    show(87,111,"FLEX SOCKET","主摄排线座","27 PIN   ·   0.4 mm",(38.48,4.17,69.21),469)
    show(112,148,"CAMERA SoC","影像处理器","A350   ·   LPDDR5",(-13.62,-3.39,67.1),365)
    show(150,174,"VIDEO MEMORY","影像内存","LPDDR5   ·   BGA315",(-7.7,-10.27,67.16),712)
    show(174,199,"OUTER COPPER","外层铜箔","L1   ·   26 µm",None,679)
    show(200,229,"CARD SLOT","存储卡座","microSD   ≤   1 TB",(-41.51,3.3,66.91),684)
    show(229,260,"BOARD LINK","板间排线","28 PIN   ·   0.4 mm",(-36.35,5.,73.65),550)
    show(267,307,"DECOUPLING","背面去耦电容","0201   ·   100 nF",(-4.42,1.28,80.14),480)
    show(330,357,"LOCAL STORAGE","机身存储","eMMC   ·   32 GB",(-25.33,-.12,82.42),409)
    show(357,403,"VISION SoC","视觉计算","X5   ·   10 TOPS",(-4.27,-4.81,82.75),674)
    show(405,452,"SOLDER BALLS","内存焊球","LPDDR4   ·   BGA200",(-7.,-18.,81.68) if f.f>=421 else None,729)
    show(454,482,"HEAT SINK","散热鳍片","X5",(-9.,-7.,88.72+24.*f.sink) if f.f>=464 else None,421)
    write(line("器件布局与走线为工程推演","cn",30,STEEL,.18),left,963,a)
    if getattr(f,"cue",None):note(0.,0.,*f.cue[:-1])
    if probe is not None:probe("text",bounds,1.)
    return layer


def soundtrack(path,timeline=None):
    t,bed=score(N/FPS,11.65,.051) if timeline is None else timeline.bed(11.65,.051)
    rng=np.random.default_rng(874)
    foley=np.zeros((t.size,2),np.float64)
    def click(start,freq,amp,decay,lr):
        k0=round((start if timeline is None else timeline.beat(start))*FS)
        u=t[:int(.16*FS)]
        v=(np.sin(2*math.pi*u*freq)+.45*np.sin(2*math.pi*u*freq*2.73+1.)+.5*rng.normal(size=len(u))*np.exp(-u*380))*np.exp(-decay*u)
        foley[k0:k0+len(u)]+=amp*v[:,None]*np.sqrt([.5-lr*.42,.5+lr*.42])
    for hit,freq,gain in ((1.781,568,.035),(4.615,855,.026),(8.31,712,.032),(10.94,735,.025),(14.84,531,.027),(16.81,866,.024),(19.761,403,.059)):
        click(hit,freq,gain,68,.24)
    for start,dur,amp,freq in [(.51,1.18,.021,453),(3.02,.98,.026,950),(4.44,.52,.013,752),(6.95,.84,.018,1827),(8.2,.42,.018,878),(10.84,.48,.019,860),(12.54,1.99,.028,610),(16.8,.68,.016,1116),(18.76,1.11,.024,548)]:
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
    filename=path/"signal.wav"
    wavfile.write(filename,FS,np.rint(mix*32767.).astype("<i2"))
    spec=json.loads((SOURCES/"tracks_analysis.json").read_text("utf8"))["spec"]
    report=dict(source={k:spec[k] for k in ("title","author","url")},licence="https://mixkit.co/license/",
        source_sha256=digest(SOURCES/"spec.wav"),mix_sha256=digest(filename),
        effects=["turns","heat spreader seating","editorial transitions"],music_db=db(rms(bed)),fx_db=db(rms(foley)))
    return filename,report,mix


def reveal(source):
    import cv2
    cv2.setNumThreads(3)
    slope=cv2.imread(str(WORK/"outline01"/"0000.png"))
    raw=cv2.imread(str(source/"0011.png"))
    face=cv2.resize(slope,(raw.shape[1],raw.shape[0]),interpolation=cv2.INTER_AREA)
    def points(v):return np.asarray([v.project((x,y,z)) for x in (-46.,57.) for y in (-54.,54.) for z in (47.,111.)])
    if any(np.max(np.abs(points(at(i).view)-points(at(0).view)))>1.e-4 for i in range(12)):raise ValueError("head projection")
    if cv2.absdiff(face,raw).mean()<3.:raise ValueError("housing")
    for i in range(11):
        alpha=ease(i,1,11)
        a=cv2.addWeighted(face,1.-alpha,raw,alpha,0.)
        if not cv2.imwrite(str(source/f"{i:04}.png"),a,[cv2.IMWRITE_PNG_COMPRESSION,1]):raise RuntimeError(i)
    import shutil
    for i in range(31,42):
        q=source.parent/"bridge"/f"{i:04}.png"
        if not q.is_file():raise FileNotFoundError(q)
        shutil.copyfile(q,source/q.name)
    for i in range(42,84):
        n=45 if 46<=i<73 else i
        im=cv2.imread(str(source.parent/"optics"/f"{n:04}.png"))
        if im is None:raise ValueError(i)
        cv2.imwrite(str(source/f"{i:04}.png"),cv2.resize(im,(1440,810),interpolation=cv2.INTER_AREA),[cv2.IMWRITE_PNG_COMPRESSION,1])
    pos=lambda q:np.asarray([q.view.project((x,y,z)) for x in (-23.,-4.) for y in (-18.,18.) for z in (64.,65.)])
    if any(np.max(np.abs(pos(at(i))-pos(at(491))))>1.e-5 for i in range(163,199)):raise ValueError("copper parallax")
    a,b=[cv2.imread(str(source/f"{i:04}.png")) for i in (163,491)]
    h,w=a.shape[:2]
    b=cv2.resize(b,(w,h),interpolation=cv2.INTER_AREA)
    if cv2.absdiff(a,b).mean()<1.:raise ValueError("copper")
    k=np.linspace(0.,.96,w,dtype='f4')[None,:]+np.linspace(0.,.04,h,dtype='f4')[:,None]
    for i in range(165,199):
        m=np.clip((ease(i,165,184)*1.19-k)/.19,0.,1.)[:,:,None]
        m*=m*(3.-2.*m)
        image=np.rint(a.astype('f4')+(b.astype('f4')-a)*m).astype("u1")
        if not cv2.imwrite(str(source/f"{i:04}.png"),image,[cv2.IMWRITE_PNG_COMPRESSION,1]):raise IOError(i)

def controls():
    for j in range(N):
        def check(en,pts,r):
            if en=="text":
                if any(not (44<=x and y>20 and u<=747 and v<1034) for x,y,u,v in pts):raise ValueError((j,pts))
        lettering(at(j),probe=check)
    print("checked",N)

def review(job):
    from studio_screening import inspect,fingerprint
    from leg_cut import frame
    movie=ROOT/"deliveries/modules/05-boards.mp4"
    src=WORK/job
    if json.loads((src/"cards_readback.json").read_text("utf8"))["mp4"]!=fingerprint(movie):raise ValueError("stale")
    def draw(raw,i):return frame(raw,moment(i/FPS),draw=lettering)
    inspect(movie,N,FPS,src,TEST+[163,186],src/"signal",draw)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--input",default="signal")
    p.add_argument("--output",default="05-boards.mp4")
    p.add_argument("--proof",type=int,nargs="+")
    p.add_argument("--audio",action="store_true")
    p.add_argument("--review",action="store_true")
    args=p.parse_args()
    if args.job=="layout":
        controls()
    elif args.review:
        review(args.job)
    else:
        if not args.audio:reveal(WORK/args.job/args.input)
        export(args,moment,lettering,soundtrack,N,"cards",FPS)
