import csv
import json
import math
import re
from collections import Counter, defaultdict
from itertools import combinations
from xml.etree import ElementTree as ET

from gerbonara import GerberFile
from gerbonara.utils import MM
from sexpdata import loads
from shapely import STRtree
from shapely.geometry import Point, LineString, box
from shapely.ops import unary_union

from boardkit import add
from copper import geometry, holes, ipc356, item, mm, pad_shape, profile, rows, single, stroke, wire
from port_solve import inventory
from x5_carrier import G, H, MODEL, VIN, W
from x5_line import LAMINATE
from x5_pinout import need

FACES = ("F", "In1", "In2", "B")
ZONES = {"In1": G, "In2": VIN, "B": G}
THROUGH = {"thru_hole", "via"}
LAYER_MAP = (("F.Mask", "mask_trace_mm"), ("F.Cu", "foil_mm"), ("dielectric 1", "outer_mm"),
             ("In1.Cu", "inner_foil_mm"), ("dielectric 2", "core_mm"), ("In2.Cu", "inner_foil_mm"),
             ("dielectric 3", "outer_mm"), ("B.Cu", "foil_mm"), ("B.Mask", "mask_trace_mm"))


def stackup(tree, path):
    ipc = ET.parse(path / "stack.ipc2581")
    master = ipc.find(".//{*}Stackup")
    need(master.get("stackupStatus") == "PROPOSED", "stackup state")
    stacks = [(s.get("layerOrGroupRef").lower(), float(s.get("thickness")))
              for s in master.findall(".//{*}StackupLayer") if float(s.get("thickness"))]
    design = rows(item(item(tree, "setup"), "stackup"), "layer")
    actual = [(s[0], single(s, "thickness")) for s in design if rows(s, "thickness")]
    plan = [(name, LAMINATE[k]) for name, k in LAYER_MAP]
    need(plan == actual and [(k.lower().replace(" ", "_"), v) for k, v in actual] == stacks,
         "stack thickness sequence")
    measured = round(sum(s for _, s in stacks), 6)
    need(float(master.get("overallThickness")) == measured and master.get("whereMeasured") == "MASK", "IPC mask sum")
    for layer in design:
        if layer[0].startswith("dielectric "):
            src = "core_er" if layer[0].endswith("2") else "outer_er"
            need(single(layer, "epsilon_r") == LAMINATE[src], "impedance dielectric")
    need(single(item(tree, "general"), "thickness") == 1.6, "nominal thickness")
    return ipc, {"nominal_mm": 1.6, "to_mask_mm": measured, "layers": plan,
                 "delta_mm": round(measured-1.6, 6)}


def drill_key(x, y, axes):
    if not axes:
        return None
    a, b = axes if len(axes) == 2 else (axes[0], axes[0])
    d = min(axes)
    return stroke(x-(a-d)/2, y-(b-d)/2, x+(a-d)/2, y+(b-d)/2, d)


def intended(b, comp, nets):
    pads, endpoints = [], {}
    need(set(comp) == set(b.components), "BOM references")
    for ref, part in b.components.items():
        need(comp[ref] == {"value": part.value, "order": part.order, "footprint": part.package}, "value " + ref)
        for p in part.pads:
            key = ref + "." + p.n
            tag = wire(b.wire_name(part, p.n))
            need(endpoints.setdefault(key, tag) == tag, "common pad " + key)
            x, y = add(part.mount, (p.x, p.y))
            y = mm(H-y)
            pads.append(dict(ref=ref, pin=p.n, x=x, y=y, w=p.w, h=p.h, shape=p.shape, ratio=p.radius,
                             net=tag, kind=p.kind, hole=drill_key(x, y, p.drill), paste=p.kind == "smd"
                             and part.style != "probe"))
    need(endpoints == nets, "schematic vs carrier contacts")
    for i, ((x, y), dia) in enumerate(b.drills, 1):
        y = mm(H-y)
        pads.append(dict(ref=f"H{i}", pin="", x=x, y=y, w=dia, h=dia, shape="circle", ratio=0, net="",
                         kind="np_thru_hole", hole=drill_key(x, y, (dia,)), paste=False))
    for n, (x, y), size, bore in b.vias:
        x = mm(x)
        y = mm(H-y)
        pads.append(dict(ref="VIA", pin="", x=x, y=y, w=size, h=size, shape="circle", ratio=0, net=n,
                         kind="via", hole=drill_key(x, y, (bore,)), paste=False))
    return pads


def native(folder, b, path, comp, nets):
    tree = loads((folder / (MODEL + ".kicad_pcb")).read_text(encoding="utf-8-sig"))
    ipc, stack = stackup(tree, path)
    setup = item(tree, "setup")
    ox, oy = item(setup, "aux_axis_origin")
    need((ox, oy) == b.origin and single(setup, "pad_to_mask_clearance") == .04, "axis and mask")
    def local(pt):
        x, y, *extra = pt
        need(not extra or extra == [0], "unexpected rotation")
        return mm(x-ox), mm(oy-y)
    edges = [r for r in rows(tree, "gr_rect") if single(r, "layer") == "Edge.Cuts"]
    need(len(edges) == 1 and local(item(edges[0], "start")) == (0, H) and
         local(item(edges[0], "end")) == (W, 0), "native board outline")
    pads = intended(b, comp, nets)
    wanted = {(p["ref"], p["pin"], p["x"], p["y"]): p for p in pads}
    need(len(wanted) == len(pads), "duplicate land")
    poses = {}
    for fp in rows(tree, "footprint"):
        names = {p[0]: p[1] for p in rows(fp, "property")}
        ref = names["Reference"]
        x, y = local(item(fp, "at"))
        need(single(fp, "layer") == "F.Cu", "mount side")
        if not re.fullmatch(r"H[1-4]", ref):
            need((x, y) == (mm(b.components[ref].mount[0]), mm(H-b.components[ref].mount[1])), "placement " + ref)
            need(names["MPN"] == comp[ref]["order"] and names["Value"] == comp[ref]["value"]
                 and fp[0].split(":")[-1] == comp[ref]["footprint"], "package mismatch " + ref)
            poses[ref] = (x, y)
        for p in rows(fp, "pad"):
            dx, dy, *r = item(p, "at")
            key = ref, str(p[0]), mm(x+dx), mm(y-dy)
            need(key in wanted, f"pad location {key}")
            src = wanted.pop(key)
            need(not r and str(p[1]) == src["kind"] and str(p[2]) == src["shape"] and
                 item(p, "size") == [src["w"], src["h"]] and wire(single(p, "net", [""])) == src["net"] and
                 ("F.Paste" in item(p, "layers")) == src["paste"], f"pad definition {key}")
    for v in rows(tree, "via"):
        x, y = local(item(v, "at"))
        k = "VIA", "", x, y
        need(k in wanted, "unexpected via")
        ref = wanted.pop(k)
        need(ref["net"] == wire(single(v, "net")) and ref["w"] == single(v, "size")
             and ref["hole"][-1] == single(v, "drill") and set(item(v, "layers")) == {"F.Cu", "B.Cu"}, "via definition")
    need(not wanted and set(poses) == set(comp), "missing native pad")
    traces = [(single(s, "layer"), wire(single(s, "net")), stroke(*local(item(s, "start")),
               *local(item(s, "end")), single(s, "width"))) for s in rows(tree, "segment")]
    expected = [(f, n, stroke(a[0], H-a[1], t[0], H-t[1], d)) for n, a, t, d, f in b.legs]
    need(Counter(traces) == Counter(expected) and not rows(tree, "arc"), "native routing mismatch")
    planes = [(single(z, "layer").split(".")[0], wire(single(z, "net"))) for z in rows(tree, "zone")
              if rows(z, "filled_polygon")]
    need(sorted(planes) == sorted(ZONES.items()), "plane identity")
    mounts = [c.get("refDes") for c in ipc.findall(".//{*}Component")]
    need(Counter(mounts) == Counter({p["ref"] for p in pads if p["ref"] != "VIA"}), "IPC component set")
    exported = {wire(n.get("net")) for n in ipc.findall(".//{*}Set") if n.get("net")}
    need(exported == set(nets.values()), "IPC net names")
    for file, fields in (("parts.csv", "Ref"), ("materials.csv", "Refs")):
        with (path/file).open(encoding="utf-8-sig") as f:
            records = list(csv.DictReader(f))
        need(Counter(r[fields] for r in records) == Counter(comp.keys()), "assembly set")
        for r in records:
            ref = r[fields]
            c = comp[ref]
            if file == "parts.csv":
                need((mm(float(r["PosX"])), mm(float(r["PosY"]))) == poses[ref] and float(r["Rot"]) == 0
                     and r["Side"] == "top" and r["Package"] == c["footprint"] and r["Val"] == c["value"],
                     "centroid " + ref)
            else:
                need((r["Value"], r["Footprint"].split(":")[-1], r["Qty"], r["DNP"]) ==
                     (c["value"], c["footprint"], "1", ""), "BOM " + ref)
    ipccount = ipc356(path/(MODEL + ".d356"), pads)
    return dict(stack=stack, parts=len(comp), endpoints=len(nets), testpoints=ipccount), pads, traces


def touch(a, b):
    return a.distance(b) < .000001


def coating(gbr, pads, face, kind):
    side = face == "F"
    cache = {(p["ref"], p["x"], p["y"]): p for p in pads
             if (kind == "Paste" and side and p["paste"]) or (kind == "Mask" and
                 ((side and p["kind"] == "smd") or p["kind"] in ("thru_hole", "np_thru_hole")))}
    outlines = []
    for obj in GerberFile.open(gbr).objects:
        ref, = obj.attrs[".C"]
        key = ref, mm(obj.x), mm(obj.y)
        need(key in cache, f"unexpected {kind} at {key}")
        shape = geometry(obj)
        land = pad_shape(cache.pop(key))
        compare = land.buffer(.04, quad_segs=96) if kind == "Mask" else land
        need(shape.symmetric_difference(compare).area < .0001, f"opening {kind} {key}")
        outlines.append(shape)
    need(not cache, f"lost {kind} {face}")
    index = STRtree(outlines)
    pairs = [(a, b) for a, b in zip(*index.query(outlines, predicate="dwithin", distance=.6))
             if a < b] if outlines else []
    gap = min((outlines[a].distance(outlines[b]) for a, b in pairs), default=None)
    need(gap is None or gap >= .075-1.e-5, "mask web")
    return {"count": len(outlines), "min_gap_under_0p6_mm": None if gap is None else round(gap, 6)}


def artwork(path, pads, traces):
    def file(layer, ext=".gbr"):
        return path / (MODEL + "-" + layer + ext)
    manifest = json.loads(file("job", ".gbrjob").read_bytes())
    info = manifest["GeneralSpecs"]
    need((info["LayerNumber"], info["BoardThickness"], info["ImpedanceControlled"]) == (4, 1.6, True), "job setup")
    job = {q["Path"]: q["FileFunction"] for q in manifest["FilesAttributes"]}
    for i, face in enumerate(FACES, 1):
        need(job[file(face+"_Cu").name].startswith(f"Copper,L{i},"), "Gerber order")
    outline = GerberFile.open(file("Edge_Cuts")).objects
    need(len(outline) == 4 and all(type(t).__name__ == "Line" for t in outline), "edge format")
    boundary = unary_union([LineString(((t.x1, t.y1), (t.x2, t.y2))) for t in outline])
    board = box(0, 0, W, H)
    need(board.boundary.equals(boundary), "Gerber datum")
    drills = {}
    for mode in ("PTH", "NPTH"):
        raw = holes(file(mode, ".drl"))
        expected = [q["hole"] for q in pads if q["hole"] and ((q["kind"] in THROUGH) == (mode == "PTH"))]
        need(Counter(raw) == Counter(expected), mode + " drill mismatch")
        drills[mode] = raw
    cuts = {q: profile(q) for mode in drills.values() for q in mode}
    need(len(cuts) == sum(len(k) for k in drills.values()), "duplicate bore")
    void = unary_union(list(cuts.values()))
    need(board.contains(void) and void.distance(boundary) >= .3-1.e-6, "bore edge")
    gap = min(a.distance(b) for a, b in combinations(cuts.values(), 2))
    need(gap >= .35-1e-5, "drill spacing")
    plated = [q for q in pads if q["kind"] in THROUGH]
    ring = min(pad_shape(q).boundary.distance(cuts[q["hole"]]) for q in plated)
    analytic = min(min(p["w"]-abs(p["hole"][0]-p["hole"][2])-p["hole"][4],
                       p["h"]-abs(p["hole"][1]-p["hole"][3])-p["hole"][4])/2 for p in plated)
    need(ring >= .15-1.e-5 and analytic>=.15-1e-9 and abs(analytic-ring)<1e-5, "finished annulus")
    via_holes = [cuts[p["hole"]] for p in plated if p["kind"]=="via"]
    component_holes = [cuts[p["hole"]] for p in plated if p["kind"]=="thru_hole"]
    via_to_lead = min(a.distance(b) for a in via_holes for b in component_holes)
    lead_to_lead = min(a.distance(b) for a,b in combinations(component_holes,2))
    all_routes = []
    raw_copper, coat, netlist = defaultdict(list), {}, []
    for face in FACES:
        todo = {(p["x"], p["y"]): p for p in pads if p["kind"] in THROUGH
                or (face == "F" and p["kind"] == "smd")}
        src = file(face+"_Cu")
        labels = re.findall(r"%TO\.N,([^*]+)\*%\s*G36\*", src.read_text(encoding="utf8"))
        for o in GerberFile.open(src).objects:
            geom = geometry(o)
            kind = type(o).__name__
            if kind == "Region":
                need(labels, "plane without net")
                net = wire(labels.pop(0))
                netlist.append((face, net))
            else:
                net = wire(o.attrs[".N"][0])
                if kind == "Line":
                    q, = o.to_primitives(MM)
                    all_routes.append((face+".Cu", net, stroke(q.x1, q.y1, q.x2, q.y2, q.width)))
                else:
                    need(kind == "Flash" and (mm(o.x), mm(o.y)) in todo, f"{face} extra flash")
                    p = todo.pop((mm(o.x), mm(o.y)))
                    if face in ("F", "B"):
                        need(tuple(o.attrs.get(".P", ("VIA", ""))) == (p["ref"], p["pin"]), "terminal identity")
                    else:
                        need(o.attrs.get(".C", ("VIA",))[0] == p["ref"], "internal land")
                    need(net == p["net"] and geom.symmetric_difference(pad_shape(p)).area < 5.e-5,
                         f"{face} copper pad {p['ref']} {p['pin']}")
            need(net and board.covers(geom), "copper outside")
            raw_copper[face, net].append(geom)
        need(not todo and not labels, f"{face} copper missing")
        if face in ("F", "B"):
            for coat_type in ("Mask", "Paste"):
                coat[face+coat_type] = coating(file(face+"_"+coat_type), pads, face, coat_type)
    need(Counter(traces) == Counter(all_routes), "route export")
    need(sorted(netlist) == sorted(ZONES.items()), "plane export")
    layers = {key: unary_union(v) for key, v in raw_copper.items()}
    stats = {"drill_gap_mm": round(gap, 6), "ring_mm": round(analytic, 6), "ring_polygon_mm":round(ring,6),
             "via_to_lead_mm":round(via_to_lead,6), "lead_to_lead_mm":round(lead_to_lead,6),
             "drills": {k: len(d) for k, d in drills.items()},
             "coatings": coat, "tracks": len(traces), "min_width_mm": min(s[-1] for _, _, s in traces),
             "copper_layers": len(FACES)}
    return stats, layers, void, cuts


def continuity(layers, void, cuts, pads):
    distances = []
    edge = box(0., 0., W, H).boundary
    via_gap, edge_gap = math.inf, math.inf
    for face in FACES:
        pieces = [(net, geom) for (f, net), geom in layers.items() if f == face]
        for (n, a), (m, b) in combinations(pieces, 2):
            if not a.dwithin(b, 1.):
                continue
            distances.append((a.distance(b), face, n, m))
        for net, geom in pieces:
            edge_gap = min(geom.distance(edge), edge_gap)
            for p in pads:
                if p["hole"] and net != p["net"] and geom.dwithin(cuts[p["hole"]], 1.):
                    via_gap = min(via_gap, geom.distance(cuts[p["hole"]]))
    tight = min(distances)
    need(tight[0] >= .15-1.e-5, ("short or gap", tight))
    need(edge_gap >= .30-1.e-5 and via_gap >= .25-1.e-5, ("cut clearance", edge_gap, via_gap))
    groups = {q: g.difference(void) for q, g in layers.items()}
    nodes = {}
    for net in sorted({n for f, n in groups}):
        bridges = [p["hole"] for p in pads if p["net"] == net and p["kind"] in THROUGH]
        tiles = []
        for face in FACES:
            g = groups.get((face, net))
            if g is None:
                continue
            for island in getattr(g, "geoms", [g]):
                need(island.geom_type == "Polygon" and island.is_valid and island.area > 0, "degenerate trace")
                ends = {h for h in bridges if touch(cuts[h], island)}
                tiles.append((face, ends))
        for bridge in bridges:
            need(Counter(f for f, ends in tiles if bridge in ends) == Counter(FACES), "missing plated link")
        seen = {0}
        while True:
            joined = set().union(*(tiles[k][1] for k in seen))
            reached = {k for k, (_, e) in enumerate(tiles) if k not in seen and e & joined}
            if not reached:
                break
            seen.update(reached)
        need(len(seen) == len(tiles), "open after drilling " + net)
        nodes[net] = {"barrels": len(bridges), "islands": dict(Counter(f for f, _ in tiles))}
    return {"min_copper_mm": round(tight[0], 6), "nearest": tight[1:], "hole_copper_mm": round(via_gap, 6),
            "to_edge_mm": round(edge_gap, 6), "nets": len(nodes), "active": sum(not n.startswith("unconnected-(") for n in nodes),
            "isolated": sum(n.startswith("unconnected-(") for n in nodes), "topology": nodes}, groups


def inspect(folder, design, xml="native.xml"):
    output = folder / "output"
    comp, pins = inventory(folder / xml)
    native_result, pads, routes = native(folder, design, output, comp, pins)
    raw, layers, void, cuts = artwork(output / "gbr", pads, routes)
    checks, final = continuity(layers, void, cuts, pads)
    return dict(**native_result, **raw, **checks), final, pads, routes
