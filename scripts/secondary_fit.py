from drive_fit import WORK,manifold,mf,overlap_test
from assembly_sources import *
import sys,itertools,time
def auxiliary(job,*with_jobs):
    index,docs,skip=catalog()
    rows={}
    allowed=[]
    for tag in list(with_jobs)+[job]:
        branch=WORK/tag
        allowed+=get(branch/"replacement.json")
        src=get(branch/"assembly.json")
        batch={a["id"]:(tag,a) for a in src["parts"]}
        if set(batch)&set(rows) or sha(branch/"assembly.FCStd")!=src["sha256"]:raise AssertionError(tag)
        rows.update(batch)
    if sorted(rows.keys()&index.keys())!=sorted(allowed):raise AssertionError(job)
    index.update(rows)
    records=get(TAPE/"pieces.json")
    start=time.monotonic()
    maps=frames()
    obj={}
    def build(k,r,v,i):
        if r["motion"] in maps[side(k)]:v=cast(maps[side(k)][r["motion"]],v)
        m=manifold(v,i)
        lo,hi=v.min(0),v.max(0)
        obj[k]=(m if m.status()==mf.Error.NoError and m.volume()>0 else None,lo,hi)
    for name,r,v,i,_ in meshes(rows):build(r["id"],r,v,i)
    for t in ["service","support"]:
        if t=="service":
            count=overlap_test(obj,list(rows),list(rows),floor=.00002,emit=False)
        else:
            boxes=np.array([np.r_[a,b] for m,a,b in obj.values()])
            def near(k,j,r):
                if k in rows:return False
                rec=records["parts"][k]
                if rec["job"]!=j:raise AssertionError(k)
                t=rec["bound"]
                return np.any(((np.minimum(boxes[:,3:],t[3:])-np.maximum(boxes[:,:3],t[:3]))>.00005).all(1))
            for name,r,v,i,_ in meshes(index,keep=near):build(r["id"],r,v,i)
            count=overlap_test(obj,list(rows),sorted(obj.keys()-rows.keys()),floor=.00002,emit=False)
        print(t,len(obj),round(time.monotonic()-start,2),count["boolean_pairs"],"hits",len(count["hits"]),len(count["unknown"]),flush=True)
        dump(WORK/job/("fit_"+t+".json"),count)
        for e in count["hits"][:21]:print(*e[:3],flush=True)
        if count["unknown"]:print("unknown mesh",count["unknown"][:3],flush=True)
    print("memo",len(rows),"objects",len(allowed),"updates",flush=True)
if __name__=="__main__":auxiliary(*sys.argv[1:])
