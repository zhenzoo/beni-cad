import argparse
import json
import math
from pathlib import Path

from pilot_common import App, Part, V, ROOT, digest
import TechDraw as TD


MAIN = ROOT / "deliveries/prototype/mechanics"
SOURCES = {"BX": ("assembly/ServiceBezel", "OpenBezel"),
           "BT": ("assembly/TapBlank", "ClampPilot"), "PC": ("Service/Service", "ServiceBoard")}
BASIS = {
    "F": ((0,-1,0), (0,0,1), (-1,0,0)),
    "T": ((0,-1,0), (1,0,0), (0,0,1)),
    "L": ((-1,0,0), (0,0,1), (0,1,0)),
    "R": ((0,1,0), (0,0,1), (1,0,0)),
}


def clean(x):
    return round(float(x), 6) or 0.


def pos(*q):
    return [clean(x) for x in q]


def project_plane(obj, key):
    b = obj.BoundBox
    shifts = {"F": (b.YMax, -b.ZMin, b.XMin), "T": (b.YMax, -b.XMin, -b.ZMin),
              "L": (b.XMax, -b.ZMin, -b.YMax), "R": (-b.YMin, -b.ZMin, -b.XMax)}
    rows = [(*axis, delta) for axis, delta in zip(BASIS[key], shifts[key])]
    m = App.Matrix(*[float(n) for row in rows + [(0,0,0,1)] for n in row])
    return obj.transformed(m)


def curve_list(edge):
    if edge.Length < 1.e-6:
        return []
    def at(t):
        v = edge.valueAt(t)
        return pos(v.x, v.y)
    lo, hi = edge.ParameterRange
    a, b = at(lo), at(hi)
    c = edge.Curve
    p, q = edge.valueAt(lo), edge.valueAt(hi)
    if isinstance(c, (Part.Line, Part.LineSegment)) or (
            isinstance(c, Part.BSplineCurve) and abs(edge.Length - (p - q).Length) < 1.e-9 and
            max(n.distanceToLine(p, q - p) for n in edge.discretize(Number=19)) < 1.e-6):
        return [["L", *min(a,b), *max(a,b)]]
    if isinstance(c, Part.Circle):
        center = pos(c.Center.x, c.Center.y)
        if abs(c.Axis.z) < .999999:
            raise ValueError(("tilted projected circle", c.Axis))
        if abs(edge.Length - 2 * math.pi * c.Radius) < 1.e-6:
            return [["C", *center, clean(c.Radius)]]
        if c.Axis.z < 0:
            a,b = b,a
        angle = lambda v: clean(math.degrees(math.atan2(v[1]-center[1], v[0]-center[0])) % 360) % 360
        x,y = angle(a),angle(b)
        if abs(math.radians((y-x)%360)*c.Radius - edge.Length) > 1.e-5:
            raise ValueError("arc did not round trip")
        return [["A", *center, clean(c.Radius), x,y]]
    raise ValueError(("unhandled curve", c.TypeId))


def project(obj, name):
    view = project_plane(obj, name)
    parts = TD.projectEx(view,V(0,0,1))
    def collect(indices):
        curves = [v for i in indices for edge in parts[i].Edges for v in curve_list(edge)]
        return set(tuple(v) for v in curves)
    solid = collect((0,3))
    hidden = collect((5,8)) - solid
    bb = view.BoundBox
    if max(abs(bb.XMin), abs(bb.YMin)) > .0001 or not solid:
        raise ValueError("bad basis")
    return dict(visible=sorted(solid), hidden=sorted(hidden), size=pos(bb.XLength,bb.YLength))


def section(obj, z):
    b = obj.BoundBox
    plane = Part.makePlane(b.XLength+2,b.YLength+2,V(b.XMin-1,b.YMin-1,z))
    wires = [Part.Wire(w) for w in Part.sortEdges(obj.section(plane).Edges)]
    if not wires or not all(w.isClosed() and w.isValid() for w in wires):
        raise ValueError("open section")
    outlines = []
    for w in wires:
        if not all(isinstance(e.Curve, (Part.Line,Part.LineSegment)) for e in w.Edges):
            raise ValueError("nonlinear section")
        points = [pos(b.YMax-v.Point.y,v.Point.x-b.XMin) for v in w.OrderedVertexes]
        area = sum(x*u-y*t for (x,y),(t,u) in zip(points,points[1:]+points[:1]))/2.
        if abs(abs(area)-Part.Face(w).Area) > .0001:
            raise ValueError("bad section area")
        outlines.append(points)
    return dict(z=clean(z-b.ZMin), paths=outlines)


def feature_table(obj):
    b = obj.BoundBox
    cylindrical,cones,planes = [],[],[]
    for face in obj.Faces:
        surf = face.Surface
        bb = face.BoundBox
        if isinstance(surf, Part.Plane) and bb.XLength < 1.e-5:
            planes.append(clean(bb.XMin-b.XMin))
        if not isinstance(surf, (Part.Cylinder,Part.Cone)):
            continue
        if abs(surf.Axis.x) < .99999:
            raise ValueError("non-axial feature")
        xy = pos(b.YMax-surf.Center.y, surf.Center.z-b.ZMin)
        limits = pos(bb.XMin-b.XMin,bb.XMax-b.XMin)
        if isinstance(surf,Part.Cone):
            cones.append([*xy, clean(2*abs(math.degrees(surf.SemiAngle))), *limits])
        else:
            sweep = math.degrees(face.ParameterRange[1]-face.ParameterRange[0])
            cylindrical.append([*xy, clean(surf.Radius), clean(sweep), *limits])
    return dict(planes=sorted(set(planes)), rounds=sorted(cylindrical), cones=sorted(cones))


def opened(folder, file, keys):
    source = folder/(file+".FCStd")
    doc = App.openDocument(str(source))
    try:
        doc.recompute()
        answer = {}
        for key in keys:
            f = doc.getObject(key)
            if not f or "Invalid" in f.State or not f.Shape.isValid() or f.Shape.Volume <= 0:
                raise ValueError((file,key))
            answer[key] = f.Shape.copy()
        return answer
    finally:
        App.closeDocument(doc.Name)


def compare_exchange(folder, file, key, obj):
    step = folder/(file+".step")
    imported = Part.read(str(step))
    if not imported.isValid():
        raise ValueError("bad STEP")
    if len(obj.Solids) != 1:
        raise ValueError(("ambiguous native part",key))
    obj = obj.Solids[0]
    candidates = [s for s in imported.Solids if abs(s.Volume - obj.Volume) < .0001
                  and (s.CenterOfMass - obj.CenterOfMass).Length < .00001]
    if len(candidates) != 1:
        raise ValueError(("STEP identity",file,key,len(candidates)))
    match = candidates[0]
    difference = obj.cut(match).Volume + match.cut(obj).Volume
    if difference > .0001:
        raise ValueError(("STEP geometry",file,key,difference))
    return dict(step=file+".step", solids=len(imported.Solids),delta_mm3=clean(difference))


def dimensions(obj):
    box = obj.BoundBox
    return pos(box.YLength, box.ZLength, box.XLength)


def sheet(code,obj):
    b = obj.BoundBox
    views = {k:project(obj,k) for k in ("FTLR" if code=="AS" else "FTL")}
    w,h,d = dimensions(obj)
    for k,size in {"F":[w,h],"T":[w,d],"L":[d,h]}.items():
        if views[k]["size"] != size:
            raise ValueError("projection bounds")
    frame = dict(box=pos(b.XMin,b.YMax,b.ZMin), size=[w,h,d], volume_mm3=clean(obj.Volume), views=views)
    if code != "AS":
        frame["features"] = feature_table(obj)
        if code in ("BT","BX"):
            z = max(x[1] for x in frame["features"]["cones"])+b.ZMin
            frame["section"] = section(obj,z)
        loops = {(row[0],row[1],row[2]) for row in frame["features"]["rounds"] if row[3]==360}
        targets = {(x,y,r) for tag,x,y,r,*_ in views["F"]["visible"] if tag=="C"}
        if not loops or loops!=targets:
            raise ValueError(("open or missing full hole", code, loops-targets, targets-loops))
    return frame



def sight(shapes, box, name, u, v):
    if name=="R":
        ray=Part.makeLine(V(box.XMax+1,box.YMin+u,box.ZMin+v),V(box.XMin-1,box.YMin+u,box.ZMin+v))
        compare=lambda bound:-bound.XMax
    elif name=="T":
        ray=Part.makeLine(V(box.XMin+v,box.YMax-u,box.ZMax+1),V(box.XMin+v,box.YMax-u,box.ZMin-1))
        compare=lambda bound:-bound.ZMax
    else:
        raise ValueError(name)
    hits=[]
    for k,s in shapes.items():
        common=ray.common(s)
        if common.Edges:
            hits.append((clean(compare(common.BoundBox)),k))
    hits.sort()
    if not hits or len(hits)>1 and hits[0][0]==hits[1][0]:
        raise ValueError(("ambiguous leader",u,v,hits))
    return [key for _,key in hits]


def verify_leaders(shapes, box):
    targets=[("OpenBezel","T",9.,.7),("ServiceBoard","T",4.,7.35),("ServiceLiner","T",7.,7.70),
             ("ClampPilot","T",10.,7.85),("ServiceShell","T",15.9,1.63),
             ("SeatSample","T",17.4,6.2),("ServiceAnchors","R",9.9,7.6)]
    result={}
    for key,name,u,v in targets:
        hits=sight(shapes,box,name,u,v)
        if hits[0]!=key:
            raise ValueError(("masked leader",key,hits))
        result[key]=[name,u,v,hits]
    controls=[sight(shapes,box,"T",13.35,3.68)[0],sight(shapes,box,"T",20.7,7.2)[0]]
    if controls!=["SeatSample","ServiceBoard"]:
        raise ValueError(("leader test changed",controls))
    return result,controls


def exchange(shapes, out):
    from itertools import combinations
    from pilot_native import inject_gui_document
    data = {
        "OpenBezel": ("开窗压板","26998e"),
        "ClampPilot": ("背夹未攻牙试片","879cac"),
        "ServiceBoard": ("维护口裸板量规","21534d"),
        "ServiceLiner": ("绝缘膜","f2ac65"),
        "ServiceShell": ("接口金属壳","a8bac7"),
        "SeatSample": ("立式插座量规","37404c"),
        "ServiceAnchors": ("四个固定脚","cda56b"),
    }
    outputs = ("AS.FCStd","AS.step","PC.step")
    if any((out/k).exists() for k in outputs):
        raise FileExistsError("use a fresh projection folder")
    out.mkdir(exist_ok=True,parents=True)
    volumes = {}
    for (k,s),(j,t) in combinations(shapes.items(),2):
        delta = s.common(t).Volume if s.BoundBox.intersect(t.BoundBox) else 0.
        if delta > 1.e-6:
            raise ValueError(("interference",k,j,delta))
        volumes[k+"+"+j] = clean(delta)
    doc = App.newDocument("ServiceInspection")
    try:
        entries = []
        for k,v in shapes.items():
            obj=doc.addObject("Part::Feature",k)
            label,rgb = data[k]
            obj.Shape=v
            obj.Label=label
            obj.addProperty("App::PropertyString","Purpose","Beni")
            obj.Purpose="断电相对定位，未含电池仓与紧固件，禁止生产"
            entries.append(dict(id=k,display_default=True,cmf=dict(hex=rgb)))
        doc.recompute()
        doc.saveAs(str(out/"AS.FCStd"))
        Part.export(doc.Objects,str(out/"AS.step"))
        Part.export([doc.getObject("ServiceBoard")],str(out/"PC.step"))
    finally:
        App.closeDocument(doc.Name)
    direction = V(-1.,-.36,.28)
    direction.normalize()
    rot = App.Rotation(V(), V(0,0,1), direction, "ZYX")
    camera = dict(position=" ".join("%.9f" % t for t in direction*520. + V(-38,0,17.8)),
                  orientation=" ".join("%.9f" % t for t in [*rot.Axis,rot.Angle]),height=36.)
    meta=out/"assembly-cmf.json"
    meta.write_text(json.dumps(dict(cad_camera=camera,parts=entries)),encoding="utf8")
    inject_gui_document(str(out/"AS.FCStd"),str(meta))
    loaded=opened(out,"AS",shapes.keys())
    a=Part.read(str(out/"AS.step"))
    if not a.isValid() or len(a.Solids)!=sum(len(s.Solids) for s in shapes.values()):
        raise ValueError("assembly exchange")
    for k,v in loaded.items():
        original=shapes[k]
        if (abs(v.Volume-original.Volume)>1.e-6 or
            v.cut(original).Volume+original.cut(v).Volume>1.e-6):
            raise ValueError(("reopened component",k))
        for solid in original.Solids:
            targets=[s for s in a.Solids if abs(s.Volume-solid.Volume)<1.e-4 and
                     (s.CenterOfMass-solid.CenterOfMass).Length<1.e-5]
            if len(targets)!=1 or (targets[0].cut(solid).Volume+solid.cut(targets[0]).Volume)>1.e-4:
                raise ValueError(("misplaced component",k))
    compare_exchange(out,"PC","ServiceBoard",shapes["ServiceBoard"])
    return dict(files={n:digest(out/n) for n in outputs},pairs_mm3=volumes,solids=len(a.Solids))


def run(folder, out):
    files, shapes, sheets = {},{},{}
    def take(file, keys):
        for ext in ("FCStd","step"):
            name = file+"."+ext
            files[name] = digest(folder/name)
        return opened(folder,file,keys)

    for code,(name,key) in SOURCES.items():
        shape = take(name,[key])[key]
        shapes[key] = shape
        seq = sheet(code,shape)
        seq["source"] = dict(fcstd=name+".FCStd",key=key,**compare_exchange(folder,name,key,shape))
        sheets[code] = seq
    insertion = take("assembly/Insertion",["ServiceBoard","ServiceLiner","ServiceShell","SeatSample","ServiceAnchors"])
    overlap = shapes["ServiceBoard"].common(insertion.pop("ServiceBoard")).Volume
    if abs(overlap-shapes["ServiceBoard"].Volume)>.0001:
        raise ValueError("board does not register")
    shapes.update(insertion)
    parts = {}
    for n,sub in shapes.items():
        box = sub.BoundBox
        parts[n] = dict(box=pos(box.XMin,box.YMin,box.ZMin,box.XMax,box.YMax,box.ZMax),volume_mm3=clean(sub.Volume))
    subset = Part.makeCompound(list(shapes.values()))
    drawing = sheet("AS",subset)
    drawing["members"] = parts
    drawing["sight"],drawing["hidden_leaders"]=verify_leaders(shapes,subset.BoundBox)
    drawing["source"] = dict(fcstd="assembly/Insertion.FCStd", selected=list(shapes))
    sheets["AS"] = drawing
    return dict(inputs=files,version=".".join(App.Version()[:3]),projection="first-angle",
                axes=BASIS,sheets=sheets,exchange=exchange(shapes,out),release=False)


def main():
    args = argparse.ArgumentParser()
    args.add_argument("out",type=Path)
    args.add_argument("--source",type=Path,default=MAIN)
    a=args.parse_args()
    data=run(a.source,a.out.parent)
    print({k:(v["size"],{n:len(t["visible"]) for n,t in v["views"].items()}) for k,v in data["sheets"].items()})
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=1),encoding="utf8",newline="\n")


if __name__=="__main__":
    main()
