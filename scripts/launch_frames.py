from pathlib import Path
import numpy as np
import cv2,json,sys,hashlib
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/"deliveries/video1_frames/engineering"
TAPE=WORK/"running01"
def launch():
    return next((ROOT/"reference/videos/official_launch").glob("*.mp4"))
def excerpt(path,t0,t1,stride,tag,cols,width,crop=None,keep=False):
    dest=TAPE/"reference"
    dest.mkdir(exist_ok=True,parents=True)
    seq=dest/tag
    if keep:seq.mkdir(exist_ok=True)
    v=cv2.VideoCapture(str(path))
    v.set(cv2.CAP_PROP_N_THREADS,2)
    fps=v.get(5)
    start=round(t0*fps)
    v.set(1,start)
    thumbs=[]
    rows=[]
    while v.isOpened():
        k=int(v.get(1))
        if k>=round(t1*fps) or not v.grab():break
        if (k-start)%stride and not keep:continue
        ok,frame=v.retrieve()
        if not ok:raise ValueError(k)
        if keep:
            cv2.imwrite(str(seq/f"{k:05}.jpg"),frame,[cv2.IMWRITE_JPEG_QUALITY,97])
        if (k-start)%stride:continue
        if crop:
            x,y,w,h=crop
            frame=frame[y:y+h,x:x+w]
        h=round(width*frame.shape[0]/frame.shape[1])
        pic=cv2.resize(frame,(width,h),interpolation=3)
        label=str(k)
        for back,thick in [(0,3),(255,1)]:cv2.putText(pic,label,(6,19),cv2.FONT_HERSHEY_SIMPLEX,.51,(back,back,back),thick,cv2.LINE_AA)
        thumbs.append(pic)
        rows.append((k,round(k/fps,6)))
    v.release()
    if not thumbs:raise ValueError(path)
    for i in range((-len(thumbs))%cols):thumbs.append(np.zeros_like(thumbs[0]))
    out=np.vstack([np.hstack(thumbs[i:i+cols]) for i in range(0,len(thumbs),cols)])
    cv2.imwrite(str(dest/(tag+".jpg")),out,[cv2.IMWRITE_JPEG_QUALITY,95])
    (dest/(tag+".json")).write_text(json.dumps(dict(source=str(path.relative_to(ROOT)),fps=fps,samples=rows,crop=crop)),"utf8")
    print(tag,rows[0],rows[-1],len(rows),flush=True)
if __name__=="__main__":
    cv2.setNumThreads(1)
    for a,b,s,n,num,width,box,data in [(30.5,33.6,4,"pop",5,318,(730,310,1190,770),True),(47.7,50.9,4,"right",5,324,(475,245,960,800),True),(90.8,93.66,4,"dirt",5,302,None,False),(13.8,16.99,4,"raise",5,312,None,False),(152.37,154.78,3,"pursuit",5,315,None,False)]:
        excerpt(launch(),a,b,s,n,num,width,box,data)
