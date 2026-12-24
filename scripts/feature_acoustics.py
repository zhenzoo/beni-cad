from pathlib import Path
import sys,shutil
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"cad")]
from assembly_sources import AS_BUILT,WORK,get,dump,sha,np
from beni_audio import capture,FS
import voice_field,runner_clock
import json,math

BASE=AS_BUILT/"feature/field"
def register():
    BASE.mkdir(parents=True,exist_ok=True)
    audit=get(AS_BUILT/"capture.json")
    src=AS_BUILT
    pose=get(AS_BUILT/"studio02/catalog.json")["pose"]
    z=pose["global_mm"]["Beni_Root"][2][3]
    centers=np.asarray(audit["input"]["base_mm"])
    world=centers.copy()
    world[:,2]+=z
    print("inlets",world[:,2],flush=True)
    for k,v in audit["origins"].items():
        if sha(src/k)!=v:raise ValueError(k)
        shutil.copyfile(src/k,BASE/k)
    response=src/"response.npz"
    shutil.copyfile(response,BASE/response.name)
    if sha(BASE/response.name)!=sha(response):raise ValueError("port response")
    voice_field.main(BASE.relative_to(WORK),6,top=z*.001)
    check=get(BASE/"capture.json")
    if abs(check["input"]["reference_z_m"]*1000.-z)>1.e-8:raise ValueError("head height")
    if check["codec"]["file_sha"]==audit["codec"]["file_sha"]:raise ValueError("stale capture")
    pcm,info=capture(6*FS,BASE)
    events,notes=runner_clock.sounded(BASE)
    old=get(WORK/"ears03/story/run.json")
    print("capture",check["approach_db"],check["input"]["differential_us"],"contacts",notes["clock"],"old",old["acoustics"]["clock"],flush=True)
    ident=[(q["source"],q["half_width"]) for q in events]
    initial=[(q["source"],q["half_width"]) for q in old["events"]]
    if ident!=initial:raise ValueError("footage sync")
    dump(BASE/"run.json",dict(events=events,acoustics=notes,source=old["source"],inlet_world_height_mm=world[:,2].tolist(),capture=info,previous_z=audit["input"]["reference_z_m"]))
if __name__=="__main__":register()
