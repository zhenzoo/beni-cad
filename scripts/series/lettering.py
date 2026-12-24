from __future__ import annotations
from functools import lru_cache
import math

import skia as sk
from stage_mesh import WIDTH, HEIGHT, ensure, np, cv2
from shot_type import FACE
from film_brand import symbol

PAPER=246,246,239
WHITE=255,255,255
SOFT=190,205,209
FAINT=143,165,173
STROKE=109,133,146
GOLD=250,185,110
EMBER=255,137,72
CYAN=105,218,223
MINT=141,223,187
RED=255,111,94
INK=9,17,21
DARK=13,25,31


def clip(v):
    return min(1.,max(0.,v))


def ease(x):
    t=clip(x)
    return t*t*t*(10.+t*(-15.+6.*t))


def ramp(t,start,stop):
    return ease((t-start)/(stop-start))


def gate(t,start,stop,d=.55):
    return ramp(t,start,start+d)*ramp(t,stop,stop-d)


def mix(a,b,t):
    return a+(b-a)*t


def tint(a,b,t):
    return tuple(round(mix(x,y,t)) for x,y in zip(a,b))


def rgba(rgb,a=1.):
    return sk.Color(*rgb,round(255*clip(a)))


@lru_cache(None)
def family(key):
    f=sk.Typeface.MakeFromFile(str(FACE[key]))
    ensure(f is not None,"missing font "+str(FACE[key]))
    return f


@lru_cache(500)
def face(key,size):
    f=sk.Font(family(key),size)
    f.setSubpixel(True)
    f.setHinting(sk.FontHinting.kSlight)
    f.setEdging(sk.Font.Edging.kAntiAlias)
    if key in ("mono","bold"):
        f.setEmbolden(key=="bold")
    return f


@lru_cache(4096)
def bounds(s,style,size):
    f=face(style,size)
    ensure(all(f.textToGlyphs(s)),("missing glyph",s,style))
    b=sk.Rect()
    length=f.measureText(s,bounds=b)
    return b.left(),b.top(),b.right(),b.bottom(),length


@lru_cache(2)
def badge():
    return sk.Image.fromarray(np.asarray(symbol()),colorType=sk.kRGBA_8888_ColorType)


class Paper:
    def __init__(self,arr):
        self.arr=arr
        self.canvas=sk.Canvas(arr,colorType=sk.kRGBA_8888_ColorType)
        self.canvas.scale(arr.shape[1]/WIDTH,arr.shape[0]/HEIGHT)
        self.lines=[]
        self.overflow=[]
        self.opacity=1.
        self._state=[]
        self.group="main"

    def save(self,a=1.,x=0.,y=0.,label=None):
        self._state.append((self.opacity,self.group))
        self.opacity*=clip(a)
        if label is not None:
            self.group=label
        self.canvas.save()
        self.canvas.translate(x,y)

    def restore(self):
        self.opacity,self.group=self._state.pop()
        self.canvas.restore()

    def style(self,color=PAPER,a=1.,w=0.):
        paint=sk.Paint(Color=rgba(color,a*self.opacity),AntiAlias=True)
        if w>0.:
            paint.setStyle(sk.Paint.kStroke_Style)
            paint.setStrokeWidth(w)
            paint.setStrokeJoin(sk.Paint.kRound_Join)
            paint.setStrokeCap(sk.Paint.kRound_Cap)
        return paint

    def rect(self,x,y,w,h,c,a=1.,radius=0.,pen=0.):
        if w<=0 or h<=0 or a*self.opacity<.002:
            return
        box=sk.Rect.MakeXYWH(x,y,w,h)
        self.canvas.drawRoundRect(box,radius,radius,self.style(c,a,pen))

    def line(self,x,y,u,v,c=STROKE,a=1.,w=1.):
        if a*self.opacity>.002:
            self.canvas.drawLine(x,y,u,v,self.style(c,a,w))

    def path(self,points,c,a=1.,w=2.5,close=False):
        if len(points)<2 or a*self.opacity<.002:
            return
        path=sk.Path()
        path.addPoly([tuple(xy) for xy in points],close)
        self.canvas.drawPath(path,self.style(c,a,w))

    def dot(self,x,y,r=4,c=PAPER,a=1.,pen=0.):
        if a*self.opacity>.002 and r>0.:
            self.canvas.drawCircle(float(x),float(y),float(r),self.style(c,a,pen))

    def rings(self,x,y,a=1.,c=GOLD,r=12.):
        self.dot(x,y,r+4,c,.08*a)
        self.dot(x,y,r,INK,a*.7,3.4)
        self.dot(x,y,r,c,a,1.9)
        self.dot(x,y,4.4,INK,a*.68)
        self.dot(x,y,3.2,c,a)

    def stamp(self,img,x,y,w,h,a=1.):
        if a*self.opacity<.002:
            return
        self.canvas.drawImageRect(img,sk.Rect.MakeXYWH(x,y,w,h),sk.SamplingOptions(sk.FilterMode.kLinear),self.style(WHITE,a))

    def shade(self,x,y,u,v,colors,stops,box=None):
        paint=sk.Paint(Shader=sk.GradientShader.MakeLinear([(x,y),(u,v)],[rgba(c,b*self.opacity) for c,b in colors],stops))
        self.canvas.drawRect(sk.Rect.MakeXYWH(*(box or (0,0,WIDTH,HEIGHT))),paint)

    def text(self,s,x,y,sz=32,fg=PAPER,ft="cn",a=1.,width=None,align=0.,baseline=False,record=True):
        if not s or a*self.opacity<.002:
            return 0.
        s=str(s)
        l,t,r,b,advance=bounds(s,ft,sz)
        if width and r-l>width:
            sz=math.floor(4*sz*width/(r-l))*.25
            l,t,r,b,advance=bounds(s,ft,sz)
        org=x-(r-l)*align-l
        top=y if baseline else y-t
        if record and a*self.opacity>.075:
            mat=self.canvas.getTotalMatrix()
            box=mat.mapRect(sk.Rect.MakeLTRB(org+l,top+t,org+r,top+b))
            rect=[round(q*WIDTH/self.arr.shape[1],1) for q in (box.left(),box.top(),box.right(),box.bottom())]
            item=[self.group,s,sz,round(a*self.opacity,3),rect]
            self.lines.append(item)
            if min(rect[:2])<0 or rect[2]>WIDTH or rect[3]>HEIGHT or sz<18:
                self.overflow.append(item)
        self.canvas.drawString(s,org,top,face(ft,sz),self.style(fg,a))
        return r-l

    def brand(self,key):
        self.save(label="brand")
        self.stamp(badge(),80,41,319,72)
        self.line(420,43,420,111,SOFT,.85,1.45)
        self.text("妙动科技",442,41,36,PAPER,"cb")
        self.text("Beni",442,111,37,PAPER,"bold",baseline=True)
        self.text("/ "+key,544,110,26,SOFT,"mono",baseline=True)
        self.restore()

    def title(self,en,zh,a=1.,x=80,y=152,w=640,n=88,z=62):
        if a<.002:
            return
        self.save(a,0,6*(1.-a),label="title")
        pieces=en.split("*")
        ensure(len(pieces)<3,"one change of type")
        def length(k):
            return sum(bounds(u,f,k)[4] for u,f in zip(pieces,("r","i")))
        n=min(n,math.floor(n*w/length(n)))
        base=y+n*.76
        origin=x
        for u,f in zip(pieces,("r","i")):
            self.text(u,origin,base,n,PAPER,f,baseline=True)
            origin+=bounds(u,f,n)[4]
        self.text(zh,x,y+102,z,PAPER,"cb",width=w)
        self.restore()

    def leader(self,point,x=519,y=532,a=1.,c=PAPER,elbow=58):
        x1,y1=point
        if min(x1,y1)<0. or x1>1910 or y1>1070 or x1<x+16:
            return
        dx=min(abs(y1-y),elbow,(x1-x)*.52)
        y0=y1-math.copysign(dx,y1-y)
        uv=[(x,y),(x1-dx,y),(x1,y1)]
        if abs(y0-y)>3:
            uv=[(x,y),(x+dx,y),(x1,y1)]
        self.path(uv,INK,.43*a,3.2)
        self.path(uv,c,.85*a,1.25)
        self.rings(x1,y1,a,c,9.)

    def verdict(self,x,y,ok,txt,a=1.,w=585,sz=35):
        clr=MINT if ok else RED
        self.save(a,x,y,label="result")
        self.dot(17,17,16,clr,.09)
        self.dot(17,17,16,clr,.9,1.8)
        if ok:
            self.path([(9,17),(15,23),(25,11)],clr,1.,2.6)
        else:
            self.line(11,11,23,23,clr,1.,2.6)
            self.line(11,23,23,11,clr,1.,2.6)
        self.text(txt,52,1,sz,clr,"cb",width=w-52)
        self.restore()

    def code(self,x,y,source,lines,active,a=1.,w=574,sz=25):
        self.save(a,x,y,label="tool")
        self.text(source,0,0,22,FAINT,"mono",width=w)
        self.line(0,36,w,36,STROKE,.5,1.1)
        for j,s in enumerate(lines):
            on=1.-clip(abs(j-active))
            if on>.01:
                self.line(1,53+42*j,1,76+42*j,EMBER,on,3.4)
            self.text(s,17,54+j*42,sz,tint(FAINT,PAPER,on),"mono",width=w-19)
        self.restore()

    def note(self,s,a=1.,x=80,y=979,w=710):
        self.text(s,x,y,25,SOFT,"cn",a=a,width=w)

    def mini(self,x,y,caption,num,a=1.,w=265,color=PAPER):
        self.save(a,x,y)
        self.text(caption,0,0,27,SOFT,"cn",width=w)
        self.text(num,0,52,43,color,"bold",width=w)
        self.restore()

    def bars(self,items,x=80,y=630,w=530,h=70,k=1.,limit=None,fmt=".2f",unit="",a=1.):
        m=max(v for _,v,_ in items)*1.06
        if limit is not None:
            m=max(m,limit*1.1)
        self.save(a,x,y,label="bars")
        scale=(w-128)/m
        for i,(caption,value,c) in enumerate(items):
            row=i*h
            self.text(caption,0,row,25,SOFT,width=w-198)
            self.text(f"{value:{fmt}}"+unit,w,row-1,27,c,"bold",width=194,align=1.)
            self.line(0,row+43,w,row+43,STROKE,.32,2.)
            self.line(0,row+43,scale*value*k,row+43,c,1.,6.)
        if limit is not None:
            self.line(limit*scale,-7,limit*scale,(len(items)-1)*h+54,RED,.8,1.3)
        self.restore()


class Chart:
    def __init__(self,p,left,top,w,h,xrange,yrange,log=False):
        self.p=p
        self.left,self.top=left,top
        self.w,self.h=w,h
        self.log=log
        scalex=np.log10 if log else np.asarray
        self.xn,self.xx=scalex(xrange)
        self.yn,self.yx=yrange

    def x(self,u):
        v=np.log10(u) if self.log else np.asarray(u)
        return self.left+(v-self.xn)*self.w/(self.xx-self.xn)

    def y(self,v):
        return self.top+(self.yx-np.asarray(v))*self.h/(self.yx-self.yn)

    def axes(self,xlabels,ylabels,a=1.,sz=21):
        p=self.p
        for v,s in ylabels:
            y=float(self.y(v))
            p.line(self.left,y,self.left+self.w,y,STROKE,a*(.75 if v==0 else .4),1.3)
            p.text(s,self.left-13,y-sz*.35,sz,SOFT,"mono",a=a,align=1.)
        for u,s in xlabels:
            x=float(self.x(u))
            y=self.top+self.h
            p.line(x,self.top,x,y+4,STROKE,a*.34,1.)
            p.text(s,x,y+20,sz,SOFT,"mono",a=a,align=.5)
        return self

    def trace(self,xx,yy,c=CYAN,k=1.,a=1.,weight=3.,mark=True,area=False):
        if k<=.0001 or a<.002:
            return
        x,y=self.x(xx),self.y(yy)
        end=clip(k)*(len(x)-1)
        i=int(end)
        pts=list(zip(x[:i+1],y[:i+1]))
        if end>i:
            pts.append((mix(x[i],x[i+1],end-i),mix(y[i],y[i+1],end-i)))
        p=self.p
        p.canvas.save()
        p.canvas.clipRect(sk.Rect.MakeXYWH(self.left-5,self.top-5,self.w+10,self.h+10))
        if area:
            p.path([(x[0],self.top+self.h),*pts,(pts[-1][0],self.top+self.h)],c,a*.09,0.,True)
        p.path(pts,c,a,weight)
        if mark:
            p.dot(*pts[-1],6,c,a)
        p.canvas.restore()

    def limit(self,v,c=RED,a=1.):
        yy=self.y(v)
        for i in range(0,int(self.w),15):
            self.p.line(self.left+i,yy,self.left+i+8,yy,c,a,1.65)

    def legend(self,items,y,sz=24):
        p=self.p
        spacing=self.w/len(items)
        for k,(s,color) in enumerate(items):
            x=self.left+k*spacing
            p.line(x,y+sz*.49,x+24,y+sz*.49,color,1.,3.)
            p.text(s,x+38,y,sz,PAPER,width=spacing-45)
