from pathlib import Path
import cv2
import numpy as np
import json
import subprocess
import sys
from scipy.signal import find_peaks
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/"reference/microdock_x/video.mp4"
WORK = ROOT/"deliveries/video1_frames/engineering/microduck"


def study(source=SOURCE,workspace=WORK):
    cv2.setNumThreads(2)
    cv2.setRNGSeed(27)
    v = cv2.VideoCapture(str(source))
    fps = v.get(cv2.CAP_PROP_FPS)
    workspace.mkdir(exist_ok=True,parents=True)
    frames = []
    prev = None
    i = 0
    while True:
        ok,image = v.read()
        if not ok:
            break
        small = cv2.resize(image,(512,288),interpolation=cv2.INTER_AREA)
        g = cv2.cvtColor(small,cv2.COLOR_BGR2GRAY)
        if i%round(fps/2)==0:
            cell = cv2.resize(small,(272,153),interpolation=cv2.INTER_AREA)
            cv2.putText(cell,f"{i/fps:.2f}",(5,15),cv2.FONT_HERSHEY_SIMPLEX,.48,(80,65,60),1,cv2.LINE_AA)
            cv2.imwrite(str(workspace/f"s{i:04}.jpg"),cell)
        roi = g[13:278,111:435]
        y,x = np.where(roi < 129)
        q = dict(i=i,t=round(i/fps,5),bg=[int(k) for k in np.median(image[30:60,40:105,:],axis=(0,1))[::-1]],
                 lit=int(np.median(image[320:340,685:730])),ink=len(x),
                 mask_center=None if not len(x) else [round(float(x.mean()+111)/512,4),round(float(y.mean()+13)/288,4)])
        if prev is not None:
            q["frame_mad"] = round(float(cv2.absdiff(prev,g).mean()),4)
            mask = np.zeros_like(g)
            mask[18:273,120:431]=255
            features = cv2.goodFeaturesToTrack(prev,125,.012,7,mask=mask)
            if features is not None and len(features)>5:
                to,status,err = cv2.calcOpticalFlowPyrLK(prev,g,features,None,winSize=(17,17),maxLevel=3)
                good = np.where((status[:,0]==1)&(err[:,0]<17))[0]
                if len(good)>=6:
                    start = features[good,0,:]
                    end = to[good,0,:]
                    speed = np.linalg.norm(end-start,axis=1)*fps/512
                    q["median_motion_w_s"]=round(float(np.median(speed)),5)
                    q["p85_motion_w_s"]=round(float(np.quantile(speed,.85)),5)
                    q["keypoints"]=len(good)
                    M,inlier = cv2.estimateAffinePartial2D(start,end,method=cv2.RANSAC,ransacReprojThreshold=1.15)
                    if M is not None:
                        center=np.array([256.,144.])
                        delta=M[:,:2]@center+M[:,2]-center
                        q["subject_affine"]=[round(float(k),6) for k in [*delta, np.linalg.norm(M[0,:2]),np.arctan2(M[1,0],M[0,0]),inlier.mean()]]
        frames.append(q)
        prev=g
        i+=1
    assert len(frames)==round(v.get(cv2.CAP_PROP_FRAME_COUNT))
    v.release()
    for h in range(0,i,int(fps*12)):
        icons=[cv2.imread(str(workspace/f"s{fr:04}.jpg")) for fr in range(h,min(i,h+int(fps*12)),round(fps/2))]
        while len(icons)%4:
            icons.append(np.full_like(icons[0],245))
        board=np.vstack([np.hstack(icons[u:u+4]) for u in range(0,len(icons),4)])
        cv2.imwrite(str(workspace/f"board{int(h/fps)}.jpg"),board)
    raw=subprocess.run(["ffmpeg","-loglevel","error","-i",str(source),"-vn","-ac","1","-ar","24000","-f","f32le","pipe:1"],capture_output=True,check=True).stdout
    audio=np.frombuffer(raw,dtype=np.float32)
    for q in frames:
        s=q["i"]
        a=audio[round(s*24000/fps):round((s+1)*24000/fps)]
        q["audio_dbfs"] = None if not len(a) else round(float(10*np.log10(np.mean(a*a)+1e-12)),2)
    data=np.array([r.get("median_motion_w_s",np.nan) for r in frames])
    data=np.convolve(np.nan_to_num(data),np.ones(7)/7,mode="same")
    peaks=find_peaks(data,distance=round(.6*fps),prominence=.032)[0]
    results=dict(file=source.name,sha256=sha256(source.read_bytes()).hexdigest(),fps=fps,
        motion_peaks=[(round(float(k)/fps,3),round(float(data[k]),3)) for k in peaks],
        basis="Measured 2D subject flow in image widths per second. Object motion and camera displacement are inseparable.",frames=frames)
    (workspace/"study.json").write_text(json.dumps(results,ensure_ascii=False),encoding="utf-8")
    print(len(frames),results["motion_peaks"],"Missing",len([r for r in frames if 'median_motion_w_s' not in r]),"Background",np.median([r["bg"] for r in frames],axis=0))


if __name__=="__main__":
    study()
