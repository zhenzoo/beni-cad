from cranial_fit import *
from pathlib import Path

def gather(tags):
    keep=lambda k:not (k.endswith("_Right") or k.endswith("_Left") or k=="Fastener_Yaw_4" or (k.startswith(("PDB_R","PDB_C","PDB_L","PDB_U","PDB_V","PDB_S","PDB_D")) and k not in ("PDB_Carrier_Board","PDB_Leads","PDB_Soldermask")))
    bank,verts,owners,meta,digests=take([t for t in tags if t!="swind01"],keep)
    if "swind01" in tags:
        d=WORK/"swind01"
        a=json.loads((d/"assembly.json").read_text("utf8"))
        sha=hashlib.sha256((d/"assembly.FCStd").read_bytes()).hexdigest()
        if sha!=a["sha256"]:raise ValueError(sha)
        digests["swind01"]=sha
        with np.load(d/"studio.npz") as w:
            for row in a["parts"]:
                k=row["id"]
                v,i=[w[row["prefix"]+c] for c in "vi"]
                verts[k]=(v,i)
                bank[k]=(None,v.min(0),v.max(0))
                owners[k]="swind01"
                meta[k]=row
    return bank,verts,owners,meta,digests

def check(tags,focus=None):
    bank,verts,owners,meta,digests=gather(tags)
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
