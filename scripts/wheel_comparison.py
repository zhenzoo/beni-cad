from pathlib import Path
from drive_comparison import Board,WORK,ROOT,INK,GRAY
import cv2
import json
import sys
from PIL import Image,ImageOps

def make(job):
    path=WORK/job
    rel=json.loads((path/"release.json").read_text("utf8"))
    bead=json.loads((path/"bead_fit.json").read_text("utf8"))
    if any(v["overlap"] for v in rel["cases"].values()) or rel["cad_sha256"]!=bead["sha256"]:
        raise ValueError(job)
    movie=ROOT/"reference/official/Ep10-CN.mp4"
    vid=cv2.VideoCapture(str(movie))
    board=Board(1664,2416)
    w=707
    left=98
    right=856
    board.type(87,48,"Wheel release","r",89)
    board.type(654,59,"轮端快拆","cb",81)
    board.type(1558,94,"Beni    /    02 B","mono",29,GRAY,"r")
    board.rule(170)
    board.type(left,205,"Mondo   /   实机","cn",39)
    board.type(right,205,"Blender   /   深炭灰胶胎","cn",39)
    records=[]
    for row,(sec,real,title,label,desc) in enumerate([
        (77.4,(344,202,292),"Lock","锁紧","标准轮装好后，捏片在上端合拢。"),
        (88.,(365,201,215),"Seat","定位","拔出轮子，三颗螺钉和驱动盘留在轮轴。"),
        (85.9,(224,207,281),"Align","对准","捏合后露出红环。对准红点装回，再向两侧推开。")]):
        vid.set(cv2.CAP_PROP_POS_MSEC,sec*1000)
        ok,bgr=vid.read()
        assert ok
        frame=Image.fromarray(cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB))
        x,y,hh=real
        y0=279+row*659
        h=555
        sy=frame.width/720.
        ww=hh*w/h
        if row==1:
            hh=216.
            ww=hh*w/h
        area=[round(sy*v) for v in (x-ww/2,y-hh/2,x+ww/2,y+hh/2)]
        im=frame.crop(area)
        board.im.paste(im.resize((w,h),Image.Resampling.LANCZOS),(left,y0))
        key=("latched","plate","release")[row]
        file=("v_" if key=="latched" else "q_")+key+".png"
        board.panel(right,y0,w,h,path/file)
        caption_y=y0+h+18
        x=board.type(left,caption_y,title,"r",42)
        x=board.type(x+21,caption_y+2,label,"cb",38)
        board.type(x+42,caption_y+7,desc,"cn",32,GRAY)
        board.type(1559,caption_y+12,f"01:{sec-60:04.1f}","mono",25,GRAY,"r")
        records.append(dict(t=sec,crop=area,shot=key))
    vid.release()
    board.rule(2261)
    board.type(98,2302,"Mondo EP10    /    轮端外形与动作按实拍还原。背钩和内部尺寸为工程推定。","cn",31,GRAY)
    out=ROOT/"deliveries/modules/02-wheel.jpg"
    board.im.save(out,quality=96,subsampling=0)
    board.im.resize((768,1115),Image.Resampling.LANCZOS).save(path/"comparison.jpg",quality=93)
    (path/"contact_views.json").write_text(json.dumps(records,indent=1),encoding="utf8")
    print(out)


if __name__=="__main__":
    make(sys.argv[1])
