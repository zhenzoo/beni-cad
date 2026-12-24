from feature_master import *
from feature_titles import framecard
import closing_focus as curve
import continuity_media as media
from copy import deepcopy

def validate(name,i,a,solo):
    if not solo["solo"] or solo["active"]!=len(curve.sheet()[0]):raise ValueError(("isolation",name,i))
    if set(solo["centers"])!=set(curve.sheet()[0]):raise ValueError(("identities",name,i))
    amount=curve.mix(name,i)
    if not 0.<amount<=1. or (amount<1. and not a):raise ValueError(("layers",name,i))
    for row in [solo]+([a] if a else []):
        if not row["amount"]==amount:raise ValueError(("timing",name,i))
        if row["view"]!=solo["view"]:raise ValueError(("camera",name,i))
        if row["centers"]!=solo["centers"]:raise ValueError(("shift",name,i))
        if not 0.<=row["anchor_error"]<.04:raise ValueError(("mount",name,i))
    if a and (a["solo"] or a["active"]<=solo["active"]):raise ValueError(("layer content",name,i))
    if solo["ground"]!=0. or (name=="whole" and a and a["ground"]!=0.):raise ValueError(("ground",name,i))
    if name=="whole" and a and a["time"]!=solo["time"]:raise ValueError(("phase",name,i))
    if name=="inventory" and any(not 30.<x<1890. or not 30.<y<1050. for x,y in solo["centers"].values()):raise ValueError(("crop",i))

def check_turn(left,right):
    a,b=left[1],right[1]
    for k in a["view"]:
        if not np.allclose(a["view"][k],b["view"][k],atol=1.e-7,rtol=0.):raise ValueError(("focus at handoff",k))
    for k,pt in a["centers"].items():
        if math.dist(pt,b["centers"][k])>.001:raise ValueError(("shell at handoff",k))
    if a["ground"]!=0. or b["ground"]!=0.:raise ValueError(("ground at handoff",a["ground"],b["ground"]))
    err=cv2.absdiff(media.raw(left),media.raw(right)).mean()
    if err>1.5:raise ValueError(("exposure",err))
    return float(err)

def collect(survey,home,solo,out,trial):
    src=[survey,home,solo]
    jobs=[get(DATA/s/"shots.json") for s in src]
    for job in jobs:
        for k in ("drawing","mode","model","size","samples"):
            if job[k]!=jobs[0][k]:raise ValueError(k)
        if job["drawing"]!=sha(NATIVE):raise ValueError("CAD revision")
    inputs={}
    for n,r in zip(src,jobs):
        inputs.update(r["sources"])
        p=DATA/n/"shots.json"
        inputs[str(p.relative_to(ROOT))]=sha(p)
    inputs[str(Path(__file__).relative_to(ROOT))]=sha(Path(__file__))
    tiles,home_pose=[media.read(n,k) for n,k in ((survey,"inventory"),(home,"whole"))]
    details={k:media.read(solo,k) for k in ("inventory","whole")}
    target=media.safe_job(out) if trial else DATA/out
    target.mkdir()
    seam=check_turn(details["inventory"][curve.LAST],details["whole"][0])
    sizes={"inventory":set(range(curve.IN[0]+1,curve.LAST+1)),"whole":set(range(curve.OUT[1]))}
    if not trial and any(set(details[k])!=v for k,v in sizes.items()):raise ValueError("link range")
    book={}
    rejected=set()
    for name,items in details.items():
        plane=tiles if name=="inventory" else home_pose
        for i,b in sorted(items.items()):
            a=plane.get(i) if b[1]["amount"]<1. else None
            meta=a[1] if a else None
            validate(name,i,meta,b[1])
            if a and not rejected:
                for purpose in ("camera","shift","mount","layer content"):
                    changed=deepcopy(meta)
                    if purpose=="camera":changed["view"]["u"]+=5.
                    if purpose=="shift":changed["centers"][curve.PART][0]+=4.
                    if purpose=="mount":changed["anchor_error"]=1.
                    if purpose=="layer content":changed["solo"]=True
                    if changed==meta:raise ValueError("mutation")
                    try:validate(name,i,changed,b[1])
                    except ValueError as exc:
                        if exc.args[0][0]!=purpose:raise
                        rejected.add(purpose)
                    else:raise ValueError(("weak test",purpose))
            raw=media.raw(b)
            info=deepcopy(meta or b[1])
            if a:raw=media.reveal(media.raw(a),raw,info["amount"],1.17)
            for path in [b[0]]+([a[0]] if a else []):inputs[str(path.relative_to(ROOT))]=media.checksum(path)
            if name=="inventory":
                example=plane[min(plane)][1]
                info.update({k:example[k] for k in ("pieces","count","panels")},time=i/FPS)
            info["detail_pixels"]=b[1]["centers"][curve.PART]
            frame=name+"_"+str(i).zfill(4)
            if trial:
                pic,_=framecard(raw,name,i,info)
                media.write_thumb(target/(frame+".jpg"),pic)
            else:
                path=target/(frame+".png")
                if not cv2.imwrite(str(path),raw,[cv2.IMWRITE_PNG_COMPRESSION,2]):raise IOError(path)
                book[frame]=dict(file=path.name,readback=info,sha=sha(path))
    if len(rejected)!=4:raise ValueError(rejected)
    dump(target/"review.json",dict(seam=seam,coverage={k:sorted(v) for k,v in details.items()},rejected=sorted(rejected)))
    if not trial:dump(target/"shots.json",dict(jobs[0],sources=inputs,frames=book))
    print("handoff",seam,"panels",len(book),sorted(rejected))

if __name__=="__main__":
    cv2.setNumThreads(2)
    mode,shelf,body,single,job=sys.argv[1:]
    if mode not in ("test","render"):raise ValueError(mode)
    collect(shelf,body,single,job,mode=="test")
