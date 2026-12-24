from build_module import Part,App
from assembly_sources import *
import time,sys,json
from functools import lru_cache
from zipfile import ZipFile

class Library:
    def __init__(self,members,docs):
        self.rows=members
        self.docs=docs
        self.transforms=frames()
        self.files={}
    def extract(self,key,world=True):
        job,row=self.rows[key]
        if job not in self.files:self.files[job]=ZipFile(WORK/job/"assembly.FCStd")
        source=self.files[job]
        member=key+".Shape.brp"
        if member not in source.namelist():raise LookupError((key,"no_brep"))
        a=Part.Shape()
        a.importBrepFromString(source.read(member).decode("ascii"))
        if abs(a.Volume-row["volume_mm3"])>.051+row["volume_mm3"]*.000001:raise ArithmeticError((key,"volume"))
        if world:
            m=self.transforms[side(key)].get(row["motion"])
            if m is not None:a.Placement=App.Placement(App.Matrix(*m.ravel().tolist())).multiply(a.Placement)
        return a
    @lru_cache(8)
    def pieces(self,key):
        shape=self.extract(key)
        solids=shape.Solids
        a=np.asarray([[s.BoundBox.XMin,s.BoundBox.YMin,s.BoundBox.ZMin,s.BoundBox.XMax,s.BoundBox.YMax,s.BoundBox.ZMax] for s in solids])
        return solids,a

def intersection(lib,a,b):
    sa,ba=lib.pieces(a)
    sb,bb=lib.pieces(b)
    output=[]
    calls=0
    for i,box in enumerate(ba):
        candidates=np.minimum(bb[:,3:],box[3:])-np.maximum(bb[:,:3],box[:3])
        for j in np.flatnonzero((candidates>1.e-6).all(1)):
            calls+=1
            piece=sa[i].common(sb[j])
            if piece.isNull() or not piece.isValid():raise ArithmeticError((a,b,i,j,"failed common"))
            for elem in piece.Solids:
                v=elem.Volume
                if v<-.000001 or not np.isfinite(v):raise ValueError("orientation")
                if v>.0000001:output.append([i,int(j),v])
    return dict(mm3=sum(t[2] for t in output),common=output,calls=calls)

def read(scan,out,seed=None):
    source=AS_BUILT/scan/"summary.json"
    meta=get(source)
    if scan=="fit01":members,docs,_=catalog(JOB_SET+["second03","anchor01"],dict(OVERWRITE,**{j:len(get(WORK/j/"replacement.json")) for j in ["second03","anchor01"]}))
    else:members,docs,_=installed()
    if meta["model"]!={j:d["sha256"] for j,d in docs.items()}:raise ValueError("source")
    lib=Library(members,docs)
    start=time.monotonic()
    folder=AS_BUILT/out
    folder.mkdir(exist_ok=True)
    f=folder/"measurements.jsonl"
    measured={}
    analytic=AS_BUILT/"barrels.json"
    if analytic.exists():
        for record in get(analytic):
            if not record["cylinders"] or record["max_abs_mm"]>1.e-7 or record["radius_mutations"]!=record["cylinders"]:raise ValueError("cylinder proof")
            measured[tuple(record["nodes"])]=record
    for p in ([AS_BUILT/seed/"measurements.jsonl"] if seed else [])+[f]:
        if p.exists():
            for line in p.read_text("utf8").splitlines():
                entry=json.loads(line)
                if "mm3" in entry:
                    tag=tuple(entry["nodes"])
                    if all(k in members for k in tag) and entry["ids"]==[docs[members[k][0]]["sha256"] for k in tag]:measured.setdefault(tag,entry)
    records=[]
    with f.open("a",encoding="utf8") as steps:
        pending=[[a,b,None,None] for a,b,*detail in meta["unknown"]]
        for a,b,v,loc in [*meta["contacts"],*pending]:
            sig=[docs[members[k][0]]["sha256"] for k in (a,b)]
            record=measured.get((a,b),{})
            if not record:
                flipped=measured.get((b,a))
                if flipped and flipped["ids"]==sig[::-1]:
                    record=dict(flipped,nodes=[a,b],ids=sig)
                    if "common" in record:record["common"]=[[y,x,v] for x,y,v in record["common"]]
            if record.get("ids")!=sig or "mm3" not in record:
                record=dict(nodes=[a,b],ids=sig,mesh=v)
                try:record.update(intersection(lib,a,b))
                except Exception as exc:record["issue"]=str(exc)
                steps.write(json.dumps(record,separators=(",",":"))+"\n")
                steps.flush()
            records.append(record)
            if len(records)%5==0 or record.get("mm3",1)>.00001:
                print(len(records),a,b,record.get("mm3",str(record.get("issue"))),round(time.monotonic()-start,1),flush=True)
    dump(folder/"native.json",dict(results=records,scan=sha(source),source=meta["model"]))
if __name__=="__main__":read(*sys.argv[1:])
