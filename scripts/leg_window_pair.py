import sys
import json
from pathlib import Path
from drive_comparison import Board,ROOT,WORK,read_json
from PIL import Image,ImageOps

def compare(job,dest):
    base=WORK/job
    frame=Board(1760,2120)
    frame.draw.rectangle((0,0,1760,2120),fill=(246,246,243))
    frame.type(62,44,"BENI     /     02","bold",30,(53,57,62))
    frame.type(1696,41,"轮腿工程实机窗口","cb",38,(29,31,35),"r")
    frame.type(62,126,"FreeCAD","r",72)
    frame.type(1696,136,"双侧装配  ·  髋传动与膝关节","cn",41,(33,36,41),"r")
    frame.type(62,1127,"Blender","r",72)
    frame.type(1696,1136,"左腿外观  ·  EEVEE 渲染视图","cn",41,(33,36,41),"r")
    for y,source,focus in [(215,"native_cad_d",(1333,674)),(1210,"native_blender_b",(838,566))]:
        path=base/(source+".png")
        with Image.open(path) as im:
            view=im.convert("RGB")
        if view.width<1680 or view.height<890:
            raise ValueError(source)
        if source=="native_cad_d":
            area=(618,72,1904,1000)
        else:
            area=(78,72,1533,1000)
        crop=view.crop(area)
        if sum(hi-lo for lo,hi in crop.getextrema())<245:
            raise ValueError("Empty native area")
        frame.im.paste(ImageOps.fit(view,(1632,858),method=Image.Resampling.LANCZOS,centering=(.5,.34)),(64,y))
    frame.im.save(dest,quality=96,subsampling=0)
    print(dest,frame.im.size)

if __name__=="__main__":
    compare(sys.argv[1],Path(sys.argv[2]))
