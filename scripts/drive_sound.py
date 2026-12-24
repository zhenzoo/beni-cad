import sys
from pathlib import Path
import json
import subprocess
import numpy as np
from scipy.io import wavfile
from scipy import signal
from beni_audio import ROOT,SOURCES,FS,db,digest,load,ramp,rms
sys.path.insert(0,str(ROOT/"blender"))
from drive_camera import DURATION,frame_at
from kinematics import DRIVE
from optic_camera import WORK


def score(duration,offset=0.,gain=.060):
    n=round(FS*duration)
    t=np.arange(n)/FS
    source=load("spec.wav")
    start=round(offset*FS)
    bed=source[start:start+n].astype(float)
    if len(bed)!=n:
        raise ValueError("Music excerpt longer than track")
    fade=ramp(t,0,.38)*(1-ramp(t,duration-1.4,duration))
    return t,bed*(gain/rms(bed))*fade[:,None]


def motion_sound(t,frames,step):
    rng=np.random.default_rng(713)
    time=np.arange(len(frames))*step
    def speed(samples):
        return np.interp(t,time,np.abs(np.gradient(samples,time)))
    def pan(mono,x):
        return mono[:,None]*np.sqrt(np.column_stack([.5-.4*x,.5+.4*x]))
    def noise(lo,hi):
        sos=signal.butter(3,[lo,hi],fs=FS,btype="bandpass",output="sos")
        dry=signal.sosfilt(sos,rng.standard_normal(len(t)))
        return dry/rms(dry)
    def click(start,pitch,duration):
        u=np.maximum(t-start,0.)
        force=(1.-np.exp(-1100.*u))*np.exp(-u/duration)
        tone=np.sin(2*np.pi*pitch*u)+.29*np.sin(2*np.pi*2.81*pitch*u)
        return force*(.48*tone+.7*noise(450,2440))
    def glide(rate,amount):
        phase=np.cumsum(2*np.pi*(129.+rate*72.))/FS
        w=np.clip(rate/amount,0.,1.)
        return w**1.3*(.47*noise(122,759)+.43*np.sin(phase)+.17*np.sin(phase*3.03))
    ta=speed([f.hip*DRIVE.ratio for f in frames])
    tb=speed([f.state.theta for f in frames])
    tc=speed([f.state.compression for f in frames])
    gear=.026*glide(ta,3.45)*ramp(t,.8,2.)
    motor=.023*glide(tb,2.35)
    meshpos=np.interp(t,time,[DRIVE.travel(f.hip)/DRIVE.pitch for f in frames])
    envelope=(.5+.5*np.cos(meshpos*2*np.pi))**9
    gear+=envelope*noise(680,2300)*.006*ta/3.16
    spring=.016*noise(277,1392)*np.clip(tc/12.,0.,1.)
    out=pan(gear,.4)+pan(motor,-.13)+pan(spring,.07)
    for start,sweep,gain in [(4.85,.128,.013),(7.28,.159,.009),(10.69,.197,.016),(13.69,.081,.005),(18.94,.235,.013)]:
        whoosh=noise(120,580)*np.exp(-((t-start)/sweep)**2)
        out+=pan(whoosh*gain,.58*np.tanh((t-start)*6.))
    for start,x,pitch,gain,decay in [(1.38,.4,258,.025,.037),(7.96,.0,353,.017,.041),(13.71,-.15,434,.013,.038),(15.50,.0,136,.034,.063),(18.54,.32,306,.017,.036),(19.48,.3,178,.037,.061)]:
        out+=pan(click(start,pitch,decay)*gain,x)
    return out


def run(job,check=None):
    path=WORK/job
    t,bed=score(DURATION)
    keys=[frame_at(x/120.) for x in range(round(DURATION*120)+1)]
    effects=motion_sound(t,keys,1./120.)
    mix=bed+effects
    scale=min(1.,.80/np.max(np.abs(mix)))
    mix*=scale
    filename=path/"drive.wav"
    if not check:
        wavfile.write(filename,FS,np.rint(mix*32767.).astype("<i2"))
        rate,y=wavfile.read(filename)
        y=y.astype(float)/32768.
        if rate!=FS:
            raise RuntimeError("Wrong clock")
    else:
        z=subprocess.check_output(["ffmpeg","-v","error","-i",str(check),"-map","0:a:0","-f","f32le","-"])
        y=np.frombuffer(z,"<f4").reshape(-1,2)
    spec=json.loads((SOURCES/"tracks_analysis.json").read_text("utf8"))["spec"]
    n=min(len(y),len(mix))
    metrics=dict(peak=db(np.abs(y).max()),rms=db(rms(y)),duration_s=len(y)/FS,effects_db=db(rms(effects)),
        relative_error_db=db(rms(y[:n]-mix[:n]),rms(mix[:n])),bed_db=db(rms(bed)),sample_rate=FS)
    info=dict(source={k:spec[k] for k in ("title","author","url")},licence="https://mixkit.co/license/",
        source_sha256=digest(SOURCES/"spec.wav"),mix_sha256=digest(filename),
        effects=["simulated drive","belt pitch","sleeve sliding","editorial transitions"],readback=metrics)
    print(metrics)
    if abs(len(y)-len(mix))>1024 or metrics["relative_error_db"]>-18 or metrics["peak"]>-.55 or not -28<metrics["rms"]<-20:
        raise RuntimeError("Mix readback")
    if check:
        info["clip_sha256"]=digest(Path(check))
    (path/("decoded_audio.json" if check else "audio.json")).write_text(json.dumps(info,indent=1,ensure_ascii=False),encoding="utf8")


if __name__=="__main__":
    run(*sys.argv[1:])
