from exact_contacts import *
from hashlib import sha256

def close(job):
    current=WORK/job
    report=json.loads((current/"motion_fit.json").read_text("utf8"))
    hits=report["hits"]
    names={k for a,b,*_ in hits for k in [a,b]}
    pos={sg:motion_frames(STAND_HIP,STAND_KNEE,side=sg) for sg in [1,-1]}
    shaped={}
    owners={}
    for tag,digest in report["files"].items():
        p=WORK/tag
        if sha256((p/"assembly.FCStd").read_bytes()).hexdigest()!=digest:raise ValueError(tag)
        d,meta=read_module(tag)
        for q in meta["parts"]:
            k=q["id"]
            if k not in names:continue
            M=pos[-1 if k.endswith("_Right") else 1].get(q["motion"],np.eye(4))
            geometry=d.getObject(k).Shape.copy()
            geometry.Placement=App.Placement(App.Matrix(*M.flatten().tolist())).multiply(geometry.Placement)
            shaped[k]=geometry
            owners[k]=tag
        App.closeDocument(d.Name)
    results=[]
    prior=json.loads((WORK/"planet01"/"motion_exact.json").read_text("utf8")) if job!="planet01" and (WORK/"planet01"/"motion_exact.json").exists() else None
    reuse=prior and all(report["files"].get(k)==v for k,v in prior["sources"].items())
    for a,b,x,_ in hits:
        same=next((q for q in prior["pairs"] if q["a"]==a and q["b"]==b and q["mesh"]==x),None) if reuse else None
        if same and all(owners[k] in prior["sources"] for k in [a,b]):
            results.append(same)
            continue
        va,vb=shaped[a],shaped[b]
        overlap=exact(va,vb)
        d=va.distToShape(vb)[0]
        print(a,b,round(x,6),round(overlap,7),round(d,6),flush=True)
        results.append(dict(a=a,b=b,mesh=x,solid_mm3=overlap,distance_mm=d))
    ng=[q for q in results if q["solid_mm3"]>1.e-6]
    record=dict(pairs=results,sources=report["files"],faults=ng,unresolved=report["unknown"],scope="BRep common and minimum distance at reference pose. Does not infer running fit or tolerance class from mesh.")
    (current/"motion_exact.json").write_text(json.dumps(record,indent=1),"utf8")
    if ng or report["unknown"]:raise RuntimeError(("exact interference",len(ng),len(report["unknown"])))
if __name__=="__main__":close(sys.argv[1])
