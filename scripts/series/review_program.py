from __future__ import annotations
import json
import math
import subprocess
import sys
import numpy as np
import cv2
from scipy.io import wavfile
from stage_mesh import ensure, read, digest, dump, HERE, FPS, WIDTH, HEIGHT
from assemble_program import load_reels, pcm, config, HZ, HANDLE, BLOCK, FILENAME, TIMEBASE
from inspect_sections import inspect, coded, decoded
from review import must, Reject, validate_text, LIMITS


def equal(a,b,tag,offset):
    must(a.shape==b.shape,tag,offset,(a.shape,b.shape))
    diff=np.flatnonzero((a!=b).any(axis=1))
    if len(diff):
        raise Reject((tag,int(diff[0])+offset,"frame differs"))


def boundaries(data,reels):
    must(len(data)==len(reels),"chapter-count",0,len(data))
    for chapter,item in zip(data,reels,strict=True):
        must(chapter["tags"]["title"]==item.title,"chapter-title",item.at,chapter["tags"]["title"])
        start,end=(float(chapter[t+"_time"])*FPS for t in ("start","end"))
        must(abs(start-item.at)<.013 and abs(end-item.out)<.013,"chapter-time",item.at,[start,end])


def header(movie,reels):
    doc=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-show_chapters",
            "-of","json",str(movie)]))
    v,a=doc["streams"][:2]
    n=reels[-1].out
    must(v["codec_name"]=="h264" and int(v["nb_frames"])==n and (v["width"],v["height"])==(WIDTH,HEIGHT)
        and v["r_frame_rate"]==v["avg_frame_rate"]==f"{FPS}/1" and v["time_base"]==f"1/{TIMEBASE}"
        and v["pix_fmt"]=="yuv420p" and v["color_space"]=="bt709","video",0,movie.name)
    must(a["codec_name"]=="aac" and a["channels"]==2 and int(a["sample_rate"])==HZ,"audio",0,movie.name)
    for item in (v,a,doc["format"]):
        must(abs(float(item["duration"])-n/FPS)<.0001 and float(item["start_time"])==0.,"time",0,movie.name)
    boundaries(doc["chapters"],reels)
    return doc["chapters"]


def camera(rows):
    measures={}
    for key,(speed,accel) in LIMITS.items():
        v=np.log([r["span"] for r in rows]) if key=="log_span" else [r[key] for r in rows]
        delta=np.abs(np.diff(v))
        inc=np.abs(np.diff(v,n=2))
        must(delta.max()<=speed,"camera",int(delta.argmax()),key)
        must(inc.max()<=accel,"acceleration",int(inc.argmax()),key)
        measures[key]=[round(float(delta.max()),8),round(float(inc.max()),8)]
    return measures


def join(before,after,idx):
    change=np.max(np.abs(np.subtract(before["projection"],after["projection"])))
    must(change<.15,"projection",idx,float(change))
    for row in (before,after):
        must(all(r[0]=="brand" for r in row["text"]),"labels",idx,row["text"])
    return round(float(change),8)


def shot_notes(reels):
    records=[]
    groups=[]
    for section in reels:
        s=section
        num=s.info["code"]
        phases=[]
        for start,end in s.take["chunks"]:
            if start>=s.end or end<=s.first:
                continue
            file=s.trace/f"{start:06}.json"
            key=read(file.with_suffix(".done"))
            must(key["take"]==s.take["take"] and digest(file)==key["hashes"][".json"],"shot-source",s.at,num)
            frames=read(file)
            ensure(len(frames)==end-start,num)
            for n in range(max(start,s.first),min(s.end,end)):
                row=frames[n-start]
                idx=s.at+n-s.first
                must(abs(row["t"]-n/FPS)<.0001 and row["visible"]>0 and row["tri"]>0,"framing",idx,num)
                validate_text(row["text"],idx)
                must(any(g=="brand" and txt=="/ "+num for g,txt,*_ in row["text"]),"episode",idx,num)
                if "closed_mm" in row["findings"]:
                    must(row["findings"]["closed_mm"]<.0001,"closed-pin",idx,num)
                phases.append(row["key"])
                records.append({k:row[k] for k in ("az","el","span","cx","cy","projection","text")})
        ensure(len(phases)==s.n,s.title)
        if s.at==0:
            must(set(phases)=={"cover"},"opener",0,phases[:1])
            must(any("多地形跟拍轮式机器人" in q[1] for q in records[0]["text"]),"caption",0,"Beni")
        elif num=="A00":
            must(set(s.take["phases"])|{"closing"}==set(phases),"outro",s.at,num)
        else:
            must(set(s.take["phases"])==set(phases),"content",s.at,num)
        groups.append(dict(code=num,scenes=len(set(phases)),frames=s.n))
    seams=[join(records[r.at-1],records[r.at],r.at) for r in reels[1:]]
    report=dict(camera=camera(records),content=groups,projection_deltas=seams)
    return report,records


def match_shots(reels,out,packets,images,deltas,keys):
    verified={}
    for r in reels:
        code=r.info["code"]
        filename=out/f"{code}.npz"
        cert=read(out/f"{code}.json")
        ensure(cert["source"]==r.info["sha256"] and cert["vectors"]==digest(filename) and
                cert["inspector"]==digest(HERE/"inspect_sections.py"),"stale validation "+code)
        must(r.at in keys,"missing-key",r.at,code)
        with np.load(filename) as saved:
            equal(saved["coded"][r.first:r.end],packets[r.at:r.out],"access-unit",r.at)
            equal(saved["images"][r.first:r.end],images[r.at:r.out],"decode",r.at)
            equal(saved["differences"][r.first+1:r.end,None],deltas[r.at+1:r.out,None],"rhythm",r.at+1)
        verified[code]=dict(frames=cert["decoded"],peak=cert["change_p50_p95_p99_peak"][-1],sha256=cert["source"])
    changes=[round(float(deltas[r.at]),5) for r in reels[1:]]
    must(max(changes)<1.7,"join-image",int(np.argmax(changes)),max(changes))
    return dict(originals=verified,source_frames=sum(r["frames"] for r in verified.values()),
                matched_packets=len(packets),matched_thumbnails=len(images),seam_differences=changes)


def tone_check(control,received,idx):
    a=np.asarray(control,"f8").ravel()
    b=np.asarray(received,"f8").ravel()
    dot=float(np.dot(a,b)/math.sqrt(max(1.,np.dot(a,a)*np.dot(b,b))))
    must(dot>.94,"listen",idx,dot)
    return round(dot,6)


def inspect_audio(movie,reels,folder):
    pcmfile=folder/"full.wav"
    s=read(folder/"sound.json")
    ensure(digest(pcmfile)==s["sha"] and [i["frame"] for i in s["cross"]]==[r.at for r in reels[1:]],"edits")
    hz,x=wavfile.read(pcmfile,mmap=True)
    total=reels[-1].out*BLOCK
    ensure(hz==HZ and x.shape==(total,2),"pcm")
    cross=[]
    for j,r in enumerate(reels):
        begin=HANDLE if j else 0
        stop=r.n*BLOCK-(HANDLE if j<len(reels)-1 else 0)
        src=pcm(r)
        ensure(np.array_equal(x[r.at*BLOCK+begin:r.at*BLOCK+stop],src[r.first*BLOCK+begin:r.first*BLOCK+stop]),r.title)
        if j:
            prev=reels[j-1]
            i=r.at*BLOCK
            k=np.linspace(0.,1.,2*HANDLE)
            phi=.25*math.pi*(1.-np.cos(k*math.pi))
            lead=pcm(prev)[prev.end*BLOCK-HANDLE:prev.end*BLOCK+HANDLE]
            follow=src[r.first*BLOCK-HANDLE:r.first*BLOCK+HANDLE]
            expect=lead*np.cos(phi[:,None])+follow*np.sin(phi[:,None])
            error=np.max(np.abs(x[i-HANDLE:i+HANDLE].astype("f8")-expect))
            must(error<=.50001,"blend",i,float(error))
            cross.append(round(float(error),6))
    voice=reels[8]
    ensure(voice.info["code"]=="A08","listening window")
    events=read(voice.wav.parent/"audio.json")["cues"]
    listen=[int(round((voice.at-voice.first)*BLOCK+t*HZ)) for t in events]
    must(len(listen)==3,"cues",voice.at,listen)
    proc=subprocess.Popen(["ffmpeg","-v","error","-nostdin","-xerror","-i",str(movie),"-vn","-map","0:a:0",
        "-f","s16le","-"],stdout=subprocess.PIPE)
    sum2=err=peak=0.
    corr=[]
    floor=1.
    unit=HZ*5
    try:
        for start in range(0,total,unit):
            m=min(unit,total-start)
            data=proc.stdout.read(4*m)
            must(len(data)==4*m,"truncated audio",start,len(data))
            v=np.frombuffer(data,"<i2").reshape(m,2).astype("f4")
            ref=x[start:start+m].astype("f4")
            peak=max(peak,float(np.max(np.abs(v))))
            sum2+=float(np.sum(v*v,dtype="f8"))
            err+=float(np.sum((v-ref)**2,dtype="f8"))
            level=np.sqrt(np.mean(v.reshape(-1,BLOCK*2)**2,axis=1))/32768.
            valid=level[max(0,2*FPS-start//BLOCK):min(m//BLOCK,(total-start)//BLOCK-2*FPS)]
            if valid.size:
                floor=min(floor,float(valid.min()))
            for i in listen:
                a,b=max(i,start),min(i+HZ*2,start+m)
                if b-a>=HZ//3:
                    corr.append((i/HZ,tone_check(ref[a-start:b-start],v[a-start:b-start],i)))
        pad=proc.stdout.read()
        must(len(pad)%4==0 and len(pad)<4096,"padding",total,len(pad))
    finally:
        proc.stdout.close()
        if sys.exc_info()[0] is not None:
            proc.terminate()
        rc=proc.wait()
    ensure(rc==0,"AAC decoding")
    peak/=32768.
    rms=math.sqrt(sum2/(total*2))/32768.
    snr=10.*math.log10(sum2/max(1.,err))
    must(.017<rms<.112 and peak<.985 and floor>.0001 and snr>20.,"levels",-1,(rms,peak,floor,snr))
    must(set(q[0] for q in corr)==set(i/HZ for i in listen),"listening windows",voice.at,corr)
    return dict(rate=HZ,samples=total,padding_samples=len(pad)//4,peak_db=round(20.*math.log10(peak),2),
        rms_db=round(20.*math.log10(rms),2),snr_db=round(snr,2),min_interior_rms=floor,
        crossfade_samples=2*HANDLE,max_rounding_lsb=max(cross),mic_correlation=corr)

def selftest(reels,chapters,records,encoded,decoded_frames):
    tests={}
    def reject(label,fn):
        try:
            fn()
        except Reject as exc:
            tag,n,value=exc.args[0]
            ensure(tag==label,(label,tag))
            tests[label]=n
        else:
            raise ValueError("missed "+label)
    s=reels[7]
    n=s.at
    chapter_copy=list(chapters)
    chapter_copy[7]=dict(chapter_copy[7],start_time=str((n+1)/FPS))
    reject("chapter-time",lambda:boundaries(chapter_copy,reels))
    reject("chapter-count",lambda:boundaries(chapters[:-1],reels))
    reject("chapter-title",lambda:boundaries([*chapters[:1],chapters[2],chapters[1],*chapters[3:]],reels))
    source=encoded[n:n+25]
    reject("access-unit",lambda:equal(source,encoded[n+1:n+26],"access-unit",n))
    reject("decode",lambda:equal(decoded_frames[n:n+25],decoded_frames[n+1:n+26],"decode",n))
    wrong_delta=np.diff(decoded_frames[n:n+25].astype("i2"),axis=0).mean(axis=1)[:,None]
    reject("rhythm",lambda:equal(wrong_delta,np.roll(wrong_delta,1,axis=0),"rhythm",n))
    reject("projection",lambda:join(records[n-1],records[n+12*FPS],n))
    reject("labels",lambda:join(records[n-1],dict(records[n],text=records[n+4*FPS]["text"]),n))
    reject("camera",lambda:camera([records[n],dict(records[n],az=records[n]["az"]+11.),records[n]]))
    v=pcm(reels[8])
    a=int(281.5*HZ)
    reject("listen",lambda:tone_check(v[a:a+HZ],v[a+BLOCK:a+HZ+BLOCK],a))
    return tests


def review(d,book):
    cv2.setNumThreads(2)
    reels=load_reels(book)
    ensure([r.item() for r in reels]==read(d/"edit.json"),"different input")
    folder=d/"mix01"
    out=d/"compare"
    out.mkdir(exist_ok=True)
    movie=folder/FILENAME
    n=reels[-1].out
    chapters=header(movie,reels)
    print("chapters",len(chapters),n,flush=True)
    motion,records=shot_notes(reels)
    print("camera",motion["camera"],motion["projection_deltas"],flush=True)
    inspect(reels[0].src,reels[0].info,out)
    for r in reels[1:-1]:
        if not (out/(r.info["code"]+".json")).is_file():
            inspect(r.src,r.info,out)
    aud=inspect_audio(movie,reels,folder)
    print("sound",aud,flush=True)
    h,keys=coded(movie,n)
    print("packets",len(h),flush=True)
    f,delta,quality=decoded(movie,n)
    print("master",quality,flush=True)
    matched=match_shots(reels,out,h,f,delta,keys)
    print("joins",matched["seam_differences"],flush=True)
    tests=selftest(reels,chapters,records,h,f)
    checks={k:digest(HERE/(k+".py")) for k in ("inspect_sections","assemble_program","review_program","review","a00",
                                              "archive_clock","design_time")}
    record=dict(code="A00",name=movie.name,bytes=movie.stat().st_size,sha256=digest(movie),fps=FPS,dimensions=[WIDTH,HEIGHT],
        seconds=n/FPS,chapters=[r.item() for r in reels],picture=quality,motion=motion,sound=aud,comparison=matched,
        negative=tests,checks=checks,content=reels[0].info["content"])
    dump(folder/"review.json",record)
    print("verified",record["name"],record["bytes"],record["seconds"],tests,flush=True)


if __name__=="__main__":
    review(*config())
