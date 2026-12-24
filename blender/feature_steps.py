from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_performer import *
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.fps=24
sc.render.fps_base=1.
actor0=Performer(sc)
rows=[direction(k,i) for k in ("scale","step") for i in range(SHOTS[k].frames)]
actor0.controls(rows)
sample=[]
chair=[]
for name in ("scale","step"):
    selected=[r for r in rows if r["group"]==name]
    rates=np.diff(np.array([r["head"] for r in selected]))*RATE
    print(name,max(abs(rates)))
    assert max(abs(rates))<5.
    for r in selected:
        key=(name,r["local"])
        m=actor0.counters[key]
        assert min(x[2] for x in m["soles"].values())<m["ground"]+.002
        v=View(**r["view"])
        up=np.array(v.project([13.658,0.,218.]))
        floor=np.array([v.project([0.,k,0.]) for k in (97.,-97.)])
        assert floor[:,1].max()<1073. and up[1]>8.,(name,r["local"],up.tolist(),floor.tolist())
        chair.append([name,r["local"],r["moment"],m["ground"],up[1],floor[:,1].max()])
        sample.append(dict(event=r,poses=m))
print("bounds",min(r[-2] for r in chair),max(r[-1] for r in chair))
dump(DATA/"actor_body.json",dict(material=sha(SURFACE),mesh=actor0.rig["hash"],clip=sha(CAPTURE),script=sha(ROOT/"blender/feature_performer.py"),part=sha(DOC),samples=sample))
