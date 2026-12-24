from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from datetime import datetime, timezone
import uuid

from episode import ROOT, ASSETS, LOG, WORK, FPS, WIDTH, HEIGHT, ensure, np, cv2, read, dump, digest
from proof import Meshes, Studio, load_episode
from shot_type import FACE

SCENE=Path(__file__).resolve().parent
DIR=WORK/"takes"
CHUNK=24*24
GENERAL=("take.py","episode.py","stage_mesh.py","studio_gl.py","studio_render.py","rig.py","lettering.py","proof.py","unpack.cjs")


def sign(code,g,film,scale):
    files=[SCENE/n for n in (*GENERAL,code.lower()+".py")]
    files.extend([ROOT/"cad"/n for n in ("belt_motion.py","rig_motion.py","kinematics.py","axis_ratio.py")])
    files.extend([ROOT/"scripts/film_brand.py",ROOT/"blender/shot_type.py",ROOT/"blender/fonts/mondo-robotics.svg",LOG])
    files.extend(getattr(film,"sources",()))
    refs={p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else p.name:digest(p) for p in files}
    stamp=dict(inputs=refs,fonts={ft:digest(p) for ft,p in FACE.items()},scale=scale,cad=g.file_hash,manifest=g.manifest_hash,
               replay=film.receipt,rate=FPS,width=WIDTH,height=HEIGHT,frames=int(round(film.duration*FPS)))
    mark=hashlib.sha256(json.dumps(stamp,sort_keys=True,allow_nan=False,default=lambda a:a.tolist()).encode()).hexdigest()
    return mark,stamp


def save(path,frames):
    temp=path.with_name(path.stem+".temp.npz")
    np.savez(temp,data=frames)
    os.replace(temp,path)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def open_input(file):
    return subprocess.Popen(["ffmpeg","-hide_banner","-v","error","-n","-f","rawvideo","-video_size",f"{WIDTH}x{HEIGHT}",
        "-framerate",str(FPS),"-pixel_format","rgba","-i","pipe:0","-an","-vf","scale=out_color_matrix=bt709:out_range=tv,format=yuv444p",
        "-filter_threads","2","-c:v","libx264","-g","96","-threads","5","-preset","veryfast","-crf","11",
        "-x264-params","aq-mode=3:ref=2:colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-video_track_timescale","24000",str(file)],stdin=subprocess.PIPE)


def chunk_complete(path,key,mark,start,end):
    ok=path/(key+".done")
    if not ok.is_file():
        return False
    rec=read(ok)
    if rec.get("take")!=mark or rec.get("range")!=[start,end]:
        return False
    return all((path/(key+ext)).is_file() and digest(path/(key+ext))==rec["hashes"].get(ext) for ext in (".json",".npz",".mp4"))


def shoot(film,renderer,folder,mark,start,end):
    key=f"{start:06}"
    if chunk_complete(folder,key,mark,start,end):
        print("reuse",key,end,flush=True)
        return
    entries=[]
    frames=np.empty((end-start,108,192,3),dtype=np.uint8)
    temp=folder/(str(uuid.uuid4())+".mp4")
    begin=time.perf_counter()
    process=open_input(temp)
    try:
        for n in range(start,end):
            frame,small,rec=film.frame(renderer,n/FPS)
            frames[n-start]=small[:,:,:3]
            entries.append(rec)
            ensure(process.stdin.write(memoryview(frame).cast("B"))==frame.nbytes,"short write")
            if n==0:
                ensure(cv2.imwrite(str(folder/"cover.png"),cv2.cvtColor(frame,cv2.COLOR_RGBA2BGR)),"cover")
    finally:
        process.stdin.close()
        rc=process.wait()
    ensure(not rc,("encoder",rc))
    count=subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=nb_frames",
                                   "-of","csv=p=0",str(temp)])
    ensure(int(count)==end-start,"frame loss")
    os.replace(temp,folder/(key+".mp4"))
    save(folder/(key+".npz"),frames)
    dump(folder/(key+".json"),entries)
    hashes={s:digest(folder/(key+s)) for s in (".mp4",".json",".npz")}
    elapsed=time.perf_counter()-begin
    dump(folder/(key+".done"),dict(take=mark,range=[start,end],hashes=hashes,elapsed_s=elapsed))
    print(now(),key,end,round((end-start)/elapsed,2),"fps",round((folder/(key+".mp4")).stat().st_size/1e6,2),"MB",flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("code")
    parser.add_argument("take")
    parser.add_argument("--scale",type=float,default=1.77)
    parser.add_argument("--first",type=int,default=0)
    parser.add_argument("--last",type=int)
    args=parser.parse_args()
    ensure(args.take.isalnum(),"edition")
    folder=DIR/(args.code.upper()+"-"+args.take)
    folder.mkdir(exist_ok=True,parents=True)
    cv2.setNumThreads(2)
    g=Meshes()
    film=load_episode(args.code,g)
    mark,inputs=sign(args.code,g,film,args.scale)
    manifest=folder/"stamp.json"
    if manifest.is_file():
        ensure(read(manifest)["take"]==mark,"different signal, use a new take")
    engine=Studio(g,args.scale)
    begin=time.perf_counter()
    count=inputs["frames"]
    keys=[(n,min(n+CHUNK,count)) for n in range(0,count,CHUNK)]
    data=dict(take=mark,slug=film.slug,code=film.key,started=now(),chunks=keys,cues=film.cues,phases=film.phases,
              head=round(film.start*FPS),end=round((film.start+film.runtime)*FPS),device=engine.renderer,**inputs)
    if manifest.is_file():
        data["started"]=read(manifest)["started"]
    else:
        dump(manifest,data)
    print(now(),film.slug,folder,len(keys),count,"frames",flush=True)
    for start,end in keys[args.first:args.last]:
        shoot(film,engine,folder,mark,start,end)
    complete=all(chunk_complete(folder,f"{n:06}",mark,n,v) for n,v in keys)
    if complete:
        ensure(mark==sign(args.code,g,film,args.scale)[0],"input changed since take started")
        dump(folder/"ready.json",dict(take=mark,completed=now(),segments=[digest(folder/f"{n:06}.mp4") for n,_ in keys]))
    print("finished",round(time.perf_counter()-begin,1),"s",complete,flush=True)


if __name__=="__main__":
    main()
