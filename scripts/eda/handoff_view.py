import argparse
import csv
from pathlib import Path
import json
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pymupdf

from coupon import ROOT, sha, require
import sys
sys.path.insert(0, str(ROOT / "scripts"))
from pilot_release import examine


BASE=ROOT/"deliveries/prototype"
DIR=ROOT/"docs/assets/beni-evidence"


def artifact(path,raw,generate):
    if generate:
        path.write_bytes(raw)
    require(path.is_file() and path.read_bytes()==raw,"stale visual "+path.name)


def view(out,source,write):
    draw=BASE/"mechanics/drawings"
    paper=json.loads((draw/"report.json").read_bytes())
    require(not any(paper[k] for k in ("inspected_hardware","release","full_standard_review")),"drawing release")
    for name,digest in paper["files"].items():
        require(sha(draw/name)==digest,"sheet file drift")
    for name,digest in paper["inputs"].items():
        require(sha(draw.parent/name)==digest,"drawing source drift")
    require(list(paper["sheets"])==["AS","BX","BT","PC"],"sheet index")
    out.mkdir(parents=True,exist_ok=True)
    with pymupdf.open(draw/"Beni-port-A3.pdf") as doc:
        for key,page in zip(paper["sheets"],doc,strict=True):
            src=page.get_svg_image(text_as_path=True)
            svg=ET.fromstring(src)
            require(all(v.tag.split("}")[-1] not in ("script","image","text") for v in svg.iter()),"vector only")
            require("<!DOCTYPE" not in src and not re.search(r'href="(?!#)',src),"external graphic")
            artifact(out/("sheet-"+key+".svg"),src.encode("utf8"),write)
    for row in csv.DictReader((draw/"features.csv").open(encoding="utf-8-sig")):
        key=next(k for k,q in paper["sheets"].items() if q["id"]==row["图号"])
        paper["sheets"][key].setdefault("points",[]).append([row[k] for k in ("孔位","X_mm","Y_mm","宽_mm","高_mm","深_mm","形状")])
    pack=json.loads((source/"review.json").read_bytes())
    require(not pack["release"] and not pack["tested_hardware"],"package release")
    for name,t in pack["boards"].items():
        path=source/t["archive"]
        require(t["release"] is False and sha(path)==t["sha256"],"archive drift "+name)
        folder=BASE/("compute/platform" if name=="X5Bench" else "interfaces")/name
        require(sha(folder/(name+".kicad_pcb"))==t["source_sha256"] and sha(folder/(name+".kicad_sch"))==t["schematic_sha256"],"board drift")
        require("no_back_copper" in t["controls"] and len(t["drills"])==t["step"]["drill_count"],"incomplete checks")
        with ZipFile(path) as z:
            require(len(z.namelist())==t["files"] and z.testzip() is None,"archive error")
            require(z.read(name+"/output/top.png")== (folder/"output/top.png").read_bytes(),"artwork mismatch")
    data=dict(paper=paper["sheets"],checks=paper["controls"],boards=pack["boards"],status=examine(source))
    script="window.BeniHandoff="+json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n"
    artifact(out/"handoff-data.js",script.encode("utf8"),write)
    print("Drawing and package files read back",len(data["paper"]),list(data["boards"]))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--out",type=Path,default=DIR)
    cli.add_argument("--source",type=Path,default=BASE/"handoff")
    args=cli.parse_args()
    view(args.out,args.source,args.write)
