from copy import deepcopy

from coupon import require
from head_check import body_clearance
from head_layout import Layout


def offset_cpu(source, dv):
    data = deepcopy(source)
    require(data["id"]=="CPU" and dv>=0, "variant source")
    delta = {"C362":dv, "C363":-dv}
    for c in data["parts"]:
        ref = c["ref"]
        if ref in delta:
            require(c["label"]=="100n" and c["layer"]==11 and c["angle"]==0, "capacitor identity")
            c["v"] = round(c["v"]+delta[ref],6)
            c["offset"][1] = c["v"]
    for p in data["pads"]:
        if p["ref"] in delta:
            p["y"] = round(p["y"]+delta[p["ref"]],6)
    return data


def trial(source,dv):
    model = Layout(offset_cpu(source,dv))
    parts = model.sources
    a,b = parts["C362"],parts["C363"]
    separation = abs(a["v"]-b["v"])-(a["dv"]+b["dv"])/2
    margins = []
    for ref in ("C362","C363"):
        pad, = [q for q in model.pins[ref] if q["net"]=="GND"]
        via = min((p for p in source["vias"] if p["net"]=="GND" and p["hi"]==11),
                  key=lambda p:(pad["x"]-p["x"])**2+(pad["y"]-p["y"])**2)
        margin = min(pad["w"]/2-abs(pad["x"]-via["x"]),pad["h"]/2-abs(pad["y"]-via["y"]))-via["d"]/2
        margins.append(round(margin,6))
    return model,dict(dv_each_mm=dv,pair_gap_mm=round(separation,6), body=body_clearance(model),
                      ground_annulus_inside_pad_mm=margins)


def solve(source):
    original, before = trial(source,0)
    without = Layout(source)
    without.sources.pop("C362")
    remaining = body_clearance(without)
    require(set(before["body"]["pair"])=={"C362","C363"}, "recheck minimum pair")
    shift = round((remaining["min_mm"]-before["pair_gap_mm"])/2,6)
    model,candidate = trial(source,shift)
    require(candidate["body"]["min_mm"]>before["body"]["min_mm"] and
            candidate["body"]["min_mm"]==candidate["pair_gap_mm"]==remaining["min_mm"], "no packing improvement")
    require(min(candidate["ground_annulus_inside_pad_mm"])>=min(before["ground_annulus_inside_pad_mm"])>0,
            "via escapes pad")
    displaced, bad = trial(source,.25)
    require(min(bad["ground_annulus_inside_pad_mm"])<0, "invalid placement challenge")
    require(source==original.data,"source changed")
    return model,dict(baseline=before,overshoot=bad,selected=candidate,next_pair=remaining["pair"])
