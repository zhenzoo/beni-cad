import ctypes,hashlib,json,sys,math,subprocess
from pathlib import Path
import numpy as np
from scipy import signal,ndimage
from scipy.io import wavfile
from scipy.fft import next_fast_len,rfft,rfftfreq,irfft
from voice_line import WORK,SPEED,ROOT
from beni_audio import SOURCES,load,rms,ramp,db,digest,FS,MANUAL

FP=48000
SIZE=64
SCLK=FP*SIZE
BUFFER=1024
CYCLE=24
SOURCE="run1236.wav"

def read(p):
    return json.loads(p.read_text("utf8"))
def checksum(data):
    return hashlib.sha256(np.ascontiguousarray(data).view(np.uint8)).hexdigest()
class Sampler:
    def __init__(self,base):
        libfile=base/"pdm.dll"
        if not libfile.exists() or (ROOT/"scripts/voice_pdm.cpp").stat().st_mtime>libfile.stat().st_mtime:
            subprocess.run(["g++","-std=c++17","-O3","-shared","-static-libgcc","-static-libstdc++",str(ROOT/"scripts/voice_pdm.cpp"),"-o",str(libfile)],check=True)
        lib=ctypes.CDLL(str(libfile.resolve()))
        nums=np.ctypeslib.ndpointer(dtype=np.float64,flags="C_CONTIGUOUS")
        bits=np.ctypeslib.ndpointer(dtype=np.uint8,flags="C_CONTIGUOUS")
        index=np.ctypeslib.ndpointer(dtype=np.int32,flags="C_CONTIGUOUS")
        count=ctypes.c_int
        lib.modulate.argtypes=[nums,count,index,bits]
        lib.modulate.restype=count
        lib.demodulate.argtypes=[bits,count,index,nums,count,nums]
        lib.demodulate.restype=count
        self.dllhash=digest(libfile)
        self.lib=lib
        spec=read(base/"digital.json")
        self.table=np.array([r["field"] for r in spec["tails"]],np.int32)
        self.coeff=signal.firwin(1025,15600.,window=("kaiser",8.6),fs=SCLK)
    def strobe(self,wave):
        if not np.isfinite(wave).all() or wave.shape[1]!=3:raise ValueError("channels")
        payload=np.zeros(len(wave)*64,np.uint8)
        flags=self.lib.modulate(np.ascontiguousarray(wave,dtype=np.float64),len(wave),self.table,payload)
        if flags!=sum(1<<i for i in self.table):raise ArithmeticError(flags)
        return payload
    def decode(self,bits,table=None):
        if len(bits)%64:raise ValueError("lost clock")
        y=np.zeros((len(bits)//64,3),np.float64)
        status=self.lib.demodulate(bits,len(y),self.table if table is None else table,self.coeff,len(self.coeff),y)
        if status:raise ArithmeticError(status)
        return y
    def response(self):
        t=np.arange(19200)/FS
        tones=np.array([500,1375,3840])
        y=.0117*np.sin(2*math.pi*t[:,None]*tones)
        burst=self.strobe(y)
        rx=self.decode(burst)
        swap=self.decode(burst,self.table[[1,0,2]])
        miss=burst.copy()
        miss&=5
        loss=self.decode(miss)
        def corr(b):
            return np.corrcoef(np.c_[y[32:-32],b[32:-32]].T)[:3,3:]
        chain=corr(rx)
        if min(np.diag(chain))<.99 or corr(swap)[1,0]<.99 or abs(loss[256:-256,1].mean())<.98:raise AssertionError(chain)
        for test,tab in [(11,self.table),(0,np.array([0,0,2],dtype=np.int32))]:
            if test:
                try:self.decode(burst[:-test])
                except ValueError as e:
                    if str(e)!="lost clock":raise
                else:raise AssertionError("unframed")
            elif self.lib.modulate(y,len(y),tab,np.empty(len(burst),np.uint8))!=-2:raise AssertionError("arbitration")
        return dict(dll=self.dllhash,tones_Hz=tones.tolist(),correlation=chain.tolist(),swapped=corr(swap).tolist(),wire_cut_DC=float(loss[256:-256,1].mean()),
           taps=len(self.coeff),latency_clocks=len(self.coeff)//2,compensated_delay_s=(len(self.coeff)//2)/SCLK)
def mic_shape(ports,inputs,freq):
    size=len(inputs[0])
    for j,(p,u) in enumerate(zip(ports,inputs)):
        n=next_fast_len(size+FS)
        axis=rfftfreq(n,1./FS)
        pressure=np.interp(axis,freq[f"{j}_f"],freq[f"{j}_complex"])
        pressure[0]=1.
        yield irfft(rfft(u,n)*pressure,n)[:size]
def separation(a,b):
    lags=signal.correlation_lags(len(a),len(b))
    score=signal.correlate(a,b,method="fft")
    index=np.argmax(score)
    k=float(lags[index])
    if index>0 and index+1<len(lags):
        u,v,w=score[index-1:index+2]
        k+=.5*(u-w)/(u+w-2.*v)
    return float(k)
def spatial(base,seconds,custom=None,top=.199):
    config=read(base/"aperture.json")
    response=read(base/"response.json")
    assert response["sha256"]==digest(base/"aperture.json")
    units=config["units"]
    xyz=np.array([x["outer_mm"] for x in units])*.001
    span=np.max(np.asarray(config["distances_mm"])*.001)/SPEED
    n=int(round(seconds*FS))
    t=np.arange(n,dtype=np.float64)/FS
    clip=load(SOURCE)
    if clip.ndim==2:clip=clip.mean(1)
    clip=signal.sosfilt(signal.butter(3,[63.,15500.],btype="band",fs=FS,output="sos"),clip)
    if custom is not None:
        clip=custom
        offset=0.
    else:offset=3.04
    if len(clip)<n+round(FS*offset):raise ValueError("duration")
    vel=2.74
    approach=seconds*.806
    span_x=vel*approach
    lateral=-.926
    height=.016
    dist=[]
    pressure=[]
    scene=[]
    for row in xyz:
        h=t.copy()
        for trial in range(4):
            x=span_x-vel*h
            y=lateral+.049*h
            r=np.sqrt((x-row[0])**2+(y-row[1])**2+(row[2]+top-height)**2)
            h=t-r/SPEED
        dist.append(r)
        scene.append(np.stack([x,y,r],1))
        pressure.append(np.interp((offset+h)*FS,np.arange(len(clip)),clip,left=0.,right=0.)/r)
    dist=np.array(dist)
    delay=dist/SPEED
    delta=np.max(np.ptp(delay,axis=0))
    limit=span/(1.-math.sqrt(vel**2+.049**2)/SPEED)
    if not 0.<delta<=limit:raise ArithmeticError(("delay",delta,limit))
    peak=np.max(np.abs(clip[int(offset*FP):int(offset*FP)+n]))
    pressure=np.asarray(pressure)*(.91/peak)
    tone=.00091*np.sin(t*2*np.pi*183.)+.00037*np.sin(t*2*np.pi*366.+.6)
    noise=np.random.default_rng(38162).normal(0.,20.e-6*10**(26./20),size=pressure.shape)
    ext=np.array(list(mic_shape(units,pressure+tone+noise,np.load(base/"response.npz"))))
    captures=signal.sosfilt(signal.butter(1,27.,btype="high",fs=FS,output="sos"),ext,axis=1)
    gain=10**(-41./20)/math.sqrt(2.)
    pwm=np.ascontiguousarray(captures.T*gain)
    delayed=pwm[:,2].copy()
    delayed=np.roll(delayed,32)
    cue=slice(int((approach-.44)*FP),int((approach+.14)*FP))
    d0=separation(pwm[cue,2],pwm[cue,1])
    d1=separation(delayed[cue],pwm[cue,1])
    if abs(d0)>=limit*FP+1. or abs(d1)<=limit*FP+1.:raise ArithmeticError(("phase",d0,d1))
    detail=dict(base_mm=(xyz*1000.).tolist(),source=SOURCE,source_sha=digest(SOURCES/SOURCE),source_window_s=[offset,offset+seconds],peak_at_1m_Pa_assumed=.91,
        differential_us=delta*1.e6,aperture_limit_us=limit*1.e6,closest_m=dist.min(1).tolist(),peak_x_m=span_x,approach_speed=vel,closest_time=approach,
        hypothesis="Illustrative fixed-height rig and uniform approach. Spatial delay with propagation at retarded time. Licensed field recording, no calibrated absolute levels.",
        source_z_m=.016,reference_z_m=top,transducer="T5838 HQ typical 1 kHz -41 dBFS at 94 dB SPL, input noise shape simplified. Not measured on a unit.",
        timing_samples=[d0,d1],stall_limit_seconds=limit)
    return pwm,np.asarray(scene),t,detail
def write_stereo(base,pcm):
    path=base/"capture.wav"
    out=base/"capture.m4a"
    wavfile.write(path,FP,pcm)
    exe=["ffmpeg","-nostdin","-v","error","-y"]
    subprocess.run(exe+["-i",str(path),"-c:a","aac","-b:a","256k","-movflags","+faststart",str(out)],check=True)
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=codec_name,sample_rate,channels,duration_ts,start_time,nb_frames,bit_rate","-of","json",str(out)]))["streams"][0]
    decoded=np.frombuffer(subprocess.check_output(exe+["-i",str(out),"-f","f32le","-"]),np.float32).reshape(-1,2)
    if info["codec_name"]!="aac" or int(info["sample_rate"])!=FP or info["channels"]!=2 or float(info['start_time'])!=0.:raise AssertionError(info)
    if not len(pcm)<=len(decoded)<len(pcm)+1024:raise ValueError("codec span")
    decoded=decoded[:len(pcm)]
    clean=pcm.astype(float)/32768.
    difference=db(rms(decoded-clean),rms(clean))
    lag=separation(decoded.mean(1),clean.mean(1))
    if abs(lag)>.5 or difference>-19.:raise AssertionError(("codec",lag,difference))
    return dict(info=info,error_db=difference,lag_samples=lag,peak=db(abs(decoded).max()),file_sha=digest(out),pcm_sha=digest(path)),decoded

def reduce_noise(pcm):
    q=pcm.copy()
    for f in [183.,366.]:
        b,a=signal.iirnotch(f,22,FP)
        q=signal.lfilter(b,a,q,axis=0)
    return [pcm+gain*(q-pcm) for gain in [0.,.42,.80,.98]]
def recorded(data,internal=False,bluetooth=None,mode=0):
    if bluetooth is not None:return bluetooth
    if not internal:return None
    return reduce_noise(data)[mode]
def live(x):
    return len(x.shape)==2 and x.shape[1]==3 and all(.00000031<rms(c)<.1 and abs(c.mean())<.00008 for c in x.T)
def main(job,seconds,custom=None,top=.199):
    base=WORK/job
    sampler=Sampler(base)
    test=sampler.response()
    u,scene,t,route=spatial(base,seconds,custom,top)
    levels=sampled=sampler.strobe(u)
    out=sampler.decode(levels)
    sl=slice(1200,len(u)-1200)
    voice=signal.sosfilt(signal.butter(5,7100.,fs=FS,output="sos"),out,axis=0)
    baseline=signal.sosfilt(signal.butter(5,7100.,fs=FS,output="sos"),u,axis=0)
    stats=[db(rms(a-b),rms(b)) for a,b in zip(voice[sl].T,baseline[sl].T)]
    print("decode",stats,"levels",np.std(voice,axis=0),"offset",route["timing_samples"],flush=True)
    if max(stats)>-17.:raise ValueError(stats)
    ch=voice[sl]
    assert live(ch) and not live(ch*[1,0,1]) and not live(ch*0)
    off=sampler.strobe(u*[0.,1.,1.])
    muted=sampler.decode(off)
    below=signal.sosfilt(signal.butter(5,7100.,fs=FS,output="sos"),muted,axis=0)
    reject=db(rms(below[sl,0]),rms(ch[:,0]))
    print("blocked",reject,flush=True)
    if reject>-24.:raise AssertionError("seal")
    stereo=np.array([[.63,.15,.22],[.15,.63,.22]])@voice.T
    stereo=stereo.T
    if recorded(stereo) is not None:raise AssertionError("default")
    bt_ref=np.zeros_like(stereo)
    bt_ref[::9251,0]=.053
    if not np.array_equal(recorded(stereo,True,bt_ref),bt_ref):raise ValueError("source choice")
    variants=reduce_noise(stereo)
    tone=np.sin(2*np.pi*183.*t)
    params=[]
    for k,g in enumerate(reduce_noise(tone)):
        gain=db(rms(g[18000:]),rms(tone[18000:]))
        params.append(dict(mode=k,signal_hash=checksum(variants[k]),rejection_db=gain))
    if len(set(q["signal_hash"] for q in params))!=4 or any(a["rejection_db"]<=b["rejection_db"] for a,b in zip(params,params[1:])):raise ValueError("mode")
    rec=recorded(stereo,True,mode=2)
    rise=10.**(np.interp(t,[0.,1.,.64*seconds,seconds],[8.,8.,0.,0.])/20.)
    q=rec*rise[:,None]
    scaled=q*(.732/np.abs(q).max())
    pcm=np.round((32767.*scaled)*((ramp(t,0.,.069)*(1-ramp(t,seconds-.226,seconds)))[:,None])).astype(np.int16)
    transient=np.abs(pcm.astype(float)).max(axis=1)
    report,decoded=write_stereo(base,pcm)
    bands=np.sqrt(np.mean((decoded**2).reshape(-1,FP//4,2),axis=(1,2)))
    onset=db(rms(decoded[len(t)//2:5*len(t)//6]),rms(decoded[:len(t)//3]))
    if onset<6.:raise ValueError(onset)
    scope="Candidate fifth-order PDM simulation at 3.072 MHz with two clock slots per lane. 1025-tap lowpass and 64:1 decimation with delay compensation. T5838 internal modulator, host, gain, 183/366 Hz notch and 3-to-2 mix are illustrative. Bluetooth source selection only, no radio transport or positioning."
    measurements=dict(seconds=seconds,manual=MANUAL,input=route,authority="Beni manual 11.5, E.2, E.4",scope=scope,filter=test,pdm_samples=len(levels),pdm_hash=checksum(levels),
        rejection_db=reject,input_to_lowpass_error_db=stats,profiles=params,approach_db=onset,enabled=True,codec=report,rms=bands.tolist(),transducer_lowpass_Hz=7100.,
        origins={n:digest(base/n) for n in ["digital.json","aperture.json","response.json"]})
    print("clock",len(levels),"onset",onset,"aac",report,"db",[p["rejection_db"] for p in params])
    np.savez_compressed(base/"spatial.npz",path=scene[:,::48],capsule=voice.astype(np.float32),pdm=sampled[:240000],pcm=pcm,decoded=decoded)
    (base/"capture.json").write_text(json.dumps(measurements,indent=1),"utf8")
if __name__=="__main__":main(sys.argv[1],float(sys.argv[2]) if len(sys.argv)>2 else 6.)
