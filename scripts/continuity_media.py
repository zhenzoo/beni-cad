from pathlib import Path
from functools import lru_cache
from scipy.io import wavfile
import numpy as np
import cv2
import os,subprocess,sys,json,shutil,tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender"),str(ROOT/"scripts")]
from assembly_sources import WORK,AS_BUILT,sha,dump,get
from beni_audio import FS,load,ramp,rms,db
from intro_motion import RATE

OUT=AS_BUILT/"continuity"
ORIGINAL=OUT/"first"
TAKES=AS_BUILT/"feature"
CURRENT=ROOT/"deliveries/modules"
POSTER=ROOT/"deliveries/video1_preview"

@lru_cache(None)
def checksum(path):return sha(path)

def read(job,part,actual=True):
    folder=TAKES/job
    d=get(folder/"shots.json")
    if d["size"]!=[1920,1080] or actual and d["samples"]<9:raise ValueError(job)
    for key,h in d["sources"].items():
        if h!=checksum(ROOT/key):raise ValueError((key,job,"revision"))
    if d["model"]!=checksum(ROOT/"web/assets/models/parts_manifest.json"):raise ValueError(job)
    result={}
    for tag,p in d["frames"].items():
        group,i=tag.rsplit("_",1)
        if group!=part:continue
        file=folder/p["file"]
        if checksum(file)!=p["sha"]:raise ValueError((job,tag))
        result[int(i)]=(file,p["readback"])
    if not result:raise ValueError((job,part))
    return result

@lru_cache(3)
def tonemap(power):
    a=(np.arange(256,dtype="f4")/255.)**power
    b=np.rint(255.*(np.arange(16385,dtype="f4")/16384.)**(1./power)).astype("u1")
    return a,b

def reveal(front,back,level,power=1.58):
    if level<=0:return front
    if level>=1:return back
    a,b=tonemap(power)
    mixed=cv2.addWeighted(cv2.LUT(front,a),1.-level,cv2.LUT(back,a),level,0.)
    return b[np.rint(mixed*16384.).astype("u2")]

def raw(row):
    data=cv2.imread(str(row[0]),cv2.IMREAD_COLOR)
    if data is None or data.shape!=(1080,1920,3):raise ValueError(row[0])
    return data

def origin(name):
    path=ORIGINAL/(name+".mp4")
    if sha(path)!=get(OUT/"before.json")[path.name]["sha"]:raise ValueError(path)
    return path

def audio(src):
    return np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-i",str(src),"-map","0:a:0","-ar","48000","-ac","2","-f","f32le","-"]),"<f4").reshape(-1,2).astype(float)

def extend(wav,prefix,offset,fade=.38,span=(.49,.99)):
    rate,orig=wavfile.read(wav)
    if rate!=FS or orig.dtype!=np.dtype("int16"):raise ValueError(wav)
    orig=orig.astype(float)/32767.
    k=round(offset*FS)
    lead=prefix*FS//RATE
    source=load("spec.wav").astype(float)
    if k<lead:raise ValueError("music handle")
    a,b=(round(t*FS) for t in span)
    n=source[k+a:k+b]
    gain=np.sum(orig[a:b]*n)/np.sum(n*n)
    agreement=np.corrcoef(orig[a:b].ravel(),n.ravel())[0,1]
    if agreement<.96:raise ValueError(("unrelated score",agreement))
    prefixbed=source[k-lead:k]*gain*ramp(np.arange(lead)/FS,0.,.42)[:,None]
    frames=round(fade*FS)
    head=orig.copy()
    head[:frames]+=source[k:k+frames]*gain*(1.-ramp(np.arange(frames)/FS,0.,fade))[:,None]
    out=np.vstack([prefixbed,head])
    print("alignment",round(agreement,6),"peak",round(float(np.abs(out).max()),4))
    if not np.array_equal(out[lead+frames:],orig[frames:]):raise ValueError("tail")
    return out

def video_frames(file):
    v=cv2.VideoCapture(str(file),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    if v.get(cv2.CAP_PROP_FPS)!=RATE:raise ValueError(file)
    try:
        while True:
            ok,bgr=v.read()
            if not ok:break
            if bgr.shape!=(1080,1920,3):raise ValueError(file)
            yield bgr
    finally:v.release()

def small(bgr):
    return cv2.resize(bgr,(320,180),interpolation=cv2.INTER_AREA)

def safe_job(tag):
    if not tag or not tag.isalnum():raise ValueError(tag)
    return OUT/tag

def write_thumb(dest,bgr):
    if not cv2.imwrite(str(dest),bgr,[cv2.IMWRITE_JPEG_QUALITY,97,cv2.IMWRITE_JPEG_SAMPLING_FACTOR,cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]):raise OSError(dest)

def encode(folder,images,bt=False,clock=12288):
    dst=folder/"first.mp4"
    values=["-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709","-vf","scale=out_color_matrix=bt709"] if bt else []
    cmd=["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pixel_format","bgr24","-s","1920x1080","-r",str(RATE),"-i","pipe:0",
         "-an","-vcodec","libx264","-preset","fast","-threads","4","-crf","14","-pix_fmt","yuv420p","-video_track_timescale",str(clock)]+values+[str(dst)]
    enc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    refs=[]
    try:
        for i,img in enumerate(images):
            if img.shape!=(1080,1920,3) or img.dtype!=np.uint8:raise ValueError(i)
            if i==0:write_thumb(folder/"cover.jpg",img)
            enc.stdin.write(img.tobytes())
            refs.append(small(img))
            if i%36==0:print("grade",i,flush=True)
    finally:
        enc.stdin.close()
        status=enc.wait()
    if status:raise ValueError("encoder")
    return dst,refs

def trackinfo(dst):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=codec_type,r_frame_rate,width,height,start_time,duration,nb_frames,time_base,channels,sample_rate","-of","json",str(dst)]))["streams"]

def author(job,name,images,wave,n,sources,tail=False,bt=False):
    folder=safe_job(job)
    folder.mkdir(exist_ok=True)
    src=origin(name)
    dst=folder/(name+".mp4")
    if dst.exists():raise ValueError("new edition required")
    clock=int(trackinfo(src)[0]["time_base"].split("/")[1]) if tail else 24000
    lead,refs=encode(folder,images,bt,clock)
    if len(refs)!=n:raise ValueError("length")
    prefix=n
    if tail:
        n+=get(OUT/(name+".json"))["n"]
        txt=folder/"concat.txt"
        txt.write_text("file 'first.mp4'\nfile '../first/"+src.name+"'\n","utf8")
        joined=folder/"picture.mp4"
        subprocess.run(["ffmpeg","-y","-v","error","-f","concat","-safe","0","-i",str(txt),"-an","-map","0:v:0","-c:v","copy","-video_track_timescale",str(clock),str(joined)],check=True)
    else:joined=lead
    wav=folder/"print.wav"
    if wave.shape!=(round(FS*n/RATE),2) or np.max(np.abs(wave))>.94:raise ValueError(("sound",wave.shape,np.max(np.abs(wave))))
    wavfile.write(wav,FS,np.rint(wave*32767.).astype("<i2"))
    subprocess.run(["ffmpeg","-y","-v","error","-i",str(joined),"-i",str(wav),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","288k","-video_track_timescale",str(clock),"-movflags","+faststart","-metadata","title=Beni   /   "+name,"-metadata","comment=Engineering reconstruction. Music: Digital Clouds / Alejandro Magana (Mixkit)",str(dst)],check=True)
    video,sound=trackinfo(dst)
    if int(video["nb_frames"])!=n or video["r_frame_rate"]!=str(RATE)+"/1" or sound["channels"]!=2 or sound["sample_rate"]!="48000":raise ValueError("track")
    if any(abs(float(r["duration"])-n/RATE)>.0011 or abs(float(r["start_time"]))>.0001 for r in (video,sound)):raise ValueError("sync")
    decoded=audio(dst)
    if abs(len(decoded)-len(wave))>1024:raise ValueError("audio drift")
    o=min(len(decoded),len(wave))
    snr=[db(rms(wave[:o,q]),rms(wave[:o,q]-decoded[:o,q])) for q in (0,1)]
    peak=db(np.abs(decoded).max())
    if min(snr)<20. or peak>-.45:raise ValueError(("audio",snr,peak))
    r=video_frames(src) if tail else iter(())
    counts=0
    quality=[]
    delta=[]
    corners=[]
    last=None
    for i,bgr in enumerate(video_frames(dst)):
        image=small(bgr)
        if i<prefix:
            quality.append(cv2.PSNR(refs[i],image))
        else:
            ref=next(r)
            if not np.array_equal(ref,bgr):raise ValueError((i,"tail decoded pixels"))
            counts+=1
        delta.append(float(cv2.absdiff(image,last).mean()) if i else 0.)
        if image.std()<5.:raise ValueError(("blank",i))
        corners.append(float(image[:16,-22:].mean()))
        last=image
        if i==0 or i==prefix-1 or i==prefix or i==n-1:write_thumb(folder/f"screen{i:04d}.jpg",bgr)
    if i+1!=n or next(r,None) is not None or min(quality)<32.:raise ValueError(("decode",min(quality),i,n))
    if tail and max(delta[prefix-1:prefix+2])>3.:raise ValueError(("edit jump",delta[prefix-1:prefix+2]))
    if corners[0]>70:raise ValueError("bright studio")
    dependencies={p.relative_to(ROOT).as_posix():sha(p) for p in sources+[Path(__file__)]}
    result=dict(name=name,sha=sha(dst),poster=sha(folder/"cover.jpg"),duration=n/RATE,frames=n,fps=RATE,prefix=prefix,
        previous=sha(src),unchanged_frames=counts,delta=delta,corner=corners,snr=snr,peak=peak,rms=db(rms(decoded)),
        min_psnr=min(quality),wav=sha(wav),sources=dependencies,model=sha(ROOT/"web/assets/models/parts_manifest.json"))
    dump(folder/"verification.json",result)
    print("review",name,n,"identical",counts,"psnr",round(min(quality),1),"snr",snr,"peak",peak,"rms",result["rms"],"motion",max(delta[:prefix]),np.argmax(delta[:prefix]),"join",delta[prefix-2:prefix+2],flush=True)
    return result

def install(job,poster=False):
    work=safe_job(job)
    info=get(work/"verification.json")
    name=info["name"]
    if info["previous"]!=sha(origin(name)) or info["poster"]!=sha(work/"cover.jpg"):raise ValueError("version")
    if any(sha(ROOT/f)!=h for f,h in info["sources"].items()) or sha(ROOT/"web/assets/models/parts_manifest.json")!=info["model"]:raise ValueError("source changed")
    path=OUT/"installed.json"
    state=get(path) if path.is_file() else {}
    actions=[(work/(name+".mp4"),CURRENT/(name+".mp4"),info["sha"])]
    if poster:actions.append((work/(name+".jpg"),CURRENT/(name+".jpg"),info["sheet"]))
    edits=[]
    for src,dst,h in actions:
        previous=get(OUT/"before.json")[dst.name]["sha"]
        if sha(src)!=h or sha(ORIGINAL/dst.name)!=previous or sha(dst) not in (previous,state.get(dst.name,{}).get("sha"),h):raise ValueError(("unexpected source",dst))
        if dst.suffix==".mp4" and ("../deliveries/modules/"+dst.name) not in (ROOT/"web/index.html").read_text("utf8"):raise ValueError("viewer")
        with tempfile.NamedTemporaryFile(dir=dst.parent,prefix="."+dst.stem+"-",suffix=".partial",delete=False) as temp,src.open("rb") as handle:
            shutil.copyfileobj(handle,temp)
            pending=Path(temp.name)
        if sha(pending)!=h:raise ValueError("truncated")
        edits.append((pending,dst,h))
    for pending,dst,h in edits:
        os.replace(pending,dst)
        if sha(dst)!=h:raise ValueError(dst)
        state[dst.name]=dict(sha=h,job=job,review=sha(work/"verification.json"))
        dump(path,state)
        print(dst,sha(dst),flush=True)
    pic=POSTER/(job+"-"+name+".jpg")
    shutil.copyfile(work/"cover.jpg",pic)
    if sha(pic)!=info["poster"]:raise ValueError(pic)
    print(pic)

if __name__=="__main__":
    if sys.argv[1]=="install":install(sys.argv[2],"--poster" in sys.argv)
