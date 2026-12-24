from pathlib import Path
import numpy as np
import cv2
import json
import subprocess
import hashlib
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/"reference"/"videos"
STILLS=BASE/"kpopRC_teardown_detail"
VIDEO=BASE/"kpopRC_teardown"/"kpoprc_teardown.mp4"
OUT=ROOT/"deliveries"/"video1_frames"/"engineering"/"frame_index.json"


def signatures(a):
    n=np.asarray(a,dtype=np.float32).reshape((-1,64*36))
    return n


def run():
    files=sorted(STILLS.glob("td_*.jpg"))
    samples=np.array([cv2.resize(cv2.imread(str(p),cv2.IMREAD_GRAYSCALE),(64,36),interpolation=cv2.INTER_AREA) for p in files])
    src=signatures(samples)
    cap=cv2.VideoCapture(str(VIDEO))
    fps=cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    cmd=["ffmpeg","-v","error","-threads","4","-i",str(VIDEO),"-vf","select=not(mod(n\\,6)),scale=64:36:flags=area,format=gray","-fps_mode","passthrough","-f","rawvideo","-"]
    full=signatures(np.frombuffer(subprocess.check_output(cmd),np.uint8))
    distance=(np.square(src).sum(axis=1)[:,None]+np.square(full).sum(axis=1)[None,:]-2*src@full.T)/(36.*64.)
    indices=distance.argmin(axis=1)
    rows={}
    for k,(path,n) in enumerate(zip(files,indices)):
        rows[path.name]={"frame":int(n)*6,"time":round(n*6./fps,3),"rms_gray":float(max(distance[k,n],0.)**.5),"sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
        print(path.name,rows[path.name]["time"],round(rows[path.name]["rms_gray"],2))
    OUT.write_text(json.dumps(dict(fps=fps,source=str(VIDEO.relative_to(ROOT)),sample_every_frames=6,images=rows),indent=1),encoding="utf8")


if __name__=="__main__":
    run()
