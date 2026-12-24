import argparse
from collections import Counter
from contextlib import contextmanager
import json
from copy import deepcopy
import math
import os
from pathlib import Path
import shutil
import subprocess

import sexpdata

from coupon import ROOT, dump, require, sha
from editor_probe import measure, reasons
from head_check import field, group, one, routes
from head_geometry import RING, VIA_CLEAR, TOL, choose, inspect_board
from head_layout import Layout
from head_hdi import exercise as hdi_exercise
from head_review import REVIEW, board_report, convert, copy_project, inputs, manifest, negative, read
from head_spacing import solve


ROUTING = REVIEW.parent/"head-routing"
TOOL = ROOT/"scripts/head_escape.cpp"
TARGET = "Sensor"
VIA_DIAMETER = .228
ROUTER_SPACE = .153
STUDY_WIDTH = .077
PITCH_SHIFT = .05
HDI = "https://jlcpcb.com/pcb-fabrication/hdi-pcb"


def remeasure(cli,dest,label):
    folder = dest/label
    copy_project(REVIEW/TARGET,folder)
    file = folder/(TARGET+".kicad_pcb")
    before = sha(file)
    tree = sexpdata.loads(file.read_text("utf8"))
    track = [t for t in group(tree,"segment") if field(t,"net") in ("/CLK+","/CLK-")]
    holes = [v for v in group(tree,"via") if str(field(v,"filling"))=="yes"]
    require(len(track)>1 and holes,"case coverage")
    changed = {}
    if label in ("thin","wide","crowded"):
        for t in track:
            row = one(t,"width")
            val = dict(thin=.04,wide=.16,crowded=.32)[label]
            require(row[1]!=val, "wire unchanged")
            row[1] = val
            changed[field(t,"uuid")] = dict(width_mm=val,net=field(t,"net"))
    elif label=="pads":
        for v in holes:
            row = one(v,"size")
            require(row[1]<VIA_DIAMETER, "unchanged via")
            row[1] = VIA_DIAMETER
            changed[field(v,"uuid")] = dict(diameter_mm=row[1],net=field(v,"net"))
    else:
        require(label in ("nominal","restored"), "unsupported case")
    if changed:
        file.write_text(sexpdata.dumps(tree),encoding="utf-8")
    require((before!=sha(file))==bool(changed), "fixture unchanged")
    observed = measure(cli,folder,TARGET,"U1",True,all_tracks=True)
    result = read(folder/"drc.json")
    violations = [v for v in result["violations"] if v["severity"]=="error"]
    touched = {a["uuid"] for v in violations for a in v["items"]}
    require(not observed["erc"] and not observed["parity"] and not observed["unconnected"], "connectivity moved")
    if label=="thin":
        require(touched==set(changed) and all(v["type"]=="track_width" for v in violations),
                "wrong track or wrong width rejection")
    elif label in ("crowded","pads"):
        require(touched.intersection(changed) and any(v["type"]=="clearance" for v in violations),"missed collision")
        require(all(any(a["uuid"] in changed for a in v["items"]) for v in violations),"other collision")
    else:
        require(not violations,"unexpected DRC errors "+label)
    recorded = dict(diagnostics=reasons(result["violations"]),unconnected=observed["unconnected"],
                    parity=observed["parity"],modified=len(changed),errors=len(violations),
                    witnesses=sorted(violations,key=lambda v:(v["type"],v["description"],str(v["items"])))[:3])
    if label in ("nominal","thin","wide","crowded","restored"):
        recorded["width_mm"]=field(track[0],"width")
    return recorded


@contextmanager
def router_setup(folder,width,space):
    import head_route as hr
    params = dict(SOURCE=folder,OUT=folder,VIA=VIA_DIAMETER,WIDTH=width,CLEAR=space)
    existing = {k:getattr(hr,k) for k in params}
    try:
        for k,v in params.items():
            setattr(hr,k,v)
        yield hr
    finally:
        for k,v in existing.items():
            setattr(hr,k,v)


def compile_router(folder):
    compiler = shutil.which("g++")
    require(compiler,"g++ needed to rebuild changed routes")
    exe = folder/"head_escape.exe"
    subprocess.run([compiler,"-O3","-std=c++17",TOOL,"-o",exe],check=True,timeout=120)
    require(exe.is_file(),"router missing")
    print(subprocess.check_output([compiler,"--version"],text=True).splitlines()[0],flush=True)


def rebuild(b,folder,width=STUDY_WIDTH,space=ROUTER_SPACE,protect=True):
    import head_copper as copper
    trial = deepcopy(b)
    for key in ("routes","vias","matched","copper","copper_report"):
        trial.pop(key,None)
    front = list(b["front"])
    counts = []
    with router_setup(folder,width,space) as hr:
        for _ in range(3):
            _,_,seq,_ = hr.problem(trial,front,protect)
            bad = hr.copper_paths(trial,front,protect)
            counts.append(dict(connections=len(seq),misses=len(bad),failed=bad))
            if not bad:
                break
            high = list(dict.fromkeys(q["net"] for q in bad))
            if all(n in front for n in high):
                break
            front = list(dict.fromkeys(high+front))
        if not bad:
            copper.tuning(trial)
    if bad:
        return None,counts
    result = {key:trial[key] for key in ("routes","vias","matched","front")}
    return result,counts


def shift_clock(trace,shift):
    require(0<=shift<=.1, "unbounded clock move")
    if not shift:
        return
    chosen, = [t for t in trace["routes"] if t["net"]=="CLK-"]
    a,b,c = chosen["pts"]
    require(chosen["layer"]==0 and b[0]==c[0] and b[0]>a[0] and c[1]>b[1]
            and abs((b[0]-a[0])-(b[1]-a[1]))<TOL,"clock candidate no longer applies")
    old = math.dist(a,b)+math.dist(b,c)
    line = [a,[round(b[0]-shift,6),round(b[1]-shift,6)],[round(c[0]-shift,6),round(c[1]-shift,6)],c]
    require(abs(old-sum(math.dist(p,q) for p,q in zip(line,line[1:])))<TOL,"changed copper length")
    chosen["pts"]=line


def design(model,proposal,shift):
    b = deepcopy(model.data)
    for key in ("copper","copper_report"):
        b.pop(key,None)
    b.update(deepcopy(proposal))
    shift_clock(b,shift)
    b["nets"]={k:dict(endpoints=v["endpoints"]) for k,v in b["nets"].items()}
    return Layout(b)


def native(cli,folder,model):
    path = model.save(folder)
    settings = read(path)
    rules = settings["board"]["design_settings"]["rules"]
    rules.update(min_track_width=RING,min_clearance=RING,min_via_annular_width=RING,
                 min_via_diameter=round(.075+2*RING,6))
    settings["net_settings"]["classes"][0].update(clearance=RING,track_width=STUDY_WIDTH)
    dump(path,settings)
    convert(cli,folder,model.name)
    report = read(folder/"refill.json")
    return dict(errors=dict(Counter(v["type"] for v in report["violations"] if v["severity"]=="error")),
                warnings=reasons([v for v in report["violations"] if v["severity"]=="warning"]),
                open_items=len(report["unconnected_items"]),parity=len(report["schematic_parity"]))


def candidate(cli,directory,model):
    check = native(cli,directory,model)
    data,issues = inspect_board(directory,model)
    require(not check["open_items"] and not check["parity"] and not check["errors"],"candidate changed connectivity")
    require(not data["undersize_rings"] and not data["thin_segments"],"rule profile ineffective")
    return data,issues,check


def ensure_consistent(d,old):
    for k in ("centroid_mm","normal_axis","width_mm","height_mm","thickness_mm","layers","holes","parts",
              "body","fronts","backs","logical_u1","single_net","terminals","named","pads","boundary_warnings"):
        require(d[k]==old[k],"changed non-routing datum "+k)
    require(d["issues"]==old["issues"],"new warnings")


def summary(rule):
    active = [e for e in rule["layers"].values() if e["tracks"]]
    return dict(segments=sum(t["tracks"] for t in active),vias=sum(h["count"] for h in rule["hole_classes"]),
                min_track_gap_mm=min(t["track_to_track"]["mm"] for t in active if t["track_to_track"]),
                min_via_track_mm=min(t["via_to_track"]["mm"] for t in active if t["via_to_track"]),
                via_track_events=rule["via_track_events"],narrow=rule["thin_segments"],
                rings=rule["undersize_rings"],width_mm=rule["minimum_width_mm"])


def stable_board(path):
    pcb=sexpdata.loads(path.read_text("utf8"))
    ids=set()
    for fp in group(pcb,"footprint"):
        for child in fp[1:]:
            if not isinstance(child,list):
                continue
            kind=str(child[0])
            if kind=="pad" and str(child[2])=="np_thru_hole" and not child[1]:
                require(not group(child,"net"),"mounting hole net")
            elif kind not in ("property","fp_circle","fp_rect","fp_text","fp_poly"):
                continue
            key=one(child,"uuid")
            require(isinstance(key[1],str) and key[1] and key[1] not in ids,"invalid child id")
            ids.add(key[1])
            key[1]="generated"
    import re
    seen=Counter(re.findall(r'"([a-f0-9-]{36})"',path.read_text("utf8")))
    require(ids and all(seen[k]==1 for k in ids),"referenced child id")
    return pcb


def compare_files(saved,produced,folder):
    a,b=saved["files"],produced["files"]
    require(manifest(ROUTING/TARGET)==a,"committed files changed")
    board=TARGET+".kicad_pcb"
    require(set(a)==set(b) and all(a[k]==b[k] for k in a if k!=board),"published support files changed")
    require(stable_board(ROUTING/TARGET/board)==stable_board(folder/board),"regenerated copper or geometry drift")
    require({k:v for k,v in saved.items() if k!="files"}==
            json.loads(json.dumps({k:v for k,v in produced.items() if k!="files"})), "review changed since publication")


def run(cli,dest,build,extended):
    src = inputs()
    models = {k:solve(b)[0] if k=="CPU" else Layout(b) for k,b in src.items()}
    old = read(REVIEW/"audit.json")
    require(manifest(REVIEW)==old["files"], "review source changed")
    result = dict(release=False,physical_test=False,fabricator_approved=False,kicad=old["kicad"],
                  scope="CAD hypotheses. Copper-centre lengths. No U1 ball map, approved stack or JF pinout.",
                  hdi=dict(reference=HDI,standard_line_space_mm=RING,annulus_mm=RING,via_to_trace_screen_mm=VIA_CLEAR,
                           interpretation="Conservative copper edge to different-net trace edge. Vendor review required.",
                           router_space_mm=ROUTER_SPACE,laser_drill_mm=.075,capture_mm=VIA_DIAMETER),
                  baseline={},tests={},candidates={},attempts={})
    require(subprocess.check_output([cli,"version"],text=True).strip()==old["kicad"],"KiCad version drift")
    work = dest/"work"
    out = dest/"head-routing"
    work.mkdir(parents=True)
    out.mkdir()
    for k,m in models.items():
        base,rows = inspect_board(REVIEW/k,m)
        require(rows and base["thin_segments"] and base["undersize_rings"], "expected older artwork constraints")
        result["baseline"][k]=base
        dump(work/(k+"-clearance.json"),rows)
        print(k,summary(base),flush=True)
    for label in ("nominal","thin","wide","crowded","pads","restored"):
        result["tests"][label]=remeasure(cli,work,label)
    require(result["tests"]["restored"]==result["tests"]["nominal"], "restoration failed")
    model = models[TARGET]
    if build:
        compile_router(work)
        for label,width,guard in (("return_ignored",.079,False),("protected",.079,True),("refine",STUDY_WIDTH,True)):
            proposal,turns = rebuild(model.data,work,width,protect=guard)
            require(proposal is not None,"unrouted "+label)
            result["attempts"][label]=turns
            dump(work/(label+".json"),proposal)
        for k in (("CPU","ISP") if extended else ()):
            trial,turns = rebuild(models[k].data,work,.079,.077,False)
            result["attempts"][k]=turns
            if trial is not None:
                dump(work/(k+"-unverified.json"),trial)
    else:
        saved = read(ROUTING/"routing.json")
        result["attempts"]=saved["attempts"]
    seeds,ready = {},{}
    cases = (("return_ignored","return_ignored",0.),("protected","protected",0.),
             ("refine","refine",0.),("shift_50","refine",PITCH_SHIFT),("other","refine",.1))
    for label,seed,shift in cases:
        if seed not in seeds:
            seeds[seed]=read(work/(seed+".json")) if build else read(ROUTING/"seeds"/(seed+".json"))
            dump(out/"seeds"/(seed+".json"),seeds[seed])
        variant = design(model,seeds[seed],shift)
        folder=work/label
        data,issues,check = candidate(cli,folder,variant)
        row = dict(**summary(data),drc=check,move_mm=shift,parallel=data["parallel"],witness=data["closest_event"])
        result["candidates"][label]=row
        print(label,row["segments"],row["min_via_track_mm"],row["via_track_events"],flush=True)
        if label=="return_ignored":
            require(issues and any(w["track_net"]=="RST_N" and w["via_net"]=="GND" for w in issues),
                    "missing GND clearance witness")
        else:
            require(not issues,"via-to-track conflict "+label)
        ready[label]=(variant,folder,data)
    winner,evaluation=choose(result["candidates"],result["baseline"][TARGET]["stack"])
    require(evaluation["return_ignored"].get("veto")=="fabrication screen","unsafe return path ranked")
    variant,folder,data=ready[winner]
    result["candidates"]["selected"]=result["candidates"].pop(winner)
    dump(work/"selection.json",dict(winner=winner,rankings=evaluation))
    print("Using",winner,evaluation[winner],flush=True)
    summary_data,_,boundary=board_report(cli,variant,folder)
    ensure_consistent(summary_data,old["cards"][TARGET])
    final,stacked,validation=hdi_exercise(cli,work,out/TARGET,variant,native)
    require(final["pairs"][0]["skew_mm"]<=1e-5 and final["parallel"]==data["parallel"],"stack changed clock")
    result.update(selected=final,planar=data,planar_checks=summary_data,boundary=boundary,
                  hdi_trials=stacked,checks=validation)
    board_file=REVIEW/TARGET/(TARGET+".kicad_pcb")
    wrong = sexpdata.loads(board_file.read_text("utf8"))
    segment = next(t for t in group(wrong,"segment") if field(t,"net")=="/CLK+")
    require(field(segment,"layer")=="F.Cu","wrong original layer")
    one(segment,"layer")[1]="In2.Cu"
    result["wrong_layer"]=negative("clock moved to In2",lambda:routes(model,wrong),"track geometry")
    require(manifest(REVIEW)==old["files"],"original review changed")
    result["files"]=manifest(out/TARGET)
    result["sources"]={p.name:sha(p) for p in (TOOL,ROOT/"scripts/head_route.py",ROOT/"scripts/head_copper.py")}
    if not build:
        compare_files(saved,result,out/TARGET)
    dump(out/"routing.json",result)
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--cli",default=os.environ.get("KICAD_CLI") or shutil.which("kicad-cli"))
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--build",action="store_true")
    p.add_argument("--extended",action="store_true")
    args=p.parse_args()
    require(args.cli and Path(args.cli).is_file(),"set KICAD_CLI")
    require(args.build or not args.extended,"extended requires build")
    require(not args.out.exists(),"use a new directory")
    run(Path(args.cli).resolve(),args.out.resolve(),args.build,args.extended)


if __name__=="__main__":
    main()
