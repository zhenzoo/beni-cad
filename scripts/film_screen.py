import sys
import math
from pathlib import Path
from collections import Counter
import cv2
import numpy as np
import continuity_media as media
import feature_continuity as audit
import film_score as score
from film_reel import load_rows,BASE
from film_cards import FEED,live
from film_paths import original,reveal,FADE,SIZE
from film_brake import assemble,approach,endcap,motion
from film_edition import FILM,SHOTS,MARK,MAP,NAME,ROOT,DATA,LENGTH,RATE,events,get,sha
from assembly_sources import dump
from feature_master import piece
from film_brand import contrast,visible
from film_readback import timestamps
from shot_design import View


def image_error(img,j):
    r = original("silicon",j)
    x,y,w,h = FEED
    ref,label = live(j)
    if label!=r["plate"]:
        raise ValueError(("plate",j))
    display = img[y:y+h,x:x+w]
    expected = r["anchors"]["PCB_Sensor_U1_Pixel"]["world"]
    view = View(**r["view"])
    corners = [(0,0),(w-1,0),(w-1,h-1),(0,h-1)]
    p = np.float32([view.project(np.add(expected,[.014,(u/(w-1)-.5)*9.806,(.5-v/(h-1))*5.5159])) for u,v in corners])
    H = cv2.getPerspectiveTransform(p,np.float32(corners))
    sensor = cv2.warpPerspective(img,H,(w,h),flags=cv2.INTER_LINEAR)
    def corr(a,b):
        def grey(tile):
            q = cv2.cvtColor(tile,cv2.COLOR_BGR2GRAY)
            return cv2.resize(q[10:-10,12:-12],(102,54),interpolation=cv2.INTER_AREA).ravel()
        return float(np.corrcoef(grey(a),grey(b))[0,1])
    shown = corr(display,ref)
    upright = corr(sensor[::-1,::-1],display)
    inverted = corr(sensor,display)
    if shown<.87 or upright<.78 or upright<inverted+.18:
        raise ArithmeticError(("picture direction",j,shown,upright,inverted))
    return [j,round(shown,4),round(upright,4),round(inverted,4)]


def covered(record,index):
    hidden = []
    for x,y in record["points"]:
        if not (0<x<1920 and 0<y<1080):
            raise ValueError(("pointer outside",index))
        for name,(a,b,c,d) in record["boxes"]+[["Mondo",[79,40,636,118]]]:
            if a<x<c and b<y<d:
                hidden.append([index,name,x,y])
    for name,(a,b,c,d) in record["boxes"]:
        if min(a,b,1920-c,1080-d)<26 or a<652 and b<132:
            raise ValueError(("title position",index,name))
    return hidden


def port(notes):
    shot = SHOTS["ears"]
    book = get(piece(shot.start,shot.end).with_suffix(".json"))
    tests = []
    for source in book["frames"][-13:]:
        i = MAP[source["frame"]]
        entry = notes[str(i)]
        result = audit.port_trace(dict(source,points=entry["points"]))
        result["frame"] = i
        tests.append(result)
    p = original("pdm",0)
    for j in range(15):
        q = original("pdm",j)
        if q["housing_level"]>0. and q["section_level"]>0.:
            raise ValueError("section before shell")
    if p["housing_level"]!=1. or original("pdm",14)["section_level"]<.94:
        raise ValueError("acoustic path")
    if FILM[MARK["board"]-1].j!=0 or FILM[MARK["exit"]].j!=46:
        raise ValueError("microphone return")
    return dict(measured=tests,max_error_px=max(s["error_px"] for s in tests),
                open_frame=MARK["pdm"],restore_frame=MARK["board"]-1)


def junction(row):
    prior = approach()
    center = View(**prior["view"]).project(prior["wheel"])
    next_center = View(**row["view"]).project(row["wheel"])
    shift = float(np.linalg.norm(np.subtract(center,next_center)))
    if shift>.75:
        raise ArithmeticError(("wheel jump",shift))
    return shift


def alignment(before,after):
    def robot(f):
        return cv2.cvtColor(f[360:960,900:1500],cv2.COLOR_BGR2GRAY).astype("f4")
    prior = robot(before)
    offset,confidence = cv2.phaseCorrelate(prior,prior)
    if np.linalg.norm(offset)>.01 or confidence<.99:
        raise ValueError("registration control")
    shift,strength = cv2.phaseCorrelate(prior,robot(after))
    area = np.s_[730:945,240:900]
    track = float(cv2.absdiff(before[area],after[area]).mean())
    if np.linalg.norm(shift)>.75 or strength<.94 or track>=1.:
        raise ArithmeticError(("decoded wheel jump",shift,strength,track))
    return dict(shift_px=list(shift),correlation=strength,track_mae=track)


def rollout(sequence,registered):
    measured = []
    for tag,row in sequence.items():
        if tag[0]!="recover" and not endcap(row):
            continue
        r = registered[tag][2]
        source = motion(row)
        if not np.allclose(r["root_mm"],source["base"],rtol=0,atol=.001):
            raise ValueError(("recovery center",tag))
        measured.append((r["imprint"],tuple(r["origin"]),abs(r["residual"])))
    if len(set(z[:2] for z in measured))!=1 or len(measured)<=SHOTS["recover"].frames:
        raise ValueError("moving tyre marks")
    current = junction(motion(sequence["recover",0]))
    try:
        junction(original("recover",0))
    except ArithmeticError as exc:
        if exc.args[0][0]!="wheel jump":
            raise
        previous = exc.args[0][1]
    else:
        raise ValueError("camera control missed")
    return dict(original_px=previous,revised_px=current,residual_mm=max(z[2] for z in measured),
                poses=len(measured),imprint=measured[0][0])


def registration(job,names):
    registered,paths = load_rows(names)
    sequence = assemble()
    for key,source in registered.items():
        f,h,pose = source
        if sha(f)!=h:
            raise ValueError(("reshoot changed",key))
        if "yaw" in pose and abs(pose["yaw"]-sequence[key]["head"])>.00001:
            raise ValueError(("bearing",key))
        if abs(pose.get("residual",0.))>.065:
            raise ValueError(("floor",key))
    motor = {}
    for name,n in SIZE.items():
        positions = []
        for j in range(n):
            mode,f = reveal(FADE[name],j)
            a = registered[name+"A",j][2]
            if mode[0]!=a["type"] or f!=a["fraction"]:
                raise ValueError(("stage",name,j))
            if f:
                b = registered[name+"B",j][2]
                if a["view"]!=b["view"] or mode[1]!=b["type"] or f!=b["fraction"]:
                    raise ValueError(("unaligned shell",name,j))
            positions.append(View(**a["view"]))
        d = [abs(math.log(b.height_mm/a.height_mm)) for a,b in zip(positions,positions[1:])]
        step = [abs(b.az-a.az) for a,b in zip(positions,positions[1:])]
        if max(d)>.18 or max(step)>5.9:
            raise ValueError(("camera step",name,max(d),max(step)))
        motor[name] = dict(first=MARK[name],frames=n,take=FADE[name],angle=max(step),height_log=max(d))
    return motor,rollout(sequence,registered)


def examine(job):
    folder = media.safe_job(job)
    movie = folder/(NAME+".mp4")
    edit = get(folder/"edit.json")
    rec = get(folder/"verification.json")
    source = get(BASE/"film_program.json")
    if sha(movie)!=edit["sha"] or rec["sha"]!=edit["sha"] or rec["previous"]!=source["master"]:
        raise ValueError("picture version")
    if any(sha(ROOT/p)!=h for p,h in rec["sources"].items()):
        raise ValueError("changed take")
    if rec["frames"]!=LENGTH or edit["source_map"]!=MAP or edit["marks"]!=MARK or edit["source"]!=events()["source"]:
        raise ValueError("chapter order")
    refs = folder/"reference.npy"
    if sha(refs)!=edit["reference"]:
        raise ValueError("reference")
    before = np.load(refs,mmap_mode="r")
    notes = edit["notes"]
    angles,stop = registration(job,edit["camera_jobs"])
    physical = audit.physics()
    aperture = port(notes)
    timestamps(movie,LENGTH)
    report = {k:dict(samples=0,frames=0,blank=[],tips=[],flicker=[],largest_change=[0,0.]) for k in MARK}
    plates,delta,psnr = [],[],[]
    braking = None
    last = prior = None
    control = False
    for i,frame in enumerate(media.video_frames(movie)):
        row = FILM[i]
        group = report[row.scene]
        if i==MARK["recover"]-1:
            braking = frame.copy()
        elif i==MARK["recover"]:
            stop["decoded"] = alignment(braking,frame)
            braking = None
        visible(contrast(frame,NAME))
        pic = media.small(frame)
        quality = cv2.PSNR(before[i],pic)
        if quality<32.:
            raise ArithmeticError(("frame match",i,quality))
        psnr.append([i,round(quality,4)])
        motion = float(cv2.absdiff(pic,last).mean()) if i else 0.
        delta.append(round(motion,4))
        if abs(motion-rec["delta"][i])>.0001:
            raise ArithmeticError("decode repeatability")
        group["frames"] += 1
        if not row.hold:
            group["samples"] += 1
            r = notes[str(i)]
            if r["scene"]!=row.scene or r["local"]!=row.j:
                raise ValueError(("text timing",i))
            group["tips"].extend(covered(r,i))
        if motion>group["largest_change"][1]:
            group["largest_change"] = [i,round(motion,4)]
        if prior is not None:
            strength = min(motion,delta[i-1])
            if strength>3.:
                side = float(cv2.absdiff(pic,prior).mean())
                if side<.58*strength:
                    group["flicker"].append([i-1,round(strength,4),round(side,4)])
        if cv2.cvtColor(pic,cv2.COLOR_BGR2GRAY).std()<8.:
            group["blank"].append(i)
        if row.scene=="silicon" and 18<=row.j<=35:
            plates.append([i,*image_error(frame,row.j)])
            if not control:
                false = frame.copy()
                x,y,w,h = FEED
                false[y:y+h,x:x+w] = false[y:y+h,x:x+w][::-1,::-1]
                if np.array_equal(false,frame):
                    raise ArithmeticError("bad preview injection")
                try:
                    image_error(false,row.j)
                except ArithmeticError as exc:
                    if exc.args[0][0]!="picture direction":
                        raise
                    control = True
                else:
                    raise ValueError("reversed feed")
        prior,last = last,pic
    if not control or len(psnr)!=LENGTH or len(plates)<30:
        raise ValueError(("picture total",len(psnr),len(plates)))
    joins = {k:[j,delta[j]] for k,j in MARK.items() if j}
    reasons = {k:[r["blank"],r["tips"],r["flicker"]] for k,r in report.items() if r["blank"] or r["tips"] or r["flicker"]}
    print("handoffs",joins,"review",str(reasons)[:550],flush=True)
    counts = Counter(r.scene for r in FILM)
    if any(v["frames"]!=counts[k] for k,v in report.items()):
        raise ValueError("coverage")
    if any(report[k]["samples"]!=s.frames for k,s in SHOTS.items()):
        raise ValueError("dropped original")
    for k in (*SIZE,"exit","scale","follow","window","depth","step","ears","pdm","isp","recover","screws"):
        if joins[k][1]>5.8:
            raise ArithmeticError(("join",k,joins[k]))
    if reasons:
        raise ArithmeticError(("screening",reasons))
    print("frame review",min(a[1] for a in psnr),len(plates),min(a[3] for a in plates),flush=True)
    data = get(folder/"score.json")
    sound = score.evidence(folder,media.audio(movie))
    if sound!=get(folder/"sound_readback.json"):
        raise ValueError("sound review")
    timing = dict(sha=edit["sha"],mix=sound["score"],seconds=LENGTH/RATE,channel_snr_db=rec["snr"],
                  peak_db=rec["peak"],angles=sum(len(v) for v in data["motors"].values()),location=sound["audit"],
                  contacts=data["contacts"],alignments=sound["alignments"],score=data["music"])
    decode = dict(sha256=edit["sha"],seconds=LENGTH/RATE,frames=LENGTH,fps=RATE,blank=[],
                  drawing=edit["drawing"],chapter_frames=MARK,reference=edit["reference"])
    checks = dict(inputs=source["tracks"],source=sha(Path(__file__)),engineering=physical,frames=LENGTH,
                  shots={k:report[k] for k in SHOTS},transfer={k:v for k,v in report.items() if k not in SHOTS},
                  camera=angles,stop=stop,seams=joins,orientation=plates,port=aperture,sha=edit["sha"],takes=edit["poses"],
                  source_seconds=len(MAP)/RATE,timeline=events()["source"])
    dump(folder/"mix_review.json",timing)
    dump(folder/"screening.json",decode)
    dump(folder/"comparison.json",dict(shot=edit["sha"],reference=edit["reference"],differences=psnr))
    dump(folder/"feature_screen.json",checks)


if __name__=="__main__":
    cv2.setNumThreads(2)
    examine(sys.argv[1])
