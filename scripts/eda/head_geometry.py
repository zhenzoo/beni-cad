from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import math

import numpy as np
import sexpdata
import shapely as sh
from shapely.geometry import LineString, Point, Polygon

from coupon import require
from head_check import field, group, layers, one, point, routes, verify_footprints


MIL = .0254
RING = 3*MIL
VIA_CLEAR = 6*MIL
TOL = 1e-7


@dataclass(frozen=True)
class Trace:
    net: str
    layer: int
    a: tuple
    b: tuple
    width: float
    uid: str

    @property
    def line(self):
        return LineString([self.a,self.b])


@dataclass(frozen=True)
class Hole:
    net: str
    start: int
    end: int
    xy: tuple
    diameter: float
    drill: float
    filled: bool
    uid: str


def conductors(pcb, names):
    require(not group(pcb,"arc"), "unsupported copper arc")
    def net(e):
        label = field(e,"net")
        require(label.startswith("/") and len(label)>1, "unnamed copper")
        return label[1:]
    traces = [Trace(net(t),names.index(field(t,"layer")),point(one(t,"start")[1:]),
                    point(one(t,"end")[1:]),field(t,"width"),field(t,"uuid")) for t in group(pcb,"segment")]
    holes = [Hole(net(v),*(names.index(x) for x in one(v,"layers")[1:]),point(one(v,"at")[1:]),
                  field(v,"size"),field(v,"drill"),str(field(v,"filling"))=="yes",field(v,"uuid"))
             for v in group(pcb,"via")]
    require(traces and all(t.a!=t.b and t.width>0 for t in traces), "invalid tracks")
    require(holes and all(h.start<h.end and h.diameter>h.drill>0 for h in holes), "invalid holes")
    return traces, holes


def stackup(pcb, names):
    depth, rows, mid = 0.,[],{}
    for f in group(one(one(pcb,"setup"),"stackup"),"layer"):
        thickness = field(f,"thickness")
        require(thickness>0, "invalid stack thickness")
        row = dict(name=f[1],thickness_mm=thickness)
        if field(f,"type")=="copper":
            mid[f[1]]=round(depth+thickness/2,8)
        if f[1].startswith("dielectric"):
            row.update(er=field(f,"epsilon_r"),loss_tangent=field(f,"loss_tangent"),material=field(f,"material"))
            require(row["er"]>1 and row["loss_tangent"]>=0, "invalid material model")
        rows.append(row)
        depth += thickness
    require(list(mid)==names and abs(depth-field(one(pcb,"general"),"thickness"))<TOL, "wrong stack centres")
    return rows,list(mid.values())


def ground(pcb,names):
    copper = defaultdict(list)
    for zone in group(pcb,"zone"):
        if group(zone,"keepout"):
            continue
        require(field(zone,"net")=="/GND","unknown reference pour")
        layer = names.index(field(zone,"layer"))
        for f in group(zone,"filled_polygon"):
            require(field(f,"layer")==names[layer],"fill layer")
            raw = Polygon([point(q[1:]) for q in group(one(f,"pts"),"xy")])
            shape = raw.buffer(0)
            require(not shape.is_empty and shape.is_valid and abs(shape.area-raw.area)<1.e-4,"changed fill area")
            copper[layer].append(shape)
    require(copper, "no reference polygons")
    return {i:sh.union_all(g) for i,g in copper.items()}


def single_path(label,lines,holes,mid,source):
    segments = [t for t in lines if t.net==label]
    transitions = [v for v in holes if v.net==label]
    graph = defaultdict(set)
    vertical,flat = 0.,defaultdict(float)
    def link(a,b):
        require(a!=b and b not in graph[a],"duplicate edge "+label)
        graph[a].add(b)
        graph[b].add(a)
    for t in segments:
        flat[t.layer]+=math.dist(t.a,t.b)
        link((*t.a,t.layer),(*t.b,t.layer))
    for v in transitions:
        vertical+=mid[v.end]-mid[v.start]
        link((*v.xy,v.start),(*v.xy,v.end))
    ends = [node for node,adjacent in graph.items() if len(adjacent)==1]
    require(len(ends)==2 and max(len(nodes) for nodes in graph.values())==2, "not a simple path "+label)
    seen,pending = set(),[ends[0]]
    while pending:
        pt = pending.pop()
        seen.add(pt)
        pending.extend(graph[pt]-seen)
    require(len(seen)==len(graph), "detached cycle "+label)
    sites = [p for p in source["pads"] if p["net"]==label]
    require(len(sites)==2, "expected two sites "+label)
    pins = []
    for x,y,layer in ends:
        options = [p for p in sites if p["layer"]==layer and abs(p["x"]-x)<=p["w"]/2 and abs(p["y"]-y)<=p["h"]/2]
        require(len(options)==1, "unanchored route "+label)
        p = options[0]
        pins.append(dict(ref=p["ref"]+"."+p["pin"],uv_mm=[x,y],layer=layer,kind=p["kind"],
                         centre_offset_mm=round(math.hypot(x-p["x"],y-p["y"]),6)))
    require(len(set(v["ref"] for v in pins))==2, "duplicated end "+label)
    return dict(name=label,ends=sorted(pins,key=lambda v:v["ref"]),segments=len(segments),
                planar_mm=round(sum(flat.values()),7),vertical_mm=round(vertical,7),
                total_mm=round(sum(flat.values())+vertical,7),spans=sorted([v.start,v.end] for v in transitions),
                by_layer_mm={str(i):round(d,7) for i,d in sorted(flat.items())})


def line_pairs(source,coords,traces,holes):
    records = []
    for first,old in source["matched"].items():
        legs = [single_path(n,traces,holes,coords,source) for n in (first,old["with_net"])]
        lengths = [q["total_mm"] for q in legs]
        require(all(abs(a-b)<1.1e-5 for a,b in zip(lengths,old["mm"],strict=True)), "CAD lengths "+first)
        mismatch = abs(lengths[1]-lengths[0])
        require(abs(mismatch-old["after"])<1.1e-5,"CAD skew "+first)
        records.append(dict(legs=legs,before_meander_mm=old["before"],skew_mm=round(mismatch,7),
                            same_layers=legs[0]["spans"]==legs[1]["spans"] and
                            legs[0]["by_layer_mm"].keys()==legs[1]["by_layer_mm"].keys()))
    require(records,"no differential routes")
    return records


def proximity(segments,holes,z):
    wires = [t for t in segments if t.layer==z]
    vias = [v for v in holes if v.start<=z<=v.end]
    if not wires:
        return dict(tracks=0,vias=len(vias))
    lines = np.array([t.line for t in wires])
    w = np.array([t.width for t in wires])
    n = np.array([t.net for t in wires])
    tree = sh.STRtree(lines)
    tt, vt, failures = None,None,[]
    for reach in (.5,2.,128.):
        a,b = tree.query(lines,predicate="dwithin",distance=reach)
        mask = (a<b)&(n[a]!=n[b])
        a,b = a[mask],b[mask]
        if not len(a):
            continue
        gaps = sh.distance(lines[a],lines[b])-(w[a]+w[b])/2
        j = int(gaps.argmin())
        if reach-w.max() > gaps[j]:
            tt = dict(mm=round(float(gaps[j]),7),nets=[wires[i].net for i in (a[j],b[j])],
                      items=[wires[i].uid for i in (a[j],b[j])])
            break
    require(tt or len(set(n))<2, "line spacing search incomplete")
    if vias:
        dots = np.array([Point(h.xy) for h in vias])
        dia = np.array([h.diameter for h in vias])
        labels = np.array([h.net for h in vias])
        for reach in (.5,2.,128.):
            a,b = tree.query(dots,predicate="dwithin",distance=reach)
            mask = labels[a]!=n[b]
            a,b = a[mask],b[mask]
            if not len(a):
                continue
            gaps = sh.distance(dots[a],lines[b])-(dia[a]+w[b])/2
            if reach-(dia.max()+w.max())/2 <= max(VIA_CLEAR,gaps.min()):
                continue
            def row(j):
                h,t = vias[a[j]],wires[b[j]]
                return dict(mm=round(float(gaps[j]),7),via_net=h.net,track_net=t.net,via_xy=list(h.xy),
                            layer=z,items=[h.uid,t.uid],track=[t.a,t.b])
            vt = row(int(gaps.argmin()))
            failures = [row(j) for j in np.where(gaps<VIA_CLEAR-TOL)[0]]
            break
        require(vt or len(set([*labels,*n]))<2,"via spacing search incomplete")
    return dict(tracks=len(wires),vias=len(vias),widths_mm=dict(Counter(str(t.width) for t in wires)),
                track_to_track=tt,via_to_track=vt,via_track_violations=failures)


def projection(label,lines,planes):
    out = []
    for t in lines:
        if t.net!=label:
            continue
        for k in (t.layer-1,t.layer+1):
            if k in planes:
                uncovered = t.line.difference(planes[k])
                out.append(dict(layer=t.layer,reference=k,mm=round(t.line.length,7),
                                missing_mm=round(uncovered.length,7),uid=t.uid))
    require(out,"no adjacent ground "+label)
    return dict(traced_mm=round(sum(d["mm"] for d in out),6),
                uncovered_mm=round(sum(d["missing_mm"] for d in out),6),segments=out)


def straight_pair(lines,planes):
    pairs = []
    for p in [t for t in lines if t.net=="CLK+" and t.layer==0 and t.a[0]==t.b[0]]:
        for n in [t for t in lines if t.net=="CLK-" and t.layer==0 and t.a[0]==t.b[0]]:
            require(n.width==p.width,"clock line width mismatch")
            lo = max(min(t.a[1],t.b[1]) for t in (n,p))
            hi = min(max(t.a[1],t.b[1]) for t in (n,p))
            if hi<=lo:
                continue
            w = p.width
            x1,x2 = sorted((p.a[0],n.a[0]))
            pitch = round(x2-x1,7)
            patch = sh.box(x1-w/2,lo,x2+w/2,hi)
            missing = patch.difference(planes[1])
            pairs.append(dict(y_mm=[lo,hi],x_mm=[x1,x2],length_mm=round(hi-lo,7),pitch_mm=pitch,
                              width_mm=w,gap_mm=round(pitch-w,7),uncovered_area_mm2=round(missing.area,9)))
    require(pairs, "no parallel clock lines")
    continuous = [p for p in pairs if p["uncovered_area_mm2"]<1e-8]
    return sorted(pairs,key=lambda p:p["y_mm"]),continuous


def choose(candidates,stack,mask_er=3.8,goal=100.):
    from x5_line import cross_section
    cover,foil,insulator,_=stack[:4]
    require([q["name"] for q in stack[:4]]==["F.Mask","F.Cu","dielectric 1","In1.Cu"],"unexpected surface")
    mat=dict(outer_mm=insulator["thickness_mm"],foil_mm=foil["thickness_mm"],outer_er=insulator["er"],
             mask_field_mm=cover["thickness_mm"],mask_trace_mm=cover["thickness_mm"],mask_er=mask_er)
    rows={}
    for label,row in candidates.items():
        check=row["drc"]
        if check["errors"] or check["open_items"] or check["parity"]:
            rows[label]=dict(veto="native DRC or parity")
            continue
        if row["via_track_events"] or row["narrow"] or row["rings"]:
            rows[label]=dict(veto="fabrication screen")
            continue
        clean=[s for s in row["parallel"] if not s["uncovered_area_mm2"]]
        if not clean:
            rows[label]=dict(veto="no continuous reference")
            continue
        section=max(clean,key=lambda q:q["length_mm"])
        w,g=section["width_mm"],section["gap_mm"]
        z=cross_section(w,g,step=.001,extent=1.8,laminate=mat)["z_pair_ohm"]
        rows[label]=dict(width_mm=w,pitch_mm=section["pitch_mm"],pair_ohm=z,loss_ohm=round(abs(z-goal),6))
    eligible=[name for name in rows if "veto" not in rows[name]]
    require(eligible,"no eligible route")
    winner=min(eligible,key=lambda key:(rows[key]["loss_ohm"],key))
    require(rows[winner]["loss_ohm"]<=.10*goal,"return to line geometry")
    return winner,rows


def inspect_board(folder,model):
    k = model.name
    pcb = sexpdata.loads((folder/(k+".kicad_pcb")).read_text("utf8"))
    req = json.loads((folder/(k+".kicad_pro")).read_bytes())["board"]["design_settings"]["rules"]
    layers(model,pcb)
    verify_footprints(model,pcb)
    routes(model,pcb)
    raw = model.data
    stack,mid = stackup(pcb,model.layers)
    planes = ground(pcb,model.layers)
    lines,holes = conductors(pcb,model.layers)
    pairs = line_pairs(raw,mid,lines,holes)
    table = {name:proximity(lines,holes,i) for i,name in enumerate(model.layers)}
    require(sum(d["tracks"] for d in table.values())==len(lines),"missing routes")
    spans = Counter()
    for v in holes:
        through = v.start==0 and v.end==len(mid)-1
        kind = ("through" if through else "adjacent" if v.end==v.start+1 else "multiple")
        spans[(kind,v.diameter,v.drill,v.filled)] += 1
    profile = dict(layers=table,plane_area_mm2={model.layers[i]:round(s.area,5) for i,s in planes.items()},
                   stack=stack,design_rules=req,minimum_width_mm=min(t.width for t in lines),
                   thin_segments=sum(t.width<RING-TOL for t in lines),
                   undersize_rings=sum(v.filled and v.diameter-v.drill<2*RING-TOL for v in holes),
                   hole_classes=[dict(span=kind,diameter_mm=d,drill_mm=h,filled=f,count=c)
                                 for (kind,d,h,f),c in sorted(spans.items())],pairs=pairs)
    weak = [row for d in table.values() for row in d.pop("via_track_violations",[])]
    weak.sort(key=lambda r:(r["mm"],r["items"]))
    profile.update(via_track_events=len(weak),via_net_contacts=len({(r["items"][0],r["track_net"],r["layer"]) for r in weak}),
                   closest_event=weak[0] if weak else None)
    if k=="Sensor":
        profile["projection"] = {n:projection(n,lines,planes) for n in ("CLK+","CLK-")}
        profile["parallel"],clear = straight_pair(lines,planes)
        profile["reference_pitches_mm"] = sorted({p["pitch_mm"] for p in clear})
    return profile,weak
