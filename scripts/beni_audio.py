import argparse
import hashlib
import json
import math
import subprocess
import warnings
from pathlib import Path

import numpy as np
from scipy import signal, ndimage
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "assets_audio" / "mixkit"
OUT = ROOT / "deliveries" / "video1_frames" / "presentation"
FS = 48000
MANUAL = "https://cdn.shopify.com/s/files/1/0764/0999/5403/files/Beni_User_Manual_ZH_V1.1.pdf?v=1795408260"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load(name):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", wavfile.WavFileWarning)
        rate, data = wavfile.read(SOURCES / name)
    data = data.astype(np.float32) / (np.iinfo(data.dtype).max + 1)
    if rate != FS:
        g = math.gcd(rate, FS)
        data = signal.resample_poly(data, FS // g, rate // g, axis=0)
    return data


def rms(x):
    return float(np.sqrt(np.mean(np.square(x), dtype=np.float64)))


def db(a, b=1.0):
    return round(20 * math.log10(max(a, 1e-10) / max(b, 1e-10)), 2)


def ramp(t, start, end):
    return .5 - .5 * np.cos(np.pi * np.clip((t-start)/(end-start), 0, 1))


def check_receivers(channels, delays, limit, filtered_db):
    spread=float(np.ptp(delays, axis=0).max())
    return {
        "three_active_channels":len(channels)==3 and all(np.isfinite(c).all() and rms(c)>0 for c in channels),
        "delays_within_baseline":0.<spread<=limit,
        "simulated_filter":filtered_db<-10.
    }


def capture(n,base=ROOT/"deliveries/video1_frames/engineering/ears03"):
    meta=json.loads((base/"capture.json").read_text("utf8"))
    report=meta["input"]
    for k,sha in meta["origins"].items():
        if sha!=digest(base/k):
            raise ValueError("changed acoustic assembly "+k)
    if report["source_sha"]!=digest(SOURCES/report["source"]) or meta["codec"]["file_sha"]!=digest(base/"capture.m4a") or meta["codec"]["pcm_sha"]!=digest(base/"capture.wav"):
        raise ValueError("changed audio source")
    with np.load(base/"spatial.npz") as data:
        channels=data["capsule"].T
        stereo=data["decoded"].copy()
        delay=data["path"][:,:,2]/343.
        rate,pcm=wavfile.read(base/"capture.wav")
        if rate!=FS or not np.array_equal(pcm,data["pcm"]):raise ValueError("stale PCM")
    check=np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-i",str(base/"capture.m4a"),"-f","f32le","-"]),np.float32).reshape(-1,2)
    if not np.array_equal(check[:len(stereo)],stereo):raise ValueError("stale decoder")
    if n!=len(stereo):raise ValueError("retime the picture or regenerate the field recording for this length")
    limit=report["stall_limit_seconds"]
    filtered=meta["profiles"][2]["rejection_db"]
    checks=check_receivers(channels,delay,limit,filtered)
    disconnected=channels.copy()
    disconnected[1]=0.
    negatives={
       "middle_receiver_muted":not check_receivers(disconnected,delay,limit,filtered)["three_active_channels"],
       "zero_spatial_delay":not check_receivers(channels,[delay[0]]*3,limit,filtered)["delays_within_baseline"],
       "bypassed_filter":not check_receivers(channels,delay,limit,0.)["simulated_filter"]
    }
    if not all(checks.values()) or not all(negatives.values()):raise ValueError((checks,negatives))
    details=dict(kind="Three ports, individual transfer functions, simulated 3.072 MHz PDM, decoded 48 kHz stereo AAC",
        input=report,model_checks=checks,negative_controls_detected=negatives,scope=meta["scope"],
        source_seconds=report["source_window_s"],injected_tone_attenuation_db=filtered,
        receiver_rms_dbfs_before_gain=[db(rms(c)) for c in channels],
        manual=MANUAL,master=digest(base/"capture.json"),aac_sha=meta["codec"]["file_sha"],
        unverified=["Beni aperture locations","component IDs","manufacturer algorithm","directional decisions"])
    return stereo,details


def actions(t, args):
    rng = np.random.default_rng(43)
    def texture(lo, hi):
        noise = rng.standard_normal(len(t), dtype=np.float32)
        filtered = signal.sosfilt(signal.butter(2, (lo,hi), "bandpass", fs=FS, output="sos"), noise)
        return (filtered / rms(filtered)).astype(np.float32)
    tread = texture(110,930)
    air = texture(1000,4300)
    speed = ramp(t, args.sprint, args.jump-.8)
    drive = speed * (1 - ramp(t,args.jump+.65,args.jump+1.6))
    angle = np.cumsum((70 + speed * 270) * (2*np.pi/FS), dtype=np.float64)
    rolling = drive * (.021*tread + .006*air + .009*np.sin(angle) + .003*np.sin(2*angle))
    def knock(at, gain):
        elapsed = np.maximum(t-at,0)
        envelope = ramp(elapsed,0,.004) * np.exp(-elapsed/.073)
        return gain * envelope * (np.sin(2*np.pi*(67*elapsed-.5*25*elapsed**2))+.52*tread+.13*air)
    landing = args.jump + .87*(args.fall-args.jump)
    rolling += knock(args.jump+.77,.07) + knock(landing,.21)
    rolling += knock(args.fall+1.21,.14) + knock(args.fall+1.47,.068)
    return rolling.astype(np.float32)


def verify(decoded, dry, bed, steps):
    mono = decoded.mean(axis=1)
    target = steps.mean(axis=1)
    projection = float(np.dot(target,mono) / np.dot(target,target))
    remainder = mono - projection * target
    ref = dry.mean(axis=1)
    actual_drop = db(rms(remainder),rms(ref))
    recovered = mono - bed.mean(axis=1)
    match = db(rms(recovered - target),rms(target))
    result = {
        "projected_footsteps": round(projection,4),
        "music_drop_db": actual_drop,
        "microphone_mix_error_db": match,
        "first_to_late_footsteps_db": db(rms(recovered[len(target)//2:5*len(target)//6]),rms(recovered[:len(target)//3])),
        "peak_dbfs": db(np.max(np.abs(decoded)))
    }
    result["checks"] = {
        "audible_steps": .92 < projection < 1.08,
        "duck": -19 < actual_drop < -12,
        "matches_mix": match < -19,
        "approach": result["first_to_late_footsteps_db"] > 6,
        "headroom": result["peak_dbfs"] < -1
    }
    return result


def main():
    parser = argparse.ArgumentParser()
    for key, default in [("duration",64),("mic-start",11),("mic-end",17),("sprint",47),("jump",53),("fall",59)]:
        parser.add_argument("--"+key, default=default, type=float)
    parser.add_argument("--check-mp4", type=Path)
    args = parser.parse_args()
    if not 0 < args.mic_start < args.mic_end < args.sprint < args.jump < args.fall < args.duration:
        parser.error("Expected ordered events inside the movie")
    n = round(args.duration*FS)
    t = np.arange(n,dtype=np.float32)/FS
    cue = slice(round(args.mic_start*FS),round(args.mic_end*FS))
    music = load("spec.wav")
    if n > len(music):
        music = np.tile(music, (math.ceil(n/len(music)),1))
    dry = music[:n] * (.060/rms(music[:n]))
    dry *= (ramp(t,0,1.1)*(1-ramp(t,args.duration-2,args.duration)))[:,None]
    duck = ramp(t,args.mic_start-1.25,args.mic_start)*(1-ramp(t,args.mic_end,args.mic_end+1.65))
    freeze = ramp(t,args.jump+1,args.jump+1.65)*(1-ramp(t,args.fall-1.55,args.fall-.95))
    bed = dry * (10**((-16*duck - 5*freeze)/20))[:,None]
    steps, report = capture(len(t[cue]))
    effects = actions(t,args)
    mix = bed + effects[:,None]
    mix[cue] += steps
    scale = min(1.,.80/np.max(np.abs(mix)))
    mix *= scale
    steps *= scale
    dry *= scale
    bed *= scale
    OUT.mkdir(parents=True,exist_ok=True)
    path = OUT/"soundtrack.wav"
    if args.check_mp4:
        stream = json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","a:0","-show_entries","stream=sample_rate,channels,codec_name,start_time","-of","json",str(args.check_mp4)]))["streams"][0]
        if int(stream["sample_rate"]) != FS or stream["channels"] != 2 or stream["codec_name"] != "aac":
            raise ValueError(f"Expected AAC stereo at {FS} Hz, got {stream}")
        samples = subprocess.check_output(["ffmpeg","-v","error","-i",str(args.check_mp4),"-map","0:a:0","-f","f32le","-"])
        decoded = np.frombuffer(samples,"<f4").reshape(-1,2)
        rate = FS
    else:
        wavfile.write(path,FS,np.rint(32767*mix).astype("<i2"))
        rate, decoded = wavfile.read(path)
        decoded = decoded.astype(np.float32)/32768
    ref = dry[cue],bed[cue],steps
    readback = verify(decoded[cue],*ref)
    readback["checks"]["duration"] = abs(len(decoded)-n) <= (1024 if args.check_mp4 else 0)
    readback["checks"]["format"] = rate == FS and decoded.shape[1] == 2
    readback["checks"]["full_peak"] = float(np.max(np.abs(decoded))) < .9
    readback["checks"]["receiver_model"] = all(report["model_checks"].values()) and all(report["negative_controls_detected"].values())
    if abs(len(decoded)-n) <= 1024:
        size = min(n,len(decoded))
        readback["full_mix_error_db"] = db(rms(decoded[:size]-mix[:size]),rms(mix[:size]))
        readback["checks"]["full_mix"] = readback["full_mix_error_db"] < -18
    if args.check_mp4:
        readback["stream"] = stream
        readback["checks"]["origin"] = abs(float(stream["start_time"])) < 1/60
    negative = {}
    for name, example, key in [
        ("missing_steps",bed[cue],"audible_steps"),
        ("reversed_approach",bed[cue]+steps[::-1],"approach"),
        ("unattenuated_music",dry[cue]+steps,"duck"),
        ("overload",np.clip(steps*20,-1,1),"headroom")
    ]:
        result = verify(example,*ref)
        negative[name] = {"detected":not result["checks"][key],"metrics":result}
    passed = all(readback["checks"].values()) and all(test["detected"] for test in negative.values())
    print(json.dumps({"readback":readback,"negative":{k:v["detected"] for k,v in negative.items()},"passed":passed}))
    if not args.check_mp4:
        capture_track = np.zeros(math.ceil(n/800)*800,dtype=np.float32)
        capture_track[cue] = steps.mean(axis=1)
        wave = np.sqrt(np.mean(np.square(capture_track.reshape(-1,800)),axis=1))
        tracks = json.loads((SOURCES/"tracks_analysis.json").read_text(encoding="utf-8"))["spec"]
        metadata = {
            "events_seconds":vars(args),
            "sample_rate":rate,"channels":2,"bits":16,"sha256":digest(path),
            "peak_dbfs":db(np.max(np.abs(decoded))),"rms_dbfs":db(rms(decoded)),
            "licence":"https://mixkit.co/license/",
            "usage":"Mixkit Stock Music and Sound Effects Free Licenses for incorporation in video",
            "music":{**{key:tracks[key] for key in ["title","author","url"]},"catalog":"https://mixkit.co/free-stock-music/electronic/","sha256_wav":digest(SOURCES/"spec.wav")},
            "steps":{"title":"Man running in the forest","catalog":"https://mixkit.co/free-sound-effects/footsteps/","url":"https://assets.mixkit.co/active_storage/sfx/1236/1236.wav","sha256":digest(SOURCES/"run1236.wav")},
            "synthesized":["wheel motor","tire noise","takeoff","landing","fall"],
            "microphones":report,
            "wav_readback":readback,"negative_tests":negative,"passed":passed,
            "envelope_60hz":[round(float(v),4) for v in np.sqrt(wave/wave.max())]
        }
        (OUT/"audio.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding="utf-8")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
