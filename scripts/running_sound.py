import sys,math,json,subprocess
from pathlib import Path
import numpy as np
from scipy import signal,ndimage
from scipy.io import wavfile
from beni_audio import ROOT,FS,SOURCES,load,digest,db,rms,ramp
TAPE=ROOT/"deliveries/video1_frames/engineering/running01"
def meta(key):return json.loads((TAPE/(key+".json")).read_text("utf8"))
def session():
    doc=meta("timeline")
    rows=doc["rows"]
    rate=doc["fps"]
    length=len(rows)*FS//rate
    if length*rate!=len(rows)*FS:raise ValueError("clock")
    pos=np.arange(length,dtype="f8")*rate/FS
    source=load("spec.wav")
    seed=round(FS*41.705)
    dry=source[seed:seed+length].astype(float)
    dry*=.051/rms(dry)
    gate=ramp(pos,0.,18.)*(1.-ramp(pos,447.,480.))
    duck=np.maximum.reduce([ramp(pos,a,b)*(1.-ramp(pos,c,d)) for a,b,c,d in [(10,19,38,56),(125,134,145,153),(163,175,227,240),(307,317,352,363),(380,390,410,425)]])
    bed=dry*(gate*.94*10.**(-8.6*duck/20.))[:,None]
    effects=np.zeros_like(bed)
    rng=np.random.default_rng(3040905)
    def grain(n,lo,hi):
        w=signal.sosfilt(signal.butter(3,[lo,hi],fs=FS,output="sos",btype="bandpass"),rng.standard_normal(n))
        return w/rms(w)
    def add(first,channel,pan=.0,echo=.082):
        j=round(first*FS/rate)
        if j<0:raise ValueError(first)
        g=np.sqrt([1.-pan,1.+pan])
        for delay,scale in [(0,1.),(422,echo),(879,echo*.47),(1174,echo*.27),(1920,echo*.15)]:
            n=min(len(channel),length-j-delay)
            if n>0:effects[j+delay:j+delay+n,:]+=channel[:n,None]*(scale*(g[::-1] if delay else g))
    accents=[]
    def impact(frame,pitch,level,material="tire",pan=.13):
        z=np.arange(round(.38*FS))/FS
        decay=.041 if material=="tire" else .023
        f=pitch*(z+.006*(1.-np.exp(-z/.012)))
        env=(1.-np.exp(-z/.00055))*np.exp(-z/decay)
        hard=.29 if material=="latch" else .114
        thump=.65*np.sin(math.tau*f)+.26*np.sin(math.tau*1.637*f)+.13*np.sin(math.tau*3.55*f)
        y=env*thump+hard*env**2*grain(len(z),455,4800)+.24*env*grain(len(z),114,380)
        add(frame,level*y,pan)
        accents.append((frame,material,pitch))
    def rush(a,b,low,upper,amount,pan):
        n=round((b-a)*FS/rate)
        u=np.linspace(0,1,n)
        fog=grain(n,low,upper)
        effect=np.sin(np.pi*u)**2*(.73*fog+.15*grain(n,1300,4100))
        add(a,amount*effect,pan)
    grid=np.arange(len(rows))
    for a,b in [(0,64),(64,91),(91,120),(120,157),(157,247),(247,363),(363,442),(442,480)]:
        q=np.stack([r["q"] for r in rows[a:b]])
        theta=np.array([r["head"] for r in rows[a:b]])
        ang=np.gradient(q[:,3:5],axis=0)*rate
        rate0=np.abs(ang[:,0])+.66*np.abs(ang[:,1])+np.abs(np.gradient(theta))*rate
        j=slice(a*FS//rate,b*FS//rate)
        X=pos[j]-a
        key=grid[:b-a]
        m=np.interp(X,key,ndimage.gaussian_filter1d(rate0,.6))
        rot=np.abs(np.gradient(np.array([float(np.mean(r["spin"])) for r in rows[a:b]]))*rate)
        drive=np.interp(X,key,rot)
        gain=np.clip((m/8.)**.65,0.,1.4)
        skin=np.interp(X,key,[float(min(r["bottom"])<.2) for r in rows[a:b]])
        level=np.clip(drive*.04/8.,0.,1.)**.55*skin
        phase=np.cumsum(math.tau*(113.+np.minimum(1.,m/9.)*402.)/FS)
        servo=gain*(.0091*grain(len(X),384,1846)+.008*np.sin(phase)+.0038*np.sin(2.006*phase))
        lane=np.cumsum(drive*52./FS)
        rub=level*(.0195*grain(len(X),133,587)+.0062*grain(len(X),812,4766)+.0083*np.sin(lane))
        change=ramp(X,0.,1.6)*(1.-ramp(X,b-a-1.36,b-a))
        add(a,(servo+rub)*change,.13)
    up=meta("contact03u")
    recovery=meta("contact03b")
    impact(12.35,361.,.105,"latch")
    impact(12.+up["events"][1]["time"]*rate,128.,.177)
    impact(47.,247.,.057,"latch")
    for key,f,k in [("eco05_trace",138,.84),("take20_trace",176,1.)]:
        ticks=meta(key)["time_s"]
        step=f+(ticks["lift"]-ticks["wheel_apex"])*rate
        land=(227 if f==176 else f)+(ticks["land"]-ticks["wheel_apex"])*rate
        impact(step-1.23,232.,.155*k,"latch")
        rush(step-2.,step+4.,142,1115,.021*k,.08)
        impact(land,84.,.358*k)
        impact(land+1.56,185.,.116*k,"latch")
    rush(61.,68.,213,2174,.017,-.06)
    rush(89.,95.,507,1911,.008,.22)
    rush(172.,182.,122,902,.019,.22)
    rush(182.,224.,115,379,.0059,-.25)
    rush(221.,232.,123,1410,.012,.26)
    rush(308.,321.,100,797,.024,.04)
    rush(318.,352.,170,483,.0059,-.13)
    rush(352.,364.,181,1891,.027,.33)
    impact(374+rate*recovery["events"][1]["time"],127.,.182,"lid",-.13)
    impact(374+rate*.675,172.,.242,"lid",-.15)
    impact(374+rate*.781,216.,.094,"latch",-.18)
    impact(374+rate*recovery["events"][2]["time"],103.,.31)
    impact(414.,206.,.12,"latch",.23)
    impact(427.,327.,.045,"latch",.18)
    fx=effects*gate[:,None]
    out=bed+fx
    if np.max(np.abs(out))>.824:raise ValueError(("clip",np.max(np.abs(out))))
    info=json.loads((SOURCES/"tracks_analysis.json").read_text("utf8"))["spec"]
    report=dict(fps=rate,events=accents,clock=digest(TAPE/"timeline.json"),music={k:info[k] for k in ("title","author","url")},license="https://mixkit.co/license/",mix_hash=digest(SOURCES/"spec.wav"),start_samples=seed,bed_db=db(rms(bed)),foley_db=db(rms(fx)),peak=db(np.max(np.abs(out))),sound_source="Simulated tread, actuator harmonics and ground contact. Timing uses video clock and CAD motion solver.")
    return out,bed,fx,report
def sound():
    out,bed,fx,data=session()
    path=TAPE/"motion.wav"
    wavfile.write(path,FS,np.rint(32767.*out).astype("<i2"))
    data["wav"]=digest(path)
    (TAPE/"motion_mix.json").write_text(json.dumps(data,ensure_ascii=False,indent=1),"utf8")
    return path,data
def readback(movie):
    y,b,x,data=session()
    raw=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-i",str(movie),"-map","0:a:0","-ar",str(FS),"-f","f32le","-"])
    buf=np.frombuffer(raw,"<f4").reshape(-1,2)
    n=min(len(buf),len(y))
    def check(a):
        s=a[:n].mean(1)-b[:n].mean(1)
        r=x[:n].mean(1)
        corr=signal.correlate(s,r,mode="full",method="fft")/n/max(rms(s)*rms(r),1.e-10)
        offset=int(np.argmax(corr)-n+1)
        peaks=[]
        for frame,name,hz in data["events"]:
            j=round(frame/data["fps"]*FS)
            w=slice(j,j+round(.033*FS))
            peaks.append(float(np.mean(r[w]*s[w])/max(rms(r[w])*rms(s[w]),1.e-10)))
        return dict(offset_ms=offset*1000/FS,correlation=float(np.max(corr)),impact_corr_min=min(peaks))
    actual=check(buf)
    muted=check(b)
    drift=check(np.roll(x,FS//data["fps"],axis=0)+b)
    info=dict(movie=digest(movie),output=actual,mute=muted,shift=drift,decoded_peak_db=db(np.max(np.abs(buf))),duration_error_samples=len(buf)-len(y),relative_error_db=db(rms(buf[:n]-y[:n]),rms(y[:n])))
    (TAPE/"motion_readback.json").write_text(json.dumps(info,indent=1),"utf8")
    print("audio",info,flush=True)
    if abs(actual["offset_ms"])>.5 or actual["correlation"]<.94 or actual["impact_corr_min"]<.79 or muted["correlation"]>.05 or drift["offset_ms"]<41. or abs(len(buf)-len(y))>1024 or info["decoded_peak_db"]>-.7 or info["relative_error_db"]>-18.:raise ValueError("sync")
if __name__=="__main__":
    path,info=sound()
    print(info["bed_db"],info["foley_db"],info["peak"],flush=True)
    if len(sys.argv)>1:readback(Path(sys.argv[1]))
    else:
        enc=TAPE/"motion.m4a"
        subprocess.run(["ffmpeg","-v","error","-nostdin","-y","-i",str(path),"-c:a","aac","-b:a","288k",str(enc)],check=True)
        readback(enc)
