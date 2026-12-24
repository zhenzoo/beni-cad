from pathlib import Path
from collections import Counter
from copy import deepcopy
from html.parser import HTMLParser
from urllib.parse import unquote,urlsplit
from zipfile import ZipFile
import argparse,base64,hashlib,json,math,re,struct,sys
import xml.etree.ElementTree as ElementTree

ROOT=Path(__file__).resolve().parents[1]
WEB=ROOT/"web"
MEDIA=ROOT/"deliveries"
MODELS=WEB/"assets/models"
RECORDS=MODELS/"checks"
sys.path.insert(0,str(ROOT/"cad"))
import engineering_paths as ep
LOCAL=ep.archive()/"assembly02"
CAD=ROOT/"cad/beni_assembly.FCStd"
BLEND=ROOT/"blender/beni_video1_teardown.blend"
PARTS=MODELS/"parts_manifest.json"
PAIR=MEDIA/"modules/08-assembly.mp4"
STILL=PAIR.with_suffix(".jpg")
FEATURE=PAIR.parent/"beni_video1_teardown.mp4"
BASELINE=LOCAL/"rev12/baseline"
PRESERVED={"01-transmission","02-flex","03-battery","08-assembly"}
MODULES={"01-transmission","02-flex","02-leg","03-battery","04-body","05-boards","06-head","07-motion","08-assembly"}
ORIGINAL=MEDIA/"beni_video2_capabilities.mp4"

def fail(test,reason):
    if not test:raise ValueError(reason)
def sha(file):
    with file.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):
    return json.loads(p.read_text("utf8"))
def series_names(records,files):
    fail("A13" in records and set(records)=={f"A{i:02}" for i in range(len(records))},"engineering record coverage")
    names=set()
    for code,record in records.items():
        name=record["name"]
        fail(record["code"]==code and re.fullmatch(code+r"-[a-z0-9-]+\.mp4",name) and name in files,"engineering master "+code)
        names.add(name)
    fail(names=={name for name in files if re.match(r"A\d+-",name)},"unexpected engineering master")
    return names
def series_identity(record,clip):
    fail(clip.stat().st_size==record["bytes"] and sha(clip)==record["sha256"],"engineering media mismatch "+record["code"])
def module_stems(directory,mutate=False):
    files={p.name for p in directory.glob("*.mp4")}
    records={p.stem:read(p) for p in (ROOT/"docs/assets/engineering").glob("A[0-9][0-9].json")}
    series=series_names(records,files)
    for record in records.values():
        series_identity(record,directory/record["name"])
    if mutate:
        old={k:v for k,v in records.items() if k not in ("A12","A13")}
        reject(lambda:series_names(old,files),"engineering record coverage")
        for key in ("A12","A13"):
            reduced=files-{records[key]["name"]}
            fail(reduced!=files,"missing test movie")
            reject(lambda:series_names(records,reduced),"engineering master "+key)
        rogue=files|{"A13-untracked.mp4"}
        fail(rogue!=files,"unchanged test set")
        reject(lambda:series_names(records,rogue),"unexpected engineering master")
        altered=dict(records["A13"],sha256=records["A12"]["sha256"])
        fail(altered!=records["A13"],"unchanged media hash")
        reject(lambda:series_identity(altered,directory/altered["name"]),"engineering media mismatch A13")
    return {Path(name).stem for name in files-series}
def handoff(name):
    return read(RECORDS/(name+".json"))
def copy_source(p,destination):
    raw=p.read_bytes()
    source=raw.decode("utf8")
    if re.search(r"(?i)(?<![a-z])[a-z]:[\\/]|[\\/]Users[\\/]|Bearer [a-z0-9._]+|-----BEGIN [^\n]*PRIVATE KEY",source):raise ValueError(("absolute path or access key",p.name))
    json.loads(source)
    if destination.exists() and destination.read_bytes()==raw:return
    destination.write_bytes(raw)
    fail(sha(p)==sha(destination),"copy "+p.name)

def opening_pixels(img,title,unshifted,leader=False):
    import cv2,numpy as np
    planned=unshifted-round((unshifted-title)*.5)
    split=round((title+planned)*.5)
    fail(img.shape==(1080,1920,3),"cover size")
    soft=cv2.GaussianBlur(cv2.cvtColor(img,cv2.COLOR_BGR2GRAY),(5,5),1.)
    edges=cv2.Canny(soft,16,32) if leader else cv2.Canny(soft,35,81)
    _,labels,stats,_=cv2.connectedComponentsWithStats(edges,8)
    selected=stats[:,4]>=16
    selected[0]=False
    count=np.count_nonzero(selected[labels],axis=0)
    ink=np.flatnonzero(count[:split]>=(4 if leader else 1))
    subject=np.flatnonzero(count[split:]>=4)
    fail(len(ink)>0 and len(subject)>0,"undetected opening edge")
    right=int(ink[-1])+1
    body=int(subject[0])+split
    return dict(title=right,model=body,from_title=title,from_model=unshifted,old_gap=unshifted-title,gap=body-right)

def validate_layout(values):
    for k,mark in values.items():
        expected=mark["from_model"]-mark["from_title"]
        fail(expected>0 and abs(mark["old_gap"]-expected)<.01,k+" starting geometry")
        reference=mark["from_title"]
        if "label_reference" in mark:
            fail(k=="02-flex" and mark["from_title"]==394 and mark["label_reference"]==344,"original flex title")
            reference=mark["label_reference"]
        fail(abs(mark["title"]-reference)<=3,k+" caption position")
        shift=mark["from_title"]-reference
        fail(mark["gap"]==mark["model"]-mark["title"] and abs(mark["gap"]-shift-.5*expected)<=5.,k+" opening gap")

def framing(movies):
    import cv2
    sys.path.insert(0,str(ROOT/"blender"))
    import module_entry as entry
    import film_readback
    film_readback.BASE=BASELINE
    old=read(BASELINE/"film_program.json")["opening"]
    from opening_balance import PACK,DRIVE,LEG
    from module_knee_flex import MARK as knee
    from assembly_continuous import MARK as assembly
    marks={"03-battery":PACK,"01-transmission":DRIVE,"02-leg":LEG,"02-flex":knee,"08-assembly":assembly}
    marks.update({k:entry.MARKS[n] for n,k in entry.LABELS.items()})
    if FEATURE.stem in movies:
        import ast
        src=ast.parse((ROOT/"blender/feature_lead.py").read_text("utf8"))
        title,=[ast.literal_eval(expr.value) for expr in src.body if isinstance(expr,ast.Assign) and isinstance(expr.targets[0],ast.Name) and expr.targets[0].id=="TITLE"]
        marks[FEATURE.stem]=title
    result={}
    for k in movies:
        file=FEATURE if k==FEATURE.stem else PAIR.parent/(k+".mp4")
        cap=cv2.VideoCapture(str(file))
        try:ok,img=cap.read()
        finally:cap.release()
        fail(ok,k+" first frame")
        fail(max(abs(a-b) for a,b in zip(marks[k][:2],[old[k]["from_title"],old[k]["from_model"]]))<.001,k+" old framing")
        raw=film_readback.compare_layout(k,img,old[k])
        validate_layout({k:raw})
        result[k]=raw
    return result

def mark_evidence(root,filename,receipt):
    entry=read(root/"mark.json")
    name=Path(filename).stem
    base=read(BASELINE/"film_program.json")
    old=base["master"] if name==FEATURE.stem else base["clips"][name]["sha"]
    fail(receipt["sha"]==entry["sha"] and entry["baseline"]==old==sha(BASELINE/filename),name+" original")
    fail(entry["count"]==receipt["frames"] and entry["source"]==sha(ROOT/"scripts/film_readback.py"),name+" brand frames")
    return {k:entry[k] for k in ("sha","official","logo_sha","minimum","removed","count","opening","max_body_mae","audio_equal","baseline")}

def verify_marks(report,full):
    names=MODULES|({FEATURE.stem} if full else set())
    fail(set(report["clips"])==MODULES and set(report["identity"])==names,"video set")
    ink={"letters","logo","cn","product","unit"}
    svg=sha(ROOT/"blender/fonts/mondo-robotics.svg")
    for k,m in report["identity"].items():
        if k==FEATURE.stem:
            from film_edition import LENGTH
            frames=LENGTH
            digest=report["master"]
        else:
            frames=report["clips"][k]["frames"]
            digest=report["clips"][k]["sha"]
        fail(m["count"]==frames and digest==m["sha"]!=m["baseline"],"brand scope")
        fail(m["logo_sha"]==svg and m["official"].startswith("https://www.mondorobotics.com/"),"company mark")
        fail(set(m["minimum"])==set(m["removed"])==ink and min(m["minimum"].values())>=55>max(m["removed"].values()),"brand contrast")
        fail(m["opening"]==report["opening"][k],k+" first frame")
        if k in PRESERVED:
            fail(m["audio_equal"] is True and m["max_body_mae"]<2.01,k+" unaltered audio and body")

def short_story(work,registry):
    evidence={}
    for name in ("02-leg","04-body","05-boards","06-head","07-motion"):
        folder=work/registry[name+".mp4"]["job"]
        verify=read(folder/"verification.json")
        if name=="02-leg":
            file=folder/"mechanics.json"
            fail(verify["sources"][ep.stored(file)]==sha(file),"leg motion evidence")
            data=read(file)
            evidence[name]={k:data[k] for k in ("frames","timing","max_pin_mm","max_projection_px","max_planet_phase_rad")}
            evidence[name]["sha"]=verify["sha"]
        elif name in ("04-body","05-boards"):
            data=read(folder/"route.json")
            for i,tag,origin,difference in data["cuts"]:
                fail(round(verify["delta"][i],4)==difference,"stale camera change")
            evidence[name]={k:data[k] for k in ("sha","cuts","geometry","count")}
        else:
            evidence[name]=read(folder/"screening.json")
        fail(evidence[name]["sha"]==verify["sha"],"short story edition")
    trail=evidence["07-motion"]
    folder=work/registry["07-motion.mp4"]["job"]
    verify=read(folder/"verification.json")
    route=read(folder/"route.json")
    series=LOCAL/"rev12"/route["field"]/"track.json"
    fail(verify["sources"][ep.stored(series)]==sha(series),"ground take")
    fail(route["sha"]==trail["sha"] and route["marks"]==trail["clock"],"ground clock")
    probe,=[p for p in (LOCAL/"rev12").glob("*/survey.json") if sha(p)==trail["survey"]]
    survey=read(probe)
    track=read(series)
    fail(survey["track"]==sha(series) and survey["frames"]==len(track["frames"]),"terrain sample")
    trail["surface"]={k:survey[k] for k in ("ground_rays","surface_mm","first_hit","camera_px","gap_mm")}
    trail["mass"]=route["results"]["mass"]["offroad"]
    lawn=trail["lawn"]
    trail["heights_mm"]=[[r["local"],r["ground"],r["wheel"][2],r["cog"][2],r["rigid"][2]]
                         for r in track["frames"][lawn["first"]:lawn["last"]+1]]
    return evidence

def verify_story(report):
    story=report["story"]
    for k,v in story.items():
        fail(v["sha"]==report["clips"][k]["sha"],"clip evidence")
    leg=story["02-leg"]
    fail(leg["frames"]==report["clips"]["02-leg"]["frames"] and len(leg["timing"])==3,"leg timing")
    fail(max(leg["max_pin_mm"],leg["max_planet_phase_rad"])<.001 and leg["max_projection_px"]<1.,"leg motion")
    for n in ("04-body","05-boards"):
        s=story[n]
        fail(s["count"]==report["clips"][n]["frames"] and max(r[-1] for r in s["cuts"])<5.8,"module seams")
    latch=sorted(story["04-body"]["geometry"].values(),key=lambda r:r["frame"])
    a,b,c,d,e=latch
    fail(a["inward"]==a["back"]==b["back"]==c["back"]==0. and 0<b["inward"]<c["inward"]==d["inward"]
         and 0<d["back"]<e["back"] and e["inward"]<d["inward"],"battery release order")
    board=story["05-boards"]
    shots=[r[1] for r in board["cuts"]]
    fail(shots.index("soc")<shots.index("dram") and all(0<x<1920 and 0<y<1080 for i in ("1","14","32")
            for x,y in board["geometry"][i]),"SoC and DRAM")
    head=story["06-head"]
    fail(head["source"]==sha(ROOT/"scripts/head_screen.py") and head["count"]==head["sensor_frames"][1]-head["sensor_frames"][0]+1
         and head["orientation_margin_db"]>6.,"optical pair")
    fail(len(head["mics"])==3 and abs(math.dist(head["diaphragm"],head["aperture"])-head["depth_mm"])<.01,"acoustic passage")
    fail(len(head["steps"])==len(head["skew_ms"])==5 and max(map(abs,head["skew_ms"]))<1000/48,"step timing")
    trail=story["07-motion"]
    times=trail["clock"]
    path=[times[k] for k in "release swap lock grass turf sand uneven level launch land hit rest recovery last".split()]
    fail(trail["code"]==sha(ROOT/"scripts/trail_screen.py") and path==sorted(set(path))
         and path[-1]+1==report["clips"]["07-motion"]["frames"],"off-road sequence")
    surface=trail["surface"]
    fail(times["hit"]-times["grass"]==surface["first_hit"]==trail["curb"]["strike_frame"]
         and times["recovery"]-times["grass"]==trail["curb"]["restored_frame"],"impact timing")
    fail(surface["ground_rays"]>0 and max(surface["surface_mm"])<.1 and surface["gap_mm"]<.065 and surface["camera_px"]<1.,"ground mesh")
    lawn=trail["lawn"]
    rows=trail["heights_mm"]
    fail([v[0]+times["grass"] for v in rows]==list(range(times["uneven"],times["level"]+1)),"lawn window")
    for i,k in enumerate(("road_mm","axle_mm","center_mm","locked_mm"),1):
        z=[row[i] for row in rows]
        fail(abs(max(z)-min(z)-lawn[k])<.0001,"surface trace")
    fail(.25<lawn["center_mm"]<.62*min(lawn["axle_mm"],lawn["locked_mm"]) and lawn["road_mm"]>16.
         and trail["follow"]>=60 and min(trail["chart"].values())>.9,"center motion")
    fail(any(v["source"]=="wall" and v["frame"]==times["hit"] and v["score"]>.95 for v in trail["sound"]),"wall sound")

MOTION_SOURCES=ROOT/"reference/engineering/motion-07-sources.zip"
MOTION_SHA="f6e91d465825ec5e4928d9df654f4fe9fee6b9b7e86d289cc7c74a0970b26829"

def motion_source(path,archive=MOTION_SOURCES):
    fail(archive.is_file(),"missing motion sources")
    fail(sha(archive)==MOTION_SHA,"changed motion archive")
    with ZipFile(archive) as z:
        name=path.as_posix()
        fail(name in z.namelist(),"missing motion source "+name)
        return z.read(name)

def recorded_source(filename,p,expected,filmed):
    if filmed and filename=="07-motion.mp4" and p.endswith(".py"):
        path=ep.clean(p)
        fail(path.parts[0] in {"scripts","cad","blender"},"unexpected motion code")
        blob=motion_source(path)
        actual=hashlib.sha256(blob).hexdigest()
    else:
        actual=sha(ep.source(p))
    fail(actual==expected,filename+" changed source "+p)

def media_proof(final=False,filmed=False):
    work=LOCAL/"continuity"
    state=read(work/"installed.json")
    before=read(work/"before.json")
    source=read(LOCAL/"prior/accepted_input.json")
    report=dict(clips={},stills={},identity={},unchanged=source[ORIGINAL.name][0])
    fail(report["unchanged"]==sha(ORIGINAL),"other video")
    for filename,item in state.items():
        dest=PAIR.parent/filename
        root=work/item["job"]
        still=dest.suffix==".jpg"
        receipt=root/(dest.stem+"-sheet.json" if still else "verification.json")
        fail(item["review"]==sha(receipt),filename+" stale verification")
        v=read(receipt)
        fail(v["sha"]==item["sha"]==sha(dest)==sha(root/filename),filename+" installed edition")
        for p,value in v["sources"].items():
            recorded_source(filename,p,value,filmed)
        if still:
            report["stills"][dest.stem]=dict(sha=v["sha"],size=v["size"])
            continue
        fail(v["model"]==sha(PARTS) and v["previous"]==before[filename]["sha"]==sha(work/"first"/filename),filename+" inputs")
        fail(v["name"]==dest.stem and len(v["corner"])==len(v["delta"])==v["frames"],filename+" incomplete review")
        test=read(root/(dest.stem+"-browser.json"))
        fail(test["sha"]==v["sha"] and set(test["seeks"])=={"phone","desktop"},filename+" browser")
        for seek in test["seeks"].values():
            fail(len(seek)==4 and seek[0]["time"]<.025 and seek[-1]["time"]>v["duration"]-.21,filename+" seek coverage")
            fail(all(abs(s["time"]-s["at"])<.025 and min(s["actual_size"])>=128. for s in seek),filename+" playback")
        facts={k:v[k] for k in ("sha","duration","frames","fps","min_psnr","snr","peak","unchanged_frames","previous")}
        mark=mark_evidence(root,filename,v)
        report["identity"][dest.stem]=mark
        facts["previous"]=mark["baseline"]
        if dest.stem in ("03-battery","01-transmission"):
            prior=[ep.source(p) for p,digest in v["sources"].items() if Path(p).name=="verification.json" and read(ep.source(p))["sha"]==mark["baseline"]]
            fail(len(prior)==1,"original film")
            match=read(prior[0].parent/"composition.json")
            fail(match["film"]==mark["baseline"] and match["match"]>=.97 and abs(match["dy"])<=1,"opening registration")
            if dest.stem=="03-battery":
                fail(match["audio_equal"] and match["identical_decoded_count"]==read(prior[0])["unchanged_frames"]>0,"battery timing")
            facts["placement"]=match
        if "preserved_keyframe" in v:
            fail(v["unchanged_frames"]==v["frames"]-v["prior_offset"]-v["preserved_keyframe"],"edited tail")
            if v["intermediate_psnr"] is not None:fail(v["intermediate_psnr"]>=36.,"intermediate frames")
        report["clips"][dest.stem]=facts
    films=module_stems(PAIR.parent)
    if final:
        fail(films==set(report["clips"])|{FEATURE.stem} and not (MEDIA/FEATURE.name).exists(),"missing module review")
    else:films=set(report["clips"])
    report["opening"]=framing(sorted(films))
    report["story"]=short_story(work,state)
    verify_story(report)
    return report

def verified_program(edition,browser):
    from feature_master import EDITION,SHOTS,piece,digest
    from feature_mix import provenance
    from film_edition import events
    from PIL import Image
    d=media_proof(True)
    root=LOCAL/"continuity"/edition
    p=LOCAL/"web_tool"/browser/"browser.json"
    app=read(p)
    fail(not app["review_page"] and not app["errors"] and app["app"]==sha(WEB/"index.html"),"final player")
    fail(app["program"]==sha(ROOT/"scripts/verify_web_app.py"),"browser check revision")
    review=app["review"]
    fail(not review["images"] and app["shots"]["return"]["loaded"],"viewer state")
    d["app"]={k:app[k] for k in ("app","pkg","client","program")}
    d["app"].update(review["films"],proof=sha(p),drive_release=review["drive_release"])
    film=read(root/"verification.json")
    fail(sha(FEATURE)==sha(root/FEATURE.name)==film["sha"],"master file")
    fail(all(sha(ep.source(p))==h for p,h in film["sources"].items()),"master sources")
    d["master"]=sha(FEATURE)
    d["assembly"]=sha(PARTS)
    d["identity"][FEATURE.stem]=mark_evidence(root,FEATURE.name,film)
    verify_marks(d,True)
    result=read(root/"feature_screen.json")
    fail(result["timeline"]==events()["source"] and result["sha"]==d["master"],"master timeline")
    mix=read(root/"score.json")
    fail(mix["inputs"]==provenance() and film["wav"]==sha(root/"print.wav") and mix["voice_sha"]==sha(root/"voice.npz"),"master mix")
    fail(read(root/"sound_readback.json")["score"]==sha(root/"score.json"),"audition version")
    d["mix"]=sha(root/"score.json")
    d["tracks"]={}
    for name,scene in SHOTS.items():
        info=read(EDITION/(name+".json"))
        cue=piece(scene.start,scene.end)
        fail(info["settings"]==digest(name) and info["duration"]==scene.frames,name+" edit")
        fail(info["track"]==sha(cue)==result["inputs"][name],name+" picture")
        d["tracks"][name]=info["track"]
    before=read(LOCAL/"continuity/before.json")
    for image in PAIR.parent.glob("*.jpg"):
        with Image.open(image) as img:
            img.load()
            dims=list(img.size)
        if image.stem not in d["stills"]:
            d["stills"][image.stem]=dict(sha=before[image.name]["sha"],size=dims)
        a=d["stills"][image.stem]
        fail(a["sha"]==sha(image) and dims==a["size"]==d["app"]["images"][image.name],image.name+" illustration")
    return d

def validate_clips(report):
    for k,v in report["clips"].items():
        fail(v["fps"]==24 and v["frames"]>0 and abs(v["frames"]/v["fps"]-v["duration"])<.001,k+" frame count")
        fail(v["min_psnr"]>=32. and len(v["snr"])==2 and min(v["snr"])>=20. and v["peak"]<=-.45,k+" track review")
        fail(sha(PAIR.parent/(k+".mp4"))==v["sha"]!=v["previous"],k+" version")
        if "placement" in v:
            moved=v["placement"]
            fail(abs(moved["new_px"]-report["opening"][k]["gap"])<=5 and abs(moved["old_px"]-report["opening"][k]["old_gap"])<.02,k+" earlier framing")
    validate_layout(report["opening"])

def drive_revision(values):
    keys=["cad/assembly_take.py","cad/assembly_service.py","scripts/assembly_playback.py"]
    actual={k:sha(ROOT/k) for k in keys}
    layout="deliveries/video1_frames/engineering/assembly02/assembly_film/layout.json"
    actual[layout]=sha(RECORDS/"layout.json")
    fail(values==actual,"physical motion source")
    return actual

def validate_player(d):
    app=d["app"]
    expected=set(d["clips"])|{FEATURE.stem}
    fail(set(d["opening"])==expected,"opening set")
    motion=app["drive_release"]
    fail(motion["poses"]==616 and motion["mm"]<=.001 and motion["clip_error"]<=1.e-6 and motion["prior_mm"]>5.,"browser joint motion")
    drive_revision(motion["revision"])
    modes=("desktop","phone")
    rows=app["links"]
    fail(Counter((r[0],r[1]) for r in rows)==Counter((m,k) for k in expected for m in modes),"player coverage")
    from film_edition import MARK,RATE,LENGTH
    SECONDS=LENGTH/RATE
    for mode,k,w,h,t,label,digest in rows:
        main=k==FEATURE.stem
        duration=SECONDS if main else d["clips"][k]["duration"]
        stamp=d["master"] if main else d["clips"][k]["sha"]
        fail(stamp==digest,"player edition")
        fail(abs(t-duration)<.01 and [w,h]==[1920,1080] and label.strip(),"player metadata")
    for mode in modes:
        covers=app["cover_delta"][mode]
        fail(set(covers)==expected and max(covers.values())<=12.,"player cover")
        seeks=app["chapters"][mode]
        cues="stand follow step isp pack switch dash flight pinch trail screws whole".split()
        fail(sorted(k for _,k,_,_ in seeks)==[MARK[k] for k in cues],"chapter coverage")
        fail(all(0<=t*RATE-k<1 and quality>=24. and name for name,k,t,quality in seeks),"chapter accuracy")
    fail(set(app["images"])=={k+".jpg" for k in d["stills"]},"illustration coverage")

def survey_motion(review):
    row=review["shots"]["inventory"]
    fail(row["flicker"]==[],"inventory transient")

def feature_review(d,mutate):
    from film_edition import SHOTS,LENGTH as FRAMES,RATE,MAP,MARK,BRIDGES
    SECONDS=FRAMES/RATE
    hashes=module_stems(PAIR.parent,mutate)
    fail(hashes==set(d["clips"])|{FEATURE.stem} and not (MEDIA/FEATURE.name).exists(),"module set")
    verify_marks(d,True)
    verify_story(d)
    fail({p.stem for p in PAIR.parent.glob("*.jpg")}==set(d["stills"]),"picture set")
    validate_clips(d)
    for k,row in d["stills"].items():
        fail(sha(PAIR.parent/(k+".jpg"))==row["sha"] and row["size"]==d["app"]["images"][k+".jpg"],k+" picture")
    fail(sha(ORIGINAL)==d["unchanged"] and d["master"]==sha(FEATURE) and d["assembly"]==sha(PARTS),"program identity")
    app=d["app"]
    fail(app["app"]==sha(WEB/"index.html") and app["client"]==sha(WEB/"assets/assembly.js") and app["pkg"]==sha(MODELS/"models_bundle.js"),"player changed")
    fail(app["program"]==sha(ROOT/"scripts/verify_web_app.py"),"control version")
    validate_player(d)
    audio=handoff("feature_audio")
    decoded=handoff("feature_decode")
    compare=handoff("feature_comparison")
    inspect=handoff("feature_screen")
    fail(audio["sha"]==decoded["sha256"]==compare["shot"]==d["master"] and audio["mix"]==d["mix"],"finished master")
    fail(abs(audio["seconds"]-SECONDS)<1.e-5 and abs(decoded["seconds"]-SECONDS)<1.e-5 and not decoded["blank"],"duration")
    fail(audio["angles"]==SHOTS["hub"].end-SHOTS["switch"].start and len(audio["channel_snr_db"])==2 and min(audio["channel_snr_db"])>=21. and audio["peak_db"]<=-.8,"mix review")
    checks=audio["location"]["voice"]["checks"]
    fail(all(checks.get(k) is True for k in ("audible_steps","duck","matches_mix","approach","headroom")),"microphone")
    fail([r[0] for r in compare["differences"]]==list(range(FRAMES)) and min(r[1] for r in compare["differences"])>=30.,"frame decoding")
    fail(inspect["inputs"]==d["tracks"] and inspect["source"]==sha(ROOT/"scripts/film_screen.py"),"shot checks")
    fail(inspect["timeline"]==sha(ROOT/"cad/film_edition.py") and decoded["chapter_frames"]==MARK,"current cut")
    fail(inspect["sha"]==d["master"] and compare["reference"]==decoded["reference"],"screen binding")
    fail(set(inspect["camera"])=={k for k,n in BRIDGES.values()},"paths")
    fail(set(inspect["transfer"])==set(MARK)-set(SHOTS),"inter-shot coverage")
    coverage={**inspect["shots"],**inspect["transfer"]}
    fail(sum(v["frames"] for v in coverage.values())==FRAMES and all(not (v["blank"] or v["tips"] or v["flicker"]) for v in coverage.values()),"render continuity")
    fail([v["frame"] for v in audio["contacts"]]==[MAP[SHOTS["step"].start+i] for i in (2,11,20,29,38)],"footstep sync")
    fail(len(inspect["orientation"])>=30 and all(r[3]>.78 and r[3]>r[4]+.18 for r in inspect["orientation"]),"CMOS orientation")
    fail(inspect["port"]["max_error_px"]<=1.5 and inspect["port"]["restore_frame"]==MARK["board"]-1,"acoustic path")
    fail(inspect["frames"]==FRAMES and set(inspect["shots"])==set(SHOTS)==set(d["tracks"]),"timeline")
    survey_motion(inspect)
    stop=inspect["stop"]
    registration=stop["decoded"]
    fail(math.hypot(*registration["shift_px"])<=.75 and registration["correlation"]>=.94 and registration["track_mae"]<1.,"decoded braking alignment")
    fail(stop["revised_px"]<=.75<stop["original_px"] and stop["residual_mm"]<.065 and stop["poses"]>SHOTS["recover"].frames,"braking continuity")
    for k,v in inspect["shots"].items():
        fail(v["samples"]==SHOTS[k].frames and not v["blank"] and not v["tips"],k+" labels")
    if mutate:
        damaged=deepcopy(d)
        damaged["identity"]["06-head"]["minimum"]["cn"]=0.
        fail(damaged!=d,"unchanged wordmark")
        reject(lambda:verify_marks(damaged,True),"brand contrast")
        drift=deepcopy(d)
        trace=drift["story"]["07-motion"]["heights_mm"]
        for row in trace:row[3]=trace[0][3]
        fail(drift!=d,"unmodified lawn")
        reject(lambda:verify_story(drift),"surface trace")
        locked=deepcopy(d)
        locked["story"]["04-body"]["geometry"]["131"]["back"]=1.
        fail(locked!=d,"unmodified latch")
        reject(lambda:verify_story(locked),"battery release order")
        old_screen=deepcopy(inspect)
        old_screen["shots"]["inventory"]["flicker"]=[[1961,4.098859953703704,1.5719212962962963]]
        fail(old_screen!=inspect,"unchanged survey control")
        reject(lambda:survey_motion(old_screen),"inventory transient")
        for reason in ("player coverage","player edition","chapter accuracy"):
            bad=deepcopy(d)
            if reason=="player coverage":bad["app"]["links"].pop()
            elif reason=="player edition":
                j=next(line for line in bad["app"]["links"] if line[1]==PAIR.stem)
                j[-1]=d["clips"][PAIR.stem]["previous"]
            else:bad["app"]["chapters"]["phone"][0][2]+=.09
            fail(bad!=d,"unchanged player control")
            reject(lambda:validate_player(bad),reason)
        old=deepcopy(d["opening"])
        item=old["03-battery"]
        item.update(gap=round(item["old_gap"]),model=round(item["from_model"]))
        fail(old!=d["opening"],"unchanged layout")
        reject(lambda:validate_layout(old),"opening gap")
    print("Player",len(app["links"]),"openings",len(d["opening"]),"shots",len(SHOTS),"frames",FRAMES,"seconds",SECONDS,flush=True)

def collect(edition,browser):
    stamp=read(LOCAL/"publication.json")["blender/"+BLEND.name]
    path=ep.source(stamp["source"]).resolve()
    fail(path.parent.parent==LOCAL.resolve() and path.name==BLEND.name and stamp["sha"]==sha(BLEND)==sha(path),"invalid native revision")
    studio=path.parent.name
    jobs=["installed_fv","frame04/beni_assembly_open","frame04/manifest_check","studio02/catalog","frame04/beni_assembly",studio+"/native_check",studio+"/view","assembly_film/layout","delivery02/ui_proof","assembly_film/release_audit","web_tool/packed_check","supply_window"]
    jobs+=list(read(LOCAL/"installed_fv.json")["checksums"])
    files={x.split("/")[-1]:x for x in jobs}
    fail(len(files)==len(jobs),"repeated report name")
    files["studio_original"]="delivery02/native_check"
    files["joint_grid"]=studio+"/joint_grid"
    registry=LOCAL/"continuity/installed.json"
    shorts=read(registry) if registry.exists() else {}
    files["short_audio"]="assembly_film/sound_readback"
    if PAIR.name in shorts:
        item=shorts[PAIR.name]
        ref="continuity/"+item["job"]+"/verification"
        fail(item["review"]==sha(LOCAL/(ref+".json")) and item["sha"]==sha(PAIR),"current 08")
        files["short_audio"]=ref
        record=read(LOCAL/(ref+".json"))
        cut,=[ep.source(p) for p in record["sources"] if Path(p).name=="assembly.json"]
        files.update(bearing_path="continuity/serviceRig01/audit",service_closure="continuity/serviceRig01/closure",service_cut=cut.relative_to(LOCAL).with_suffix("").as_posix())
    if edition:
        fail(browser and all(re.fullmatch("[a-zA-Z0-9_-]+",v) for v in (edition,browser)),"use final review and browser job")
        evidence=verified_program(edition,browser)
        validate_player(evidence)
        validate_clips(evidence)
        root="continuity/"+edition
        summary=LOCAL/root/"program.json"
        summary.write_text(json.dumps(evidence,ensure_ascii=False,indent=1,allow_nan=False),encoding="utf8")
        files.update(feature_screen=root+"/feature_screen",feature_audio=root+"/mix_review",
                     feature_decode=root+"/screening",feature_comparison=root+"/comparison",film_program=root+"/program")
    RECORDS.mkdir(exist_ok=True)
    for k,v in files.items():copy_source(LOCAL/(v+".json"),RECORDS/(k+".json"))

def part_status(archive,tags,rec,opening):
    name=rec["id"]
    row=opening[name]
    keys={"ObjectID":"id","MaterialKey":"material_key","KinematicGroup":"motion","SurfaceFinish":"surface_finish","Protection":"protection","AssemblyPhase":"assembly_phase","EvidenceBasis":"confidence","MfgProcess":"mfg_process","FastenerInterface":"mount","JointType":"joint_type","MaterialName":"material_std"}
    for p,k in keys.items():
        fail(tags[p][0].attrib.get("value","")==rec[k],name+" "+p)
    fail(row[4]==rec["display_default"] and row[2]==rec["material_key"] and row[3]==rec["motion"],"native metadata "+name)
    fail(tags["Visibility"][0].get("value")==str(row[4]).lower(),"visibility "+name)
    mass=float(tags["Mass_g"][0].get("value"))
    fail(abs(mass-rec["mass_g"])<1.e-8,"mass "+name)
    shape=tags["Shape"] if "Shape" in tags else tags["Mesh"]
    payload=shape[0].get("file")
    fail(archive.getinfo(payload).file_size>0,"payload "+name)
    return mass if row[4] else 0.

def service_test(path,closure,program):
    active=program["service"]
    report=handoff("release_audit")
    fail(active["proof"]==closure["geometry"]==sha(RECORDS/"bearing_path.json"),"belt geometry")
    fail(path["frames"]==active["replaced"]==list(range(233,570)),"partial service")
    fail(set(path["sides"])=={"Left","Right"},"belt sides")
    for side,row in path["sides"].items():
        crossing=row["old_intersections"]
        old="Hip_Timing_Belt_"+side+"/Front_Torso_Shell"
        fail(crossing[old]==[*range(246,252),*range(563,566)],"crossing control")
        fail("Hip_Bearing_Clamp_"+side in row["outside"] and "Hip_Driven_Pulley_"+side in row["inside"],"axle coverage")
        fail(row["trees"]>0 and row["pair_frames"]==len(row["inside"])*len(row["outside"])*len(path["frames"]),"pair coverage")
        values=closure["axial"][side]
        fail(set(values)=={"bolt_mm","dowel_mm","clip_inner_mm","clip_outer_mm","inner_race_mm","flange_mm","end_mm"} and min(values.values())>0.,"bearing clearance")
    fail(set(closure["flex"])==set(report["endpoints"]) and set(closure["bolts"])==set(report["fasteners"]),"connection coverage")
    fail(max(max(r["plug_drift_mm"],r["solder_drift_mm"]) for r in closure["flex"].values())<.001,"wire termination")
    fail(all(a<=b for a,b in closure["intervals"].values()) and closure["return_mm"]<.00001,"service schedule")
    for p,digest in closure["sources"].items():fail(sha(ep.source(p))==digest,"release calculation")
    audio=handoff("short_audio")
    matches=[v for p,v in audio["sources"].items() if Path(p).name=="assembly.json"]
    fail(matches==[sha(RECORDS/"service_cut.json")],"08 source")
    fail(active["proof"] in audio["sources"].values(),"08 inputs")

def joint_grid(data,studio):
    fail(data["native"]==studio["file"] and data["test"]==sha(ROOT/"blender/verify_playback.py"),"grid revision")
    fail(data["proof"]==sha(RECORDS/"bearing_path.json") and data["revision"]==studio["drive_release"]["sources"],"grid source")
    path=handoff("bearing_path")["sides"]
    fail(data["sides"].keys()==path.keys(),"grid sides")
    for side,results in data["sides"].items():
        ref=path[side]
        fail(set(results)=={"101","133"},"grid size")
        for size,row in results.items():
            fail(row["trees"]>0 and row["pairs"]==len(ref["inside"])*len(ref["outside"])*int(size),"grid coverage")
            fail({r[1] for r in row["prior"]}=={"Hip_Bearing_Clamp_"+side,"Front_Torso_Shell"},"grid control")

def native(m,mutate):
    note=handoff("short_audio")
    if note.get("name")==PAIR.stem:
        path,closure,program=map(handoff,("bearing_path","service_closure","service_cut"))
        service_test(path,closure,program)
        if mutate:
            changed=deepcopy(path)
            changed["sides"].pop("Right")
            reject(lambda:service_test(changed,closure,program),"belt sides")
            faulty=deepcopy(closure)
            faulty["axial"]["Left"]["dowel_mm"]=-1.
            reject(lambda:service_test(path,faulty,program),"bearing clearance")
    reopened=handoff("beni_assembly_open")
    export=handoff("manifest_check")
    studio=handoff("native_check")
    ui=handoff("ui_proof")
    digest=sha(PARTS)
    fail(sha(CAD)==reopened["file"]==m["sources"]["cad"]==studio["cad"]==ui["sources"][CAD.name],"wrong FreeCAD assembly")
    original=handoff("studio_original")
    view=handoff("view")
    grid=handoff("joint_grid")
    joint_grid(grid,studio)
    if mutate:
        fixture=deepcopy(grid)
        fixture["sides"]["Right"]["133"]["prior"]=[]
        reject(lambda:joint_grid(fixture,studio),"grid control")
    movement=studio["drive_release"]
    fail(movement["sources"]==drive_revision(view["drive_release"])==handoff("packed_check")["drive_release"],"hip service")
    fail(movement["samples"]==136 and movement["worst"][0]<=.001 and movement["script"]==sha(ROOT/"blender/assembly_program.py"),"native hardware deformation")
    fail(sha(BLEND)==studio["file"] and studio["assembly"]==sha(RECORDS/"view.json"),"wrong Blender scene")
    fail(studio["release"]==view["take"]==handoff("release_audit")["take"]==sha(ROOT/"cad/assembly_take.py"),"changed release")
    fail(view["schedule"]==sha(RECORDS/"layout.json") and view["manifest"]==digest,"assembly timing")
    fail(ui["sources"][BLEND.name]==original["file"] and sha(MEDIA/"modules/08-sources.jpg")==ui["file"] and ui["sources"]["beni_product_F12.png"]==original["f12"],"native comparison")
    for k in ("cad","parts","drawing","assignments","count","packed","camera","look"):
        fail(original[k]==studio[k],"studio change "+k)
    fail(sha(RECORDS/"beni_assembly_open.json")==export["native"] and studio["parts"]==export["file"]==digest==handoff("release_audit")["source"],"manifest version")
    fail(studio["drawing"]==m["sources"]["scene"] and reopened["metadata"]==m["sources"]["assembly"],"reopened geometry")
    fail(studio["groups"]==reopened["groups"]==m["assembly_groups"] and not m["invalid_parts"],"assembly groups")
    fail(studio["engine"]=="BLENDER_EEVEE" and studio["look"]=="AgX - Medium High Contrast" and studio["camera"]==58. and studio["packed"]>0,"studio")
    for wheel in studio["tires"].values():
        z=wheel["z_mm"]
        fail(len(z)==2 and max(map(abs,z.values()))<.01,"wheel contact")
    index={p["id"]:p for p in m["parts"]}
    fail(index.keys()==reopened["parts"].keys() and len(index)==len(m["parts"])==m["part_count"]==studio["count"],"part index")
    materials=Counter(q["material_key"] for q in index.values())
    fail(materials==studio["assignments"]==reopened["materials"]==export["material_counts"] and len(materials)==m["material_count"],"materials")
    with ZipFile(CAD) as archive:
        fail(archive.testzip() is None,"FCStd CRC")
        xml=ElementTree.fromstring(archive.read("Document.xml"))
        kinds={o.get("name"):o.get("type") for o in xml.findall("Objects/Object") if o.get("type") in ("Part::Feature","Mesh::Feature")}
        fail(kinds.keys()==index.keys() and Counter(kinds.values())==reopened["shapes"]==m["shapes"],"geometry inventory")
        entries={o.get("name"):{p.get("name"):p for p in o.findall("Properties/Property")} for o in xml.findall("ObjectData/Object") if o.get("name") in index}
        fail(entries.keys()==index.keys(),"document properties")
        parts=reopened["parts"]
        group_names={o.get("name") for o in xml.findall("Objects/Object") if o.get("type")=="App::Part"}
        parents=[(child.get("value"),o.get("name")) for o in xml.findall("ObjectData/Object") if o.get("name") in group_names for child in o.findall("Properties/Property[@name='Group']/LinkList/Link") if child.get("value") in index]
        direct=dict(parents)
        fail(sha(RECORDS/"catalog.json")==studio["drawing"] and sha(RECORDS/"beni_assembly.json")==reopened["metadata"],"kinematic source")
        pegs=handoff("catalog")["pose"]["pegs"]
        original_rows=handoff("beni_assembly")["parts"]
        by_name={r["id"]:r for r in original_rows}
        fail(len(parents)==len(index) and direct==pegs=={k:q[0] for k,q in parts.items()},"motion parent")
        fail(by_name.keys()==index.keys() and all(by_name[k]["parent_group"]==v["parent_group"] for k,v in index.items()),"module membership")
        mass=math.fsum(part_status(archive,entries[k],r,parts) for k,r in index.items())
        fail(abs(mass-reopened["visible_mass_g"])<.0001 and abs(mass-m["cad_mass_std_wheels_g"])<.005,"installed mass")
        if mutate:
            r=deepcopy(index["Central_Hip_Motor_Bracket"])
            r["material_key"]=index["Hip_Drive_Motor_Left"]["material_key"]
            fail(r!=index[r["id"]],"ineffective material mutation")
            reject(lambda:part_status(archive,entries[r["id"]],r,parts),"MaterialKey")
    print("Native",len(index),dict(Counter(kinds.values())),len(materials),round(mass,6),len(studio["shaders"]),studio["packed"],flush=True)
    return index

def reject(call,message):
    try:call()
    except ValueError as ex:
        if message not in str(ex):raise
    else:raise ValueError("undetected "+message)

def electrical(m):
    report=handoff("installed_fv")
    fail(report["hardware_release"] is False and report["unbounded"],"missing hardware qualifications")
    for k,v in report["checksums"].items():fail(sha(RECORDS/(k+".json"))==v,"engineering report "+k)
    keys=m["sources"]
    fail(keys["report"]==sha(RECORDS/"installed_fv.json") and keys["registration"]==report["checksums"]["board_register"],"board baseline")
    boards=handoff("board_register")
    fail(boards["count"]==len(m["boards"])==handoff("assembly_check")["board_physical"],"board list")
    for k,v in handoff("manifest_check")["board_rows"].items():fail(len(m["boards"][k]["members"])==v,"board population "+k)
    study=read(MODELS/"jump_power.json")
    fail(study["study"]==sha(RECORDS/"supply_window.json") and study["cad"]==keys["cad"],"current study")
    for k,v in study["profiles"].items():
        base=next(u for u in v["points"] if u["condition"]=="recorded")
        fail(abs(report["actuators"][k]["peak_A"]-base["peak_A"])<1.e-7,"peak "+k)
    print("Verification",len(m["boards"]),"boards",len(report["checksums"]),"linked tables",report["scope"],"hardware qualification",report["hardware_release"],flush=True)

def web_assets(m,index,mutate):
    bundle=MODELS/"models_bundle.js"
    receipt=handoff("packed_check")
    fail(sha(bundle)==receipt["bundle"] and sha(PARTS)==receipt["manifest"] and receipt["cad"]==m["sources"]["cad"],"bundle revision")
    data={}
    with bundle.open(encoding="utf8") as fp:
        for raw in fp:
            label,row=raw.rstrip().split("=",1)
            fail(label.startswith("window.") and row.endswith(";"),"corrupt bundle")
            data[label[7:]]=json.loads(row[:-1])
    fail(data["BENI_MANIFEST"]==m and sha(MODELS/"pcb_layers.json")==receipt["pcb"] and data["BENI_PCB_LAYERS"]==read(MODELS/"pcb_layers.json"),"embedded index")
    drive=data["BENI_RIG"]["exploded"]
    fail(drive["drive_release"]==drive_revision(receipt["drive_release"]),"web release")
    for side in ("Left","Right"):
        key="Hip_Journal_Clip_"+side
        samples=drive["paths"][drive["objects"][key]]["weight"]
        fail(key in drive["bends"] and len(samples)==101 and samples[43]==0. and 0.<samples[44]<samples[45]<samples[46]==1.,"retainer travel")
    if mutate:
        bad=dict(drive["drive_release"])
        bad.pop("cad/assembly_service.py")
        reject(lambda:drive_revision(bad),"physical motion source")
    glb=base64.b64decode(data["BENI_GLB_B64"],validate=True)
    fail(hashlib.sha256(glb).hexdigest()==receipt["glb"],"packed geometry")
    magic,version,size,length,typ=struct.unpack("<4sIII4s",glb[:20])
    fail(magic==b"glTF" and version==2 and size==len(glb) and typ==b"JSON","glTF")
    model=json.loads(glb[20:20+length])
    names=[n["name"] for n in model["nodes"] if "mesh" in n]
    def compare(values):
        fail(len(values)==len(index)==len(model["meshes"]) and set(values)==index.keys(),"web part coverage")
    compare(names)
    if mutate:reject(lambda:compare(names[1:]+[names[1]]),"web part coverage")
    fail(len(data["BENI_RIG"]["drive"]["groups"])==receipt["articulated"],"web rig")
    fail(sha(PAIR)==handoff("short_audio")["sha"] and PAIR!=FEATURE,"short film")
    fail(STILL.read_bytes()[:2]==b"\xff\xd8","assembly illustration")
    print("Offline",len(names),"objects",len(glb),"bytes",receipt["articulated"],"articulated groups",flush=True)

def main(args):
    fail(not args.as_filmed or args.modules,"as-filmed requires modules")
    if args.modules:
        if args.as_filmed:
            print("07-motion Python | filmed sources",MOTION_SOURCES.name,flush=True)
            if args.selftest:
                p="cad/assembly_sources.py"
                reject(lambda:motion_source(ep.clean(p),PARTS),"changed motion archive")
                reject(lambda:motion_source(ep.clean("cad/absent.py")),"missing motion source")
                reject(lambda:recorded_source("07-motion.mp4",p,"0"*64,True),"changed source")
                reject(lambda:recorded_source("07-motion.mp4","../"+p,"0"*64,True),"relative identifier")
        d=media_proof(filmed=args.as_filmed)
        verify_marks(d,False)
        validate_clips(d)
        if args.selftest:
            import cv2
            from opening_balance import PACK
            cap=cv2.VideoCapture(str(LOCAL/"continuity/packFinal01"/"03-battery.mp4"))
            try:ok,frame=cap.read()
            finally:cap.release()
            fail(ok,"prior battery frame")
            sample=opening_pixels(frame,*PACK[:2])
            fail(sample!=d["opening"]["03-battery"],"unchanged battery test")
            reject(lambda:validate_layout({"03-battery":sample}),"opening gap")
            if "04-body" in d["opening"]:
                mark=d["opening"]["04-body"]
                ref=PAIR.parent/"04-body.mp4"
                film=cv2.VideoCapture(str(ref))
                ok,img=film.read()
                film.release()
                fail(ok,"body artwork")
                gap=(mark["title"]+mark["model"])//2
                shifted=img.copy()
                shifted[:,gap+32:]=img[:,gap:-32]
                shifted[:,gap:gap+32]=img[:,gap:gap+1]
                from film_readback import without_mark
                test=opening_pixels(without_mark(shifted),mark["from_title"],mark["from_model"],leader=True)
                fail(abs(test["gap"]-mark["gap"]-32)<=2,"body displacement")
                reject(lambda:validate_layout({"04-body":test}),"opening gap")
        for k,v in d["opening"].items():print(k,round(v["old_gap"],2),v["gap"],"px",flush=True)
        return
    if args.collect:collect(None if args.assembly else args.collect,args.browser)
    m=read(PARTS)
    index=native(m,args.selftest)
    electrical(m)
    web_assets(m,index,args.selftest)
    if not args.assembly:feature_review(handoff("film_program"),args.selftest)

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--collect")
    cli.add_argument("--assembly",action="store_true")
    cli.add_argument("--modules",action="store_true")
    cli.add_argument("--as-filmed",action="store_true")
    cli.add_argument("--browser")
    cli.add_argument("--selftest",action="store_true")
    main(cli.parse_args())
