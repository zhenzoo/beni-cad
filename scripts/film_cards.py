from functools import lru_cache
from pathlib import Path
import cv2
import numpy as np
import feature_letters as letters
import feature_titles as titles
from film_edition import SHOTS,NAME,DATA,MAP,get,sha
from field_sound import blend,CHALK
from film_brand import Labels,brand
from film_paths import SIZE
from shot_design import ease,envelope
from shot_type import line
from assembly_edit import flag
from slate_finish import finish

PRODUCT = "多地形跟拍轮式机器人"
FEED = (79,339,444,250)
SHADES = {
    "widen": ((663,.888),(498,.58)),
    "orbit": ((498,.58),(432,.694)),
    "approach": ((432,.694),(717,.955)),
    "torso": ((717,.955),(717,.955)),
    "field": ((717,.955),(498,.58)),
    "listen": ((498,.58),(717,.955)),
    "board": ((0,0.),(652,.904)),
    "bench": ((663,.888),(638,0.)),
}


class Caps(Labels):
    def write(self,art,x,y,a=1.,right=False,key=""):
        if self.frame >= 0 and letters.chapter(self.frame)[2:] == ("*Beni*",key):
            key = PRODUCT
            art = line(PRODUCT,"cb",45,CHALK,-.1)
        if key in ("Beni",PRODUCT):
            y += 56.
        super().write(art,x,y,a,right,key)
        if self.boxes:
            tag,(x,y,r,b) = self.boxes[-1]
            if x<652 and y<132:
                raise ValueError(("company clearance",self.frame,tag,x,y,r,b))


@lru_cache(1)
def plates():
    content = get(DATA/"plate/plates.json")
    return {r["frame"]:r for r in content["plates"]}


@lru_cache(40)
def live(j):
    key = SHOTS["silicon"].start+j-SHOTS["follow"].start
    rec = plates()[key]
    path = DATA/"plate"/rec["file"]
    if sha(path)!=rec["sha"] or not rec["sensor"] or rec["sensor"]["psnr_db"]<rec["sensor"]["upright_wrong_db"]+6:
        raise ValueError(("readout",j))
    raw = cv2.imread(str(path))
    return cv2.resize(raw[::-1,::-1],FEED[2:],interpolation=cv2.INTER_AREA),rec["file"]


def plate(img,j,r):
    a = envelope(j,12,40,6,5)
    if a<=.003:
        return img,{}
    feed,name = live(j)
    if name!=r["plate"]:
        raise ValueError((j,name,r["plate"]))
    blend(img,feed,*FEED,alpha=a)
    h = Caps(SHOTS["silicon"].start+j,img)
    h.t("正向取景",79,603,"cb",37,a,CHALK)
    out,notes = h.result()
    return out,dict(**notes,preview=name,opacity=a)


def take(raw,name,j,r):
    if SHOTS[name].unit=="road":
        pic,notes = letters.roadcard(raw,name,j)
    else:
        pic,notes = titles.framecard(raw,name,j,r)
    if name=="silicon":
        pic,added = plate(pic,j,r)
        if added:
            x,y,w,h = FEED
            for key,(left,top,right,bot) in notes["boxes"]:
                if left<x+w and right>x and top<y+h+54 and bot>y:
                    raise ValueError(("preview title",j,key,top,bot))
            notes["boxes"] += added["boxes"]
            notes["preview"] = added["preview"]
            notes["opacity"] = added["opacity"]
    return brand(pic,NAME),notes


def bridge(raw,name,j):
    pic = finish(raw,.84)
    if name=="exit":
        flag(pic,717,.955*ease(j,-1,6))
        return brand(pic,NAME),dict(boxes=[],points=[])
    (w,a),(r,b) = SHADES[name]
    t = ease(j,0,SIZE[name]-1)
    if w==0:
        w = r
    if name=="bench":
        t = ease(j,0,23)
    flag(pic,round((1.-t)*w+t*r),(1.-t)*a+t*b)
    h = Caps(-1,pic)
    if name=="approach":
        h.top("In *sight*","锁定跑者",1.,78,101,86,68)
    if name=="listen":
        h.top("Footsteps","脚步由远及近",1.,80,100,85,65)
    pic,notes = h.result()
    return brand(pic,NAME),notes


titles.Text = letters.Text = Caps
