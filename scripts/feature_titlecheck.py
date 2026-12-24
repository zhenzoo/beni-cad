from feature_titles import *
from functools import lru_cache
import json

class Proof:
    def __init__(self):
        self.base=blank()
        self.items=[]
        self.reject=[]
    def read(self,jobs):
        full={}
        for job in jobs:
            if job=="actor":
                root=DATA/"actor_body.json"
                data=get(root)
                assert sha(ROOT/"blender/feature_performer.py")==data["script"]
                samples={f'{r["event"]["group"]}_{r["event"]["local"]}':r["event"] for r in data["samples"]}
            else:
                root=DATA/job/"readback.json"
                data=get(root)
                if data["model"]!=sha(MASTER):raise ValueError("geometry")
                samples=data["samples"]
            for k,r in samples.items():
                name,key=k.split("_")
                j=int(key)
                if not 0<=j<SHOTS[name].frames:raise ValueError(k)
                i=SHOTS[name].start+j
                if i in full:raise ValueError("duplicate")
                full[i]=k
                try:
                    im,meta=framecard(self.base,name,j,r,False)
                    if meta["boxes"] and im.max()<21:raise ValueError("letters not drawn")
                    for x,y in meta["points"]:
                        for s,(u,v,a,b) in meta["boxes"]:
                            if u<x<a and v<y<b:raise ValueError(("leader overlaps text",name,j,s))
                    self.items.append(dict(i=i,**meta))
                except (ValueError,ArithmeticError,KeyError) as e:
                    self.reject.append((k,str(e)))
                    if len(self.reject)<10:print(self.reject[-1],flush=True)
        return full
    def inspect(self,tag,jobs):
        full=self.read(jobs)
        names={q.split("_")[0] for q in full.values()}
        total=sum(SHOTS[k].frames for k in names)
        print("frames",len(full),total,"rejected",len(self.reject),"letters",sum(len(r["boxes"]) for r in self.items),"leaders",sum(len(r["points"]) for r in self.items),flush=True)
        info=dict(model=sha(MASTER),titles=sha(ROOT/"scripts/feature_titles.py"),jobs=jobs,review=self.items,failed=self.reject)
        dump(DATA/("lettercheck_"+tag+".json"),info)
        if self.reject or len(full)!=total:raise ValueError("review")
if __name__=="__main__":
    cv2.setNumThreads(1)
    Proof().inspect(sys.argv[1],sys.argv[2:])
