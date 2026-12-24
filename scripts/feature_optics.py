from pathlib import Path
import sys,math,hashlib
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_timeline import *
from prime_readout import encode,decode
import cv2,numpy as np
from drive_fit import WORK
BANNER=ROOT/"reference/media/athletics/runner32799.mp4"

def optical():
    meta=get(BANNER.with_suffix(".json"))
    if sha(BANNER)!=meta["sha256"] or "Free License" not in meta["license_text"] or meta["fps"]!=RATE:raise ValueError(meta)
    track=DATA/"plate"
    track.mkdir(exist_ok=True)
    cap=cv2.VideoCapture(str(BANNER))
    linear=np.rint(1023*(np.arange(256)/255.)**2.2).astype(np.uint16)
    table=np.rint(255.*(np.arange(1024)/1023.)**(1./2.2)).astype("u1")
    details=[]
    count=SHOTS["silicon"].end-SHOTS["follow"].start
    for j in range(count):
        ret,frame=cap.read()
        if not ret:raise EOFError(j)
        if SHOTS["glass"].start<=j+SHOTS["follow"].start<SHOTS["silicon"].start:continue
        proj=j+SHOTS["follow"].start<SHOTS["silicon"].start
        q=cv2.resize(frame,(1024,576),interpolation=cv2.INTER_AREA)
        full={}
        if not proj:
            upside=q[::-1,::-1]
            px=np.empty((576,1024),dtype=np.uint16)
            for x,y,k in ((0,0,2),(0,1,1),(1,0,1),(1,1,0)):
                px[y::2,x::2]=linear[upside[y::2,x::2,k]]
            packet=encode(px)
            values=decode(packet)
            if not np.array_equal(px,values):raise ValueError("ten bits")
            view=table[cv2.cvtColor(px,cv2.COLOR_BayerRGGB2BGR)]
            valid=cv2.PSNR(upside,view)
            wrong=cv2.PSNR(q,view)
            if valid<wrong+6.:raise ValueError(("image direction",valid,wrong))
            full=dict(bits=hashlib.sha256(packet.tobytes()).hexdigest(),upright_wrong_db=wrong,psnr_db=valid)
            q=view
        path=track/f"S{j:03d}.png"
        if not cv2.imwrite(str(path),q,[cv2.IMWRITE_PNG_COMPRESSION,1]):raise IOError(path)
        details.append(dict(frame=j,file=path.name,sha=sha(path),projection=proj,sensor=full))
    cap.release()
    scores=[r["sensor"]["psnr_db"] for r in details if r["sensor"]]
    data=np.load(WORK/"lens05/rays.npz")
    center=[(i,j) for i in (0.,.181818,.363636) for j in (0.,.579,-.579)]
    rays=[]
    for width,p in center:
        score=(data["t"]-width)**2+(data["p"]-p)**2+data["q"]**2
        i=int(np.argmin(score))
        assert score[i]<.00001 and data["admit"][i]
        for side in ([1.] if width==0. else [1.,-1.]):
            aperture=data["path"][i,::-1].copy()
            assert aperture[0,0]>aperture[-1,0]
            rays.append(dict(field=width,side=side,pupil=p,index=i,coordinates=np.column_stack([aperture[:,0],np.zeros(len(aperture)),side*aperture[:,1]]).tolist()))
    print("plate",len(details),len(scores),min(scores),"rays",len(rays))
    dump(track/"plates.json",dict(file=sha(BANNER),source=meta["source"],draw=sha(Path(__file__)),raw=sha(ROOT/"scripts/prime_readout.py"),fps=RATE,plates=details,rays=rays,form=sha(WORK/"lens05/rays.npz"),timeline=sha(ROOT/"cad/feature_timeline.py")))
if __name__=="__main__":
    cv2.setNumThreads(2)
    optical()
