from continuity_media import *
import module_entry as t
from itertools import islice

TRACKS={
    4:("trunk01/core.wav","trunk01/body_readback.json","mix_sha256","mp4",10.5,.38,(.47,.92)),
    5:("head01/signal.wav","head01/cards_readback.json","mix_sha256","mp4",11.65,.38,(.40,.49)),
    6:("ears03/story/location.wav","ears03/story/sound_readback.json","audio",None,12.71,.58,(.59,1.31)),
    7:("running01/motion.wav","running01/motion_readback.json",None,"movie",None,None,None)}

def inputs(n):
    return [Path(__file__),ROOT/"scripts/continuity_media.py",ROOT/"cad/module_entry.py",
        ROOT/"assets_audio/mixkit/spec.wav",*[WORK/f for f in TRACKS[n][:2]]]

def music(n):
    name=t.LABELS[n]
    wav,receipt,mixkey,filekey,offset,fade,span=TRACKS[n]
    doc=get(WORK/receipt)
    src=origin(name)
    if mixkey and sha(WORK/wav)!=doc[mixkey]:raise ValueError("stale mix")
    if filekey and sha(src)!=doc[filekey]:raise ValueError("stale film")
    rate,data=wavfile.read(WORK/wav)
    if rate!=FS or data.shape!=(get(OUT/(name+".json"))["n"]*FS//RATE,2):raise ValueError("audio length")
    qa=data.astype(float)/32767.
    encoded=audio(src)
    if db(rms(qa),rms(encoded[:len(qa)]-qa))<22.:raise ValueError("stale music")
    if n==7:return qa
    return extend(WORK/wav,t.PREFIX[n],offset,fade,span)

def prelude(folder,frames,clock,source):
    stream=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=has_b_frames","-of","json",str(source)]))["streams"][0]
    reorder=stream["has_b_frames"]
    if reorder==2:return encode(folder,frames,False,clock)
    if reorder!=0:raise ValueError(("unsupported reordering",reorder))
    dst=folder/"first.mp4"
    cmd=["ffmpeg","-nostdin","-v","error","-f","rawvideo","-pixel_format","bgr24","-s","1920x1080","-r",str(RATE),"-i","pipe:0",
        "-an","-vcodec","libx264","-bf","0","-preset","fast","-threads","4","-crf","14","-pix_fmt","yuv420p","-video_track_timescale",str(clock),str(dst)]
    refs=[]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as encoder:
        for i,img in enumerate(frames):
            if img.shape!=(1080,1920,3) or img.dtype!=np.uint8:raise ValueError(i)
            if i==0:write_thumb(folder/"cover.jpg",img)
            encoder.stdin.write(img.tobytes())
            refs.append(small(img))
    if encoder.returncode:raise ValueError("encoder")
    return dst,refs

def mux(folder,n,items,wave):
    name=t.LABELS[n]
    source=origin(name)
    dst=folder/(name+".mp4")
    if dst.exists():raise ValueError("choose a new run")
    initial=t.ACTIVE[n]
    first=t.SOURCE[n]
    sync=t.KEYFRAME[n]
    if not 0<first<=sync:raise ValueError("segment")
    span=t.PREFIX[n]+sync
    clock=int(trackinfo(source)[0]["time_base"].split("/")[1])
    def generate():
        for j,picture in enumerate(items):
            if j>=initial:raise ValueError("excess prelude")
            yield picture
        if j!=initial-1:raise ValueError("short prelude")
        if first!=sync:yield from islice(video_frames(source),first,sync)
    lead,refs=prelude(folder,generate(),clock,source)
    if len(refs)!=span:raise ValueError("encoder length")
    suffix=folder/"suffix.mp4"
    duration=int(trackinfo(source)[0]["nb_frames"])
    def run(*cmd):
        subprocess.run(["ffmpeg","-nostdin","-v","error",*map(str,cmd)],check=True)
    run("-ss",sync/RATE,"-i",source,"-c:v","copy","-map","0:v:0","-video_track_timescale",clock,suffix)
    data=trackinfo(suffix)[0]
    if int(data["nb_frames"])!=duration-sync or float(data["start_time"])!=0.:raise ValueError(("keyframe",data))
    listing=folder/"concat.txt"
    listing.write_text("file 'first.mp4'\nfile 'suffix.mp4'\n","utf8")
    picture=folder/"video.mp4"
    run("-f","concat","-safe",0,"-i",listing,"-map","0:v:0","-c:v","copy","-video_track_timescale",clock,picture)
    master=folder/"print.wav"
    total=duration+t.PREFIX[n]
    if len(wave)!=total*FS//RATE or np.abs(wave).max()>.92:raise ValueError("headroom")
    wavfile.write(master,FS,np.rint(wave*32767.).astype("<i2"))
    dest=source if n==7 else master
    rate=["-c:a","copy"] if n==7 else ["-c:a","aac","-b:a","288k"]
    run("-i",picture,"-i",dest,"-map","0:v:0","-map","1:a:0","-c:v","copy",*rate,
        "-video_track_timescale",clock,"-movflags","+faststart","-metadata","title=Beni   /   "+name,
        "-metadata","comment=Engineering reconstruction. Music: Digital Clouds / Alejandro Magana (Mixkit)",dst)
    return refs,dst,master

def readback(n,dst,master,wave,refs,sources):
    name=t.LABELS[n]
    src=origin(name)
    meta=get(OUT/(name+".json"))
    count=t.PREFIX[n]+meta["n"]
    cut=t.ACTIVE[n]
    first=t.SOURCE[n]
    span=t.PREFIX[n]+t.KEYFRAME[n]
    folder=dst.parent
    video,sound=trackinfo(dst)
    if (video["width"],video["height"],int(video["nb_frames"]),video["r_frame_rate"])!=(1920,1080,count,"24/1"):raise ValueError("picture")
    if (sound["sample_rate"],sound["channels"])!=("48000",2):raise ValueError("stereo")
    if max(abs(float(r["duration"])-count/RATE)+abs(float(r["start_time"])) for r in (video,sound))>.0011:raise ValueError("sync")
    data=subprocess.check_output(["ffprobe","-v","error","-select_streams","v","-show_entries","packet=pts","-of","json",str(dst)])
    pts=sorted(int(a["pts"]) for a in json.loads(data)["packets"])
    if pts!=[i*int(video["time_base"].split("/")[1])//RATE for i in range(count)]:raise ValueError("cadence")
    timing=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v","-show_entries","stream=avg_frame_rate:packet=dts","-of","json",str(dst)]))
    if timing["streams"][0]["avg_frame_rate"]!=f"{RATE}/1" or set(np.diff([int(x["dts"]) for x in timing["packets"]]))!={pts[1]}:raise ValueError("decoding cadence")
    encoded=audio(dst)
    if abs(len(encoded)-len(wave))>1024:raise ValueError("audio frames")
    if n==7 and not np.array_equal(audio(src),encoded):raise ValueError("action sound changed")
    snr=[db(rms(wave[:,q]),rms(wave[:,q]-encoded[:len(wave),q])) for q in (0,1)]
    peak=db(np.abs(encoded).max())
    if min(snr)<20. or peak>-.45:raise ValueError(("sound",snr,peak))
    clean=0
    delta=[]
    corners=[]
    quality=[]
    partial=[]
    last=None
    source=islice(video_frames(src),first,None)
    for i,img in enumerate(video_frames(dst)):
        now=small(img)
        if now.std()<5.:raise ValueError(("blank",i))
        if i<span:quality.append(cv2.PSNR(refs[i],now))
        if i>=cut:
            before=next(source)
            if i<span:partial.append(cv2.PSNR(before,img))
            else:
                if not np.array_equal(before,img):raise ValueError(("original tail",i))
                clean+=1
        delta.append(float(cv2.absdiff(now,last).mean()) if i else 0.)
        corners.append(float(now[:16,-22:].mean()))
        if i in [0,cut-1,cut,span,count-1]:write_thumb(folder/f"screen{i:04d}.jpg",img)
        last=now
    if i+1!=count or next(source,None) is not None or clean!=count-span:raise ValueError("frames missing")
    if min(quality)<32. or partial and min(partial)<36. or corners[0]>70.:raise ValueError(("grade",min(quality),min(partial,default=None),corners[0]))
    if n!=6 and delta[cut]>max(4.,meta["change"][first]*1.3):raise ValueError(("handoff",cut,delta[cut],meta["change"][first]))
    dependencies={p.relative_to(ROOT).as_posix():sha(p) for p in sources+inputs(n)}
    result=dict(name=name,sha=sha(dst),poster=sha(folder/"cover.jpg"),duration=count/RATE,frames=count,fps=RATE,prefix=cut,
        previous=sha(src),unchanged_frames=clean,prior_offset=t.PREFIX[n],action_start=first,
        preserved_keyframe=t.KEYFRAME[n],intermediate_psnr=min(partial,default=None),delta=delta,corner=corners,
        snr=snr,peak=peak,rms=db(rms(encoded)),min_psnr=min(quality),wav=sha(master),sources=dependencies,model=sha(ROOT/"web/assets/models/parts_manifest.json"))
    dump(folder/"verification.json",result)
    print("verified",name,count,clean,min(quality),min(partial,default=None),snr,peak,delta[cut-2:cut+2],flush=True)
    return result
