from feature_load_path import AS_BUILT,ROOT,sha,get,dump,identify,np,Path
from trajectory_check import pack,integral
import sys
from copy import deepcopy

def read(name):
    trace=AS_BUILT/(name+"_trace.npz")
    cfg=get(AS_BUILT/(name+".json"))
    report=get(AS_BUILT/(name+"_trace.json"))
    if cfg["source"]!=report["source"] or cfg["source"]!=sha(AS_BUILT/"pieces.json"):raise ValueError(name)
    if name!=report["case"] or abs(cfg["kg"]-report["mass"])>1.e-8:raise ValueError("wrong trajectory")
    with np.load(trace,allow_pickle=False) as d:
        v,tau,t,ref=[d[k] for k in ("rate","tau","t","I")]
    if len(t)!=len(ref) or len(tau.T)!=len(t) or len(v.T)!=len(t) or np.any(np.diff(t)<=0):raise ValueError("incomplete track")
    result=dict(trace=sha(trace),case=name,hz=report["hz"],mass_kg=report["mass"],height_m=report["motion"]["height_m"],samples=len(t),cases=[])
    for label,kwargs in [
        ("recorded",{}),
        ("winding_65",dict(temp=65.)),
        ("cell_21",dict(cell=.021)),
        ("both",dict(temp=65.,cell=.021)),
        ("reduced_ocv",dict(temp=65.,cell=.021,voltage=14.4)),
        ("common",dict(temp=45.,cell=.017,voltage=15.95,field=.82,load=10.)),
    ]:
        entry=deepcopy(cfg)
        entry["spec"].update(kwargs)
        e,raw=pack(v,tau,entry)
        rec=dict(assumption=label,spec=entry["spec"],recalculated=e)
        if e["known"]:
            amps=raw["I"]
            if not np.isfinite(amps).all():raise ValueError("current")
            if label=="recorded":
                rec["deviation_A"]=np.max(abs(amps-ref))
                if rec["deviation_A"]>1.e-7 or abs(e["peak_A"]-report["electrical"]["peak_A"])>1.e-7:raise ValueError("trace changed")
            rec.update(peak_time_s=t[amps.argmax()],above15_ms=1000*integral((amps>15.).astype(float),t),margin_A=15-e["peak_A"],rms_A=np.sqrt(integral(amps**2,t)/t[-1]))
        updated=deepcopy(report)
        updated["electrical"]=e
        rec["violations"]=identify(updated,round(result["height_m"],3))
        print(name,label,e.get("peak_A"),rec.get("above15_ms"),rec["violations"],flush=True)
        result["cases"].append(rec)
    return result

def run(names):
    check=[read(name) for name in names]
    if len(set(round(r["mass_kg"],5) for r in check))!=1:raise ValueError("different mass")
    bad=deepcopy(get(AS_BUILT/"eco05_trace.json"))
    bad["electrical"]["design_A"]=bad["electrical"]["peak_A"]-.01
    if "trial_cap" not in identify(bad,.20):raise ValueError("trial current mutation")
    bad=deepcopy(get(AS_BUILT/"eco05_trace.json"))
    bad["electrical"]["peak_A"]=15.01
    if "bus" not in identify(bad,.20):raise ValueError("design current mutation")
    dump(AS_BUILT/"supply_window.json",dict(inputs={f:sha(ROOT/"scripts"/f) for f in ["trajectory_check.py","drive_limits.py","feature_load_path.py",Path(__file__).name]},traces=check))
def publish():
    study=AS_BUILT/"supply_window.json"
    results=get(study)
    for key,code in results["inputs"].items():
        if code!=sha(ROOT/"scripts"/key):raise ValueError(key)
    current=get(ROOT/"web/assets/models/parts_manifest.json")
    profiles=current["power"]["profile"]
    selected={}
    for item in results["traces"]:
        key=item["case"]+"_trace"
        if key not in ("eco05_trace","take20_trace"):continue
        if item["trace"]!=sha(AS_BUILT/(key+".npz")):raise ValueError(key)
        if abs(current["cad_mass_std_wheels_g"]-item["mass_kg"]*1000)>.01:raise ValueError("weight")
        points=[]
        for row in item["cases"]:
            if row["assumption"] not in ("recorded","both","reduced_ocv"):continue
            e=row["recalculated"]
            s=row["spec"]
            if row["assumption"]=="recorded" and abs(profiles[key]["peak_A"]-e["peak_A"])>1.e-6:raise ValueError("reference")
            points.append(dict(condition=row["assumption"],ocv=s["voltage"],coil_C=s["temp"],cell_mohm=s["cell"]*1000,aux_W=s["load"],field_T=s["field"],peak_A=e.get("peak_A"),over15_ms=row.get("above15_ms"),issues=row["violations"]))
        selected[key]=dict(samples=item["samples"],hz=item["hz"],digest=item["trace"],points=points)
    if len(selected)!=2:raise ValueError("missing jump")
    dump(ROOT/"web/assets/models/jump_power.json",dict(cad=current["sources"]["cad"],study=sha(study),profiles=selected))
if __name__=="__main__":
    args=[x for x in sys.argv[1:] if x!="--publish"]
    run(args or ["eco05","retime02","take20","retime03"])
    if "--publish" in sys.argv:publish()
