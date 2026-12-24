import argparse
import csv
import json
from pathlib import Path

from beni_stack import need
from peripheral_paths import model
from peripheral_review import readback, unique_traces
from prototype_build import load


def rows(file):
    with file.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def fold(number):
    return None if number=="" else round(float(number),6)


def render(folder):
    data=readback(folder)
    graph=load(folder/"graph.json")
    counts=data["counts"]
    _,versions,_,_=model.model()
    book={}
    points={}
    lookup={}
    for layer in data["boards"]:
        name=layer["instance"]
        key=layer["net_id"] or name
        need(key not in book and layer["archive"]==versions[layer["assembly"]]["sha256"],"CAD instance")
        lookup[name]=key
        book[key]={"lands":[],"parts":[]}
        if not layer["net_id"]:
            raw=versions[layer["assembly"]]["pcbs"]["boards"][name]
            need(raw["radius"]==layer["radius"] and raw["hole"]==layer["bore"] and
                 raw["active_layers"]==layer["active"],"ring")
            for q in raw["pads"]:
                term=key+"."+q["ref"]+"."+str(q["pin"])
                book[key]["lands"].append([term,q["net"],q["x"],q["y"],None,q["w"],q["h"]])
    for r in rows(folder/"logical-lands.csv"):
        k=r["terminal"]
        key=lookup[r["instance"]]
        need(k not in points and k.startswith(key+"."),"duplicated pad")
        points[k]=r["local_net"]
        book[key]["lands"].append([k,points[k],*[fold(r[n]) for n in
                                  ("x_mm","y_mm","layer_index","width_mm","height_mm")]])
    for r in rows(folder/"model-bom.csv"):
        key=lookup[r["instance"]]
        need(key==r["network"],"placement mismatch")
        book[key]["parts"].append([r["ref"],r["value"],r["population"],*[fold(r[n]) for n in
                                 ("u_mm","v_mm","rotation_deg","du_mm","dv_mm","layer_index")]])
    for board in data["boards"]:
        key=lookup[board["instance"]]
        entry=book[key]
        need(len(entry["lands"])==board["pads"] and sum(p[2]!="DNP" for p in entry["parts"])==
             (board["installed"] or 0),"incomplete board "+key)
        w,h=board["board_uv_mm"] or [board["radius"]*2]*2
        for term,net,x,y,side,a,b in entry["lands"]:
            need(abs(x)<=w/2 and abs(y)<=h/2 and a>0 and b>0,"pad extents "+term)
    codes,_=unique_traces(graph)
    trace=dict(graph["original"])
    trace.update({k:val for k,val in graph["expanded"].items() if codes[k]==k})
    need(len(trace)==counts["unique"] and len(points)==counts["lands"],"visible coverage")
    need(all(p in points for v in trace.values() for p in v if ":" not in p),"hidden terminal")
    result=dict(book=book,paths=trace,alias={k:v for k,v in codes.items() if k!=v})
    return "window.beniPads="+json.dumps(result,ensure_ascii=False,separators=(",",":"),allow_nan=False)+";\n"


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("folder",type=Path)
    group=ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--check",type=Path)
    group.add_argument("--output",type=Path)
    a=ap.parse_args()
    script=render(a.folder)
    if a.check:
        need(a.check.read_text(encoding="utf8")==script,"landmark mismatch")
    if a.output:
        with a.output.open("x",encoding="utf8",newline="\n") as f:
            f.write(script)
    print("PCB display",len(script))
