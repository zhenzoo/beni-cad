from functools import lru_cache
from math import dist
from pathlib import Path
import cv2
import numpy as np
import head_relay as p
from camera_relay import ease
from field_sound import CHALK, DULL, SILVER, Hearing, envelope, blend, still
from field_director import mask_plate
from film_brand import Labels


class Caps(Labels):
    def write(self, art, x, y, a=1., right=False, key=""):
        if key=="Beni":
            y = 159.
        super().write(art,x,y,a,right,key)
        if self.boxes:
            _, (x,y,r,b) = self.boxes[-1]
            if x < 652 and y < 132:
                raise ValueError(("brand clearance",self.frame,key,x,y,r,b))


@lru_cache(24)
def plate(f):
    return still(p.STORY/"source"/f"{f:04}.png")


def tone(pic, alpha, width=759, strength=.94):
    if alpha > .005:
        mask_plate(pic,width,round(alpha*strength,2))


def runner(pic,j):
    a = envelope(j,-1,35,7,8)
    tone(pic,a,776,.92)
    blend(pic,plate(156+min(j,28)),78,447,496,279,alpha=a)
    h = Caps(j,pic)
    h.top("In *sight*","跑者入画",a,79,157,81,62)
    return h.result()[0]


@lru_cache(None)
def lines():
    rays = np.load(p.WORK/"lens05"/"rays.npz")
    parts = []
    for idx,t in enumerate((0.,.181818,.363636)):
        for v in (0.,.579,-.579):
            score = (rays["t"]-t)**2+(rays["p"]-v)**2+rays["q"]**2
            i = int(np.argmin(score))
            if not rays["admit"][i] or score[i]>.00001:
                raise ArithmeticError(("chief ray",i))
            for flip in ([1.] if not idx else [1.,-1.]):
                path = rays["path"][i,::-1]
                if abs(path[-1,0]-40.462)>.0001:
                    raise ArithmeticError("sensor plane")
                xy = np.asarray([p.PLATE.project((x,-.024,68.75+z*flip)) for x,z in path[:,:2]])
                span = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
                parts.append((idx,xy,span/span[-1]))
    return parts


def light_path(pic,j):
    a = envelope(j,-1,68,6,7)
    light = np.zeros((1080,1920),np.uint8)
    for order,uv,span in lines():
        start = order*3
        drawn = np.minimum(ease(j,start,start+32),span)
        points = np.column_stack([np.interp(drawn,span,uv[:,axis]) for axis in (0,1)])
        cv2.polylines(light,[np.rint(points*16).astype(np.int32)],False,238,2,cv2.LINE_AA,4)
    shaft = cv2.GaussianBlur(light,(7,7),.75)
    shaft = cv2.addWeighted(shaft,1.,cv2.GaussianBlur(shaft,(27,27),4.),.66,0.)
    cv2.addWeighted(pic,1.,cv2.cvtColor(shaft,cv2.COLOR_GRAY2BGR),.52*a,0.,pic)
    h = Caps(j,pic)
    h.top("Light *path*","主摄光路",a,78,153)
    h.block("FOCUS","焦平面","588 nm",79,647,ease(j,9,18)*a,p.PLATE.project((40.462,-.024,68.75)))
    h.t("几何光学推演",79,972,"cn",32,a)
    return h.result()[0]


def window():
    left,top = p.SENSOR.project((40.462,-4.92206,68.75+3.71548*.75))
    right,bot = p.SENSOR.project((40.462,4.92206,68.75-3.71548*.75))
    return tuple(map(round,(left,top,right,bot)))


def sensing(pic,j):
    a = envelope(j,-1,62,8,8)
    q = 331+int(np.clip(j-9,0,39))
    x,y,u,v = window()
    detail = plate(q)
    tile = cv2.resize(detail,(u-x,v-y),interpolation=cv2.INTER_AREA)
    tile = cv2.convertScaleAbs(tile,alpha=.885,beta=7.)
    tone(pic,a,750,.967)
    blend(pic,tile,x,y,u-x,v-y,alpha=a)
    blend(pic,detail[::-1,::-1],79,377,480,270,alpha=a)
    h = Caps(j,pic)
    h.top("Real *image*","感光面倒像",a,78,153,81,63)
    h.t("正向取景",79,671,"cb",37,a,CHALK)
    h.block("CMOS","图像传感器","1/1.3″   ·   4K60",78,797,ease(j,4,12)*a,(x+14,v-20))
    h.t("感光与读出模拟",78,976,"cn",30,a,DULL)
    return h.result()[0]


def silicon(pic,j,key):
    isp = key=="a350"
    a = envelope(j,-1,40,6,7)
    tone(pic,a,961,.984)
    h = Caps(j,pic)
    h.top("Image *processor*" if isp else "Subject *tracking*","影像处理" if isp else "目标跟踪",a,78,144,79,63)
    tip = p.ISP.project((-13.62,-3.39,67.1)) if isp else p.CPU.project((-4.27,-4.81,82.75))
    h.block("A350   /   ISP" if isp else "HORIZON X5","影像处理器" if isp else "地平线主控",
            "RAW10   ·   4 LANES" if isp else "10 TOPS",78,658,ease(j,3,9)*a,tip)
    h.t("器件布局与链路推演",78,972,"cn",32,a)
    return h.result()[0]


class ThreeMics(Hearing):
    def __init__(self):
        super().__init__()
        self.tips = []
        for unit in p.OUTER:
            x,y = p.ARRAY.project(unit["outer_mm"])
            u,v = self.mark[unit["board"]]
            if dist((x,y),(510+u*1384,60+v*779))>.5:
                raise ArithmeticError("array orientation")
            self.tips.append((round(x),round(y)))
        if self.capsule.shape!=(288000,3) or self.master.shape!=(288000,2):
            raise ArithmeticError("spatial samples")

    def show(self,pic,j):
        f = self.cue[j]["f"]
        begins = min(self.source)
        a = envelope(j,-1,144,7,8)
        first = a*(1.-ease(f,begins-14,begins-8))
        second = a*ease(f,begins-8,begins)*(1.-ease(f,max(self.source),max(self.source)+9))
        if second>.001:
            src = plate(max(begins,min(f,max(self.source))))
            blend(pic,src,78,171,450,800,alpha=second)
        track = pic if a>.996 else pic.copy()
        for n,(x,y) in enumerate(self.tips):
            self.pulse(track,j,n,x,y)
        self.wave(track,j,958,825,970)
        if track is not pic:
            cv2.addWeighted(pic,1.-a,track,a,0.,pic)
        h = Caps(j,pic)
        h.top("Spatial *audio*","三麦空间收音",first,77,144,84,65)
        h.block("REAR PORT","后方拾音孔","PDM 1",78,410,first*ease(j,6,14),self.tips[2])
        separation = dist(p.OUTER[0]["outer_mm"],p.OUTER[1]["outer_mm"])
        h.block("FRONT PAIR","前排拾音孔",f"{separation:.1f} mm",78,653,first*ease(j,16,23),self.tips[1],self.tips[0])
        h.t("拾音孔位置为工程推演",78,975,"cn",30,first,DULL)
        h.t("48 kHz",717,929,"bold",35,a,CHALK)
        h.t("16 bit  /  AAC",719,984,"mono",27,a,SILVER)
        h.t("Footfalls",581,169,"i",47,second,CHALK)
        h.t("脚步声模拟",582,226,"cb",36,second,CHALK)
        return h.result()[0]


def port(pic,v,j):
    a = envelope(j,-1,39,8,8)
    tone(pic,a,940,.985)
    h = Caps(j,pic)
    h.top("Sound *port*","前排拾音孔",a,78,150,82,65)
    h.block("MIC  01","外壳开孔","PDM",78,669,a,v.project(p.PORT))
    return h.result()[0]


def guide(pic,v,j,motion=False):
    a = (1.-ease(j,2,16)) if motion else ease(j,-1,6)
    tone(pic,a,950,.94)
    x,y = v.project(p.PORT)
    r,b = v.project(p.MEMBRANE)
    fraction = 1. if motion else ease(j,0,25)
    line = pic.copy()
    cv2.line(line,(round(x),round(y)),(round(x+(r-x)*fraction),round(y+(b-y)*fraction)),(171,221,249),3,cv2.LINE_AA)
    for w,z in ((x,y),(x+(r-x)*fraction,y+(b-y)*fraction)):
        cv2.circle(line,(round(w),round(z)),7,(42,41,36),3,cv2.LINE_AA)
        cv2.circle(line,(round(w),round(z)),4,(194,223,250),-1,cv2.LINE_AA)
    cv2.addWeighted(pic,1.-a,line,a,0.,pic)
    h = Caps(j,pic)
    h.top("Acoustic *path*","导声通道",a,78,149,80,62)
    h.block("PORT  /  MEMS","声孔至振膜",f"{dist(p.PORT,p.MEMBRANE):.2f} mm",78,670,a)
    h.t("声学结构推演",78,970,"cn",30,a)
    return h.result()[0]


def diaphragm(pic,j,v=p.SENSE):
    a = envelope(j,-1,53,6,13)
    tone(pic,a,971,.964)
    h = Caps(j,pic)
    h.top("Diaphragm","感压振膜",a,78,149,82,65)
    h.block("MEMS","数字麦克风","T5838",78,660,ease(j,2,7)*a,v.project(p.MEMBRANE))
    h.t("声学结构推演",78,970,"cn",30,a)
    return h.result()[0]
