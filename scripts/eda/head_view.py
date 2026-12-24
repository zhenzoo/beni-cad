import argparse
import json

import sexpdata

from coupon import ROOT, require, write
from head_check import field, group, one, point, props
from head_review import REVIEW, inputs, manifest, read
from head_spacing import Layout, solve


def diagram(model, path, report):
    board = sexpdata.loads(path.read_text("utf8"))
    summaries = report["cards"][model.name]
    data = model.data
    indices = {i:n for n,i in enumerate(model.layers)}
    tracks = []
    for t in group(board,"segment"):
        a,b = [point(one(t,side)[1:]) for side in ("start","end")]
        tracks.append([indices[field(t,"layer")],field(t,"net")[1:],*a,*b,field(t,"width")])
    vias = []
    for v in group(board,"via"):
        lo,hi = one(v,"layers")[1:]
        vias.append([*point(one(v,"at")[1:]),indices[lo],indices[hi],field(v,"size"),field(v,"drill")])
    records = []
    for fp in group(board,"footprint"):
        label = props(fp)
        if "CAD_ID" not in label:
            continue
        ref = label["CAD_ID"].split(".")[1]
        p = model.sources[ref]
        pos = point(one(fp,"at")[1:])
        records.append([label["Reference"],p["label"],p.get("device",p["pkg"]),p["layer"],
                        *pos,round(p["du"],4),round(p["dv"],4),ref])
    pads = [[p["ref"],p["pin"],p["layer"],p["x"],p["y"],p["w"],p["h"],p["kind"],p["net"]] for p in data["pads"]]
    require(len(records)==summaries["parts"] and len(tracks)==summaries["segments"] and
            len(vias)==summaries["vias"] and len(pads)==summaries["terminals"],"view input drift")
    stats = {k:v for k,v in summaries.items() if k not in ("negative","shared","source")}
    return dict(stats=stats,parts=sorted(records),layers=model.layers,outline=data["outline"],
                holes=data["holes"],tracks=tracks,pads=pads,vias=vias,tie=data.get("tie",{}).get("xy",[]))


def data_set():
    report = read(REVIEW/"audit.json")
    require(report["files"]==manifest(REVIEW) and not report["release"],"audit no longer current")
    baseline = inputs()
    selected,spacing = solve(baseline["CPU"])
    require(report["spacing"]==spacing, "stale spacing")
    items = {}
    for k,card in baseline.items():
        model = selected if k=="CPU" else Layout(card)
        items[k] = diagram(model,REVIEW/k/(k+".kicad_pcb"),report)
    before = [s for s in baseline["CPU"]["parts"] if s["ref"] in ("C362","C363")]
    entries = []
    for case in ("baseline","overshoot","selected"):
        case_info = report["spacing"][case]
        errors = len(report["trials"][case]["breaks"]) if case!="selected" else report["cards"]["CPU"]["issues"]["unconnected"]
        entries.append({**case_info, "opens":errors})
    legacy = {p["ref"]:p["v"] for p in before}
    require(len(legacy)==2 and len(entries)==3,"missing comparisons")
    return dict(models=items,versions=entries,old=legacy,
                other=report["spacing"]["next_pair"],cleared=len(report["trials"]["omitted_return"]["breaks"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    p = ROOT/"docs/assets/engineering/compute/head-data.js"
    text = "window.beniHead="+json.dumps(data_set(),ensure_ascii=False,allow_nan=False,separators=(",",":"))
    if args.check:
        require(text==p.read_text("utf-8").strip(),"regenerate head-data.js")
    else:
        write(p,text)
    print("Reconstruction only",p.name,p.stat().st_size)


if __name__=="__main__":
    main()
