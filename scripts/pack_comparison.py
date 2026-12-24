import sys,json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw
from leg_cut import CHALK,SILVER,STEEL,line,framed,AA,ROOT,WORK
from pack_profile import COVER,HEIGHT,LED_PITCH


def extract(image,center,span,size):
    w,h=size
    u,v=center
    src_w=span*w/h
    return image.resize(size,Image.Resampling.LANCZOS,box=(u-src_w*.5,v-span*.5,u+src_w*.5,v+span*.5))


def strip(stem,folder,label):
    source=Image.open(WORK/stem/folder/(label+".png")).convert("RGB")
    return source


def photo():
    ref=ROOT/"reference/official/Ep2-CN.mp4"
    cap=cv2.VideoCapture(str(ref))
    cap.set(cv2.CAP_PROP_POS_MSEC,25720)
    ok,bgr=cap.read()
    assert ok
    cap.release()
    return Image.fromarray(bgr[:,:,::-1])


def create(job):
    p=WORK/job
    original=json.loads((WORK/"pack_orig"/"assembly.json").read_text("utf8"))
    latch=next(x for x in original["parts"] if x["id"]=="Battery_QuickRelease_Latch")
    lock=json.loads((p/"fit_outer.json").read_text())
    shape=json.loads((p/"shell_curvature.json").read_text("utf8"))
    assert not lock["hits"] and shape["source"]==lock["source"]
    dark=(17,23,29)
    frame=Image.new("RGB",(2304,2062),dark)
    d=ImageDraw.Draw(frame)
    def put(x,y,source,align=0):
        w,h=source.size
        bits=source.resize((w//AA,h//AA),Image.Resampling.LANCZOS)
        frame.paste(bits,(int(x-align*bits.width),y),bits)
    put(70,62,framed("Battery *pack*"))
    put(510,76,line("电池模组","cb",65,CHALK))
    put(2236,85,line("BENI   /   I0982A","bold",42,STEEL,.6),1)
    w,h=716,704
    left=[63,794,1525]
    top=198
    im=photo()
    tx,ty=625,164
    scale=672/599
    real=extract(im,(tx+304*scale,ty+405*scale),576*scale,(w,h))
    old=strip("pack_orig","stills","rear")
    new=strip(job,"stills","rear")
    panels=[real]+[extract(src,(src.width*.5,src.height*.5),src.height*75./84.5*576/542,(w,h)) for src in (old,new)]
    for i,(a,b) in enumerate(zip(left,panels)):frame.paste(b,(a,top))
    for x,txt,s in zip(left,["实拍  /  Mondo","原模型","修订模型"],
         ["EP2   00:25.72",f"含侧扣宽度   {latch['dims_mm'][1]:.1f} mm",f"含侧扣宽度   {lock['dimensions_mm'][1]:.1f} mm"]):
        put(x+7,940,line(txt,"cb",46,CHALK))
        put(x+7,1007,line(s,"cn",39,STEEL))
    base=1098
    w2,h2=716,696
    real=Image.open(ROOT/"reference/user_images_20261212/user_img_02.jpg").convert("RGB")
    socket=strip(job,"stills","socket")
    sleek=strip(job,"stills","sleek")
    second=[extract(sleek,(sleek.width*.5,sleek.height*.495),sleek.height*.973,(w2,h2)),
            extract(real,(1148,1506),1152,(w2,h2)),
            extract(socket,(socket.width*.5,socket.height*.483),socket.height*.953,(w2,h2))]
    for x,b in zip(left,second):frame.paste(b,(x,base))
    for x,label,s in zip(left,["圆肩与内凹按键","铭牌侧  /  商品图","插座与双侧扣"],
            [f"灯窗中心距   {LED_PITCH:.1f} mm","Beni   /   侧向解锁","9 组触点   /   铭牌重排"]):
        put(x+7,1829,line(label,"cb",45,CHALK))
        put(x+7,1897,line(s,"cn",38,SILVER))
    d.line([(67,1972),(2236,1972)],fill=(61,70,78),width=2)
    put(68,1996,line("正视图按整高 75 mm 对齐","cn",32,SILVER))
    put(2236,1996,line("侧扣内部与触片结构为工程推演","cn",32,SILVER),1)
    out=ROOT/"deliveries/modules/03-battery.jpg"
    frame.save(out,quality=96,subsampling=0)
    frame.resize((1152,1031),Image.Resampling.LANCZOS).save(ROOT/"deliveries/video1_preview/batt_card.jpg",quality=94)


if __name__=="__main__":
    create(sys.argv[1])
