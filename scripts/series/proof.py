from __future__ import annotations
import argparse
import importlib
import time
import traceback

from episode import Studio, Meshes, Shot, WORK, FPS, ensure, np, cv2, dump, digest


def load_episode(code,geometry):
    film=importlib.import_module(code.lower()).Film
    if hasattr(film,"register"):
        film.register(geometry)
    return film(geometry)


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("code")
    cli.add_argument("--width",type=int,default=1024)
    cli.add_argument("--scale",type=float,default=1.38)
    cli.add_argument("--name",default="print")
    cli.add_argument("--samples",nargs="*",type=float)
    cli.add_argument("--scene",action="store_true")
    cli.add_argument("--step",type=float)
    cli.add_argument("--skip",action="store_true")
    cli.add_argument("--start",type=float,default=0.)
    cli.add_argument("--stop",type=float)
    args=cli.parse_args()
    g=Meshes()
    film=load_episode(args.code,g)
    engine=Studio(g,args.scale,args.width)
    d=WORK/"print"/args.name
    d.mkdir(exist_ok=True,parents=True)
    if args.step:
        samples=np.arange(args.start,args.stop or film.duration,args.step)
    else:
        samples=args.samples or [0.,*map(lambda t:t+film.start,film.stops),film.duration-1.]
    results=[]
    tick=time.perf_counter()
    errors=[]
    for n,t0 in enumerate(samples):
        t=t0+film.start*args.scene
        try:
            frame,small,rec=film.frame(engine,t)
        except Exception as exc:
            if not args.skip:
                raise
            errors.append((t,str(exc)))
            continue
        file=d/f"{n:04}-{t:07.2f}.jpg"
        ensure(cv2.imwrite(str(file),cv2.cvtColor(frame,cv2.COLOR_RGBA2BGR),[cv2.IMWRITE_JPEG_QUALITY,97]),"proof encode")
        results.append(rec)
    dump(d/"notes.json",dict(slug=film.slug,seconds=film.duration,replay=film.receipt,shots=results,errors=errors))
    print(film.slug,film.duration,"s",len(results),"frames",round((time.perf_counter()-tick)*1e3/max(1,len(results)),1),"ms/frame")
    print("errors",len(errors),str(errors[:5])[:650])
    ensure(not errors,"invalid lettering")


if __name__=="__main__":
    main()
