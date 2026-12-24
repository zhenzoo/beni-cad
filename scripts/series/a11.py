from __future__ import annotations
import math
import os
from pathlib import Path
import random
from functools import lru_cache

import skia as sk
from lettering import Paper, ease, clip, mix, gate, ramp, rgba, tint, PAPER, SOFT, FAINT, CYAN, MINT, GOLD, RED, INK, WHITE, STROKE
from stage_mesh import WORK, ROOT, WIDTH, HEIGHT, FPS, read, digest, ensure, np, cv2
from review import validate_text
from engineering_paths import frame as original_frame

HERE = Path(os.environ.get("BENI_BEHIND", WORK / "behind-ca00644d"))
MEDIA = HERE / "cache"
NAME = "A11-behind-the-frames.mp4"
BG = (10, 17, 22)
CHAPTERS = (0,3,7.8,12,23.5,30.5,39.5,45,51.2,57.5,66.5,73,77.5,84)
SECONDS = CHAPTERS[-1]
N = SECONDS * FPS
WALL_IDS = (0,2,5,7,8,15,21,29,34)
RIBBON = ((2,528),(7,60),(34,43),(21,170),(5,175),(8,176),(29,110),(0,836),(15,152))
END_SHOT = (2,466)
REPORT = ROOT / "docs/assets/engineering"


def step(t,a,b):
    return clip((t-a)/(b-a))


def move(t,a,b,first,last):
    return round(mix(first,last,step(t,a,b)))


def size_zoom(a,b,k):
    return a*math.exp(math.log(b/a)*k)


def as_image(path,limit):
    data=cv2.imdecode(np.frombuffer(path.read_bytes(),np.uint8),cv2.IMREAD_UNCHANGED)
    ensure(data is not None,path.name)
    if limit and data.shape[1]>limit:
        h,w=data.shape[:2]
        data=cv2.resize(data,(limit,round(limit*h/w)),interpolation=cv2.INTER_AREA)
    if data.shape[2]==4:
        data=cv2.cvtColor(data,cv2.COLOR_BGRA2RGBA)
        data[:,:,:3]=(data[:,:,:3].astype(np.uint16)*data[:,:,3:].astype(np.uint16)//255).astype(np.uint8)
    else:
        data=cv2.cvtColor(data,cv2.COLOR_BGR2RGBA)
    return sk.Image.fromarray(data,colorType=sk.kRGBA_8888_ColorType,alphaType=sk.kPremul_AlphaType)


@lru_cache(900)
def thumb(k):
    return as_image(MEDIA/f"{k[0]}-{k[1]}.jpg",224)


@lru_cache(21)
def plate(k):
    if isinstance(k,str):
        return as_image(HERE/k,0)
    return as_image(MEDIA/f"{k[0]}-{k[1]}.jpg",0)


def put(p,k,cx,cy,w,alpha=1.,small=False):
    if alpha*p.opacity<.002 or w<.25:
        return
    img=thumb(k) if small else plate(k)
    h=w*img.height()/img.width()
    p.stamp(img,cx-w/2,cy-h/2,w,h,alpha)


def tile(p,k,x,y,w,a):
    if a<.002 or x+w*.5<0 or x-w*.5>WIDTH or y+w*.28125<0 or y-w*.28125>HEIGHT:
        return
    put(p,k,x,y,w,a,w<=420)


def matte(p,alpha=1.,cx=1150):
    p.shade(0,0,cx,0,[(BG,alpha),(BG,alpha*.97),(BG,0.)],[0,.41,1])
    p.shade(0,45,0,243,[(BG,alpha),(BG,0.)],[0,1])
    p.shade(0,1079,0,771,[(BG,alpha),(BG,0.)],[0,1])


def label(p,s,x,y,c=SOFT,a=1.,size=26,w=600,align=0):
    p.text(s,x,y,size,c,"cn",a,width=w,align=align)


def mono(p,s,x,y,sz=25,c=SOFT,a=1.,w=680,align=0):
    p.text(s,x,y,sz,c,"mono",a,width=w,align=align)


def headline(p,en,zh,amount=1.,width=552):
    p.title(en,zh,amount,x=80,y=174,w=width,n=88,z=58)


def strip(p,keys,t,y=886,h=104,a=1.,active=0,marks=False):
    if a<.002:
        return
    n=len(keys)
    w=(1760-8*(n-1))/n
    for j,key in enumerate(keys):
        x=80+(w+8)*j
        w1=w-2
        lit=clip(1-abs(active-j))
        p.save(a,0,4*(1-a))
        put(p,key,x+w/2,y+h/2,w1,.68+.32*lit,True)
        if lit>0:
            p.rect(x-2,y-(w1*9/16-h)/2-3,w+4,w1*9/16+6,GOLD,lit,0,2.3)
            p.rect(x,y-(w1*9/16-h)/2-3,w*lit,3,GOLD,.9)
        if marks:
            mono(p,f"{key[1]+1:04}",x,y+h+15,19,tint(FAINT,GOLD,lit))
        p.restore()


def pin(p,x,y,w,h,k,c=GOLD):
    for xx,dx in ((x,1),(x+w,-1)):
        for yy,dy in ((y,1),(y+h,-1)):
            p.path([(xx+24*dx,yy),(xx,yy),(xx,yy+24*dy)],c,k,3.5)


@lru_cache(62)
def pixels_of(img):
    return img.toarray(colorType=sk.kRGBA_8888_ColorType,alphaType=sk.kPremul_AlphaType)


@lru_cache(16)
def shade_values(x,y,u,v,colors,stops,box):
    left,top,right,bottom=box
    xx=np.arange(left,right,dtype=np.float32)+.5-x
    yy=np.arange(top,bottom,dtype=np.float32)+.5-y
    m=(xx[None,:]*(u-x)+yy[:,None]*(v-y))/((u-x)**2+(v-y)**2)
    alpha=np.interp(m,stops,[a for c,a in colors])
    back=np.repeat(np.rint(255*(1-alpha)).astype(np.uint8)[:,:,None],4,axis=2)
    front=np.empty_like(back)
    for i in range(3):
        front[:,:,i]=np.rint(np.interp(m,stops,[a*c[i] for c,a in colors])).astype(np.uint8)
    front[:,:,3]=255-back[:,:,3]
    return back,front


class Screen(Paper):
    def stamp(self,img,x,y,w,h,a=1.):
        a*=self.opacity
        if a<.002:
            return
        transform=self.canvas.getTotalMatrix()
        x+=transform.getTranslateX()
        y+=transform.getTranslateY()
        box=self.canvas.getDeviceClipBounds()
        left=max(box.left(),round(x))
        top=max(box.top(),round(y))
        right=min(box.right(),round(x+w))
        bottom=min(box.bottom(),round(y+h))
        if right<=left or bottom<=top:
            return
        src=pixels_of(img) if img.width()>250 else img.toarray(colorType=sk.kRGBA_8888_ColorType,alphaType=sk.kPremul_AlphaType)
        dst=self.arr[top:bottom,left:right]
        sx=w/img.width()
        sy=h/img.height()
        shift=np.array([[sx,0,x-left+.5*(sx-1.)],[0,sy,y-top+.5*(sy-1.)]],np.float32)
        cut=cv2.warpAffine(src,shift,(right-left,bottom-top),borderMode=cv2.BORDER_REPLICATE)
        if cv2.minMaxLoc(cut[:,:,3])[0]<255:
            alpha=cv2.extractChannel(cut,3)
            if a<.999:
                alpha=cv2.convertScaleAbs(alpha,alpha=a)
                cut=cv2.convertScaleAbs(cut,alpha=a)
            rest=cv2.cvtColor(255-alpha,cv2.COLOR_GRAY2RGBA)
            cv2.multiply(dst,rest,dst=dst,scale=1./255.)
            cv2.add(dst,cut,dst=dst)
        elif a>=.999:
            dst[:]=cut
        else:
            cv2.addWeighted(cut,a,dst,1-a,0,dst=dst)

    def rect(self,x,y,w,h,c,a=1.,radius=0.,pen=0.):
        if radius or pen or w*h<18000:
            return super().rect(x,y,w,h,c,a,radius,pen)
        m=self.canvas.getTotalMatrix()
        x+=m.getTranslateX()
        y+=m.getTranslateY()
        box=self.canvas.getDeviceClipBounds()
        dst=self.arr[max(box.top(),round(y)):min(round(y+h),box.bottom()),max(box.left(),round(x)):min(round(x+w),box.right())]
        if not dst.size:
            return
        a*=self.opacity
        solid=np.empty_like(dst)
        solid.view("<u4").fill(int.from_bytes(bytes((*c,255)),"little"))
        cv2.addWeighted(solid,a,dst,1-a,0,dst=dst)

    def shade(self,x,y,u,v,colors,stops,box=None):
        if max(c[1] for c in colors)*self.opacity<.002:
            return
        m=self.canvas.getTotalMatrix()
        dx,dy=m.getTranslateX(),m.getTranslateY()
        if box:
            l,t,w,h=box
            l,t,r,b=max(0,round(l+dx)),max(0,round(t+dy)),min(WIDTH,round(l+w+dx)),min(HEIGHT,round(t+h+dy))
        else:
            l,t,r,b=0,0,WIDTH,HEIGHT
        if colors[-1][-1]==0:
            if x==u and y<v:
                b=min(b,round(v))
            if x==u and y>v:
                t=max(t,round(v))
            if y==v and x<u:
                r=min(r,round(u))
        if r<=l or b<=t:
            return
        a=max(a for c,a in colors)
        norm=tuple((c,round(k/a,4)) for c,k in colors)
        weights,fg=shade_values(x,y,u,v,norm,tuple(stops),(l,t,r,b))
        dst=self.arr[t:b,l:r]
        k=a*self.opacity
        view=dst if k>=.999 else np.empty_like(dst)
        cv2.multiply(dst,weights,dst=view,scale=1./255.)
        cv2.add(view,fg,dst=view)
        if view is not dst:
            cv2.addWeighted(view,k,dst,1-k,0,dst=dst)

    def text(self,*args,**kwargs):
        before=self.opacity
        self.opacity*=getattr(self,"letter_strength",1.)
        try:
            return super().text(*args,**kwargs)
        finally:
            self.opacity=before


def reticle(p,x,y,r=27,a=1.,c=GOLD):
    p.dot(x,y,r+3,INK,.58*a,4)
    p.dot(x,y,r,c,a,3.)
    for u,v in ((0,1),(0,-1),(1,0),(-1,0)):
        p.line(x+u*(r-9),y+v*(r-9),x+u*(r+11),y+v*(r+11),INK,a*.65,5)
        p.line(x+u*(r-9),y+v*(r-9),x+u*(r+11),y+v*(r+11),c,a,2.5)
    p.dot(x,y,6.,INK,a)
    p.dot(x,y,3.,c,a)


def cursor(p,x,y,a=1.):
    if a>.001:
        outline=[(x,y),(x+7,y+37),(x+15,y+28),(x+23,y+43),(x+30,y+39),(x+22,y+24),(x+35,y+23)]
        p.path(outline,INK,.9*a,6,True)
        p.path(outline,PAPER,a,0,True)


def common(p,t,start,end,a,b):
    v=ramp(t,start,end)
    label(p,a,674,946,PAPER,1.-ramp(v,.0,.49),36,1164)
    label(p,b,674,946,PAPER,ramp(v,.51,1.),36,1164)


def meters(p,keys,pick,pos,a=1.):
    lo=min(keys)
    hi=max(keys)
    for i,n in enumerate(keys):
        x=80+517*(n-lo)/max(1,hi-lo)
        k=clip(1.-abs(i-pick))
        p.line(x,875-7*k,x,903+6*k,tint(CYAN if i<=pick else STROKE,GOLD,k),a,2.3+3*k)
    p.dot(80+517*clip(pos),920,5,GOLD,a)


def count(p,source,n,unit,sample,count,quantity):
    label(p,source,80,400,SOFT,size=32,w=540)
    text=f"{n:,}"
    w=p.text(text,80,460,95,GOLD,"r",width=374)
    label(p,unit,102+w,491,PAPER,size=36,w=518-w)
    label(p,sample,80,608,SOFT,size=32,w=540)
    w=p.text(f"{count:,}",80,666,95,CYAN,"r",width=380)
    label(p,quantity,102+w,697,PAPER,size=36,w=518-w)


def point(p,x,y,c,text,a=1.,dx=70,dy=-90):
    reticle(p,x,y,24,a,c)
    x2=x+dx
    y2=y+dy
    end=x2+(-26 if dx<0 else 26)
    p.path([(x,y),(x2,y2),(end,y2)],INK,.9*a,6.)
    p.path([(x,y),(x2,y2),(end,y2)],c,a,2.)
    w=41*len(text)+28
    xx=end-(w if dx<0 else 0)
    p.rect(xx,y2-32,w,64,INK,.9*a,7.)
    p.rect(xx+(w-4.5 if dx<0 else 0),y2-26,4.5,52,c,a,2.)
    label(p,text,xx+w*.5,y2-17,c,a,34,w-24,.5)


def stage(p,tag,readout,alpha=1.,c=GOLD):
    mono(p,tag,676,875,31,SOFT,alpha,555)
    label(p,readout,1840,873,c,alpha,34,588,1.)


L,T,W,H=676,176,1164,654.75
CX,CY=L+W*.5,T+H*.5


def loc(point):
    return L+point[0]*W/1920,T+point[1]*H/1080


def photo(p,key,a=1.):
    put(p,key,CX,CY,W,a)


def morph(p,keys,f):
    f=max(0,min(f,len(keys)-1))
    i=int(f)
    photo(p,keys[i])
    if i+1<len(keys):
        photo(p,keys[i+1],f-i)


def filmstrip(p,keys,progress,y=791,a=1.):
    n=len(keys)
    span=min(W,125*n)
    x=CX-span*.5
    width=span/n-5
    height=width*9/16
    p.rect(x-7,y-height*.5-7,span+14,height+14,INK,.88*a,5)
    for i,q in enumerate(keys):
        u=clip(1.-abs(progress-i))
        xx=x+(i+.5)*span/n
        put(p,q,xx,y,width,a*(.61+.39*u),True)
    p.rect(x+progress*span/n,y-height*.5-2.5,width+5,height+5,GOLD,a,0,3.)


def grid_positions(n,cols):
    rows=math.ceil(n/cols)
    w=min((W+8)/cols,(H+7)/rows/.5625)
    h=w*.5625
    return [(CX+(j%cols-(cols-1)*.5)*w,CY+(j//cols-(rows-1)*.5)*h,w-8) for j in range(n)]


def highlight(p,slot,tint_value,a=1.):
    cx,cy,w=slot
    h=w*9/16
    p.rect(cx-.5*w-2,cy-.5*h-2,w+4,h+4,tint_value,a,0,4.)
    pin(p,cx-.5*w-3,cy-.5*h-3,w+6,h+6,a,tint_value)


def gallery(p,t,keys,cols,start,choose,fly,hero,duration=.92,selected=None,dim=.66,shape=None):
    slots=grid_positions(len(keys),cols) if shape is None else shape
    selected=selected if selected is not None else list(range(len(keys)))
    tick=(round(t*FPS)-round(choose*FPS))/5
    j=selected[max(0,min(len(selected)-1,int(tick)))]
    amount=ramp(t,fly,fly+duration)
    if amount>=1.:
        return j,amount
    active=ramp(t,choose-.28,choose+.04)*(1.-ramp(t,fly-.07,fly+.16))
    for i,(key,(cx,cy,w)) in enumerate(zip(keys,slots)):
        if i==hero and amount>0:
            continue
        v=start+.32*i/len(keys)
        shown=ramp(t,v,v+.57)
        amp=(1.-amount)*shown
        k=1. if i==j else dim
        put(p,key,cx,cy+24*(1.-shown),w*(.91+.09*shown),amp*k,True)
    if amount>0:
        cx,cy,w=slots[hero]
        x=mix(cx,CX,amount)
        y=mix(cy,CY,amount)
        u=mix(w,W,amount)
        p.rect(x-u*.5-6,y-u*.28125-6,u+12,u*.5625+12,INK,.93*(1.-amount))
        put(p,keys[hero],x,y,u)
        highlight(p,(x,y,u),GOLD,1.-amount)
    elif active>.001:
        cx,cy,w=slots[j]
        highlight(p,slots[j],GOLD,active)
        u=clip(tick-int(tick))
        p.line(cx-w*.45+u*.90*w,cy-w*.267,cx-w*.45+u*.90*w,cy+w*.267,GOLD,active*.88,2.5)
        p.dot(cx-w*.5+14,cy-w*.28125+14,8,INK,active)
        p.dot(cx-w*.5+14,cy-w*.28125+14,5,GOLD,active)
    return j,amount


@lru_cache(1)
def drive_matrix():
    mosaic=np.zeros((20*54,30*96,4),np.uint8)
    mosaic[:]=(*BG,255)
    for j in range(600):
        img=thumb((7,j)).toarray(colorType=sk.kRGBA_8888_ColorType)
        r,c=divmod(j,30)
        mosaic[r*54+2:r*54+52,c*96+2:c*96+94]=cv2.resize(img,(92,50),interpolation=cv2.INTER_AREA)
    return sk.Image.fromarray(mosaic,colorType=sk.kRGBA_8888_ColorType)


class Cut:
    def __init__(self):
        self.groups=read(HERE/"folders.json")
        self.counts={i:len(v[1]) for i,v in enumerate(self.groups)}
        self.metrics=read(HERE/"study.json")
        samples=read(HERE/"readset.json")
        ensure(samples["summary"]==self.metrics["measured"],"wrong study")
        self.totals=samples["summary"]
        self.records=samples["records"]
        self.data=samples["details"]
        self.keys={s:[(v["group"],v["index"]) for v in q] for s,q in self.records.items()}
        self.image_count=sum(len(items) for items in self.keys.values())
        ensure(self.image_count==self.totals["count"] and self.counts[2]==len(self.keys["assembly"]),"sample count")
        self.wall=[]
        rng=random.Random(8621)
        for samples in self.keys.values():
            self.wall.extend(rng.sample(samples,min(115,len(samples))))
        rng.shuffle(self.wall)
        ensure(len(self.wall)>=23*21,"wall")
        self.wall[10*23+11]=(55,118)
        self.wall[10*23+13]=END_SHOT
        self.triggers=[v["index"] for v in self.records["drive"]]
        self.heights=np.array(self.data["grass"]["heights"])
        from drive_camera import frame_at
        self.anchors={j:frame_at(j/30).anchors["mesh"] for j in range(59,139)}
        from knee_section import frame_at as knee_frame
        self.knee_angles={i:math.degrees(knee_frame(i/FPS).knee) for i in range(80,119)}
        ensure(all(abs(v["check"]["knee_degrees"]-self.knee_angles[v["index"]])<.001 for v in self.records["flex"] if v["index"] in self.knee_angles),"knee timing")
        head=read(original_frame(self.groups[0][0])/"render.json")
        by_name={x["file"]:x for x in head["frames"].values()}
        self.head_layers(by_name)
        for j in range(1206,1249,2):
            a,b=[by_name[Path(self.groups[0][1][i]).name] for i in (j,j+1)]
            ensure(a["layer"]=="motor" and b["layer"]=="shell" and a["pose"]["clock"]==b["pose"]["clock"],"head layer time")

    def brand(self,p,t):
        p.shade(0,0,0,174,[(BG,.96),(BG,.92),(BG,.0)],[0,.46,1])
        p.brand("A11")
        mono(p,"GPT 6.3 Astra",1323,62,27,PAPER,1.,242)
        p.dot(1574,73,4.6,GOLD)
        mono(p,"Persistent Mode",1840,62,27,SOFT,1.,236,1)
        p.line(80,1044,1840,1044,STROKE,.4,1.25)
        p.line(80,1044,80+1760*clip(t/(SECONDS-1)),1044,GOLD,.95,2.25)

    def opening(self,p,t):
        pull=ramp(t,2.32,4.27)
        flood=ramp(t,4.12,6.18)
        dive=ramp(t,6.21,8.55)
        w=size_zoom(size_zoom(size_zoom(1448,354,pull),95,flood),1448,dive)
        x=mix(1188,960,pull)+mix(0,246,dive)
        y=mix(468,548,pull)
        pick=2*ramp(t,5.65,7.26)
        hero=(55,min(118,59+round(t*21)))
        arrive=(2,move(t,7.63,12.34,466,579))
        if .0<pull and dive<1:
            for r in range(-10,11):
                for c in range(-11,12):
                    if (c,r) in ((0,0),(2,0)):
                        continue
                    sx=x+(c-pick)*w*1.041
                    sy=y+r*w*.598
                    if r==0:
                        birth=3.08+.126*abs(c)
                    else:
                        birth=4.02+.079*abs(r)+.048*abs(c)
                    enter=ramp(t,birth,birth+.46)
                    k=self.wall[(r+10)*23+c+11]
                    tile(p,k,sx,sy+math.copysign(22*(1-enter),r),w*(.82+.18*enter),enter*(1.-dive)*(.78 if k[0] in (7,21,0,8,5) else .93))
        tile(p,hero,x-pick*w*1.041,y,w,1.-dive)
        fade=1.-ramp(t,2.28,3.13)
        matte(p,fade)
        p.save(fade,x=0,y=-32*(1.-fade))
        headline(p,"Behind the *frames","Beni 拆解幕后",width=646)
        p.text(f"{self.image_count:,}",78,411,176,GOLD,"r",width=595)
        label(p,"张图，怎么查？",80,620,PAPER,size=54)
        label(p,"抽帧  /  读模型  /  对照仿真",80,729,SOFT,size=36)
        p.restore()
        strip(p,RIBBON,t,882,104,fade,ramp(t,.0,2.75)*8)
        visible=ramp(t,3.28,3.74)
        ax=x+(2.-pick)*w*1.041
        tile(p,arrive,ax,y,w,visible)
        chosen=gate(t,5.48,7.95,.65)
        pin(p,ax-w*.5-5,y-w*.28125-5,w+10,w*.5625+10,chosen)
        if 3.10<t<7.92:
            a=gate(t,3.10,7.92,.55)
            p.shade(0,1078,0,690,[(BG,a),(BG,a*.94),(BG,0)],[0,.34,1])
            label(p,"从九组原图中，找出能对上工程记录的帧。",960,918,PAPER,a,42,1450,.5)
        if t>7.2:
            b=ramp(t,7.2,8.63)
            matte(p,b)
            p.save(ramp(t,7.65,8.55),x=0,y=15*(1-b))
            headline(p,"Exploded *view","拆开一台 Beni")
            mono(p,f"Blender   /   F{arrive[1]+1:04}.png",80,410,32,SOFT)
            p.text(f"{self.counts[2]:,}",80,482,131,GOLD,"r")
            label(p,"张图逐一对应装配位置",80,640,PAPER,size=41,w=620)
            label(p,"按帧号回读，查轮轴和云台有没有错位。",80,728,SOFT,size=33,w=675)
            p.restore()
            seq=[(2,round(j*(self.counts[2]-1)/8)) for j in range(9)]
            strip(p,seq,t,878,100,b,arrive[1]*8/(self.counts[2]-1))

    def drive(self,p,t):
        headline(p,"Inside *Drive","皮带跟上齿轮了吗")
        d=self.data["drive"]
        shots=self.keys["drive"]
        n=len(shots)
        cols=5
        start=14.
        focus=19.28
        zoom=.98
        wall=drive_matrix()
        u=ramp(t,12.97,13.91)
        if u<1.:
            for row in range(20):
                t0=11.69+.023*row
                a=ramp(t,t0,t0+.61)
                y=T+H*row/20
                p.canvas.save()
                p.canvas.clipRect(sk.Rect.MakeXYWH(L,y,W,H/20+.2))
                p.stamp(wall,L-88*(1.-a),T,W,H,a*(.88-.88*u))
                p.canvas.restore()
            for j in self.triggers:
                r,c=divmod(j,30)
                p.rect(L+c*W/30,T+r*H/20,W/30,H/20,GOLD,gate(t,12.54,13.61,.36),0,3.)
        normal=grid_positions(n,cols)
        anchors=[]
        for j,(x,y,w) in zip(self.triggers,normal):
            r,c=divmod(j,30)
            anchors.append((mix(L+(c+.5)*W/30,x,u),mix(T+(r+.5)*H/20,y,u),mix(35,w,u)))
        index,z=gallery(p,t,shots,cols,12.61,start,focus,2,zoom,dim=.53,shape=anchors)
        current=self.triggers[index]
        q=ramp(t,19.33,20.04)
        p.save(1.-ramp(q,0.,.49),0,-16*q)
        count(p,"连续渲染",d["frames"],"张图","回到 Blender 读位置",n,"个时刻")
        meters(p,self.triggers,index,current/(d["frames"]-1))
        label(p,"图号从 0 起，模型帧号从 1 起",80,962,SOFT,size=30,w=540)
        p.restore()
        p.save(ramp(q,.51,1.),0,12*(1.-q))
        label(p,"把皮带顶点和轨迹对齐",80,407,SOFT,size=34,w=550)
        v=next(x["check"] for x in self.records["drive"] if x["index"]==96)
        err=next(a for k,a in v["deformed"].items() if "Belt" in k)
        label(p,"第 97 帧的最大位置偏差",80,514,PAPER,size=37,w=535)
        mono(p,f"{err*1000:.5f} μm",80,597,58,CYAN,1.,538)
        label(p,f"模型回读限值   {d['belt_limit_mm']*1000:.0f} μm",80,714,GOLD,size=38,w=542)
        label(p,"查的是动画与设计轨迹的一致性",80,945,SOFT,size=30,w=540)
        p.restore()
        if z>=1.:
            frame=60+36*step(t,20.26,21.48)+41*step(t,22.2,23.87)
            j=round(frame)
            morph(p,[(7,i) for i in range(60,138)],frame-60)
            x,y=loc(self.anchors[j])
            a=gate(t,20.31,23.29,.42)
            reticle(p,x,y,69-14*a,a,GOLD)
            cursor(p,x+28+70*(1.-a),y+22+55*(1.-a),a)
            stage(p,f"{j:05}.png   /   {j+1:03} of 600","啮合处 · 连续回放",1.,CYAN)
        else:
            if t<13.55:
                stage(p,"transmission.blend",f"{d['frames']} 张渲染图",1.-ramp(t,13.14,13.55))
            elif t<focus:
                stage(p,f"{current:05}.png   /   {current+1:03} of 600",f"读取   {index+1:02} / {n}",gate(t,13.55,focus,.24))
            else:
                stage(p,"00060.png   /   061 of 600","定位皮带与主动轮",ramp(t,focus,focus+.35))
        common(p,t,19.32,20.08,"沿时间轴取图，对照相机、皮带和弹簧的位置。","放大啮合处，逐帧对照齿轮和皮带的动作。")

    def flex(self,p,t):
        d=self.data["flex"]
        headline(p,"Flex *cable","排线弯到哪儿最紧")
        items=self.keys["flex"]
        slots=grid_positions(10,5)
        slots=[(x,y-167.,w) for x,y,w in slots]
        j,z=gallery(p,t,items,5,23.15,23.96,26.12,4,.88,shape=slots)
        h=1.-ramp(t,26.06,26.46)
        a=ramp(t,26.48,26.96)
        p.save(h)
        count(p,"膝关节连续渲染",d["frames"],"张图","读回角度与排线形状",len(items),"个时刻")
        label(p,"同一根柔板，跟着转轴收放。",80,895,SOFT,size=34,w=531)
        p.restore()
        if h>.001:
            p.save(h*ramp(t,23.58,23.98))
            for i in (3,5,6):
                xx=CX+385*(i-5 if i>4 else -1)
                if i==5:
                    xx=CX
                s=self.records["flex"][i]
                put(p,items[i],xx,622,366)
                label(p,f"第 {s['check']['frame']} 帧   {s['check']['knee_degrees']:+.1f}°",xx,753,SOFT,size=29,w=342,align=.5)
            p.restore()
            c=self.records["flex"][j]["check"]
            stage(p,f"{items[j][1]:04}.png",f"膝关节  {c['knee_degrees']:+.1f}°",h)
        f=80+38*step(t,27.03,29.36)
        deg=float(np.interp(f,list(self.knee_angles),list(self.knee_angles.values())))
        if z>=1.:
            morph(p,[(34,i) for i in range(80,119)],f-80)
            reticle(p,*loc((1218,534)),165,gate(t,27.01,30.47,.55),GOLD)
            filmstrip(p,items,4+np.interp(f,[80,99,118],[0,1,2]),a=gate(t,27.,30.49))
            stage(p,f"{round(f):04}.png",f"膝关节   {deg:+.1f}°",a)
        p.save(a)
        label(p,"沿排线内侧求半径",80,405,SOFT,size=34)
        label(p,f"模型扫描   {d['poses']} 个姿态",80,475,PAPER,size=40,w=540)
        angles=np.array(d["degrees"])
        rad=np.array(d["bend"])
        xx=80+513*(angles-angles.min())/np.ptp(angles)
        yy=584+158*(rad.max()-rad)/np.ptp(rad)
        idx=int(np.argmin(abs(angles-deg)))
        p.path(list(zip(xx,yy)),STROKE,.56,3)
        p.path(list(zip(xx[:idx+1],yy[:idx+1])),CYAN,1.,4.3)
        x,y=xx[idx],yy[idx]
        p.line(x,571,x,753,GOLD,.49,2.)
        p.dot(x,y,8,GOLD)
        mono(p,f"{angles[0]:.0f}°",80,766,26,SOFT)
        mono(p,f"{angles[-1]:+.0f}°",593,766,26,SOFT,1.,260,1)
        label(p,f"最小半径   {d['min_mm']:.2f} mm",80,860,CYAN,size=45,w=540)
        label(p,f"中心线半径减去半个板厚  {d['thickness_mm']*.5:.2f} mm",80,950,SOFT,size=26,w=537)
        p.restore()
        common(p,t,26.19,26.79,"按帧号读关节角度，对照铜带的卷绕方向。","从 −45° 扫到 +65°，找出内侧半径最小的位置。")

    def battery(self,p,t):
        d=self.data["battery"]
        rows=self.records["battery"]
        headline(p,"First *contact","标注真的指向卡扣吗")
        names=list(d["labels"])
        by_layer=[[v for v in rows if v["check"]["target"]==name] for name in names]
        keys=[(21,v[i]["index"]) for v in by_layer for i in (4,10,len(v)//2,len(v)-9,len(v)-3)]
        ensure(keys[0]==(21,d["miss"]["frame"]),"battery pick")
        j,z=gallery(p,t,keys,5,30.14,31.0,33.36,0,.96,[0,2,5,7,10,12,15,17,20,22,0])
        h=1.-ramp(t,33.2,33.54)
        show=ramp(t,33.58,33.97)
        p.save(h)
        count(p,"电池模组渲染",d["frames"],"张图","标注位置投回三维模型",len(rows),"张图")
        labels=("快拆卡扣","电池触点","串联电芯","保护板","电量计")
        for i,tag in enumerate(labels):
            x=82+(i%3)*179
            y=843+(i//3)*77
            v=1. if j//5==i else .43
            p.dot(x+6,y+15,5,GOLD,v)
            label(p,tag,x+23,y,GOLD if i==j//5 else SOFT,v,32,148)
        p.restore()
        stage(p,f"{keys[j][1]:04}.png",f"定位  /  {labels[j//5]}",h)
        p.save(show)
        label(p,"从光标向模型发一条射线",80,398,SOFT,size=34,w=558)
        label(p,"先碰到什么零件？",80,464,PAPER,size=43)
        rev=ramp(t,35.58,36.65)
        for i,(text,c,symbol) in enumerate((("外壳","red","×"),("右侧卡扣","mint","✓"))):
            alpha=1. if i==0 else .18+.82*rev
            y=585+95*i
            color=RED if c=="red" else MINT
            p.dot(105,y+22,20,color,alpha,2.5)
            if i==0:
                p.line(97,y+14,113,y+30,color,alpha,3)
                p.line(97,y+30,113,y+14,color,alpha,3)
            else:
                p.path([(95,y+22),(103,y+30),(116,y+14)],color,alpha,3)
            label(p,text,154,y,color,alpha,42,255)
            label(p,"偏移测试" if i==0 else "命中目标",576,y+9,SOFT,alpha,31,153,1.)
        p.line(80,799,605,799,STROKE,.63,1.)
        label(p,"内部干涉另用实体模型计算",80,845,SOFT,size=30,w=534)
        label(p,f"检查 {d['pairs']} 对零件",80,914,PAPER,size=42)
        p.restore()
        if z>=1.:
            f=37+45*step(t,37.67,39.89)
            morph(p,[(21,i) for i in range(37,83)],f-37)
            old=loc(d["miss"]["moved_to"])
            new=loc(d["hit"]["tip"])
            k=gate(t,34.27,37.81,.33)
            if k>.001:
                point(p,*old,RED,"外壳",k*(1.-.54*rev),-82,-109)
                p.line(*old,mix(old[0],new[0],rev),mix(old[1],new[1],rev),INK,k*.57,5.)
                p.line(*old,mix(old[0],new[0],rev),mix(old[1],new[1],rev),GOLD,k,2.)
                point(p,*new,MINT,"卡扣",k*ramp(rev,.7,1.),81,88)
                cursor(p,mix(old[0],new[0],rev)+6,mix(old[1],new[1],rev)+6,k)
            stage(p,f"{round(f):04}.png",("测试错点" if rev<.5 else "命中右侧卡扣") if f<37.2 else "回放卡扣动作",show,RED if rev<.5 else MINT)
        common(p,t,33.42,34.08,"五排图分别定位卡扣、触点、电芯、保护板和电量计。","故意把标注移到外壳，再移回右侧卡扣。")

    def body(self,p,t):
        d=self.data["body"]
        rows=self.records["body"]
        keys=self.keys["body"]
        headline(p,"Battery *bay","抽出电池会不会卡住")
        select=[0,3,6,8,10,12,14,16]
        j,z=gallery(p,t,keys,5,39.18,39.93,41.65,0,.84,select)
        s=1.-ramp(t,41.65,42.)
        count(p,"机身渲染",d["frames"],"张图","对照左右卡扣的位移",len(rows),"张图")
        label(p,f"CAD 每隔 {d['step_mm']:.1f} mm 取一点",80,830,SOFT,size=32,w=521)
        label(p,f"{d['poses']} 个装入位置无实体穿插",80,903,CYAN,size=36,w=548)
        if z>=1.:
            f=18*step(t,42.5,44.63)
            morph(p,keys,f)
            j=round(f)
        r=rows[j]
        if z>=1.:
            a=ramp(t,42.48,42.84)
            p.rect(746,742,1018,71,INK,.93*a,10.)
            u=r["check"]["travel"]/d["travel_mm"]
            for i in range(d["poses"]):
                tx=799+908*i/(d["poses"]-1)
                p.dot(tx,776,5.5,CYAN if i/(d["poses"]-1)<=u else STROKE,a)
            p.dot(799+908*u,776,10.,GOLD,a)
            p.dot(799+908*u,776,16.,GOLD,a,2.)
        stage(p,Path(r["file"]).name,f"抽出   {r['check']['travel']:.2f} mm",s+ramp(t,42.05,42.45))
        label(p,"跟踪两侧卡扣的位置，再沿电池仓检查装入路径。",676,945,PAPER,size=36,w=1164)

    def board(self,p,t):
        d=self.data["board"]
        headline(p,"Copper *layers","封装下面接到哪里")
        keys=self.keys["board"]
        columns=[0,4,8,12,16,20,24,28]
        ids=[q+offset for offset in (0,1) for q in columns]
        cells=[keys[i] for i in ids]
        slots=[(CX+(i%4-1.5)*293,CY+(i//4-1.5)*164,278)for i in range(len(cells))]
        choice=[0,8,1,9,2,10,3,11,4,12]
        j,z=gallery(p,t,cells,4,44.68,45.36,47.49,12,.97,choice,shape=slots,dim=.74)
        v=1.-ramp(t,47.41,47.86)
        u=ramp(t,47.9,48.3)
        p.save(v)
        count(p,"板卡渲染",d["frames"],"张图","匹配同一机位和时刻",d["pairs"],"对图层")
        label(p,"上两排看铜层，下两排看元件。",80,884,SOFT,size=32,w=534)
        p.restore()
        p.save(u)
        label(p,"影像板导通模型",80,415,SOFT,size=36)
        label(p,f"{d['layers']} 层铜  /  {d['vias']:,} 个过孔",80,503,GOLD,size=41,w=526)
        label(p,"从网络表逐层追踪",80,638,SOFT,size=31)
        label(p,f"{d['reachable']:,} / {d['islands']:,}",80,710,CYAN,size=68,w=541)
        label(p,"块铜箔可从对应网络到达",80,830,PAPER,size=36,w=543)
        label(p,"读数来自重建板网络。",80,949,SOFT,size=29)
        p.restore()
        if z>=1.:
            i=16+2*round(6*step(t,48.46,50.96))
            foil,case=keys[i:i+2]
            photo(p,case)
            x=L+W*ramp(t,48.56,50.1)
            p.canvas.save()
            p.canvas.clipRect(sk.Rect.MakeXYWH(L,T,x-L,H))
            photo(p,foil)
            p.canvas.restore()
            if L<x<L+W:
                p.line(x,T,x,T+H,INK,.6,9.)
                p.line(x,T,x,T+H,GOLD,1.,4.)
            stage(p,"A350   /   ISP",f"同机位   {i//2+1} / {d['pairs']}",u)
        else:
            stage(p,"ISP / "+("Copper" if j<8 else "Package"),f"配对   {ids[j]//2+1:02} / {d['pairs']}",v)
        common(p,t,47.61,48.22,"先按机位把芯片封装和铜层配成一对。","擦去封装看焊盘，再用网络表核对板内连接。")

    def optics(self,p,t):
        d=self.data["optics"]
        keys=self.keys["optics"]
        headline(p,"Light *path","眼罩挡住了多少光")
        choices=[round(i*51/19) for i in range(20)]
        cells=[keys[i] for i in choices]
        j,z=gallery(p,t,cells,5,50.91,51.66,53.36,6,.87,[0,3,6,10,14,16,18,19])
        fade=1.-ramp(t,53.23,53.72)
        on=ramp(t,53.72,54.14)
        p.save(fade)
        count(p,"主摄和双目渲染",d["frames"],"张图","定位主摄第 4 片镜片",len(keys),"张图")
        label(p,"用镜片中心检查光轴位置",80,886,SOFT,size=32)
        stage(p,Path(self.records["optics"][choices[j]]["file"]).name,"主摄镜组  /  定位")
        p.restore()
        p.save(on)
        label(p,"同一视场角落   /   588 nm",80,398,SOFT,size=34)
        for i,n in enumerate(d["rays"]):
            y=500+127*i
            glow=ramp(t,53.64+i*1.14,54.27+i*1.14)
            color=(RED,GOLD,MINT)[i]
            p.save(.25+.75*glow)
            mono(p,f"0{i+1}",80,y+9,28,FAINT)
            label(p,f"{n} / {d['rays'][-1]}",144,y,color,size=44,w=173)
            for v in range(d["rays"][-1]):
                cx=362+(v%15)*16
                cy=y-7+(v//15)*12
                p.dot(cx,cy,4,color if v<n*glow else STROKE,1. if v<n*glow else .44)
            p.restore()
        label(p,"各版通过的光线数",80,907,SOFT,size=34)
        p.restore()
        if z>=1.:
            f=choices[6]+(51-choices[6])*step(t,54.24,56.94)
            i=round(f)
            morph(p,keys,f)
            check=self.records["optics"][i]
            px=check["check"]["pixel"]
            reticle(p,*loc(px),40,gate(t,54.24,55.88,.32))
            stage(p,Path(check["file"]).name,"光线追迹" if check["check"]["section"] else "第 4 片镜片  /  光心",on)
        common(p,t,53.47,54.18,"按镜片编号找回同一片玻璃，对照它在画面里的位置。","固定光源和视场，逐版改眼罩，再追同一束光。")

    def head_layers(self,by_name):
        layers={}
        for j,name in enumerate(self.groups[0][1]):
            row=by_name[Path(name).name]
            q=row["pose"]
            if q["name"] not in ("hole","tube","membrane"):
                continue
            key=(q["name"],q["j"])
            pose,stack=layers.setdefault(key,(q,{}))
            ensure(pose==q and row["layer"] not in stack,"crossed mic layers")
            stack[row["layer"]]=(0,j)
        self.route=[]
        for name in ("hole","tube","membrane"):
            js=sorted(j for k,j in layers if k==name)
            ensure(js==list(range(1,1+len(js))),"missing mic pose")
            for j in js:
                pose,stack=layers[(name,j)]
                ensure(set(pose["faces"])==set(stack),"wrong acoustic stack")
                first,last=pose["faces"][0],pose["faces"][-1]
                self.route.append((stack[first],stack[last],pose["weight"],name,j))
        ensure(self.route[7][0]==(0,696),"hole entrance")

    def ears(self,p,t):
        headline(p,"Three *mics","从声孔追到振膜")
        d=self.data["ears"]
        q=d["layers"]
        numbers=[696,700,707,715,724,732,740,764,776,786,791,799,805,813,814,824,839,851,858,866,882]
        keys=[(0,i) for i in numbers]
        layers={v["index"]:v["check"]["layer"] for v in self.records["ears"]}
        ensure([layers[i] for i in numbers]==[k for k in ("array","mic","bore") for _ in range(7)],"strip order")
        slots=[(CX+(i%7-3)*167,308+(i//7)*199,159) for i in range(21)]
        j,z=gallery(p,t,keys,7,57.16,57.89,60.62,0,.93,[0,2,4,6,7,9,11,13,14,16,18,20,0],shape=slots)
        a=1.-ramp(t,60.43,60.84)
        show=ramp(t,60.91,61.5)
        p.save(a)
        label(p,"头部合成素材",80,401,SOFT,size=34)
        label(p,f"{d['frames']:,} 张   /   {len(q)} 类图层",80,474,GOLD,size=47,w=548)
        label(p,"按对象筛出与收音有关的图",80,626,SOFT,size=32,w=541)
        label(p,f"{len(self.keys['ears'])} 张",80,697,CYAN,size=69)
        label(p,"按同一个机位的时间合成剖面",80,903,SOFT,size=30,w=540)
        for i,(name,code) in enumerate((("阵列与声孔","array"),("麦克风局部","mic"),("导声道剖面","bore"))):
            y=199+i*199
            c=GOLD if j//7==i else SOFT
            label(p,f"{name}   {q[code]} 张",L,y,c,size=34,w=620)
            p.line(1090,y+16,1836,y+16,c,.46,1.5)
        stage(p,Path(self.groups[0][1][numbers[j]]).name,["找入口","看封装","查声道"][j//7])
        p.restore()
        if z>=1.:
            f=7+67*step(t,61.55,63.46)+48*step(t,63.46,64.94)+43*step(t,64.94,66.65)
            i=round(f)
            first,last,weight,source,k=self.route[i]
            photo(p,first)
            if last!=first:
                photo(p,last,weight)
            a=gate(t,62.13,63.32,.38)
            if a>.001:
                hit=next(v for v in self.records["ears"] if v["index"]==first[1])
                reticle(p,*loc(hit["check"]["focus"]),42,a)
            stage(p,Path(self.groups[0][1][(last if weight>=.5 else first)[1]]).name,
                  {"hole":"阵列  /  声孔","tube":"声孔  /  导声道","membrane":"导声道  /  振膜"}[source],show)
        p.save(show)
        label(p,"沿声道计算三路频响",80,395,PAPER,size=35)
        label(p,"相对声压变化  /  dB",80,484,SOFT,size=28)
        hz=np.asarray(d["hz"])
        x=80+520*(hz-hz[0])/np.ptp(hz)
        u=step(t,61.65,65.31)
        m=round((len(x)-1)*u)
        p.line(80,683,600,683,STROKE,.52,1.5)
        for i,c in enumerate((GOLD,SOFT,CYAN)):
            y=683-145*np.array(d["db"][i])
            p.path(list(zip(x,y)),c,.27,2.)
            p.path(list(zip(x[:m+1],y[:m+1])),c,1.,4 if i!=1 else 2.)
            p.dot(x[m],y[m],6,c)
        mono(p,"100 Hz",80,731,26,SOFT)
        mono(p,"6 kHz",601,731,26,SOFT,1.,150,1.)
        for i,c in enumerate((GOLD,SOFT,CYAN)):
            mono(p,f"M{i+1} {d['peak'][i]:.2f}",80+180*i,820,29,c)
        label(p,f"模型最大偏差   {max(d['peak']):.2f} dB",80,912,CYAN,size=42,w=542)
        p.restore()
        common(p,t,60.54,61.29,"先按图层排成三行，依次找声孔、麦克风和剖面。","沿剖面取长度和截面，三路分别计算，找最大偏差。")

    def grass(self,p,t):
        d=self.data["grass"]
        keys=self.keys["grass"]
        slots=[round(j*(len(keys)-1)/24) for j in range(25)]
        focus=[0,3,6,9,12,15,18,21,24]
        j,z=gallery(p,t,[keys[i] for i in slots],5,66.18,66.89,68.78,0,.83,focus)
        a=1.-ramp(t,68.72,69.16)
        b=ramp(t,69.17,69.58)
        headline(p,"On the *grass","轮轴和重心各晃多少")
        p.save(a)
        count(p,"整段越野渲染",d["frames"],"张图","截取同一段直线草地",len(keys),"张图")
        label(p,"按帧号配对轮轴和重心高度",80,883,SOFT,size=32,w=535)
        stage(p,f"F{keys[slots[j]][1]+1:04}.png","同一套越野轮")
        p.restore()
        p.save(b)
        label(p,"仿真位移  /  同一比例尺",80,399,SOFT,size=32)
        f=(len(keys)-1)*step(t,69.6,72.95)
        k=round(f)
        for i,(col,name,c,v) in enumerate(((2,"轮轴",GOLD,d["axle"]),(3,"重心",CYAN,d["center"]))):
            y=498+235*i
            label(p,name,80,y,c,size=39)
            mono(p,f"{v:.2f} mm",590,y,39,c,1.,275,1)
            values=self.heights[:,col]
            xx=np.linspace(80,590,len(values))
            yy=y+137-4.36*(values-values.mean())
            p.line(80,y+137,590,y+137,STROKE,.43,1.8)
            p.path(list(zip(xx,yy)),c,.23,3.)
            p.path(list(zip(xx[:k+1],yy[:k+1])),c,1.,4.4)
            p.dot(xx[k],yy[k],7,c)
            p.line(xx[k],y+70,xx[k],y+197,c,.48,1.5)
        label(p,"起伏取最高点与最低点之差。",80,966,SOFT,size=28)
        p.restore()
        if z>=1.:
            morph(p,keys,f)
            stage(p,f"F{keys[k][1]+1:04}.png",f"轨迹采样   {k+1:02} / {len(keys)}",b)
        common(p,t,68.78,69.46,"抽出同一段草地上的连续帧，对准仿真时间。","每走一帧，取两个高度。重心的起伏小于轮轴。")


    def memory(self,p,t):
        headline(p,"Match *layers","同一机位叠两张图")
        d=self.metrics["memory"]
        mono(p,d["source"],80,425,28,FAINT)
        label(p,"Blender 头部渲染日志",80,498,PAPER,size=36)
        mono(p,d["label"],80,595,62,CYAN,1.,537)
        label(p,f"第 {d['frame']:,} 帧记录到的峰值",80,731,SOFT,size=31)
        label(p,"整台电脑的内存峰值未知。",80,925,FAINT,size=26)
        ensure(Path(self.groups[0][1][1222]).name==d["plate"],"Blender peak plate")
        keys=[(0,j+n) for n in (0,1) for j in range(1214,1234,2)]
        j,z=gallery(p,t,keys,5,72.62,73.42,74.7,4,.84,[0,1,2,3,14,4])
        if z>=1.:
            photo(p,(0,1222))
            a=ramp(t,75.71,76.88)
            photo(p,(0,1223),a)
            j=14 if a>=.5 else 4
        stage(p,Path(self.groups[0][1][keys[j][1]]).name,"电机层" if j<10 else "外壳层")
        common(p,t,74.68,75.48,"按机位和时间配对电机层、外壳层。","这两张用来合成画面，不计入校核图。")

    def closing(self,p,t):
        gb=self.totals["size"]/1e9
        mean=self.totals["mean_bytes"]/1e6
        count=sum(q["pool"] for q in self.totals["sections"].values())
        u=ramp(t,77.25,82.7)
        f=move(t,77.14,83.97,6,118)
        scale=mix(1358,1286,u)
        put(p,(55,f),1322-53*u,480,scale)
        matte(p,1.,1117)
        headline(p,"On the *disk","校核用图有多大",width=646)
        label(p,f"{self.image_count:,} 张  ×  平均 {mean:.4f} MB",80,418,PAPER,size=39,w=741)
        label(p,"≈",80,561,GOLD,size=70,w=100)
        p.text(f"{gb:.2f} GB",179,527,138,GOLD,"r",width=573)
        label(p,f"从 {len(self.totals['sections'])} 组共 {count:,} 张原图中取样",80,708,SOFT,size=33,w=700)
        label(p,"只计与工程记录配对的图",80,799,CYAN,size=38)
        mono(p,"BENI    /    ENGINEERING    /    FRAME STUDY",80,947,25,FAINT,1.,908)
        label(p,f"合计  {self.totals['size']:,} 字节",1840,944,SOFT,size=30,w=754,align=1)

    def render(self,p,t):
        shots=(self.opening,self.drive,self.flex,self.battery,self.body,self.board,self.optics,self.ears,
               self.grass,self.memory,self.closing)
        breaks=CHAPTERS[3:-1]
        i=sum(q<=t for q in breaks)
        point=next(((k,q) for k,q in enumerate(breaks) if abs(t-q)<.44),None)
        if point:
            k,q=point
            u=ramp(t,q-.44,q+.44)
            p.letter_strength=1.-ramp(u,.04,.46)
            shots[k](p,t)
            matte_layer=np.empty_like(p.arr)
            matte_layer.view("<u4").fill(int.from_bytes(bytes((*BG,255)),"little"))
            overlay=Screen(matte_layer)
            overlay.letter_strength=ramp(u,.54,.96)
            shots[k+1](overlay,t)
            p.overflow.extend(overlay.overflow)
            if u>=.5:
                p.lines=overlay.lines
            cv2.addWeighted(matte_layer,u,p.arr,1.-u,0,dst=p.arr)
        else:
            shots[i](p,t)
        p.letter_strength=1.
        self.brand(p,t)
        ensure(not p.overflow,("frame bounds",t,p.overflow))
        validate_text(p.lines,round(t*FPS))
        return shots[i].__name__
