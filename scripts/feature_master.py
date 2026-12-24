from feature_letters import *
from studio_screening import inspect
import time,subprocess,shutil,hashlib,json

FPS=RATE
DURATION=FRAMES
EDITION=DATA/"cut02"
EDITION.mkdir(exist_ok=True)
FILM=EDITION/"beni_video1_teardown.mp4"
SAMPLER=sorted(set([t.start+p for t in SHOTS.values() for p in [3,t.frames//2,t.frames-4]]+[0,DURATION-1]))
NATIVE=ROOT/"cad/beni_assembly.FCStd"

@lru_cache(None)
def finger(f):return sha(f)

def signature():
    paths=["blender/shot_type.py","blender/shot_design.py","scripts/field_sound.py","scripts/assembly_edit.py","scripts/slate_finish.py","scripts/feature_letters.py","cad/feature_timeline.py","cad/feature_direction.py"]
    return {f.name:sha(f) for f in [MASTER,Path(__file__)]+[ROOT/s for s in paths]}
def digest(name):
    x=signature()
    if SHOTS[name].unit!="road":
        from feature_titles import inputs
        add=[ROOT/"scripts/feature_titles.py"]+inputs(name)
        x.update({f.name:sha(f) for f in add})
    return x

class Shot:
    def __init__(self):
        self.atlas={}
        self.native=finger(NATIVE)
        self.model=finger(MASTER)
        self.info={}
    def add(self,name,job,trial=False):
        root=DATA/job
        d=get(root/"shots.json")
        if (d["model"]!=self.model or d["drawing"]!=self.native or d["size"]!=[1920,1080]):raise ValueError((job,"geometry",self.native))
        if not trial and d["samples"]<9:raise ValueError(job)
        for file,value in d["sources"].items():
            if finger(ROOT/file)!=value:raise ValueError(("revision changed",job,file))
        local={}
        for tag,r in d["frames"].items():
            group,idx=tag.split("_")
            if name!=group:continue
            i=SHOTS[name].start+int(idx)
            if locate(i)[0].name!=name or tag!=key(name,int(idx)) or i in local:raise ValueError((name,i))
            path=root/r["file"]
            if not path.is_file() or (not trial and finger(path)!=r["sha"]):raise ValueError((job,tag))
            local[i]=path,r["sha"],r["readback"]
        if not local:raise ValueError((name,job))
        self.atlas.update(local)
        self.info.setdefault(name,[]).append(job)
    def load(self,name):
        slots=get(EDITION/(name+".json"))
        for job in slots["jobs"]:self.add(name,job)
    def test(self,job):
        for name in dict.fromkeys(k.split("_")[0] for k in get(DATA/job/"shots.json")["frames"]):self.add(name,job,True)
    def frame(self,i):
        name,j=locate(i)
        p,k,r=self.atlas[i]
        img=still(p)
        if img.shape!=(H,W,3):raise ValueError(p)
        if name.unit=="road":
            if abs(r["residual"])>.065:raise ValueError("floor")
            pic,m=roadcard(img,name.name,j)
        else:
            from feature_titles import framecard
            pic,m=framecard(img,name.name,j,r)
        return pic,dict(**m,motion=r)
def piece(a,b):
    return EDITION/f"range{a:04d}-{b-1:04d}.h264"
def encode(job,a,b):
    data=piece(a,b)
    name=locate(a)[0].name
    signs=digest(name)
    if data.with_suffix(".json").exists():
        old=get(data.with_suffix(".json"))
        if old["sources"]==signs and old["output"]==sha(data) and all(job.atlas[x["frame"]][1]==x["image"] for x in old["frames"]):
            print("preserved",a,b,flush=True)
            return
    for i in range(a,b):
        if i not in job.atlas:raise ValueError(("missing",i))
    cmd=["ffmpeg","-nostdin","-loglevel","error","-y","-f","rawvideo","-pix_fmt","bgr24","-s","1920x1080","-r",str(FPS),"-i","pipe:0","-filter_threads","1","-vf","scale=out_color_matrix=bt709:out_range=tv,format=yuv420p","-vcodec","libx264","-bf","0","-threads","2","-preset","fast","-crf","14","-g",str(FPS*2),"-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709","-f","h264",str(data)]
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
    if digest(name)!=signs:raise ValueError("edit changed")
    np.save(data.with_suffix(".npy"),np.stack(small))
    dump(data.with_suffix(".json"),dict(sources=signs,output=sha(data),time_s=time.monotonic()-start,frames=book))
    print("encoded",a,b,round(time.monotonic()-start,2),sha(data)[:12],flush=True)
def join(job):
    vid=EDITION/"picture.h264"
    reference=[]
    CUTS=[q.start for q in SHOTS.values()]+[DURATION]
    from feature_mix import decoded,BASE
    with vid.open("wb") as master:
        for a,b in zip(CUTS,CUTS[1:]):
            src=piece(a,b)
            r=get(src.with_suffix(".json"))
            if digest(locate(a)[0].name)!=r["sources"] or sha(src)!=r["output"]:raise ValueError(("rebuilt source",a))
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
    subprocess.run(["ffmpeg","-y","-loglevel","error","-fflags","+genpts","-r",str(FPS),"-f","h264","-i",str(vid),"-i",str(wav),"-c:v","copy","-video_track_timescale","24000","-c:a","aac","-b:a","288k","-movflags","+faststart","-metadata","title=Beni   /   感知与运动","-metadata","comment=Engineering reconstruction. Indicative internal design. Music: "+audio["music"]+" / "+audio["artist"]+" (Mixkit)",str(FILM)],check=True)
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
def do(job,fields):
    for spec in fields:
        group,*sources=spec.split(":")
        q=SHOTS[group]
        if sources:
            for src in sources:job.add(group,src)
        else:job.load(group)
        encode(job,q.start,q.end)
        dump(EDITION/(group+".json"),dict(jobs=job.info[group],settings=digest(group),duration=q.frames,track=sha(piece(q.start,q.end))))
def preview(job,name):
    folder=DATA/name/"view"
    folder.mkdir(exist_ok=True)
    job.test(name)
    for i,(path,_,_) in sorted(job.atlas.items()):
        pic,m=job.frame(i)
        if not cv2.imwrite(str(folder/path.name),pic,[cv2.IMWRITE_PNG_COMPRESSION,2]):raise IOError(path)
    print("frames",len(job.atlas),flush=True)
if __name__=="__main__":
    cv2.setNumThreads(2)
    job=Shot()
    args=sys.argv[1:]
    if not args:raise ValueError("arguments")
    if args[0]=="join":
        for s in SHOTS:job.load(s)
        join(job)
    elif args[0]=="test":
        for s in args[1:]:preview(Shot(),s)
    else:do(job,args)
