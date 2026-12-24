from __future__ import annotations
import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import wave

from scipy.io import wavfile
from stage_mesh import ROOT, HERE, FPS, WIDTH, HEIGHT, read, digest, dump, ensure, np
from encode import DIR, info

HZ=48000
BLOCK=HZ//FPS
HANDLE=10*BLOCK
SOURCE=ROOT/"docs/assets/engineering"
PUBLISHED=ROOT/"deliveries/modules"
FILENAME="A00-engineering-reconstruction.mp4"
TITLES=("Beni · 多地形跟拍轮式机器人","A01 · 八个模组与二十三个纠偏回路","A02 · 从实拍到大腿轮廓",
        "A03 · 传动、弹簧与支承","A04 · 快拆轮与柔性排线","A05 · 电池与配电",
        "A06 · 机身与装配","A07 · 双板堆叠与时序","A08 · 云台、光路与声孔",
        "A09 · 起跳与供电边界","A10 · 越野、碰撞与整机复验","复盘 · 从第一次否决到交付")
TIMEBASE=24000


@dataclass
class Reel:
    src: Path
    wav: Path
    trace: Path
    take: dict
    info: dict
    first: int
    end: int
    at: int
    title: str
    waveid: str

    @property
    def n(self):
        return self.end-self.first

    @property
    def out(self):
        return self.at+self.n

    def item(self):
        return dict(title=self.title,code=self.info["code"],source=self.src.name,sha256=self.info["sha256"],
            take=self.take["take"],audio=self.waveid,start=self.at,stop=self.out,start_s=self.at/FPS,
            first=self.first,end=self.end,frames=self.n)


def load_reels(book,trace=None):
    reels=[]
    extra=set()
    for i in range(11):
        code=f"A{i:02}"
        if i==0:
            d=DIR/book
            meta=read(d/"mix01"/"review.json")
            src=d/"mix01"/meta["name"]
        else:
            meta=read(SOURCE/(code+".json"))
            src=PUBLISHED/meta["name"]
            choices=[]
            for p in sorted((trace or DIR).glob(code+"-*/mix*/review.json")):
                if read(p)["sha256"]==meta["sha256"]:
                    choices.append(p)
            ensure(len(choices)==1,(code,"matching render needed",choices))
            d=choices[0].parents[1]
            ensure(read(choices[0])==meta,"review changed")
        t=read(d/"stamp.json")
        dest=d/"mix01" if i==0 else choices[0].parent
        sound=read(dest/"audio.json")
        wav=dest/"score.wav"
        waveid=sound.get("wav",sound)["sha"]
        ensure(t["take"]==meta["input"] and t["code"]==meta["code"]==code,"source trace")
        ensure(t["frames"]==meta["picture"]["decoded"] and t["head"]==meta["intro"] and t["end"]==meta["outro"],code)
        ensure(digest(src)==meta["sha256"] and digest(wav)==waveid,code+" movie or score changed")
        s=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_streams",
            "-show_data_hash","sha256","-of","json",str(src)]))["streams"][0]
        extra.add(s["extradata_hash"])
        ensure((s["width"],s["height"],s["pix_fmt"],s["color_space"])==(WIDTH,HEIGHT,"yuv420p","bt709"),code)
        ensure((s["r_frame_rate"],s["time_base"],int(s["nb_frames"]))==(f"{FPS}/1",f"1/{TIMEBASE}",t["frames"]),code)
        with wave.open(str(wav)) as f:
            ensure(f.getparams()[:4]==(2,2,HZ,t["frames"]*BLOCK),code+" master sample count")
        a,b=(t["head"],t["end"]) if i else (0,t["head"])
        r=Reel(src,wav,d,t,meta,a,b,reels[-1].out if reels else 0,TITLES[i],waveid)
        reels.append(r)
        if i==0:
            last=Reel(src,wav,d,t,meta,t["head"],t["frames"],-1,TITLES[-1],waveid)
    last.at=reels[-1].out
    reels.append(last)
    ensure(len(extra)==1,"different SPS or PPS")
    ensure([r.info["code"] for r in reels]==[f"A{i:02}" for i in (*range(11),0)],"reel order")
    return reels


def metadata(reels,p):
    rows=[";FFMETADATA1","title=Beni · 逆向工程全记录"]
    for r in reels:
        rows.extend(("[CHAPTER]",f"TIMEBASE=1/{TIMEBASE}",f"START={1000*r.at}",f"END={1000*r.out}","title="+r.title))
    p.write_text("\n".join(rows)+"\n","utf-8")


def extract(reels,out):
    lines=["ffconcat version 1.0"]
    for i,r in enumerate(reels):
        tmp=out/f"section{i:02}.part.mp4"
        dest=out/f"section{i:02}.mp4"
        if not dest.exists():
            subprocess.run(["ffmpeg","-nostdin","-n","-v","error","-ss",f"{r.first/FPS:.8f}","-i",str(r.src),
                "-map","0:v:0","-an","-c:v","copy","-frames:v",str(r.n),"-video_track_timescale",str(TIMEBASE),str(tmp)],check=True)
            os.replace(tmp,dest)
        c=info(dest)["streams"][0]
        ensure(int(c["nb_frames"])==r.n and float(c["start_time"])==0. and abs(float(c["duration"])-r.n/FPS)<1e-6,i)
        lines+=[f"file '{dest.name}'",f"duration {r.n/FPS:.8f}"]
    (out/"segments.txt").write_text("\n".join(lines)+"\n","utf-8")


def pcm(reel):
    sr,s=wavfile.read(reel.wav,mmap=True)
    ensure(sr==HZ and s.dtype==np.int16 and s.shape==(reel.take["frames"]*BLOCK,2),"raw input")
    return s


def score(reels,out):
    k=np.linspace(0.,1.,HANDLE*2,dtype="f8")
    k=(.5-.5*np.cos(np.pi*k))[:,None]
    fade=np.sin(.5*np.pi*k)
    frames=0
    record=[]
    with wave.open(str(out),"wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(HZ)
        previous=None
        for i,r in enumerate(reels):
            audio=pcm(r)
            u=r.first*BLOCK
            v=r.end*BLOCK
            if i:
                incoming=audio[u-HANDLE:u+HANDLE]
                ensure(incoming.shape==previous.shape==(2*HANDLE,2),"dissolve")
                dry=previous*fade[::-1]+incoming*fade
                peak=float(np.abs(dry).max()/32768.)
                ensure(peak<.98,("join peak",r.title,peak))
                f.writeframesraw(np.rint(dry).astype("<i2").tobytes())
                frames+=HANDLE*2
                record.append(dict(frame=r.at,samples=2*HANDLE,peak=peak))
                u+=HANDLE
            if i<len(reels)-1:
                previous=audio[v-HANDLE:v+HANDLE]
                v-=HANDLE
            f.writeframesraw(audio[u:v].tobytes())
            frames+=v-u
        ensure(frames==reels[-1].out*BLOCK,"score duration")
    return record

def assemble(reels,d):
    total=reels[-1].out
    d.mkdir(exist_ok=True)
    program=d/"edit.json"
    content=[r.item() for r in reels]
    if program.exists():
        ensure(read(program)==content,"start a new master folder")
    else:
        dump(program,content)
    mix=d/"mix01"
    mix.mkdir(exist_ok=True)
    movie=mix/FILENAME
    ensure(not movie.exists(),"master exists")
    metadata(reels,d/"titles.ffmeta")
    extract(reels,d)
    pcmfile=mix/"full.wav"
    cross=score(reels,pcmfile)
    dump(mix/"sound.json",dict(sha=digest(pcmfile),cross=cross))
    print("score",total/FPS,"seconds",len(cross),"dissolves",flush=True)
    dest=mix/"print.mp4"
    subprocess.run(["ffmpeg","-nostdin","-n","-v","error","-f","concat","-safe","1","-auto_convert","0",
        "-i",str(d/"segments.txt"),"-i",str(pcmfile),"-f","ffmetadata","-i",str(d/"titles.ffmeta"),
        "-map","0:v:0","-map","1:a:0","-map_metadata","2","-map_chapters","2","-metadata:s:a:0","language=zho",
        "-c:v","copy","-c:a","aac","-b:a","256k","-ar","48000","-video_track_timescale",str(TIMEBASE),
        "-movflags","+faststart","-progress",str(d/"master.log"),str(dest)],check=True)
    ensure(int(info(dest)["streams"][0]["nb_frames"])==total,"frame count")
    os.replace(dest,movie)
    print(movie.name,total,movie.stat().st_size,flush=True)


def config():
    cli=argparse.ArgumentParser()
    cli.add_argument("folder")
    cli.add_argument("--timeline",default="A00-orig01")
    a=cli.parse_args()
    ensure(Path(a.folder).name==a.folder and a.folder.startswith("A00-master"),"master folder")
    ensure(Path(a.timeline).name==a.timeline and a.timeline.startswith("A00-"),"timeline")
    return DIR/a.folder,a.timeline


if __name__=="__main__":
    directory,source=config()
    assemble(load_reels(source),directory)
