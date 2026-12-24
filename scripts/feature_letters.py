from pathlib import Path
import sys,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_direction import *
from field_sound import Text,still,heading,SILVER,CHALK,INK,blend,blank
from shot_type import line,AA,typeset
from shot_design import View,ease,ramp,envelope,W,H
from PIL import Image,ImageDraw
from functools import lru_cache
import cv2,numpy as np
from slate_finish import finish
from assembly_edit import flag
from bisect import bisect_right

def metric(n,u,a=93,b=59):
    return typeset(((n,"bold",a,-2.,CHALK),(" "+u,"mono",b,-1.,SILVER)))

@lru_cache(1)
def survey():
    d=get(DATA/"road.json")
    floor=get(DATA/"tire_vertices.json")
    file=sha(MASTER)
    if sha(AS_BUILT/"studio04/assembly.blend")!=floor["geometry"] or sha(ROOT/"blender/feature_contacts.py")!=floor["test"] or file!=d["manifest"] or floor["sequence"]!=sha(DATA/"road.json"):raise ValueError("measurement revision")
    doc=get(MASTER)
    h=doc["variants"]["standard"]["extents_mm"][2]
    m=doc["official_mass_g"]
    return {k:b["sequence"] for k,b in d["shots"].items()},floor["poses"],float(h),float(m)*.001

def mark(h,paths,opacity=1.,weights=(6,3)):
    if opacity<=.001:return
    xy=np.vstack(paths)
    a,b=np.floor(xy.min(0)-4).astype(int)
    w,d=np.ceil(xy.max(0)+5-[a,b]).astype(int)
    if a<13 or b<13 or w+a>=W-13 or d+b>=H-13:raise ValueError(("dimension crop",h.frame,a,b,w,d))
    layer=Image.new("RGBA",(2*w,2*d))
    g=ImageDraw.Draw(layer)
    for pts in paths:
        q=[tuple(np.rint(2*(np.array(p)-[a,b])).astype(int)) for p in pts]
        for width,col in zip(weights,[(*INK,round(opacity*201)),(*CHALK,round(opacity*243))]):
            if width:g.line(q,width=width,fill=col,joint="curve")
    if getattr(h,"im",None) is None:return
    layer=layer.resize((w,d),Image.Resampling.LANCZOS)
    h.im.paste(layer,(a,b),layer)

def dimension(h,pose,top,ground,x,alpha,steps=1,direction=1):
    if alpha<.01:return
    v=View(**pose["view"])
    a,b=v.project(top),v.project(ground)
    if b[1]-a[1]<35.:raise ValueError((a,b))
    t,y=a[1],b[1]
    path=[[(x,t-11),(x,y+11)]]
    for k,sign in [(a,1),(b,-1)]:
        xx,yy=k
        path.extend([[(x-18*direction,yy),(xx-7.*direction,yy)],[(x-6,yy+sign*14),(x,yy),(x+6,yy+sign*14)]])
    for j in range(1,steps):
        r=j/steps
        p=[u*(1.-r)+t*r for t,u in zip(top,ground)]
        sy=v.project(p)[1]
        path.append([(x-8,sy),(x+8,sy)])
    h.points.extend([list(map(float,a)),list(map(float,b))])
    mark(h,path,alpha)

def gauge(h,v,range_max,width,opacity):
    if opacity<.005:return
    pts=[]
    x=82.
    y=905.
    length=width*(v/range_max)
    pos=x+length
    for i in range(range_max*4+1):
        left=x+i*width/(range_max*4)
        pts.append([(left,y-(20 if i%4==0 else 7)),(left,y+2)])
    pts.append([(x,y+5),(x+width,y+5)])
    mark(h,pts,.52*opacity,(5,2))
    mark(h,[[(x,y+5),(pos,y+5)],[(pos-7.,y-30),(pos,y-21),(pos+7,y-30)]],opacity,(10,6))

@lru_cache(1)
def waist():
    y,x=np.indices((H,W),dtype=np.float32)
    ox=x-1139.
    oy=y-566.
    distance=np.sqrt((ox*.86)**2+oy*oy)
    return x,y,ox,oy,distance

def lensing(pic,f):
    if 91<=f<=102 or 139<=f<=150:
        t=(f-91 if f<=102 else f-139)/11.
        x,y,dx,dy,d=waist()
        r=24+t*1091
        dist=(d-r)/108.
        amp=math.sin(t*math.pi)*(.96 if f<113 else -.65)
        strength=np.exp(-dist*dist)*(dist*amp*8.)
        transfer=strength/np.maximum(d,10.)
        pic=cv2.remap(pic,x+dx*transfer,y+dy*transfer,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    return pic

@lru_cache(1)
def fins():
    folder=AS_BUILT/"studio02"
    meta=get(folder/"catalog.json")
    if sha(folder/"catalog.json")!=get(MASTER)["sources"]["scene"]:raise ValueError("fin model")
    tips=[]
    for a in ("Head_FinR","Head_FinL"):
        info=meta["parts"][a]
        path=folder/info["file"]
        if sha(path)!=info["geometry"]:raise ValueError(a)
        with np.load(path) as h:
            v=h["v"]
            tips.append(v[np.argmax(v[:,2])].astype(float))
    return np.array(tips)
def measure(p,b):
    v=View(**p["view"])
    sn,cs=math.sin(p["head"]),math.cos(p["head"])
    tilt=p["q"][2]
    si,co=math.sin(tilt),math.cos(tilt)
    tips=fins()@np.array([[cs,sn,0.],[-sn,cs,0.],[0.,0.,1.]])@np.array([[co,0.,si],[0.,1.,0.],[-si,0.,co]])+p["base"]
    top=min(tips,key=lambda x:v.project(x)[1])
    bottom=max(b["bottom"],key=lambda x:v.project(x)[1])
    return top,bottom

def opening(h,i,a,p,b,hgt,mass):
    k=envelope(i,-9,SHOTS["stand"].frames,9,6)
    h.write(heading("*Beni*",128),78,95+9*(1.-k),k,key="Beni")
    h.t("双轮相机机器人",81,235+9*(1.-k),"cb",64,k,CHALK)
    q=k*ease(i,9.,22.)
    h.t("Rated mass",80,741,"bold",39,q,CHALK)
    h.t("标称重量",80,794,"cn",45,q,CHALK)
    h.write(metric(f"{mass:g}","kg",76,52),79,860,q,key="mass")
    u=k*ease(i,44.,52.)
    if u>.003:
        top,floor=measure(p,b)
        if abs(top[2]-floor[2]-hgt)>.05:raise ValueError(("stand",i,top,floor))
        dimension(h,p,top,floor,1617,u,1,-1)
        h.t("站立高度",1666,449,"cn",42,u,CHALK)
        h.t(f"{hgt:.0f} mm",1664,516,"mono",43,u,CHALK)

def drive(h,j,name,row):
    data,_,_,_=survey()
    a,b,en,cn=chapter(h.frame)
    k=envelope(h.frame,a,b,7,7)
    maxv=round(max(v["speed"] for v in data[name]))
    speed=max(0.,min(float(maxv),row["speed"]))
    h.top(en,cn,k,75,102,91,69)
    h.t("Ground speed",80,590,"bold",39,k,CHALK)
    h.t("行驶速度",80,645,"cn",45,k,CHALK)
    h.write(metric(f"{speed:.1f}","m/s",109,60),77,728,k,key="speed")
    gauge(h,speed,maxv,422,k)
    if name=="dash":
        q=envelope(j,97,140,6,6)
        if q>.001:
            r=data[name]
            slow=1./(RATE*(r[j+1]["clock_s"]-r[j]["clock_s"]))
            if abs(slow-25.)>.05:raise ValueError((j,slow))
            h.t("1 / "+str(round(slow))+"   慢动作",1841,109,"cn",42,q,CHALK,True)
            h.t(f'{row["rpm"]:,.0f} rpm',1842,174,"mono",36,q,SILVER,True)

def motion(h,name,i):
    series,basis,height,mass=survey()
    p=series[name][i]
    b=basis[name][i]
    a,z,en,cn=chapter(h.frame)
    strength=envelope(h.frame,a,z,7,7)
    if name=="stand":opening(h,i,strength,p,b,height,mass)
    if name in ("dash","trail"):drive(h,i,name,p)
    if name=="flight":
        h.top(en,cn,strength,79,102,91,69)
        k=envelope(i,38,86,6,6)
        if k>.001:
            v=View(**p["view"])
            tip=max(b["bottom"],key=lambda x:v.project(x)[1])
            cm=tip[2]*.1
            if abs(cm-25.)>.01:raise ValueError(("height",i,tip))
            dimension(h,p,tip,[tip[0],tip[1],0.],755,k,5)
            h.t("Simulated clearance",80,570,"bold",40,k,CHALK)
            h.t("轮底离地 · 仿真",80,632,"cn",47,k,CHALK)
            h.write(metric(f"{cm:.1f}","cm",103,57),79,710,k,key="clearance")
    if name=="recover":h.top(en,cn,strength,78,96,86,69)

def roadcard(raw,name,i,noise=True):
    pic=finish(raw,.85) if noise else raw.copy()
    if name=="dash":pic=lensing(pic,i)
    flag(pic,663,.888)
    f=SHOTS[name].start+i
    h=Text(f,pic)
    motion(h,name,i)
    return h.result()

def checkroad():
    series,basis,height,mass=survey()
    clocks=[]
    text=0
    class Skeleton(Text):
        def __init__(self,f):
            self.frame=f
            self.points=[]
            self.boxes=[]
            self.im=None
        def write(self,art,x,y,a=1.,right=False,key=""):
            if a<=.003:return
            w,h=round(art.width/AA),round(art.height/AA)
            x,y=round(x-w*right),round(y)
            box=(x,y,x+w,y+h)
            if x<29 or y<28 or x+w>W-28 or y+h>H-29:raise ArithmeticError((self.frame,key,"overscan",box))
            for t,(m,n,o,g) in self.boxes:
                if max(m,x)<min(o,x+w)-1 and max(n,y)<min(g,y+h)-1:raise ArithmeticError((self.frame,key,t))
            self.boxes.append((key,box))
    for name,v in series.items():
        for i,r in enumerate(v):
            h=Skeleton(SHOTS[name].start+i)
            motion(h,name,i)
            text+=len(h.boxes)
            clocks.append([h.frame,r["clock_s"],r["rpm"],r["speed"],basis[name][i]["bottom"],h.boxes,h.points])
    print("text",text,"measured",len(clocks),height,mass)
    dump(DATA/"motion_letters.json",dict(script=sha(Path(__file__)),source=sha(DATA/"road.json"),basis=sha(DATA/"tire_vertices.json"),samples=clocks))
def sample(job):
    test=get(DATA/job/"shots.json")
    for n,line0 in test["frames"].items():
        name,i=n.split("_")
        img=still(DATA/job/line0["file"])
        pic,meta=roadcard(img,name,int(i))
        out=DATA/job/"view"
        out.mkdir(exist_ok=True)
        cv2.imwrite(str(out/line0["file"]),pic,[cv2.IMWRITE_PNG_COMPRESSION,1])
if __name__=="__main__":
    cv2.setNumThreads(2)
    if len(sys.argv)==1:checkroad()
    else:sample(sys.argv[1])
