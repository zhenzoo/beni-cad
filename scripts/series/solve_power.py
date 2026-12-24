import sys
import os
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from stage_mesh import ROOT,WORK,ensure,read,digest
from archive_battery import HISTORY
import pack_solver as circuit
import pack_lock
from params import MATERIALS


def travel(now):
    material=next(k for k,v in MATERIALS.items() if v["std_name"]==now["lock"]["material"])
    spr=dict(id="Battery_Return_Spring_Left_1",material_key=material,detail=now["spring"])
    test=dict(parts=[spr],sha256=now["revision"])
    with TemporaryDirectory(dir=WORK) as tmp:
        parent=pack_lock.WORK
        try:
            pack_lock.WORK=Path(tmp)
            (Path(tmp)/"assembly.json").write_text(json.dumps(test),"utf-8")
            (Path(tmp)/"fit_outer.json").write_text(json.dumps(now["fit_outer"]),"utf-8")
            pack_lock.run(".")
            out=read(Path(tmp)/"lock.json")
        finally:
            pack_lock.WORK=parent
    prev=now["lock"]
    for k in ("spring","spring_N_mm","min_release_clearance_mm"):
        ensure(out[k]==prev[k],k)
    for k,v in out["checks"].items():
        ensure(v["violation"]==prev["checks"][k]["violation"],k)
    return out


def solve(dest):
    with np.load(HISTORY) as z:
        now=json.loads(str(z["meta"]))["9"]
    locks=travel(now)
    sch=now["schematic"]
    ensure(sch["layout_sha256"]==digest(circuit.FILE),"board revision")
    board=read(circuit.FILE)
    m=circuit.recover(board["copper"])
    ensure(not circuit.make_graph(m,board) and not circuit.board_logic(board),"island")
    missing=deepcopy(board)
    missing["vias"]=[p for p in board["vias"] if p["net"]!="MC"]
    opens=[q for q in circuit.make_graph(m,missing) if q[:2]==("open","MC")]
    ensure(json.loads(json.dumps(opens))==sch["missing_plating"] and len(opens)>0,"broken via")
    ref=now["dc_timing"]
    timing=circuit.timing()
    for name in ("normal","counter_clock","counter_cap"):
        ensure(timing[name]["prohibited"]==ref["timing"][name]["prohibited"],name)
    raw={}
    grids=[]
    def fields(frame,event,arg):
        if event!="return" or frame.f_code is not circuit.estimate.__code__:
            return
        d=frame.f_locals
        if d["net"]!="PLUS" or d["h"]!=.094:
            return
        ids=d["ids"]
        selected=np.where(ids>=0)
        live=d["cc"][ids[selected]]==d["cc"][d["a"][0]]
        layer,row,col=(x[live] for x in selected)
        voltage=d["v"][ids[layer,row,col]]
        norm=voltage*8000./d["amps"]
        ensure(min(voltage)>-1.e-8 and max(voltage)<1.+1.e-8 and np.ptp(voltage)>.9999,"potential")
        raw["plus"]=np.stack((layer,d["xgrid"][col],d["ygrid"][row],norm),axis=1).astype(np.float32)
    for i,h in enumerate((.124,.094)):
        observer=sys.getprofile()
        try:
            sys.setprofile(fields)
            nets={k:circuit.estimate(board,m,k,h) for k in circuit.PADS}
        finally:
            sys.setprofile(observer)
        total=sum(u["milliohm"] for u in nets.values())
        grids.append(dict(pitch_mm=h,domains=nets,series_mohm=total))
        for k,net in nets.items():
            old=ref["grids"][i]["domains"][k]
            ensure(np.isclose(net["milliohm"],old["milliohm"],rtol=1.e-6) and net["nodes"]==old["nodes"],k)
        print(h,total,flush=True)
    error=abs(grids[0]["series_mohm"]/total-1.)
    ensure(error<.03 and np.isclose(error,ref["series_relative_change"]),"mesh")
    model=circuit.estimate_power(now["wire"],total)
    ensure(np.isclose(model["modeled_sum_mohm"],ref["power"]["modeled_sum_mohm"]),"power")
    power=next(row for row in model["cases"] if row["load_A"]==8.)
    ensure(np.isclose(raw["plus"][:,3].max(),8.*nets["PLUS"]["milliohm"]),"units")
    out=dict(cad=digest(HISTORY),layout=sch["layout_sha256"],release=locks,timing=timing,unplugged=opens,
             grid=grids,relative_change=error,model=model,at_8A=power,plus_mV=float(raw["plus"][:,3].max()),
             planes=np.bincount(raw["plus"][:,0].astype(int),minlength=6).tolist())
    with dest.open("xb") as fp:
        np.savez_compressed(fp,summary=np.array(json.dumps(out)),**raw)
    print(out["planes"],out["plus_mV"],power,flush=True)


if __name__=="__main__":
    solve(Path(sys.argv[1]) if len(sys.argv)>1 else WORK/"battery-power.npz")
