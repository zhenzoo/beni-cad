from collections import Counter
import csv
from html import escape
import json
import math
import os
from pathlib import Path
import subprocess
from xml.etree import ElementTree as ET

from bench import invoke, export_sheet, pdf_readback
from beni_stack import table
from coupon import dump, require, sha
from port_solve import inventory
from prototype_build import CRASHES, fresh_copy, load, source_digest
from x5_artwork import inspect
from x5_carrier import MODEL,GEN,FAST,ESD,SENSE,MLCC
from x5_layout import create


RULES = {
    "lost": ({"pin_not_connected":1, "unconnected_wire_endpoint":1, "isolated_pin_label":1},
             {"net_conflict":1}, ["J1 Pin 68","RX18","Pad 68"]),
    "gap": ({},{"clearance":3, "diff_pair_gap_out_of_range":1}, ["/USB_DP","/USB_DN"]),
    "boot": ({},{"unconnected_items":1}, ["Pad 60","/BOOT","J2"]),
    "swap": ({},{"net_conflict":2}, ["Pad 3 [/USB_DN]", "Pad 5 [/USB_DP]"]),
    "ok": ({},{},[])
}


def inject(b,case):
    if case=="lost":
        label=next(x for x in b.wire if x.startswith('(label "RX18" '))
        b.wire.remove(label)
    if case=="gap":
        p=next(j for j,r in enumerate(b.legs) if r[0]=="USB_DP" and math.dist(r[1],r[2])>30)
        src=b.legs[p]
        b.legs[p]=src[:3]+(.38,)+src[4:]
    if case=="boot":
        b.legs.remove(next(r for r in b.legs if r[0]=="BOOT"))
    if case=="swap":
        q,r=tuple(next(j for j,v in enumerate(b.wire) if v.startswith('(label "'+n+'" ')) for n in ("USB_DN","USB_DP"))
        b.wire[q]=b.wire[q].replace("USB_DN","USB_DP")
        b.wire[r]=b.wire[r].replace("USB_DP","USB_DN")


def design_files(folder):
    paths = [folder/k for k in sorted(top_level_inputs(folder))]
    paths.extend(sorted((folder/"BeniPrototype.pretty").glob("*.kicad_mod")))
    paths.extend(sorted((folder/"models").glob("*.step")))
    return {p.relative_to(folder).as_posix():sha(p) for p in paths}


def guarded(cli, folder, label, args, output, codes=(0,), runner=invoke):
    snapshot = design_files(folder)
    require(folder.name==MODEL and not (folder/output).exists(), "new diagnostic only")
    output = Path(output)
    require(not output.is_absolute() and ".." not in output.parts, "review file location")
    for attempt in (1,2):
        fresh = folder/"checks"/label/str(attempt)/MODEL
        require(not fresh.exists(), "new command working copy")
        for key in snapshot:
            fresh_copy(folder/key, fresh/key)
        (fresh/output).parent.mkdir(exist_ok=True,parents=True)
        require(design_files(fresh)==snapshot, "changed input on retry")
        try:
            status, response = runner(cli,fresh,label,args,codes)
        except RuntimeError:
            crashed = load(fresh/(label+".log.json"))["status"]
            if attempt!=1 or (crashed & 0xffffffff) not in CRASHES:
                raise
            require(design_files(fresh)==snapshot==design_files(folder),"damaged source after crash")
            dump(folder/(label+".interrupted.json"),dict(task=label,status=crashed,inputs=snapshot))
            continue
        updated = design_files(fresh)
        require(design_files(folder)==snapshot and set(updated)==set(snapshot), "altered output project")
        changed = {k for k in snapshot if updated[k]!=snapshot[k]}
        require(changed <= ({MODEL+".kicad_pcb"} if label=="drc" and "--save-board" in args else set()),
                ("source changed during execution", changed))
        require((fresh/output).is_file() and (fresh/output).stat().st_size, "empty program output")
        for key in changed:
            require(folder.resolve().is_relative_to(folder.parent.resolve()) and not (folder/key).is_symlink()
                    and not (folder.parent/"manifest.json").exists(), "scratch project only")
            (folder/key).write_bytes((fresh/key).read_bytes())
            require(sha(folder/key)==updated[key], "ground fill not applied")
        fresh_copy(fresh/output,folder/output)
        fresh_copy(fresh/(label+".log.json"),folder/(label+".log.json"))
        return status, response, fresh


def interrupted(work):
    reports=[]
    for p in sorted(work.rglob("*.interrupted.json")):
        reports.append(dict(project=p.parent.relative_to(work).as_posix(),**load(p)))
    for p in sorted(work.rglob("sheet.log.json")):
        d=load(p)
        for row in d["attempts"]:
            if row["status"]!=0:
                reports.append(dict(project=p.parent.relative_to(work).as_posix(),task="sheet",
                                    status=row["status"],inputs=d["source"]))
    return reports


def diagnostics(items):
    key=lambda row:json.dumps(row,ensure_ascii=False,sort_keys=True)
    findings=[]
    for v in items:
        refs=sorted(v["items"],key=key)
        require(refs and all("uuid" in r and "pos" in r and "description" in r for r in refs),
                "diagnostic locations")
        findings.append(dict(kind=v["type"],message=v["description"],severity=v["severity"],items=refs))
    return sorted(findings,key=key)


def diagnose(folder, case="ok", save=True):
    cli=Path(os.environ["KICAD_CLI"])
    sch=MODEL+".kicad_sch"
    board=MODEL+".kicad_pcb"
    opts=["--save-board"] if save else []
    result={}
    for k,action,ext,rule in [
            ("erc",["sch","erc"],sch,RULES[case][0]),
            ("drc",["pcb","drc","--schematic-parity","--refill-zones",*opts,"--all-track-errors"],board,RULES[case][1])]:
        report=folder/(k+".json")
        require(not report.exists(),"existing diagnostic")
        expected=5 if rule else 0
        code,_,_=guarded(cli,folder,k,action+["--format","json","--exit-code-violations","-o",report.name,ext],
                          report.name,(expected,))
        row=load(report)
        require(row["source"]==ext and set(row["included_severities"])=={"warning","error"} and
                row["coordinate_units"]=="mm","diagnostic scope")
        if k=="erc":
            require(len(row["sheets"])==1, "wrong number of sheets")
            items=row["sheets"][0]["violations"]
        else:
            items=sum((row[a] for a in ("violations","unconnected_items","schematic_parity")),[])
        count=dict(Counter(i["type"] for i in items))
        require(count==rule,("unexpected diagnostic",case,k,count))
        result[k]=dict(code=code,detected=count,tool=row["kicad_version"],
                       ignored=[q["key"] for q in row["ignored_checks"]],
                       details=diagnostics(items))
    require(all(token in json.dumps(result) for token in RULES[case][2]), ("wrong object",case))
    return result


def faults(work, profile):
    v = {}
    src = create(profile)
    for tag in ("lost","gap","boot","swap"):
        folder=work/"negative"/tag/MODEL
        b=create(profile)
        inject(b,tag)
        require(src.legs!=b.legs or src.wire!=b.wire,"empty fault")
        b.save(folder)
        initial=design_files(folder)
        v[tag]=diagnose(folder,tag,save=False)
        require(design_files(folder)==initial,"changed fault")
    dump(work/"process-faults.json",interrupted(work))
    return v


def fc(work, file, *args):
    py=Path(os.environ["FREECAD_PYTHON"]).resolve()
    exe=Path(__file__).resolve().with_name(file)
    env=dict(os.environ, QT_QPA_PLATFORM="offscreen",PATH=str(py.parent)+os.pathsep+os.environ["PATH"])
    p=subprocess.run([py,"-X","utf8",exe,*args], timeout=900,env=env,
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
                     creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    require(p.returncode==0,(file,p.stdout.decode("utf8","replace")[-990:]))
    require(work.exists(),"workspace")


def pack(work, board, folder):
    meta=work/"placements.json"
    stats={k:{**q,"model":board.components[k].model} for k,q in board.placement.items()}
    dump(meta,dict(parts=GEN,width=board.width,height=board.height,placement=stats))
    fc(work,"x5_packages.py","build",folder,meta,work/"models.json")
    return meta


def netlist(folder):
    cli=Path(os.environ["KICAD_CLI"])
    sheet=MODEL+".kicad_sch"
    _,_,origin=guarded(cli,folder,"net",["sch","export","netlist","--format","kicadxml","-o","native.xml",sheet],
                       "native.xml")
    raw=folder/"native.xml"
    text=raw.read_text("utf-8-sig")
    addr=ET.fromstring(text).findtext("./design/source")
    require(Path(addr).resolve()==(origin/sheet).resolve(), "wrong netlist")
    token="<source>"+escape(addr,quote=False)+"</source>"
    require(text.count(token)==1, "netlist source")
    (folder/"wiring.xml").write_text(text.replace(token,"<source>"+sheet+"</source>"),encoding="utf8",newline="\n")
    require(inventory(folder/"wiring.xml")==inventory(raw),"wiring changed")


def export(folder, full=True):
    cli=Path(os.environ["KICAD_CLI"])
    board=MODEL+".kicad_pcb"
    init=source_digest(folder)
    (folder/"output"/"gbr").mkdir(parents=True)
    netlist(folder)
    jobs={"gerber":["pcb","export","gerbers","-o","output/gbr/","--no-protel-ext","--use-drill-file-origin",
                  "--layers","F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts",board],
"drill":["pcb","export","drill","-o","output/gbr/","--excellon-units","mm","--drill-origin","plot","--excellon-separate-th",board],
"tp":["pcb","export","ipcd356","-o","output/X5Bench.d356",board],
"step":["pcb","export","step","--cut-vias-in-body","--board-only","--drill-origin","-o","output/X5Bench.step",board],
"pdf":["pcb","export","pdf","--mode-multipage","--layers","F.Cu,In1.Cu,In2.Cu,B.Cu,F.Silkscreen",
               "--common-layers","Edge.Cuts","--scale","2","-o","output/copper.pdf",board],
"pos":["pcb","export","pos","--format","csv","--units","mm","--use-drill-file-origin","-o","output/parts.csv",board],
"bom":["sch","export","bom","-o","output/materials.csv","X5Bench.kicad_sch"],
"stack":["pcb","export","ipc2581","--units","mm","-o","output/stack.ipc2581",board],
"render":["pcb","render","--width","1400","--height","1180","--side","top","--quality","high",
                  "-o","output/top.png",board]}
    jobs["installed"]=["pcb","export","step","--drill-origin","--cut-vias-in-body",
                       "-o","output/X5Bench-installed.step",board]
    for tag,cmd in jobs.items():
        if not full and tag in ("installed","step","pdf","render"):
            continue
        if tag=="bom":
            code,info,_=guarded(cli,folder,tag,cmd,"output/materials.csv")
        else:
            code,info=invoke(cli,folder,tag,cmd)
        require("Failed to load" not in info and "No model" not in info,(tag,"missing models"))
    require(init==source_digest(folder), "export changed board")
    if full:
        sch=folder/(MODEL+".kicad_sch")
        export_sheet(cli,folder,sch,folder/(MODEL+".pdf"),set(inventory(folder/"native.xml")[0]))
        require(len(pdf_readback(folder/"output"/"copper.pdf",[])["pages"])==5, "copper sheet count")
        from PIL import Image
        with Image.open(folder/"output"/"top.png") as image:
            require(image.size==(1376,1152), ("board pixel dimensions",image.size))
            require(max(b-a for a,b in image.convert("RGB").getextrema())>100 and image.mode=="RGBA",
                    "empty board render")
            for x,y in [(142,130),(1230,130),(142,1015),(1230,1015)]:
                require(image.getpixel((x,y))[3]>240,"missing board corner")
            for x,y in [(10,10),(1350,10),(10,1120),(1350,1120)]:
                require(image.getpixel((x,y))[3]==0,"clipped render")


def sourcing(board, folder):
    comp, nets=inventory(folder/"wiring.xml")
    catalog={
        "DF40HC(3.0)-100DS-0.4V(51)":("Hirose","https://www.hirose.com/en/product/p/CL0684-4151-0-51"),
        "DF40HC(3.0)-60DS-0.4V(51)":("Hirose","https://www.hirose.com/en/product/p/CL0684-4100-0-51"),
        FAST:("TI","https://www.ti.com/product/TPD1E05U06"),
        ESD:("TI","https://www.ti.com/product/TPD1E10B06"),
        "USB3076-30-A":("GCT","https://gct.co/files/drawings/usb3076.pdf"),
        "TSW-103-07-G-S":("Samtec","https://www.samtec.com/products/tsw-103-07-g-s"),
        "TSW-102-07-G-S":("Samtec","https://www.samtec.com/products/tsw-102-07-g-s")}
    tags,pose={},[]
    for ref,q in sorted(comp.items()):
        value=q["order"]
        if not board.components[ref].model:
            require(ref=="J8" or ref.startswith("TP"),"missing model")
            continue
        if ref.startswith(("R","C")):
            catalog[value]=("Yageo","https://yageogroup.com/download/specsheet/"+value)
        require(value in catalog,("part not qualified",value))
        tags.setdefault(value,[]).append(ref)
        f=board.placement[ref]
        x,y=f["anchor"]
        pin=board.components[ref].point("1")
        pose.append([ref,value,q["footprint"],x,round(board.height-y,6),
                     f["rotation_ccw"],round(pin[0],6),round(board.height-pin[1],6),"TOP"])
    require(len(pose)==53 and len(tags[SENSE])==11 and len(tags[MLCC])==13,"placed parts")
    out=folder/"output"
    table(out/"order-review.csv",["Manufacturer","MPN","Quantity","References","Source","Disposition"],
          [[catalog[k][0],k,len(v)," ".join(v),catalog[k][1],"REVIEW"] for k,v in sorted(tags.items())])
    table(out/"orientation-review.csv",["Reference","MPN","Library","X_mm","Y_mm","local_rotation_CCW_deg",
                                      "pad1_X_mm","pad1_Y_mm","Side"],pose)
    table(out/"connectivity.csv",["Contact","Net","Status"],[
        [p,n,"NC" if n.startswith("unconnected-(") else "routed"] for p,n in sorted(nets.items())])
    table(out/"fixture-additions.csv",["Qty","Candidate","Function","Decision"],[
        [1,"RDKX5MD104032","X5 + LPDDR4 + eMMC","mechanical and electrical review"],
        [4,"960030010","3 mm nylon spacer","match actual spacing and connector compression"],
        [4,"M2","nominal shank gauge","thread length and clamping not released"],
        [2,"2.54 mm jumper","J6 J7","normally open"],
        [1,"1.8 V UART adapter","J5","no VCC, disconnect when module is off"],
        [1,"regulated test fixture","J8","no battery, no USB supply, inhibit until sign-off"]])
    with (out/"order-review.csv").open(encoding="utf-8-sig") as fp:
        items=list(csv.DictReader(fp))
    require(Counter(r for p in items for r in p["References"].split())==Counter(row[0] for row in pose)
            and sum(int(r["Quantity"]) for r in items)==len(pose), "review BOM parity")


def verify_fit(work, folder, profile, report, pads, layout, envelope, generate):
    job=work/"mechanical.json"
    dump(job,{**report,"pads":pads})
    result=work/"install.json"
    fc(work,"x5_packages.py","check",folder,layout,result,"--detail",job)
    fc(work,"x5_stack.py",folder,profile,layout,job,result,envelope,
       work/"fit.json",*(["--build"] if generate else []))
    return dict(package=load(result),fit=load(work/"fit.json"))


def copy_project(folder,dest):
    for p in sorted(folder.rglob("*")):
        name=p.relative_to(folder)
        if not p.is_file():
            continue
        if (str(name) in top_level_inputs(folder) or name.parts[0] in
               {"output","BeniPrototype.pretty","models","packages"} or name.as_posix() in {
               "wiring.xml","erc.json","drc.json",MODEL+".pdf"}):
            fresh_copy(p,dest/name)


def top_level_inputs(folder):
    return {p.name for p in [folder/"sym-lib-table",folder/"fp-lib-table",folder/"BeniPrototype.kicad_sym",
                            folder/(MODEL+".kicad_sch"),folder/(MODEL+".kicad_pcb"),folder/(MODEL+".kicad_pro")]}
