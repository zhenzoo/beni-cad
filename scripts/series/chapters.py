from __future__ import annotations
import math
from episode import *
from exhibits import HERE, crop, source_image


def row(p,y,title,value,c=PAPER,k=1.,x=80,right=650,w=216,sz=30):
    p.text(title,x,y,sz-2,SOFT,a=k,width=w)
    p.text(value,right,y-1,sz+1,c,"cb",a=k,width=right-x-w-12,align=1.)


def caption(p,y,text,c=PAPER,k=1.,sz=31,x=80,w=589):
    p.text(text,x,y,sz,c,"cb" if sz>=30 else "cn",a=k,width=w)


def growth(t,t0,d=.85):
    return ramp(t,t0,t0+d)


def flag(p,t,y,ok,msg,t0,span=.85):
    p.verdict(80,y,ok,msg,growth(t,t0,span))


def progress(p,x,y,w,u,low,high,c=GOLD,sz=25):
    p.line(x,y,x+w,y,STROKE,.54,2.)
    p.line(x,y,x+w*u,y,c,1.,3.2)
    p.dot(x+w*u,y,12,c,.92,2.25)
    p.dot(x+w*u,y,5,c)
    for i,txt in enumerate((low,high)):
        p.dot(x+i*w,y,4.5,c)
        p.text(txt,x+i*w,y+31,sz,SOFT,"cn",width=w*.48,align=float(i))


def arrow(p,pt,head,c=GOLD,a=1.,w=2.45,b=11.):
    d=np.asarray(head)-pt
    s=np.linalg.norm(d)
    if s<.1:
        return
    d/=s
    n=np.array([-d[1],d[0]])
    tip=np.asarray(head)
    base=tip-d*min(b,.35*s)
    p.line(*pt,*tip,INK,.63*a,w+2.)
    p.line(*pt,*tip,c,a,w)
    p.path([base+n*b*.46,tip,base-n*b*.46],c,a,w)


def traced(p,pts,k,c=CYAN,a=1.,w=3.,dot=True):
    if k<=0. or len(pts)<2:
        return
    u=k*(len(pts)-1)
    m=int(u)
    lead=list(pts[:m+1])
    if m<u:
        lead.append(np.array(pts[m])+(u-m)*(np.asarray(pts[m+1])-pts[m]))
    p.path(lead,INK,.54*a,w+2.)
    p.path(lead,c,a,w)
    if dot:
        p.dot(*lead[-1],5.,c,a)


def ticks(nums,fmt="g"):
    return [(v,f"{v:{fmt}}") for v in nums]


def unit_chart(p,y,height,xrange,yrange,xt,yt,x=148,width=467):
    graph=Chart(p,x,y,width,height,xrange,yrange)
    graph.axes(ticks(xt),ticks(yt))
    return graph


def speed_band(p,x,y,w):
    cols=((6,38,84),(15,140,179),(255,194,59),(245,49,21))
    p.shade(x,y,x+w,y,[(q,1.) for q in cols],[0.,.34,.72,1.],(x,y,x+w,10.))


class Sequence(Episode):
    chapters=()
    track=()
    audio=()
    feather=.81
    veils=()

    def __init__(self,g):
        super().__init__(g)
        self.phases=tuple(q[1] for q in self.chapters)
        self.cues=(("focus",0.),*((k,self.start+t) for t,k in self.audio),("rise",self.start+self.runtime+.24))
        self.sources=list(getattr(self,"sources",[]))+[HERE/"chapters.py",HERE/"exhibits.py"]
        starts=[r[0] for r in self.chapters]+[self.runtime]
        ensure(min(np.diff(starts))>self.feather*2. and starts[0]==0.,"chapter spacing")
        ensure(len(set(self.phases))==len(self.phases),"chapter ids")
        ensure(self.track[0]==(0.,HOME) and self.track[-1][1]==HOME,"home")
        ensure(min(np.diff([r[0] for r in self.track]))>0. and self.track[-1][0]<=self.runtime,"camera keys")

    def labels(self,p,t,j,a):
        if a<.001:
            return
        p.save(a,label=self.phases[j])
        getattr(self,"draw_"+self.phases[j])(p,t)
        p.restore()

    def content(self,s,t):
        s.cam=along(t,*self.track)
        if self.veils:
            s.veil=solve(t,*self.veils)
            s.limit=.427
        j=next(i for i,q in reversed(list(enumerate(self.chapters))) if q[0]<=t)
        start,s.key,en,zh=self.chapters[j]
        end=self.chapters[j+1][0] if j+1<len(self.chapters) else self.runtime
        self.animate(s,t)
        a=gate(t,start,end,self.feather)
        s.title(en,zh,a)
        s.overlay(self.labels,t,j,a)
