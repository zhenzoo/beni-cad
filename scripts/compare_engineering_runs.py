import argparse
import json
from pathlib import Path
import sys

from engineering_cases import load, require
from engineering_loop import CASES, SUITES, digest, outputs


def comparable(name, value):
    if name not in ("jf_librepcb","jf_kicad"):
        return value
    sys.path.insert(0,str(Path(__file__).resolve().parent/"eda"))
    try:
        from eda.compare import _signature
        return dict(value,negative=_signature(value["negative"]))
    finally:
        sys.path.pop(0)


def signature(folder,suite="full"):
    root = Path(folder).resolve()
    spec = load(root/"run.json")
    status = load(root/"status.json")
    items = status["items"]
    require(spec["format"]==1 and status["complete"] and not status["pending"], "incomplete replay")
    require(items==spec["items"]==spec["selection"]==SUITES[suite] and set(status["cases"])==set(items),"expected "+suite+" suite")
    results, ids, inputs, reused = {}, {}, {}, []
    versions = None
    for name in items:
        item = status["cases"][name]
        if item["reused"]:
            reused.append(name)
        attempt = (root/item["folder"]).resolve()
        require(attempt.parent==root/"attempts" and attempt.name.startswith(name+"-"),"wrong folder: "+name)
        entry = load(attempt/"record.json")
        key = entry.pop("id")
        require(item["state"]==entry["state"]=="verified" and entry["name"]==name,"failed case: "+name)
        require(key==item["id"]==digest(entry),"stale receipt: "+name)
        info = entry["dependencies"]
        require(info["name"]==name and entry["input"]==digest(info),"invalid input: "+name)
        require(info["parents"]=={p:ids[p] for p in CASES[name].parents},"parent drift: "+name)
        versions = versions or info["runtime"]
        require(versions==info["runtime"],"mixed environments: "+name)
        payload = attempt/"payload"
        require(entry["outputs"]==outputs(payload),"payload drift: "+name)
        value=load(payload/"values.json")
        require(value==entry["result"] and value["negative"] and value["measured"] and value["scope"],"broken result: "+name)
        ids[name]=key
        results[name]=value
        inputs[name]=digest({k:v for k,v in info.items() if k not in ("runtime","parents")})
    evidence = {"start_utc":spec["started"],"updated_utc":status["updated"],"versions":versions,"reused":reused,"receipts":ids}
    return results,inputs,evidence


def compare(folders,suite="full"):
    paths = [Path(f).resolve() for f in folders]
    require(len(set(paths))==len(paths)>=2,"two distinct runs are required")
    standard, sources, first = signature(paths[0],suite)
    details=[first]
    for path in paths[1:]:
        current,inputs,other=signature(path,suite)
        for name in standard:
            require(inputs[name]==sources[name],"input or evaluator differs: "+name)
            require(all(x["receipts"][name]!=other["receipts"][name] for x in details),"same underlying attempt: "+name)
            require(comparable(name,current[name])==comparable(name,standard[name]),
                    "different measurements or negative control: "+name)
        details.append(other)
    return dict(suite=suite,source_signatures=sources,runs=details,results=standard)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("runs",nargs="+",type=Path)
    p.add_argument("--out",type=Path)
    p.add_argument("--suite",choices=SUITES,default="full")
    args=p.parse_args()
    report=compare(args.runs,args.suite)
    if args.out:
        with args.out.open("x",encoding="utf-8",newline="\n") as f:
            json.dump(report,f,ensure_ascii=False,allow_nan=False,indent=2)
            f.write("\n")
    print(len(report["results"]),"cases with identical values and counterexamples across",len(report["runs"]),"independent runs")


if __name__=="__main__":
    main()
