from pathlib import Path
from functools import lru_cache
import cv2,json,sys,math
import numpy as np
from PIL import Image,ImageDraw
from beni_audio import ROOT,FS,digest
from runner_clock import STORY,WORK,DATE0,SIZE
sys.path.insert(0,str(ROOT/"blender"))
from shot_type import AA,line,typeset
from shot_design import ease,ramp,envelope,View

INK=(15,19,23)
SHEET=(17,23,29)
CHALK=(248,245,239)
SILVER=(200,210,218)
DULL=(180,195,206)
DARK=(31,27,24)
W,H=1920,1080

def heading(s,size=87):
    return typeset(tuple((p,"r" if i%2==0 else "i",size,-.97,CHALK) for i,p in enumerate(s.split("*")) if p))
def read(path):
    return json.loads(path.read_text("utf8"))
def still(p):
    img=cv2.imread(str(p))
    if img is None:raise IOError(p)
    return img
@lru_cache(12)
def insert(job,f,w,h):
    im=still(WORK/job/"film"/f"{f:04}.png")
    return cv2.resize(im,(w,h),interpolation=cv2.INTER_CUBIC)
def smooth(u):
    u=np.clip(u,0.,1.)
    return u*u*(3.-2.*u)
@lru_cache(12)
def background(w,h):
    v=np.linspace(0.,1.,h,dtype=np.float32)
    line=np.array([29.,23.,17.],np.float32)+smooth(v[:,None])*np.array([6.,5.,4.])
    return np.tile(np.rint(line).astype("u1")[:,None,:],(1,w,1))
def blank():return background(W,H).copy()
def blend(dst,img,x,y,w,h,edge=0,alpha=1.):
    if x<0 or y<0 or x+w>W or y+h>H:raise ValueError((x,y,w,h))
    if img.shape[:2]!=(h,w):img=cv2.resize(img,(w,h),interpolation=cv2.INTER_LANCZOS4)
    v=dst[y:y+h,x:x+w]
    if edge==0:
        v[:]=img if alpha>=1 else cv2.addWeighted(v,1.-alpha,img,alpha,0.)
    else:
        cy=smooth(np.minimum(np.arange(h),np.arange(h)[::-1])/edge)
        cx=smooth(np.minimum(np.arange(w),np.arange(w)[::-1])/edge)
        m=(cx[None,:]*cy[:,None]).astype(np.float32)[:,:,None]*alpha
        v[:]=np.rint(v+(img.astype(np.float32)-v)*m).astype("u1")
def convert(im):return cv2.cvtColor(np.asarray(im),cv2.COLOR_RGB2BGR)
class Text:
    def __init__(self,frame,image):
        self.frame=frame
        self.im=Image.fromarray(cv2.cvtColor(image,cv2.COLOR_BGR2RGB))
        self.boxes=[]
        self.points=[]
    def write(self,art,x,y,a=1.,right=False,key=""):
        if a<=.003:return
        w,h=round(art.width/AA),round(art.height/AA)
        x=round(x-w*right)
        y=round(y)
        x2,y2=x+w,y+h
        if x<29 or y<28 or x2>W-28 or y2>H-29:raise ArithmeticError((self.frame,key,"overscan",x,y,x2,y2))
        for tag,(r,s,p,q) in self.boxes:
            if max(r,x)<min(p,x2)-1 and max(s,y)<min(q,y2)-1:raise ArithmeticError((self.frame,key,tag,x,y,x2,y2))
        self.boxes.append((key,[x,y,x2,y2]))
        stamp=art.resize((w,h),Image.Resampling.LANCZOS)
        self.im.paste(stamp,(x,y),stamp.getchannel("A").point(lambda v:round(v*a)))
    def t(self,s,x,y,style="cn",size=38,a=1.,color=SILVER,right=False):
        self.write(line(s,style,size,color,.02),x,y,a,right,s)
    def top(self,en,cn,a=1.,x=78,y=129,size=87,zh=65):
        self.write(heading(en,size),x,y+(1.-a)*9.,a,key=en)
        self.t(cn,x,y+size*1.043+(1.-a)*9.,"cb",zh,a,CHALK)
    def path(self,start,tip,a=1.,extra=None):
        if a<.02:return
        x,y=start
        u,v=tip
        if not 11<u<1909 or not 11<v<1069:raise ValueError(("end",self.frame,tip))
        self.points.append([u,v])
        corner=x+(u-x)*.42
        routes=[[(x,y),(corner,y),(u,v)]]
        if extra is not None:routes.append([(corner,y),extra])
        pts=np.vstack(routes)
        z=np.floor(pts.min(0)-11).astype(int)
        w,h=np.ceil(pts.max(0)+11.-z).astype(int)
        layer=Image.new("RGBA",(w*2,h*2))
        pen=ImageDraw.Draw(layer)
        for route in routes:
            p=[tuple(np.rint(2*(np.array(m)-z)).astype(int)) for m in route]
            for width,col in [(8,(245,244,236,round(201*a))),(4,(*INK,round(251*a)))]:
                pen.line(p,fill=col,width=width,joint="curve")
            xx,yy=p[-1]
            for r,col in [(15,(247,246,239,round(214*a))),(12,(*INK,round(255*a))),(6,(247,246,239,round(220*a)))]:
                pen.ellipse((xx-r,yy-r,xx+r,yy+r),outline=col,width=3)
        layer=layer.resize((w,h),Image.Resampling.LANCZOS)
        self.im.paste(layer,tuple(z),layer)
    def block(self,en,cn,metric,x,y,a=1.,tip=None,other=None,scale=1.,right=False):
        seq=[line(en,"bold",round(35*scale),CHALK,.33),line(cn,"cn",round(42*scale),CHALK,.1),
             line(metric,"cn" if any(ord(v)>350 for v in metric) else "mono",round(33*scale),SILVER,.08)]
        if tip:
            dx=max(z.width for z in seq)/AA+25.
            self.path((x+(-dx if right else dx),y+scale*61.),tip,a,other)
        for i,item in enumerate(seq):self.write(item,x,y+scale*(0,48,107)[i],a,right,(en,cn,metric)[i])
    def result(self):return convert(self.im),dict(boxes=self.boxes,points=self.points)

class Hearing:
    def __init__(self):
        data=read(STORY/"run.json")
        self.cue=data["events"]
        self.mark=read(STORY.parent/"film/0000.json")
        self.aperture=read(STORY.parent/"aperture.json")
        self.master=np.load(STORY.parent/"spatial.npz")["decoded"]
        self.capsule=np.load(STORY.parent/"spatial.npz")["capsule"]
        self.envelope=np.asarray([v["envelope"] for v in self.cue])
        self.per=np.sqrt(np.mean(self.capsule.reshape(144,-1,3)**2,axis=1))
        self.per=(self.per/np.max(self.per))**.56
        self.base={}
        self.source=set(r["f"] for r in self.cue if r["source"] is not None)
        self.timeline=self.master.mean(axis=1)
        if data["acoustics"]["actual_file"]!=digest(STORY.parent/"capture.m4a"):raise RuntimeError("stale")
        self.info=data["acoustics"]
        self.track=data["source"]
    def pulse(self,bgr,j,n,x,y):
        k=2
        lim=101
        layer=bgr[y-lim:y+lim,x-lim:x+lim]
        ring=cv2.resize(layer,(lim*4,lim*4),interpolation=cv2.INTER_CUBIC)
        amp=self.per[j,n]
        for lag in range(max(0,j-8),j+1):
            intensity=self.per[lag,n]
            if (lag%2 or intensity<.07) and lag!=0:continue
            r=9+(8-(j-lag))*(5.9+3.74*intensity)
            dst=ring.copy()
            cv2.ellipse(dst,(lim*2,lim*2),(round(2*r),round(1.80*r)),0,26,154,(35,30,24),2,cv2.LINE_AA)
            alpha=min(.94,(.11+.95*intensity)*(1.-.38*(r/100.)))
            cv2.addWeighted(ring,1.-alpha,dst,alpha,0.,ring)
        cv2.circle(ring,(lim*2,lim*2),round(10.+16.*amp),(35,30,24),3,cv2.LINE_AA)
        layer[:]=cv2.resize(ring,(2*lim,2*lim),interpolation=cv2.INTER_AREA)
        return float(amp)
    def wave(self,bgr,j,x,w,y):
        n=FS//SIZE
        mid=int((j+.5)*n)
        start=mid-24000
        step=round(48000/w)
        idx=np.clip(np.arange(w*step)+start,0,len(self.timeline)-1)
        strips=self.timeline[idx].reshape(w,step)
        v=np.max(np.abs(strips),axis=1)
        amp=np.minimum(56.,(v/.732)**.58*56.)
        cv2.line(bgr,(x,y),(x+w,y),(94,87,80),1,cv2.LINE_AA)
        for i,a in enumerate(amp):
            if a>1.:
                c=(194,190,184) if i<w//2 else (107,103,96)
                cv2.line(bgr,(x+i,y-int(a)),(x+i,y+int(a)),c,1,cv2.LINE_AA)
        cur=x+round((mid-start)/step)
        cv2.line(bgr,(cur,y-55),(cur,y+55),(228,230,234),2,cv2.LINE_AA)
    def make(self,f):
        j=f-DATE0
        bgr=blank()
        key=self.cue[j]
        begins=min(self.source)
        fade=1.-ease(f,begins-10,begins)
        width=1384
        height=779
        x0=510+int(18*(1.-fade))
        y0=60
        if x0 not in self.base:
            plate=insert("ears03",0,width,height)
            bgr[:]=cv2.resize(plate[:,4:8],(W,H),interpolation=cv2.INTER_LINEAR)
            blend(bgr,plate,x0,y0,width,height)
            if x0 in (510,528):self.base[x0]=bgr.copy()
        else:bgr=self.base[x0].copy()
        if f>=begins:
            clip=still(STORY/"source"/f"{min(f,max(self.source)):04}.png")
            blend(bgr,clip,0,0,608,1080)
        tips=[]
        energy=[]
        for n in range(3):
            x,y=self.mark["Mic"+str(n+1)]
            px=round(x0+x*width)
            py=round(y0+y*height)
            tips.append((px,py))
            energy.append(self.pulse(bgr,j,n,px,py))
        self.wave(bgr,j,958,825,970)
        h=Text(f,bgr)
        first=fade*envelope(j,-1,88,5,3)
        if first>.003:
            h.top("Spatial *audio*","三麦空间收音",first,77,99,87,66)
            h.block("REAR PORT","后方拾音孔","PDM 1",78,407,first*ease(j,6,14),tips[2])
            h.block("FRONT PAIR","前排拾音孔","55.5 mm",78,653,first*ease(j,16,23),tips[1],tips[0])
            h.t("拾音孔位置为工程推演",78,975,"cn",30,first,DULL)
        h.t("48 kHz",717,929,"bold",35,1.,CHALK)
        h.t("16 bit  /  AAC",719,984,"mono",27,1.,SILVER)
        if f>=begins:
            h.t("Footfalls",677,68,"i",47,1.,CHALK)
            h.t("脚步声模拟",678,125,"cb",36,1.,CHALK)
        out,meta=h.result()
        meta.update(reference=key,energy=energy,capsule_xy=tips)
        return out,meta
def export():
    cv2.setNumThreads(2)
    scene=Hearing()
    out=STORY/"hearing"
    out.mkdir(exist_ok=True)
    table=[]
    for i in range(144):
        f=i+DATE0
        img,probe=scene.make(f)
        table.append(probe)
        if not cv2.imwrite(str(out/f"{f:04}.png"),img,[cv2.IMWRITE_PNG_COMPRESSION,1]):raise IOError(f)
    energy=np.asarray([t["energy"] for t in table])
    scores=np.corrcoef(np.c_[energy,scene.per].T)[:3,3:]
    dry=np.asarray([t["reference"]["rms"] for t in table])
    normalized=np.sqrt(np.mean(scene.master.reshape(144,-1)**2,axis=1))
    if np.max(np.abs(normalized-dry))>1.e-7 or np.min(scores.diagonal())<.9999:raise ArithmeticError(scores)
    print(scene.info["clock"],scores.diagonal(),scene.source and (min(scene.source),max(scene.source)))
    (out/"proof.json").write_text(json.dumps(dict(frames=table,correlations=scores.tolist(),route=scene.info),ensure_ascii=False),"utf8")
if __name__=="__main__":export()
