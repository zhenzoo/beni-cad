import argparse
import csv
from pathlib import Path

from coupon import dump, require, sha
from port_solve import inventory
from prototype_build import fresh_copy, load, safety
from spice import must_reject
from x5_artwork import inspect, native
from x5_build import predicates
from x5_layout import create
from x5_native import MODEL, design_files, guarded
from x5_view import project


def execution(work, profile):
    out = {}
    for kind in ("crash","twice","normal_error","changed","empty"):
        folder = work/kind/MODEL
        create(profile).save(folder)
        stimuli = []
        def runner(cli, fresh, label, args, codes):
            stimulus = design_files(fresh)
            stimuli.append(stimulus)
            attempt = len(stimuli)
            bad = 5 if kind=="normal_error" else 0xc0000409
            status = bad if (attempt==1 and kind!="empty") or kind=="twice" else 0
            dump(fresh/(label+".log.json"),dict(args=args,status=status))
            if kind=="changed":
                p=fresh/(MODEL+".kicad_sch")
                old=sha(p)
                with p.open("ab") as f:
                    f.write(b"\n")
                require(sha(p)!=old,"stimulus unchanged")
            if status:
                dump(fresh/"erc.json",dict(incomplete=True))
                raise RuntimeError(("fault",status))
            if kind!="empty":
                dump(fresh/"erc.json",dict(attempt=attempt))
            return status, ""
        callback = lambda:guarded(None,folder,"erc",["sch","erc"],"erc.json",runner=runner)
        if kind=="crash":
            callback()
            require(load(folder/"erc.json")==dict(attempt=2) and
                    load(folder/"erc.interrupted.json")["status"]==0xc0000409,"stale program output")
        elif kind in ("twice","normal_error"):
            try:
                callback()
            except RuntimeError as e:
                require(e.args[0]==("fault",5 if kind=="normal_error" else 0xc0000409),"wrong stop")
            else:
                raise ValueError("missing stop")
        else:
            must_reject(callback, "damaged source" if kind=="changed" else "empty program output")
        if kind!="crash":
            require(not (folder/"erc.json").exists(),"incorrect report published")
        require(len(stimuli)==(2 if kind in ("twice","crash") else 1) and
                all(i==design_files(folder) for i in stimuli),"retry contract")
        out[kind]=len(stimuli)
    return out


def alternate(work, stock, tag, change):
    folder=work/tag/MODEL
    for name in ("wiring.xml",MODEL+".kicad_pcb","output/stack.ipc2581","output/parts.csv",
                 "output/materials.csv","output/X5Bench.d356"):
        if name not in change:
            fresh_copy(stock/name,folder/name)
    return folder


def exercise(source,work):
    initial=safety(source)
    require(load(source/"manifest.json")["files"]==initial,"untrusted trial")
    profile=load(source/"device/module.json")
    controls=execution(work,profile)
    stock=source/MODEL
    proto=create(profile)
    comp,nets=inventory(stock/"wiring.xml")
    def readback(folder):
        return native(folder,proto,folder/"output",comp,nets)
    readback(stock)
    report={}
    for tag in ["turn","mirror"]:
        k="output/parts.csv"
        f=alternate(work,stock,tag,{k})
        with (stock/k).open(encoding="utf-8-sig") as q:
            rows=list(csv.DictReader(q))
        point,= [r for r in rows if r["Ref"]=="J3"]
        if tag=="turn":
            require(float(point["Rot"])==0,"centroid baseline")
            point["Rot"]="90"
        else:
            require(point["Side"]=="top","mount baseline")
            point["Side"]="bottom"
        with (f/k).open("x",encoding="utf8",newline="") as q:
            w=csv.DictWriter(q,fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        require(sha(f/k)!=sha(stock/k),"identical centroid")
        report[tag]=must_reject(lambda:readback(f),"centroid J3")
    job="X5Bench-job.gbrjob"
    f=alternate(work,stock,"reorder",set())
    output=f/"output/gbr"
    manifest=load(stock/"output/gbr"/job)
    cu=sorted([r for r in manifest["FilesAttributes"] if r["FileFunction"].startswith("Copper,")],
              key=lambda x:x["FileFunction"])
    require(len(cu)==4 and cu[1]["FileFunction"]!=cu[2]["FileFunction"], "copper layers")
    cu[1]["FileFunction"],cu[2]["FileFunction"]=cu[2]["FileFunction"],cu[1]["FileFunction"]
    dump(output/job,manifest)
    for p in (stock/"output/gbr").iterdir():
        if p.name!=job:
            fresh_copy(p,output/p.name)
    report["reorder"]=must_reject(lambda:inspect(f,proto,"wiring.xml"),"Gerber order")
    image=stock/"output/top.png"
    project(image,proto)
    (x,y),d=proto.drills[0]
    proto.drills[0]=((x+1.7,y),d)
    report["registration"]=must_reject(lambda:project(image,proto),"mounting hole occluded")
    info=lambda name:load(source/"verification"/(name+".json"))
    result=info("board")
    for tag,slot,field,reject in [
        ("ground","unscreened","peak_A","electrical disposition"),
        ("sag","short","faults","rail witness")]:
        p,c=info("power"),info("logic")
        predicates(profile,p,c,result)
        if slot=="short":
            require(c["rail"][slot][field]==0,"fault state changed")
            c["rail"][slot][field]=1
        else:
            require(p[slot][field]>.3,"real failure missing")
            p[slot][field]=p["screened"][field]
        report[tag]=must_reject(lambda:predicates(profile,p,c,result),reject)
    require(initial==safety(source),"control project changed")
    dump(work/"results.json",dict(process=controls,rejected=report,release=False))
    return report


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("work",type=Path)
    args=p.parse_args()
    require(not args.work.resolve().is_relative_to(args.source.resolve()),"outside project")
    args.work.mkdir(parents=True,exist_ok=False)
    print(exercise(args.source,args.work))
