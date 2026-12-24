import argparse
from collections import Counter
import csv
from html import escape
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
from xml.etree import ElementTree as ET

from bench import invoke, export_sheet, pdf_readback
from coupon import dump, require, sha
from port_design import guide18, sink
from port_readback import hardware, inspect, write_parts
from port_solve import TI_47, inventory
from spice import must_reject

HERE=Path(__file__).resolve().parent
VENDOR={
    "GCT":("6338ce740fa231c2d3dcc6384e0576994a47240a312a21413cb85d76990a69a0",
           "Connector_USB.3dshapes/USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.step"),
    "FH12":("af0ce669553186be445c08bf0cb8e2165a5b7e80fe699ca37d8d7542f50462df",
            "Connector_FFC-FPC.3dshapes/Hirose_FH12-18S-0.5SH_1x18-1MP_P0.50mm_Horizontal.step")
}
KILIC="45d2bce75e5a4208f5afb01b8fb2c406e700371c4fe2b5f5cd5c443d46db4d8f"
CRASHES = {0xC0000409,0xC0000005}
WORKERS = ("boardkit","bench","coupon","copper","package_shapes","port_design","port_readback","port_solve",
           "prototype_build","spice")
CASES={
    "omit":(guide18,"omit",{"pin_not_connected":2},{"net_conflict":2},"9"),
    "open":(guide18,"open",{},{"unconnected_items":1},"/M09"),
    "edge":(guide18,"edge",{},{}, "mounting hole breaks outline"),
    "reverse":(guide18,"reverse",{},{}, "mapping polarity 1"),
    "short":(sink,"short",{},{"shorting_items":1,"tracks_crossing":2,"solder_mask_bridge":1},"/CC2"),
    "legacy":(sink,"legacy",{},{"hole_clearance":8},"NPTH pad of J1"),
    "pin":(sink,"pin",{},{}, "GCT pin A5"),
    "value":(sink,"value",{},{}, "wrong passive R2"),
    "broken":(sink,"open",{},{"unconnected_items":1},"Pad B5")
}


def load(file):
    return json.loads(file.read_bytes())


def fresh_copy(file,dest):
    require(file.is_file() and not file.is_symlink() and not dest.exists(),("fresh target",file.name))
    dest.parent.mkdir(parents=True, exist_ok=True)
    with file.open("rb") as inp, dest.open("xb") as out:
        shutil.copyfileobj(inp,out)
    require(sha(file)==sha(dest), "transfer mismatch "+file.name)


def external(command, timeout=300):
    resp=subprocess.run(command, timeout=timeout, env=dict(os.environ, QT_QPA_PLATFORM="offscreen"),
                        creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    require(resp.returncode==0, ("subprocess",Path(command[1]).name,resp.returncode))


def source_files(folder):
    name=folder.name
    require((folder/"BeniPrototype.pretty").is_dir() and (folder/"models").is_dir(),"missing project libraries")
    return [folder/f for f in ("sym-lib-table","fp-lib-table","BeniPrototype.kicad_sym",
                               name+".kicad_sch",name+".kicad_pcb",name+".kicad_pro")]+sorted(
        (folder/"BeniPrototype.pretty").glob("*.kicad_mod"))+sorted((folder/"models").glob("*.step"))


def source_digest(folder):
    return {p.relative_to(folder).as_posix():sha(p) for p in source_files(folder)}


def checks(folder, name, case):
    efile, dfile = [load(folder/(tag+".json")) for tag in ("erc","drc")]
    for r,suffix in ((efile,".kicad_sch"),(dfile,".kicad_pcb")):
        require(r["source"]==name+suffix and set(r["included_severities"])=={"warning","error"} and
                r["coordinate_units"]=="mm", "diagnostic origin")
    require(len(efile["sheets"])==1, "sheet coverage")
    eitems=efile["sheets"][0]["violations"]
    ditems=sum((dfile[k] for k in ("violations","unconnected_items","schematic_parity")),[])
    actual=[dict(Counter(x["type"] for x in rows)) for rows in (eitems,ditems)]
    target=[{},{}] if case=="ok" else list(CASES[case][2:4])
    require(actual==target,("fault signatures",case,actual,target))
    reasons=[dict(kind=r["type"],message=r["description"],items=[v["description"] for v in r["items"]])
             for r in eitems+ditems]
    if eitems+ditems:
        require(CASES[case][-1] in json.dumps(reasons), "unrelated alert")
    items=[t for r in reasons for t in r["items"]]
    if case=="omit":
        for ref in ("J1","TP1"):
            require(sum("Symbol "+ref+" Pin 9 " in text for text in items)==1 and
                    sum("9 [/M09] of "+ref in text for text in items)==1,"ERC or parity endpoint")
    if case=="open":
        require(len(items)==2 and all(any("9 [/M09] of "+ref in text for text in items)
                for ref in ("J1","TP1")),"wire 9 endpoints")
    if case=="broken":
        require(len(items)==2 and all("/CC2" in text for text in items),"orphan CC2")
    if case=="short":
        require(all("/CC1" in " ".join(r["items"]) and "/CC2" in " ".join(r["items"]) for r in reasons)
                and any("of R2" in text for text in items),"wrong bridge")
    if case=="legacy":
        require(sorted(k[4:].split()[0] for k in items if k.startswith("Pad "))==
                sorted("A1 A4 A9 A12 B1 B4 B9 B12".split()),"wrong lands")
        dist=sorted(float(re.search(r"actual ([\d.]+) mm",r["message"])[1]) for r in reasons)
        require(dist==[.1885]*4+[.2482]*4,("unexpected initial gap",dist))
    return dict(erc=actual[0],drc=actual[1],causes=reasons,version=dfile["kicad_version"])


def run_native(cli,folder,case="ok",save=True):
    name=folder.name
    sheet=name+".kicad_sch"
    board=name+".kicad_pcb"
    init=source_digest(folder)
    (folder/"output").mkdir(exist_ok=False)
    ops={
        "erc":["sch","erc","--format","json","--exit-code-violations","-o","erc.json",sheet],
        "drc":["pcb","drc","--schematic-parity","--refill-zones",*(["--save-board"] if save else []),
               "--all-track-errors","--format","json","--exit-code-violations","-o","drc.json",board],
        "netlist":["sch","export","netlist","--format","kicadxml","-o","native.xml",sheet],
        "spice":["sch","export","netlist","--format","spice","-o","output/net.spice",sheet]
    }
    for label,cmd in ops.items():
        exit_code,_=invoke(cli,folder,label,cmd,(0,5) if label in ("erc","drc") else (0,))
        if label in ("erc","drc"):
            target = 5 if case!="ok" and CASES[case][2+int(label=="drc")] else 0
            require(exit_code==target,("wrong status",case,label,exit_code,target))
    actual=source_digest(folder)
    changed={f for f in actual if init.get(f)!=actual[f]}
    require(set(actual)==set(init) and changed<=({board} if save else set()),"source modification")
    result=checks(folder,name,case)
    text=(folder/"native.xml").read_text("utf-8-sig")
    address=ET.fromstring(text).findtext("./design/source")
    require(Path(address).resolve()==(folder/sheet).resolve(),"foreign schematic")
    token="<source>"+escape(address,quote=False)+"</source>"
    require(text.count(token)==1,"source field")
    (folder/"wiring.xml").write_text(text.replace(token,"<source>"+sheet+"</source>"),
                                     encoding="utf-8",newline="\n")
    require(inventory(folder/"wiring.xml")==inventory(folder/"native.xml"),"changed netlist")
    result.update(inputs=init,board=actual[board])
    if case=="ok":
        hardware(folder,name)
    elif not result["erc"] and not result["drc"]:
        result["reason"]=must_reject(lambda:hardware(folder,name),CASES[case][-1])
    return result


def export(cli,folder):
    name=folder.name
    board=name+".kicad_pcb"
    sch=name+".kicad_sch"
    target=folder/"output"
    (target/"gbr").mkdir()
    before=source_digest(folder)
    sheet=export_sheet(cli,folder,folder/sch,folder/(name+".pdf"),set(inventory(folder/"wiring.xml")[0]))
    cmds={
        "gerber":["pcb","export","gerbers","-o","output/gbr/","--no-protel-ext","--use-drill-file-origin",
                  "--layers","F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts",board],
        "drill":["pcb","export","drill","-o","output/gbr/","--excellon-units","mm","--drill-origin","plot",
                 "--excellon-separate-th",board],
        "testpoints":["pcb","export","ipcd356","-o","output/"+name+".d356",board],
        "step":["pcb","export","step","--cut-vias-in-body","--board-only","--drill-origin",
                "-o","output/"+name+".step",board],
        "assembly":["pcb","export","step","--cut-vias-in-body","--drill-origin",
                    "-o","output/"+name+"-installed.step",board],
        "pdf":["pcb","export","pdf","--mode-multipage","--layers","F.Cu,B.Cu,F.Silkscreen",
               "--common-layers","Edge.Cuts","--scale","4","-o","output/copper.pdf",board],
        "pos":["pcb","export","pos","--format","csv","--units","mm","--use-drill-file-origin",
               "-o","output/parts.csv",board],
        "bom":["sch","export","bom","-o","output/materials.csv",sch],
        "stack":["pcb","export","ipc2581","--units","mm","-o","output/stack.ipc2581",board],
        "render":["pcb","render","--width","2048","--height","1536","--side","top","--quality","high",
                  "-o","output/top.png",board]
    }
    for label,cmd in cmds.items():
        invoke(cli,folder,label,cmd)
    require(before==source_digest(folder),"source changed during export")
    write_parts(folder)
    return dict(operations=cmds,sheet=sheet["readback"],pdf_attempts=[r["status"] for r in sheet["attempts"]])


def fresh_run(root,cli,name,prepare,execute):
    history=[]
    for i in (1,2):
        folder=root/str(i)/name
        prepare(folder)
        fingerprint=source_digest(folder)
        if history:
            require(fingerprint==history[0]["sources"],"retry changed input")
        try:
            result=execute(cli,folder)
            result["runtime_failures"]=history
            return result,folder
        except RuntimeError:
            failures=[(log.name,load(log).get("status")) for log in folder.glob("*.log.json")]
            crashes=[(key,code) for key,code in failures if code is not None and (code & 0xffffffff) in CRASHES]
            if i==2 or not crashes:
                raise
            history.append(dict(attempt=i,crashes=crashes,sources=fingerprint))
            print("isolated retry",name,crashes,flush=True)
    raise RuntimeError("no new run")


def board_source(b,assets,parts,folder):
    b.save(folder)
    for tag in {q.model for q in b.components.values() if q.model}:
        name=tag+".step"
        src=(assets if tag in VENDOR else parts)/name
        if tag in VENDOR:
            require(sha(src)==VENDOR[tag][0], "connector model changed")
        fresh_copy(src,folder/"models"/name)


def round_trip(folder,case,cli,assets,parts,func,arg,release=None):
    def prepare(where):
        board_source(func(arg),assets,parts,where)
    def execute(exe,where):
        report=run_native(exe,where,case)
        if release:
            report["exports"]=export(exe,where)
        return report
    name=func(arg).name
    report,work=fresh_run(folder/("reference" if case=="ok" else case),cli,name,prepare,execute)
    if release:
        project=release/name
        files=source_files(work)+[work/f for f in (name+".pdf","erc.json","drc.json","wiring.xml")]
        for src in files+sorted(p for p in (work/"output").rglob("*") if p.is_file()):
            fresh_copy(src,project/src.relative_to(work))
        dump(project/"native.json",report)
    return report


def commands():
    return {item+".py":sha(HERE/(item+".py")) for item in WORKERS}


def simulation(root,work,assets):
    chip=assets/"esd-dpy.zip"
    require(sha(chip)==TI_47,"TI DPY reference archive")
    inputs=work/"values"
    for src in (root/"SenseC/wiring.xml",root/"SenseC/output/net.spice"):
        fresh_copy(src,inputs/src.name)
    solver = work/"solve"
    external([os.sys.executable,HERE/"port_solve.py",inputs,chip,solver],timeout=1800)
    for name in ("simulation.json","cases.json","corners.csv"):
        fresh_copy(solver/name,root/"SenseC/simulation"/name)
    for rec in load(solver/"cases.json"):
        case=rec["test"]
        if case.endswith("-DPY"):
            continue
        if case.startswith(("nominal-","slew-","negative-")):
            fresh_copy(solver/case/"circuit.cir",root/"SenseC/simulation"/(case+".cir"))


def results(root):
    folder=root/"SenseC"
    output=folder/"simulation"
    sim=load(output/"simulation.json")
    cases=load(output/"cases.json")
    require(len(cases)==sim["jobs"]==len({r["test"] for r in cases})==457, "solver attempts")
    require(sim["sources"]["model"]==TI_47 and sim["sources"]["harness"]==sha(HERE/"port_solve.py")
            and sim["sources"]["schematic"]==sha(folder/"wiring.xml")
            and sim["sources"]["net"]==sha(folder/"output/net.spice"),"stale circuit")
    require(all(r["points"]>0 and sorted(r["differences"])==sorted(r["vectors"])
                and max(r["differences"].values())<1e-7 for r in cases),"solver parity")
    decks={r["test"]:r["circuit"] for r in cases if not r["test"].endswith("-DPY")
           and r["test"].startswith(("nominal-","slew-","negative-"))}
    require(decks=={file.stem:sha(file) for file in output.glob("*.cir")} and len(decks)==11,"SPICE decks")
    with (output/"corners.csv").open(encoding="utf-8") as stream:
        data=list(csv.DictReader(stream))
    require(len(data)==432 and {r["test"] for r in data}=={r["test"] for r in cases if r["test"].startswith(
            ("cc1-","cc2-"))}, "corner omissions")
    require(len(sim["groups"])==6,"directions")
    for group in sim["groups"]:
        points=[r for r in data if r["pin"]==group["pin"] and r["advert"]==group["offer"]]
        require(len(points)==group["count"]==72,"corner count")
        measured=[]
        for row in points:
            rd,leak=float(row["rd"]),float(row["leak"])
            estimate=rd*(float(row["i_src"])-leak) if row["kind"]=="I" else (
                float(row["v_src"])-float(row["drop"])-float(row["rp"])*leak)*rd/(rd+float(row["rp"]))
            v=float(row["volts"])
            lo,hi=group["limits"]
            require(abs(estimate-v)<1e-8 and lo<=v<=hi and
                    math.isclose(float(row["margin"]),min(v-lo,hi-v),abs_tol=1e-11), "corner readback")
            measured.append(v)
        require([min(measured),max(measured)]==[group["low"],group["high"]],"CC envelope")
    require([r["inside_example"] for r in sim["negatives"]]==[False,False,True],"CC2 recovery")
    require(len(sim["bounds"])==8 and len(sim["ramp"])==2 and
            sim["ramp"][0]["peak_ma"]>sim["ramp"][1]["peak_ma"]>5., "transient coverage")
    return sim


def keep_models(release,assets,packages):
    require(sha(assets/"Ki3License")==KILIC,"KiCad libraries license source")
    folder=release/"packages"
    fresh_copy(assets/"Ki3License",folder/"KiCad-LICENSE.txt")
    for p in sorted(packages.glob("*.FCStd")):
        fresh_copy(p,folder/p.name)
    fresh_copy(packages/"packages.json",folder/"packages.json")
    credit=["KiCad Libraries contributors | CC BY-SA 4.0 with library exception",
            "https://creativecommons.org/licenses/by-sa/4.0/",
            "KiCad-LICENSE.txt | Unmodified connector STEP files in models/"]
    for tag,(fingerprint,name) in VENDOR.items():
        credit.extend([tag+".step", "https://gitlab.com/kicad/libraries/kicad-packages3D/-/blob/master/"+name,
                       "SHA256 "+fingerprint])
    credit.extend(["Land patterns adapted from KiCad Libraries and manufacturer drawings",
                   "GCT signal row offset and ground corner radius adjusted",
                   "https://gitlab.com/kicad/libraries/kicad-footprints"])
    (folder/"ATTRIBUTION.txt").write_text("\n".join(credit)+"\n", encoding="utf-8", newline="\n")


def validate_docs(folder):
    import pymupdf
    from PIL import Image,ImageStat
    target=folder/"output"
    ref=load(folder/"native.json")["exports"]["sheet"]
    sheet=pdf_readback(folder/(folder.name+".pdf"),set(inventory(folder/"wiring.xml")[0]))
    require(sheet["sha256"]==ref["sha256"] and len(sheet["pages"])==1,"sheet identity")
    with pymupdf.open(target/"copper.pdf") as doc:
        require(not doc.is_repaired and len(doc)==3 and all(len(page.get_drawings())>15 for page in doc),
                "layer artwork")
    with Image.open(target/"top.png") as image:
        require(image.width>=1950 and image.height>=1450 and image.mode=="RGBA","render pixels")
        x0,y0,x1,y1=image.getchannel("A").point([255*int(i>=128) for i in range(256)]).getbbox()
        aspect={"Map18":56/38,"SenseC":42/36}[folder.name]
        require(abs((x1-x0)/(y1-y0)-aspect)<.01 and min(x0,y0,image.width-x1,image.height-y1)>5
                and (x1-x0)/image.width>.65 and max(ImageStat.Stat(image.convert("RGB")).stddev)>20,
                "blank, wrong or clipped board render")


def safety(root):
    paths={}
    for p in sorted(root.rglob("*")):
        require(not p.is_symlink(),"release symlink")
        if not p.is_file() or p==root/"manifest.json":
            continue
        name=p.relative_to(root).as_posix()
        require(p.stat().st_size and p.suffix not in (".zip",".exe",".dll",".kicad_prl",".log"),
                ("empty or disallowed file",name))
        if p.suffix not in (".FCStd",".pdf",".png"):
            require(not re.search(rb"[A-Za-z]:[\\/](?:Users|410_VibeCoding)[\\/]",p.read_bytes(),re.I),
                    ("machine path",name))
        paths[name]=sha(p)
    return paths


def analyze(root,write=False):
    check=load(root/"mechanical.json")
    negative=load(root/"faults.json")
    require(set(negative)==set(CASES), "fault set")
    for name in ("Map18","SenseC"):
        folder=root/name
        native=load(folder/"native.json")
        require(not native["erc"] and not native["drc"] and not native["causes"] and
                native["board"]==sha(folder/(name+".kicad_pcb")), "native results")
        checks(folder,name,"ok")
        for key,(maker,arg,erc,drc,reason) in CASES.items():
            if maker(arg).name!=name:
                continue
            rec=negative[key]
            require(rec["inputs"]!=native["inputs"], "fault did not change file")
            require(rec["erc"]==erc and rec["drc"]==drc and reason in
                    (json.dumps(rec["causes"]) if erc or drc else rec["reason"]), "fault readback "+key)
        validate_docs(folder)
        result,model=inspect(folder,check)
        target=folder/"checks.json"
        if write:
            dump(target,result)
            dump(folder/"layout.json",model)
        require(json.loads(json.dumps(result))==load(target),"measurement drift")
        require(json.loads(json.dumps(model))==load(folder/"layout.json"),"display geometry drift")
        print(name,"min gap",round(result["clearance_mm"][0],5),"min bore",
              round(result["min_foreign_hole_mm"][0],5),"stations",result["ipc356"],flush=True)
    receipt=results(root)
    index=dict(release="ENGINEERING_REVIEW_ONLY",native_files=safety(root),implementation=commands(),
               pcb_test=["Map18","SenseC"],fault_cases=sorted(negative),solver_jobs=receipt["jobs"])
    if write:
        dump(root/"manifest.json",index)
    require(index==load(root/"manifest.json"),"source, export or manifest drift")
    print("verified",len(index["native_files"]),"files",index["release"],flush=True)


def build(work,assets):
    work.mkdir(exist_ok=False,parents=True)
    root=work/"interfaces"
    parts=work/"packages"
    cli=Path(os.environ["KICAD_CLI"])
    fc=Path(os.environ["FREECAD_PYTHON"])
    external([fc,HERE/"package_shapes.py","make",parts])
    keep_models(root,assets,parts)
    for maker in (guide18,sink):
        print("reference",maker().name,flush=True)
        round_trip(work, "ok",cli,assets,parts,maker,"ok",root)
    external([fc,HERE/"package_shapes.py","probe",root])
    faults={}
    for case,(func,arg,*_) in CASES.items():
        print("inject",case,flush=True)
        faults[case]=round_trip(work,case,cli,assets,parts,func,arg)
    dump(root/"faults.json",faults)
    simulation(root,work,assets)
    analyze(root,True)


def replay(root,work):
    analyze(root)
    work.mkdir(exist_ok=False,parents=True)
    cli=Path(os.environ["KICAD_CLI"])
    for name in ("Map18","SenseC"):
        source=root/name
        def prepare(where):
            for file in source_files(source):
                fresh_copy(file,where/file.relative_to(source))
        def execute(exe,where):
            q=run_native(exe,where,save=False)
            require(inventory(source/"wiring.xml")==inventory(where/"wiring.xml") and
                    sha(source/"output/net.spice")==sha(where/"output/net.spice"),"fresh netlist differs")
            return q
        status,_=fresh_run(work,cli,name,prepare,execute)
        dump(work/(name+".json"),status)
        print("reopened",name,status["version"],flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    modes=parser.add_subparsers(dest="mode",required=True)
    for mode in ("build","check","reopen"):
        sub=modes.add_parser(mode)
        if mode=="build":
            sub.add_argument("assets",type=Path)
        else:
            sub.add_argument("release",type=Path)
        if mode!="check":
            sub.add_argument("work",type=Path)
    args=parser.parse_args()
    if args.mode=="build":
        build(args.work.resolve(),args.assets.resolve())
    elif args.mode=="check":
        analyze(args.release.resolve())
    else:
        replay(args.release.resolve(),args.work.resolve())
