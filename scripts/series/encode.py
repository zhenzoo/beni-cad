from __future__ import annotations
import argparse
import os
from pathlib import Path
import subprocess
import time
import uuid

from stage_mesh import cv2, np, WORK, WIDTH, HEIGHT, FPS, read, ensure, digest, dump

DIR=WORK/"takes"


def take(d):
    st=read(d/"stamp.json")
    compiled=read(d/"ready.json")
    ensure(st["take"]==compiled["take"],"mismatched takes")
    parts=[d/f"{n:06}.mp4" for n,_ in st["chunks"]]
    ensure([digest(p) for p in parts]==compiled["segments"],"changed intermediate")
    return st,parts


def info(file):
    import json
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-show_format","-show_streams","-of","json",str(file)]))


def conform(d,crf,rate):
    stamp,parts=take(d)
    uid=str(uuid.uuid4())
    playlist=d/(uid+".txt")
    playlist.write_text("ffconcat version 1.0\n"+"".join(f"file '{p.name}'\n" for p in parts),"utf8")
    out=d/(uid+".mp4")
    dest=d/"color.mp4"
    ensure(not dest.exists(),"delivery encode already exists")
    start=time.perf_counter()
    boundaries=sorted({stamp["head"],stamp["end"]})
    command=["ffmpeg","-v","error","-nostdin","-n","-f","concat","-safe","1","-i",str(playlist),"-map","0:v","-an",
        "-vf","scale=in_range=tv:out_range=tv:flags=lanczos,format=yuv420p","-filter_threads","2",
        "-c:v","libx264","-threads","8","-crf",str(crf),"-preset","fast","-g","96","-profile:v","high",
        "-x264-params","aq-mode=3:ref=3:colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-maxrate",f"{rate}M","-bufsize",f"{2*rate}M","-video_track_timescale","24000",
        "-force_key_frames",",".join(f"{n/FPS:.7f}" for n in boundaries),"-progress",str(d/"color.log"),str(out)]
    subprocess.run(command,check=True)
    video=info(out)["streams"][0]
    ensure(int(video["nb_frames"])==stamp["frames"] and video["r_frame_rate"]==str(FPS)+"/1","frame count")
    ensure(video["pix_fmt"]=="yuv420p" and video["color_space"]=="bt709","color format")
    ensure(video["width"]==WIDTH and video["height"]==HEIGHT,"resolution")
    os.replace(out,dest)
    dump(d/"encoding.json",dict(take=stamp["take"],color=digest(dest),frames=stamp["frames"],rate=rate,crf=crf,
                                elapsed=time.perf_counter()-start))
    print(dest.name,dest.stat().st_size,video["nb_frames"],video["duration"],round(time.perf_counter()-start,1))


def multiplex(d,sound,edition,sub=None):
    stamp,parts=take(d)
    base=d/"color.mp4"
    verify=read(d/"encoding.json")
    ensure(verify["take"]==stamp["take"] and digest(base)==verify["color"],"encoded picture changed")
    dest=d/edition/(stamp["slug"]+".mp4")
    dest.parent.mkdir(exist_ok=True)
    temp=dest.parent/(str(uuid.uuid4())+".mp4")
    ensure(not dest.exists(),"use a new mix")
    inputs=["-i",str(base),"-i",str(sound)]
    opts=[]
    tracks=["-map","0:v","-map","1:a"]
    if sub:
        inputs+=["-i",str(sub)]
        tracks+=["-map","2:s"]
        opts=["-c:s","mov_text","-metadata:s:s:0","language=zho","-disposition:s:0","0"]
    subprocess.run(["ffmpeg","-hide_banner","-nostdin","-v","error","-n",*inputs,*tracks,"-c:v","copy","-c:a","aac",
        "-ar","48000","-b:a","256k",*opts,"-metadata","title=Beni / "+stamp["slug"].replace("-"," "),
        "-movflags","+faststart","-video_track_timescale","24000",str(temp)],check=True)
    os.replace(temp,dest)
    print(dest.name,dest.stat().st_size,flush=True)
    return dest


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("folder")
    p.add_argument("--crf",type=float,default=15.5)
    p.add_argument("--rate",type=int,default=22)
    p.add_argument("--mix")
    p.add_argument("--captions",action="store_true")
    a=p.parse_args()
    d=DIR/a.folder
    if a.mix:
        multiplex(d,d/a.mix/"score.wav",a.mix,d/"cn.srt" if a.captions else None)
    else:
        conform(d,a.crf,a.rate)
