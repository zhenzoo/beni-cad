import argparse
from collections import defaultdict
import json
import math

import sexpdata
import shapely as sh

from coupon import ROOT, require, sha, write
from head_geometry import conductors, ground, stackup
from head_routing import ROUTING, REVIEW, manifest, read, summary
from head_signal import heat


ASSETS=ROOT/"docs/assets/engineering/compute"


def read_copper(folder,card,report):
    names=list(report["layers"])
    pcb=sexpdata.loads((folder/card/(card+".kicad_pcb")).read_text("utf8"))
    stack,mid=stackup(pcb,names)
    require(stack==report["stack"],"stale stack")
    lines,holes=conductors(pcb,names)
    gaps=[]
    if card=="Sensor":
        plane=ground(pcb,names)[1]
        for label in ("CLK+","CLK-"):
            span=0.
            for t in lines:
                if t.layer!=0 or t.net!=label:
                    continue
                for part in sh.get_parts(t.line.difference(plane)):
                    if not part.is_empty and part.length:
                        gaps.append([label,*part.coords[0],*part.coords[-1],t.width])
                        span+=part.length
            require(abs(span-report["projection"][label]["uncovered_mm"])<1.e-6,"reference gap")
    return lines,holes,mid,gaps


def path(leg,lines,holes,z):
    graph=defaultdict(list)
    def connect(a,b,d):
        graph[a].append((b,d))
        graph[b].append((a,d))
    for t in lines:
        if t.net==leg["name"]:
            connect((*t.a,t.layer),(*t.b,t.layer),math.dist(t.a,t.b))
    for v in holes:
        if v.net==leg["name"]:
            connect((*v.xy,v.start),(*v.xy,v.end),z[v.end]-z[v.start])
    first,last=leg["ends"]
    p=(*first["uv_mm"],first["layer"])
    output=[[0,p[2]]]
    visited=set()
    s=0.
    while p not in visited:
        visited.add(p)
        next_steps=[q for q in graph[p] if q[0] not in visited]
        if not next_steps:
            break
        require(len(next_steps)==1,"ambiguous path")
        u,d=next_steps[0]
        s+=d
        if u[2]!=p[2]:
            output.append([round(s-d,6),p[2]])
            output.append([round(s,6),u[2]])
        p=u
    output.append([round(s,6),p[2]])
    require(len(visited)==len(graph) and p==(*last["uv_mm"],last["layer"]) and
            abs(s-leg["total_mm"])<1e-6,"path reconstruction")
    return dict(name=leg["name"],length=leg["total_mm"],flat=leg["planar_mm"],
                vias=len(leg["spans"]),start=first["ref"],end=last["ref"],profile=output)


def top(lines,holes):
    return dict(lines=[[t.net,*t.a,*t.b,t.width] for t in lines if t.layer==0],
                vias=[[v.net,*v.xy,v.diameter,v.drill] for v in holes if v.start==0])


def data():
    report=read(ROUTING/"routing.json")
    simulation=read(ROUTING/"signal.json")
    require(simulation["input"]==sha(ROUTING/"routing.json") and not report["release"],"stale experiment")
    require(manifest(REVIEW)==read(REVIEW/"audit.json")["files"],"changed review")
    require(manifest(ROUTING/"Sensor")==report["files"],"changed candidate")
    layers,profiles={},[]
    for card,state in report["baseline"].items():
        a,b,z,gaps=read_copper(REVIEW,card,state)
        for pair in state["pairs"]:
            profiles.append(dict(board=card,layers=len(z),before=pair["before_meander_mm"],
                                 skew=pair["skew_mm"],matched=pair["same_layers"],
                                 traces=[path(leg,a,b,z) for leg in pair["legs"]]))
        if card=="Sensor":
            layers["old"]=dict(**top(a,b),gaps=gaps)
    cases=simulation["cases"]
    for row in cases.values():
        g=row["geometry"]
        row["heat"]=heat(g["width_mm"],g["pitch_mm"],simulation["assumptions"]["geometry"])
    state=report["selected"]
    a,b,z,gaps=read_copper(ROUTING,"Sensor",state)
    layers["new"]=dict(**top(a,b),gaps=gaps)
    changes=report["hdi_trials"]["detour"]["detours"]
    edges=[]
    for d in changes:
        selected=[t for t in a if t.layer==d["layer"] and t.net==d["net"]]
        points=sh.LineString(d["after"])
        matches=[t for t in selected if points.covers(t.line)]
        require(matches and abs(sum(t.line.length for t in matches)-points.length)<1.e-6,"detour correspondence")
        widths={t.width for t in matches}
        require(len(widths)==1,"mixed widths")
        width=widths.pop()
        before=sh.LineString(d["before"])
        nearby=[h for h in b if h.start<=d["layer"]<=h.end and h.net!=d["net"]]
        distance=lambda shape,h:shape.distance(sh.Point(h.xy))-(h.diameter+width)/2
        via=min(nearby,key=lambda h:distance(before,h))
        old,new=distance(before,via),distance(points,via)
        gate=report["hdi"]["via_to_trace_screen_mm"]
        require(old<gate<=new,"missing clearance change")
        edges.append(dict(**d,width=width,via=[via.net,*via.xy,via.diameter,via.drill],
                          first=round(old,7),last=round(new,7),gate=gate))
    layers["edges"]=edges
    require(len([x for x in a if x.layer==0])==state["layers"]["F.Cu"]["tracks"],"missing traces")
    require(sum(t["vias"] for d in profiles for t in d["traces"])>0,"missing vias")
    layers["initial"]=summary(report["baseline"]["Sensor"])
    layers["final"]=summary(state)
    layers["segments"]=report["checks"]["second_run"]
    layers["warning"]=report["checks"]["drc"]["warnings"]
    layers["stack"]=state["stack"]
    layers["clock"]={key:dict(total_mm=d["pairs"][0]["legs"][0]["total_mm"],
                              gap_mm=d["projection"]["CLK+"]["uncovered_mm"])
                     for key,d in (("old",report["baseline"]["Sensor"]),("new",state))}
    return dict(boards=layers,pairs=profiles,sim=simulation,tests=report["tests"],
                steps=report["hdi_trials"],trials=report["candidates"],
                attempts={k:[dict(connections=v["connections"],misses=v["misses"],sample=v["failed"][:3])
                             for v in report["attempts"][k]] for k in ("CPU","ISP")})


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    record=data()
    out=ASSETS/"head-signal-data.js"
    value="window.beniSignal="+json.dumps(record,ensure_ascii=False,allow_nan=False,separators=(",",":"))
    if args.check:
        require(value==out.read_text("utf-8").strip(),"regenerate signal visual")
    else:
        write(out,value)
    print(len(record["pairs"]),out.stat().st_size)


if __name__=="__main__":
    main()
