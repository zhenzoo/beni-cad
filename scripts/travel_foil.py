from yaw_mates import *
import clock_roll as roll
import time

BASE=["trunk02","seat01","swivel02","yawpcb03","yw03"]
HIGH=["cap02","visor01","nest02","roof03","lens02","swivel02"]
def test(labels):
    root="Root" in labels
    high=bool(set(["Starboard","Port"]).intersection(labels))
    tags=list(dict.fromkeys((BASE if root else [])+(HIGH if high else []))) or ["swivel02"]
    shapes={}
    for label in labels:
        v,i,_=roll.bundle(label,True)["Wrap"]
        s=manifold(v,i)
        if s.status()!=mf.Error.NoError:raise RuntimeError((label,s.status()))
        shapes[label]=s,v.min(0),v.max(0)
    bank,raw,owners,meta,digests=gather(tags)
    nearby={k for k in bank if any(overlap(bank[k],s) for s in shapes.values())}
    errors=flood(bank,raw,nearby)
    ids=sorted(nearby|shapes.keys())
    report=overlap_test({**bank,**shapes},sorted(labels),ids,.000007,False)
    print(len(nearby),len(errors),report["boolean_pairs"],len(report["hits"]),report["unknown"][:3],flush=True)
    for p in sorted(report["hits"],key=lambda p:-p[2])[:31]:print(*p,flush=True)
    return report

if __name__=="__main__":test(sys.argv[1:] or roll.SECT)
