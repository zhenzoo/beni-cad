from datetime import datetime
from pathlib import Path
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

from archive_leg import ROOT, ORIGINAL, DATA, sha

SAVE=DATA/"series/design-clock.json"
BOOKS=("PLAN-005-beni-modular-cad-physics-loop-and-ref-videos.md","PLAN-006-beni-film-continuity.md",
       "RESEARCH-010-beni-engineering-loops.md")
MARKS=(
    ("begin","12 10:34",2,"10:34 | Astra"),
    ("block","12 11:21",2,"11:21 |"),
    ("source","12 11:37",2,"11:37 |"),
    ("drive","12 12:28",0,"drive01"),
    ("limit","12 13:08",0,"3.95 mm"),
    ("probe","12 13:10",0,"1963"),
    ("pivot","12 13:49",0,"8%"),
    ("shell","12 14:22",0,"leg04"),
    ("trim","12 14:27",0,"leg05"),
    ("fit","12 14:36",0,"40.46 mm"),
    ("copper","12 15:42",0,"L1"),
    ("board","12 15:51",0,"437"),
    ("lens","13 02:13",0,"lens05"),
    ("mic","13 02:44",0,"520"),
    ("pose","13 03:51",0,"4545"),
    ("off","13 15:02",0,"末次运行至 15:02"),
    ("back","13 15:30",0,"348 帧"),
    ("case","13 18:53",0,"337 帧"),
    ("paint","13 19:40",0,"18 帧透视"),
    ("floor","14 03:57",1,"482"),
    ("seam","14 05:09",1,"21.24"),
    ("finish","14 05:48",1,"3,108 帧"),
    ("audit","14 06:02",1,"11,566"),
    ("caption","14 20:11",1,"十支原片")
)


def stamps():
    docs=[(ROOT/"docs"/q).read_text("utf-8").splitlines() for q in BOOKS]
    out={}
    for key,when,n,anchor in MARKS:
        stamp=f"2026-12-{when}"
        prefix="" if n==2 else "- "+(stamp if key!="off" else "2026-12-13 15:30")+"｜"
        rows=[l for l in docs[n] if l.startswith(prefix) and anchor in l]
        if len(rows)!=1:
            raise ValueError((key,rows))
        out[key]=[stamp,BOOKS[n],anchor,hashlib.sha256(rows[0].encode()).hexdigest()]
    return out


def state(file):
    with zipfile.ZipFile(file) as z:
        raw=z.read("Document.xml")
        stamp=datetime(*z.getinfo("Document.xml").date_time)
        document=ET.fromstring(raw)
        shapes=[p.attrib["file"] for p in document.findall(".//Part[@file]") if p.attrib["file"].endswith(".brp")]
        mesh=[p.attrib["file"] for p in document.findall(".//Mesh[@file]") if p.attrib["file"].endswith(".bms")]
        nodes=shapes+mesh
        if not nodes or sorted(nodes)!=sorted(k for k in z.namelist() if k.endswith((".brp",".bms"))):
            raise ValueError(("shape links",file))
        parts=[]
        for k in nodes:
            data=z.read(k)
            if not data or k.endswith(".brp") and b"CASCADE Topology" not in data[:160]:
                raise ValueError(("not BREP",k))
            parts.append(hashlib.sha256(data).digest())
    group,version,side=re.fullmatch("([a-z_]+)([0-9]{2})([LR]?)",file.parent.name).groups()
    return dict(run=file.parent.name,family=group+side,revision=int(version),saved=stamp.isoformat(" "),
                source=sha(file),breps=len(shapes),meshes=len(mesh),shape=hashlib.sha256(b"".join(sorted(parts))).hexdigest())


def inventory():
    events=stamps()
    versions=[state(f) for f in sorted(ORIGINAL.glob("*/assembly.FCStd")) if f.parent.name!="pack_orig"]
    versions.sort(key=lambda r:(r["saved"],r["run"]))
    return dict(events=events,versions=versions)


if __name__=="__main__":
    dest=Path(sys.argv[1]) if len(sys.argv)>1 else SAVE
    dataset=inventory()
    if dest.exists():
        if json.loads(dest.read_text("utf-8"))!=dataset:
            raise ValueError("different archive")
    else:
        dest.write_text(json.dumps(dataset,indent=1,ensure_ascii=False)+"\n","utf-8")
    print(len(dataset["versions"]),dataset["versions"][0],dataset["versions"][-1])
