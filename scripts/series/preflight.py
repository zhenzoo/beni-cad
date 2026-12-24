from __future__ import annotations
import sys
import numpy as np
from proof import load_episode, Meshes, FPS, ensure
from episode import Paper
from review import checks, validate_text, LIMITS
from score import CUES


def scan(film):
    plate=np.zeros((144,256,4),np.uint8)
    meta=[]
    stamp=dict(frames=round(film.duration*FPS),phases=film.phases,head=round(film.start*FPS),
               end=round((film.start+film.runtime)*FPS))
    for kind,t in film.cues:
        ensure(kind in CUES and 0<=t<film.duration,(kind,t))
    for i in range(stamp["frames"]):
        t=i/FPS
        scene=film.shot(t)
        c=scene.cam.calculate()
        paper=Paper(plate)
        try:
            scene.paint(paper,film.key)
            validate_text(paper.lines,i)
        except Exception:
            print("screen",i,t,t-film.start,scene.key)
            raise
        ensure(np.isfinite(scene.transform).all() and np.isfinite(scene.opacity).all() and
               np.isfinite(c.matrix).all() and np.isfinite(scene.tint).all(),"finite inputs")
        mask=scene.opacity>.05
        meta.append(dict(t=t,key=scene.key,visible=int(mask.sum()),tri=int(scene.g.commands[mask,0].sum()//3),
                         projection=c.matrix,span=c.span,az=c.az,el=c.el,cx=c.cx,cy=c.cy,
                         text=paper.lines,findings=scene.metrics))
    for key,(p,v) in LIMITS.items():
        values=np.array([r[key] for r in meta]) if key!="log_span" else np.log([r["span"] for r in meta])
        for n,limit in enumerate((p,v),1):
            diff=abs(np.diff(values,n=n))
            if diff.max()>limit:
                print(key,n,float(diff.max()),np.where(diff>limit)[0][::3][:24]/FPS-film.start)
    return checks(meta,stamp)


if __name__=="__main__":
    for code in sys.argv[1:]:
        print(code,scan(load_episode(code,Meshes())),flush=True)
