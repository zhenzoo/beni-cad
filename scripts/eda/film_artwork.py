from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json

from gerbonara import GerberFile
from gerbonara.utils import MM

from coupon import ROOT,require
from copper import native as lands, stroke
from port_solve import inventory
from x5_artwork import native
from x5_layout import create, FEED_MM

BASE=ROOT/"deliveries/prototype"
X5=BASE/"compute/platform"


def export(dest):
    sources={}
    def read(p):
        sources[p.relative_to(ROOT).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
        return p
    boards={}
    reality=json.loads(read(BASE/"handoff/review.json").read_bytes())
    for name,review in reality["boards"].items():
        d=(X5 if name=="X5Bench" else BASE/"interfaces")/name
        parts,pins=inventory(read(d/"wiring.xml"))
        read(d/(name+".kicad_sch"))
        pcb=read(d/(name+".kicad_pcb"))
        out=d/"output"
        if name=="X5Bench":
            profile=json.loads(read(X5/"device/module.json").read_bytes())
            for file in ("stack.ipc2581","parts.csv","materials.csv","X5Bench.d356"):
                read(out/file)
            size=create(profile)
            _,pads,tracks=native(d,size,out,parts,pins)
            prev=create(profile,widen=False)
            height=review["size_mm"][1]
            def rows(b):
                return [(f,n,stroke(a[0],height-a[1],t[0],height-t[1],w)) for n,a,t,w,f in b.legs]
            require(Counter(tracks)==Counter(rows(size)),"KiCad feed geometry")
            names={"P"+str(md) for md in FEED_MM}
            before=[line for line in rows(prev) if line[1] in names]
            require(Counter(t for t in tracks if t[1] not in names)==Counter(t for t in rows(prev) if t[1] not in names),"unrelated trace change")
            require(all(FEED_MM[k] in {v[-1] for _,n,v in tracks if n=="P"+str(k)} for k in FEED_MM),"taper")
        else:
            q=lands(pcb,parts,pins)
            require(json.loads(json.dumps(q))==json.loads(read(d/"layout.json").read_bytes()),name)
            pads,tracks,before=q["pads"],q["tracks"],[]
        ink=[]
        for obj in GerberFile.open(read(out/"gbr"/(name+"-F_Silkscreen.gbr"))).objects:
            for p in obj.to_primitives(MM):
                require(type(p).__name__=="Line" and p.polarity_dark,"silkscreen line")
                ink.append([round(v,6) for v in (p.x1,p.y1,p.x2,p.y2,p.width)])
        require(ink and tracks and pads,name)
        boards[name]=dict(pads=pads,tracks=tracks,before=before,ink=ink,
                          size=review["size_mm"],top=review["step"]["measured_mm"])
        print(name,len(ink),len(pads),len(tracks))
    with dest.open("x",encoding="utf8",newline="\n") as stream:
        stream.write(json.dumps(dict(sources=sources,boards=boards),allow_nan=False,separators=(",",":"),sort_keys=True)+"\n")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("output",type=Path)
    export(ap.parse_args().output)
