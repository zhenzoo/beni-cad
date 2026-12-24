from drive_fit import *
import hashlib
from itertools import chain

def overlap(a,b):
    return np.all(np.minimum(a[2],b[2])-np.maximum(a[1],b[1])>1.e-4)

def take(tags,keep=lambda k:True):
    meta={}
    owners={}
    digests={}
    verts={}
    coord={}
    for tag in tags:
        d=WORK/tag
        a=json.loads((d/"assembly.json").read_text("utf8"))
        dg=hashlib.sha256((d/"assembly.FCStd").read_bytes()).hexdigest()
        if dg!=a["sha256"]:raise ValueError((tag,dg))
        digests[tag]=dg
        with np.load(d/"assembly.npz") as package:
            for row in a["parts"]:
                k=row["id"]
                if not keep(k):continue
                meta[k]=row
                owners[k]=tag
                v,i=(package[row["prefix"]+c] for c in "vi")
                if len(i)!=row["polygons"]:raise ValueError(k)
                verts[k]=(v,i)
                coord[k]=(None,v.min(0),v.max(0))
    return coord,verts,owners,meta,digests

def flood(coord,verts,keys):
    errors=[]
    for k in keys:
        obj=manifold(*verts[k])
        if obj.status()!=mf.Error.NoError or obj.volume()<=0:
            errors.append((k,str(obj.status()),obj.volume()))
        else:coord[k]=(obj,*coord[k][1:])
    return errors

def check(tags,focus=None):
    bank,verts,owners,meta,digests=take(tags)
    moving={k for k,t in owners.items() if t in (focus or tags[1:])}
    if not moving:raise RuntimeError(tags)
    nearby=moving|{k for k in bank.keys()-moving if any(overlap(bank[k],bank[q]) for q in moving)}
    issues=flood(bank,verts,nearby)
    missing=[(k,m) for k in moving for m in meta[k]["mating_targets"] if m not in bank]
    report=overlap_test(bank,sorted(moving),sorted(nearby),.00005,False)
    report.update(digests=digests,focus=sorted(moving),invalid=issues,unresolved=sorted(missing),tested_objects=len(nearby),total=len(meta))
    out=WORK/tags[-1]/"fit.json"
    out.write_text(json.dumps(report,ensure_ascii=False,indent=1),"utf8")
    print("tested",len(nearby),"of",len(meta),"motions",len(moving),"unresolved",len(missing),"pairs",report["boolean_pairs"],
        "hits",len(report["hits"]),"unknown",len(report["unknown"]),"mesh",len(issues))
    for pair in sorted(report["hits"],key=lambda p:-p[2])[:25]:print(*pair)
    if missing:print("mates",sorted(missing)[:5])
    if issues:print(issues[:6])
    return report
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("jobs",nargs="+")
    p.add_argument("--only",nargs="+")
    a=p.parse_args()
    report=check(a.jobs,a.only)
    if report["invalid"] or report["hits"] or report["unknown"]:sys.exit(1)
