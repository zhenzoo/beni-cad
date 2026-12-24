from pathlib import Path
import sys
import cv2
import numpy as np
import trail_reel as reel
from trail_reel import NAME, music, tape, legend, media, REV, ROOT, CHANGE
from trail_finish import obstacle, reject
from trail_contact import center
from trail_survey import audit, View
from beni_audio import db, rms


def impacts(buffer,reference,events):
    check = []
    for key,label in events:
        start = round(key*2000.)-192
        stop = start+2800
        track = reference[start:stop].astype("f8").mean(axis=1)
        sample = buffer[start-2176:stop+2176].astype("f8").mean(axis=1)
        signal = np.diff(track)
        actual = np.diff(sample)
        amount = np.r_[0.,np.cumsum(actual**2)]
        level = np.sqrt(np.maximum(1.e-13,amount[len(signal):]-amount[:-len(signal)]))
        y = np.correlate(actual,signal,mode="valid")/(level*max(1.e-9,np.linalg.norm(signal)))
        index = int(np.argmax(y))
        if abs(index-2176)>18 or y[index]<.72:
            raise ArithmeticError(("sound alignment",key,label,index-2176,round(y[index],4)))
        check.append(dict(frame=key,source=label,offset_samples=index-2176,score=float(y[index])))
    return check


def orange(pic,x,y,r=4):
    x,y = round(x),round(y)
    if x<r or y<r or x>=pic.shape[1]-r or y>=pic.shape[0]-r:
        raise ValueError(("truncated graphic",x,y))
    b,g,red = np.moveaxis(pic[y-r:y+r+1,x-r:x+r+1].astype(float),2,0)
    return int(np.sum((red-b>63.)&(red-g>26.)&(g>89.)&(red>164.)))


def follow(pic,track,j):
    r = track[j]
    view = View(**r["view"])
    target = view.project(center(r))
    score = orange(pic,*target)
    if score<17:
        raise ArithmeticError(("lost moving mass",j,target,score))
    tail = []
    for item in track[j-13:j+1]:
        v = center(item)
        v[0] += item["xy"][0]-r["xy"][0]
        x,y = view.project(v)
        if 671.<x<1761.:
            tail.append(orange(pic,x,y))
    if len(tail)<4 or min(tail)<4:
        raise ArithmeticError(("path visibility",j,tail))
    return min(tail)


def chart(pic,section):
    x = np.array([r["xy"][0] for r in section])
    u = 84.+464.*(x-x[0])/np.ptp(x)
    hit = {}
    for key,y in [("cog",524.),("wheel",792.)]:
        z = np.array([center(r)[2] if key=="cog" else r[key][2] for r in section])
        v = y-5.42*(z-z.mean())
        heights = []
        for a,b in zip(u,v):
            if key=="cog":
                heights.append(orange(pic,a,b,3)>3)
            else:
                row,col=round(b),round(a)
                area=pic[row-3:row+4,col-3:col+4]
                heights.append(np.sum(area.min(axis=2)>162)>3)
        hit[key]=float(np.mean(heights))
        if hit[key]<.94:
            raise ArithmeticError(("curve",key,hit[key]))
    return hit


def transfer(frame,delta):
    proof = media.get(media.TAKES/"tiresAll02/shots.json")["frames"]
    rows = [proof[f"pinch_{j:04}"]["readback"] for j in range(40,43)]
    rows.extend(proof[f"swap_{j:04}"]["readback"] for j in range(3))
    steps = np.diff([s["old"][1] for s in rows])
    spacing = np.diff([s["time"] for s in rows])
    angles = [s["hub_phase"] for s in rows]
    if not np.allclose(spacing,1/24,atol=1.e-6) or np.ptp(angles)>.00001:
        raise ValueError("spindle discontinuity")
    if min(steps)<=0 or abs(steps[2]-steps[1])>.15 or abs(steps[3]-steps[2])>.25:
        raise ValueError("disengagement")
    before,value,after = delta[frame-1:frame+2]
    if not after<=value<=before or abs(value-(before+after)*.5)>.8:
        raise ArithmeticError("moving joint")
    return dict(travel_mm=steps.tolist(),samples=[before,value,after],tick_s=float(spacing[2]))


def examine(job,survey):
    cv2.setNumThreads(2)
    folder = media.OUT/job
    movie = folder/(NAME+".mp4")
    route = media.get(folder/"route.json")
    doc = media.get(folder/"verification.json")
    if media.sha(movie)!=doc["sha"] or route["sha"]!=doc["sha"]:
        raise ValueError("master")
    film,paths,marks,cues = reel.journey(route["drive"],route["field"])
    if marks!=route["marks"] or doc["frames"]!=len(film):
        raise ValueError("frames")
    track = paths[1]["frames"]
    if not np.isclose(tape.verify_mass()["offroad"]["mass_kg"],paths[1]["results"]["mass"]["offroad"]["mass_kg"]):
        raise ValueError("mass")
    probe = REV/survey/"survey.json"
    check = media.get(probe)
    reel.sources(check["origins"])
    if check["track"]!=media.sha(REV/route["field"]/"track.json") or check["frames"]!=len(track):
        raise ValueError("ground evidence")
    lawn = audit(track[:tape.N+1])
    edge = obstacle(track)
    if check["first_hit"]!=edge["strike_frame"]:
        raise ArithmeticError("impact instant")
    original,events = music.mix(film,marks["grass"],CHANGE,cues)
    if events!=route["sound"]:
        raise ValueError("music clock")
    wave = media.audio(movie)
    hits = impacts(wave,original,events)
    negative = reject(track)
    for name,wrong in (("silence",np.zeros_like(wave)),("sound drift",np.roll(wave,2000,axis=0))):
        if np.array_equal(wrong,wave):
            raise ValueError("injection")
        try:
            impacts(wrong,original,events)
        except ArithmeticError as e:
            if e.args[0][0]!="sound alignment":
                raise
            negative.append(name)
        else:
            raise ArithmeticError("unseen "+name)
    moving = transfer(marks["swap"],doc["delta"])
    bad = list(doc["delta"])
    bad[marks["swap"]] = 2.*max(moving["samples"])
    try:
        transfer(marks["swap"],bad)
    except ArithmeticError as exc:
        if str(exc)!="moving joint":
            raise
        negative.append("wheel discontinuity")
    else:
        raise ValueError("missed swap jump")
    for k in ("drive","release","grass","launch","land","hit"):
        if doc["delta"][marks[k]]>(6. if k in ("drive","release","grass") else 19.):
            raise ArithmeticError(("seam",k,doc["delta"][marks[k]]))
    samples = {}
    first = marks["grass"]
    stop = marks["level"]
    chart_hit = None
    cap = cv2.VideoCapture(str(movie))
    cap.set(cv2.CAP_PROP_POS_FRAMES,marks["uneven"]+13)
    for i in range(marks["uneven"]+13,stop+1):
        ok,pic = cap.read()
        if not ok or round(cap.get(cv2.CAP_PROP_POS_FRAMES))!=i+1:
            raise IOError(i)
        samples[i] = follow(pic,track,i-first)
        if i==stop:
            section = track[lawn["first"]:lawn["last"]+1]
            chart_hit = chart(pic,section)
            wrong = pic.copy()
            wrong[390:900,65:575] = (20,18,16)
            if np.array_equal(wrong,pic):
                raise ValueError("no plot")
            try:
                chart(wrong,section)
            except ArithmeticError as e:
                if e.args[0][0]!="curve":
                    raise
                negative.append("missing graph")
            else:
                raise ArithmeticError("graph")
    cap.release()
    if not chart_hit or len(samples)<60:
        raise ValueError("samples")
    result = dict(sha=doc["sha"],code=media.sha(Path(__file__)),survey=media.sha(probe),clock=marks,
                  lawn=lawn,curb=edge,sound=hits,transfer=moving,negative=negative,follow=len(samples),minimum=min(samples.values()),chart=chart_hit)
    media.dump(folder/"screening.json",result)
    print("screen",len(samples),chart_hit,"sound",min(x["score"] for x in hits),negative,flush=True)


if __name__=="__main__":
    examine(*sys.argv[1:])
