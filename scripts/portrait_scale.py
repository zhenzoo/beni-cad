from pathlib import Path
import numpy as np
import cv2,json,sys,hashlib

ROOT=Path(__file__).resolve().parents[1]
W=ROOT/"deliveries/video1_frames/engineering"
SRC=ROOT/"reference/videos/kpopRC_teardown/kpoprc_teardown.mp4"
SAMPLES=[(91.,(636,0,610,346),[(182,201,80),(461,202,79),(327,238,23)]),
         (538.,(530,59,1118,571),[(275,240,164),(869,278,161),(570,346,47)])]
SCALE=67.14
BASE=np.array([35.82,14.34,5.65,21.16,19.73])
PROPOSAL=np.array([37.38,10.48,8.87,18.55,13.91])
FIELDS=["eye_aperture","lens_trim","optical_offset","glass_width","glass_height"]

def detect(bgr,seeds):
    g=cv2.cvtColor(bgr,cv2.COLOR_BGR2GRAY)
    rings=[]
    for x,y,r in seeds:
        margin=round(1.28*r)
        x0=max(0,x-margin)
        y0=max(0,y-margin)
        data=g[y0:y+margin,x0:x+margin]
        circles=cv2.HoughCircles(data,cv2.HOUGH_GRADIENT,1,minDist=21,param1=48,param2=14,minRadius=int(r*.90),maxRadius=int(r*1.095))
        if circles is None:raise ValueError(("undetected",x,y))
        c=circles[0]+np.array([x0,y0,0.])
        c=c[np.argmin(np.linalg.norm(c-[x,y,r],axis=1))]
        if np.linalg.norm(c[:2]-[x,y])>.18*r:raise ValueError((x,y,r,c))
        rings.append(c)
    a,b,l=rings
    contours,_=cv2.findContours((g<80).astype("uint8"),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    boxes=[cv2.minAreaRect(i) for i in contours if cv2.contourArea(i)>500]
    window=max((box for box in boxes if np.linalg.norm(np.array(box[0])-l[:2])<.5*l[2]),key=lambda b:np.prod(b[1]))
    h,w=sorted(window[1])
    dist=np.linalg.norm(b[:2]-a[:2])
    tangent=(b[:2]-a[:2])/dist
    delta=(l[:2]-(b[:2]+a[:2])*.5)@np.array([-tangent[1],tangent[0]])
    values=SCALE/dist*np.array([a[2]+b[2],l[2]*2,delta,w,h])
    return dict(rings=np.array(rings).tolist(),window=window,spacing_px=dist,normalised_mm=values.tolist())

def run():
    d=W/"head01"
    cv2.setNumThreads(2)
    v=cv2.VideoCapture(str(SRC))
    rec=[]
    for t,(x,y,w,h),seeds in SAMPLES:
        v.set(cv2.CAP_PROP_POS_MSEC,t*1000)
        ok,fr=v.read()
        if not ok:raise RuntimeError(SRC)
        crop=fr[y:y+h,x:x+w]
        frame=int(v.get(cv2.CAP_PROP_POS_FRAMES))-1
        row=detect(crop,seeds)
        row.update(seconds=t,frame=frame,crop=[x,y,w,h],digest=hashlib.sha256(crop.tobytes()).hexdigest())
        rec.append(row)
        print(t,frame,row["rings"],row["normalised_mm"])
        blank=crop.copy()
        blank[:]=255
        try:detect(blank,seeds)
        except ValueError as error:
            if error.args[0][0]!="undetected":raise
        else:raise ArithmeticError("blank frame")
    v.release()
    seen=np.array([r["normalised_mm"] for r in rec])
    def compare(design):
        errors=np.abs((design/seen-1.)*100)
        return dict(nominal_mm=design.tolist(),mean_relative_error_percent=errors.mean(axis=0).tolist(),max_across_samples=errors.max(axis=0).tolist())
    old=compare(BASE)
    new=compare(PROPOSAL)
    print(old,new)
    if not all(a<b for a,b in zip(new["mean_relative_error_percent"],old["mean_relative_error_percent"])):raise ValueError("no improvement")
    record=dict(source="https://www.youtube.com/watch?v=Ds3sKpndzTA",fields=FIELDS,measurements=rec,prior=old,proposed=new,eye_spacing_mm=SCALE,
            scope="Two near-front views, local Hough circles and rotated outline at 80/255. Scale tied to the PCB centre spacing. Perspective, camera intrinsics, wear and frame-to-frame variation are not manufacturing tolerances.")
    (d/"portrait.json").write_text(json.dumps(record,indent=1,ensure_ascii=False),"utf8")
if __name__=="__main__":run()
