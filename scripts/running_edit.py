from field_sound import *
from running_sound import TAPE,sound,readback
from field_director import mask_plate
from pathlib import Path
import hashlib,subprocess,shutil,time
from studio_screening import inspect
MOVIE=ROOT/"deliveries/modules/07-motion.mp4"
SHOTS=TAPE/"shots02"
BASE=TAPE/"cut"
DOC=read(TAPE/"timeline.json")
FPS=DOC["fps"]
SEQ=DOC["rows"]
LENGTH=len(SEQ)
AUDIT=read(TAPE/"field_of_view.json")
DIMS=read(TAPE/"timing.json")["spec"]
ART=AUDIT["frames"]
BEND=read(TAPE/"bend02.json")
SCALE=DOC["radius"]
SAMPLE=[0,12,21,32,46,56,65,74,87,94,106,117,124,135,138,146,153,161,169,171,174,176,189,201,219,227,230,232,233,241,249,262,275,298,315,319,325,343,354,361,370,382,390,398,404,409,414,426,436,444,462,475,479]
CUTS=[0,64,120,157,176,228,247,317,363,442,LENGTH]
TARGETS=[0,11,18,28,46,60,75,85,89,95,112,135,138,147,168,176,197,210,226,236,257,276,310,317,326,344,358,371,390,409,417,437,456,471]
def compare_limit(tag):
    ref=read(TAPE/(tag+".json"))["electrical"]
    with np.load(TAPE/(tag+".npz")) as inp:
        dc=inp["I"]
        if not ref["known"] or abs(max(dc)-ref["peak_A"])>1e-6:raise RuntimeError(tag)
        limits=15.
        window=(dc>limits)
        dt=1000.*np.trapezoid(window.astype(float),inp["t"])
    if abs(dt-ref["above15_ms"])>1e-6 or int(window.sum())!=ref["above_15A"]:raise RuntimeError(tag)
    return limits,dt
def metric(h,en,cn,n,x,y,a):
    h.t(en,x,y,"bold",37,a,CHALK)
    h.t(cn,x,y+54,"cn",48,a,CHALK)
    h.t(n,x,y+122,"bold",58,a,SILVER)
def line_mark(h,shape,a,thick=1.66):
    if a<.003:return
    xyz=np.vstack(shape)
    x,y=np.floor(np.min(xyz,axis=0)-5.).astype(int)
    w,k=np.ceil(np.max(xyz,axis=0)-[x,y]+6).astype(int)
    panel=Image.new("RGBA",(w*3,k*3))
    pen=ImageDraw.Draw(panel)
    for seg in shape:
        pts=np.round((np.array(seg)-[x,y])*3.).astype(int)
        pen.line([tuple(q) for q in pts],fill=(*CHALK,round(233*a)),width=max(1,round(3*thick)),joint="curve")
    g=panel.resize((w,k),Image.Resampling.LANCZOS)
    h.im.paste(g,(x,y),g)
def scale_height(h,row,f,a):
    if a<.003:return
    v=View(**row["view"])
    point=ART[f]["ends"]["-1"]
    x,y,z=point["mm"]
    u,vv=point["px"]
    uu,b=v.project((x,y,0.))
    px=1508.
    if b+6.>1065. or vv<62.:raise ArithmeticError(("dimension",f,u,vv,uu,b))
    line_mark(h,[[(u+5.,vv),(px+19.,vv)],[(uu-28.,b),(px+19.,b)],[(px,vv+2.),(px,b-3.)],[(px-8.,vv+18.),(px,vv),(px+8.,vv+18.)],[(px-8.,b-18.),(px,b),(px+8.,b-18.)]],a)
    top=(b+vv)/2.-84.
    h.t("CLEARANCE",px+42,top,"bold",32,a,SILVER)
    h.t("轮底离地",px+42,top+43,"cn",42,a,CHALK)
    h.t(f"{z/10:.1f} cm",px+42,top+103,"bold",55,a,CHALK)
    h.points.extend([[u,vv],[uu,b]])
def speed(h,row,f,a):
    current=max(0.,float(row["speed"]))
    lim=float(DIMS["concrete_m_s"])
    pct=min(1.,current/lim)
    x,y=82.,781.
    h.t("GROUND SPEED",x,y-201,"bold",32,a,SILVER)
    h.t("行驶速度",x,y-153,"cn",45,a,CHALK)
    h.t(f"{current:.1f} m/s",x,y-86,"bold",77,a,CHALK)
    tick=[[(x,y+21),(x+423.,y+21)]]
    for i in range(17):
        u=x+423.*i/16.
        tick.append([(u,y+27.),(u,y+(44 if i%4==0 else 35))])
    line_mark(h,tick,a*.79)
    line_mark(h,[[(x,y+20),(x+423.*pct,y+20)]],a,4.)
    h.t("0",x-4,y+59,"mono",26,a,SILVER)
    h.t(str(round(lim)),x+430,y+59,"mono",26,a,SILVER,True)
    if f>=314:
        rpm=abs(current*1000./SCALE*60./math.tau)
        h.t(f"轮速   {rpm:.0f} rpm",x,y+145,"cn",38,a*ease(f,314,322),CHALK)
def finish_light(raw):
    base=cv2.bilateralFilter(raw,5,56.,1.44)
    gray=cv2.cvtColor(base,cv2.COLOR_BGR2GRAY)
    mix=cv2.addWeighted(base,.72,raw,.28,0.)
    dark=cv2.addWeighted(base,.23,raw,.77,0.)
    cv2.copyTo(dark,cv2.inRange(gray,0,68),mix)
    return mix
def motion_frame(img,f):
    row=SEQ[f]
    if img.shape!=(1080,1920,3):img=cv2.resize(img,(W,H),interpolation=cv2.INTER_CUBIC)
    if not img.flags.writeable:img=img.copy()
    else:img=np.ascontiguousarray(img)
    mask_plate(img,647 if 64<=f<91 else 763,.86)
    shade=1.
    if 357<=f<=368:shade=1.-.775*min(ease(f,357,363),1.-ease(f,363,368))
    if shade<.999:img=cv2.addWeighted(img,shade,blank(),1.-shade,0.)
    h=Text(f,img)
    if f<64:
        a=1.-ease(f,55,63)
        h.top("In *motion*","起身展开",a,80,111,92,69)
        metric(h,"STANDING HEIGHT","站立高度",f'{DIMS["standing_mm"][2]} mm',82,723,ease(f,6,15)*a)
    elif f<120:
        a=envelope(f,63,120,5,6)
        h.top("Wheel *drive*","双轮驱动",a,80,115,86,65)
        b=ease(f,77,90)*a
        metric(h,"DIFFERENTIAL TURN","差速转向",f'{BEND["speed_m_s"]:.1f} m/s · {BEND["goal_deg"]:.0f}°',82,716,b)
    elif f<157:
        a=envelope(f,119,157,4,4)
        h.top("Running *jump*","行进跳跃",a,80,115,86,65)
        metric(h,"WHEEL CLEARANCE","轮底离地",f'{row["peak"]/10.:.1f} cm',82,661,a)
        h.t(f'仿真峰值电流   {row["current"]:.1f} A',82,917,"cn",36,a,SILVER)
    elif f<247:
        a=envelope(f,156,247,5,6)
        h.top("At the *apex*","极限起跳",a,80,115,86,65)
        scale_height(h,row,f,envelope(f,175,228,6,5))
        b=a*ease(f,163,177)
        metric(h,"PEAK CURRENT","仿真峰值电流",f'{row["current"]:.1f} A',82,661,b)
        limit,dt=compare_limit(row["source"])
        if dt<=0. or row["current"]<=limit:raise RuntimeError("review current")
        h.t(f'高于 {limit:g} A  共 {dt:.0f} ms',82,917,"cn",36,b,SILVER)
    elif f<363:
        a=envelope(f,246,360,6,6)
        h.top("Full *sprint*","平地冲刺",a,80,115,82,64)
        speed(h,row,f,a*ease(f,247,256))
    elif f<442:
        a=envelope(f,363,442,6,7)
        h.top("Back *upright*","倒地回正",a,80,115,86,65)
        h.block("GROUND CONTACT","双轮重新着地" if f>=404 else "后壳与双橙角","动作复原",82,710,a*(envelope(f,382,404,6,3) if f<404 else ease(f,403,410)),scale=1.04)
    else:
        a=ease(f,441,448)
        h.write(heading("Beni",115),80,119,a,key="Beni")
        h.t("MOTION     /     07",83,278,"bold",31,a,SILVER)
    image,info=h.result()
    x0,y0,x1,y1=ART[f]["box"]["frame"]
    for key,(x,y,u,v) in info["boxes"]:
        if max(x,x0)<min(u,x1)-2 and max(y,y0)<min(v,y1)-2:
            raise ValueError(("over the product",f,key,(x,y,u,v),(x0,y0,x1,y1)))
    info.update(source=row["source"],clock_s=row["clock_s"])
    return image,info
def draw(f,folder=SHOTS):
    source=folder/f"{f:04}.png"
    if read(source.with_suffix(".json"))!=SEQ[f]:raise RuntimeError(("stale",source))
    return motion_frame(finish_light(still(source)),f)
def tryout():
    if AUDIT["timeline"]!=digest(TAPE/"timeline.json") or any(AUDIT["fail"].values()):raise RuntimeError("trajectory")
    for f in range(LENGTH):motion_frame(blank(),f)
    print("layout checked",LENGTH,flush=True)
def test(frames):
    p=TAPE/"look"
    p.mkdir(exist_ok=True)
    for i in frames:
        for tag in ["shots02","test01","velo01"]:
            raw=TAPE/tag/f"{i:04}.png"
            if raw.exists() and raw.with_suffix(".json").is_file():break
        else:continue
        img,info=motion_frame(finish_light(still(raw)),i)
        cv2.imwrite(str(p/f"{i:04}.png"),img,[cv2.IMWRITE_PNG_COMPRESSION,1])
        print(i,len(info["boxes"]),end=" ",flush=True)
def path(a):return BASE/f"{a:04}.h264"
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
    audio,_=sound()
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
    f=BASE/"motion.mp4"
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-fflags","+genpts","-r","24","-f","h264","-i",str(base),"-i",str(audio),
      "-c:v","copy","-video_track_timescale","24000","-c:a","aac","-b:a","288k","-movflags","+faststart",str(f)],check=True)
    readback(f)
    (BASE/"layout.json").write_text(json.dumps(frames,ensure_ascii=False),"utf8")
    print("muxed",digest(f),flush=True)
def replay():
    from studio_screening import inspect
    p=BASE/"motion.mp4"
    report=read(TAPE/"motion_readback.json")
    if digest(p)!=report["movie"]:raise ValueError("picture changed")
    expected=read(BASE/"layout.json")
    if len(expected)!=LENGTH:raise ValueError("duration")
    def match(raw,i):
        ref,_=draw(i)
        if hashlib.sha256(ref.tobytes()).hexdigest()!=expected[i]["digest"]:raise ValueError(("plate changed",i))
        return ref
    inspect(p,LENGTH,FPS,BASE,SAMPLE,SHOTS,match)
    pts=np.asarray(json.loads(subprocess.check_output(["ffprobe","-v","error","-of","json","-show_entries","packet=pts_time","-select_streams","v:0",str(p)]))["packets"])
    timebase=np.array([float(a["pts_time"]) for a in pts])
    if len(timebase)!=LENGTH or np.max(np.abs(timebase-np.arange(LENGTH)/FPS))>.0001:raise ValueError("timestamps")
    if MOVIE.exists() and digest(MOVIE)!=report["movie"]:
        old=BASE/("previous-"+digest(MOVIE)[:10]+".mp4")
        if not old.exists():shutil.copyfile(MOVIE,old)
    shutil.copyfile(p,MOVIE)
    if digest(MOVIE)!=report["movie"]:raise ValueError("delivery")
    print(MOVIE,flush=True)
if __name__=="__main__":
    cv2.setNumThreads(2)
    for opt in sys.argv[1:]:
        if opt=="join":join()
        elif opt=="check":tryout()
        elif opt=="test":test(TARGETS)
        elif opt=="verify":replay()
        elif opt=="all":test(SAMPLE)
        else:
            n=int(opt)
            render(CUTS[n],CUTS[n+1])
