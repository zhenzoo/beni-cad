from drive_fit import WORK,sys
from assembly_sources import *
import voice_digital,voice_aperture,voice_monitor,voice_line,prime_probe
def live():
    items,docs,_=installed()
    version={k:v["sha256"] for k,v in docs.items()}
    pairs=get(AS_BUILT/"fit02"/"summary.json")
    native=get(AS_BUILT/"brep02"/"native.json")
    if pairs["model"]!=version or native["source"]!=version:raise ValueError("revision")
    if native["scan"]!=sha(AS_BUILT/"fit02"/"summary.json"):raise ValueError("fit changed")
    pending={tuple(x[:2]) for x in pairs["contacts"]+pairs["unknown"]}
    seen={tuple(x["nodes"]) for x in native["results"]}
    if seen!=pending or len(native["results"])!=len(pending):raise AssertionError("unread")
    checks=dict(hits=[r["nodes"] for r in native["results"] if r.get("mm3",0)>.00001],invalid=[k for k,(_,r) in items.items() if not r["valid"]],unresolved=[r["nodes"] for r in native["results"] if "mm3" not in r],unknown=sorted(pending-seen),digests=version)
    if any(checks[k] for k in ("hits","invalid","unresolved","unknown")):raise ValueError("geometry",checks["hits"][:6])
    return items,checks
def hearing():
    items,checks=live()
    ear="ears05"
    side={}
    for job,r,v,i,b in meshes(items,keep=lambda k,j,r:r["top_module"]=="Mod_05_Head_Gimbal_Module"):
        if v[:,2].max()<61.:continue
        side[r["id"]]=(v,i,r)
    voice_aperture.test(ear,(side,checks["digests"]),AS_BUILT)
    name=AS_BUILT.name
    voice_line.survey(name)
    voice_digital.main(name,"nest03",name)
    voice_monitor.mechanics("voice04",name,"nest03","cap03",checks)
def optics():
    items,checks=live()
    jobs=["cap03","visor03","nest03","ears05","roof04","iris01"]
    for j in ["lens05",*jobs]:
        src=get(WORK/j/"assembly.json")
        different=[r["id"] for r in src["parts"] if items[r["id"]][0]!=j and (j!="nest03" or r["id"].startswith("PCB_Sensor")) and (r["id"],j,items[r["id"]][0])!=("Head_Cowl_Dorsal","cap03","iris01")]
        if different:raise ValueError(("changed optic",different))
    prime_probe.probe("lens05",jobs,AS_BUILT,{k:j for k,(j,r) in items.items()})
if __name__=="__main__":
    if sys.argv[1]=="optics":optics()
    else:hearing()
