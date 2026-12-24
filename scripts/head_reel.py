from pathlib import Path
from functools import lru_cache
from dataclasses import replace
import sys
import numpy as np
import cv2
import head_relay as plan
import head_optics as optical
import head_cues as run
import head_plates as plate
import continuity_media as media
from camera_relay import label, ease
from chapter_reel import dependencies, sequence, BASE
from relay_media import load_pass, entrance, REV
from film_brand import brand, lockup
from beni_audio import SOURCES, verify
from head_relay import STORY, WORK
from field_director import mask_plate
import entry_sequence as entry
import field_director as old

NAME = "06-head"
RAW = {"card","shut","camera","group","mic","seal","cone","seat","rotor","tail"}


def stock(j):
    k = "chamber" if 591<=j<=647 or 683<=j<=720 else "rotor" if 721<=j<=790 else "shots"
    q = 251 if 252<=j<=264 else j
    return STORY/k/f"{q:04}.png"


@lru_cache(10)
def still(k):
    m = stock(k)
    return plate.still(m),media.get(m.with_suffix(".json"))


def mounted(key,j):
    raw,data = still(j)
    if key in ("shut","seal","seat"):
        img = cv2.resize(raw,(1920,1080),interpolation=cv2.INTER_CUBIC)
        if key=="shut":
            mask_plate(img,757,.91)
        return img
    return old.annotate(j,raw,data)[0]


def lettering(c,pic,sound):
    key,j = c.key,c.j
    if key=="slot":
        if j<=8:
            plate.tone(pic,1.-ease(j,0,8),686,.41)
        if j>=64:
            plate.tone(pic,ease(j,64,72),757,.91)
    elif key=="front" and j<=9:
        plate.tone(pic,1.-ease(j,0,9),757,.91)
    elif key=="front" and j>=57:
        return plate.runner(pic,j-57)
    elif key=="watch":
        ans = plate.runner(pic,j+22)
        plate.tone(ans,ease(j,7,13),699,.84)
        return ans
    elif key=="glass":
        if j<=10:
            plate.tone(pic,1.-ease(j,0,10),699,.84)
        if j>=31:
            plate.tone(pic,ease(j,31,40),676,.53)
    elif key=="light" and j<=9:
        plate.tone(pic,1.-ease(j,0,9),676,.53)
    elif key=="rays":
        return plate.light_path(pic,j)
    elif key=="image":
        return plate.sensing(pic,j)
    elif key in ("a350","x5"):
        return plate.silicon(pic,j,key)
    elif key=="hear":
        return sound.show(pic,j)
    elif key=="hole" and 41<=j<=64:
        return plate.port(pic,c.shot.view,j-41+(15 if j>52 else 0))
    elif key=="inlet":
        return plate.port(pic,c.shot.view,j+12)
    elif key=="duct":
        return plate.guide(pic,c.shot.view,j)
    elif key=="membrane" and j<16:
        return plate.guide(pic,c.shot.view,j,True)
    elif key=="film":
        return plate.diaphragm(pic,j)
    elif key=="surface" and j<=14:
        return plate.diaphragm(pic,j+38,c.shot.view)
    return pic


def residual(a,b):
    from cv2 import resize,INTER_AREA,INTER_CUBIC,GaussianBlur
    def low(a):
        return GaussianBlur(resize(a,(240,135),interpolation=INTER_AREA).astype("f4"),(0,0),2.4)
    delta = low(a)-low(b)
    return resize(delta,(1920,1080),interpolation=INTER_CUBIC)


def tint(b,d,level):
    return np.rint(np.clip(b+d*level,0.,255.)).astype("u1")


def balance(draw,timeline):
    banks = {}
    cut = run.idx("slot")
    start = cut-13
    if any(c.key!="entry" or c.j!=125 for c in timeline[start:cut]):
        raise ArithmeticError("gimbal alignment")
    axis = timeline[cut].shot
    view = plan.old(71)
    if abs(axis.lift-plan.record(71)["yaw"])>.001 or abs(view.az-axis.view.az)>.1 or abs(view.height_mm-axis.view.height_mm)>.18:
        raise ArithmeticError("gimbal pose")
    shell = draw(timeline[start]),draw(timeline[cut])
    durations = {"front":5,"glass":6}
    for i,key in run.cuts():
        if key not in durations:
            continue
        a,b = draw(timeline[i-1]),draw(timeline[i])
        delta = residual(a,b)
        for j in range(durations[key]):
            banks[i+j] = (delta,.89*(1.-ease(j,0,durations[key])))
    def apply(i):
        if start<i<cut:
            return media.reveal(*shell,ease(i,start,cut),1.44)
        pic = draw(timeline[i])
        if i in banks:
            return tint(pic,*banks[i])
        return pic
    return apply


def original_keys(s):
    return [(s.name,s.j,layer) for layer in s.faces]


def reconcile(pic,s,crops):
    if not crops or not optical.optical(s):
        return pic
    offsets = {"slot":1.-ease(s.j,30,35),"front":ease(s.j,51,56),"light":1.-ease(s.j,6,15),
               "speaker":ease(s.j,21,26)*(1.-ease(s.j,50,57)),"yaw":ease(s.j,25,31)}
    mix = offsets.get(s.name,1.)
    if mix<.0001:
        return pic
    x,y,q = optical.box(s)
    u,v = max(-x,-q),max(-y,-q)
    b,d = min(1920-x,q),min(1080-y,q)
    if b<=u or d<=v:
        return pic
    region = pic[y+v:y+d,x+u:x+b]
    clips = []
    for k in original_keys(s):
        if k not in crops:
            clips.append(None)
            continue
        patch = media.raw((crops[k],))[540+v:540+d,960+u:960+b]
        if region.shape!=patch.shape or np.mean(patch)<2:
            raise ValueError(("lens patch",s.name,s.j))
        clips.append(patch)
    if all(x is None for x in clips):
        return pic
    tile = next(x for x in clips if x is not None)
    if len(clips)==2:
        if clips[0] is None:
            mix *= s.weight
        elif clips[1] is None:
            mix *= 1.-s.weight
        else:
            tile = media.reveal(*clips,s.weight,1.45)
    iy,ix = np.ogrid[v:d,u:b]
    radial = np.maximum(np.abs(ix),np.abs(iy)) if s.name=="light" else np.hypot(ix,iy)
    alpha = np.clip((q-radial)/(.24*q),0.,1.)
    alpha = (mix*alpha*alpha*(3.-2.*alpha)).astype("f4")[:,:,None]
    region[:] = np.rint(region+(tile.astype("f4")-region)*alpha).astype("u1")
    return pic


def prepare(source,small=None,macro=None,align=None,partial=False):
    entry.Text = plate.Caps
    old.Text = plate.Caps
    plan.verify()
    raw = run.program()
    audio = plate.ThreeMics()
    intro,opened = entrance(6)
    main,paths,frames = load_pass(source,plan.passes(),partial)
    paths.extend(opened)
    patches = {}
    if align:
        spin,src,_ = load_pass(align,optical.turn(),partial)
        paths.extend(src)
    if not partial and not (small and macro and align):
        raise RuntimeError("missing optical or rotor renders")
    for big,job in enumerate([small,macro]):
        if not job:
            continue
        layers = optical.crops(bool(big))
        seen = set()
        for source_name in job.split("+"):
            _,items,records = load_pass(source_name,layers,True)
            if seen.intersection(records):
                raise ArithmeticError("duplicate ray pass")
            seen.update(records)
            paths.extend(items)
            for s in layers:
                for side,face in enumerate(s.faces):
                    r = records.get(label(s,side))
                    if r:
                        if list(optical.box(s))!=r["state"]["disc"]:
                            raise ValueError("optical axis")
                        patches[s.name,s.j,face] = REV/source_name/r["file"]
        if not partial and seen!={label(s,index) for s in layers for index in range(len(s.faces))}:
            raise ArithmeticError("incomplete optics")
    if not partial:
        paths.extend([Path(__file__),*[Path(item.__file__) for item in (plan,optical,plate,run,old)],
                      BASE/(NAME+".mp4"), SOURCES/"spec.wav",STORY/"run.json",STORY/"picture.json",
                      STORY.parent/"spatial.npz",STORY.parent/"capture.m4a",STORY.parent/"capture.json",
                      WORK/"lens05"/"rays.npz",WORK/"swivel02"/"details.json"])
        paths.extend(media.ROOT/"scripts"/(k+".py") for k in ("drive_sequence","field_sound","drive_sound","runner_clock","beni_audio","field_plates"))
        paths.extend(stock(c.j) for c in raw if c.key in RAW)
        paths.extend(stock(c.j).with_suffix(".json") for c in raw if c.key in RAW)
        paths.extend(sorted((STORY/"source").glob("*.png")))
    lockup(NAME)
    @lru_cache(13)
    def fixed(key,j):
        s = stations[key,j]
        if key=="surface" and len(s.faces)==2:
            lo,hi = (25,39) if j<40 else (43,60)
            s = replace(s,weight=.72*(j-lo)/(hi-lo)+.28*s.weight)
        return reconcile(main(s),s,patches)
    stations = {(s.name,s.j):s for s in plan.passes()}
    def pic(c):
        if c.key=="entry":
            return entry.lettering(6,c.j,intro(c.j)[0])
        if c.key in RAW:
            return mounted(c.key,c.j)
        if c.key=="align":
            return spin(c.shot)
        layer = fixed(c.shot.name,c.shot.j).copy()
        return lettering(c,layer,audio)
    return pic,dependencies(paths),len(frames),len(patches)


def author(name,sources):
    cv2.setNumThreads(2)
    draw,files,n_frames,n_optics = prepare(*sources)
    timeline = run.program()
    n = len(timeline)
    wave,span,parts,md = run.sound()
    balanced = balance(draw,timeline)
    def fn(i):
        return brand(balanced(i),NAME)
    doc = media.author(name,NAME,sequence(fn,n),wave,n,files,bt=False)
    folder = media.OUT/name
    decoded = media.audio(folder/(NAME+".mp4"))
    proof = verify(decoded[span],*parts)
    if not all(proof["checks"].values()):
        raise ArithmeticError(("footfalls",proof))
    a,b,steps = parts
    bad = {"missing":not verify(b,*parts)["checks"]["audible_steps"],
           "unducked":not verify(a+steps,*parts)["checks"]["duck"],
           "backwards":not verify(b+steps[::-1],*parts)["checks"]["approach"]}
    if not all(bad.values()):
        raise ArithmeticError("invalid listening tests")
    marks = [[i,k,round(i/24,3),round(doc["delta"][i],3)] for i,k in run.cuts()]
    media.dump(folder/"route.json",dict(sha=doc["sha"],cuts=marks,passes=sources,frames=n_frames,reflection=n_optics,
                                       points=plan.verify(),audio=proof,rejected=bad,mics=md,source=media.get(STORY/"run.json")["acoustics"]))
    print("audio",proof,"edits",marks,flush=True)


if __name__=="__main__":
    author(sys.argv[1],sys.argv[2:])
