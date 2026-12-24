import os
from functools import lru_cache
from pathlib import Path
from math import ceil, hypot
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shot_design import W,H,INK,MID,HAIR,BG,PAPER,envelope,ease,mix

FONTS=Path(__file__).resolve().parent/"fonts"
WIN=Path(os.environ["WINDIR"])/"Fonts"
MONO=FONTS/"geistmono"/"GeistMono[wght].ttf"
FACE={
    "r":FONTS/"instrumentserif"/"InstrumentSerif-Regular.ttf",
    "i":FONTS/"instrumentserif"/"InstrumentSerif-Italic.ttf",
    "cn":WIN/"HarmonyOS_Sans_SC_Regular.ttf",
    "cb":WIN/"HarmonyOS_Sans_SC_Bold.ttf",
    "mono":MONO,
    "bold":MONO,
}
AA=2


@lru_cache(None)
def font(style,size):
    f=ImageFont.truetype(str(FACE[style]),int(size*AA))
    if style in ("mono","bold"):
        f.set_variation_by_axes([560 if style=="bold" else 455])
    return f


def widths(s,style,size):
    return font(style,size).getlength(s)/AA


def title_runs(s):
    return [(part,"r" if i%2==0 else "i",75,-1.25,INK) for i,part in enumerate(s.split("*")) if part]


@lru_cache(330)
def typeset(seq):
    letters=[]
    x=0
    for s,face,size,track,color in seq:
        f=font(face,size)
        for i,c in enumerate(s):
            letters.append((c,f,round(x),color))
            advance=f.getlength(s[i:i+2]) - (f.getlength(s[i+1]) if i+1<len(s) else 0.)
            x+=advance+track*AA
    canvas=Image.new("RGBA",(max(2,ceil(x+AA*38)),AA*150))
    pen=ImageDraw.Draw(canvas)
    for c,f,x0,color in letters:
        pen.text((AA*16+x0,AA*103),c,font=f,anchor="ls",fill=color)
    box=canvas.getbbox()
    if box is None:
        return Image.new("RGBA",(1,1))
    return canvas.crop(box)


def line(s,style,size,color=INK,tracking=0):
    return typeset(((s,style,size,tracking,color),))


@lru_cache(64)
def heading(en,cn,figures):
    title=typeset(tuple(title_runs(en)))
    zh=line(cn,"cn",58,INK,-.45)
    rows=[]
    x=0
    for title_text,s in figures:
        num=line(title_text,"r",52)
        caption=line(s,"cn",28,MID,.05)
        rows.append((x,num,caption))
        x+=max(num.width,caption.width)+AA*58
    fw=max(title.width,zh.width,x-58*AA)
    height=AA*237 if rows else AA*140
    frame=Image.new("RGBA",(fw+4,height+8))
    frame.alpha_composite(title,(0,0))
    frame.alpha_composite(zh,(0,AA*80))
    for offset,num,caption in rows:
        frame.alpha_composite(num,(offset,AA*157))
        frame.alpha_composite(caption,(offset,AA*208))
    return frame.crop(frame.getbbox())


@lru_cache(140)
def legend(en,cn,spec,facing):
    parts = [line(en.upper(),"bold",34,INK,.15),line(cn,"cn",39,INK,0)]
    if spec:
        asc=all(ord(c)<256 or c in "×–°Ø·±" for c in spec)
        parts.append(line(spec,"mono" if asc else "cn",32,MID,.03))
    w=max(p.width for p in parts)
    frame=Image.new("RGBA",(w,139*AA))
    for z,part in zip((0,42,96),parts):
        frame.alpha_composite(part,(0 if facing>0 else w-part.width,z*AA))
    return frame.crop(frame.getbbox())


def fade(im,opacity):
    if opacity>.999:
        return im
    layer=im.copy()
    layer.putalpha(layer.getchannel('A').point(lambda x:x*opacity))
    return layer


def overlaps(a,b):
    return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])


class Lettering:
    def __init__(self,image,strict=False):
        self.image=image.convert("RGB")
        self.width=image.width
        self.r=image.width/W
        self.regions=[]
        self.leaders=[]
        self.strict=strict
        self.diagnostics=[]

    def mark(self,im,xy,opacity=1.,facing=1,role="label"):
        if opacity<=0.002:
            return
        x,y=xy
        w,h=im.width/AA,im.height/AA
        if facing<0:
            x-=w
        box = (x,y,x+w,y+h)
        if min(x,y)<2 or box[2]>W-2 or box[3]>H-2:
            raise ValueError(("Crop",role,box))
        problem=[k for k,b in self.regions if overlaps(b,box)]
        if problem and opacity>.08:
            raise ValueError(("Collision",role,problem))
        if opacity>.08:
            self.regions.append((role,box))
            rect=[round(i*self.r) for i in box]
            patch=np.asarray(self.image.crop(rect).convert("L"))
            dark=float(np.mean(patch<151))
            if dark>.012:
                self.diagnostics.append(("Type overlaps model",role,round(dark,3)))
                if self.strict:
                    raise ValueError(self.diagnostics[-1])
        size=max(1,round(w*self.r)),max(1,round(h*self.r))
        small=im.resize(size,Image.Resampling.LANCZOS)
        small=fade(small,opacity)
        self.image.paste(small,(round(x*self.r),round(y*self.r)),small)

    def title(self,caption,t):
        q=envelope(t,caption.start,caption.end,.28,.19)
        if q<=0.002:
            return
        img=heading(caption.en,caption.cn,caption.figures)
        self.mark(img,(caption.x,caption.y+8*(1-q)),q,role=caption.cn)

    def hairline(self,pts,opacity=1.,thickness=1.3,endring=False):
        if opacity<=.002:
            return
        pts=np.asarray(pts,dtype=float)
        lo=np.floor(pts.min(0)-9).astype(int)
        hi=np.ceil(pts.max(0)+9).astype(int)
        scale=max(2*self.r,3.)
        coords=[tuple(np.round((p-lo)*scale).astype(int)) for p in pts]
        im=Image.new("RGBA",tuple(np.ceil((hi-lo)*scale).astype(int)))
        d=ImageDraw.Draw(im)
        width=max(1,round(scale*thickness))
        d.line(coords,fill=(255,254,254,166),width=width+round(1.6*scale),joint="curve")
        d.line(coords,fill=HAIR,width=width,joint="curve")
        if endring:
            x,y=coords[-1]
            for r,c,w in [(5,(255,255,255,203),3.5),(5,HAIR,1.35)]:
                rr=round(r*scale)
                d.ellipse((x-rr,y-rr,x+rr,y+rr),outline=c,width=round(w*scale))
        target=tuple(np.maximum(1,np.round((hi-lo)*self.r).astype(int)))
        part=fade(im.resize(target,Image.Resampling.LANCZOS),opacity)
        self.image.paste(part,tuple(np.round(lo*self.r).astype(int)),part)

    def pointer(self,link,t,position):
        x,y=link.at
        p=envelope(t,link.start,link.end,.24,.16)
        if p<=.002:
            return
        tip=np.asarray(position,dtype=float)
        origin=np.array([x-link.facing*18,y+59])
        if tip[0]<12 or tip[0]>W-12 or tip[1]<12 or tip[1]>H-12:
            raise ValueError(("Leader anchor outside frame",link.anchor,tuple(tip)))
        elbow=origin-np.array([link.facing*35.,0.])
        if (elbow[0]-tip[0])*link.facing<0:
            raise ValueError(("Leader reversed",link.cn,elbow,tip))
        self.hairline([origin,elbow,tip],p,1.35,True)
        self.leaders.append((link.anchor,tuple(origin),tuple(tip)))
        mark=legend(link.en,link.cn,link.spec,link.facing)
        self.mark(mark,(x,y),p,link.facing,link.cn)

    def vertical(self,u,y1,y2,label,opacity):
        self.hairline([(u,y1),(u,y2)],opacity,1.8)
        for y in [y1,y2]:
            self.hairline([(u-19,y),(u+19,y)],opacity,1.8)
        tag=line(label,"mono",41)
        self.mark(tag,(u+32,(y1+y2-tag.height/AA)/2),opacity,role="height")


def paper(w=W):
    h=round(w*9/16)
    yy,xx=np.ogrid[:h,:w]
    r=((xx/w-.53)/.405)**2+((yy/h-.472)/.558)**2
    return Image.fromarray((np.array(BG)+(np.array(PAPER)-BG)[None,None,:]*np.exp(-1.32*r[...,None])).astype("uint8"))
