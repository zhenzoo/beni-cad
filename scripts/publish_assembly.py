from drive_fit import WORK
from assembly_sources import *
import os,sys,shutil,tempfile
BASE=AS_BUILT/"prior"

def install(files):
    earlier=get(BASE/"accepted_input.json")
    snap=AS_BUILT/"publication.json"
    state=get(snap) if snap.exists() else {}
    revisions={}
    for path,(src,digest) in files.items():
        if not src.is_file() or sha(src)!=digest or src.resolve()==path.resolve():raise ValueError(("unverified source",src))
        key=path.relative_to(ROOT).as_posix()
        if path.name in earlier and sha(BASE/path.name)!=earlier[path.name][0]:raise ValueError("missing backup")
        if path.exists():
            actual=sha(path)
            initial=earlier.get(path.name,[None])[0]
            current=state.get(key,{}).get("sha")
            if actual not in (initial,current,digest):raise ValueError(("external change",path))
            if actual==digest:continue
        elif path.name in earlier:raise ValueError(("input disappeared",path))
        path.parent.mkdir(exist_ok=True,parents=True)
        with tempfile.NamedTemporaryFile(dir=path.parent,prefix="."+path.stem+"-",suffix=".partial",delete=False) as temp,src.open("rb") as stream:
            shutil.copyfileobj(stream,temp,1024*1024)
            tmp=Path(temp.name)
        if sha(tmp)!=digest:raise ValueError("copy")
        revisions[path]=(tmp,src,digest)
    for path,(tmp,src,digest) in revisions.items():
        os.replace(tmp,path)
        if sha(path)!=digest:raise ValueError(path)
        state[path.relative_to(ROOT).as_posix()]=dict(sha=digest,source=src.relative_to(ROOT).as_posix(),bytes=path.stat().st_size)
        dump(snap,state)
        print(path.name,path.stat().st_size,flush=True)
    for path,(src,digest) in files.items():
        if sha(path)!=digest:raise ValueError(("post",path))

def native(job):
    stage=AS_BUILT/job
    manifest=stage/"parts_manifest.json"
    check=get(stage/"manifest_check.json")
    full=get(manifest)
    native=get(stage/"beni_assembly_open.json")
    if full["sources"]["cad"]!=native["file"] or check["native"]!=sha(stage/"beni_assembly_open.json"):raise ValueError("native revision")
    if full["part_count"]!=len(native["parts"]) or full["sources"]["report"]!=sha(AS_BUILT/"installed_fv.json"):raise ValueError("revision")
    install({ROOT/"cad/beni_assembly.FCStd":(stage/"beni_assembly.FCStd",native["file"]),ROOT/"web/assets/models/parts_manifest.json":(manifest,check["file"])})
def studio(job):
    from assembly_playback import revision
    folder=AS_BUILT/job
    file=folder/"beni_video1_teardown.blend"
    record=get(folder/"native_check.json")
    ref=get(BASE.parent/"delivery02/native_check.json")
    state=get(folder/"view.json")
    if record["file"]!=sha(file) or record["assembly"]!=sha(folder/"view.json"):raise ValueError("unverified project")
    if record["drive_release"]["sources"]!=revision() or state["drive_release"]!=revision():raise ValueError("motion")
    if record["drive_release"]["script"]!=sha(ROOT/"blender/assembly_program.py"):raise ValueError("script")
    if record["cad"]!=sha(ROOT/"cad/beni_assembly.FCStd") or record["parts"]!=sha(ROOT/"web/assets/models/parts_manifest.json"):raise ValueError("parts")
    if any(record[k]!=ref[k] for k in ("count","assignments","camera","look","drawing","parts","engine","packed")):raise ValueError("studio settings")
    if any(record["frame"+str(f)]!=sha(folder/f"scene_{f:03d}.png") for f in (1,70,74,148,326)):raise ValueError("render review")
    if max(a[1] for a in record["poses"])>.003 or record["drive_release"]["worst"][0]>.001:raise ValueError("drift")
    install({ROOT/"blender"/file.name:(file,record["file"])})

def movement(tag):
    import continuity_media as media
    from film_edition import NAME,LENGTH,SHOTS,RATE
    from check_beni_release import survey_motion,mark_evidence
    here=media.safe_job(tag)
    movie=here/(NAME+".mp4")
    digest=sha(movie)
    v=get(here/"verification.json")
    mark_evidence(here,movie.name,v)
    if v["sha"]!=digest or any(sha(ROOT/p)!=h for p,h in v["sources"].items()):
        raise ValueError("changed film input")
    picture=get(here/"comparison.json")
    sound=get(here/"mix_review.json")
    checks=get(here/"screening.json")
    audited=get(here/"feature_screen.json")
    other=ROOT/"deliveries/beni_video2_capabilities.mp4"
    other_sha=get(BASE/"accepted_input.json")[other.name][0]
    if sha(other)!=other_sha:raise ValueError("video 2 changed")
    if {picture["shot"],sound["sha"],checks["sha256"],audited["sha"]}!={digest}:raise ValueError("wrong master")
    if [a[0] for a in picture["differences"]]!=list(range(LENGTH)) or min(a[1] for a in picture["differences"])<30.:raise ValueError("decoded frames")
    if checks["blank"] or checks["seconds"]!=LENGTH/RATE or abs(sound["seconds"]-checks["seconds"])>1.e-4:raise ValueError("picture or sound alignment")
    if min(sound["channel_snr_db"])<21. or sound["peak_db"]>-.8:raise ValueError("audio channel")
    if audited["frames"]!=LENGTH or set(audited["shots"])!=set(SHOTS) or audited["source"]!=sha(ROOT/"scripts/film_screen.py"):
        raise ValueError("assembly timeline")
    survey_motion(audited)
    for k,s in SHOTS.items():
        local=audited["shots"][k]
        info=get(AS_BUILT/"feature/cut02"/(k+".json"))
        if local["blank"] or local["tips"] or info["track"]!=audited["inputs"][k] or local["samples"]!=s.frames:
            raise ValueError(("review",k))
    out=ROOT/"deliveries/modules"/movie.name
    legacy=ROOT/"deliveries"/movie.name
    snap=AS_BUILT/"publication.json"
    state=get(snap)
    key=out.relative_to(ROOT).as_posix()
    old=legacy.relative_to(ROOT).as_posix()
    if old in state:
        if key in state or sha(AS_BUILT/"rev12/baseline"/movie.name)!=state[old]["sha"]:
            raise ValueError("previous master")
        if legacy.is_file():
            if out.exists() or sha(legacy)!=state[old]["sha"] or legacy.is_symlink() or out.parent.resolve()!=ROOT.resolve()/"deliveries/modules":
                raise ValueError("unexpected destination")
            legacy.rename(out)
        if not out.is_file() or sha(out)!=state[old]["sha"]:
            raise ValueError("failed to relocate")
        state[key]=state.pop(old)
        dump(snap,state)
    if legacy.exists() or key not in state:raise ValueError("unregistered master")
    install({out:(movie,digest)})
    if sha(out)!=digest or sha(other)!=other_sha:raise ValueError("delivery")
    print(out.name,digest,"frames",LENGTH,"seconds",sound["seconds"],"untouched",other.name,flush=True)

def web(job):
    path=AS_BUILT/"web_tool"
    target=ROOT/"web"
    art=target/"assets/models"
    original=get(BASE/"accepted_input.json")
    checked=get(path/"packed_check.json")
    state=get(path/job/"browser.json")
    if state["review"]["drive_release"]["revision"]!=checked["drive_release"]:raise ValueError("browser linkage")
    files=state["shots"]
    validation=state["review"]
    count=checked["parts"]
    if state["errors"] or validation["images"] or not files["return"]["loaded"]:raise ValueError("browser failed")
    if state["client"]!=sha(target/"assets/assembly.js") or state["pkg"]!=checked["bundle"]:raise ValueError("viewer changed")
    if checked["cad"]!=sha(ROOT/"cad/beni_assembly.FCStd") or checked["manifest"]!=sha(art/"parts_manifest.json"):raise ValueError("new assembly")
    if get(art/"parts_manifest.json")["part_count"]!=count or any(r["partCount"]!=count for r in files.values()):raise ValueError("inventory")
    if len(validation["moving"])!=checked["articulated"] or max(p[0] for p in validation["moving"].values())>.035:raise ValueError("pose")
    for shot in ["studio","mainboard","drive","open","reassemble","rugged","jump","sprint","recover","fold","lens","isoedge","section","skin","fem","find","street","park","coastal","court","dance"]:
        if shot not in files or not (path/job/(shot+".png")).is_file():raise ValueError(shot)
    video=ROOT/"deliveries/beni_video2_capabilities.mp4"
    if sha(video)!=original[video.name][0]:raise ValueError("video 2 changed")
    if 'id="open-feature"' in (path/"index.html").read_text(encoding="utf8"):
        clips=validation["films"]
        for mode in ("desktop","phone"):
            for name in ("beni_video1_teardown","08-assembly"):
                f=ROOT/"deliveries/modules"/(name+".mp4")
                same=[r for r in clips["links"] if r[:2]==[mode,name] and r[-1]==sha(f)]
                if len(same)!=1:raise ValueError((mode,name))
            if len(clips["chapters"][mode])!=12:raise ValueError("chapter review")
    install({art/"beni_full.glb":(path/"beni_full.glb",checked["glb"]),
             art/"pcb_layers.json":(path/"pcb_layers.json",checked["pcb"]),
             art/"models_bundle.js":(path/"models_bundle.js",checked["bundle"]),
             target/"index.html":(path/"index.html",state["app"])})
    print("Installed",job,len(files),"screenshots",count,"parts",sha(video)==original[video.name][0])
if __name__=="__main__":
    if sys.argv[1]=="web":web(sys.argv[2])
    elif sys.argv[1]=="film":movement(sys.argv[2])
    elif sys.argv[1]=="studio":studio(sys.argv[2])
    else:native(sys.argv[1])
