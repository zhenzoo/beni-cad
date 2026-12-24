from field_director import *
import shutil

BASE=STORY/"edit"
CUTS=[0,72,156,219,265,282,371,447,591,648,683,721,791,END]
def path(a):
    return BASE/f"{a:04}.h264"
def render(a,b):
    BASE.mkdir(exist_ok=True)
    target=path(a)
    enc=subprocess.Popen(["ffmpeg","-nostdin","-v","error","-y","-f","rawvideo","-pix_fmt","bgr24","-s","1920x1080","-r","24","-i","pipe:0",
     "-vcodec","libx264","-bf","0","-threads","3","-preset","veryfast","-crf","15","-pix_fmt","yuv420p","-g","48","-f","h264",str(target)],stdin=subprocess.PIPE)
    t=time.perf_counter()
    book=[]
    try:
        for f in range(a,b):
            frame,notes=draw(f)
            if frame.shape!=(1080,1920,3) or frame.dtype!=np.uint8:raise IOError(f)
            enc.stdin.write(memoryview(np.ascontiguousarray(frame)).cast('B'))
            book.append(dict(frame=f,digest=hashlib.sha256(frame.tobytes()).hexdigest(),**notes))
            if f in SAMPLE or f%24==0:
                cv2.imwrite(str(BASE/f"sample{f:04}.jpg"),frame,[cv2.IMWRITE_JPEG_QUALITY,98])
            if (f-a)%20==0:print("cut",a,"frame",f,round(time.perf_counter()-t,2),flush=True)
    finally:
        enc.stdin.close()
        result=enc.wait()
    if result:raise IOError(result)
    target.with_suffix(".json").write_text(json.dumps(dict(start=a,end=b,hash=digest(target),events=book),ensure_ascii=False,default=lambda o:o.item()),"utf8")
    print("finished",a,b,round(time.perf_counter()-t,2),flush=True)
def join():
    audio,_,_,_=sound()
    base=BASE/"silent.h264"
    frames=[]
    with base.open("wb") as fp:
        for a,b in zip(CUTS,CUTS[1:]):
            target=path(a)
            doc=read(target.with_suffix(".json"))
            if doc["hash"]!=digest(target):raise IOError(a)
            records=doc["events"]
            if [f["frame"] for f in records]!=list(range(a,b)):raise RuntimeError(a)
            frames.extend(records)
            with target.open("rb") as source:shutil.copyfileobj(source,fp)
    f=BASE/"head.mp4"
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-fflags","+genpts","-r","24","-f","h264","-i",str(base),"-i",str(audio),
      "-c:v","copy","-video_track_timescale","24000","-c:a","aac","-b:a","288k","-movflags","+faststart",str(f)],check=True)
    check(f)
    (BASE/"layout.json").write_text(json.dumps(frames,ensure_ascii=False),"utf8")
    print("muxed",digest(f),flush=True)
def replay():
    from studio_screening import inspect
    p=BASE/"head.mp4"
    report=read(STORY/"sound_readback.json")
    if digest(p)!=report["actual"]:raise ValueError("picture changed")
    expected=read(BASE/"layout.json")
    if len(expected)!=END:raise ValueError("duration")
    def match(raw,i):
        ref,_=draw(i)
        if hashlib.sha256(ref.tobytes()).hexdigest()!=expected[i]["digest"]:raise ValueError(("plate changed",i))
        return ref
    inspect(p,END,SIZE,BASE,SAMPLE,SHOTS,match)
    pts=np.asarray(json.loads(subprocess.check_output(["ffprobe","-v","error","-of","json","-show_entries","packet=pts_time","-select_streams","v:0",str(p)]))["packets"])
    timebase=np.array([float(a["pts_time"]) for a in pts])
    if len(timebase)!=END or np.max(np.abs(timebase-np.arange(END)/SIZE))>.0001:raise ValueError("timestamps")
    if OUT.exists() and digest(OUT)!=report["actual"]:
        old=BASE/("previous-"+digest(OUT)[:10]+".mp4")
        if not old.exists():shutil.copyfile(OUT,old)
    shutil.copyfile(p,OUT)
    if digest(OUT)!=report["actual"]:raise ValueError("delivery")
    print(OUT,flush=True)
if __name__=="__main__":
    cv2.setNumThreads(2)
    for opt in sys.argv[1:]:
        if opt=="join":join()
        elif opt=="verify":replay()
        else:
            i=int(opt)
            render(CUTS[i],CUTS[i+1])
