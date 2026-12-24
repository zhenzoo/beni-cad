from pathlib import Path
import sys,numpy as np,math,subprocess,json
from scipy import signal
from scipy.io import wavfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from assembly_director import FPS,DURATION,START,SETS,view
from assembly_sources import AS_BUILT,sha,dump,get
from beni_audio import SOURCES,FS,load,db,rms,ramp

BASE=AS_BUILT/"assembly_film"
def excerpt(seconds,beats,minimum=5.):
    bed=load("spec.wav")
    n=round(FS*seconds)
    env=bed[:len(bed)//480*480].mean(1).reshape((-1,480))
    lo=signal.sosfilt(signal.butter(2,146,fs=FS,output="sos"),env.ravel()).reshape((-1,480))
    gate=np.log(.01+np.sqrt((lo**2).mean(1)))
    atk=np.maximum(gate[3:]-gate[:-3],0.)
    atk=np.convolve(atk,[.18,.4,.68,.83,.93,1.,.93,.83,.68,.4,.18],mode="same")
    starts=np.arange(round(minimum*100),int((len(bed)-n)/480)-4)
    w=np.zeros_like(starts,"f8")
    for t0,g in beats:
        w+=atk[starts+round(t0*100)]*g
    origin=int(starts[np.argmax(w)]*480)
    t=np.arange(n)/FS
    x=bed[origin:origin+n].astype("f8")
    return x,t,origin/FS

class Foley:
    def __init__(self,n,seed=6214):
        self.rng=np.random.default_rng(seed)
        self.layers=np.zeros((n,2))
        self.events=[]
    def texture(self,n,freq):
        z=signal.sosfilt(signal.butter(2,freq,"bandpass",fs=FS,output="sos"),self.rng.standard_normal(n))
        return z/rms(z)
    def add(self,src,at,pan,name):
        j=round(at*FS)
        k=min(len(src),len(self.layers)-j)
        if k<=0:raise ValueError((at,name))
        width=np.broadcast_to(pan,(len(src),))[:k]*.72
        self.layers[j:j+k]+=src[:k,None]*np.sqrt(np.stack([1.-width,1.+width],1))
        self.events.append(dict(name=name,time=at,length_s=k/FS))
    def click(self,at,pos,gain,pitch=730.,size=.03,metal=.5):
        x=np.arange(round(FS*size*8))/FS
        m=ramp(x,0.,.0013)
        grain=self.texture(len(x),(1550,7280))
        note=np.sin(math.tau*pitch*(x-.33*x*x))*.37+np.sin(math.tau*2.74*pitch*x)*.13*metal
        snap=grain*np.exp(-x/(size*.24))*.28
        body=np.sin(math.tau*(pitch*.38*x-72*x*x))*.63*np.exp(-x/(size*.7))
        self.add(gain*(snap+note*np.exp(-x/size)+body)*m,at,pos,"detent")
    def glide(self,start,end,source,sink,level,band=(134,913),rub=.17):
        t=np.arange(round(FS*(end-start)))/FS
        phase=t/(end-start)
        speed=np.sin(np.pi*phase)**1.8
        noise=self.texture(len(t),band)
        hum=np.sin(np.cumsum(2.*np.pi*(46.+72.*speed)/FS))
        src=.75*noise+.22*hum+rub*self.texture(len(t),(1800,4160))
        self.add(level*speed*src,start,(1-phase)*source+phase*sink,"travel")
def build():
    seconds=DURATION/FPS
    cues=[(50,1.),(115,.6),(145,.45),(190,1.),(245,.8),(295,1.5),(376,.86),(417,.6),(495,1.),(567,.9),(606,1.4),(664,1.5)]
    track,t,origin=excerpt(seconds,[(n/FPS,w) for n,w in cues])
    gain=.064*ramp(t,0.,.41)*(1.-ramp(t,seconds-1.58,seconds))
    bed=track*(gain/rms(track))[:,None]
    fx=Foley(len(bed))
    Q=lambda a:a/FPS
    fx.click(Q(68),.21,.151,684.,.027)
    fx.click(Q(69),-.18,.111,789.,.022)
    fx.glide(Q(69),Q(110),.2,-.42,.027,(138,712),.24)
    fx.click(Q(98),-.28,.087,422.,.036,.2)
    fx.glide(Q(112),Q(146),.11,-.18,.021,(234,1342))
    for f in [119.1,120.9,122.4,124.8]:
        fx.click(Q(f),-.2,.041,947.,.024,.93)
    fx.click(Q(165),.13,.128,1207.,.017)
    fx.click(Q(169),.15,.102,1404.,.019)
    fx.glide(Q(173),Q(193),-.13,.43,.014,(118,527))
    fx.glide(Q(188),Q(240),0.,.73,.027)
    fx.glide(Q(191),Q(242),0.,-.72,.023,(226,1222))
    fx.click(Q(206),.45,.086,636.,.031)
    fx.click(Q(207),-.47,.087,650.,.029)
    fx.glide(Q(241),Q(291),.08,.45,.025,(255,1555))
    fx.click(Q(257),.35,.071,896.,.02)
    fx.glide(Q(288),Q(309),-.41,.26,.042,(75,475))
    fx.glide(Q(368),Q(387),-.61,.66,.037,(140,1366),.35)
    for i in [417,450,495,531,567]:
        fx.glide(Q(i-4),Q(i+5),-.29,.18,.014,(215,734))
    fx.glide(Q(608),Q(658),.77,-.18,.043,(63,617))
    fx.glide(Q(620),Q(650),-.73,.29,.025,(207,914))
    for i,pan,v,h in [(623,.17,.08,959),(635,-.33,.09,654),(639,.41,.07,679),(648,-.01,.135,430),(661,-.23,.144,386),(663,.06,.21,219)]:
        fx.click(Q(i),pan,v,h,.037,.41)
    effects=fx.layers
    mix=bed+effects
    gain=min(.76/np.abs(mix).max(),1.)
    mix*=gain
    if np.any(~np.isfinite(mix)) or np.abs(mix).max()>=.94:raise ValueError("audio level")
    target=BASE/"inside.wav"
    wavfile.write(target,FS,np.rint(mix*32767).astype("<i2"))
    data=get(SOURCES/"tracks_analysis.json")["spec"]
    props=dict(sha=sha(target),music=data["title"],artist=data["author"],source=data["url"],file=sha(SOURCES/"spec.wav"),in_s=origin,seconds=seconds,rate=FS,music_rms_db=db(rms(bed)),transients_rms_db=db(rms(effects)),rms_db=db(rms(mix)),peak_db=db(np.max(np.abs(mix))),events=fx.events)
    dump(BASE/"sound.json",props)
    print(props["seconds"],props["music"],origin,props["music_rms_db"],props["transients_rms_db"],props["peak_db"])
def decoded(movie):
    wav=BASE/"inside.wav"
    f=get(BASE/"sound.json")
    assert f["sha"]==sha(wav)
    fs,d=wavfile.read(wav)
    raw=d.astype("f4")/32768.
    b=subprocess.check_output(["ffmpeg","-loglevel","error","-i",str(movie),"-map","0:a:0","-f","f32le","-ac","2","-ar",str(FS),"pipe:1"])
    q=np.frombuffer(b,dtype="<f4").reshape((-1,2))
    if not 0<=len(q)-len(raw)<1024 or fs!=FS:raise ValueError((q.shape,d.shape))
    q=q[:len(raw)]
    snr=db(rms(raw),rms(q-raw))
    level=db(np.max(np.abs(q)))
    if snr<21 or level>-.8:raise ValueError((snr,level))
    dump(BASE/"sound_readback.json",dict(difference_db=-snr,peak_db=level,sha=sha(movie),seconds=len(q)/FS))
    print("Decoded",len(q),snr,level,flush=True)

if __name__=="__main__":build()
