import argparse
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
from functools import lru_cache

import ezdxf
from ezdxf.enums import TextEntityAlignment
from fontTools.ttLib import TTFont as Font
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "deliveries/prototype/mechanics"
PAPER = (420.,297.)
MM = 72/25.4
FACES = {"BeniCN":"simfang.ttf","BeniISO":"GENISO.ttf"}
NAMES = {
    "BX": ("开窗压板","6061","BN-M-101"),
    "BT": ("背夹底孔试件","SUS304","BN-M-102"),
    "PC": ("维护口小板孔位","覆铜板","BN-M-103"),
    "AS": ("维护口量规定位","组合件","BN-M-100"),
}
ORIGIN = {"BX": (56.,159.,365.,109.,10.),"BT":(64.,180.,251.,108.,5.),
          "PC":(64.,180.,251.,117.,5.),"AS":(64.,180.,251.,105.,5.)}
WEIGHT = {"contour":.5,"hidden":.25,"axis":.25,"dim":.25,"hatch":.25,
          "frame":.5,"thin":.25,"section":.5,"pointer":.25}
LINES = {"hidden":(3.,.75),"axis":(6.,.75,.25,.75)}
PICTURES = ("F","T","L","R")
SHEETS = ("AS","BX","BT","PC")


def read(path):
    return json.loads(path.read_bytes())


def hash_of(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def number(x):
    return ("%.6f"%x).rstrip("0").rstrip(".") or "0"


def midpoint(p,q):
    return ((p[0]+q[0])/2,(p[1]+q[1])/2)


def rotate(p,angle):
    return (-p[1],p[0]) if angle==90 else p


@lru_cache(maxsize=None)
def face(f):
    name = os.environ.get(f.upper()+"_FONT")
    path = Path(name) if name else Path(os.getenv("WINDIR",""))/"Fonts"/FACES[f]
    font = Font(path)
    if font["OS/2"].fsType & (2|256|512):
        raise ValueError("font embedding restricted")
    pdfmetrics.registerFont(TTFont(f,str(path)))
    return font


@lru_cache(maxsize=None)
def glyph(ch):
    f = "BeniISO" if ord(ch)<128 or ch in "⌀φ°×±Ø↧⌵" else "BeniCN"
    font = face(f)
    cmap = font.getBestCmap()
    if ord(ch) not in cmap:
        raise ValueError(("missing glyph",ch))
    g = font["glyf"][cmap[ord(ch)]]
    g.recalcBounds(font["glyf"])
    u = font["head"].unitsPerEm
    return f,g.xMin/u,g.yMin/u,g.xMax/u,g.yMax/u


def char_plan(s,scale=1.):
    pieces=[]
    x=0.
    mixed=any(ord(ch)>127 and ch not in "⌀φ°×±Ø↧⌵" for ch in s)
    for ch in s:
        if ch==" ":
            x+=1.7
            continue
        f,x0,y0,x1,y1=glyph(ch)
        zh=f=="BeniCN"
        if pieces:
            x+=1.63 if zh or pieces[-1][1]=="BeniCN" else .79 if "." in (ch,pieces[-1][0]) else .66
        if zh:
            sy=5./(glyph("中")[4]-glyph("中")[2])
            sx=.718*sy
            base=-sy*(glyph("中")[4]+glyph("中")[2])/2.
        else:
            sy=3.5/(glyph("H")[4]-glyph("H")[2])
            sx=sy
            base=-sy*(glyph("H")[4]+glyph("H")[2])/2.
        width=(x1-x0)*sx
        pieces.append([ch,f,x-x0*sx,base,sx,sy,x,y0*sy+base,x+width,y1*sy+base])
        x+=width
    return [(ch,f,*[v*scale for v in vals]) for ch,f,*vals in pieces],x*scale,mixed


def to_page(t,c):
    x,y,s=t
    k,*v=c
    if k=="L":
        return (k,x+s*v[0],y+s*v[1],x+s*v[2],y+s*v[3])
    return k,x+s*v[0],y+s*v[1],s*v[2],*v[3:]


def paths(raw):
    visible,hidden = raw["visible"],raw["hidden"]
    accepted = {}
    for kind, curves in (("contour",visible),("hidden",hidden)):
        for op,*values in curves:
            if op!="L":
                yield kind,(op,*values)
                continue
            a,b,c,d=values
            if a!=c and b!=d:
                yield kind,(op,*values)
                continue
            horizontal=b==d
            mask=(horizontal,b if horizontal else a)
            prev=accepted.setdefault(mask,[])
            low,high=sorted((a,c) if horizontal else (b,d))
            spans=[(low,high)]
            for u,v in prev:
                next_spans=[]
                for x,y in spans:
                    if y<=u or x>=v:
                        next_spans.append((x,y))
                    else:
                        next_spans.extend([(x,min(y,u)),(max(x,v),y)])
                spans=[p for p in next_spans if p[1]-p[0]>.00001]
            prev.append((low,high))
            for u,v in spans:
                yield kind,("L",u,b,v,b) if horizontal else ("L",a,u,a,v)


class Sheet:
    def __init__(self,key,data):
        self.key,self.src=key,data
        x,y,l,t,s=ORIGIN[key]
        self.views={"F":(x,y,s),"L":(l,y,s),"T":(x,t,s)}
        if key=="AS":
            self.views["R"]=(241.,104.,s)
        self.x,self.y,self.s=x,y,s
        self.w,self.h,self.d=data["size"]
        self.elements=[]
        self.words=[]
        self.dims=[]
        self.holes=[]
        self.blame=[]
        self.section_zone=None

    def line(self,x,y,u,v,ink="thin",id=""):
        if math.hypot(x-u,y-v)>1.e-5:
            self.elements.append((ink,id,("L",x,y,u,v)))

    def cross(self,x,y,a,b=None):
        if b is None:
            b=a
        self.line(x-a,y,x+a,y,"axis")
        self.line(x,y-b,x,y+b,"axis")

    def poly(self,pts,ink="contour",id=""):
        for a,b in zip(pts,pts[1:]):
            self.line(*a,*b,ink,id)

    def box(self,x,y,w,h,ink="frame"):
        self.poly([(x,y),(x+w,y),(x+w,y+h),(x,y+h),(x,y)],ink)

    def point(self,u,v,view="F"):
        x,y,s=self.views[view]
        return (x+s*u,y+s*v)

    def text(self,x,y,s,limit=0,align="center",role="",vertical=False,scale=1.):
        let,width,mixed=char_plan(s,scale)
        if limit and width>limit+.01:
            self.blame.append(["overwide",s,round(width-limit,2)])
        offset={"left":0.,"right":-width,"center":-.5*width}[align]
        self.words.append(dict(x=x,y=y,text=s,rotation=90 if vertical else 0,
                               width=width,dx=offset,role=role,scale=scale,cn=mixed))
        return width

    def arrow(self,tip,tail,id=""):
        x,y=tip
        a,b=tail
        n=math.hypot(a-x,b-y)
        if n<2.2:
            raise ValueError(("short arrow",id))
        dx,dy=(a-x)/n,(b-y)/n
        u,v=x+2.5*dx,y+2.5*dy
        self.elements.append(("dim",id,("P",[(x,y),(u-dy*.25,v+dx*.25),(u+dy*.25,v-dx*.25)])))

    def dim(self,id,p,q,k,v=False,ext=0,view="F",text=None):
        i=int(v)
        if p[i]>q[i]:
            p,q=q,p
        a,b=p[i],q[i]
        gap=b-a
        val=gap/self.views[view][2]
        lab=text or number(val)
        if abs(float(lab)-val)>1.e-5:
            raise ValueError(("size mismatch",id,lab,val))
        def xy(r,s):
            return (s,r) if v else (r,s)
        for point in (p,q):
            end=point[1-i]
            delta=1 if k>end else -1
            self.line(*point,*xy(point[i],k+delta*2.),"dim",id+":ext")
        width=char_plan(lab)[1]
        if not ext and gap<width+3.:
            ext=1
        outside=ext or gap<6.
        reach=width+5.
        lo=a-(reach if ext<0 else 4. if outside else 0.)
        hi=b+(reach if ext>0 else 4. if outside else 0.)
        self.line(*xy(lo,k),*xy(hi,k),"dim",id+":axis")
        self.arrow(xy(a,k),xy(lo if outside else b,k),id+":a")
        self.arrow(xy(b,k),xy(hi if outside else a,k),id+":b")
        mid=a-reach/2 if ext<0 else b+reach/2 if ext>0 else (a+b)/2.
        self.text(*xy(mid,k+(-3.45 if v else 3.45)),lab,role=id,vertical=v)
        self.dims.append(dict(key=id,view=view,p=p,q=q,pos=k,vertical=v,distance=round(val,6),value=lab))

    def lead(self,id,tip,elbow,end,lab,lower=None):
        self.arrow(tip,elbow,id+":arrow")
        self.poly([tip,elbow,(end,elbow[1])],"pointer",id+":leader")
        where=(end+elbow[0])*.5
        wid=abs(end-elbow[0])
        self.text(where,elbow[1]+3.85,lab,wid,role=id)
        if lower:
            self.text(where,elbow[1]-4.2,lower,wid,role=id+":more")

    def views_draw(self):
        for k,t in self.views.items():
            for ink,c in paths(self.src["views"][k]):
                self.elements.append((ink,k,to_page(t,c)))


    def table(self,x,top,widths,rows,h=10.,offset=0):
        w=sum(widths)
        y=top-len(rows)*h
        self.box(x,y,w,len(rows)*h)
        for i,row in enumerate(rows):
            if i:
                self.line(x,top-i*h,x+w,top-i*h,"thin" if i!=1 else "frame")
            u=x
            for j,(name,col) in enumerate(zip(row,widths,strict=True)):
                if i==0 and j:
                    self.line(u,top,u,y,"thin")
                if name:
                    self.text(u+col*.5,top-(i+.5)*h,name,col-2.,role="table")
                u+=col
        return y

    def notes(self,x,y,lines,limit):
        self.text(x,y,"技术要求",align="left")
        for i,t in enumerate(lines):
            self.text(x,y-9.5*(i+1),t,limit,align="left",role="note")

    def sheet_border(self,n):
        name,mat,job=NAMES[self.key]
        self.box(25,5,390,287)
        for x,y,u,v in ((210,0,210,10),(210,297,210,287),(0,148.5,30,148.5),(420,148.5,410,148.5)):
            self.line(x,y,u,v,"frame","alignment")
        self.box(235,5,180,56)
        self.line(315,5,315,61,"frame")
        self.line(365,5,365,61,"frame")
        self.line(235,33,365,33,"frame")
        for y in (42,51):
            self.line(235,y,315,y)
        self.line(235,23.5,315,23.5)
        self.line(235,14.5,315,14.5)
        for x in (252,273,295):
            self.line(x,33,x,61)
        for x in (252,275,292):
            self.line(x,5,x,33)
        for x,t in [(243.5,"标记"),(262.5,"更改"),(284,"签名"),(305,"日期")]:
            self.text(x,37.5,t,16.)
        self.text(243.5,46.5,"A")
        self.text(262.5,46.5,"评审")
        for y,k,l in [(28.25,"设计","复核"),(19.,"校对","工艺"),(9.75,"审核","批准")]:
            self.text(243.5,y,k)
            self.text(283.5,y,l)
        self.line(315,18,365,18)
        self.line(340,18,340,33)
        self.text(340,54,"材料")
        self.text(340,42,mat,47.)
        self.text(327.5,25.5,"比例")
        self.text(352.5,25.5,f"{int(self.s)}:1")
        self.text(340,11.5,"第 %s 张  共 4 张"%n,48.)
        for y in (47,32,19):
            self.line(365,y,415,y,"frame")
        self.text(390,54,"Beni",45.,scale=1.45)
        self.text(390,39.5,name,47.)
        self.text(390,25.5,job,47.,role="id")
        self.poly([(371,9.5),(381,7.5),(381,16.5),(371,14.5),(371,9.5)],"contour","symbol")
        self.line(369,12,383,12,"axis","symbol")
        self.elements.extend([("contour","symbol",("C",389,12,r)) for r in (4.5,2.5)])
        self.cross(389,12,6.)
        self.text(404,12,"A3",13.)
        self.text(34,282.5,"仅供核对   禁止加工",110.,align="left",role="decision")
        self.text(405,282.5,"第一角画法   单位 mm",126.,align="right",role="unit")

    def label_axis(self,x,y,detail):
        self.text(x,y,"主视图外廓左下角为坐标原点",align="left",role="datum")
        self.text(x,y-10,"X 向右，Y 向上",align="left")
        self.text(x,y-20,detail,align="left",role="limits")

    def section(self,base):
        cut=self.src["section"]
        x,y,s=self.views["F"]
        self.views["A"]=(x,base,s)
        a,b=x-6,x+self.w*s+6
        yp=y+cut["z"]*s
        for point,sign in ((a,-1),(b,1)):
            self.line(point,yp,point+sign*5,yp,"section","cut")
            tip=point+sign*3,yp
            self.line(*tip,tip[0],yp+8,"dim")
            self.arrow(tip,(tip[0],yp+8),"cut")
            self.text(tip[0]+sign*4.5,yp+5.7,"A")
        for loop in cut["paths"]:
            pts=[self.point(u,v,"A") for u,v in loop]
            self.poly(pts+pts[:1],"section","cutEdges")
            spans=list(zip(pts,pts[1:]+pts[:1]))
            lo,hi=min(x-y for x,y in pts),max(x-y for x,y in pts)
            gap=3.5
            start=math.floor(lo/gap)
            stop=math.ceil(hi/gap)
            for j in range(start,stop+1):
                offset=j*gap+.137
                hits=[]
                for (ax,ay),(bx,by) in spans:
                    f,g=ax-ay-offset,bx-by-offset
                    if f*g<0:
                        t=f/(f-g)
                        hits.append((ax+(bx-ax)*t,ay+(by-ay)*t))
                if len(hits)%2:
                    raise ValueError("odd section")
                hits.sort()
                for p,q in zip(hits[::2],hits[1::2],strict=True):
                    self.line(*p,*q,"hatch","A")
        self.text(x+s*self.w/2.,base+self.d*s+7.4,"A-A",role="section")
        for u,v,angle,z,end in self.src["features"]["cones"]:
            if v!=cut["z"]:
                continue
            self.line(x+s*u,base-3,x+s*u,base+self.d*s+3.,"axis")

    def front_limits(self):
        r=.42 if self.key=="BX" else 1.1
        p=self.point
        top=self.h-r
        self.dim("overallWidth",p(0,top),p(self.w,top),268.)
        self.dim("overallHeight",p(4.7+r if self.key=="BX" else r,0),p(r,self.h),36.,True)
        u,v,s=self.views['L']
        self.dim("overallDepth",p(0,self.h-r,"L"),p(self.d,self.h-r,"L"),v+self.h*s+13.,
                 ext=1 if self.d*s<19 else 0,view="L")

    def bolt_pattern(self,coords=True):
        p=self.point
        for u in (8.85,27.75):
            for v in (2.75,8.15):
                self.cross(*p(u,v),11.8)
        if coords:
            self.dim("bossBase",p(0,self.h-1.1),p(8.85,8.15),253.)
            self.dim("bossPitch",p(8.85,8.15),p(27.75,8.15),253.)
            self.dim("bossRow",p(27.75,2.75),p(27.75,8.15),237.,True)
            self.dim("bottomRow",p(29.5,0),p(27.75,2.75),237.,True,ext=-1)
        self.lead("edgeRadius",p(.32218,.32218),(52.,164.),32.,"4-R1.1")

    def draw_bezel(self):
        self.front_limits()
        self.section(70.)
        p=self.point
        for u in (2.45,21.35):
            self.cross(*p(u,6.72),22.8)
        self.dim("tab",p(4.7,.42),p(19.1,.42),134.)
        self.dim("tabStep",p(4.28,4.26),p(5.12,0),45.,True)
        self.dim("windowWidth",p(5.4,1.71),p(18.4,1.71),146.)
        self.dim("windowHeight",p(13.,.47),p(13.,7.57),186.,True)
        self.lead("outer",p(23.38+.42/math.sqrt(2),8.69+.42/math.sqrt(2)),(307,271),337,"8-R0.42")
        self.lead("inner",p(6.64-1.24/math.sqrt(2),6.33+1.24/math.sqrt(2)),(137,211),168,"4-R1.24")
        self.lead("countersink",p(21.35+2*.70710678,6.72-2*.70710678),(309,181),352,
                  "2-⌀2.28","⌵ ⌀4 × 90°")
        rows=[("孔位","X","Y","大端直壁深","锥面终深"),
              ("左","2.45","6.72","0.247","1.107"),("右","21.35","6.72","0.247","1.107")]
        self.table(34,48,[27,28,28,45,41],rows,10.)
        self.text(34,55,"主视图左下角起，X 向右，Y 向上",180.,align="left",role="datum")
        self.notes(303,144,["外形及窗口横向居中","窗底距下沿 0.47","沉头座朝电池仓","核薄边与压板平面度","毛刺与公差待审","未定材料状态及表面处理"],104.)
        self.holes=[["countersink",u,6.72,2.28,2.28,1.43,"D4 90deg land 0.247"] for u in (2.45,21.35)]

    def draw_clamp(self):
        self.front_limits()
        self.bolt_pattern()
        self.section(33.)
        p=self.point
        self.dim("boreDepth",p(27.75+.8,0,"A"),p(27.75+.8,4.95,"A"),227.,True,view="A")
        self.dim("strap",p(0,5.91,"A"),p(0,6.15,"A"),49.,True,ext=1,view="A")
        self.lead("boss",p(27.75+1.7*.70710678,8.15+1.7*.70710678),
                  (225.,241.),246.,"4-⌀3.4")
        self.lead("bore",p(8.85-.8*.70710678,2.75-.8*.70710678),
                  (91.,159.),63.,"4-⌀1.6")
        self.lead("drill",p(8.85,5.430688,"A"),(92.,76.),64.,"4-118°")
        self.text(303.,260.,"四处避让窗中心",99.,align="left")
        self.table(303.,253.,[19,32,32],[("窗","X","Y"),
            ("A1","15.9","3.3"),("A2","15.9","7.6"),("B1","20.7","3.3"),("B2","20.7","7.6")],10.)
        self.text(303.,195.,"原点取主视外廓左下角",104.,align="left",role="datum")
        self.text(303.,185.,"X 向右，Y 向上",102.,align="left")
        self.text(303.,175.,"窗宽 2.15  高 1.96",102.,align="left",role="slotSize")
        self.text(303.,165.,"四角 R0.76   贯通",102.,align="left",role="slotR")
        self.notes(266.,143.,["四处底孔均未攻牙","孔深不含钻尖，核查孔底剩余壁厚","检查套筒同轴与薄板连接工艺","试片通过后再定牙深与扭矩","板材牌号为候选，硬度与处理待定","工艺、配合与未注公差待审核"],139.)
        self.holes=[["pilot",x,y,1.6,1.6,4.95,"point 118deg"] for x in (8.85,27.75) for y in (2.75,8.15)]
        self.holes.extend([["aperture",x,y,2.15,1.96,.24,"R0.76"] for x in (15.9,20.7) for y in (3.3,7.6)])

    def draw_pcb(self):
        self.front_limits()
        self.bolt_pattern()
        p=self.point
        self.lead("hole",p(27.75+1.85*.70710678,8.15+1.85*.70710678),(225.,242.),246.,"4-⌀3.7")
        for u in [15.9,20.7]:
            for v in [3.3,7.6]:
                self.cross(*p(u,v),3.35)
        for u in [14.55,22.05]:
            self.cross(*p(u,5.45),3.)
        self.table(34.,86.,[24,28,28,30,30,48],
           [("孔组","X","Y","横向","竖向","形式"),
            ("A1","15.9","3.3","0.85","0.6","屏蔽脚槽"),
            ("A2","15.9","7.6","0.85","0.6","屏蔽脚槽"),
            ("B1","20.7","3.3","0.85","0.6","屏蔽脚槽"),
            ("B2","20.7","7.6","0.85","0.6","屏蔽脚槽"),
            ("C","14.55","5.45","⌀0.55","","定位圆孔"),
            ("D","22.05","5.45","0.75","0.55","定位槽")],9.8)
        self.label_axis(304.,252.,"槽端均为半圆")
        self.text(304.,222.,"横向为包含两端的总长",103.,align="left")
        self.text(304.,212.,"机身坐标 Y 与图上 X 反向",103.,align="left")
        self.notes(265.,150.,["只核孔位和板框，未定义网络","屏蔽脚极限装配有干涉风险","定位圆孔与长槽方向不得互换","尚未决定槽孔金属化与孔壁铜厚","板厚、材料和成品孔公差待核","本图不能代替电路板生产数据"],138.)
        self.holes=[["pillar",x,y,3.7,3.7,.64,"through"] for x in (8.85,27.75) for y in (2.75,8.15)]
        self.holes.extend([["shell",x,y,.85,.60,.64,"slot"] for x in (15.9,20.7) for y in (3.3,7.6)])
        self.holes.extend([["locator",14.55,5.45,.55,.55,.64,"round"],["locator",22.05,5.45,.75,.55,.64,"slot"]])


    def draw_assembly(self):
        self.front_limits()
        p=self.point
        for x in (8.85,27.75):
            for y in (2.75,8.15):
                self.cross(*p(x,y),11.4)
        self.dim("bossPitch",p(8.85,8.15),p(27.75,8.15),252.)
        self.dim("bossRow",p(27.75,2.75),p(27.75,8.15),234.,True)
        self.dim("refX",p(0,1.1),p(18.30,5.45),169.)
        self.dim("refY",p(1.1,0),p(18.3,5.45),49.,True)
        self.cross(*p(18.3,5.45),24.,10.7)
        self.text(317.5,166.,"B",role="rear")
        self.line(240.,214.,249.,214.,"dim","cut")
        self.arrow((249.,214.),(240.,214.),"cut")
        self.text(244.5,219.,"B",role="viewArrow")
        ends=[(75,83),(49,83),(76,155),(103,155),(145,83),(139,155),(269,165)]
        for k,((name,u,v,hits),(ex,ey)) in enumerate(zip(self.src["sight"].values(),ends,strict=True),1):
            px,py=p(u,v,name)
            sign = 1 if ex>=px else -1
            self.poly([(px,py),(ex,ey),(ex+sign*10.,ey)],"pointer","part"+str(k))
            if k in (3,4,7):
                self.arrow((px,py),(ex,ey),"item"+str(k))
            else:
                self.elements.append(("dim","part",("D",px,py,.6)))
            self.text(ex+sign*5.,ey+4.1,str(k),role="member",scale=1.43)
        self.table(302.,262.,[18.,61.,25.],[
            ("序号","量规组成","数量"),("7","固定脚","4"),("6","插座绝缘座","1"),
            ("5","插座金属壳","1"),("4","背夹底孔试件","1"),("3","绝缘膜","1"),
            ("2","小板","1"),("1","开窗压板","1")],10.5)
        self.text(405.,167.,"同一坐标，省去壳体与螺钉",78.,align="right")
        self.notes(240.,91.,["断电试配，核小板孔槽方向及开窗对中","背夹未攻牙，禁止拧紧和接线"],167.)
        self.text(34.,66.,"轴向定位",align="left")
        self.text(87.,66.,"从压板正面量向板背",align="left")
        a=self.src["members"]
        origin=a["OpenBezel"]["box"][0]
        self.table(34.,58.,[38.,27.,28.,40.,27.,28.],
            [("零件","近端","远端","零件","近端","远端"),
             *[tuple(x for name,key in pair for x in (name,*[number(a[key]["box"][i]-origin) for i in (0,3)])) for pair in [
                (("压板","OpenBezel"),("板材","ServiceBoard")),
                (("插座壳","ServiceShell"),("绝缘膜","ServiceLiner")),
                (("绝缘座","SeatSample"),("背夹","ClampPilot"))]]],10.4)

    def compose(self):
        self.sheet_border(SHEETS.index(self.key)+1)
        self.views_draw()
        {"AS":self.draw_assembly,"BX":self.draw_bezel,"PC":self.draw_pcb,"BT":self.draw_clamp}[self.key]()
        return self

    def facts(self):
        return dict(views=self.views,words=self.words,dimensions=self.dims,holes=self.holes,
                    arrows=[(label,op[1]) for ink,label,op in self.elements if op[0]=="P"],
                    lines=[(label,op) for ink,label,op in self.elements if op[0]=="L" and ink=="dim"],
                    outline_count=sum(1 for k,id,op in self.elements if k=="contour" and id in PICTURES))


def glyphs(t):
    letters,_,_=char_plan(t["text"],t["scale"])
    for c,f,x,y,w,h,x0,y0,x1,y1 in letters:
        a,b=rotate((x+t["dx"],y),t["rotation"])
        left,bottom=rotate((x0+t["dx"],y0),t["rotation"])
        right,top=rotate((x1+t["dx"],y1),t["rotation"])
        bounds=(t["x"]+min(left,right),t["y"]+min(bottom,top),t["x"]+max(left,right),t["y"]+max(bottom,top))
        yield c,f,t["x"]+a,t["y"]+b,w,h,bounds


def print_sheet(cv,page,variant=""):
    cv.saveState()
    cv.scale(MM,MM)
    cv.setLineCap(0)
    cv.setLineJoin(0)
    for pen,role,op in page.elements:
        if variant=="omit_arrow" and role=="overallWidth:a":
            continue
        if variant=="omit_line" and role=="overallHeight:axis":
            continue
        cv.setLineWidth(WEIGHT[pen])
        kind,*v=op
        if pen=="axis" and kind=="L":
            length=math.hypot(v[2]-v[0],v[3]-v[1])
            intervals=max(1,round((length-6.)/7.75))
            dash=(length-1.75*intervals)/(intervals+1.)
            cv.setDash((dash,.75,.25,.75),0) if length>=12 else cv.setDash()
        elif pen=="hidden" and kind=="L":
            length=math.hypot(v[2]-v[0],v[3]-v[1])
            n=max(2 if length>=2.5 else 1,round((length+.75)/3.75))
            cv.setDash(((length-.75*(n-1))/n,.75),0) if n>1 else cv.setDash()
        else:
            cv.setDash(LINES.get(pen,()),0)
        if kind=="L":
            cv.line(*v)
        elif kind in ("C","D"):
            cv.circle(*v,stroke=int(kind=="C"),fill=int(kind=="D"))
        elif kind=="A":
            x,y,r,start,end=v
            cv.arc(x-r,y-r,x+r,y+r,start,(end-start)%360.)
        elif kind=="P":
            tri=cv.beginPath()
            tri.moveTo(*v[0][0])
            for point in v[0][1:]:
                tri.lineTo(*point)
            tri.close()
            cv.drawPath(tri,stroke=0,fill=1)
        else:
            raise ValueError(("page primitive",kind))
    for word in page.words:
        if variant=="wrong_value" and word["role"]=="overallWidth":
            word=dict(word,text="11.82")
        if variant=="missing_number" and word["role"]=="overallWidth":
            continue
        for c,f,x,y,w,h,box in glyphs(word):
            cv.saveState()
            cv.translate(x,y)
            if word["rotation"]:
                cv.rotate(word["rotation"])
            cv.scale(w/h,1.)
            cv.setFont(f,h)
            cv.setLineWidth(.263 if c=="." else .208 if f=="BeniISO" else .117)
            cv.setLineJoin(1)
            cv.drawString(0,0,c,mode=2)
            cv.restoreState()
    cv.restoreState()
    cv.showPage()


def pdf(pages,variant=""):
    dest=io.BytesIO()
    cv=canvas.Canvas(dest,pagesize=tuple(a*MM for a in PAPER),invariant=1,pageCompression=1)
    cv.setTitle("Beni 维护口 · 相对定位与孔位复核")
    cv.setAuthor("Beni CAD")
    for page in pages:
        print_sheet(cv,page,variant)
    cv.save()
    return dest.getvalue()


def dxf(dest,page):
    dwg=ezdxf.new("R2010",setup=True,units=4)
    map_layer={"contour":("01",7,50),"thin":("02",3,25),"hidden":("04",2,25),"axis":("05",1,25),
               "dim":("08",3,25),"pointer":("09",3,25),"hatch":("10",3,25),"section":("01",7,50)}
    s=page.s
    for name,seq in LINES.items():
        dwg.linetypes.add("BN_"+name.upper(),pattern=[sum(seq)/s,*[n*(-1 if i%2 else 1)/s for i,n in enumerate(seq)]])
    view_layers={}
    ms=dwg.modelspace()
    def layer(ink,id):
        idx,color,weight=map_layer[ink]
        tag=id if id in PICTURES else "A" if id in ("A","cutEdges") else "ALL"
        name="BN_"+tag+"_"+idx
        if not dwg.layers.has_entry(name):
            dwg.layers.add(name,color=color,linetype=("BN_"+ink.upper()) if ink in LINES else "Continuous",lineweight=weight)
        view_layers[name]=(ink,tag)
        return name

    def inverse(x,y):
        return (round((x-page.x)/s,7),round((y-page.y)/s,7))

    for ink,id,op in page.elements:
        if id in ("alignment","symbol") or ink in ("thin","frame") or ink=="dim" and id!="cut":
            continue
        if ink in ("pointer","section") and id!="cutEdges":
            continue
        k,*v=op
        if id=="cut" or (ink=="axis" and (v[0]>360 or v[1]<15)):
            continue
        meta={"layer":layer(ink,id)}
        if k=="L":
            ms.add_line(inverse(*v[:2]),inverse(*v[2:]),dxfattribs=meta)
        elif k=="C":
            ms.add_circle(inverse(*v[:2]),v[2]/s,dxfattribs=meta)
        elif k=="A":
            ms.add_arc(inverse(*v[:2]),v[2]/s,*v[3:],dxfattribs=meta)
        else:
            raise ValueError("unknown CAD mark")
    ds=dwg.dimstyles.new("BN_METRIC",dxfattribs={
        "dimscale":1.,"dimlfac":1.,"dimdec":4,"dimzin":8,"dimdsep":46,"dimtad":1,
        "dimtxt":3.5/s,"dimasz":2.5/s,"dimexe":2./s,"dimexo":0.,"dimgap":1.1/s,
        "dimtih":0,"dimtoh":0,"dimclrd":256,"dimclre":256,"dimclrt":256})
    fresh=layer("dim","dim")
    for n in page.dims:
        pt=inverse(*n["p"])
        qt=inverse(*n["q"])
        at=inverse(n["pos"],n["p"][1]) if n["vertical"] else inverse(n["p"][0],n["pos"])
        base=ms.add_linear_dim(base=at,p1=pt,p2=qt,angle=90 if n["vertical"] else 0,
                               dimstyle=ds.dxf.name,dxfattribs={"layer":fresh})
        base.render()
    for k,t in [("A","A-A"),("F","FRONT"),("L","LEFT"),("T","TOP"),("R","REAR B")]:
        if k not in page.views:
            continue
        x,y,_=page.views[k]
        lx=x+(page.d if k=="L" else page.w)*s/2.
        ms.add_text(t,dxfattribs={"layer":fresh,"height":3.5/s}).set_placement(
            inverse(lx,y-8.5),align=TextEntityAlignment.MIDDLE_CENTER)
    ms.add_text(NAMES[page.key][2]+"  A   FIRST ANGLE   mm   REVIEW ONLY   DO NOT FABRICATE",
                dxfattribs={"layer":fresh,"height":4./s}).set_placement(inverse(45,285))
    dwg.header["$LUNITS"]=2
    dwg.header["$MEASUREMENT"]=1
    if dwg.audit().has_errors:
        raise ValueError("drawing audit")
    dwg.saveas(dest)
    return sorted(view_layers)


def hole_file(pages):
    buf=io.StringIO(newline="")
    out=csv.writer(buf,lineterminator="\n")
    out.writerow(["图号","视图","孔位","X_mm","Y_mm","宽_mm","高_mm","深_mm","形状","状态"])
    for page in pages:
        for category,x,y,w,h,d,extra in page.holes:
            out.writerow([NAMES[page.key][2],"主视左下外廓",category,*map(number,(x,y,w,h,d)),extra,"评审"])
    return buf.getvalue().encode("utf-8-sig")


def build(geometry,folder,source=BASE):
    import shutil
    data=read(geometry)
    if data["release"] or data["projection"]!="first-angle":
        raise ValueError("review only")
    for base,records in [(source,data["inputs"]),(geometry.parent,data["exchange"]["files"])]:
        if any(hash_of(base/f)!=want for f,want in records.items()):
            raise ValueError("altered source")
    pages=[Sheet(k,data["sheets"][k]).compose() for k in SHEETS]
    folder.mkdir(parents=True,exist_ok=False)
    for name in data["exchange"]["files"]:
        shutil.copyfile(geometry.parent/name,folder/name)
    shutil.copyfile(geometry,folder/"geometry.json")
    (folder/"Beni-port-A3.pdf").write_bytes(pdf(pages))
    (folder/"features.csv").write_bytes(hole_file(pages))
    for page in pages:
        print(page.key,len(page.elements),len(page.dims),page.blame)
        dxf(folder/(page.key+".dxf"),page)
    return pages


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("geometry",type=Path)
    cli.add_argument("folder",type=Path)
    cli.add_argument("--source",type=Path,default=BASE)
    options=cli.parse_args()
    build(options.geometry,options.folder,options.source)
