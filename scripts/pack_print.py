from pathlib import Path
import sys
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"blender"))
from shot_type import FACE


def draw():
    width,height=1904,1238
    p=Image.new("RGB",(width,height),(228,228,222))
    ink=(58,57,56)
    gray=(81,82,81)
    g=ImageDraw.Draw(p)
    def line(x,y,s,font,size,c=ink,anchor="la"):
        f=ImageFont.truetype(str(FACE[font]),size)
        g.text((x,y),s,fill=c,font=f,anchor=anchor)
    g.rounded_rectangle((11,11,width-11,height-11),radius=56,outline=(185,185,181),width=4)
    line(76,62,"可充电锂离子电池组   Rechargeable Li-ion Battery","cb",47)
    line(76,149,"型号  Model   I0982A","cb",43)
    line(76,224,"标称电压  Nominal voltage       14.4 V","cn",41)
    line(76,288,"充电限制电压  Charging voltage    16.8 V","cn",41)
    line(76,352,"额定容量  Rated capacity     2 210 mAh","cn",41)
    line(76,416,"额定能量  Rated energy       31.83 Wh","cn",41)
    for y in (523,901):
        g.line((72,y,1352,y),fill=gray,width=3)
    line(76,553,"警告   WARNING","cb",42)
    line(76,626,"请使用指定充电设备。请勿拆解、挤压、短路或投入火中。","cn",42)
    line(76,708,"Use a compatible charger. Keep away from heat and water.","cn",40)
    line(76,780,"Do not open, crush, short circuit or dispose of in fire.","cn",40)
    line(76,953,"Beni","cb",106)
    line(80,1094,"MONDO  ROBOTICS","bold",45)
    line(677,955,"4S     14.4 V","bold",53)
    line(676,1047,"31.83 Wh","bold",63)
    line(1598,81,"Li-ion","cb",101,anchor="ma")
    g.rounded_rectangle((1440,287,1734,705),radius=31,outline=ink,width=19)
    g.rounded_rectangle((1520,247,1654,287),radius=8,fill=ink)
    for n in range(4):
        g.rounded_rectangle((1478,317+n*92,1696,393+n*92),radius=9,fill=gray)
    line(1587,786,"5–35 °C","cb",62,anchor="ma")
    line(1587,893,"CHARGE","bold",54,anchor="ma")
    line(1587,1065,"I0982A","bold",78,anchor="ma")
    p=p.transpose(Image.Transpose.ROTATE_270)
    file=ROOT/"cad/mfg_parts/I0982A.png"
    p.save(file)


if __name__=="__main__":
    draw()
