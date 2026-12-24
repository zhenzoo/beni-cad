from __future__ import annotations
import argparse
from collections import Counter
import contextlib
from itertools import combinations
import json
import math
from pathlib import Path
import subprocess
import sys

from encode import DIR, WIDTH, HEIGHT, FPS, ensure, take, info, digest, read, dump, cv2, np

FILTER="scale=192:108:flags=area:in_color_matrix=bt709,format=rgb24"
LIMITS={"az":(5.,.4),"el":(4.,.4),"log_span":(.064,.012),"cx":(.013,.002),"cy":(.013,.002)}


class Reject(ValueError):
    pass


def must(ok,where,n,info):
    if not ok:
        raise Reject((where,n,info))


def validate_text(rows,idx,head=True):
    bright=[]
    for kind,text,size,a,rect in rows:
        if a<.37:
            continue
        left,top,right,bottom=rect
        must(size>=18. and 0<=left<right<=WIDTH and 0<=top<bottom<=HEIGHT,"crop",idx,(text,size,rect))
        for word,(x,y,u,v) in bright:
            dx,dy=min(right,u)-max(left,x),min(bottom,v)-max(top,y)
            must(dx<=4. or dy<=4.,"overlap",idx,(word,text,rect))
        bright.append((text,rect))
    must(not head or all(any(needle in text for text,box in bright) for needle in ("妙动科技","Beni","/ A")),"brand",idx,"no mark")


def checks(meta,stamp):
    must(len(meta)==stamp["frames"],"duration",-1,len(meta))
    keys=Counter(r["key"] for r in meta)
    must(set(stamp["phases"])<=keys.keys() and "cover" in keys and "closing" in keys,"phase",0,keys)
    must(keys["cover"]==stamp["head"] and keys["closing"]==len(meta)-stamp["end"],"handles",0,keys)
    must(min(keys.values())>=12,"short",0,keys)
    for i,r in enumerate(meta):
        must(abs(r["t"]-i/FPS)<1.e-4 and r["visible"]>0 and r["tri"]>0,"sample",i,r["key"])
        validate_text(r["text"],i)
        if "closed_mm" in r["findings"]:
            must(r["findings"]["closed_mm"]<=1.e-4,"pin",i,r["findings"])
    movement={}
    for key,(dlimit,alimit) in LIMITS.items():
        a=[r[key] for r in meta] if key!="log_span" else np.log([r["span"] for r in meta])
        d=np.abs(np.diff(a))
        acc=np.abs(np.diff(a,n=2))
        movement[key]=[round(float(d.max()),7),round(float(acc.max()),7)]
        must(d.max()<=dlimit,"camera",int(d.argmax()),(key,d.max()))
        must(acc.max()<=alimit,"acceleration",int(acc.argmax()),(key,acc.max()))
    for n in (stamp["head"],stamp["end"]):
        prev,current=meta[n-1],meta[n]
        gap=np.max(np.abs(np.subtract(prev["projection"],current["projection"])))
        must(gap<.15,"master-join",n,gap)
    return dict(stages=dict(keys),camera=movement)


def image_changes(delta):
    d=np.asarray(delta)
    i=int(d.argmax())
    isolated=d[2:-2]-.25*(d[:-4]+d[1:-3]+d[3:-1]+d[4:])
    j=int(isolated.argmax()+2)
    must(d[i]<24.,"cut",i,d[i])
    must(isolated[j-2]<12.,"abrupt",j,isolated[j-2])
    return dict(change_p50_p95_p99_peak=np.percentile(d,[50,95,99,100]).round(4).tolist(),busiest_frame=i,
                isolated_max=round(float(isolated.max()),4),isolated_frame=j)


def check_frame(incoming,reference,n):
    patch=incoming[:,3:12,8:60]
    delta=cv2.absdiff(incoming.reshape(-1,192,3),reference.reshape(-1,192,3)).reshape(reference.shape)
    err=delta.mean(axis=(1,2,3))
    peak=int(err.argmax())
    must(err[peak]<4.1,"picture",n+peak,err[peak])
    intensity=np.sum(patch.mean(axis=3)>115.,axis=(1,2))
    must(intensity.min()>34,"mark-pixels",n+int(intensity.argmin()),int(intensity.min()))
    scene=incoming[:,13:,65:,:]
    white=np.max(scene,axis=(1,2,3))
    must(white.min()>=47,"dark",n+int(white.argmin()),int(white.min()))
    return float(err.max()),int(intensity.min()),int(white.min())


def stream(file,filters=FILTER):
    cmd=["ffmpeg","-nostdin","-v","error","-xerror","-threads","4","-i",str(file),"-an",
         "-filter_threads","2","-vf",filters,"-fps_mode","passthrough","-pix_fmt","rgb24","-f","rawvideo","-"]
    return subprocess.Popen(cmd,stdout=subprocess.PIPE)


def read_images(file,d,stamp):
    errors=[]
    delta=[]
    prior=None
    pixels=192*108*3
    proc=stream(file)
    try:
        for start,end in stamp["chunks"]:
            ref=np.load(d/f"{start:06}.npz")["data"]
            for j in range(0,len(ref),90):
                base=ref[j:j+90]
                data=proc.stdout.read(pixels*len(base))
                ensure(len(data)==pixels*len(base),"truncated")
                sample=np.frombuffer(data,np.uint8).reshape(base.shape)
                errors.append(check_frame(sample,base,start+j))
                mask=sample[:,13:,65:,:]
                previous=mask[0] if prior is None else prior
                step=np.abs(np.diff(mask.astype("i2"),axis=0,prepend=previous[None])).mean(axis=(1,2,3))
                delta.extend(step.tolist())
                prior=mask[-1].copy()
        must(not proc.stdout.read(1),"extra",len(delta),"another frame")
    finally:
        proc.stdout.close()
        if sys.exc_info()[0] is not None:
            proc.terminate()
        rc=proc.wait()
    ensure(rc==0,("decoder",rc))
    ensure(len(delta)==stamp["frames"],"duration")
    err,brand,scene=zip(*errors)
    return dict(decoded=len(delta),max_color_error=round(max(err),4),logo_min=min(brand),scene_peak_min=min(scene),
                **image_changes(delta))


def sound(file,stamp):
    out=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(file),"-vn","-f","s16le","-"])
    data=np.frombuffer(out,"<i2").reshape(-1,2)
    samples=stamp["frames"]*48000//FPS
    ensure(0<=len(data)-samples<1024,("audio length",len(data),samples))
    data=data[:samples].astype("f4")/32768.
    peak=float(abs(data).max())
    rms=float(np.sqrt(np.mean(data*data,dtype=np.float64)))
    must(.017<rms<.112 and peak<.985,"audio",-1,(peak,rms))
    env=np.sqrt(np.mean(data.reshape(stamp["frames"],-1)**2,axis=1))
    must(min(env[48:-48])>.0001,"silence",int(env.argmin()),min(env[48:-48]))
    return dict(rate=48000,padding_samples=len(out)//4-samples,rms_db=round(20*math.log10(rms),2),
                peak_db=round(20*math.log10(peak),2))


def negatives(stamp,meta,sample):
    tests={}
    def reject(label,fn):
        try:
            fn()
        except Reject as e:
            msg=e.args[0]
            if msg[0]!=label:
                raise
            tests[label]=msg[1]
        else:
            raise ValueError(("defect accepted",label))
    first=meta[0]["text"]
    reject("overlap",lambda:validate_text(first+[first[0]],0))
    reject("crop",lambda:validate_text([["a","Beni",30.,1.,[-1.,12.,90.,30.]]],0))
    reject("brand",lambda:validate_text([r for r in first if r[0]!="brand"],0))
    reject("duration",lambda:checks(meta[:-1],stamp))
    k=stamp["head"]+13
    changed=meta.copy()
    changed[k]={**changed[k],"az":changed[k]["az"]+27.}
    reject("camera",lambda:checks(changed,stamp))
    frame=np.zeros_like(sample)
    reject("picture",lambda:check_frame(frame,sample,0))
    reject("mark-pixels",lambda:check_frame(frame,frame,0))
    flat=sample.copy()
    flat[:,13:,65:,:]=0
    reject("dark",lambda:check_frame(flat,flat,0))
    reject("cut",lambda:image_changes([1.,1.,1.,55.,1.,1.,1.]))
    reject("abrupt",lambda:image_changes([1.,1.,1.,19.,1.,1.,1.]))
    return tests


def main(d,edition):
    cv2.setNumThreads(2)
    stamp,parts=take(d)
    output=d/edition
    movie=output/(stamp["slug"]+".mp4")
    details=info(movie)
    v,a=details["streams"][:2]
    must(v["codec_name"]=="h264" and (v["width"],v["height"])==(WIDTH,HEIGHT) and
         v["r_frame_rate"]==f"{FPS}/1" and int(v["nb_frames"])==stamp["frames"],"header",0,"video")
    must(a["codec_name"]=="aac" and a["channels"]==2 and a["sample_rate"]=="48000","header",0,"audio")
    records=[]
    for start,end in stamp["chunks"]:
        hashes=read(d/f"{start:06}.done")["hashes"]
        for ext in (".json",".npz"):
            ensure(digest(d/f"{start:06}{ext}")==hashes[ext],"stale trace")
        records+=read(d/f"{start:06}.json")
    result=dict(code=stamp["code"],name=movie.name,bytes=movie.stat().st_size,sha256=digest(movie),
                input=stamp["take"],seconds=stamp["frames"]/FPS,fps=FPS,dimensions=[WIDTH,HEIGHT],intro=stamp["head"],
                outro=stamp["end"],motion=checks(records,stamp))
    print(result["motion"],flush=True)
    ref=np.load(d/"000000.npz")["data"][:1]
    result["negative"]=negatives(stamp,records,ref)
    result["picture"]=read_images(movie,d,stamp)
    result["sound"]=sound(movie,stamp)
    result["content"]=stamp["replay"]
    result["checks"]={n:digest(Path(__file__).parent/n) for n in ("review.py","encode.py","score.py")}
    print(result["picture"],result["sound"],flush=True)
    dump(output/"review.json",result)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("folder")
    p.add_argument("edition")
    args=p.parse_args()
    main(DIR/args.folder,args.edition)
