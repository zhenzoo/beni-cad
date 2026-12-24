from section_whole import *
import hashlib
def verify(tag):
    path=dest/tag
    src=path/"section.json"
    record=get(src)
    doc=get(table)
    pose=get(folder/"catalog.json")["pose"]
    parts={r["id"]:r for r in doc["parts"] if r["variant"]!="offroad"}
    assert record["manifest"]==sha(table) and record["scene"]==sha(folder/"catalog.json")
    assert not record["failed"] and set(parts)==set(record["sets"])
    assert {k for k,v in record["sets"].items() if v=="partial"}==set(record["layers"])
    evidence={}
    for k,l in record["layers"].items():
        r=parts[k]
        assert r["drawing"]["sha"]==l["source"] and sha(path/l["file"])==l["sha"]
        transform=np.asarray(pose["global_mm"][r["seat"]])
        n=np.asarray(record["normal"])
        axis=n@transform[:3,:3]
        offset=record["plane"]-n@transform[:3,3]
        with np.load(path/l["file"]) as m:xyz,i,mask=m["v"],m["i"],m["mask"]
        tri=np.einsum("ij,j->i",xyz,axis)[i]-offset
        if not (tri.min()>-.000025 and len(i)==l["triangles"] and int(mask.sum())==l["seal"]):raise ValueError(k)
        reverse=manifold(xyz,i)
        if reverse.status()!=mf.Error.NoError:raise ValueError((k,"failed closed mesh check",str(reverse.status())))
        if not l["seal"]:
            f=folder/r["drawing"]["file"]
            if sha(f)!=l["source"]:raise ValueError(k)
            with np.load(f) as s:
                q=(s["v"]@axis-offset)[s["i"]]
            cross=np.sum((q.min(1)<-.00001)&(q.max(1)>.00001))
            if cross:raise ValueError((k,"crossing without cap",cross))
            kind="separate solids"
        else:
            if not np.all(np.abs(tri[mask])<.00002):raise ValueError(k)
            kind="sealed"
        evidence[k]=[kind,l["seal"],reverse.volume(),l["remaining"]]
    states=Counter(d[0] for d in evidence.values())
    out=dict(sha=sha(src),groups=evidence,counts=dict(states),max_float_residual_mm3=max(abs(d[2]-d[3]) for d in evidence.values()))
    print(tag,dict(states),out["max_float_residual_mm3"],flush=True)
    dump(path/"verified.json",out)
if __name__=="__main__":
    for name in sys.argv[1:] or planes:verify(name)
