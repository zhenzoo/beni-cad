from pathlib import Path
import numpy as np,cv2,json

ROOT=Path(__file__).resolve().parents[1]
G=ROOT/"cad/mfg_parts"
GRID=42
SPAN=68


def xy(x,y):
    return int(round(GRID*(x+SPAN/2))),int(round(GRID*(SPAN/2-y)))


def type_on(img,label,x,y,h,c,th=.11,turn=0):
    face=cv2.FONT_HERSHEY_SIMPLEX
    scale=h*GRID/21
    width=max(1,round(h*GRID*th))
    sz=cv2.getTextSize(label,face,scale,width)[0]
    org=xy(x,y)
    if not turn:
        cv2.putText(img,label,(org[0]-sz[0]//2,org[1]+sz[1]//2),face,scale,c,width,cv2.LINE_AA)
    else:
        tile=np.zeros((sz[1]*2,sz[0]+10),np.uint8)
        cv2.putText(tile,label,(5,int(sz[1]*1.43)),face,scale,255,width,cv2.LINE_AA)
        v=np.rot90(tile,turn)
        a,b=v.shape
        d=img[org[1]-a//2:org[1]-a//2+a,org[0]-b//2:org[0]-b//2+b]
        if d.shape[:2]==v.shape:d[v>120]=c


def cover(b,n):
    mask=np.zeros((GRID*SPAN,GRID*SPAN),np.uint8)
    base=(30,26,22)
    for p in b["copper"]:
        if p["layer"]!=n:continue
        def contour(pts):return np.asarray([xy(*pt) for pt in pts],np.int32)
        cv2.fillPoly(mask,[contour(p["boundary"])]+[contour(z) for z in p["cutouts"]],255,cv2.LINE_AA)
    ink=np.zeros(mask.shape+(3,),np.uint8)
    ink[:]=base
    ink[mask>65]=(45,43,38)
    ink[cv2.morphologyEx(mask,cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>170]=(60,56,51)
    for v in b["vias"]:
        if n in [v["lo"],v["hi"]]:
            z=xy(v["x"],v["y"])
            cv2.circle(ink,z,5,(62,59,52),-1,cv2.LINE_AA)
            cv2.circle(ink,z,3,(24,21,19),-1,cv2.LINE_AA)
    grey=(174,174,166)
    for p in b["parts"]:
        if p["layer"]!=n:continue
        x,y=p["u"],p["v"]
        s,t=p["du"]*.5+.133,p["dv"]*.5+.133
        if p["pkg"] in ("blade","snap4"):continue
        for a in (-1,1):
            for d in (-1,1):
                cv2.polylines(ink,[np.asarray([xy(x+a*(s-.244),y+d*t),xy(x+a*s,y+d*t),xy(x+a*s,y+d*(t-.244))],np.int32)],False,grey,2,cv2.LINE_AA)
        if p["ref"] in ["U1","U2","U3","U4","Q1"]:cv2.circle(ink,xy(x-s-.136,y+t+.233),6,grey,-1,cv2.LINE_AA)
    if n==0:
        for l,x,y,ht,r in [("L-HIP",-22.98,5.60,.83,3),("L-KNEE",-22.93,-1.91,.78,3),("GIM",23.23,4.58,.84,3),("R-HIP",23.17,-3.03,.79,3),("R-KNEE",23.12,-10.51,.79,3),("BC-2",-21.23,14.9,1.04,0),("E466435",-20.18,13.08,.793,0),("94V-0  2620",18.46,12.02,.944,0),("CAM",-10.8,-12.55,.734,0),("IMU",11.11,-12.55,.72,0),("+",11.28,28.9,1.26,0),("-", -11.21,28.9,1.26,0)]:
            type_on(ink,l,x,y,ht,(208,207,197),.092,r)
    if n==5:ink=np.ascontiguousarray(ink[:,::-1])
    cv2.imwrite(str(G/("bc2_"+str(n)+".png")),ink)


def mark(name,lines):
    canvas=np.full((840,840,3),42,np.uint8)
    canvas+=np.random.default_rng(87).integers(0,6,canvas.shape,dtype=np.uint8)
    cv2.circle(canvas,(79,66),31,(27,27,29),-1,cv2.LINE_AA)
    cv2.circle(canvas,(79,66),25,(36,36,38),-1,cv2.LINE_AA)
    for i,t in enumerate(lines):
        sc=3.89 if i==0 else 2.33
        w=cv2.getTextSize(t,cv2.FONT_HERSHEY_SIMPLEX,sc,6)[0][0]
        cv2.putText(canvas,t,((840-w)//2,360+131*i),cv2.FONT_HERSHEY_SIMPLEX,sc,(151,153,149),6,cv2.LINE_AA)
    cv2.imwrite(str(G/("bc2_"+name+".png")),canvas)


if __name__=="__main__":
    data=json.loads((G/"bc2.json").read_text("utf8"))
    for n in (0,5):cover(data,n)
    mark("U1",["IP2369","INJOINIC"])
    mark("U2",["CMS32","C030"])
    mark("U3",["TPSM","63603V5"])
    mark("T1",["4R7"])
