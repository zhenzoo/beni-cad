import argparse
from collections import defaultdict
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

from coupon import ROOT, require, sha
from port_solve import inventory
from prototype_build import load, safety
from x5_artwork import inspect
from x5_balance import CHOICES
from x5_build import predicates, workers
from x5_copper import GROUNDS, POWER
from x5_layout import create


def project(image, board):
    im = np.asarray(Image.open(image).convert("RGBA"))
    height, width, _ = im.shape
    require((width, height) == (1376, 1152), "uncalibrated canvas")
    scale = .827*width/board.width
    xy = []
    samples = []
    for (x, y), d in board.drills:
        u = round((x-board.width/2)*scale+width/2)
        v = round((y-board.height/2)*scale+height/2)
        r = int(scale*d*.74)
        j, i = np.where(im[v-r:v+r+1, u-r:u+r+1, :3].max(axis=2)<14)
        require(.86 < len(j)/(math.pi*(d*scale/2)**2) < 1.1, "mounting hole occluded")
        xy.append([x, y, 1])
        samples.append([u-r+i.mean()+.5, v-r+j.mean()+.5])
    require(len(xy) == 4, "fit needs four through holes")
    c, _, rank, _ = np.linalg.lstsq(xy, samples, rcond=None)
    residual = np.max(np.linalg.norm(np.array(xy)@c-samples, axis=1))
    require(rank == 3 and residual < .25 and abs(c[0,0]-c[1,1]) < .02 and
            abs(c[0,1])+abs(c[1,0]) < .02 and max(abs(c[0,0]-scale),abs(c[1,1]-scale)) < .1,
            "board registration")
    for x,y in [(0,12),(98,12),(0,66),(98,66)]:
        u,v = (np.array([x,y,1])@c).round().astype(int)
        sign = -1 if x else 1
        require(im[v,u+sign*4,1]>20 and im[v,u-sign*4,1]<12,"outline registration")
    return dict(width=width, height=height, pin_to_px=c.tolist(), max_hole_error_px=residual)


def compact(row, keys):
    return {k:row[k] for k in keys.split()}


def selector(profile, report, folder):
    design = create(profile)
    board, _, pads, lines = inspect(folder,design,"wiring.xml")
    require(json.loads(json.dumps(board)) == report, "plot board mismatch")
    nodes = {p["ref"]+"."+p["pin"]:p for p in pads if p["kind"] != "via"}
    _, nets = inventory(folder/"wiring.xml")
    terminals = defaultdict(list)
    routes = defaultdict(list)
    for key, net in nets.items():
        if not net.startswith("unconnected-("):
            terminals[net].append(key)
    for net, a, b, width, layer in design.legs:
        routes[net].append([*a,*b,width,layer])
    points = {}
    for key, p in nodes.items():
        if key in nets:
            points[key] = [p["x"],round(design.height-p["y"],6)]
    pins = []
    for p in profile["pins"]:
        address = p["conn"]+"."+str(p["pin"])
        x,y = points[address]
        require(math.dist([x,y],[20+p["x_mm"],22+p["y_mm"]])<.001, ("pin offset",address))
        require((p["net"] == nets[address]) if p["net"] else nets[address].startswith("unconnected-("),
                ("pin binding",address))
        pins.append(dict(address=address, **compact(p,"md signal domain reference delay_ns net disposition")))
    require([r["md"] for r in pins]==list(range(1,261)) and
            set(k for k in nodes if k.split(".")[0] in ["J1","J2","J3"])=={q["address"] for q in pins},
            "missing or duplicate pad")
    return dict(photo=project(folder/"output/top.png",design), pins=pins,
                routes=routes, terminals=terminals, points=points)


def readings(dc, signals, line, section):
    selected = next(c for c in dc["choices"] if c["order"] == dc["ranking"]["order"] and c["geometry"] == "wide")
    extreme = max(selected["samples"],key=lambda c:c["peak_A"])
    matching = next(c for c in selected["samples"] if c["temp_C"]==dc["reference"]["temp_C"] and
                    c["width_fraction"]==dc["reference"]["width_fraction"])
    def ground(lo, temp=20, scale=1.):
        return next(c for c in dc["ground_sweep"] if c["contact_ohm"][0]==lo and
                    c["temp_C"]==temp and c["metal_scale"]==scale)
    readings = {}
    for key,value,bank in [("ref",dc["reference"],POWER), ("match",matching,POWER), ("worst",extreme,POWER),
                           ("ten",ground(.010),GROUNDS), ("fifteen",ground(.015),GROUNDS),
                           ("limit",dc["screened"],GROUNDS)]:
        require(len(bank)==len(value["max_each_A"]) and
                bank[np.argmax(value["max_each_A"])]==value["md"] and
                value["peak_A"]==max(value["max_each_A"]), "terminal maximum")
        readings[key] = dict(bank=list(bank), **compact(value,"md max_each_A count temp_C contact_ohm peak_A"))
    trends = [dict(geometry=c["geometry"],ohm=CHOICES[c["order"]][0],tol=CHOICES[c["order"]][1],
                   **compact(c,"peak_A margin_V loss_W")) for c in dc["choices"]]
    rail = {k:compact(signals["rail"][k],"plot min_at_us min_V max_V peak_A source_V wire_ohm wire_nH")
            for k in ["before","after"]}
    for k,v in rail.items():
        samples = v["plot"]
        require(len(set(map(len,samples.values()))) == 1 and
                abs(min(samples["rail"])-v["min_V"])<.0005,"voltage curve")
    modes = {"normal":line["model"]["trials"]["nominal"],"swapped":line["model"]["swapped"]}
    usb = {key:compact(v,"trace inverted_samples delay_ps pf z_ohm ui_ns") for key,v in modes.items()}
    ranges = {key:[min(vals),max(vals)] for key in ["sensitivity","tighter"]
              if (vals:=[c["model"]["z_pair_ohm"] for c in section[key]])}
    return dict(rail=rail, rails={k:[len(v["cases"]),v["faults"]] for k,v in signals["rail"].items() if "cases" in v},
                comparisons=trends, branches=readings, usb=usb, process=ranges)


def render(folder):
    directory = folder/"verification"
    before = load(folder/"manifest.json")
    require(before["files"]==safety(folder) and before["release"] is False and before["workers"]==workers(),
            "unverified release")
    get = lambda stem:load(directory/(stem+".json"))
    profile, board = load(folder/"device/module.json"), get("board")
    dc, controls = get("power"), get("logic")
    predicates(profile,dc,controls,board)
    result = {**selector(profile,board["artwork"],folder/"X5Bench"),
              **readings(dc,controls,get("usb"),get("section")),
              "source":sha(folder/"manifest.json")}
    return "window.x5Review="+json.dumps(result,ensure_ascii=False,separators=(",",":"),allow_nan=False)+";\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("source",type=Path)
    ag = ap.add_mutually_exclusive_group(required=True)
    ag.add_argument("--check",type=Path)
    ag.add_argument("--output",type=Path)
    a = ap.parse_args()
    data = render(a.source)
    if a.check:
        require(a.check.read_text(encoding="utf8")==data,"outdated diagram")
    else:
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open("x", encoding="utf8",newline="\n") as f:
            f.write(data)
    print("render inputs",len(data))
