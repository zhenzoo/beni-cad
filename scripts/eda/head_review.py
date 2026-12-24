import argparse
from collections import Counter
from copy import deepcopy
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess

import sexpdata

from beni_stack import AT, CONTACT_KEYS, boards, trace_baseline
from coupon import ROOT, dump, require, sha, write
from editor_probe import isolated_config, measure
from head_check import audit_bare, body_clearance, compare_sheet, diagnostic_links, group, layers, one, readback, routes, verify_footprints
from head_layout import Layout
from head_spacing import solve, trial


COMPUTE = ROOT/"deliveries/prototype/compute"
EVIDENCE = COMPUTE/"original"
REVIEW = COMPUTE/"head-review"
SCOPE = "CAD reconstruction. Incomplete U1 interfaces. No production, power-on or fitted-part approval."


def read(path):
    return json.loads(path.read_bytes())


def manifest(folder):
    return {file.relative_to(folder).as_posix():sha(file) for file in sorted(folder.rglob("*"))
            if file.is_file() and not any(t in ("config","documents") or t.endswith("-repeat") for t in file.relative_to(folder).parts)
            and (file.suffix in (".kicad_pcb",".kicad_pro",".kicad_sch",".kicad_sym",".kicad_mod")
                                   or file.name in ("sym-lib-table","fp-lib-table"))}


def copy_project(source,destination):
    paths = manifest(source)
    require(len(paths)>6, "incomplete KiCad project")
    for rel in paths:
        target = destination/rel
        target.parent.mkdir(parents=True, exist_ok=True)
        require(not target.exists(), "new destination required")
        shutil.copyfile(source/rel,target)
    require(paths==manifest(destination),"project changed during copy")


def convert(cli,directory,name):
    parts = [name+".kicad_sch",name+".kicad_pcb","refill.json"]
    for args in (["sch","upgrade",parts[0]],
                 ["pcb","drc","--refill-zones","--save-board","--schematic-parity","--format","json",
                  "-o",parts[2],parts[1]]):
        files = {p:(directory/p).read_bytes() for p in manifest(directory)}
        for attempt in range(2):
            work = directory if not attempt else directory/(args[0]+"-convert-repeat")
            if attempt:
                work.mkdir()
                for rel,content in files.items():
                    path=work/rel
                    path.parent.mkdir(parents=True,exist_ok=True)
                    path.write_bytes(content)
                    require(path.read_bytes()==content,"restore conversion input")
            isolated_config(work/"config",server=False)
            env = dict(os.environ,KICAD_CONFIG_HOME=str(work/"config"),KICAD_DOCUMENTS_HOME=str(work/"documents"))
            proc = subprocess.run([cli,*args],cwd=work,env=env,timeout=120,capture_output=True,
                                  creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            if proc.returncode==0:
                if attempt:
                    for rel in parts[:1] if args[0]=="sch" else parts[1:]:
                        require((work/rel).stat().st_size>0,"empty conversion")
                        shutil.copyfile(work/rel,directory/rel)
                break
            dump(work/(args[0]+"-convert.exit.json"),dict(args=args,exit=proc.returncode))
            if attempt or os.name!="nt" or proc.returncode!=0xC0000409:
                proc.check_returncode()


def inputs():
    inputs = boards()
    raw = read(EVIDENCE/"stack.json")
    source = trace_baseline(inputs)
    require(all(json.loads(json.dumps(v))==raw[k] for k,v in source.items()),"revisit original evidence")
    with (EVIDENCE/"PF00024-02.csv").open(encoding="utf-8-sig") as f:
        candidates = list(csv.DictReader(f))
    require(Counter(p["row"] for p in candidates)=={"U":20,"L":20}
            and all(p[dk]=="" for dk in CONTACT_KEYS[6:] for p in candidates), "revisit measured camera sites")
    return inputs


def all_references(model):
    rows = []
    for raw,c in model.sources.items():
        pins = model.pins[raw]
        rows.append({"cad":model.name+"."+raw,"kicad":model.refs[raw],"package":c["pkg"],"value":c["label"],
                     "layer":model.layers[c["layer"]],"u_mm":c["u"],"v_mm":c["v"],"angle_deg":c["angle"],
                     "candidate_sites":sum(p["kind"]!="limit" for p in pins),
                     "boundary_nodes":sum(p["kind"]=="limit" for p in pins),
                     "evidence":" | ".join(sorted(set(p["basis"] for p in pins)))})
    return rows


def table(path,rows):
    require(rows,"missing report rows")
    with path.open("x",encoding="utf-8",newline="") as f:
        writer = csv.DictWriter(f,list(rows[0].keys()),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def open_pins(model):
    rows = []
    for p in model.data["pads"]:
        name = p["net"]
        if len(model.data["nets"][name]["endpoints"])!=1:
            continue
        require(name.startswith("OPEN_"), "unexpected single ended signal")
        func = p["function"]
        status = "candidate function"
        if func.startswith("NC") or func in ("DNU","DNC","RFU","RESV"):
            status = "reserved or unused on candidate"
        if func == "exposed paddle":
            status = "mechanical site only"
        rows.append(dict(board=model.name,net=name,ref=model.refs[p["ref"]],source_pin=p["pin"],
                         kicad_pin="EP" if func=="exposed paddle" else p["pin"],function=func,classification=status))
    return rows


def negative(label, task, rule):
    try:
        task()
    except ValueError as e:
        require(str(e).startswith(rule),f"wrong witness {label} {e}")
        return {"fault":label, "reason":str(e)}
    raise ValueError("undetected "+label)


def mutations(model,pcb,directory):
    issues = []
    tmp = deepcopy(pcb)
    row = group(tmp,"segment")[0]
    one(row,"start")[1] += .1
    require(row!=group(pcb,"segment")[0],"track perturbation")
    issues.append(negative("drift",lambda:routes(model,tmp),"track geometry"))
    tmp = deepcopy(pcb)
    tmp.remove(group(tmp,"via")[1])
    issues.append(negative("lost via",lambda:routes(model,tmp),"via geometry"))
    tmp = deepcopy(pcb)
    fp = next(q for q in group(tmp,"footprint") if any(r[1:3]==["Reference","U1"] for r in group(q,"property")))
    fp.append(sexpdata.loads('(pad "BND1" smd rect)'))
    issues.append(negative("fictional ball",lambda:verify_footprints(model,tmp),"invented U1 pads"))
    tmp = deepcopy(pcb)
    one(group(tmp,"gr_line")[0],"start")[1] += .01
    issues.append(negative("edge drift",lambda:verify_footprints(model,tmp),"edge contour"))
    tmp = deepcopy(pcb)
    poured = next(z for z in group(tmp,"zone") if group(z,"filled_polygon"))
    poured[:] = [q for q in poured if not isinstance(q,list) or str(q[0])!="filled_polygon"]
    issues.append(negative("lost copper plane",lambda:layers(model,tmp),"missing plane fill"))
    rows = (directory/"pins.d356").read_text("ascii").splitlines()
    n = next(i for i,t in enumerate(rows) if t.startswith("327") and t[20:26].strip().startswith("J") and t[27:31].strip()=="1")
    old = rows[n]
    rows[n] = old[:39]+("01" if old[39:41]!="01" else "12")+old[41:]
    issues.append(negative("wrong connector face",lambda:audit_bare(model,rows),"test-point side"))
    rows[n] = old[:42]+f"{int(old[42:49])+40:+07d}"+old[49:]
    issues.append(negative("connector moved by 0.1016 mm",lambda:audit_bare(model,rows),"test-point position"))
    return issues


def board_report(cli, model, folder):
    key = model.name
    b = model.data
    before = manifest(folder)
    status = measure(cli,folder,key,"U1")
    pcb = sexpdata.loads((folder/(key+".kicad_pcb")).read_text("utf8"))
    count = layers(model,pcb)
    holes = verify_footprints(model,pcb)
    endpoints = routes(model,pcb)
    diag = diagnostic_links(model,folder,endpoints)
    electrical = compare_sheet(model,folder/"readback.xml")
    pcb_nodes = readback(cli,model,folder)
    singles = open_pins(model)
    require(status["erc"]==dict(Counter("warning.isolated_pin_label" for s in singles)), "unexpected ERC")
    require(status["unconnected"]==0 and not status["parity"],"unmatched copper or missing footprint")
    require(manifest(folder)==before,"readback modified inputs")
    data = dict(name=key,centroid_mm=b["loc"],normal_axis=b["orient"],width_mm=b["width"],height_mm=b["height"],
                thickness_mm=b["thickness"],layers=count,holes=holes,parts=len(b["parts"]),body=body_clearance(model),
                fronts=sum(p["layer"]==0 for p in b["parts"]),backs=sum(p["layer"]!=0 for p in b["parts"]),
                parts_by_side={side:dict(Counter(p.get("device","other") for p in b["parts"] if model.layers[p["layer"]]==side))
                               for side in ("F.Cu","B.Cu")},logical_u1=len(model.pins["U1"]),single_net=len(singles),
                segments=len(group(pcb,"segment")),vias=len(group(pcb,"via")),shared=model.shared,**electrical,**pcb_nodes,
                issues={s:status[s] for s in ("erc","drc","unconnected","parity")},boundary_warnings=len(diag),
                source=sha(ROOT/"cad/mfg_parts/head"/(key+".json")),negative=mutations(model,pcb,folder))
    return data,singles,[dict(board=key,**d) for d in diag]


def exercise(cli, source, path):
    original, before = trial(source,0)
    stripped = Layout(source)
    stripped.bridge = False
    displaced, bad = trial(source,.25)
    checks = {}
    for variant,model in (("omitted_return",stripped), ("baseline",original), ("overshoot",displaced)):
        work = path/variant
        model.save(work)
        report = measure(cli,work,"CPU","U1",True)
        details = read(work/"drc.json")
        breaks = [[n["description"] for n in item["items"]] for item in details["unconnected_items"]]
        require(report["parity"]=={} and len(breaks)==report["unconnected"], "ambiguous parity")
        checks[variant] = {"breaks":sorted(sorted(t) for t in breaks),
                           "warnings":report["drc"],"body":body_clearance(model)}
    defect, = checks["omitted_return"]["breaks"]
    require(any("ANTB1" in item and "/GND" in item for item in defect),"antenna return not exercised")
    require(not checks["baseline"]["breaks"] and before["body"]==checks["baseline"]["body"],"baseline changed")
    require(all(any(ref in node for pair in checks["overshoot"]["breaks"] for node in pair)
                for ref in ("C362","C363")) and bad["body"]["min_mm"]<before["body"]["min_mm"],
            "overtravel must affect both capacitors and a neighbour")
    return checks


def verify(cli, source, dest):
    versions = subprocess.run([cli,"version"],capture_output=True,text=True,check=True)
    version = versions.stdout.strip()
    require(version.startswith("10."),"KiCad 10 required")
    packages = inputs()
    selected,spacing = solve(packages["CPU"])
    run = dest/"work"
    part_rows,isolated,alerts = [],[],[]
    report = {"scope":SCOPE,"release":False,"hardware_measured":False,"kicad":version,"cards":{},"spacing":spacing}
    deliver = dest/"head-review"
    deliver.mkdir(parents=True,exist_ok=False)
    for k,b in packages.items():
        model = selected if k=="CPU" else Layout(b)
        path = run/k
        model.save(path)
        if source is not None:
            path = run/("published_"+k)
            copy_project(source/k,path)
        else:
            convert(cli,path,k)
        summary,loose,boundary = board_report(cli,model,path)
        report["cards"][k] = summary
        part_rows.extend(all_references(model))
        isolated.extend(loose)
        alerts.extend(boundary)
        copy_project(path,deliver/k)
        print(k,summary["named"],summary["pads"],summary["issues"],flush=True)
    report["trials"] = exercise(cli,packages["CPU"],run/"trials")
    measured = {k:report["cards"][k]["issues"] for k in AT}
    require(all(not q["unconnected"] and not q["parity"] for q in measured.values()),"unresolved transfer")
    require(report["cards"]["CPU"]["body"]==spacing["selected"]["body"],"spacing drift")
    report["restarts"] = [json.loads(path.read_bytes()) for path in sorted(run.rglob("*.exit.json"))]
    report["files"] = manifest(deliver)
    dump(deliver/"audit.json",report)
    table(deliver/"placements.csv",part_rows)
    table(deliver/"single-endpoints.csv",isolated)
    table(deliver/"boundary-warnings.csv",alerts)
    if source is not None and (source/"audit.json").exists():
        old = read(source/"audit.json")
        for name in ("files","release","hardware_measured","cards","spacing","trials"):
            require(report[name]==old[name],"published summary changed "+name)
        for name in ("placements.csv","single-endpoints.csv","boundary-warnings.csv"):
            require(sha(deliver/name)==sha(source/name),"published table drift "+name)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli",default=os.getenv("KICAD_CLI") or shutil.which("kicad-cli"))
    parser.add_argument("--build",action="store_true")
    parser.add_argument("--out",required=True,type=Path)
    args = parser.parse_args()
    require(args.cli and Path(args.cli).is_file(),"KICAD_CLI must resolve to kicad-cli")
    out = args.out.resolve()
    require(not out.exists(),"use a new output directory")
    result = verify(Path(args.cli).resolve(),None if args.build else REVIEW,out)
    print(json.dumps({"projects":list(result["cards"]),"kicad":result["kicad"],"scope":result["scope"]}))


if __name__=="__main__":
    main()
