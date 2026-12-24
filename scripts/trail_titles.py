import math
import cv2
import numpy as np
from pathlib import Path
from field_sound import CHALK, SILVER, DULL, heading, envelope, ease, View
from film_brand import Labels
from field_director import mask_plate
from trail_finish import FIRST, LAST, HIT, HOME, REST, N
from trail_contact import STEP, END, START
from running_edit import metric, speed, line_mark
from slate_finish import finish

AMBER = (246,167,97)


class Type(Labels):
    def result(self):
        img,data = super().result()
        if any(x<650 and y<131 for k,(x,y,u,v) in self.boxes):
            raise ValueError(("mark overlap",self.frame,self.boxes))
        return img,data


def altitude(h,row,record,a):
    v = View(**row["view"])
    axis = min(record["tread"],key=lambda e:e[2])
    x,y,z = axis[1:]
    left,top = v.project((x,y,z))
    u,foot = v.project((x,y,0.))
    px = 1508.
    mid = (top+foot)*.5-84.
    if foot>1060. or left>px-10. or top<42. or abs(z-250.)>.24:
        raise ArithmeticError(("scale",h.frame,top,foot,left,z))
    line_mark(h,[[(left+4.,top),(px+19.,top)],[(u-28.,foot),(px+19.,foot)],[(px,top+2.),(px,foot-3.)],
                 [(px-8.,top+18.),(px,top),(px+8.,top+18.)],[(px-8.,foot-18.),(px,foot),(px+8.,foot-18.)]],a)
    h.t("CLEARANCE",px+42,mid,"bold",32,a,SILVER)
    h.t("轮底离地",px+42,mid+43,"cn",42,a,CHALK)
    h.t(f"{z/10.:.1f} cm",px+42,mid+103,"bold",55,a,CHALK)


def standard(img,row,record):
    f = row["local"]
    pic = finish(img,.85)
    mask_plate(pic,763 if f<391 else round(763-111*ease(f,391,443)),.86+.044*ease(f,391,443))
    h = Type(f,pic)
    if f<64:
        a = 1.-ease(f,55,63)
        h.top("In *motion*","起身展开",a,80,141,92,69)
        from running_edit import DIMS
        metric(h,"STANDING HEIGHT","站立高度",f'{DIMS["standing_mm"][2]} mm',82,723,a)
    elif f<120:
        a = envelope(f,63,120,5,6)
        h.top("Wheel *drive*","双轮驱动",a,80,141,86,65)
        from running_edit import BEND
        metric(h,"DIFFERENTIAL TURN","差速转向",f'{BEND["speed_m_s"]:.1f} m/s · {BEND["goal_deg"]:.0f}°',82,716,ease(f,77,90)*a)
    elif f<157:
        a = envelope(f,119,157,4,4)
        h.top("Running *jump*","行进跳跃",a,80,141,86,65)
        metric(h,"WHEEL CLEARANCE","轮底离地",f'{row["peak"]/10.:.1f} cm',82,661,a)
        h.t(f'仿真峰值电流   {row["current"]:.1f} A',82,917,"cn",36,a,SILVER)
    elif f<247:
        from trail_drive import sample
        a = envelope(f,156,247,5,6)
        h.top("At the *apex*","极限起跳",a,80,141,86,65)
        if 176<=f<=227:
            altitude(h,row,record,envelope(f,175,228,6,5))
        metric(h,"PEAK CURRENT","仿真峰值电流",f'{row["current"]:.1f} A',82,661,a*ease(f,163,177))
        trial = sample(row["source"])
        ms = np.trapezoid((trial["I"]>15.).astype(float),trial["t"])*1000.
        h.t(f'高于 15 A  共 {ms:.0f} ms',82,917,"cn",36,a,SILVER)
    else:
        a = envelope(f,246,437,6,7)
        h.top("Full *sprint*" if f<365 else "Roll to *rest*","平地冲刺" if f<365 else "减速停车",
              a*(1.-ease(f,358,364) if f<365 else ease(f,364,370)),80,141,82,64)
        speed(h,row,f,a*ease(f,247,256))
    return h.result()[0]


def line(pic,points,color,w=2):
    xy = np.rint(16*np.asarray(points)).astype("i4")
    if len(xy)>1:
        cv2.polylines(pic,[xy],False,color,w,cv2.LINE_AA,4)
    if len(xy):
        cv2.circle(pic,tuple(xy[-1]),4*16,color,-1,cv2.LINE_AA,4)


def trace(pic,j,rows,metrics,a):
    if a<.001:
        return
    shot = rows[j]
    path = rows[metrics["first"]:min(j,metrics["last"])+1]
    v = View(**shot["view"])
    stamp = pic.copy()
    base = shot["xy"][0]
    tail = []
    orange = AMBER[::-1]
    for r in path:
        x,y,z = r["cog"]
        pixel = v.project((x+r["xy"][0]-base,y,z))
        if 625.<pixel[0]<1810.:
            tail.append(pixel)
    if tail:
        line(stamp,tail,(35,28,21),7)
        line(stamp,tail,orange,3)
        stem = tuple(np.rint(tail[-1]).astype(int))
        cv2.circle(stamp,stem,13,(26,21,17),5,cv2.LINE_AA)
        cv2.circle(stamp,stem,13,orange,3,cv2.LINE_AA)
        cv2.circle(stamp,stem,5,orange,-1,cv2.LINE_AA)
    start = rows[metrics["first"]]["xy"][0]
    finish_at = rows[metrics["last"]]["xy"][0]
    for key,y,mean,c in (("cog",524,metrics["z0"],orange),("wheel",792,metrics["axle0"],(208,216,220))):
        track = [(84.+464.*(r["xy"][0]-start)/(finish_at-start), y-(r[key][2]-mean)*5.42) for r in path]
        cv2.line(stamp,(83,y),(550,y),(105,94,85),1,cv2.LINE_AA)
        line(stamp,track,c,3)
    cv2.addWeighted(stamp,a,pic,1.-a,0.,pic)


def crossing(rows,distance):
    return next(i for i,r in enumerate(rows) if r["xy"][0]>=distance)


def expedition(img,j,rows,stats):
    pic = finish(img,.85)
    mask_plate(pic,652 if j<21 else 738,.904)
    m = stats["lawn"]
    line_a = envelope(j,m["first"]-1,m["last"]+11,10,10)
    trace(pic,j,rows,m,line_a)
    h = Type(j,pic)
    dirt = crossing(rows,1580.)
    if j<dirt:
        a = envelope(j,1,dirt,8,7)
        h.top("Off *road*","越野轮出发",a,80,147,85,65)
        u = crossing(rows,220.)
        h.block("GRASS","草地","Ø 100 mm",80,725,ease(j,u,u+8)*a)
    elif j<m["first"]:
        a = envelope(j,dirt-1,m["first"],8,7)
        h.top("Sand and *soil*","泥沙路面",a,80,147,79,64)
    elif j<m["last"]+11:
        h.top("Steady *ride*","重心平稳",line_a,80,147,85,65)
        h.t("整机重心",82,381,"cb",43,line_a,AMBER)
        h.t(f'{m["center_mm"]:.1f} mm',551,380,"bold",46,line_a,AMBER,True)
        h.t("轮轴",82,646,"cb",43,line_a,CHALK)
        h.t(f'{m["axle_mm"]:.1f} mm',551,645,"bold",46,line_a,CHALK,True)
        h.t("运动仿真 · 全段上下起伏",81,959,"cn",31,line_a,SILVER)
    elif j<FIRST-2:
        a = envelope(j,m["last"]+10,FIRST-2,6,5)
        h.top("Run *up*","加速起跳",a,80,146,83,65)
    elif j<HIT-8:
        a = envelope(j,FIRST-3,HIT-8,6,8)
        h.top("Up the *kerb*","跃上路沿",a,80,146,82,65)
        h.block("KERB HEIGHT","路沿高度",f'{stats["curb"]["height_mm"]:.0f} mm',81,694,ease(j,FIRST,FIRST+9)*a)
        h.t("动力学仿真",81,961,"cn",31,a,DULL)
    elif j<HIT+40:
        a = envelope(j,HIT-7,HIT+40,8,6)
        h.top("Contact","触墙倒地",a,80,146,85,65)
        h.t("动作演示",80,966,"cn",31,ease(j,HIT-7,HIT+2),DULL)
    elif j<HOME+4:
        a = envelope(j,HIT+39,HOME+4,6,6)
        h.top("Back *upright*","倒地自复位",a,80,146,82,65)
        h.t("动作演示",80,966,"cn",31,1.-ease(j,HOME-5,HOME+4),DULL)
    else:
        a = envelope(j,HOME+3,HOME+37,6,6)
        h.write(heading("Beni",84),79,161,a,key="Beni")
        h.t("MOTION    /    07",1825,92,"mono",30,a,DULL,True)
    return h.result()[0]
