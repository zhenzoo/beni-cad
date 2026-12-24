from pathlib import Path
import sys
base=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(base/k) for k in ("cad","blender","scripts")]
from verify_service import *
from assembly_sources import AS_BUILT,dump
from assembly_playback import revision
from argparse import ArgumentParser
ap=ArgumentParser()
ap.add_argument("--job",required=True)
args=ap.parse_args(sys.argv[sys.argv.index("--")+1:])
folder=(AS_BUILT/args.job).resolve()
if folder.parent!=AS_BUILT.resolve() or not (folder/"native_check.json").exists():raise ValueError("missing studio")
res={}
for side in ("Left","Right"):
    prior=r.get(rev.CERT)["sides"][side]
    base=prior["inside"]
    stops=prior["outside"]
    record={}
    for count in (100,132):
        axes={}
        for k in base+stops:
            table=[]
            for n in range(count+1):
                q=n/count
                transform=rev.moved(k,q)@np.linalg.inv(refs[k])
                if not np.allclose(transform[:3,:3],np.eye(3),atol=1.e-7,rtol=0):raise ValueError(("rigid",k,n))
                if k in base and np.linalg.norm(transform[:3,3])>1.e-6:raise ValueError(("drive shift",k,n))
                table.append(transform[:3,3])
            axes[k]=table
        seen=set()
        controls=[]
        hits=0
        for s in stops:
            lo,hi=solid(s)[2:]
            for i,d in enumerate(axes[s]):
                if (s,tuple(d)) in seen:continue
                seen.add((s,tuple(d)))
                obj=None
                for k in base:
                    bottom,top=solid(k)[2:]
                    if np.any(hi+d<bottom-1.e-6) or np.any(lo+d>top+1.e-6):continue
                    if obj is None:obj=surface(s,d)
                    hits+=1
                    overlap=static(k).overlap(obj)
                    if overlap:raise ValueError(("crossing",k,s,count,i,len(overlap)))
        k=base[0]
        for i in range(count+1):
            q=i/count
            for j in (stops[0],stops[4]):
                earlier=r.events.shift(rules[k],q)-r.events.shift(rules[j],q)
                if np.linalg.norm(earlier)<1.e-5 or np.linalg.norm(earlier)>36.:continue
                if static(j).overlap(surface(k,earlier)):controls.append([k,j,i])
        if {v[1] for v in controls}!={stops[0],stops[4]}:raise ValueError(("control",side,count))
        record[str(count+1)]=dict(pairs=len(base)*len(stops)*(count+1),trees=hits,translations=len(seen),prior=controls)
        print(side,count,hits,[(x[1],x[2]) for x in controls][:5])
    res[side]=record
dump(folder/"joint_grid.json",dict(revision=revision(),proof=digest(rev.CERT),test=digest(Path(__file__)),native=r.get(folder/"native_check.json")["file"],sides=res))
