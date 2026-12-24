from __future__ import annotations
from dataclasses import replace
import math
import re
import numpy as np

from stage_mesh import ROOT, WORK, LOG, ASSETS, WIDTH, HEIGHT, FPS, Meshes, cv2, read, ensure, dump, digest
from studio_render import Stage, Cam, Studio, tr, axis_angle
from lettering import (Paper, Chart, clip, ease, mix, gate, ramp, tint, PAPER, WHITE, SOFT, FAINT, STROKE,
                       GOLD, EMBER, CYAN, MINT, RED, INK, DARK)

HOME=Cam((10.,0.,109.),507.,33.,12.,.641,.492,65.)
ICE=(.24,.82,.91)
WARM=(1.,.56,.216)
HOT=(1.,.26,.17)
JADE=(.34,.97,.72)


def position(a,b,u):
    if u<=0:
        return replace(a)
    if u>=1:
        return replace(b)
    scale=b.span/a.span
    aim=u/(u+(1.-u)*scale**.44)
    p=tuple(mix(v,w,aim) for v,w in zip(a.aim,b.aim))
    return Cam(p,a.span*scale**u,*(mix(getattr(a,f),getattr(b,f),u) for f in ("az","el","cx","cy","lens","roll")))


def along(t,*marks):
    for (u,a),(v,b) in zip(marks,marks[1:]):
        if t<=v:
            return position(a,b,ramp(t,u,v))
    return replace(marks[-1][1])


def solve(t,*marks):
    for (u,a),(v,b) in zip(marks,marks[1:]):
        if t<=v:
            return mix(a,b,ramp(t,u,v))
    return marks[-1][1]


class Shot(Stage):
    def __init__(self,g,t):
        super().__init__(g)
        self.cam=replace(HOME)
        self.t=t
        self.labels=[]
        self.veil=0.
        self.limit=.394

    def overlay(self,draw,*args,**kwargs):
        self.labels.append((draw,args,kwargs))

    def title(self,en,zh,a=1.,**kw):
        self.overlay(Paper.title,en,zh,a,**kw)

    def note(self,txt,a=1.,**kw):
        self.overlay(Paper.note,txt,a,**kw)

    def body(self,a=1.,muted=0.,layer=2):
        return self.show(self.g.std&self.g.body,a,layer,muted)

    def focus(self,sel,k=1.,alpha=.22,accent=0.,rgb=WARM,layer=0,muted=.46):
        if k<.0001:
            return self
        self.opacity[sel]+=k*(1.-self.opacity[sel])
        self.layer[sel]=layer
        self.props[sel,3]*=1.-k
        self.mark(sel,k*accent,rgb)
        return self

    def spotlight(self,sel,u,dim=.22,accent=.29,rgb=WARM,muted=.5,layer=0):
        self.body(mix(1.,dim,u),muted*u)
        self.focus(sel,u,accent=accent,rgb=rgb,layer=layer)
        return self

    def fix(self,key):
        return self.positions(self.g.lookup[key])

    def xy(self,key):
        return self.cam.project(self.fix(key))

    def pin(self,point,**kw):
        self.overlay(lambda p:p.rings(*self.cam.project(point),**kw))

    def keyline(self,key,**kw):
        self.overlay(lambda p:p.leader(self.xy(key),**kw))

    def paint(self,p,key):
        for draw,args,kw in self.labels:
            draw(p,*args,**kw)
        p.brand(key)
        ensure(not p._state,"unclosed graphics layer")
        ensure(not p.overflow,("outside frame or too small",self.t,p.overflow))


class Episode:
    key=""
    name=""
    opener=("","")
    closing=("","")
    conclusion=()
    start=5.5
    runtime=0.
    tail=6.
    cues=()
    stops=()
    phases=()
    accent=.28
    dim=.35
    angle=33.
    color=WARM

    def __init__(self,g):
        self.g=g
        self.ref=read(LOG)["results"]
        self.std=g.std
        self.exterior=g.std&g.body
        self.left=g.modules==7
        self.right=g.modules==8
        self.head=g.modules==5
        self.pack=g.modules==2
        self.front=g.modules==1
        self.spine=g.modules==3
        self.torso=g.modules==4
        self.hip=g.modules==6
        self.covers=self.exterior
        self.hero=self.head&g.body
        self.receipt={}
        self.prepare()

    @property
    def duration(self):
        return self.start+self.runtime+self.tail

    @property
    def slug(self):
        return self.key+"-"+self.name

    def prepare(self):
        pass

    def match(self,pattern):
        rx=re.compile(pattern)
        sel=self.g.select(lambda k,_:bool(rx.search(k)))
        ensure(sel.any(),pattern)
        return sel

    def roles(self,*kinds):
        return self.g.select(lambda k,r:r["motion"] in kinds)

    def box(self,mask,span,az,el,cx=.67,cy=.5,lens=70.):
        a,b=self.g.box(mask)
        return Cam(tuple((a+b)*.5),span,az,el,cx,cy,lens)

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,az=self.angle,span=501.),k)
        s.spotlight(self.hero,k,self.dim,self.accent,self.color)

    def hero_graph(self,p,a):
        pass

    def cover(self,s,t):
        k=1.-ramp(t,2.52,self.start-.14)
        a=1.-ramp(t,self.start-1.48,self.start-.4)
        s.key="cover"
        self.hero_shot(s,k,t)
        s.title(*self.opener,a)
        s.overlay(self.hero_graph,a)

    def end_titles(self,p,t):
        a=ramp(t,.3,1.14)
        p.title(*self.closing,a)
        for j,line in enumerate(self.conclusion):
            if len(line)==2:
                label,value=line
                color=PAPER
            else:
                label,value,color=line
            y=453+130*j
            p.save(ramp(t,.58+j*.44,1.32+j*.44),label="conclusion")
            p.text(label,80,y,26,SOFT,width=595)
            p.text(value,80,y+45,39,color,"cb",width=630)
            p.restore()

    def end(self,s,t):
        s.key="closing"
        s.body()
        s.cam.az+=7.*ramp(t,0.,self.tail)
        s.overlay(self.end_titles,t)

    def shot(self,t):
        s=Shot(self.g,t)
        if t<self.start:
            self.cover(s,t)
        elif t<self.start+self.runtime:
            self.content(s,t-self.start)
        else:
            self.end(s,t-self.start-self.runtime)
        return s

    def frame(self,engine,t):
        shot=self.shot(t)
        pic=engine.render(shot,canvas=True)
        p=Paper(pic)
        shot.paint(p,self.key)
        cam=shot.cam
        small=cv2.resize(pic,(192,108),interpolation=cv2.INTER_AREA)
        rec=dict(t=round(t,5),key=shot.key,eye=cam.eye.round(5).tolist(),aim=np.round(cam.aim,5).tolist(),
                 projection=cam.matrix.round(10).tolist(),span=round(cam.span,6),az=round(cam.az,6),el=round(cam.el,6),
                 cx=round(cam.cx,6),cy=round(cam.cy,6),tri=engine.last_count,findings=shot.metrics,
                 text=p.lines,visible=int((shot.opacity>.05).sum()))
        return pic,small,rec
