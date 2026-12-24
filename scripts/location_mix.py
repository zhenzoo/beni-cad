from pathlib import Path
import sys,math,json,subprocess
import numpy as np
from scipy.io import wavfile
from scipy import signal,ndimage
from beni_audio import FS,ROOT,load,digest,SOURCES,ramp,verify,db,rms,capture
from runner_clock import DATE0,STORY,SIZE,response

END=864
SPAN=slice(DATE0*FS//SIZE,DATE0*FS//SIZE+6*FS)
def sound():
    count=END*FS//SIZE
    t=np.arange(count)/FS
    music=load("spec.wav")
    s=round(12.71*FS)
    dry=music[s:s+count].astype(float)
    dry*=.051/rms(dry)
    dry*=(ramp(t,0,.58)*(1.-ramp(t,END/SIZE-1.38,END/SIZE)))[:,None]
    on=DATE0/SIZE
    duck=ramp(t,on-1.39,on)*(1.-ramp(t,on+6,on+7.9))
    bed=dry*10.**(-16.*duck[:,None]/20.)
    steps,doc=capture(6*FS)
    fx=np.zeros_like(bed)
    rng=np.random.default_rng(20419)
    def click(t0,gain,pitch,balance):
        j=round(t0*FS)
        x=np.arange(10080)/FS
        env=np.minimum(x/.0006,1.)*np.exp(-x/.0166)
        impulse=.62*np.sin(2*np.pi*x*pitch)+.28*np.sin(2*np.pi*x*pitch*2.091)+.13*np.sin(2*np.pi*x*pitch*4.19)
        o=env*(impulse+.403*env*rng.normal(0,1,len(x)))
        fx[j:j+len(x)]+=gain*o[:,None]*np.sqrt([1.-balance,1.+balance])
    for tick,power,pitch in [(103,.052,342),(105,.017,612),(118,.069,911),(121,.037,1337),(248,.021,480),(631,.018,740)]:
        click(tick/SIZE,power,pitch,.21)
    for a,b,lo,hi,gain in [(8,36,148,843,.0032),(119,143,527,5307,.0047),(723,754,127,742,.0061),(756,789,131,788,.0057),(792,819,132,812,.0043)]:
        s=slice(a*FS//SIZE,b*FS//SIZE)
        x=t[s]
        u=SIZE*(x-x[0])/(b-a)
        noise=signal.sosfilt(signal.butter(2,(lo,hi),btype="bandpass",fs=FS,output="sos"),rng.standard_normal(len(x)))
        pulse=30.*u*u*(1.-u)**2
        coil=np.sin(np.cumsum(2.*np.pi*(64.+pulse*117.)/FS))
        fx[s]+=gain*(pulse*(.43*noise/rms(noise)+.28*coil))[:,None]*np.sqrt([.76,1.24])
    out=bed+fx
    out[SPAN]+=steps
    if np.abs(out).max()>.84:raise ValueError("peak")
    target=STORY/"location.wav"
    wavfile.write(target,FS,np.rint(32767.*out).astype("<i2"))
    info=json.loads((SOURCES/"tracks_analysis.json").read_text("utf8"))["spec"]
    meta=dict(music={k:info[k] for k in ["title","url","author"]},steps="https://assets.mixkit.co/active_storage/sfx/1236/1236.wav",license="https://mixkit.co/license/",
       head_foley="synthetic latch, sliding card and turning motor",microphones=doc,audio=digest(target),music_db=db(rms(bed)),fx_db=db(rms(fx)))
    return target,meta,out,(dry[SPAN],bed[SPAN],steps)
def check(movie):
    target,meta,out,parts=sound()
    samples=subprocess.check_output(["ffmpeg","-v","error","-nostdin","-i",str(movie),"-map","0:a:0","-f","f32le","-"])
    decoded=np.frombuffer(samples,"<f4").reshape(-1,2).astype(float)
    n=min(len(decoded),len(out))
    mono=decoded[SPAN].mean(1)-parts[1].mean(1)
    test=verify(decoded[SPAN],*parts)
    bad={}
    for name,sample,predicate in [("missing_steps",parts[1],"audible_steps"),("missed_duck",parts[0]+parts[2],"duck"),("reversed_steps",parts[1]+parts[2][::-1],"approach")]:
        bad[name]=not verify(sample,*parts)["checks"][predicate]
    path=json.loads((STORY/"run.json").read_text("utf8"))
    route=path["acoustics"]
    events=np.asarray(route["peak_s"])
    def match(signal):
        peaks=response(signal)
        return np.abs(peaks[:,None]-events[None,:]).min(0)
    true=match(mono)
    shift=match(np.roll(mono,FS//SIZE))
    report=dict(**meta,actual=digest(movie),reconstructed=test,negatives=bad,master_db=db(rms(out)),peak_db=db(np.abs(decoded).max()),error_db=db(rms(out[:n]-decoded[:n]),rms(out[:n])),
       mismatch_ms=(1000.*true).tolist(),shifted_ms=(1000.*shift).tolist(),length_samples=len(decoded))
    print("audio",test,report["error_db"],report["mismatch_ms"],report["shifted_ms"],bad,flush=True)
    if not all(test["checks"].values()) or not all(bad.values()) or true.max()>.01 or shift.max()<.031 or abs(len(decoded)-len(out))>1024 or report["error_db"]>-18. or report["peak_db"]>-.7:raise RuntimeError("audio check")
    (STORY/"sound_readback.json").write_text(json.dumps(report,ensure_ascii=False,indent=1),"utf8")

if __name__=="__main__":
    target,meta,out,_=sound()
    if len(sys.argv)>1:check(Path(sys.argv[1]))
    else:
        print("mix",target,len(out)/FS,db(rms(out)),flush=True)
        path=STORY/"location.m4a"
        subprocess.run(["ffmpeg","-v","error","-nostdin","-y","-i",str(target),"-c:a","aac","-b:a","288k",str(path)],check=True)
        check(path)
