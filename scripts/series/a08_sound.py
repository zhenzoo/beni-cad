from pathlib import Path
import sys,subprocess
import numpy as np
from scipy import signal
import score
import voice_line
from stage_mesh import WORK,FPS,digest,read,ensure,dump,ROOT
from exhibits import DATA,payload

SR=score.SR
STARTS=np.array([281.5,294.5,307.5])
INTERVAL=3.14
REPEATS=2


def excitation():
    t=np.arange(SR*2)/SR
    rng=np.random.default_rng(2212)
    dry=np.zeros_like(t)
    for start,d,amp in ((.22,.21,.84),(.54,.16,.65),(.83,.81,.46)):
        y=rng.normal(size=len(t))
        u=np.maximum(0.,t-start)
        win=(u>0.)*(1.-np.exp(-u*1080.))*np.exp(-7.*u/d)
        if d>.6:
            win=np.sin(np.pi*np.clip(u/d,0.,1.))**2
        x=signal.sosfilt(signal.butter(3,[380,15100],fs=SR,btype="bandpass",output="sos"),y)
        dry+=amp*win*(x*.29+signal.sosfilt(signal.butter(2,3100,fs=SR,output="sos"),x)*.79)
    dry*=signal.windows.tukey(len(t),alpha=.17)
    return dry/score.rms(dry)


def measure(x):
    spectrum=abs(np.fft.rfft(x))
    f=np.fft.rfftfreq(len(x),1./SR)
    levels=[]
    for fc in (1500.,9190.,13240.):
        mask=abs(f-fc)<165.
        levels.append(10*np.log10(np.mean(spectrum[mask]**2)+1.e-20))
    return np.array(levels)


def reactions():
    raw=excitation()
    norm=measure(raw)
    grid=np.fft.rfftfreq(len(raw),1./SR)
    old=read(DATA/"microphone.json")
    new=read(ROOT/"web/assets/models/checks/aperture.json")["units"][0]
    measured=np.load(payload("senses","sound.npz"))
    stages=[]
    amps=[]
    cues=(("before",old,180.,.0013,0.),("cropped",old,180.,.0013,2.5),("channels",new,520.,.00186,0.))
    x=np.fft.rfft(raw)
    for name,input_data,r,mass,cut in cues:
        profile=voice_line.retrieve(input_data)
        response=voice_line.calc(profile,np.maximum(.5,grid),.075,r,mass,cut)
        spectrum=voice_line.level(response)
        target=measured[name] if name!="channels" else measured[name][0]
        ensure(abs(spectrum[(2.*measured["hz"]).astype(int)]-target).max()<1.e-7,"source response")
        pressure=np.fft.irfft(x*response,n=len(raw))
        pressure*=signal.windows.tukey(len(raw),alpha=.12)
        amps.append(measure(pressure)-norm)
        stages.append(pressure)
    gain=np.asarray(amps)
    ensure(gain[0,1]>16. and gain[1,2]>16. and gain[2,1]<6. and gain[2,2]<6.,gain)
    y=np.array(stages)
    y*=min(.239/abs(y).max(),.024/score.rms(y))
    return y,gain


def intervals(cut):
    for j,base in enumerate(STARTS):
        for n in range(REPEATS):
            yield j,round(SR*(cut+base+n*INTERVAL))


def test(samples,head_sec,track):
    phases=[]
    levels=[]
    for j,i in intervals(head_sec):
        mono=samples[i:i+track.shape[1]].mean(1)
        v=track[j]
        corr=float(np.dot(mono,v)/max(1.e-18,np.linalg.norm(v)*np.linalg.norm(mono)))
        phases.append(corr)
        levels.append(measure(mono))
    cells=np.mean(np.array(levels).reshape((3,REPEATS,3)),axis=1)
    rel=cells-cells[:,0,None]
    contrast=np.array([rel[0,1]-rel[2,1],rel[1,2]-rel[2,2]])
    if not min(contrast)>10.:
        raise ValueError("peak contrast",contrast.tolist())
    if not min(phases)>.33:
        raise ValueError("correlation",phases)
    return dict(min_similarity=min(phases),correlations=phases,relative_peak_change_dB=contrast.tolist())


def score_mix(d,tag):
    meta=read(d/"stamp.json")
    ensure(meta["code"]=="A08" and meta["head"]==132,"episode")
    source=d/tag
    source.mkdir()
    audio,gains=reactions()
    mix=score.bed(meta["frames"]/FPS,8,meta["cues"])
    for j,i in intervals(meta["head"]/FPS):
        sec=audio[j]
        n=len(sec)
        fade=round(.35*SR)
        gain=np.hanning(fade*4)
        envelope=np.ones(n+2*fade)
        envelope[:fade]=gain[::2][:fade]
        envelope[-fade:]=gain[::2][fade:]
        mix[i-fade:i+n+fade]*=(1.-.865*envelope[:,None])
        mix[i:i+n]+=sec[:,None]
    stamp=test(mix,meta["head"]/FPS,audio)
    level=score.write(source/"score.wav",mix)
    dump(source/"audio.json",dict(score=digest(Path(score.__file__)),filters=digest(Path(__file__)),
         source=digest(payload("senses","sound.npz")),peaks=gains.tolist(),cues=STARTS.tolist(),samples=stamp,wav=level))
    print(gains,stamp,flush=True)


def decoded(d,tag):
    record=read(d/"stamp.json")
    name=d/tag/(record["slug"]+".mp4")
    cmd=["ffmpeg","-nostdin","-v","error","-xerror","-i",str(name),"-vn","-f","s16le","-"]
    x=np.frombuffer(subprocess.check_output(cmd),"<i2").reshape((-1,2))
    audio,_=reactions()
    cut=record["head"]/FPS
    proof=test(x,cut,audio)
    n=audio.shape[1]
    probe=x.copy()
    refusals={}
    for reason in ("correlation","peak contrast"):
        for j,i in intervals(cut):
            if reason=="correlation":
                probe[i:i+n]=-x[i:i+n]
            else:
                probe[i:i+n]=x[i+round((STARTS[2]-STARTS[j])*SR):i+round((STARTS[2]-STARTS[j])*SR)+n]
        ensure(not np.array_equal(probe,x),"mutation")
        try:
            test(probe,cut,audio)
        except ValueError as exc:
            if len(exc.args)!=2 or exc.args[0]!=reason:
                raise
            refusals[reason]=exc.args[1]
        else:
            raise ValueError("missed negative",reason)
    dump(d/tag/"demo.json",dict(file=digest(name),**proof,rejected=refusals,model=read(d/tag/"audio.json")))
    print(proof,flush=True)


if __name__=="__main__":
    d=WORK/"takes"/sys.argv[1]
    if "--review" in sys.argv:
        decoded(d,sys.argv[2])
    else:
        score_mix(d,sys.argv[2])
