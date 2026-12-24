from drive_fit import sys,WORK
import assembly_sources as src
from assembly_sources import AS_BUILT,sha,get,dump
from pathlib import Path
import time,math,numpy as np

RUNS=[("sprint02",8.,1.3,"standard",None,2.91),("sprint19",8.,1.3,"standard",1.8,2.91),("rollin02",1.3,0.,"standard",None,1.05),("follow07",6.,0.,"standard",None,3.15),("sprint51",5.,0.,"offroad",None,2.55)]
JUMPS=["take20","eco05"]
CONTACTS=[("contact03u","unfold","standard"),("contact03b","right","standard"),("contact03c","right","offroad")]

def flight(name,initial):
    from flight_path import Route,Setup
    from trajectory_check import inspect
    info=get(initial/(name+".json"))
    rig=Setup(**info["spec"])
    task=Route(rig,None,info["tire"],info["goal"],info["initial"],1.7)
    task.build(electrical=True,target=True)
    seed=initial/name
    with np.load(seed.with_suffix(".npz")) as data:
        if not data["valid"] or task.touch!=data["landing"] or task.last!=data["liftoff"]:raise ValueError(name)
    if not task.solve(name,str(seed)):raise ValueError("solver "+name)
    report=inspect(name)
    if report["mesh"]!=report["source"] or report["source"]!=sha(AS_BUILT/"pieces.json"):raise ValueError("mass version")
    return dict(source=sha(initial/(name+".npz")),actual=sha(AS_BUILT/(name+"_trace.npz")))

def run(tags):
    t=time.monotonic()
    initial=src.TAPE
    src.TAPE=AS_BUILT
    from course_audit import report,reduce_parts
    from road_test import stretch
    from support_transfer import passage
    from turn_drive import steer
    p=get(AS_BUILT/"pieces.json")
    upright=get(AS_BUILT/"physical.json")
    if upright["sources"]!=p["inputs"]:raise ValueError("assembly version")
    for tire,v in upright["shots"].items():
        if abs(reduce_parts(tire)["total_kg"]-v["poses"]["upright"]["kg"])>1.e-9:raise ValueError("mass")
    record={}
    for tag in tags:
        if tag=="poses":
            for name,mode,tire in CONTACTS:passage(name,mode,tire)
            steer("bend02")
        if tag=="road":
            for job in RUNS:stretch(*job)
        if tag in JUMPS:record[tag]=flight(tag,initial)
        if tag=="audit":
            if get(AS_BUILT/"swing.json")["assembly"]!=p["inputs"]:raise ValueError("bearing revision")
            expected=[t[0] for t in CONTACTS+RUNS]+[n+"_trace" for n in JUMPS]
            report(expected)
            audit=get(AS_BUILT/"motion_audit.json")
            if audit["excluded"] or set(audit["run"])!=set(expected):raise ValueError(audit["excluded"])
            digests={k:sha(AS_BUILT/(k+".npz")) for k in expected+["bend02"]}
            dump(AS_BUILT/"trajectories.json",dict(files=digests,geometry=audit["sha256"],yaw=sha(AS_BUILT/"swing.json"),jump_seed={n:sha(initial/(n+".npz")) for n in JUMPS}))
        print(tag,round(time.monotonic()-t,2),flush=True)

if __name__=="__main__":run(sys.argv[1:] or ["poses","road",*JUMPS,"audit"])
