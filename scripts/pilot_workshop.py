import argparse
import base64
import json
from pathlib import Path
import zlib

import numpy as np

from pilot_assembly import MODEL, ROOT, read, sha, evaluate
from pilot_retention_check import verify
from pilot_shake import validate

OUTPUT=ROOT/"docs/assets/beni-evidence/fixtures.js"


def preview(path,target):
    data=read(path)
    if data["source"]!=sha(target):
        raise ValueError(("viewer provenance",target))
    for row in data["components"]:
        mesh=row["mesh"]
        raw=zlib.decompress(base64.b64decode(mesh["data"]))
        if len(raw)!=12*(mesh["n"]+mesh["f"]) or mesh["f"]<1:
            raise ValueError("incomplete mesh")
        v=np.frombuffer(raw,dtype="<f4",count=3*mesh["n"]).reshape(-1,3)
        i=np.frombuffer(raw,dtype="<u4",offset=12*mesh["n"])
        if int(i.max())>=len(v) or not np.all(np.isfinite(v)):
            raise ValueError("index or coordinate")
        if not np.allclose([v.min(axis=0),v.max(axis=0)],row["box"],atol=.09,rtol=0):
            raise ValueError(("bad preview bounds",row["id"],row["box"],v.min(axis=0),v.max(axis=0)))
    return data


def build(gauges, hardware, folder):
    controls=read(folder/"access.json")
    retention=read(folder/"retention.json")
    forces=read(folder/"reactions.json")
    evaluate(controls)
    verify(retention)
    validate(forces)
    for k,h in forces["inputs"].items():
        if sha(folder.parent/k)!=h:
            raise ValueError("assembly chart out of date")
    shots={}
    for key,source in (("Insertion",gauges/"present.json"),("RoofFit",hardware/"roof_view.json"),
                       ("ServiceBezel",hardware/"bezel_view.json")):
        shots[key]=preview(source,folder/(key+".FCStd"))
    base=shots["Insertion"]["components"]
    hand={q["id"] for q in base if q["group"]=="hand"}
    if hand!={"Hand_thumb","Hand_index","Hand_palm"} or len(shots["RoofFit"]["components"])!=16:
        raise ValueError("missing mating parts")
    window=shots["ServiceBezel"]
    window["also"]=shots["Insertion"]["source"]
    window["components"]=[q for q in base if q["group"] in {"wall","board"}]+window["components"]
    probes=controls["paths"]["checks"]
    witness=dict(clearance=probes["P95_neck"]["min_gap_mm"], board=probes["cassette_late"]["clashes"][0]["volume_mm3"],
                 seat=probes["seat_before_cpu"]["min_gap_mm"], credit=controls["paths"]["hand"]["credit"],
                 source=controls["paths"]["hand"]["source"], clipped=probes["upper_pinched"]["clashes"][0]["volume_mm3"])
    b=forces["balance"]
    top=forces["top"]["trials"]
    jump=forces["knee"]["fine"]
    plate=forces["pack"]
    p=forces["stop"]["trials"]
    nominal=retention["locator"]["shell_corners"]
    calls=dict(studies=shots,witness=witness,normal=b["standard"],mounted=b["mounted"], camera=b["camera"],rig=b["bracket"],
               mass=b["pack"]["g"], axis=forces["whole"]["directions"],shift=forces["whole"]["rise_mm"],
               guard=forces["guards"],shake=plate["demand"],press=plate["displacement"],
               mount=[t["trace"] for t in top],moment=forces["whole"]["sweep"],
               first=nominal["vendor"],best=nominal["best"],slot_count=len(nominal["trials"]),
               limits=[dict(pressure=v["normals"][0]["pressure_MPa"],area=v["normals"][0]["area_mm2"],
                            cap=v["effective_limit_Nm"], overlap=v["max_overlap_mm3"]) for v in p],
               spring=jump,fixed=forces["fixed_track"]["records"][0])
    summary=folder/"payload/screen.json"
    if summary.is_file():
        from pilot_payload import validate as checked
        data=read(summary)
        checked(data)
        for k,h in data["inputs"].items():
            if sha(folder.parent/k)!=h:
                raise ValueError("outdated payload")
        calls["payload"]=dict(posture=data["posture"], cases={k: {i:t.get(i) for i in
                              ["converged","motion","verification","decision","reject","loads","trace","ceiling","half_grid","corners","samples","spec"]} for k,t in data["cases"].items()})
    return "window.BeniFixtures="+json.dumps(calls, ensure_ascii=False, allow_nan=False, separators=(",",":"))+"\n"


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("gauges",type=Path)
    cli.add_argument("hardware",type=Path)
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--output",type=Path,default=OUTPUT)
    args=cli.parse_args()
    data=build(args.gauges,args.hardware,MODEL/"assembly")
    if args.write:
        args.output.write_text(data,encoding="utf8",newline="\r\n")
    if args.output.read_text("utf8")!=data:
        raise ValueError("hand assembly preview not in sync")
    print("view data and printed values verified")


if __name__=="__main__":
    main()
