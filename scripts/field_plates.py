from pathlib import Path
import sys,math,json
import cv2,numpy as np
from scipy import ndimage
from runner_clock import CLIPS,WORK,STORY,DATE0
from prime_readout import encode,decode,load
from beni_audio import digest
import hashlib

def pictures():
    cv2.setNumThreads(3)
    out=STORY/"source"
    out.mkdir(parents=True,exist_ok=True)
    data=load(STORY/"run.json")
    refs=[]
    for name in ("runner32799","runner32809"):
        src=CLIPS/(name+".mp4")
        info=load(src.with_suffix(".json"))
        if digest(src)!=info["sha256"] or "Free License" not in info["license_text"]:raise ValueError(name)
        refs.append(info)
    v=cv2.VideoCapture(str(CLIPS/"runner32809.mp4"))
    desired=[e for e in data["events"] if e["source"]!=None]
    print("portrait",desired[0]["f"],desired[-1]["f"],flush=True)
    cache={}
    n=-1
    report=[]
    for e in desired:
        o=e["source"]
        width=e["half_width"]
        while n<o+width:
            ok,im=v.read()
            n+=1
            if not ok:raise IOError(n)
            if n>=o-width:cache[n]=cv2.resize(im,(608,1080),interpolation=cv2.INTER_AREA)
        times=np.arange(max(o-width,0),min(o+width+1,n+1))
        weights=np.exp(-.5*((times-o)/1.18)**2)
        frame=np.zeros_like(cache[o],dtype=np.float32)
        for q,w in zip(times,weights/weights.sum()):frame+=cache[q]*np.float32(w)
        frame=np.rint(frame).astype(np.uint8)
        if not cv2.imwrite(str(out/f"{e['f']:04}.png"),frame,[cv2.IMWRITE_PNG_COMPRESSION,1]):raise IOError("frame")
        report.append([e["f"],o,cv2.PSNR(cache[o],frame)])
        cache={k:im for k,im in cache.items() if k>=n-3}
    v.release()
    print("blend psnr",round(min(x[-1] for x in report),3),flush=True)
    v=cv2.VideoCapture(str(CLIPS/"runner32799.mp4"))
    q=[]
    lut=np.rint(1023*(np.arange(256)/255.)**2.2).astype(np.uint16)
    disp=np.rint(255*(np.arange(1024)/1023.)**(1./2.2)).astype(np.uint8)
    for j in range(72):
        ok,im=v.read()
        if not ok:raise IOError(j)
        if 4<=j<=32:
            if not cv2.imwrite(str(out/f"{j+152:04}.png"),im,[cv2.IMWRITE_PNG_COMPRESSION,1]):raise IOError("front")
        if j>=32:
            sz=1024,576
            reverse=cv2.resize(im,sz,interpolation=cv2.INTER_AREA)[::-1,::-1]
            raw=np.empty(reverse.shape[:2],np.uint16)
            for x,y,k in [(0,0,2),(1,0,1),(0,1,1),(1,1,0)]:
                raw[y::2,x::2]=lut[reverse[y::2,x::2,k]]
            bytes4=encode(raw).reshape(len(raw),-1,4)
            samples=decode(bytes4.reshape(len(raw),-1))
            if not np.array_equal(raw,samples):raise ValueError("data")
            img=disp[cv2.cvtColor(samples,cv2.COLOR_BayerRGGB2BGR)]
            proper=cv2.PSNR(reverse,img)
            wrong=cv2.PSNR(reverse,img[::-1])
            if proper<wrong+4.:raise ValueError("orientation")
            q.append([j+299,j,hashlib.sha256(bytes4.tobytes()).hexdigest(),proper,wrong])
            if not cv2.imwrite(str(out/f"{j+299:04}.png"),img,[cv2.IMWRITE_PNG_COMPRESSION,1]):raise IOError("sensor")
    v.release()
    print("sensor psnr",round(min(z[3] for z in q),3),flush=True)
    (STORY/"picture.json").write_text(json.dumps(dict(clips=refs,source=report,bayer=q,spec="Plate 1 camera to inset. Plate 2 contact times. 1024x576 display proxy. 4K60 is capability, not the timeline or the source."),indent=1),"utf8")
if __name__=="__main__":pictures()
