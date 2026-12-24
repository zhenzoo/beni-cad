from pathlib import Path
import json
import hashlib
import numpy as np
import cv2

from archive_leg import ORIGINAL,DATA,ROOT,sha,read


def extract(target):
    from calibrate_drive import EVIDENCE,VIDEO
    calibration=read(ORIGINAL/"calibration.json")
    shots=read(ORIGINAL/"leg_observation.json")["motion"]
    links=read(ORIGINAL/"drive09/linkage.json")
    proof=read(ORIGINAL/"drive09/transmission.json")
    motor=read(ORIGINAL/"power02/winding_estimate.json")
    assert links["sha256"]==proof["sha256"]
    assert all(row["count"]==1963 for row in links["sides"].values())
    picks={key:calibration[key] for key in ("driver","driven","marking","estimated")}
    frames={}
    for key in ("marking","driver"):
        ref=picks[key]
        file=EVIDENCE/ref["frame"]
        assert sha(file)==ref.get("sha256",sha(file))
        frames[key]=np.frombuffer(file.read_bytes(),np.uint8)
        ref["sha256"]=sha(file)
    clip=cv2.VideoCapture(str(VIDEO))
    x,y,r,b=shots["roi"]
    for j,point in enumerate(shots["manual_points"]):
        clip.set(cv2.CAP_PROP_POS_MSEC,1000*point["time"])
        ok,frame=clip.read()
        assert ok
        roi=frame[y:b,x:r]
        assert hashlib.sha256(roi.tobytes()).hexdigest()==point["sha256"]
        frames["stroke"+str(j)]=roi
    for j,ref in enumerate(picks["driven"]):
        clip.set(cv2.CAP_PROP_POS_MSEC,1000*ref["t"])
        ok,frame=clip.read()
        assert ok
        x,y,r,b=ref["roi"]
        saved=frame[y:b,x:r]
        w=ref["width"]
        pixels=cv2.resize(saved,(w,round(w*(b-y)/(r-x))),interpolation=cv2.INTER_AREA)
        assert hashlib.sha256(pixels.tobytes()).hexdigest()==ref["frame_hash"]
        frames["groove"+str(j)]=pixels
    clip.release()
    assert frames["stroke0"].shape==(570,1035,3)
    meta=dict(calibration=picks,motion=shots,link_history=links,negative=proof["sides"]["Left"],
              old_winding=motor,source=sha(VIDEO))
    dest=target/"drive-study.npz"
    target.mkdir(exist_ok=True,parents=True)
    with dest.open("wb") as stream:
        np.savez_compressed(stream,summary=np.array(json.dumps(meta,ensure_ascii=False)),**frames)
    print(dest.name,dest.stat().st_size,sha(dest))


if __name__=="__main__":
    extract(DATA/"series")
