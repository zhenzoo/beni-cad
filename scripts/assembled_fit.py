from drive_fit import manifold,mf
from assembly_sources import *
from collections import OrderedDict
import math,time,sys

def combinations(parts,byid):
    seq=sorted(parts,key=lambda k: (parts[k]["job"] in ("second03","anchor01"),byid[k][1]["polygons"]),reverse=True)
    bounds=np.array([parts[k]["bound"] for k in seq])
    pairs=defaultdict(list)
    rejected=0
    for i,k in enumerate(seq):
        tests=np.minimum(bounds[i,3:],bounds[i+1:,3:])-np.maximum(bounds[i,:3],bounds[i+1:,:3])
        for n in np.flatnonzero((tests>1.e-4).all(1)):
            other=seq[n+i+1]
            if not any(active(k,t) and active(other,t) for t in ["standard","offroad"]):
                rejected+=1
                continue
            pairs[k].append(other)
    print(len(seq),len(pairs),sum(map(len,pairs.values())),rejected,flush=True)
    return pairs

def reusable(source,check,parts,docs,threshold):
    path=AS_BUILT/check
    report=get(path/"summary.json")
    file=path/"checks.jsonl"
    if sha(file)!=report["log_sha"] or threshold!=report["detectable_mm3"]:raise ValueError("previous run")
    states=get(AS_BUILT/source/"pieces.json")
    if sha(AS_BUILT/source/"pieces.json")!=report["source"] or states["inputs"]!=report["model"]:raise ValueError("prior assembly")
    previous=states["parts"]
    same=set()
    for k,p in parts.items():
        if k not in previous:continue
        q=previous[k]
        if p["job"]!=q["job"] or docs[p["job"]]["sha256"]!=states["inputs"][q["job"]]:continue
        if p["role"]!=q["role"] or p["side"]!=q["side"] or not np.allclose(p["bound"],q["bound"],rtol=0.,atol=.000003):continue
        same.add(k)
    results={}
    count=0
    for line in file.read_text("utf8").splitlines():
        row=json.loads(line)
        if row["source"]!=report["source"] or row["floor"]!=threshold:raise ValueError("untrusted crosscheck")
        a=row["key"]
        hits={h[0]:h[1:] for h in row["hits"]}
        deferred={r[0] for r in row["unknown"]}
        if not deferred.issubset(row["compared"]):raise ValueError("unregistered pair")
        for b in row["compared"]:
            count+=1
            if b not in deferred and a in same and b in same:results[tuple(sorted([a,b]))]=hits.get(b)
    if count!=report["queries"]:raise ValueError("stale comparisons")
    print("identical shapes",len(same),"eligible",len(results),flush=True)
    return results

def evaluate(report,tag,floor=.0001,prior=None):
    members,docs,old=installed(precise=False)
    d=get(report/"pieces.json")
    if d["inputs"]!={k:v["sha256"] for k,v in docs.items()}:raise ValueError("sources")
    p=d["parts"]
    queries=combinations(p,members)
    transfer=reusable(*prior,p,docs,floor) if prior else {}
    inherited=0
    time0=time.monotonic()
    mats=frames()
    cache=OrderedDict()
    h=0
    paths={}
    def geometry(k):
        nonlocal h
        if k in cache:
            cache.move_to_end(k)
            return cache[k][1]
        job,r=members[k]
        size=r["polygons"]
        while cache and h+size>3680000:
            key,item=cache.popitem(last=False)
            h-=item[0]
        if job not in paths:paths[job]=np.load(WORK/job/"assembly.npz")
        a=paths[job]
        pre=r["prefix"]
        v=a[pre+"v"].astype(float)
        i=a[pre+"i"]
        t=mats[side(k)].get(r["motion"])
        if t is not None:v=cast(t,v)
        b=np.r_[v.min(0),v.max(0)]
        if np.max(np.abs(b-p[k]["bound"]))>.00012 or len(i)!=size:raise ValueError(("bounds",k))
        try:
            m=manifold(v,i)
            ok=m.status()==mf.Error.NoError and m.volume()>0.
        except mf.ManifoldError as exc:
            print("BRep required",k,exc,flush=True)
            m,ok=None,False
        cache[k]=size,m if ok else None
        h+=size
        return cache[k][1]
    dest=AS_BUILT/tag
    dest.mkdir(exist_ok=True,parents=True)
    test=sha(report/"pieces.json")
    out=dest/"checks.jsonl"
    entries={}
    if out.exists():
        for line in out.read_text("utf8").splitlines():
            row=json.loads(line)
            if row["source"]!=test or row["floor"]!=floor or row["compared"]!=queries[row["key"]]:raise ValueError("different model")
            entries[row["key"]]=row
    n=sum(len(x["compared"]) for x in entries.values())
    n0=n
    hits=sum(len(x["hits"]) for x in entries.values())
    checkpoint=-1
    with out.open("a",encoding="utf8") as f:
        for a,others in queries.items():
            if a in entries:continue
            one=None
            row=dict(key=a,compared=others,hits=[],unknown=[],floor=floor,source=test)
            for b in others:
                n+=1
                pair=tuple(sorted([a,b]))
                if pair in transfer:
                    inherited+=1
                    if transfer[pair]:
                        hits+=1
                        row["hits"].append([b,*transfer[pair]])
                    continue
                if one is None:one=geometry(a)
                two=geometry(b)
                if one is None or two is None:
                    row["unknown"].append([b,"source geometry",one is None,two is None])
                    continue
                sect=one^two
                if sect.status()!=mf.Error.NoError:
                    row["unknown"].append([b,str(sect.status())])
                    continue
                val=abs(sect.volume())
                if not math.isfinite(val):raise ArithmeticError((a,b))
                if val>floor:
                    hits+=1
                    row["hits"].append([b,round(val,8),sect.bounding_box()])
                    if hits<12 or val>1.:print(a,b,round(val,6),flush=True)
            f.write(json.dumps(row,separators=(",",":"))+"\n")
            f.flush()
            entries[a]=row
            if n//250>checkpoint:
                checkpoint=n//250
                print("tested",n,len(entries),hits,round(time.monotonic()-time0,1),flush=True)
    issues=sorted(([k,*v] for k,r in entries.items() for v in r["hits"]),key=lambda q:-q[2])
    unknown=[[k,*v] for k,r in entries.items() for v in r["unknown"]]
    dump(dest/"summary.json",dict(model=d["inputs"],queries=n,prior=prior,reused_now=inherited,detectable_mm3=floor,source=test,log_sha=sha(out),contacts=issues,unknown=unknown))
    print("total",n,"fresh",n-n0-inherited,"inherited",inherited,"overlaps",hits,"unknown",len(unknown),round(time.monotonic()-time0,1),flush=True)

if __name__=="__main__":evaluate(AS_BUILT/sys.argv[1],sys.argv[2],prior=sys.argv[3:] or None)
