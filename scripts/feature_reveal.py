from feature_master import *
from copy import deepcopy
import math,sys

def match(p,q,tag):
    if p["view"]!=q["view"]:raise ValueError((tag,"mismatched camera"))
    fields=("time","stroke","connector") if tag.startswith("supply_") else ("angle","ray","spread")
    for field in fields:
        if p[field]!=q[field]:raise ValueError((tag,field))
    if p["active"]==q["active"]:raise ValueError("identical passes")
    if tag.startswith(("window_","silicon_")) and (not p.get("plate") or p["plate"]!=q["plate"]):raise ValueError("different frame")
    if tag.startswith(("glass_","silicon_")) and p["section"]==q["section"]:raise ValueError("section pair")
    for key in p["anchors"]:
        if not np.allclose(p["anchors"][key]["world"],q["anchors"][key]["world"],atol=.0004,rtol=0):raise ValueError((tag,key,"physical shift"))
        if math.dist(p["anchors"][key]["pixel"],q["anchors"][key]["pixel"])>.15:raise ValueError((tag,key,"projected shift"))

def collect(first,second,output,group="supply"):
    start,cut,end={"supply":(10,17,23),"depth":(14,19,23),"glass":(35,36,42),"window":(25,34,34),"silicon":(4,10,16)}[group]
    a=DATA/first
    b=DATA/second
    out=DATA/output
    if out.exists():raise FileExistsError(output)
    source=get(a/"shots.json")
    layer=get(b/"shots.json")
    for k in ("model","drawing","samples","mode","size"):
        if layer[k]!=source[k]:raise ValueError(k)
    src=source["sources"]|layer["sources"]
    if any(sha(ROOT/p)!=v for d in (source,layer) for p,v in d["sources"].items()):raise ValueError("script changed")
    for doc in (a/"shots.json",b/"shots.json",Path(__file__)):src[str(doc.relative_to(ROOT))]=sha(doc)
    frames={}
    prior=None
    before=None
    delta=[]
    for j in range(start,end+1):
        tag=f"{group}_{j:04d}"
        if group=="window" and j==end:
            tag=key("glass",0)
            f=layer["frames"][tag]
            p=b/f["file"]
            anchor=source["frames"][key(group,j-1)]["readback"]
            if anchor["view"]!=f["readback"]["view"] or f["readback"]["spread"]!=0.:raise ValueError("front glass join")
        else:
            f=source["frames"][tag]
            p=a/f["file"]
        if sha(p)!=f["sha"]:raise ValueError(tag)
        src[str(p.relative_to(ROOT))]=f["sha"]
        base=still(p)
        if start<j<end:
            alt=layer["frames"][tag]
            q=b/alt["file"]
            if sha(q)!=alt["sha"]:raise ValueError(tag)
            extra=still(q)
            if base.shape!=extra.shape or base.shape!=(1080,1920,3):raise ValueError("dimensions")
            body,board=(base,extra) if j<cut else (extra,base)
            p1,p2=f["readback"],alt["readback"]
            match(p1,p2,tag)
            if j==start+1:
                copied=deepcopy(p1)
                copied["view"]["az"]+=.3
                try:match(copied,p2,tag)
                except ValueError as e:
                    if "mismatched camera" not in str(e):raise
                else:raise ValueError("misalignment test")
                if tag.startswith(("window_","silicon_")):
                    displaced=deepcopy(p1)
                    displaced["plate"]=p1["plate"]+".stale"
                    try:match(displaced,p2,tag)
                    except ValueError as e:
                        if "different frame" not in str(e):raise
                    else:raise ValueError("image sync test")
            u=(j-start)/(end-start)
            cover=.5+.5*math.cos(math.pi*u)
            blend=cv2.addWeighted(body,cover,board,1-cover,0)
            out.mkdir(exist_ok=True)
            dst=out/f"F{j-start:04d}.png"
            if not cv2.imwrite(str(dst),blend,[cv2.IMWRITE_PNG_COMPRESSION,2]):raise IOError(dst)
            proof=deepcopy(p1)
            counts=[p1["active"],p2["active"]]
            proof.update(first_layer=cover,visible_per_pass=counts if j<cut else counts[::-1],raw_primary=f["sha"],raw_complement=alt["sha"])
            frames[tag]=dict(sha=sha(dst),file=dst.name,readback=proof)
            for img in (p,q):src[str(img.relative_to(ROOT))]=sha(img)
        else:blend=base
        if prior is not None:delta.append((j,float(cv2.absdiff(before,base).mean()),float(cv2.absdiff(prior,blend).mean())))
        prior,before=blend,base
    old=max(v[1] for v in delta)
    new=max(v[2] for v in delta)
    if new>=(.45 if group=="supply" else .66)*old:raise ValueError(("cover cut",old,new))
    dump(out/"shots.json",dict(source,sources=src,frames=frames,change=delta))
    print(first,second,output,len(frames),old,new,flush=True)
if __name__=="__main__":
    cv2.setNumThreads(1)
    collect(*sys.argv[1:])
