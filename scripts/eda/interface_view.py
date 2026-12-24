import argparse
import json
from pathlib import Path

from gerbonara import GerberFile
from gerbonara.utils import MM
from shapely.geometry import Point, box

from copper import pad_shape, profile
from coupon import sha, require, write
from prototype_build import analyze, load
from spice import must_reject


def access(model, geometry, delta=.7):
    w,h=model["width"],model["height"]
    bodies={ref:box(v[0],v[2],v[1],v[3]) for ref,v in geometry["components"].items()}
    probes=[p for p in model["pads"] if p["ref"].startswith("TP")]
    bolts=[p for p in model["pads"] if p["ref"].startswith("H")]
    result=[]
    for pad in probes:
        point=Point(pad["x"],pad["y"]-delta)
        tip=point.buffer(.10,quad_segs=96)
        annulus=pad_shape(pad).difference(profile(pad["hole"]))
        require(annulus.contains(tip),"probe falls in drill")
        gap=min(point.distance(body)-1 for body in bodies.values())
        require(gap>0,"probe barrel collision")
        result.append(dict(ref=pad["ref"],pin=pad["pin"],net=pad["net"],x=point.x,y=point.y,
                           contact_mm=annulus.boundary.distance(tip),barrel_mm=gap))
    access=[]
    for p in bolts:
        pt=Point(p["x"],p["y"])
        access.append(min(pt.distance(b)-2.8 for b in bodies.values()))
        access.append(min(pt.distance(Point(q["x"],q["y"]))-3.7 for q in probes))
    require(min(access)>0, "fixture tool conflict")
    axis=model["poses"]["J1"][0]
    corridor=min(abs(p["x"]-axis)-2.85 for p in bolts if p["y"]<h/2)
    room=box(axis-corridor,0,axis+corridor,bodies["J1"].bounds[1]+.002)
    require(all(not room.intersects(g) for ref,g in bodies.items() if ref!="J1"),"blocked plug approach")
    j_width=bodies["J1"].bounds[2]-bodies["J1"].bounds[0]
    require(corridor>j_width/2,"mouth")
    return dict(points=result,driver_diameter_mm=5.6,driver_margin_mm=min(access),
                assumed_approach_width_mm=2*corridor,body_width_mm=j_width,
                tip_diameter_mm=.2,offset_mm=delta,probe_shoulder_diameter_mm=2.)


def board_data(root, name):
    info=load(root/name/"checks.json")
    model=load(root/name/"layout.json")
    comp=info["mechanics"]
    approach=access(model,comp)
    approach["fault"]=must_reject(lambda:access(model,comp,0.),"probe falls in drill")
    layer=GerberFile.open(root/name/"output"/"gbr"/(name+"-B_Cu.gbr"))
    planes=[g.outline for o in layer.objects if type(o).__name__=="Region" for g in o.to_primitives(MM)]
    require(len(planes)==int(name=="SenseC"),"missing return copper")
    return dict(name=name,model=model,planes=planes,stats={k:info[k] for k in (
                "width_mm","min_foreign_hole_mm","hole_edge_mm","copper_edge_mm","clearance_mm",
                "segments","wire_mm","via_count","through_holes","npth","ipc356","landing")},
                housings=comp["components"],access=approach)


def payload(root):
    board={name:board_data(root,name) for name in ("Map18","SenseC")}
    trial=load(root/"SenseC/simulation/simulation.json")
    faults=load(root/"faults.json")
    initial=min(float(t["message"].split("actual ")[1].split()[0]) for t in faults["legacy"]["causes"])
    native={k:sum([*v["erc"].values(),*v["drc"].values()]) for k,v in faults.items()}
    return dict(revision=sha(root/"manifest.json"),boards=board,initial=initial,
                groups=trial["groups"],ramps=trial["ramp"],bad=trial["negatives"],
                errors=native,jobs=trial["jobs"])


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("release",type=Path)
    dest=parser.add_mutually_exclusive_group(required=True)
    dest.add_argument("--out",type=Path)
    dest.add_argument("--check",type=Path)
    a=parser.parse_args()
    analyze(a.release)
    data=payload(a.release)
    script="window.BeniInterfaces="+json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n"
    if a.out:
        require(not a.out.exists(),"choose new output")
        write(a.out,script)
    else:
        require(a.check.read_text(encoding="utf-8")==script,"stale interface display")
    for k,board in data["boards"].items():
        print(k,"tool margin",round(board["access"]["driver_margin_mm"],3),"valid points",
              len(board["access"]["points"]),"opening",board["access"]["assumed_approach_width_mm"])


if __name__=="__main__":
    main()
