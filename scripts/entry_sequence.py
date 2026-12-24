from drive_sequence import *
from entry_join import mux,readback,inputs,music,t
from intro_motion import shift
from field_director import mask_plate
from leg_cut import frame as letter
import body_cut,card_cut
import running_edit as run
from itertools import islice

def originals(n,i):
    j=i-t.PREFIX[n]
    if n==4 and i>=52:return WORK/"trunk01/core/0000.png",ease(i,52,59)
    if n==5 and j>=42:return WORK/"head01/signal"/f"{j:04}.png",ease(j,41,44)
    if n==7 and j>=34:return WORK/"running01/shots02"/f"{j:04}.png",ease(j,34,45)
    return None,0.

def lettering(n,i,pic):
    state=t.profile(n,i)
    index=state["previous"]
    if n in (4,5):
        module=body_cut if n==4 else card_cut
        ref=module.at(index)
        ref.view=shift(state["camera"],-np.array(t.offset()))
        if not index:ref.t=.18*(1.-ease(i,t.PREFIX[n]-12,t.PREFIX[n]))
        def track(name,tip,value):
            if name=="text":
                if not i and abs(max(q[2] for q in tip)-t.MARKS[n][0])>.51:raise ValueError("opening type")
                return
            if name=="STEREO VISION":
                if np.linalg.norm(np.subtract(t.marks(state)[t.STEREO],tip))>3.2:raise ValueError(("lens",i))
            if name=="IMAGE SENSOR" and index>39:
                if not 400<tip[0]<1850:raise ValueError(("silicon",i))
        return letter(pic,ref,draw=lambda f,d:module.lettering(f,d,track))
    if n==6:
        mask_plate(pic,686,.41)
        h=Text(index,pic)
        a=1.-ease(index,67,72)
        h.t("BENI    /    06",79,83,"mono",31,a,DULL)
        h.top("The *gimbal*","头部云台",a,78,167,88,67)
        limit=m.rack()[0]["Head_Yaw_Limiter"]["detail"]["software_deg"]
        stop=get(WORK/"swivel02/details.json")["stops"]
        if stop["firmware_limit"]!=limit:raise ValueError("bearing")
        h.block("YAW","水平旋转",f'±{limit:g}°   ·   {stop["rate"]:g} rad/s',79,761,ease(index,14,26)*a)
        img,data=h.result()
    else:
        img,data=run.motion_frame(run.finish_light(pic),i)
    if not i and max(q[1][2] for q in data["boxes"])!=t.MARKS[n][0]:raise ValueError("caption")
    return img

def register(n,i,item,j):
    state=t.profile(n,i)
    view=state["camera"]
    s=item[1]
    for a,b in [("unit","unit"),("clock","clock"),("previous","previous"),("solid","primary"),("second","overlay"),("mix","mix"),("shift","shift"),("yaw","yaw")]:
        if s[a]!=state[b]:raise ValueError(("state",n,i,a,b))
    for k,v in vars(view).items():
        if not np.allclose(s["view"][k],v,atol=.00001,rtol=0.):raise ValueError(("projection",n,i,k))
    for k,xy in t.marks(state).items():
        if np.linalg.norm(np.subtract(xy,s["pixels"][k]))>.002:raise ValueError(("end",n,i,k))
    if not 0.<=s["screen_error"]<.04 or s["layer"]!=state["overlay" if j else "primary"]:raise ValueError(("screen",n,i))
    expected=t.timeline()[i]["q"] if n==7 else m.rack()[4]
    if not np.allclose(expected,s["q"],atol=1.e-7,rtol=0.):raise ValueError(("pose",n,i))
    if s["layer"]=="body" and s["active"]<100:raise ValueError("shell")
    if n==5 and not j and t.SENSOR not in s["visible"]:raise ValueError("sensor")
    if n in (4,6,7) and not j and not set(t.TRIGGER[n])<=set(s["visible"]):raise ValueError(("hero",i))
    if i==0 and not j and (not s["second"] or s["mix"]!=.4):raise ValueError("legibility")

def transition(n,i,src,log):
    img,meta=expose(src[0],src[1],i)
    path,alpha=originals(n,i)
    if path:
        f=meta["previous"]
        v=t.reference(n,f)
        expected=vars(v if n==7 else shift(v,t.offset()))
        for k,value in expected.items():
            if not np.allclose(meta["view"][k],value,atol=.00001,rtol=0.):raise ValueError(("camera not matched",n,i,k))
        if n==7 and get(path.with_suffix(".json"))!=t.timeline()[i]:raise ValueError("earlier action")
        other=cv2.imread(str(path))
        if other is None:raise OSError(path)
        aligned=cv2.resize(other,(1920,1080),interpolation=cv2.INTER_CUBIC if n==7 else cv2.INTER_LANCZOS4)
        err=float(cv2.absdiff(small(img),small(aligned)).mean())
        log[str(i)]=[round(alpha,6),err]
        img=reveal(img,aligned,alpha,1.34)
    return lettering(n,i,img)

def deliver(n,job,tags,test):
    root=safe_job(job)
    root.mkdir(exist_ok=True)
    facts=t.verify(n)
    print(n,facts,flush=True)
    a,b=open_layers(tags,f"e{n}A",f"e{n}B",t.ACTIVE[n],test)
    for j,items in enumerate((a,b)):
        for i,item in items.items():register(n,i,item,j)
    log={}
    def film():
        for i in sorted(a):
            yield transition(n,i,(a,b),log)
    if test:
        for i,pic in zip(sorted(a),film()):write_thumb(root/f"{i}.jpg",pic)
        following=next(islice(video_frames(origin(t.LABELS[n])),t.SOURCE[n],None))
        write_thumb(root/"next.jpg",following)
        print("registration",log)
        return
    dependency=[Path(__file__),Path(t.__file__),ROOT/"scripts/drive_sequence.py",ROOT/"scripts/field_sound.py",
        ROOT/"scripts/field_director.py",ROOT/"scripts/body_cut.py",ROOT/"scripts/card_cut.py",
        ROOT/"scripts/running_edit.py",ROOT/"scripts/leg_cut.py",ROOT/"blender/shot_type.py",
        ROOT/"scripts/entry_join.py",ROOT/"blender/shot_design.py"]
    if n==6:dependency.append(WORK/"swivel02/details.json")
    for jobid in tags:
        src=TAKES/jobid/"shots.json"
        dependency.extend([src,*[ROOT/k for k in get(src)["sources"]]])
    for i in a:
        path,_=originals(n,i)
        if path:dependency.append(path)
    dependency=list(dict.fromkeys(dependency))
    wave=music(n)
    if n==4:
        author(job,t.LABELS[n],film(),wave,t.ACTIVE[n],dependency+inputs(n),tail=True)
    else:
        refs,dst,master=mux(root,n,film(),wave)
        readback(n,dst,master,wave,refs,dependency)
    dump(root/"entry.json",dict(view=facts,matching=log))
    print("registration",log)

if __name__=="__main__":
    cv2.setNumThreads(3)
    mode,unit,job,*sources=sys.argv[1:]
    if mode not in ("test","render"):raise ValueError(mode)
    deliver(int(unit),job,sources,mode=="test")
