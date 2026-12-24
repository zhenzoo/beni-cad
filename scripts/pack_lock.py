import sys
import math
import numpy as np
import json
from pathlib import Path
import z3
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"cad"))
from pack_profile import *
from params import MATERIALS
WORK=ROOT/"deliveries/video1_frames/engineering"


def counter(rule,*terms):
    s=z3.Solver()
    s.add(*terms)
    s.add(rule)
    status=s.check()
    return dict(violation=str(status),example=str(s.model()) if status==z3.sat else None)


def run(job):
    p=WORK/job
    meta=json.loads((p/"assembly.json").read_text("utf8"))
    by={x["id"]:x for x in meta["parts"]}
    proof=json.loads((p/"fit_outer.json").read_text("utf8"))
    if meta["sha256"]!=proof["source"] or proof["hits"]:raise ValueError("No matched contact run")
    spring=by["Battery_Return_Spring_Left_1"]
    pars=spring["detail"]
    k=pars["wire"]
    mean=pars["mean"]
    free=pars["free_mm"]
    init=pars["installed_mm"]
    n=pars["turns"]
    mat=MATERIALS[spring["material_key"]]
    shear=mat["E_MPa"]/(2*(1+mat['nu']))
    rate=shear*k**4/(8.*mean**3*n)
    est=[]
    for r in np.arange(11)*.1:
        u=LATCH_TRAVEL*r
        length=init-u
        c=mean/k
        w=(4*c-1)/(4*c-4)+.615/c
        force=rate*(free-length)
        tau=8*force*mean/(math.pi*k**3)*w
        est.append(dict(stroke=u,length=length,force_one_N=force,two_paddles_N=4*force,estimated_peak_wire_MPa=tau))
    t=proof["tests"]
    if not t["locked_interference"]>t["half_pressed_interference"]>0==t["pressed_interference"]:raise ValueError("catch")
    if not 0<min(t["wrong_key_interference"],t["bad_plug_interference"]):raise ValueError("missing perturbation")
    if not len(t["blade_touch_mm"])==9 or max(t["blade_touch_mm"])>1.e-6:raise ValueError("blade")
    s,d,g,h=z3.Reals("travel_mm boss_offset_mm gate_offset_mm spring_length_error_mm")
    fixed=[d>=-.06,d<=.06,g>=-.06,g<=.06,h>=-.10,h<=.10]
    tests={
      "blocked_both_closed":counter(26.93+d-s<=25.46+g,*fixed,s>=0,s<=.86),
      "released_with_clearance":counter(26.93+d-s>=25.46+g,*fixed,s>=1.69,s<=1.75),
      "no_spring_bind":counter(init+h-s<=(n+1)*k,*fixed,s>=0,s<=1.75),
      "retains_preload":counter(init+h>=free,*fixed),
      "engagement_first":counter(46.14+d>=47.17+g,*fixed),
      "short_travel":counter(26.93+d-s>=25.46+g,*fixed,s==1.40),
      "loose_tooling":counter(26.93+d-s>=25.46+g,d==.18,g==-.15,s==1.72)}
    for name,r in tests.items():
        need="sat" if name in ("short_travel","loose_tooling") else "unsat"
        if r["violation"]!=need:raise RuntimeError((name,r))
    report=dict(source=meta["sha256"],assumptions="Axial blind insertion with two mirrored releases, gate and catch offsets ±0.06 mm, travel 1.72 ±0.03 mm and spring length ±0.1 mm are design scenarios. No tooling study, drop or fatigue qualification.",
      checks=tests,spring_N_mm=rate,spring=est,material=mat["std_name"],mean_pin_wipe_mm={"outer":49.41-46.14,"inner":49.41-47.17},
      blade_mm=.24,slot_open_mm=.17,effective_press_per_finger_mm=(.24-.17)/2,
      min_release_clearance_mm=25.46-.06-(26.93+.06-1.69))
    (p/"lock.json").write_text(json.dumps(report,indent=1,ensure_ascii=False),encoding="utf-8")
    print(rate,est[-1],tests,flush=True)


if __name__=="__main__":
    run(sys.argv[1])
