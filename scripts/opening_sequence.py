from continuity_media import *
import opening_balance as trim
import battery_open as pack
import drive_sequence as drive
from shot_design import View
from leg_cut import frame

def signatures(tags):
    files=[Path(__file__),Path(trim.__file__),ROOT/"blender/opening_reframe.py",ROOT/"blender/shot_design.py",ROOT/"blender/product_studio.py"]
    for tag in tags:
        doc=TAKES/tag/"framing.json"
        report=get(doc)
        if any(sha(ROOT/path)!=v for path,v in report["inputs"].items()):raise ValueError(("framing",tag))
        src=TAKES/tag/"shots.json"
        tracks=get(src)["frames"]
        if tracks.keys()!=report["measurements"].keys():raise ValueError(("record",tag))
        for key,r in report["measurements"].items():
            part,i=key.rsplit("_",1)
            mark=trim.PACK if part.startswith("battery") else trim.DRIVE
            if r["correction_px"]!=trim.correction(int(i),mark):raise ValueError("wrong shift")
            eye=View(**tracks[key]["readback"]["view"])
            if abs(r["shift_x"]*1920+eye.u-960)>.001:raise ValueError("camera readback")
        files.extend([doc,src])
    return files

def pack_frames(tags,a,b):
    import intro_motion as old
    base=read("packA03","battery")
    whole=read("packB02","batteryfull")
    n=trim.PACK[-1]
    if a.keys()!=set(range(n)) or a.keys()!=b.keys():raise ValueError("partial reshoot")
    if set(base)!=set(range(pack.PACK+1)) or set(whole)!=set(range(51)):raise ValueError("source length")
    base.update(a)
    whole.update(b)
    landing=next(video_frames(origin("03-battery")))
    for i in range(pack.PACK+1):
        q=trim.battery(i,True)
        weight=q["opacity"]
        pic=raw(base[i])
        views=[]
        for isolated,items,coverage in ((True,base,1.-weight),(False,whole,weight)):
            if coverage==0.:continue
            r=items[i][1]
            wanted=trim.battery(i,isolated)["view"]
            if r["view"]!=json.loads(json.dumps(wanted)) or abs(r["weight"]-coverage)>.00001:raise ValueError(("projection",i))
            if i>=n and wanted!=old.battery(i,isolated)["view"]:raise ValueError(("changed trajectory",i))
            views.append(View(**r["view"]))
        if weight:
            front,body=views
            for pt in ((-81.5,-26.,.5),(-81.5,26.,75.),(-79.2,-16.47,54.74),(-74.65,-31.41,37.9),(-45.,29.,33.76)):
                if np.max(abs(np.subtract(front.project(pt),body.project(np.array(pt)+q["world_delta"]))))>.01:raise ValueError("layers separated")
            pic=reveal(pic,raw(whole[i]),weight)
        art=pack.textplate(i if i>=58 else 0)
        rgb=frame(pic,i,draw=lambda f,d:art)
        if i==pack.PACK:
            if cv2.absdiff(small(rgb),small(landing)).mean()>2.7:raise ValueError("handoff")
        else:yield rgb

def shift_quality(ref,pic,mark,region):
    x,y,w,h=region
    probe=ref[y:y+h,x:x+w]
    score=cv2.matchTemplate(pic,probe,cv2.TM_CCOEFF_NORMED)
    _,corr,_,best=cv2.minMaxLoc(score)
    dx=x-best[0]
    dy=y-best[1]
    exact=trim.correction(0,mark)
    if abs(dx-exact)>1 or abs(dy)>1 or corr<.97:raise ValueError(("framing",corr,dx,dy,exact))
    gap=mark[1]-mark[0]
    if abs(2.*(gap-dx)-gap)>2.:raise ValueError("spacing")
    return dict(match=corr,dx=dx,dy=dy,old_px=gap,new_px=gap-dx)

def battery(job,tags):
    from battery_open import BASE
    folder=safe_job(job)
    prior=safe_job("packFinal01")
    doc=get(prior/"verification.json")
    path=prior/"03-battery.mp4"
    if doc["sha"]!=sha(path):raise ValueError("approved edition")
    if len(tags)!=2:raise ValueError(tags)
    files=signatures(tags)+[ROOT/f for f in doc["sources"]]+[prior/"verification.json",path]
    layers=[read(q,p) for q,p in zip(tags,("battery","batteryfull"))]
    pack.projection()
    review=author(job,"03-battery",pack_frames(tags,*layers),pack.sound(),pack.PACK,files,tail=True)
    dst=folder/"03-battery.mp4"
    if review["wav"]!=doc["wav"] or not np.array_equal(audio(dst),audio(path)):raise ValueError("audio changed")
    ref=video_frames(path)
    revised=video_frames(dst)
    n=trim.PACK[-1]
    errors=[]
    identical=0
    later=[]
    for i,(x,y) in enumerate(zip(ref,revised,strict=True)):
        if i==0:
            first=shift_quality(x,y,trim.PACK,(886,365,511,444))
            if cv2.absdiff(x[63:335,58:492],y[63:335,58:492]).mean()>.75:raise ValueError("title drift")
        if n<=i<pack.PACK:errors.append(float(cv2.absdiff(x,y).mean()))
        if i>=pack.PACK:
            if not np.array_equal(x,y):raise ValueError(("existing film",i))
            identical+=1
        if i>=n and np.array_equal(x,y):later.append(i)
        if i in (9,18,25,33,40,41,42,43,53,69):write_thumb(folder/f"F{i}.jpg",y)
    if i+1!=doc["frames"] or identical!=doc["unchanged_frames"] or max(errors)>1.3:raise ValueError("tail")
    step=review["delta"][n-2:n+3]
    result=dict(first,film=review["sha"],matched_source_from=n,identical_original=identical,identical_decoded_count=len(later),max_interframe_error=max(errors),move=step,audio_equal=True)
    dump(folder/"composition.json",result)
    print("framing",result)

def transmission(job,tags):
    a,b=drive.open_layers(tags[2:],"driveA","driveB",drive.m.SAMPLES,True)
    count=trim.DRIVE[-1]
    refs=read(tags[0],"driveA"),read(tags[0],"driveB")
    still,meta=drive.expose(*refs,0)
    first=drive.expose_text(still,meta,0)
    if not np.array_equal(np.array(drive.m.profile(count)["camera"].camera()[0]),np.array(trim.profile(count)["camera"].camera()[0])):raise ValueError("base")
    drive.render(tags[:2],job,plan=trim.layer_clock,profile=trim.profile,extra=signatures(tags[2:]),replacement=(a,b,count))
    folder=safe_job(job)
    path=folder/"01-transmission.mp4"
    cover=next(video_frames(path))
    proof=shift_quality(first,cover,trim.DRIVE,(822,169,587,704))
    proof.update(film=sha(path),matched_source_from=count)
    dump(folder/"composition.json",proof)
    print("framing",proof)

if __name__=="__main__":
    cv2.setNumThreads(3)
    mode,job,*tags=sys.argv[1:]
    if mode=="pack":battery(job,tags)
    elif mode=="drive":transmission(job,tags)
    else:raise ValueError(mode)
