import math

import numpy as np
from shapely import union_all
from shapely.geometry import LineString, Point

from coupon import require
from spice import Pair, must_reject
from x5_signal import run

PAIR = {"USB_DP": ("J4", "3", "D2", 105), "USB_DN": ("J4", "2", "D1", 103)}
RATE = 480e6


def path(pads, lines, profile, name):
    ref, pin, diode, md = PAIR[name]
    here = [p for p in pads if p["net"]==name]
    require(len(here)==3 and all(p["kind"]=="smd" for p in here), "USB via or extra pin")
    points = {(p["ref"],p["pin"]):(p["x"],p["y"]) for p in here}
    start = ("J2",str(md-100))
    require(set(points)=={start,(ref,pin),(diode,"1")}, "USB polarity")
    src, end, tvs = points[start], points[ref,pin], points[diode,"1"]
    segs = [(layer,xy) for layer,n,xy in lines if n==name]
    require(len(segs)>=2 and {l for l,t in segs}=={"F.Cu"}, "USB layer")
    widths = {t[-1] for _,t in segs}
    require(len(widths)==1, "USB discontinuous width")
    v = [src]
    while segs:
        hit = [i for i,(_,line) in enumerate(segs) if v[-1] in [tuple(line[:2]),tuple(line[2:4])]]
        require(len(hit)==1, "USB open or stub")
        _,s = segs.pop(hit[0])
        v.append(tuple(s[2:4]) if tuple(s[:2])==v[-1] else tuple(s[:2]))
    require(v[-1]==end and tvs in v and LineString(v).is_simple,"USB TVS route")
    for p,q,r in zip(v,v[1:],v[2:]):
        dot = sum((b-a)*(c-b) for a,b,c in zip(p,q,r))
        require(dot>0, "USB right-angle bend")
    row = profile["pins"][md-1]
    require(row["md"]==md and row["net"]==name and row["delay_ns"]>0, "module delay")
    total=LineString(v).length
    require(total<=203.2, "USB length")
    return dict(md=md, width_mm=widths.pop(),via_count=0,xy_mm=v,
                mm=total,pre_mm=LineString(v).project(Point(tvs)),module_ps=1000*row["delay_ns"])


def geometry(pads, legs, shapes, profile, model):
    paths = {n:path(pads,legs,profile,n) for n in PAIR}
    w = model["convergence"]["width_mm"]
    nearest = []
    all_cu = {n:p for (f,n),p in shapes.items() if f=="F" and n not in {*PAIR,"GND"}}
    net,term = shapes["In1","GND"],union_all([shapes["F",k] for k in PAIR])
    require(net.covers(term),"missing USB reference")
    gnd = term.distance(net.boundary)
    for n,q in paths.items():
        require(q["width_mm"]==w and w==model["best"]["width_mm"], "width not implemented")
        t = LineString(q["xy_mm"])
        require(t.project(Point(q["xy_mm"][1]))>1.5, "connector breakout boundary")
        p = LineString([t.interpolate(1.5),*q["xy_mm"][1:4]]).buffer(w/2)
        require(p.difference(shapes["F",n]).area<1.e-4, "trunk split")
        dist, other = min((p.distance(s),key) for key,s in all_cu.items())
        full, foe = min((shapes["F",n].distance(s),key) for key,s in all_cu.items())
        nearest.append(dict(line=n,trunk_mm=dist,other=other,full_mm=full,neighbor=foe))
        q["delay_ps"] = q["module_ps"] + q["mm"]*model["convergence"]["delay_ps_mm"]
    pos,neg = paths.values()
    require(len(pos["xy_mm"])==len(neg["xy_mm"])==9, "transition count")
    stride = abs(pos["xy_mm"][2][0]-neg["xy_mm"][2][0])
    require(abs(stride-w-model["convergence"]["spacing_mm"])<1.e-6,"pair separation")
    mismatch = abs(pos["mm"]-neg["mm"])
    require(mismatch<=.635 and gnd>.25, "in-plane skew or return neck")
    require(all(p["trunk_mm"]>=5*w for p in nearest),"USB trunk near unrelated signal")
    return dict(paths=paths, plane_gap_mm=gnd, length_delta_mm=mismatch, five_width_mm=5*w,
                spacing=nearest, skew_ps=abs(pos["delay_ps"]-neg["delay_ps"]), guide_limit_mm=.635,
                face="F.Cu", release=False)


def test_eye(pair, geometry, field, tag, pf, reverse=False, swapped=False, spacing=8):
    codes=[0,0,0,1,1,1,0,1,0,1,0,0,0,1,0,1,1,1,1,0,0,1,0,1,1,0,1,0,0,1,0,1]
    inputs = []
    dlys = []
    z = field["z_pair_ohm"]/2
    for n,q in geometry["paths"].items():
        pol = n[-1].lower()
        digital = [(bit ^ int(pol=="n")) for bit in codes]
        pts = [(0.,digital[0])]
        for j,(a,b) in enumerate(zip(digital,digital[1:]),1):
            if a!=b:
                pts.extend([(j/RATE,a),(j/RATE+.5e-9,b)])
        end = len(codes)/RATE
        pts.append((end,digital[-1]))
        generator = " ".join(f"{t:.14g} {bit*.01778}" for t,bit in pts)
        t1 = q["module_ps"]+q["pre_mm"]*field["delay_ps_mm"]
        t2 = (q["mm"]-q["pre_mm"])*field["delay_ps_mm"]
        dlys.append((t1+t2)*1.e-12)
        if reverse:
            t1,t2 = t2,t1
        inputs.extend([f"I{pol} 0 drv{pol} PWL({generator})",f"Rs{pol} drv{pol} 0 45",
                       f"T1{pol} drv{pol} 0 tap{pol} 0 Z0={z:.10g} TD={t1:.10g}p",
                       f"C{pol} tap{pol} 0 {pf}p",
                       f"T2{pol} tap{pol} 0 out{pol} 0 Z0={z:.10g} TD={t2:.10g}p",
                       f"Rr{pol} out{pol} 0 45"])
    nodes=["outp","outn"] if not swapped else ["outn","outp"]
    d = run(pair,tag,inputs,nodes,f".tran {spacing}p {end:.15g} 0 {spacing}p")
    wave = d[nodes[0]]-d[nodes[1]]
    t = d["time"]
    require(abs(t[-1]-end)<1.e-15 and np.diff(t).max()<=spacing*1.0001e-12, "data grid")
    centers = (np.arange(3,len(codes)-1)+.5)/RATE+np.mean(dlys)+.25e-9
    sample = np.interp(centers,t,wave)*np.where(codes[3:-1],1,-1)
    draw = np.linspace(centers[2]-1/RATE,centers[2]+6/RATE,351)
    return dict(label=tag,z_ohm=z*2,pf=pf,reverse=reverse,observations=len(t),
                min_midpoint_V=float(sample.min()),max_midpoint_V=float(sample.max()),
                peak_V=float(abs(wave).max()),inverted_samples=int(sum(sample<0)),
                ui_ns=1.e9/RATE,delay_ps=float(np.mean(dlys)*1.e12),
                trace=dict(ns=(draw*1e9).tolist(),V=np.interp(draw,t,wave).tolist()))


def oriented(case):
    require(case["inverted_samples"]==0,"reversed pair")


def evaluate(folder, paths, field):
    pair=Pair(folder)
    z = field["convergence"]
    lo,hi = [f(field["sensitivity"],key=lambda x:x["model"]["z_pair_ohm"])["model"] for f in (min,max)]
    trials={tag:test_eye(pair,paths,term,tag,pf,rev) for tag,term,pf,rev in [
        ("nominal",z,.42,False),("reverse",z,.5,True),("low",lo,.5,True),
        ("high",hi,.5,False),("loading",z,12.,False)]}
    for trial in trials.values():
        oriented(trial)
    swap=test_eye(pair,paths,z,"cross",.42,swapped=True)
    swap["reason"]=must_reject(lambda: oriented(swap),"reversed pair")
    refine=test_eye(pair,paths,z,"refined",.42,spacing=4)
    delta=abs(refine["min_midpoint_V"]-trials["nominal"]["min_midpoint_V"])
    require(delta<.003 and trials["loading"]["min_midpoint_V"]<trials["nominal"]["min_midpoint_V"],
            "sampling or capacitance")
    pair.finish()
    return dict(trials=trials,swapped=swap,refined=refine,dt_delta_V=delta,mask_test=None,
                fixtures=["32 idealized line states", "17.78 mA and 45 ohm at each end", "500 ps assumed edge",
                          "lossless odd-mode, nominal plus tolerance corners", "no connector or transceiver models"])
