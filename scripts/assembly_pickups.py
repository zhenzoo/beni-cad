from assembly_layout import *
from assembly_director import SETS,view
import assembly_take as current
from importlib.util import spec_from_file_location,module_from_spec
from dataclasses import asdict

PREVIOUS=STAGE/"first_path"
BASELINE="aa7c02d205f8f29455147d235af97da4ec5b8a0e7a8d10231111cda7866b4645"

def indices():
    old=PREVIOUS/"assembly_take.py"
    if sha(old)!=BASELINE:raise ValueError("invalid earlier trajectory")
    module=spec_from_file_location("previous_assembly",old)
    earlier=module_from_spec(module)
    sys.modules[module.name]=earlier
    module.loader.exec_module(earlier)
    doc=get(STAGE/"layout.json")
    seats=get(SEATS)["pose"]
    p=Plan(tuple(doc["spacing"]))
    table,ids=earlier.tags(p.parts,seats,tuple(doc["spacing"]))
    if set(ids)!=set(p.ids):raise ValueError("inconsistent allocation")
    changes={k:(ids[k],r) for k,r in p.ids.items() if asdict(ids[k])!=asdict(r)}
    if not changes:raise ValueError("identical paths")
    original=set()
    changed=set()
    spans={}
    diff={}
    matrix_map={(ids[k],p.ids[k]) for k in p.ids}
    for name,a,b,plane in SETS:
        if name not in ("dock","loom","drive","spread","eyes","refit"):continue
        bad=[]
        for f in range(a,b):
            t=view(f).progress
            peak=0.
            for r,s in matrix_map:
                A=p.ref[r.peg]@earlier.local(r,t,p.ref[r.peg])
                B=p.ref[s.peg]@current.local(s,t,p.ref[s.peg])
                e=float(np.max(np.abs(A-B)))
                d=np.linalg.norm(earlier.target(r,t)-current.target(s,t))
                if r.shape!=s.shape and max(np.linalg.norm(earlier.target(r,t)),np.linalg.norm(current.target(s,t)))>1e-9:e=1.
                if r.shape and r.shape==s.shape:
                    for k in table[r]:
                        v=p.corners[k]
                        e=max(e,float(np.max(np.abs(earlier.offset(r,v,t)-current.offset(s,v,t)))))
                peak=max(peak,e,d)
            if peak<1.e-7:original.add(f)
            else:
                bad.append(f)
                changed.add(f)
            diff[f]=float(peak)
        spans[name]=bad
        print(name,len(bad),(min(bad),max(bad)) if bad else None,flush=True)
    if not original or not changed or original&changed or not all(diff[f]>1e-7 for f in changed):raise RuntimeError("no control")
    check=get(STAGE/"release_audit.json")
    assert check["source"]==sha(PANEL) and check["take"]==sha(Path(current.__file__))
    dump(STAGE/"retakes.json",dict(source=sha(PANEL),previous=BASELINE,take=check["take"],plan=sha(STAGE/"layout.json"),proof=sha(Path(__file__)),objects=sorted(changes),identical=sorted(original),replace=sorted(changed),sequence=spans,errors=diff))
    print("replace",len(changed),"unchanged",len(original),len(changes))

if __name__=="__main__":indices()
