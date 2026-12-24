import sys
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.io import wavfile
import feature_mix as source
from film_edition import FILM,MAP,MARK,START_FIELD,LENGTH,DATA,SHOTS,ROOT,RATE,stamp,get,sha
from film_paths import original
from beni_audio import FS,load,ramp,db,rms,verify
from assembly_sources import dump

STEP = FS//RATE
COUNT = LENGTH*STEP
LISTEN = slice(START_FIELD*STEP,MARK["listen"]*STEP)
BREAKS = np.array([i*STEP for i in range(1,len(MAP)) if MAP[i]-MAP[i-1]!=1])


def retime(f):
    n = int(f)
    return MAP[n]+(f-n)


def bed():
    song = load("spec.wav").astype("f4")
    info = get(DATA/"sound.json")
    start = round(info["in_s"]*FS)
    join = round(44.8*FS)-start
    span = round(1.8605*FS)
    back = round(35.35*FS)
    old = song[start+join:start+join+span].mean(1)
    scan = start+join-back
    new = song[scan-240:scan+span+240].mean(1)
    alignment = signal.correlate(new,old,mode="valid",method="fft")
    back += 240-int(np.argmax(alignment))
    next_block = song[start+join-back:start+COUNT-back]
    part = song[start:start+join+span]
    b = next_block[:span]
    corr = float(np.corrcoef(part[-span:].ravel(),b.ravel())[0,1])
    if corr<.25 or len(next_block)!=COUNT-join:
        raise ValueError(("musical join",corr))
    k = ramp(np.arange(span),0,span-1)[:,None]
    y = (part[-span:]*(1.-k)+b*k)/np.sqrt((1.-k)**2+k*k+2.*corr*k*(1.-k))
    dry = np.vstack((part[:-span],y,next_block[span:])).astype("f4")
    dry *= .056/rms(dry)
    ref = dry[LISTEN].copy()
    u = np.arange(COUNT,dtype="f4")/STEP
    def gate(a,b,c,d):
        return ramp(u,a,b)*(1.-ramp(u,c,d))
    anchors = [stamp("flight",j) for j in get(DATA/"direction.json")["freeze"]]
    if anchors!=list(range(stamp("flight",39),stamp("flight",87))):
        raise ValueError("apex orbit")
    duck = 16.*gate(START_FIELD-34.,START_FIELD,stamp("pdm",43),stamp("isp",21))
    duck += 3.*gate(stamp("pack",12),stamp("pack",25),stamp("pack",35),stamp("supply",6))
    duck += 4.*gate(stamp("pinch",4),stamp("pinch",18),stamp("swap",57),stamp("trail",9))
    duck += 7.2*gate(stamp("dash",85),stamp("dash",100),stamp("dash",146),stamp("dash",159))
    duck += 9.1*gate(stamp("flight",32),anchors[0],anchors[-1],stamp("flight",96))
    duck += 4.*gate(stamp("recover",8),stamp("recover",16),stamp("recover",35),stamp("recover",48))
    dry *= (gate(0.,16.,LENGTH-54.,LENGTH)*10.**(-duck/20.))[:,None]
    return dry,ref,dict(start_s=start/FS,join_s=join/FS,overlap_s=span/FS,lag_s=back/FS,
                        correlation=corr,title=info["music"],artist=info["artist"],source=info["source"])


class Movement(source.Foley):
    def add(self,src,at,pan,name):
        pos = round(at*FS)
        if name in ("detent","shell","rubber","bump","spring"):
            return super().add(src,retime(pos/STEP)/RATE,pan,name)
        last = pos+len(src)
        cuts = [pos,*BREAKS[(BREAKS>pos)&(BREAKS<last)],last]
        for first,end in zip(cuts,cuts[1:]):
            interval = slice(first-pos,end-pos)
            width = pan if np.ndim(pan)==0 else pan[interval]
            clip = src[interval].copy()
            fade = min(len(clip)//2,480)
            if first!=pos and fade:
                clip[:fade] *= ramp(np.arange(fade),0,fade)
            if end!=last and fade:
                clip[-fade:] *= 1.-ramp(np.arange(fade),0,fade)
            super().add(clip,retime(first/STEP)/RATE,width,name)


def field():
    prior,info,contacts = source.location()
    out = np.zeros((COUNT,2),dtype="f4")
    out[LISTEN] = prior[source.LISTEN]
    replay = prior[source.LISTEN.stop:SHOTS["pdm"].start*STEP]
    tail = 7*STEP
    out[LISTEN.stop:LISTEN.stop+tail] = replay[:tail]*(1.-ramp(np.arange(tail),0,tail))[:,None]
    replay[:STEP*2] *= ramp(np.arange(2*STEP),0,STEP*2)[:,None]
    out[MARK["ears"]*STEP:MARK["pdm"]*STEP] = replay
    sample = prior[SHOTS["pdm"].start*STEP:SHOTS["pdm"].end*STEP]
    sample[36*STEP:] *= (1.-ramp(np.arange(len(sample)-36*STEP),0,6*STEP))[:,None]
    out[MARK["pdm"]*STEP:MARK["pdm"]*STEP+len(sample)] = sample
    cast = []
    for mark in contacts:
        j = mark["frame"]-SHOTS["step"].start
        frame = MAP[mark["frame"]]
        rec = original("step",j)
        drift = abs((frame-START_FIELD)/RATE-rec["time"])
        if drift>1.e-6 or FILM[frame].j!=j or FILM[frame].scene!="step":
            raise ValueError(("contact",frame))
        cast.append(dict(mark,source=mark["frame"],frame=frame,ground_mm=rec["ground"]*1000.))
    if len(cast)!=5 or max(abs(r["emitted_error_ms"]) for r in cast)>.5/RATE*1000:
        raise ValueError("gait")
    return out,info,cast


def check_strip(q,dry,quiet,foot):
    play = q[LISTEN]
    report = verify(play,dry,quiet,foot)
    if not all(report["checks"].values()):
        raise ValueError(report)
    controls = {}
    for key,bad in (("audible_steps",quiet),("matches_mix",quiet+np.roll(foot,4*STEP,axis=0)),("duck",dry+foot)):
        rejected = verify(bad,dry,quiet,foot)
        if rejected["checks"][key] or np.array_equal(bad,play):
            raise ValueError(("invalid sound control",key))
        controls[key] = rejected["checks"]
    return dict(voice=report,controls=controls)


def build(folder):
    music,ref,track = bed()
    steps,info,cues = field()
    motions = source.actuators()
    drawn = {(name,j):original(name,j) for name,series in motions.items() for j in range(len(series))}
    source.verify_motors(motions,drawn)
    fx = Movement(COUNT,173367)
    hits = source.roads(fx,motions)
    source.transitions(fx)
    if np.max(abs(fx.layers[LISTEN]))>1.e-7:
        raise ValueError("field occlusion")
    wave = music+steps+fx.layers
    scale = min(1.,.80/np.max(abs(wave)))
    wave *= scale
    ref *= scale
    quiet = music[LISTEN]*scale
    foot = steps[LISTEN]*scale
    audit = check_strip(wave,ref,quiet,foot)
    indices = [stamp("pinch",27),stamp("swap",52.2),stamp("socket",24),stamp("attach",27.6)]
    for at in indices:
        closest = min(abs(r["time"]*RATE-at) for r in fx.events if r["name"]=="detent")
        if closest>.01:
            raise ValueError(("release sync",at,closest))
    folder.mkdir(parents=True,exist_ok=True)
    focus = folder/"voice.npz"
    np.savez(focus,dry=ref,quiet=quiet,foot=foot)
    sources = source.provenance()
    if sources!=get(DATA/"sound.json")["inputs"]:
        raise ValueError("original recording changed")
    program = dict(music=track,voice_sha=sha(focus),mix=sha(Path(__file__)),inputs=sources,
                   rate=FS,samples=len(wave),frames=LENGTH,capture=info["aac_sha"],contacts=cues,
                   motors={k:[MAP[r["frame"]] for r in v] for k,v in motions.items()},
                   hits=[[retime(j),k] for j,k in hits],events=fx.events,detents=indices,
                   level=db(rms(wave)),peak=db(np.max(abs(wave))),field=[START_FIELD,MARK["listen"]],proof=audit)
    dump(folder/"score.json",program)
    print("score",len(wave)/FS,track["correlation"],program["peak"],[c["frame"] for c in cues],audit["voice"],flush=True)
    return wave


def evidence(folder,audio):
    doc = get(folder/"score.json")
    if doc["voice_sha"]!=sha(folder/"voice.npz") or doc["mix"]!=sha(Path(__file__)):
        raise ValueError("changed score")
    with np.load(folder/"voice.npz") as sample:
        audit = check_strip(audio,sample["dry"],sample["quiet"],sample["foot"])
    rate,base = wavfile.read(folder/"print.wav")
    if rate!=FS or len(base)!=COUNT or abs(len(audio)-COUNT)>1024:
        raise ValueError("decoded samples")
    tests = []
    for at in [*doc["detents"],*[p[0] for p in doc["hits"]]]:
        a = round(at*STEP)-500
        segment = base[a:a+3400].mean(axis=1)
        b = audio[a-STEP:a+3400+STEP].mean(axis=1)
        hit = signal.correlate(b,segment,mode="valid")
        width = np.sqrt(np.convolve(b*b,np.ones(len(segment)),mode="valid"))
        corr = hit/(width*np.linalg.norm(segment)+1.e-10)
        shift = int(corr.argmax())-STEP
        if abs(shift)>2 or corr[STEP]<.94 or max(corr[0],corr[-1])>corr[STEP]-.1:
            raise ValueError(("contact offset",at,shift,corr[STEP],corr[0],corr[-1]))
        tests.append([at,shift,float(corr[STEP]),float(corr[0]),float(corr[-1])])
    return dict(audit=audit,alignments=tests,score=sha(folder/"score.json"))


if __name__=="__main__":
    folder = DATA.parent/"rev12"/sys.argv[1]
    if folder.exists():
        raise FileExistsError(folder)
    mix = build(folder)
    wavfile.write(folder/"print.wav",FS,np.rint(mix*32767.).astype("<i2"))
