from assembly_edit import *
from assembly_mix import decoded,BASE
from studio_screening import inspect
import zlib

EDITION=BASE/"cut02"
EDITION.mkdir(exist_ok=True)
TEXT=ROOT/"scripts/assembly_edit.py"
MATTE=ROOT/"scripts/slate_finish.py"
CODE=ROOT/"cad/assembly_director.py"
FILM=EDITION/"08-assembly.mp4"

def signature():
    return {f.name:sha(f) for f in [TEXT,MATTE,CODE,Path(__file__),ROOT/"blender/shot_type.py",ROOT/"scripts/field_sound.py",ROOT/"cad/assembly_take.py",PANEL,STAGE/"release_audit.json"]}
def piece(a,b):
    return EDITION/f"range{a:04d}-{b-1:04d}.h264"
def encode(job,a,b):
    data=piece(a,b)
    signs=signature()
    if data.with_suffix(".json").exists():
        old=get(data.with_suffix(".json"))
        if old["sources"]==signs and old["output"]==sha(data) and all(job.atlas[x["frame"]][1]==x["image"] for x in old["frames"]):
            print("preserved",a,b,flush=True)
            return
    for i in range(a,b):
        if i not in job.atlas:raise ValueError(("missing",i))
    cmd=["ffmpeg","-nostdin","-loglevel","error","-y","-f","rawvideo","-pix_fmt","bgr24","-s","1920x1080","-r",str(FPS),"-i","pipe:0","-filter_threads","1","-vf","scale=out_color_matrix=bt709:out_range=tv,format=yuv420p","-vcodec","libx264","-bf","0","-threads","2","-preset","veryfast","-crf","14","-g",str(FPS*2),"-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709","-f","h264",str(data)]
    enc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    book=[]
    small=[]
    start=time.monotonic()
    try:
        for i in range(a,b):
            img,meta=job.frame(i)
            if img.shape!=(1080,1920,3) or not img.flags.c_contiguous or img.dtype!=np.uint8:raise ValueError(("frame",i))
            enc.stdin.write(memoryview(img).cast("B"))
            small.append(cv2.resize(img,(320,180),interpolation=cv2.INTER_AREA))
            book.append(dict(frame=i,image=job.atlas[i][1],source=job.atlas[i][0].relative_to(ROOT).as_posix(),sha=hashlib.sha256(img).hexdigest(),**meta))
            if i in SAMPLER or i in (a,b-1):cv2.imwrite(str(EDITION/f"source{i:04d}.png"),img,[cv2.IMWRITE_PNG_COMPRESSION,2])
            if i==a or i%18==0:print("finishing",i,round(time.monotonic()-start,2),flush=True)
    finally:
        enc.stdin.close()
        rc=enc.wait()
    if rc!=0:raise IOError(rc)
    if signature()!=signs:raise ValueError("edit changed")
    np.save(data.with_suffix(".npy"),np.stack(small))
    dump(data.with_suffix(".json"),dict(sources=signs,output=sha(data),time_s=time.monotonic()-start,frames=book))
    print("encoded",a,b,round(time.monotonic()-start,2),sha(data)[:12],flush=True)
def join(job):
    vid=EDITION/"assembly.h264"
    reference=[]
    current=signature()
    with vid.open("wb") as master:
        for a,b in zip(CUTS,CUTS[1:]):
            src=piece(a,b)
            r=get(src.with_suffix(".json"))
            if current!=r["sources"] or sha(src)!=r["output"]:raise ValueError(("rebuilt source",a))
            if [x["frame"] for x in r["frames"]]!=list(range(a,b)):raise ValueError("timeline gap")
            for row in r["frames"]:
                if row["image"]!=job.atlas[row["frame"]][1]:raise ValueError("render changed")
            ref=np.load(src.with_suffix(".npy"))
            if len(ref)!=b-a:raise ValueError(a)
            reference.append(ref)
            with src.open("rb") as piece_in:shutil.copyfileobj(piece_in,master)
    wav=BASE/"inside.wav"
    audio=get(BASE/"sound.json")
    if sha(wav)!=audio["sha"] or audio["seconds"]!=DURATION/FPS:raise ValueError("wrong audio")
    subprocess.run(["ffmpeg","-y","-loglevel","error","-fflags","+genpts","-r",str(FPS),"-f","h264","-i",str(vid),"-i",str(wav),"-c:v","copy","-video_track_timescale","24000","-c:a","aac","-b:a","288k","-movflags","+faststart","-metadata","title=Beni  /  08  ·  整机拆解与剖视","-metadata","comment=3D engineering reconstruction. Music: "+audio["music"]+" / "+audio["artist"]+" (Mixkit)",str(FILM)],check=True)
    decoded(FILM)
    inspect(FILM,DURATION,FPS,EDITION,SAMPLER)
    cap=cv2.VideoCapture(str(FILM))
    ref=np.concatenate(reference)
    stats=[]
    for i in range(DURATION):
        ok,img=cap.read()
        if not ok:raise ValueError(i)
        small=cv2.resize(img,(320,180),interpolation=cv2.INTER_AREA)
        stats.append([i,cv2.PSNR(ref[i],small),float(cv2.absdiff(ref[i],small).mean()),cv2.PSNR(ref[0],small)])
    cap.release()
    worst=min(stats,key=lambda x:x[1])
    print("compression",worst,"negative",min(x[3] for x in stats))
    if worst[1]<30 or min(x[3] for x in stats)>24:raise ValueError("image mismatch")
    dump(EDITION/"comparison.json",dict(shot=sha(FILM),differences=stats,minimum=worst))
def receipt():
    proof=get(EDITION/"screening.json")
    digest=sha(FILM)
    assert digest==proof["sha256"]==get(EDITION/"comparison.json")["shot"]==get(BASE/"sound_readback.json")["sha"]
    assert not proof["blank"] and abs(proof["seconds"]-DURATION/FPS)<.0001
    out=ROOT/"deliveries/modules"/FILM.name
    if out.is_file() and sha(out)!=digest:raise ValueError("avoid replacing delivery")
    if not out.exists():shutil.copyfile(FILM,out)
    assert sha(out)==digest
    print(str(out),out.stat().st_size,digest,flush=True)
def encode_list(folders):
    f=Shot()
    f.load()
    for a,b in zip(CUTS,CUTS[1:]):
        if a in folders:encode(f,a,b)

if __name__=="__main__":
    cv2.setNumThreads(2)
    if sys.argv[1]=="join":
        f=Shot()
        f.load()
        join(f)
    elif sys.argv[1]=="receipt":receipt()
    else:encode_list([int(v) for v in sys.argv[1:]])
