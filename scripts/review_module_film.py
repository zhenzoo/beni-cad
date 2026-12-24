from pathlib import Path
import json
import math
import subprocess
import numpy as np
import cv2
import sys
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender")]
from optic_camera import WORK
from module_film import review_frame,digest


def verify(file,path,fps,duration,expected_width,montage,make=None,label=None):
    data=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries",
        "stream=start_time,width,height,codec_name,codec_type,nb_frames,r_frame_rate,channels,sample_rate:format=duration,size",
        "-of","json",str(file)]))
    streams={x["codec_type"]:x for x in data["streams"]}
    v=streams["video"]
    if list(v[k] for k in ["width","height"])!=[expected_width,round(expected_width*9/16)]:
        raise ValueError("Geometry")
    if v["codec_name"]!="h264" or v["r_frame_rate"]!=f"{fps}/1":
        raise ValueError(("Video playback",v))
    count=round(fps*duration)
    if int(v["nb_frames"])!=count or abs(float(data["format"]["duration"])-duration)>1./fps:
        raise RuntimeError(("Duration",v))
    if "audio" in streams:
        a=streams["audio"]
        if a["codec_name"]!="aac" or int(a["sample_rate"])!=48000 or a["channels"]!=2:
            raise RuntimeError(("Sound",a))
        if abs(float(v["start_time"])-float(a["start_time"]))>1./fps:
            raise RuntimeError("Audio origin")
    layout=[json.loads(line) for line in (path/"layout.jsonl").read_text("utf8").splitlines()]
    if len(layout)!=count or any(i!=d["index"] or d["issues"] for i,d in enumerate(layout)):
        raise RuntimeError("Layout ledger does not match output")
    cap=cv2.VideoCapture(str(file))
    if not cap.isOpened():
        raise RuntimeError("Decoder")
    cols=4
    sw,sh=400,225
    out=np.full((int(math.ceil(len(montage)/cols))*(sh+3),cols*(sw+3),3),248,np.uint8)
    scores={}
    prev=None
    diffs=[]
    flags=[]
    blank=[]
    n=0
    while True:
        ok,frame=cap.read()
        if not ok:
            break
        frame=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
        small=cv2.resize(frame,(sw,sh),interpolation=cv2.INTER_AREA)
        if n in montage:
            p=montage.index(n)
            y,x=divmod(p,cols)
            ty,tx=y*(sh+3),x*(sw+3)
            out[ty:ty+sh,tx:tx+sw]=small
            if make is not None:
                source=path/f"{n:05d}.png"
                if digest(source)!=layout[n]["frame"]:
                    raise ValueError(("Replaced plate",n))
                with Image.open(source) as raw:
                    ref,detail=review_frame(raw,make,label,n/fps)
                psnr=cv2.PSNR(frame,np.asarray(ref))
                scores[n]=round(psnr,3)
                if psnr<30.:
                    flags.append([n,"frame mismatch",psnr])
        if prev is not None:
            diffs.append(float(np.abs(small.astype(np.float32)-prev).mean()))
        prev=small.astype(np.float32)
        if small.std()<3. or float((small.mean(axis=2)<130.).mean())<.0001:
            blank.append(n)
        n+=1
    cap.release()
    if n!=count or flags or blank:
        raise RuntimeError(("Readback",n,count,blank[:10],flags[:8]))
    Image.fromarray(out).save(path/"screening.jpg",quality=96,subsampling=0)
    profile={"sha256":digest(file),"frames":n,"duration":duration,"fps":fps,"streams":streams,
          "bytes":file.stat().st_size,"sample_psnr":scores,"largest_delta_frame":int(np.argmax(diffs)+1),
          "largest_delta":max(diffs),"motion_percentiles":np.percentile(diffs,[5,50,90,99]).tolist(),
          "source_titles":len(set(q[0] for row in layout for q in row["regions"])),"blank":blank,"issues":flags}
    (path/"movie.json").write_text(json.dumps(profile,ensure_ascii=False,indent=1),encoding="utf8")
    print(n,"frames",len(scores),"compared",min(scores.values(),default=None),"min PSNR",profile["largest_delta_frame"],
          "max delta",round(profile["largest_delta"],3),profile["motion_percentiles"],file.stat().st_size)


if __name__=="__main__":
    from drive_camera import frame_at,compose,DURATION
    verify(Path(sys.argv[1]),WORK/sys.argv[2]/sys.argv[3],30,DURATION,1920,
        [0,36,82,126,144,171,201,225,254,287,321,346,371,402,425,441,469,482,505,528,547,566,584,599],frame_at,compose)
