from collections import Counter, defaultdict
from itertools import combinations
import json
import math
import re
import subprocess
from xml.etree import ElementTree as ET

from coupon import require


def group(data, kind):
    return [d for d in data[1:] if isinstance(d, list) and str(d[0]) == kind]


def one(data, kind):
    items = group(data, kind)
    require(len(items) == 1, "single field "+kind)
    return items[0]


def field(data, kind):
    return one(data,kind)[1]


def props(data):
    return {q[1]:q[2] for q in group(data,"property")}


def point(p):
    return tuple(round(v,6) for v in (p[0]-148.5,105-p[1]))


def foot_id(fp):
    return props(fp)["Reference"]


def sheet_pins(model):
    board = model.data
    sites = {}
    for p in board["pads"]:
        terminal = p["pin"]
        if (model.name,p["ref"],terminal) == ("ISP","U3","9"):
            require(p["function"] == "exposed paddle", "ISP data source")
            terminal = "EP"
        key = (model.refs[p["ref"]],terminal)
        require(key not in sites, "duplicate source pin")
        sites[key] = p
    return sites


def compare_sheet(model, xml):
    source = sheet_pins(model)
    tree = ET.parse(xml)
    nodes = tree.findall(".//components/comp")
    labels = {c.attrib["ref"]:c for c in nodes}
    require(len(labels)==len(nodes) and set(labels)==set(model.refs.values()), "symbol inventory")
    for orig,ref in model.refs.items():
        require(labels[ref].findtext(".//field[@name='CAD_ID']") == model.name+"."+orig,"symbol backlink "+ref)
    require(not labels["U1"].findtext("footprint"), "U1 must be unplaced")
    nets = defaultdict(list)
    physical = defaultdict(list)
    for (designator,number),p in source.items():
        name = "/"+p["net"]
        terminal = designator+"."+number
        nets[name].append(terminal)
        if p["kind"]!="limit":
            physical[name].append(terminal)
    actual = {}
    for n in tree.findall(".//nets/net"):
        key = n.attrib["name"]
        require(key not in actual, "duplicate net")
        actual[key] = sorted(i.attrib["ref"]+"."+i.attrib["pin"] for i in n.findall("node"))
    require(actual == {n:sorted(ends) for n,ends in nets.items()}, "schematic endpoints")
    return dict(named=len(actual), physical_pairs=sum(len(ends)>1 for ends in physical.values()),
                logic_only=sum(n not in physical for n in nets),
                terminals=sum(len(v) for v in actual.values()))


def audit_bare(model,rows):
    expected = {k:v for k,v in sheet_pins(model).items() if v["kind"]!="limit"}
    found = set()
    errors = []
    require(rows[-1].startswith("999") and any("UNITS CUST 0" in line for line in rows), "test-point units")
    for line in rows:
        if not line.startswith("327"):
            continue
        key = (line[20:26].strip(),line[27:31].strip())
        require(key in expected and key not in found, "unexpected physical terminal "+str(key))
        found.add(key)
        p = expected[key]
        require(line[3:20].strip() == "/"+p["net"].upper(), "test-point net "+str(key))
        require(int(line[39:41])==p["layer"]+1, "test-point side "+str(key))
        for axis,start in (("x",42),("y",50)):
            error = abs(p[axis]-int(line[start:start+7])*.00254)
            require(error<=.001271, "test-point position "+str(key))
            errors.append(error)
    require(found==set(expected), "physical endpoint inventory")
    return {"pads":len(found),"ipc_max_axis_delta_mm":round(max(errors),7)}


def readback(cli, model, directory):
    exists = directory / "pins.d356"
    require(not exists.exists(),"previous export")
    subprocess.run([cli,"pcb","export","ipcd356","-o",exists.name,model.name+".kicad_pcb"],cwd=directory,
                   check=True,capture_output=True,timeout=90,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    rows = exists.read_text("ascii").splitlines()
    return audit_bare(model,rows)


def layers(model, pcb):
    b = model.data
    depth = field(one(pcb,"general"),"thickness")
    require(abs(depth-b["thickness"])<1e-6,"thickness mismatch")
    config = one(one(pcb,"setup"),"stackup")
    stack = [(j[1],field(j,"thickness")) for j in group(config,"layer")]
    expect = [("F.Mask",b["process"]["mask"])]
    for i,t in enumerate(b["layers"]):
        expect.append((model.layers[i],t))
        if i<len(b["stack_daylight"]):
            expect.append(("dielectric "+str(i+1), b["stack_daylight"][i]))
    expect.append(("B.Mask",b["process"]["mask"]))
    require(expect==stack, "stackup order")
    pour = [z for z in group(pcb,"zone") if not group(z,"keepout")]
    require(sorted((field(z,"layer"),field(z,"net")) for z in pour)==sorted((model.layers[i],"/GND") for i in b["planes"]), "plane list")
    require(all(group(z,"filled_polygon") for z in pour), "missing plane fill")
    return len(b["layers"])


def verify_footprints(model, pcb):
    refs,holes,seen = {},{},set()
    for f in group(pcb,"footprint"):
        ref = foot_id(f)
        require(ref not in seen, "duplicate footprint")
        seen.add(ref)
        if re.fullmatch("H[1-4]",ref):
            pad = one(f,"pad")
            require(str(pad[2])=="np_thru_hole", "plated mounting hole")
            holes[ref] = [*point(one(f,"at")[1:]),field(pad,"drill")/2]
        else:
            refs[ref] = f
    require(holes == {f"H{i+1}":p for i,p in enumerate(model.data["holes"])}, "mounting hole position or radius")
    require(set(refs)==set(model.refs.values()), "footprint coverage")
    pinset = set()
    for raw,part in model.sources.items():
        ref = model.refs[raw]
        f = refs[ref]
        require(props(f).get("CAD_ID")==model.name+"."+raw, "broken backlink")
        x,y,*rot = one(f,"at")[1:]
        a = rot[0] if rot else 0
        require(point((x,y))==tuple(round(part[t],6) for t in ("u","v")), "footprint position "+ref)
        require(a%360 == part["angle"]%360 and field(f,"layer")==model.layers[part["layer"]], "mount face or angle")
        if raw == "U1":
            require(not group(f,"pad") and "board_only" in map(str,one(f,"attr")[1:]),"invented U1 pads")
            require(len(group(f,"fp_circle"))==len(model.pins[raw]) and
                    all(field(c,"layer")=="Dwgs.User" for c in group(f,"fp_circle")),"logical markers")
        for item in group(f,"pad"):
            key = (ref,item[1])
            require(key not in pinset, "duplicate physical pin")
            pinset.add(key)
            require(not any(str(s).endswith("Paste") for s in one(item,"layers")), "paste not approved")
    pins = {k for k,p in sheet_pins(model).items() if p["kind"]!="limit"}
    require(pinset==pins, "physical pad inventory")
    outline = [tuple(round(axis,6) for axis in pt) for pt in model.data["outline"]]
    edge = [(point(one(t,"start")[1:]),point(one(t,"end")[1:])) for t in group(pcb,"gr_line") if field(t,"layer")=="Edge.Cuts"]
    require(Counter(edge)==Counter(zip(outline,outline[1:]+outline[:1])), "edge contour")
    return len(holes)


def routes(model, pcb):
    nets = {field(pad,"net") for fp in group(pcb,"footprint") for pad in group(fp,"pad") if pad[1]}
    require(nets-{""}=={"/"+n for n in model.data["nets"]},"board net set")
    expected = Counter()
    for t in model.data["routes"]:
        for a,b in zip(t["pts"],t["pts"][1:]):
            expected[("/"+t["net"],model.layers[t["layer"]],t["w"],tuple(a),tuple(b))] += 1
    actual = Counter()
    endpoints = {}
    for t in group(pcb,"segment"):
        net = field(t,"net")
        a,b = (point(one(t,s)[1:]) for s in ("start","end"))
        side = field(t,"layer")
        actual[(net,side,field(t,"width"),a,b)] += 1
        endpoints[str(field(t,"uuid"))] = (net,[a,b],[side])
    require(expected==actual, "track geometry or net")
    exp = Counter()
    for v in model.data["vias"]:
        exp[("/"+v["net"],v["x"],v["y"],v["d"],v["drill"],model.layers[v["lo"]],model.layers[v["hi"]],v["technology"]=="filled stacked")] += 1
    got = Counter()
    for v in group(pcb,"via"):
        name = field(v,"net")
        pos = point(one(v,"at")[1:])
        start,end = one(v,"layers")[1:]
        got[(name,*pos,field(v,"size"),field(v,"drill"),start,end,str(field(v,"filling"))=="yes")] += 1
        endpoints[str(field(v,"uuid"))] = (name,[pos],[start,end])
    require(got==exp, "via geometry or net")
    require(len(endpoints)==sum(exp.values())+sum(expected.values()), "duplicate conductor id")
    return endpoints


def diagnostic_links(model, directory, endpoints):
    records = json.loads((directory/"drc.json").read_bytes())
    pins = model.pins["U1"]
    output = []
    for d in records["violations"]:
        require(d["type"] in ("via_dangling","track_dangling") and d["severity"]=="warning", "unresolved board rule "+d["type"])
        entry, = d["items"]
        net,points,faces = endpoints[entry["uuid"]]
        options = [(math.dist(a,(p["x"],p["y"])),p["pin"],a,p) for p in pins
                   if "/"+p["net"]==net and model.layers[p["layer"]] in faces for a in points]
        require(bool(options), "dangling copper outside U1 net")
        gap,pin,at,p = min(options)
        require(abs(at[0]-p["x"])<=p["w"]/2 and abs(at[1]-p["y"])<=p["h"]/2,
                "dangling copper away from U1 "+net)
        output.append({"node":pin, "net":net[1:], "issue":d["type"], "u_mm":at[0], "v_mm":at[1],
                       "offset_mm":round(gap,6),"item":entry["uuid"]})
    require(len({d["node"] for d in output})==len(output), "nonunique boundary diagnostic")
    return sorted(output,key=lambda row:row["node"])


def body_clearance(model):
    gaps = []
    for a,b in combinations(model.sources.values(),2):
        if a["layer"]!=b["layer"]:
            continue
        dx,dy = [abs(a[t]-b[t])-.5*(a["d"+t]+b["d"+t]) for t in ("u","v")]
        signed = math.hypot(dx,dy) if min(dx,dy)>=0 else max(dx,dy)
        gaps.append((round(signed,6),a["ref"],b["ref"]))
    gap,r,s = min(gaps)
    require(gap>=0,"body overlap "+r+"/"+s)
    return dict(min_mm=gap,pair=[r,s],comparisons=len(gaps))
