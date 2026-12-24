import argparse
import json
import cv2
import math
import sys
import numpy as np
from hashlib import sha256
from pathlib import Path
import subprocess


def fingerprint(p):
    with p.open('rb') as f:return sha256(f.read()).hexdigest()


def inspect(file,frames,fps,path,samples,source=None,recipe=None):
    read=subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=start_time,width,height,codec_name,codec_type,nb_frames,r_frame_rate,channels,sample_rate:format=duration,size","-of","json",str(file)])
    data=json.loads(read)
    streams={s['codec_type']:s for s in data["streams"]}
    a,v=streams["audio"],streams["video"]
    if v["codec_name"]!="h264" or v["r_frame_rate"]!=str(fps)+"/1" or int(v["nb_frames"])!=frames or abs(float(data["format"]["duration"])-frames/fps)>1/fps:raise ValueError(data)
    if (a["codec_name"],a["channels"],int(a["sample_rate"]))!=("aac",2,48000):raise ValueError(a)
    if abs(float(v["start_time"])-float(a["start_time"]))>1/fps:raise ValueError("audio offset")
    video=cv2.VideoCapture(str(file))
    cv2.setNumThreads(2)
    pane=np.zeros((math.ceil(len(samples)/4)*234,4*416,3),np.uint8)
    diffs=[]
    blanks=[]
    scores=[]
    last=None
    first=None
    low=None
    for i in range(frames):
        ok,frame=video.read()
        if not ok or frame.shape!=(1080,1920,3):raise ValueError((i,"broken frame"))
        small=cv2.resize(frame,(416,234),interpolation=cv2.INTER_AREA)
        if not i:first=frame.copy()
        if i in samples:
            row,col=divmod(samples.index(i),4)
            pane[234*row:234*(row+1),416*col:416*(col+1)]=small
            if source is not None and recipe is not None:
                ref=recipe(cv2.imread(str(source/f"{i:04}.png")),i)
                y=lambda m:cv2.cvtColor(m,cv2.COLOR_BGR2GRAY)
                scores.append((i,cv2.PSNR(y(ref),y(frame))))
                other=cv2.PSNR(y(ref),y(first))
                low=min(other,low) if low is not None else other
        if np.std(small)<8:blanks.append(i)
        if i:diffs.append(float(cv2.absdiff(last,small).mean()))
        last=small
    if video.read()[0]:raise ValueError("extra decoded frame")
    video.release()
    out=dict(streams=streams,sha256=fingerprint(file),seconds=frames/fps,blank=blanks,
        compared=scores,damaged_insert_psnr=low,mean_delta=float(np.mean(diffs)),
        largest_changes=sorted(enumerate(diffs,1),key=lambda q:q[1],reverse=True)[:10])
    cv2.imwrite(str(path/"screening.jpg"),pane,[cv2.IMWRITE_JPEG_QUALITY,96])
    (path/"screening.json").write_text(json.dumps(out,indent=1),encoding="utf8")
    if blanks or (scores and (min(t for n,t in scores)<31. or low>=31.)):raise RuntimeError(out)
    print(file.name,frames,frames/fps,streams,min(scores,key=lambda q:q[1]) if scores else "",low,out["largest_changes"][:4])


def battery():
    from pack_cut import FPS,N,lettering,moment
    from leg_cut import frame,ROOT,WORK
    src=WORK/sys.argv[1]
    movie=ROOT/"deliveries/modules/03-battery.mp4"
    data=json.loads((src/"pack_readback.json").read_text("utf8"))
    guide=json.loads((src/"projected_labels.json").read_text("utf8"))
    if data["mp4"]!=fingerprint(movie) or guide["frames"]!=N or guide["issues"]:raise ValueError("stale")
    def draw(raw,i):return frame(raw,moment(i/FPS),draw=lettering)
    inspect(movie,N,FPS,src,[0,24,35,43,51,58,63,70,78,97,118,142,152,164,172,185,200,209,219,225,239,246,257,264,274,292,301,309,313,317,323,347],src/"selected",draw)


if __name__=="__main__":
    battery()
