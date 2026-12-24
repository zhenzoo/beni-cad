from pathlib import Path
import sys
import numpy as np
import cv2
import head_plates as plate
import head_cues as run
import head_relay as p
import continuity_media as media
import runner_clock as runner
from field_sound import still


def orientation(img,detail):
    x,y,u,v = plate.window()
    panel = img[y:v,x:u]
    inset = img[377:647,79:559]
    values = []
    for area,tile in ((panel,detail),(inset,detail[::-1,::-1])):
        thumb = cv2.resize(tile,area.shape[:2][::-1],interpolation=cv2.INTER_AREA)
        values.append([float(cv2.PSNR(area,other)) for other in (thumb,thumb[::-1],thumb[:,::-1],thumb[::-1,::-1])])
    if any(val[0]<19. or val[0]<max(val[1:])+2.1 for val in values):
        raise ValueError(("image orientation",values))
    return values


def examine(job):
    folder = media.OUT/job
    doc = media.get(folder/"verification.json")
    cuts = media.get(folder/"route.json")
    video = folder/(doc["name"]+".mp4")
    if not media.sha(video)==doc["sha"]==cuts["sha"] or len(run.program())!=doc["frames"]:
        raise ValueError("edition")
    first = run.idx("image",9)
    end = run.idx("image",48)
    start = run.idx("hear")
    hearing,acoustics = runner.sounded()
    clock = np.array(acoustics["clock"])-runner.DATE0
    if [hearing[i]["source"] for i in clock]!=runner.CONTACT.tolist():
        raise ArithmeticError("footfall")
    source = media.get(p.STORY/"picture.json")["bayer"]
    if [m[0] for m in source]!=list(range(331,371)) or any(m[-2]<m[-1]+4. for m in source):
        raise ArithmeticError("Bayer")
    panels = []
    aud = []
    cap = cv2.VideoCapture(str(video))
    for i in [*range(first,end+1),*[start+int(j) for j in clock]]:
        if i==first or i>end:
            cap.set(cv2.CAP_PROP_POS_FRAMES,i)
        ok,img = cap.read()
        if not ok or round(cap.get(cv2.CAP_PROP_POS_FRAMES))!=i+1:
            raise IOError(i)
        if i<=end:
            tile = plate.plate(331+i-first)
            panels.append(orientation(img,tile))
            if i==first+18:
                for flip in (tile[::-1],tile[::-1,::-1],tile[:,::-1]):
                    if np.array_equal(flip,tile):
                        raise ArithmeticError("no change")
                    try:
                        orientation(img,flip)
                    except ValueError:
                        continue
                    raise ArithmeticError("wrong image passed")
        else:
            raw = plate.plate(runner.DATE0+i-start)
            target = cv2.resize(raw,(450,800),interpolation=cv2.INTER_LANCZOS4)
            area = img[171:971,78:528]
            error = float(cv2.PSNR(area,target))
            if error<24. or error<cv2.PSNR(area,target[::-1])+5.:
                raise ArithmeticError(("source clock",i,error))
            aud.append([i,round(i/24.,4),round(error,2)])
    cap.release()
    if len(aud)!=5 or len(panels)!=40 or not all(cuts["rejected"].values()):
        raise ValueError("coverage")
    sequence = run.program()
    def landmark(k):
        return [run.idx(k),round(run.idx(k)/24.,3)]
    edges = []
    start = 0
    for i,k in run.cuts():
        if i:
            edges.append((k,i,doc["delta"][i]))
            if doc["delta"][i]>6.:
                raise ValueError(("join",k,i,doc["delta"][i]))
    if any(s.key=="seal" and s.j<591 for s in sequence):
        raise ValueError("mic reset")
    course = [s for s in sequence if s.key=="hole" and s.j==52]
    if len(course)!=1 or not np.allclose(course[0].shot.view.target,p.PORT):
        raise ValueError("outer opening")
    data = np.array(panels)
    report = dict(sha=doc["sha"],carrier=doc["name"],sensor_frames=[first,end],count=len(panels),
        orientation_margin_db=float(np.min(data[:,:,0]-np.max(data[:,:,1:],axis=2))),
        steps=aud,skew_ms=acoustics["skew_ms"],mics=plate.ThreeMics().tips,
        aperture=p.PORT,diaphragm=p.MEMBRANE,depth_mm=p.OUTER[0]["depth_mm"],
        labels={k:landmark(k) for k in ("group","rays","image","a350","x5","hear","inlet","duct","film","surface","speaker","rotor")},
        max_boundary=max(edges,key=lambda e:e[-1]),source=media.sha(Path(__file__)))
    media.dump(folder/"screening.json",report)
    print(report)


if __name__=="__main__":
    examine(sys.argv[1])
