from collections import Counter, defaultdict
from pathlib import Path
import argparse
import base64
import json
import hashlib
import struct
import zlib
import sys

import FreeCAD as App
import Part

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts/eda"))
from package_shapes import signature
from coupon import require

PROD=ROOT/"deliveries/prototype"
V=App.Vector


def read(p):
    return json.loads(p.read_bytes())


def capture(assembly,group,key,material,shape):
    require(shape.Volume>0 and shape.isValid(),(group,key))
    points,faces=shape.tessellate(.018)
    verts,tris=assembly[(group,key,material)]
    offset=len(verts)
    tris.extend(tuple(offset+i for i in f) for f in faces)
    verts.extend(tuple(v) for v in points)


def texture(ref,q):
    b=q.BoundBox
    if ref.startswith(("R","D","C")):
        if min(b.XLength,b.YLength)<.54:
            return "tin"
        return "ceramic" if ref.startswith("C") else "carbon"
    if ref.startswith("J"):
        if max(b.XLength,b.YLength)>6. and b.ZLength>2. and min(b.XLength,b.YLength)>4.:
            return "shell" if b.ZLength<3.7 and b.XLength<10. else "carbon"
        if b.ZLength>.62 and max(b.XLength,b.YLength)>3.:
            return "housing"
        return "contact"
    return "carbon"


def pack(assembly):
    rows=[]
    for (group,ref,material),(points,faces) in sorted(assembly.items()):
        n,m=len(points),len(faces)
        raw=b"".join(struct.pack("<fff",*v) for v in points)+b"".join(struct.pack("<III",*f) for f in faces)
        require(n and m and len(raw)==12*(n+m),ref)
        rows.append(dict(board=group,ref=ref,surface=material,n=n,m=m,data=base64.b64encode(zlib.compress(raw,9)).decode("ascii")))
    return rows


def generate(target):
    source={}
    def use(p):
        source[p.relative_to(ROOT).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
        return str(p)
    review=PROD/"handoff/review.json"
    use(review)
    report=read(review)
    require(not report["tested_hardware"] and not report["release"],"scope")
    assembly=defaultdict(lambda:([],[]))
    jf=ROOT/"docs/assets/engineering/jf27/data.js"
    use(jf)
    spec=json.loads(jf.read_text("utf8").partition("=")[2].rstrip(";\n"))["cases"]["reference"]
    slab=Part.makeBox(*spec["box"])
    for x,y,d in spec["holes"]:
        slab=slab.cut(Part.makeCylinder(d/2,4.,V(x,y,-1.)))
    capture(assembly,"JF27","Base","mask",slab)
    for name,board in report["boards"].items():
        path=(PROD/("compute/platform" if name=="X5Bench" else "interfaces"))/name
        out=path/"output"
        full=Part.read(use(out/(name+"-installed.step")))
        bare=Part.read(use(out/(name+".step")))
        remaining=Counter(signature(q) for q in full.Solids)
        require(full.isValid() and len(bare.Solids)==1 and len(full.Solids)==board["step"]["solids"],name)
        surface=bare.Solids[0]
        remaining[signature(surface)]-=1
        capture(assembly,name,"Base","mask",surface)
        for ref,item in board["packages"].items():
            part=Part.read(use(path/item["step"]))
            part.translate(V(*item["anchor"],board["step"]["mount_mm"]))
            for q in part.Solids:
                remaining[signature(q)]-=1
                capture(assembly,name,ref,texture(ref,q),q)
            if ref.startswith("J"):
                print(name,ref,len(part.Solids),[(t,round(s.Volume,2)) for t,s in
                    [(texture(ref,q),q) for q in sorted(part.Solids,key=lambda q:-q.Volume)[:5]]],flush=True)
        require(not any(remaining.values()),("STEP pose mismatch",name))
        print(name,len(full.Solids),len(board["packages"]),flush=True)
    mesh=pack(assembly)
    data=dict(sources=source,groups=mesh)
    with target.open("x",encoding="utf8",newline="\n") as f:
        f.write(json.dumps(data,separators=(",",":"))+"\n")
    print(len(mesh),sum(r["m"] for r in mesh),target.stat().st_size)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("target",type=Path)
    generate(ap.parse_args().target)
