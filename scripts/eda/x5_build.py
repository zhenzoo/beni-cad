import argparse
from collections import Counter
from copy import deepcopy
from itertools import product
import importlib.metadata
import json
import math
import os
from pathlib import Path
import sys

from bench import pdf_readback
from coupon import dump, require, sha, ROOT
from port_solve import inventory
from prototype_build import fresh_copy, load, safety, source_digest
from spice import must_reject
from x5_artwork import inspect
import x5_balance as dc
from x5_carrier import MODEL
from x5_copper import extract, reroute
from x5_layout import create
from x5_line import LAMINATE, cross_section, evaluate
from x5_native import (copy_project, diagnose, export, faults, fc, pack, sourcing, verify_fit)
from x5_pinout import STEP, capture, publish, verify
import x5_signal as signal
import x5_usb as usb


HERE = Path(__file__).resolve().parent
WORKERS = ["bench","beni_stack","boardkit","copper","coupon","fabrication","package_shapes",
           "port_design","port_readback","port_solve","prototype_build","spice","x5_artwork",
           "x5_balance","x5_build","x5_carrier","x5_copper","x5_layout","x5_line","x5_measure",
           "x5_native","x5_packages","x5_pinout","x5_signal","x5_stack","x5_usb"]


def workers():
    return {n:sha(HERE/(n+".py")) for n in WORKERS}


def copy_tree(folder,target):
    require(folder.is_dir() and not target.exists(), "clean transfer")
    for p in sorted(folder.rglob("*")):
        if p.is_file():
            fresh_copy(p,target/p.relative_to(folder))


def write(name, payload):
    name.parent.mkdir(parents=True,exist_ok=True)
    with name.open("x",encoding="utf8",newline="\n") as f:
        json.dump(payload,f,ensure_ascii=False,separators=(",",":"),allow_nan=False)
        f.write("\n")


def board_report(folder,profile):
    v=create(profile)
    actual,g,pads,lines=inspect(folder,v,"wiring.xml")
    counts=Counter(inventory(folder/"wiring.xml")[1].values())
    active={n for n,k in counts.items() if k>=2}
    unused={n for n,k in counts.items() if k==1}
    require(len(unused)==sum(p["net"] is None for p in profile["pins"])+1 and
            actual["active"]==len(active) and actual["isolated"]==len(unused) and
            set(actual["topology"])==set(counts) and actual["nets"]==len(counts) and
            all(n.startswith("unconnected-(") for n in unused), "route populations")
    check=Counter(q["kind"] for q in pads)
    require(check["via"]==len(v.vias) and actual["drills"]["PTH"]==check["via"]+check["thru_hole"],
            "bore population")
    return actual,g,pads,lines


def environment():
    pkgs=["numpy","scipy","gerbonara","sexpdata","shapely","ezdxf","openpyxl","pymupdf","pillow"]
    return dict(python=sys.version.split()[0],packages={p:importlib.metadata.version(p) for p in pkgs},
                kicad=sha(Path(os.environ["KICAD_CLI"])),freecad_python=sha(Path(os.environ["FREECAD_PYTHON"])))


def section():
    model=evaluate()
    samples=[]
    w=model["best"]["width_mm"]
    for dw,dz,de in product([-.005,.005],[.96,1.04],[4.,4.2]):
        layer={**LAMINATE,"outer_mm":LAMINATE["outer_mm"]*dz,"outer_er":de}
        modelled=cross_section(w+dw,.4-w-dw,step=.005,laminate=layer)
        samples.append(dict(delta_width_mm=dw,height_ratio=dz,er=de,model=modelled))
    model["tighter"]=samples
    require(max(abs(t["model"]["z_pair_ohm"]-90) for t in samples) <
            max(abs(t["model"]["z_pair_ohm"]-90) for t in model["sensitivity"]), "process range")
    return model


def control(work,profile,folder,design,post,pads,copper):
    b0=create(profile,widen=False)
    ctrl=work/"counter"/MODEL
    b0.save(ctrl)
    for m in (folder/"models").glob("*.step"):
        fresh_copy(m,ctrl/"models"/m.name)
    checked=diagnose(ctrl)
    export(ctrl,False)
    r,g,p,lines=inspect(ctrl,b0)
    by_pad=lambda items: sorted((q["ref"],q["pin"],q["x"],q["y"],q["net"],q["w"],q["h"],q["kind"]) for q in items)
    require(by_pad(p)==by_pad(pads) and inventory(ctrl/"wiring.xml")==inventory(folder/"wiring.xml"),
            "uncontrolled baseline difference")
    old=reroute(design,post,pads,g,copper)
    old["control"]={"checks":checked,"tracks":r["tracks"],"board":sha(ctrl/(MODEL+".kicad_pcb"))}
    return old


def native(work,source):
    work.mkdir(parents=True,exist_ok=False)
    dump(work/"plan.json",workers())
    fc(work,"x5_measure.py",source/STEP,work/"measure.json","--envelope",work/"envelope.json")
    v=capture(source,work/"measure.json")
    publish(work/"device",v)
    design=create(v)
    folder=work/MODEL
    design.save(folder)
    meta=pack(work,design,folder)
    checked=diagnose(folder)
    dump(work/"checks.json",checked)
    export(folder)
    sourcing(design,folder)
    report,post,pads,lines=board_report(folder,v)
    verify_fit(work,folder,work/"device/module.json",report,pads,meta,work/"envelope.json",True)
    print("native",v["part"],report["active"],report["isolated"],flush=True)
    copper=extract(design,post,pads,report["stack"])
    write(work/"copper.json",copper)
    old=control(work,v,folder,design,post,pads,copper)
    write(work/"baseline.json",old)
    dump(work/"faults.json",faults(work,v))
    write(work/"physics.json",dict(artwork=report,lines=lines,pads=pads,sources=source_digest(folder)))
    print("copper",copper["mesh_bound_ohm"],flush=True)


def circuits(work,trial):
    trial.mkdir(parents=True,exist_ok=False)
    folder=work/MODEL
    payload=load(work/"physics.json")
    require(payload["sources"]==source_digest(folder),"inputs changed")
    data=load(work/"copper.json")
    profile=load(work/"device/module.json")
    balance=dc.report(load(work/"baseline.json"),data,profile["typical_W"])
    model=section()
    actual,copper,pads,legs=board_report(folder,profile)
    require(json.loads(json.dumps(actual))==payload["artwork"],"artwork differs")
    layout=usb.geometry(pads,legs,copper,profile,model)
    port=usb.evaluate(trial/"serial",layout,model)
    controls=signal.evaluate(folder/"wiring.xml",data,trial/"rails")
    cases=load(trial/"rails/cases.json")+load(trial/"serial/cases.json")
    require(len(cases)==len({q["test"] for q in cases}),"test names")
    for name,record in [("power",balance),("section",model),("usb",dict(layout=layout,model=port)),
                        ("logic",controls),("tests",cases)]:
        write(trial/(name+".json"),record)
    dump(trial/"completed.json",dict(workers=workers(),cases=len(cases),source=payload["sources"]))
    print("solver runs",len(cases),balance["ranking"],flush=True)


def predicates(profile,inputs,curves,board):
    verify(profile)
    require(board["release"] is False and board["fit"]["joint_release"] is False, "joint release")
    require(all(not board["native"][k]["detected"] for k in ("erc","drc")), "native diagnostics")
    require(board["fit"]["minimum_mm"]>0 and board["fit"]["conservative_mm"]>0 and
            board["fit"]["reduced_mm"]<board["fit"]["margin_budget_mm"], "spacing witness")
    require(board["package"]["population"]>0 and board["package"]["population"]<board["artwork"]["parts"] and
            board["fit"]["solids"]>board["package"]["solids"], "fixture model")
    require(inputs["reference"]["peak_A"]>.3 and inputs["ranking"]["peak_A"]<.3 and
            inputs["ranking"]["margin_V"]>0 and inputs["screened"]["peak_A"]<.3 and
            inputs["unscreened"]["peak_A"]>.3 and inputs["release"] is False,
            "electrical disposition")
    require(len(curves["dc"])==4 and curves["largest_difference"]<1.e-8 and
            curves["rail"]["short"]["faults"]==0 and curves["rail"]["long"]["faults"]>0 and
            curves["rail"]["before"]["min_V"]<4.75 and curves["rail"]["after"]["min_V"]>=4.75,
            "rail witness")
    signal.controls_result(curves["switches"]["normal"],False,False)
    signal.acceptance(curves["rail"]["after"])
    for case in ["rx","tx"]:
        signal.uart_result(curves["uart"][case])


def negative(profile,dc_result,cv,board):
    tests=[]
    for where,key,value,why in [(profile["pins"][67],"signal","TX","signal function"),
                                 (profile["pins"][75],"net","GND","held open"),
                                 (profile["pins"][102],"delay_ns",.5088,"delay")]:
        before=where[key]
        require(value!=before,"empty mutation")
        try:
            where[key]=value
            tests.append(must_reject(lambda:verify(profile),why))
        finally:
            where[key]=before
    for key,value,why in [("joint_release",True,"joint release"),("minimum_mm",0,"spacing witness")]:
        altered=deepcopy(board)
        altered["fit"][key]=value
        tests.append(must_reject(lambda:predicates(profile,dc_result,cv,altered),why))
    return tests


def seal(work,trial,dest):
    require(not dest.exists() and load(work/"plan.json")==workers()==load(trial/"completed.json")["workers"],
            "changed workers or occupied target")
    folder=work/MODEL
    physics=load(work/"physics.json")
    require(physics["sources"]==source_digest(folder)==load(trial/"completed.json")["source"],"source list")
    board=dict(release=False,designation="X5Bench",scope="Independent evaluation only",
               native=load(work/"checks.json"),artwork=physics["artwork"],
               package=load(work/"install.json"),fit=load(work/"fit.json"),
               observations={"deployment":"blocked","USB_fixture":"not connected","hardware":"unmeasured"})
    profile=load(work/"device/module.json")
    power,cv=load(trial/"power.json"),load(trial/"logic.json")
    predicates(profile,power,cv,board)
    witnesses=negative(profile,power,cv,board)
    copy_project(folder,dest/MODEL)
    copy_tree(work/"device",dest/"device")
    copy_tree(work/"packages",dest/"packages")
    fresh_copy(work/"models.json",dest/"packages/models.json")
    fresh_copy(work/"placements.json",dest/"packages/placements.json")
    checks=dest/"verification"
    dump(checks/"board.json",board)
    dump(checks/"faults.json",dict(negative=load(work/"faults.json"),witnesses=witnesses,
                                   runtime_crashes=load(work/"process-faults.json")))
    for name in ("power","section","usb","logic","tests"):
        fresh_copy(trial/(name+".json"),checks/(name+".json"))
    for name in ("copper","baseline"):
        row=load(work/(name+".json"))
        write(checks/(name+".json"),row)
    for name in ("rails","serial"):
        raw=trial/name
        for case in load(raw/"cases.json"):
            key=case["test"]
            f=raw/key/"circuit.cir"
            require(sha(f)==case["circuit"] and sha(raw/key/"vectors.json")==case["vectors_sha"],
                    "missing signal record")
            for mode in ["console","shared"]:
                require(set(load(raw/key/(mode+".json"))["status"])=={0},"ngspice process")
            fresh_copy(f,checks/"spice"/(key+".cir"))
    dump(dest/"manifest.json",dict(release=False,files=safety(dest),workers=workers(),environment=environment()))
    verify_set(dest)


def verify_set(dest):
    manifest=load(dest/"manifest.json")
    require(manifest["files"]==safety(dest) and manifest["workers"]==workers() and
            manifest["release"] is False, "unrecognized data or tool revision")
    f=dest/MODEL
    require(not (f/"checks").exists() and not any(f.glob("pdf-*")),"private diagnostic copies")
    checks=dest/"verification"
    read=lambda n:load(checks/(n+".json"))
    profile=load(dest/"device/module.json")
    board,power,cv=read("board"),read("power"),read("logic")
    predicates(profile,power,cv,board)
    require(negative(profile,power,cv,board)==read("faults")["witnesses"],"gate changes")
    actual,g,pads,traces=board_report(f,profile)
    require(json.loads(json.dumps(actual))==board["artwork"], "published artwork")
    lines=usb.geometry(pads,traces,g,profile,read("section"))
    require(json.loads(json.dumps(lines))==read("usb")["layout"], "pair not from board")
    pdf_readback(f/(MODEL+".pdf"),set(inventory(f/"wiring.xml")[0]))
    require(len(pdf_readback(f/"output/copper.pdf",[])["pages"])==5,"copper PDF")
    computed=dc.report(read("baseline"),read("copper"),profile["typical_W"])
    require(abs(power["ranking"]["peak_A"]-computed["ranking"]["peak_A"]) < 1e-9 and
            abs(computed["reference"]["peak_A"]-power["reference"]["peak_A"])<1e-9,
            "electrical trace")
    jobs=read("tests")
    require(len(jobs)==cv["count"]+len(read("usb")["model"]["trials"])+2,"solver record count")
    require({p.name:sha(p) for p in (checks/"spice").glob("*.cir")}==
            {q["test"]+".cir":q["circuit"] for q in jobs},"deck manifest")
    require(manifest["files"]==safety(dest), "verification altered project")
    print("validated",len(jobs),"SPICE cases",actual["active"],"active nets, review only",flush=True)


def reopen(dest,work):
    verify_set(dest)
    work.mkdir(parents=True,exist_ok=False)
    folder=work/MODEL
    for name in source_digest(dest/MODEL):
        fresh_copy(dest/MODEL/name,folder/name)
    copy_tree(dest/"packages",work/"packages")
    before=source_digest(folder)
    tests=diagnose(folder,save=False)
    require(before==source_digest(folder),"reopen changed sources")
    export(folder)
    profile=load(dest/"device/module.json")
    sourcing(create(profile),folder)
    orig=load(dest/"verification/board.json")
    actual,g,p,lines=board_report(folder,profile)
    require(json.loads(json.dumps(actual))==orig["artwork"] and tests==orig["native"], "changed board on reopen")
    require(inventory(folder/"wiring.xml")==inventory(dest/MODEL/"wiring.xml"), "reopened wiring")
    for file in ("order-review.csv","orientation-review.csv","fixture-additions.csv","connectivity.csv"):
        require(sha(folder/"output"/file)==sha(dest/MODEL/"output"/file), "BOM drift "+file)
    for name in ["X5Stack.FCStd","X5Stack.step"]:
        fresh_copy(dest/MODEL/"output"/name,folder/"output"/name)
    fc(work,"x5_measure.py",ROOT/"reference/official"/STEP,work/"fresh.json","--envelope",work/"box.json")
    fresh=capture(ROOT/"reference/official",work/"fresh.json")
    require(json.loads(json.dumps(fresh))==profile,"vendor input drift")
    fit=verify_fit(work,folder,dest/"device/module.json",actual,p,work/"packages/placements.json",work/"box.json",False)
    require(fit["fit"]==orig["fit"] and fit["package"]==orig["package"],"physical readback drift")
    cup=extract(create(fresh),g,p,actual["stack"])
    previous=control(work,fresh,folder,create(fresh),g,p,cup)
    calc=dc.report(previous,cup,profile["typical_W"])
    old=load(dest/"verification/power.json")
    require(abs(calc["ranking"]["peak_A"]-old["ranking"]["peak_A"])<1.e-8,"surface extraction differs")
    model=section()
    usbdata=usb.evaluate(work/"serial",usb.geometry(p,lines,g,fresh,model),model)
    checks=signal.evaluate(folder/"wiring.xml",cup,work/"rails")
    predicates(fresh,calc,checks,orig)
    require(usbdata["trials"]==load(dest/"verification/usb.json")["model"]["trials"],"link change")
    require(checks==load(dest/"verification/logic.json"),"simulation drift")
    require(faults(work,fresh)==load(dest/"verification/faults.json")["negative"],"fault diagnoses")
    require(before==source_digest(folder) and load(dest/"manifest.json")["files"]==safety(dest),"state modified")
    dump(work/"reopen.json",dict(assembly=fit["package"],jobs=checks["count"],active=actual["active"],
                                 reference=sha(dest/"manifest.json"),release=False))
    print("reopened board, assembly, copper network and both solvers",flush=True)


if __name__ == "__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("command",choices=["build","verify","reopen"])
    ap.add_argument("target",type=Path)
    ap.add_argument("--work",type=Path)
    a=ap.parse_args()
    if a.command=="verify":
        verify_set(a.target.resolve())
    else:
        require(a.work and not a.work.exists() and
                not a.work.resolve().is_relative_to(a.target.resolve()) and
                not a.target.resolve().is_relative_to(a.work.resolve()),"supply separate new work path")
        if a.command=="reopen":
            reopen(a.target.resolve(),a.work.resolve())
        else:
            require(not a.target.exists(),"fresh target required")
            w=a.work.resolve()
            native(w,ROOT/"reference/official")
            circuits(w,w/"trial")
            seal(w,w/"trial",a.target.resolve())
