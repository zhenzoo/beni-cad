from collections import Counter, defaultdict
import csv
from itertools import combinations
import json
from math import hypot, pi
import re
import warnings
from xml.etree import ElementTree as ET

from gerbonara import GerberFile, ExcellonFile
from gerbonara.utils import MM
from sexpdata import loads
from shapely.geometry import Point, LineString, Polygon, box
from shapely.ops import unary_union

from coupon import require, sha
from port_solve import inventory


def rows(expr, token):
    return [x[1:] for x in expr if isinstance(x, list) and str(x[0])==token]


def item(expr, token, default=None):
    found = rows(expr, token)
    if not found and default is not None:
        return default
    require(len(found)==1, ("missing or repeated node", token, len(found)))
    return found[0]


def single(expr, token, default=None):
    value, = item(expr, token, default)
    return value


def mm(value):
    return round(value,6)


def wire(n):
    return n.removeprefix("/")


def stroke(x1,y1,x2,y2,w):
    return (mm(x1),mm(y1),mm(x2),mm(y2),mm(w)) if (x1,y1)<=(x2,y2) else (mm(x2),mm(y2),mm(x1),mm(y1),mm(w))


def native(file, parts, pins):
    tree = loads(file.read_text("utf-8-sig"))
    setup = item(tree,"setup")
    ox, oy = item(setup,"aux_axis_origin")
    require(abs(single(setup,"pad_to_mask_clearance")-.04)<1e-6, "mask relief")
    def pos(p):
        x,y,*rot = p
        require(not rot or rot==[0], "unsupported rotation")
        return mm(x-ox),mm(oy-y)
    edge = item(tree,"gr_rect")
    width = pos(item(edge,"end"))[0]
    height = pos(item(edge,"start"))[1]
    require(pos(item(edge,"start"))==(0,height) and pos(item(edge,"end"))==(width,0)
            and single(edge,"layer")=="Edge.Cuts" and width>0 and height>0, "board edge datum")
    pads, paths, zones, poses = [], [], [], {}
    physical = {}
    for fp in rows(tree,"footprint"):
        fields = {r[0]:r[1] for r in rows(fp,"property")}
        ref = fields["Reference"]
        dx,dy = pos(item(fp,"at"))
        require(single(fp,"layer")=="F.Cu", "unexpected footprint side")
        if not re.fullmatch("H[1-9][0-9]*",ref):
            require(ref in parts and ref not in poses, "reference "+ref)
            c = parts[ref]
            require(c["value"]==fields["Value"] and c["footprint"]==fp[0].split(":")[-1]
                    and c["order"]==fields["MPN"], ("order mismatch",ref))
            poses[ref]=(dx,dy)
        for p in rows(fp,"pad"):
            pin,kind,form = map(str,p[:3])
            require(kind in ("smd","np_thru_hole","thru_hole") and
                    form in ("rect","circle","roundrect","oval"), "unsupported copper geometry")
            u,v,*r = item(p,"at")
            require(not r or r==[0], "turned pad")
            x,y = mm(dx+u),mm(dy-v)
            w,h = item(p,"size")
            net = wire(single(p,"net",[""]))
            slot = item(p,"drill",[])
            if kind=="smd":
                require(not slot and set(item(p,"layers"))=={"F.Cu","F.Mask","F.Paste"}, "smd")
                hole = None
            else:
                require("*.Cu" in item(p,"layers"), "through layers")
                a,b = (slot[1],slot[2]) if len(slot)==3 and str(slot[0])=="oval" else (slot[0],slot[0])
                hu,hv = (a-min(a,b))/2,(b-min(a,b))/2
                hole = stroke(x-hu,y-hv,x+hu,y+hv,min(a,b))
            key = ref+"."+pin
            if pin:
                require(net and physical.setdefault(key,net)==net, "electrical pin "+key)
            else:
                require(not net,"unexpected mechanical net")
            pads.append(dict(ref=ref,pin=pin,kind=kind,shape=form,net=net,x=x,y=y,w=w,h=h,hole=hole,
                             ratio=single(p,"roundrect_rratio",[0])))
    require(set(poses)==set(parts) and physical==pins, "schematic and PCB endpoint mismatch")
    for v in rows(tree,"via"):
        x,y = pos(item(v,"at"))
        size = single(v,"size")
        require(set(item(v,"layers"))=={"F.Cu","B.Cu"}, "blind via")
        pads.append(dict(ref="VIA",pin="",kind="via",shape="circle",net=wire(single(v,"net")),
                         x=x,y=y,w=size,h=size,hole=stroke(x,y,x,y,single(v,"drill")),ratio=0))
    for s in rows(tree,"segment"):
        paths.append((single(s,"layer"),wire(single(s,"net")),
                      stroke(*pos(item(s,"start")),*pos(item(s,"end")),single(s,"width"))))
    guards=[]
    for z in rows(tree,"zone"):
        if rows(z,"keepout"):
            keep=item(z,"keepout")
            layers = item(z,"layers",[]) or item(z,"layer")
            require(set(layers) in ({"F.Cu","B.Cu"},{"*.Cu"},{"B.Cu"}) and
                    all(str(single(keep,k))=="not_allowed" for k in ("tracks","vias","copperpour")),
                    "keepout policy")
            poly=[pos(x) for x in rows(item(item(z,"polygon"),"pts"),"xy")]
            guards.append((["F","B"] if len(layers)>1 or layers==["*.Cu"] else ["B"],poly))
            continue
        require(rows(z,"filled_polygon"), "unfilled plane")
        zones.append((single(z,"layer"),wire(single(z,"net"))))
    require(not rows(tree,"arc") and paths and all(p[0] in {"F.Cu","B.Cu"} for p in paths), "routing format")
    return dict(width=width,height=height,poses=poses,pads=pads,tracks=paths,zones=zones,guards=guards)


def profile(points):
    x,y,u,v,d = points
    return (Point(x,y) if (x,y)==(u,v) else LineString([(x,y),(u,v)])).buffer(d/2,quad_segs=96)


def geometry(obj):
    pieces = []
    for p in obj.to_primitives(MM):
        tag = type(p).__name__
        require(p.polarity_dark, "unexpected clear polarity")
        if tag=="Line":
            part = profile((p.x1,p.y1,p.x2,p.y2,p.width))
        elif tag=="Circle":
            part = Point(p.x,p.y).buffer(p.r,quad_segs=96)
        elif tag=="Rectangle":
            turns = round(p.rotation*2/pi)
            require(abs(p.rotation-turns*pi/2)<1e-8, "unsupported rectangular angle")
            w,h = (p.w,p.h) if turns%2==0 else (p.h,p.w)
            part = box(p.x-w/2,p.y-h/2,p.x+w/2,p.y+h/2)
        elif tag=="ArcPoly":
            require(not any(p.arc_centers), "curved region")
            part = Polygon(p.outline).buffer(0)
        else:
            raise ValueError("unexpected primitive "+tag)
        require(part.is_valid and part.area>0, ("empty artwork",tag))
        pieces.append(part)
    return unary_union(pieces)


def pad_shape(p):
    x,y,w,h = [p[k] for k in ("x","y","w","h")]
    if p["shape"] in ("circle","oval"):
        r=min(w,h)/2
        return profile(stroke(x-w/2+r,y-h/2+r,x+w/2-r,y+h/2-r,2*r))
    r = min(w,h)*p["ratio"]
    sq = box(x-w/2+r,y-h/2+r,x+w/2-r,y+h/2-r)
    return sq.buffer(r,quad_segs=96) if r else sq


def holes(path):
    raw = path.read_text(encoding="ascii").splitlines()
    require(all(q in raw for q in ["M48","G90","METRIC","M30","%"]), "absolute metric drill header")
    tools = {k:float(d) for k,d in re.findall(r"(?m)^(T\d+)C([\d.]+)$","\n".join(raw))}
    cuts, active = [], None
    for command in raw[raw.index("%")+1:]:
        if command in ("G90","G05","M30"):
            continue
        if command in tools:
            active = tools[command]
        else:
            m = re.fullmatch(r"X([-\d.]+)Y([-\d.]+)(?:G85X([-\d.]+)Y([-\d.]+))?",command)
            require(active and m, ("drill syntax",command))
            x,y=float(m[1]),float(m[2])
            u,v=(float(m[3]),float(m[4])) if m[3] else (x,y)
            cuts.append(stroke(x,y,u,v,active))
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        actual = ExcellonFile.open(path).objects
    require(all("G90 header statement found after end of header" in str(w.message) for w in notices),
            "unexpected drill warning")
    def dims(bb):
        return tuple(round(v,5) for v in bb)
    expected = Counter(dims(profile(cut).bounds) for cut in cuts)
    parsed = Counter(dims([v for pair in o.bounding_box(MM) for v in pair]) for o in actual)
    require(parsed==expected, "Excellon reader disagreement")
    return cuts


def ipc356(path, pads):
    data = path.read_text(encoding="ascii").splitlines()
    require(data[-1].strip()=="999" and any(l.strip()=="P  UNITS CUST 0" for l in data), "IPC units")
    names = {m[1]:m[2] for l in data if (m:=re.fullmatch(r"P  NNAME(\S+) +(\S+)",l.strip()))}
    todo = list(pads)
    for row in data:
        if row.startswith(("P  ","999")):
            continue
        require(row[:3] in ("317","327","367") and len(row)==80, "IPC record type")
        net = row[3:17].strip()
        net = wire(names.get(net,net)) if net!="N/C" else ""
        ref,pin = row[20:26].strip(), row[27:31].strip()
        x,y = int(row[42:49])*.00254,int(row[50:57])*.00254
        matches = [p for p in todo if p["ref"]==ref and p["pin"]==pin and p["net"]==net
                   and max(abs(p["x"]-x),abs(p["y"]-y))<=.00128]
        require(len(matches)==1, ("IPC mismatch",ref,pin,net,x,y))
        p = matches[0]
        require(row[:3]=={"via":"317","np_thru_hole":"367","thru_hole":"317","smd":"327"}[p["kind"]],
                "IPC pad technology")
        if p["hole"]:
            require(abs(int(row[33:37])*.00254-p["hole"][4])<.00128, "drill diameter")
        todo.remove(p)
    require(not todo, "missing IPC test points")
    return len(pads)


def metadata(path, parts, cad):
    with (path/"parts.csv").open(encoding="utf-8-sig") as stream:
        entries = list(csv.DictReader(stream))
    require(Counter(r["Ref"] for r in entries)==Counter(parts.keys()), "placement names")
    for row in entries:
        ref = row["Ref"]
        require((mm(float(row["PosX"])),mm(float(row["PosY"])))==cad["poses"][ref] and
                float(row["Rot"])==0 and row["Side"]=="top" and row["Package"]==parts[ref]["footprint"]
                and row["Val"]==parts[ref]["value"], "centroid "+ref)
    with (path/"materials.csv").open(encoding="utf-8-sig") as stream:
        bom = list(csv.DictReader(stream))
    require(Counter((r["Refs"],r["Value"],r["Footprint"].split(":")[-1],r["Qty"],r["DNP"]) for r in bom)
            ==Counter((ref,c["value"],c["footprint"],"1","") for ref,c in parts.items()),"BOM parity")
    ipc = ET.parse(path/"stack.ipc2581")
    stack, = ipc.findall(".//{*}Stackup")
    require(stack.get("stackupStatus")=="PROPOSED" and float(stack.get("overallThickness"))==1.6,
            "stack proposal")
    comp = ipc.findall(".//{*}Component")
    require(Counter(c.get("refDes") for c in comp)==Counter(set(parts)|{q["ref"] for q in cad["pads"]
            if q["ref"].startswith("H")}), "IPC placement")
    nets = {wire(n.get("net")) for n in ipc.findall(".//{*}Set") if n.get("net")}
    target = {p["net"] for p in cad["pads"] if p["net"]}
    require(nets==target, ("IPC stack nets",nets^target))
    return dict(thickness_mm=float(stack.get("overallThickness")),state=stack.get("stackupStatus"),
                nets=len(nets),parts=len(parts),with_mounting_holes=len(comp))


def check_geometry(cad, root, name):
    def layer(tag,ext=".gbr"):
        return root/(name+"-"+tag+ext)
    def artwork(tag):
        source=layer(tag)
        return GerberFile.open(source).objects
    w,h = cad["width"], cad["height"]
    board=box(0,0,w,h)
    lines = artwork("Edge_Cuts")
    require(len(lines)==4 and all(type(q).__name__=="Line" for q in lines), "rectangular edge")
    perimeter=unary_union([LineString(((q.x1,q.y1),(q.x2,q.y2))) for q in lines])
    require(board.boundary.equals(perimeter), "board edge position")
    job=json.loads(layer("job",".gbrjob").read_bytes())
    sizes = job["GeneralSpecs"]
    require(sizes["BoardThickness"]==1.6 and sizes["LayerNumber"]==2, "Gerber stack")
    require(max(abs(sizes["Size"][axis]-extent-.05) for axis,extent in [("X",w),("Y",h)])<1e-5,
            "edge stroke included in job dimensions")
    pads = cad["pads"]
    plated = holes(layer("PTH",".drl"))
    bare = holes(layer("NPTH",".drl"))
    require(Counter(bare)==Counter(p["hole"] for p in pads if p["kind"]=="np_thru_hole")
            and Counter(plated)==Counter(p["hole"] for p in pads if p["kind"] in {"thru_hole","via"}),
            "slot and drill mismatch")
    cutouts = {q:profile(q) for q in plated+bare}
    require(len(cutouts)==len(plated+bare) and all(board.contains(g) for g in cutouts.values()),"hole outside outline")
    hole_edge = min(g.distance(perimeter) for g in cutouts.values())
    between = min(g.distance(t) for g,t in combinations(cutouts.values(),2))
    require(between>=.35-1e-5 and hole_edge>=.3-1e-5,"hole separation")
    through = [p for p in pads if p["kind"] in {"thru_hole","via"}]
    annul = []
    for p in through:
        outline = pad_shape(p)
        center = cutouts[p["hole"]]
        require(outline.contains(center),"annular breakout")
        annul.append(outline.boundary.distance(center))
    require(min(annul)>=.15-1e-5,"annular ring")
    full = unary_union(list(cutouts.values()))
    nets = defaultdict(list)
    traces = []
    flashes = {}
    masks = {}
    plane = []
    for face in ("F","B"):
        cu = face+".Cu"
        land = [p for p in pads if p["kind"] in (("thru_hole","via","smd") if face=="F" else ("thru_hole","via"))]
        todo = list(land)
        region = re.findall(r"%TO\.N,([^*]+)\*%\s*G36\*",layer(face+"_Cu").read_text(encoding="utf-8"))
        for obj in artwork(face+"_Cu"):
            kind=type(obj).__name__
            shape=geometry(obj)
            if kind=="Region":
                require(region,"region missing explicit net")
                net=wire(region.pop(0))
                plane.append((cu,net))
            else:
                net_ids=obj.attrs[".N"]
                net=wire(net_ids[0]) if net_ids else ""
                if kind=="Flash":
                    ref,pin=obj.attrs.get(".P",("VIA",""))
                    found=[p for p in todo if p["ref"]==ref and p["pin"]==pin and p["net"]==net
                           and p["x"]==mm(obj.x) and p["y"]==mm(obj.y)]
                    require(len(found)==1, ("Gerber pad",ref,pin,net,obj.x,obj.y))
                    p=found[0]
                    todo.remove(p)
                    require(shape.symmetric_difference(pad_shape(p)).area<5e-5,("pad shape",face,p))
                    key=(face,ref,pin,p["x"],p["y"])
                    require(key not in flashes,"duplicate touch")
                    flashes[key]=shape
                    if not net:
                        net = f'{ref}:M@{p["x"]},{p["y"]}'
                elif kind=="Line":
                    q, = obj.to_primitives(MM)
                    traces.append((cu,net,stroke(q.x1,q.y1,q.x2,q.y2,q.width)))
                else:
                    raise ValueError("unhandled route "+kind)
            require(net and board.covers(shape), ("copper outside outline",face,net))
            nets[face,net].append(shape)
        require(not todo and not region,"missing Gerber land")
        for coating in ("Mask","Paste"):
            expected = [p for p in pads if (p["kind"]=="smd" and face=="F") or
                        (coating=="Mask" and p["kind"] in ("np_thru_hole","thru_hole"))]
            used={}
            for obj in artwork(face+"_"+coating):
                ref,=obj.attrs[".C"]
                matched=[p for p in expected if p["ref"]==ref and p["x"]==mm(obj.x) and p["y"]==mm(obj.y)]
                require(matched, ("missing coating",coating,ref,obj.x,obj.y))
                p=matched.pop()
                expected.remove(p)
                geom=geometry(obj)
                target=pad_shape(p)
                if coating=="Mask":
                    target=target.buffer(.04,quad_segs=96)
                require(geom.symmetric_difference(target).area<.00008,("artwork relief",coating,ref,p["pin"]))
                key=(ref,p["x"],p["y"])
                require(key not in used or geom.equals(used[key]), "conflicting stencil geometry")
                used[key]=geom
            require(not expected, ("missing openings",coating,face))
            opening = min((a.distance(b) for a,b in combinations(used.values(),2)), default=None)
            if opening is not None:
                require(opening>=.075-1e-5,("mask dam",coating,face,opening))
            masks[face+"_"+coating] = dict(locations=len(used),spacing=opening)
    require(Counter(traces)==Counter(cad["tracks"]) and Counter(plane)==Counter(cad["zones"]),"track parity")
    groups={k:unary_union(v) for k,v in nets.items()}
    for sides,guard in cad["guards"]:
        guarded = Polygon(guard).buffer(-.0001)
        require(guarded.is_valid and guarded.area>0 and all(not guarded.intersects(shape) for (side,_),shape in groups.items() if side in sides),
                "guard contains copper")
    gaps=[(a.distance(b),f,n,m) for ((f,n),a),((s,m),b) in combinations(groups.items(),2) if f==s]
    gap=min(gaps)
    edge=min(q.distance(perimeter) for q in groups.values())
    drill_gaps=[(cutouts[p["hole"]].distance(g),f,n,p["ref"],p["x"],p["y"])
                for p in pads if p["hole"] for (f,n),g in groups.items() if p["net"]!=n]
    pegs = {(p["ref"],p["x"],p["y"]) for p in pads if p["ref"]=="J1" and p["kind"]=="np_thru_hole"}
    peg_gap=min((q for q in drill_gaps if q[3:] in pegs), default=None)
    min_hole=min(drill_gaps)
    narrow=min(t[2][-1] for t in traces)
    require(gap[0]>=.15-1e-5 and edge>=.3-1e-5 and narrow>=.15-1e-5,("spacing",gap,edge,narrow))
    require(min_hole[0]>=.25-1e-5, ("hole to foreign net",min_hole))
    topology = {}
    for key in set(n for f,n in groups):
        bridges=[p for p in through if p["net"]==key]
        tiles=[]
        for face in ("F","B"):
            if (face,key) not in groups:
                continue
            shape=groups[face,key].difference(full)
            for island in getattr(shape,"geoms",[shape]):
                require(island.geom_type=="Polygon" and island.is_valid and island.area>0,"copper fragment")
                ends={i for i,p in enumerate(bridges) if island.distance(cutouts[p["hole"]])<1e-6}
                tiles.append((face,ends))
        require(tiles,"no copper")
        for i in range(len(bridges)):
            require(Counter(face for face,ends in tiles if i in ends)=={"F":1,"B":1}, "via barrel")
        visited={0}
        while True:
            extra={i for i,(_,touch) in enumerate(tiles) if i not in visited
                   and any(touch&tiles[k][1] for k in visited)}
            if not extra:
                break
            visited.update(extra)
        require(len(visited)==len(tiles),("open gerber",key,len(tiles),len(visited)))
        topology[key]=dict(top=sum(face=="F" for face,_ in tiles),bottom=sum(face=="B" for face,_ in tiles),
                           plated=len(bridges))
    lengths=defaultdict(float)
    for _,net,(x,y,u,v,d) in traces:
        lengths[net]+=hypot(x-u,y-v)
    cut_area=sum(pi*(d*.5)**2+d*hypot(x-u,y-v) for x,y,u,v,d in cutouts)
    return dict(total_pads=len(pads),through_holes=len(plated),npth=len(bare),
                slots=sum(c[:2]!=c[2:4] for c in plated),via_count=sum(p["kind"]=="via" for p in pads),
                area_mm2=w*h-cut_area,min_foreign_hole_mm=min_hole,hole_edge_mm=hole_edge,
                locating_hole_mm=peg_gap,hole_hole_mm=between,annular_ring_mm=min(annul),copper_edge_mm=edge,
                clearance_mm=gap,width_mm=narrow,segments=len(traces),wire_mm=dict(sorted(lengths.items())),
                connections=dict(sorted(topology.items())),apertures=masks,
                file_hashes={p.name:sha(p) for p in sorted(root.iterdir()) if p.is_file()}),flashes


def measure(folder, name):
    output = folder/"output"
    parts,pins=inventory(folder/"wiring.xml")
    model=native(folder/(name+".kicad_pcb"),parts,pins)
    count=ipc356(output/(name+".d356"),model["pads"])
    ipc=metadata(output,parts,model)
    results,lands=check_geometry(model,output/"gbr",name)
    results.update(ipc356=count,ipc2581=ipc)
    return results,model,lands
