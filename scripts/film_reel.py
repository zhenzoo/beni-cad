from pathlib import Path
import sys
import hashlib
import cv2
import numpy as np
import continuity_media as media
import film_cards as cards
import film_score as score
import film_paths as geometry
import feature_master as master
import feature_titles
from assembly_sources import dump
from chapter_reel import dependencies,sequence
from film_edition import ROOT,NAME,MAP,DATA,FILM,SHOTS,LENGTH,MARK,events,get,sha
from film_paths import original
from film_brake import assemble
from film_brand import visible,contrast,lockup

BASE = DATA.parent/"rev12/baseline"


def reference(name):
    movie = BASE/(name+".mp4")
    if name!=NAME or sha(movie)!=get(BASE/"film_program.json")["master"]:
        raise ValueError("master reference")
    return movie


def picture(row):
    p,digest,meta = row
    buf = p.read_bytes()
    if hashlib.sha256(buf).hexdigest()!=digest:
        raise ValueError(("render revision",p))
    img = cv2.imdecode(np.frombuffer(buf,np.uint8),cv2.IMREAD_COLOR)
    if img is None or img.shape!=(1080,1920,3):
        raise ValueError(("render raster",p))
    return img


def title_sources(name):
    if SHOTS[name].unit=="road":
        return []
    return feature_titles.inputs(name)


def archive():
    refs,paths = {},[BASE/"film_program.json",reference(NAME),master.NATIVE,master.MASTER,DATA/"tire_vertices.json"]
    baseline = get(BASE/"film_program.json")
    used = set()
    for name,shot in SHOTS.items():
        cut = master.EDITION/(name+".json")
        reel = master.piece(shot.start,shot.end)
        info = reel.with_suffix(".json")
        d = get(cut)
        audit = get(info)
        if d["settings"]!=audit["sources"] or d["settings"]!=master.digest(name):
            raise ValueError(("scene labels",name))
        if d["track"]!=audit["output"] or d["track"]!=baseline["tracks"][name] or sha(reel)!=d["track"]:
            raise ValueError(("source reel",name))
        if [r["frame"] for r in audit["frames"]]!=list(range(shot.start,shot.end)):
            raise ValueError(("archive timing",name))
        paths.extend([cut,info,*title_sources(name)])
        for k in d["jobs"]:
            if k in used:
                continue
            used.add(k)
            f = DATA/k/"shots.json"
            src = get(f)
            if src["drawing"]!=media.checksum(master.NATIVE) or src["model"]!=media.checksum(master.MASTER):
                raise ValueError(("source assembly",name,k))
            if src["samples"]<9 or src["size"]!=[1920,1080]:
                raise ValueError(("source quality",k))
            for key,hashcode in src["sources"].items():
                if media.checksum(ROOT/key)!=hashcode:
                    raise ValueError(("source changed",key))
            paths.append(f)
        for j,row in enumerate(audit["frames"]):
            measured = row["motion"]
            if shot.unit!="road" and measured!=original(name,j):
                raise ValueError(("readback",name,j))
            refs[name,j] = ROOT/row["source"],row["image"],measured
    if len(refs)!=len(MAP):
        raise ValueError("source completeness")
    return refs,paths


def load_rows(jobs,complete=True):
    config = assemble()
    custom = {}
    paths = geometry.sources()+[ROOT/"blender/film_link.py"]
    for job in jobs:
        file = DATA/job/"shots.json"
        src = get(file)
        if src["model"]!=media.checksum(master.MASTER) or src["drawing"]!=media.checksum(master.NATIVE):
            raise ValueError(("hand-off assembly",job))
        if src["size"]!=[1920,1080] or complete and src["samples"]<9:
            raise ValueError(("raster",job))
        for f,h in src["sources"].items():
            if media.checksum(ROOT/f)!=h:
                raise ValueError(("input changed",f))
            paths.append(ROOT/f)
        paths.append(file)
        for key,record in src["frames"].items():
            name,j = key.rsplit("_",1)
            tag = name,int(j)
            plan = config[tag]
            pose = record["readback"]
            if pose["type"]!=plan["mode"] or abs(pose["fraction"]-plan["alpha"])>1.e-6:
                raise ValueError(("registration",key))
            for k,value in plan["view"].items():
                if not np.allclose(pose["view"][k],value,atol=1.e-5,rtol=0):
                    raise ValueError(("lens",key,k))
            if tag in custom:
                raise ValueError(("duplicate",tag))
            custom[tag] = file.parent/record["file"],record["sha"],pose
    if complete and set(custom)!=set(config):
        raise ValueError(("missing poses",sorted(set(config)-set(custom))[:15]))
    return custom,paths


def draw(frame,refs,custom):
    name,j = frame.scene,frame.j
    key = name,j
    if name in SHOTS:
        src = refs[key]
        raw = picture(src)
        if name=="recover":
            raw = picture(custom[key])
        if name=="follow" and (j<8 or j>=40):
            clear = custom["monitor",j]
            if clear[2]["view"]!=src[2]["view"]:
                raise ValueError(("monitor",j))
            raw = media.reveal(picture(clear),raw,clear[2]["fraction"])
        return cards.take(raw,name,j,src[2])
    if name=="exit":
        raw = picture(refs["pdm",j])
    else:
        base = custom[name+"A",j]
        light = custom.get((name+"B",j))
        raw = picture(base)
        frac = base[2]["fraction"]
        if bool(light)!=(0.<frac<1.):
            raise ValueError(("shell layers",key,frac))
        if light:
            if light[2]["view"]!=base[2]["view"] or light[2]["fraction"]!=frac:
                raise ValueError(("unaligned pass",key))
            raw = media.reveal(raw,picture(light),frac)
    return cards.bridge(raw,name,j)


def render(job,camera_jobs):
    folder = media.safe_job(job)
    if folder.exists():
        raise FileExistsError(folder)
    config = events()
    refs,paths = archive()
    print("reference frames",len(refs),flush=True)
    custom,more = load_rows(camera_jobs)
    print("registered poses",len(custom),flush=True)
    paths += more+[Path(__file__),Path(cards.__file__),Path(score.__file__),Path(master.__file__),
                   ROOT/"scripts/feature_letters.py",ROOT/"scripts/feature_titles.py",ROOT/"scripts/field_sound.py",
                   ROOT/"blender/shot_type.py",ROOT/"scripts/assembly_edit.py",ROOT/"scripts/slate_finish.py"]
    wave = score.build(folder)
    paths += [ROOT/k for k in get(folder/"score.json")["inputs"]]
    config["camera_jobs"] = camera_jobs
    config["poses"] = len(custom)
    config["drawing"] = sha(master.NATIVE)
    config["raw"] = {k:[v[1] for t,v in refs.items() if t[0]==k] for k in SHOTS}
    lockup(NAME)
    notes = {}
    thumb = np.lib.format.open_memmap(folder/"reference.npy",dtype="u1",mode="w+",shape=(LENGTH,180,320,3))
    def develop(i):
        f = FILM[i]
        pic,record = draw(f,refs,custom)
        visible(contrast(pic,NAME))
        thumb[i] = media.small(pic)
        if f.hold==0:
            notes[i] = dict(scene=f.scene,local=f.j,**record)
        return pic
    media.origin = reference
    result = media.author(job,NAME,sequence(develop,LENGTH,3),wave,LENGTH,dependencies(paths),bt=True)
    if len(notes)!=sum(not f.hold for f in FILM):
        raise ValueError("annotation count")
    config["notes"] = {str(i):notes[i] for i in sorted(notes)}
    thumb.flush()
    del thumb
    config["reference"] = sha(folder/"reference.npy")
    config["sha"] = result["sha"]
    dump(folder/"edit.json",config)
    audio = score.evidence(folder,media.audio(folder/(NAME+".mp4")))
    dump(folder/"sound_readback.json",audio)
    print("synchronised",len(audio["alignments"]),audio["audit"]["voice"],flush=True)


if __name__=="__main__":
    cv2.setNumThreads(1)
    render(sys.argv[1],sys.argv[2:])
