from feature_master import *
from feature_titles import framecard,layer,title
import feature_train as t
import continuity_media as media
from copy import deepcopy

def validate(i,actual,side):
    state=t.profile(i)
    pose=t.solve(state)
    if actual["scene"]!=state["name"] or actual["index"]!=state["local"]:raise ValueError(("scene index",i))
    if actual["layer"]!=state[side]:raise ValueError(("wrong layer",i,side))
    if not 0<=actual["mesh_error"]<=.0001:raise ValueError(("ring",i))
    if actual["layer"]=="machine" and not 0<=actual["installed_mm"]<=.0006:raise ValueError(("axle",i))
    if actual["screen_error"] is not None and actual["screen_error"]>.05:raise ValueError(("target",i))
    for k in ("primary","overlay","alpha","phase"):
        if actual[k]!=state[k]:raise ValueError(("schedule",i,k))
    if not np.allclose(actual["q"],state["q"],atol=.000001,rtol=0.):raise ValueError(("articulation",i))
    if abs(state["shift"]-actual["separation"])>1.e-6:raise ValueError(("pull",i))
    v=state["camera"]
    if vars(v)!={**actual["view"],"target":tuple(actual["view"]["target"])}:raise ValueError(("focal path",i))
    if max(actual["alignment"])>1.e-6:raise ValueError(("alignment",i))
    for key in ANCHORS[state["name"]]:
        pt=v.project(t.locate(state,pose,key))
        if math.dist(actual["points"][key],pt)>.01:raise ValueError(("anchor",i,key))
        if actual["anchors"][key]["visible"] and math.dist(pt,actual["anchors"][key]["pixel"])>.05:raise ValueError(("projection",i,key))
    if abs(actual["compression"]-t.m.closure(state["q"][4]).compression)>.00001:raise ValueError(("travel",i))
    if abs(actual["travel"]-t.m.DRIVE.travel(state["q"][3]))>.00001:raise ValueError(("belt",i))
    if state["name"]=="spring" and math.dist(actual["spring_tip"],t.m.sightline(state,pose)["pixels"][t.m.ELASTIC])>.02:raise ValueError(("coil",i))

def reactions(i,actual):
    rejected=[]
    for key,reason in (("q","articulation"),("view","focal path"),("phase","schedule"),("compression","travel"),("travel","belt")):
        test=deepcopy(actual)
        if key=="q":test[key][3]+=.01
        elif key=="view":test[key]["az"]+=.5
        else:test[key]+=.1
        if test==actual:raise ValueError("unchanged")
        try:validate(i,test,"primary")
        except ValueError as e:
            if e.args[0][0]!=reason:raise
            rejected.append(reason)
        else:raise ValueError(("accepted",key))
    return rejected

def collect(source,output,preview):
    folder=media.safe_job(output) if preview else DATA/output
    summary=get(DATA/source/"shots.json")
    if summary["drawing"]!=sha(NATIVE):raise ValueError("stale CAD")
    a,b=[media.read(source,"train"+k) for k in "AB"]
    if not preview and set(a)!=set(range(t.COUNT)):raise ValueError("missing time")
    if {i for i in a if t.profile(i)["overlay"]}!=set(b):raise ValueError("unpaired")
    if folder.exists():raise ValueError(("new work folder required",output))
    coverage={}
    book={}
    proof=reactions(min(a),a[min(a)][1])
    inputs=summary["sources"].copy()
    for p in [DATA/source/"shots.json",Path(__file__)]:
        inputs[str(p.relative_to(ROOT))]=sha(p)
    folder.mkdir()
    previous=None
    for i in sorted(a):
        raw,meta=a[i]
        validate(i,meta,"primary")
        paths=[raw]
        pic=media.raw(a[i])
        info=deepcopy(meta)
        if i in b:
            other,check=b[i]
            validate(i,check,"overlay")
            if meta["active"]==check["active"]:raise ValueError(("no change",i))
            for key in ("view","points","phase","q","span","alpha","time","index","scene"):
                if meta[key]!=check[key]:raise ValueError((i,"dual pass",key))
            for key in info["anchors"]:
                if not info["anchors"][key]["visible"] and check["anchors"][key]["visible"]:info["anchors"][key]=check["anchors"][key]
            info["visible_per_pass"]=[meta["active"],check["active"]]
            paths.append(other)
            pic=media.reveal(pic,media.raw(b[i]),meta["alpha"],1.17)
        info["sources"]=[media.checksum(p) for p in paths]
        name=info["scene"]
        j=info["index"]
        rendered,layout=framecard(pic,name,j,info)
        for x,y in layout["points"]:
            if not 0<x<1920. or not 0<y<1080.:raise ValueError(("leader outside",i,x,y))
            if any(a0<x<a1 and b0<y<b1 for _,(a0,b0,a1,b1) in layout["boxes"]):raise ValueError(("overlap",i,x,y))
        if preview:media.write_thumb(folder/f"{i}.jpg",rendered)
        else:
            dst=folder/f"F{i+1:04d}.png"
            if not cv2.imwrite(str(dst),pic,[cv2.IMWRITE_PNG_COMPRESSION,3]):raise IOError(dst)
            for p in paths:inputs[str(p.relative_to(ROOT))]=media.checksum(p)
            book[f"{name}_{j:04d}"]=dict(file=dst.name,sha=sha(dst),readback=info)
        small=cv2.resize(rendered,(320,180),interpolation=cv2.INTER_AREA)
        coverage[i]=dict(layer=meta["layer"],leaders=len(layout["points"]),change=float(cv2.absdiff(small,previous).mean()) if previous is not None else 0.)
        previous=small
        if i%24==0:print(name,i,flush=True)
    dump(folder/"review.json",dict(frames=coverage,rejected=proof))
    print("layers",len(a),len(b),"largest",sorted([(round(v["change"],2),k) for k,v in coverage.items()])[-5:])
    if not preview:
        if len(book)!=t.COUNT:raise ValueError("missing frames")
        dump(folder/"shots.json",dict(summary,sources=inputs,frames=book))

if __name__=="__main__":
    cv2.setNumThreads(2)
    action,source,dest=sys.argv[1:]
    if action not in ("test","render"):raise ValueError(action)
    collect(source,dest,action=="test")
