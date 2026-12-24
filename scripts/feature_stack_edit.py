from feature_master import *
from feature_titles import framecard
from copy import deepcopy
import feature_stack as t
import continuity_media as media

def validate(i,row,side):
    s=t.profile(i)
    if row["layer"]!=s[side]:raise ValueError(("layer",i))
    for k in ("scene","index","alpha","primary","overlay","azimuth","slip","lift","fan"):
        if row[k]!=s[k]:raise ValueError((k,i))
    if vars(s["camera"])!=dict(row["view"],target=tuple(row["view"]["target"])):raise ValueError(("view",i))
    count={"isp":99,"x5":375 if i<77 else 372,"keep":425,"yaw":105,"pack":719}[row["layer"]]
    if row["active"]!=count:raise ValueError(("visible",i,count,row["active"]))
    name=s["scene"]
    for k,v in row["anchors"].items():
        if math.dist(s["camera"].project(v["world"]),v["pixel"])>.025:raise ValueError(("pointer",i))
        if name!="yaw" and math.dist(t.reference()[i]["anchors"][k]["world"],v["world"])>.0003:raise ValueError(("alignment",i))
    if set(row["anchors"])!=set(ANCHORS[name]):raise ValueError(("part",i))

def reactions(i,actual):
    reject=[]
    for what,q in [("view",dict(view=dict(actual["view"],az=actual["view"]["az"]+2.))),
                   ("slip",dict(slip=actual["slip"]+1.)),
                   ("layer",dict(layer="pack" if actual["layer"]!="pack" else "isp")),
                   ("visible",dict(active=actual["active"]-1))]:
        if dict(actual,**q)==actual:raise ValueError(what)
        try:validate(i,dict(actual,**q),"primary")
        except ValueError as e:
            if e.args[0][0]!=what:raise
            reject.append(what)
        else:raise AssertionError(what)
    return reject

def labels(i,info,img,quality):
    name,j=info["scene"],info["index"]
    rendered,layout=framecard(img,name,j,info,quality)
    for x,y in layout["points"]:
        if not 0<x<1920. or not 0<y<1080.:raise ValueError(("leader outside",i,x,y))
        if any(a0<x<a1 and b0<y<b1 for _,(a0,b0,a1,b1) in layout["boxes"]):raise ValueError(("overlap",i,x,y))
    return rendered,layout

def combine(i,meta,second=None,check=validate):
    check(i,meta,"primary")
    info=deepcopy(meta)
    if second is not None:
        check(i,second,"overlay")
        if meta["active"]==second["active"]:raise ValueError(("identical",i))
        for k,v in info["anchors"].items():
            q=second["anchors"][k]
            if v["pixel"]!=q["pixel"] or v["world"]!=q["world"]:raise ValueError(("shift",i))
            v["visible"]=v["visible"] or q["visible"]
        info["visible_per_pass"]=[info["active"],second["active"]]
    return info

def collect(source,output,preview,program=t,track="stack",check=validate,experiments=reactions,extra=()):
    program.verify()
    frames=set(program.rerender())
    folder=media.safe_job(output) if preview else DATA/output
    summary=get(DATA/source/"shots.json")
    if summary["drawing"]!=sha(NATIVE):raise ValueError("stale CAD")
    a,b=[media.read(source,track+k) for k in "AB"]
    if not preview and set(a)!=frames:raise ValueError("missing time")
    if {i for i in a if program.profile(i)["overlay"]}!=set(b):raise ValueError("unpaired")
    proof=experiments(min(a),a[min(a)][1])
    inputs=summary["sources"].copy()
    for p in [DATA/source/"shots.json",Path(__file__),*extra]:
        inputs[str(p.relative_to(ROOT))]=sha(p)
    folder.mkdir()
    book={}
    coverage={}
    for i in sorted(a):
        paths=[a[i][0]]
        pic=media.raw(a[i])
        info=combine(i,a[i][1],b[i][1] if i in b else None,check)
        if i in b:
            paths.append(b[i][0])
            pic=media.reveal(pic,media.raw(b[i]),info["alpha"],1.17)
        info["sources"]=[media.checksum(p) for p in paths]
        rendered,layout=labels(i,info,pic,preview)
        coverage[i]=dict(scene=info["scene"],layer=info["layer"],leaders=len(layout["points"]))
        if preview:media.write_thumb(folder/f"{i}.jpg",rendered)
        else:
            dst=folder/f"F{i+1:04d}.png"
            if not cv2.imwrite(str(dst),pic,[cv2.IMWRITE_PNG_COMPRESSION,2]):raise IOError(dst)
            for p in paths:inputs[str(p.relative_to(ROOT))]=media.checksum(p)
            book[f"{info['scene']}_{info['index']:04d}"]=dict(file=dst.name,sha=sha(dst),readback=info)
    dump(folder/"review.json",dict(frames=coverage,rejected=proof))
    print("layers",len(a),len(b),"rejected",proof)
    if not preview:
        if len(book)!=len(frames):raise ValueError("missing frames")
        dump(folder/"shots.json",dict(summary,sources=inputs,frames=book))

if __name__=="__main__":
    cv2.setNumThreads(2)
    action,source,dest=sys.argv[1:]
    if action not in ("test","render"):raise ValueError(action)
    collect(source,dest,action=="test")
