from continuity_media import *
from intro_motion import PACK,BASE,alignment,projection,battery
from shot_design import View,ease
from leg_cut import frame
import pack_cut as title

def plates(first,second,check=True):
    foreground=read(first,"battery",check)
    whole=read(second,"batteryfull",check)
    if check and (set(foreground)!=set(range(PACK+1)) or set(whole)!=set(range(51))):raise ValueError("missing samples")
    for i,item in foreground.items():
        record=item[1]
        q=battery(i,True)
        if record["view"]!=json.loads(json.dumps(q["view"])):raise ValueError("frame")
        opacity=q["opacity"]
        if abs(record["weight"]+opacity-1.)>1.e-7:raise ValueError("coverage")
        a=raw(item)
        if opacity>0.:
            obj=whole[i]
            if abs(obj[1]["weight"]-opacity)>1.e-7:raise ValueError("render timing")
            m,n=View(**record["view"]),View(**obj[1]["view"])
            for v in ((-81.5,-26.,.5),(-81.5,26.,75.),(-79.2,-16.47,54.74),(-74.65,-31.41,37.9),(-45.,29.,33.76)):
                if np.max(abs(np.subtract(m.project(v),n.project(np.array(v)+q["world_delta"]))))>.01:raise ValueError("registration")
            a=reveal(a,raw(obj),opacity)
        yield i,a

def textplate(i):
    m=title.moment(0.)
    m.t=.16-.16*ease(i,58.,PACK)
    return title.lettering(m)

def images(first,second,check=True):
    art=textplate(0)
    for i,bgr in plates(first,second,check):
        if i>=58:art=textplate(i)
        pic=frame(bgr,i,draw=lambda f,d:art)
        if i==PACK:
            ref=next(video_frames(origin("03-battery")))
            diff=cv2.absdiff(small(pic),small(ref)).mean()
            print("matched camera",round(diff,3),"PSNR",round(cv2.PSNR(small(pic),small(ref)),1),flush=True)
            if check and diff>2.7:raise ValueError("exposure")
            if check:continue
        yield i,pic

def preview(first,second,job):
    root=safe_job(job)
    root.mkdir(parents=True,exist_ok=True)
    for i,y in images(first,second,False):
        write_thumb(root/(str(i)+".jpg"),y)
    write_thumb(root/"body.jpg",next(video_frames(origin("03-battery"))))

def sound():
    stamp=get(BASE/"pack_readback.json")
    wav=BASE/"pack.wav"
    if sha(wav)!=stamp["mix_sha256"] or sha(origin("03-battery"))!=stamp["mp4"]:raise ValueError("mix")
    return extend(wav,PACK,35.9)

def run(first,second,job):
    projection()
    sources=[Path(__file__),ROOT/"cad/intro_motion.py",ROOT/"blender/feature_intro.py",BASE/"pack.wav",BASE/"pack_readback.json",ROOT/"scripts/pack_cut.py",
        ROOT/"scripts/leg_cut.py",TAKES/first/"shots.json",TAKES/second/"shots.json"]
    author(job,"03-battery",(img for i,img in images(first,second)),sound(),PACK,sources,tail=True)

if __name__=="__main__":
    cv2.setNumThreads(2)
    mode,first,second,job=sys.argv[1:]
    (preview if mode=="test" else run)(first,second,job)
