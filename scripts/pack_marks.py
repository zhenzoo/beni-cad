from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import os

FOLDER=Path(__file__).resolve().parents[1]/"cad/mfg_parts"
MONO=Path(os.environ["WINDIR"])/"Fonts/consolab.ttf"


def mark(k,lines,w,h,color,ink,ratio=.85):
    image=Image.new("RGB",(w,h),color)
    draw=ImageDraw.Draw(image)
    for j,line in enumerate(lines):
        size=round(min(.53*h/len(lines),w*ratio/(len(line)*.56)))
        font=ImageFont.truetype(str(MONO),size)
        draw.text((w*.5,h*.5+(j+.5-.5*len(lines))*size*1.22),line,font=font,fill=ink,anchor="mm")
    image.save(FOLDER/f"gauge_{k}.png")


def make():
    ink=(157,155,150)
    for k,w,h,lines in [("U1",768,768,["TI", "BQ40Z50","R2"]),("U2",384,384,["TI","2961"]),("Q1",564,564,["17575","Q3"])]:
        mark(k,lines,w,h,(39,38,39),ink)
    mark("R1",["R001"],512,1024,(43,43,46),(224,219,210))
    mark("F1",["LF","1415"],512,704,(212,207,187),(55,54,49))
    sleeve=Image.new("RGB",(1172,1296),(27,93,177))
    d=ImageDraw.Draw(sleeve)
    ink=(20,39,71)
    for j in range(2):
        x=290+586*j
        d.text((x,604),"18650   /   Li-ion",font=ImageFont.truetype(str(MONO),29),fill=ink,anchor="mm")
        d.text((x,652),"3.6 V",font=ImageFont.truetype(str(MONO),28),fill=ink,anchor="mm")
    sleeve.save(FOLDER/"pack_sleeve.png")


if __name__=="__main__":
    make()
