from board_router import *
from PIL import Image,ImageDraw,ImageFont
import numpy as np
import cv2
import argparse
import os


def print_board(b,target,face=0,detail=52):
    scale=detail
    w,h=round(scale*b["width"]),round(scale*b["height"])
    mask=np.zeros((h,w),"uint8")
    def at(x,y):return round(.5*w+x*scale),round(.5*h-y*scale)
    def polygon(poly,level):
        q=np.asarray([at(*c) for c in poly],np.int32)
        cv2.fillPoly(mask,[q],level,cv2.LINE_AA)
    pieces=[p for p in b["copper"] if p["layer"]==face]
    for p in sorted(pieces,key=lambda q:-Polygon(q["boundary"]).area):
        polygon(p["boundary"],255)
        for hole in p["cutouts"]:polygon(hole,0)
    base=np.full((h,w,3),[10,59,42],"u1")
    base[mask>96]=[17,101,67]
    for q in b["vias"]:
        x,y=q["x"],q["y"]
        cv2.circle(base,at(x,y),round(.168*scale),(39,117,72),-1,cv2.LINE_AA)
        cv2.circle(base,at(x,y),round(.086*scale),(13,37,24),-1,cv2.LINE_AA)
    art=Image.fromarray(base)
    canvas=ImageDraw.Draw(art)
    ink=(226,232,206)
    reserved=[]
    for p in b["pads"]:reserved.append(pad(p).buffer(.064))
    for p in b["parts"]:
        x,y,a,c=[p[k] for k in ("u","v","du","dv")]
        reserved.append(box(x-a/2-.128,y-c/2-.128,x+a/2+.128,y+c/2+.128))
    borderzone=border(b,.5)
    def write(s,x,y,height):
        path=Path(os.environ["WINDIR"])/"Fonts/consolab.ttf"
        font=ImageFont.truetype(str(path),round(height*scale*1.46))
        bbox=canvas.textbbox((0,0),s,font=font)
        a=(bbox[2]-bbox[0])/(2*scale)
        c=(bbox[3]-bbox[1])/(2*scale)
        r=box(x-a-.035,y-c-.035,x+a+.035,y+c+.035)
        if not borderzone.contains(r) or any(q.intersects(r) for q in reserved):return False
        reserved.append(r.buffer(.066))
        canvas.text(at(x-a-bbox[0]/scale,y+c+bbox[1]/scale),s,fill=ink,font=font)
        return True
    if "pin_order" in b:
        for text,x,y,height in [("4S   /   BMS",0,-23.3,.92),("R2   14V4",0,15.,.65),("B-", -9.65,-24.81,.68),("B+",9.65,-24.81,.68),("1",9.95,27.5,.72),("9",-9.95,27.5,.72),("B2",0,-24.69,.53),("LED",0,19.88,.62)]:
            write(text,x,y,height)
    count=0
    for p in sorted(b["parts"],key=lambda r:-r["du"]*r["dv"]):
        name=p["ref"]
        x,y,a,c=[p[k] for k in ("u","v","du","dv")]
        if name[0] in "UQ":
            for s,t in itertools.product([-1,1],repeat=2):
                point=x+s*(a/2+.3),y+t*(c/2+.3)
                canvas.line([at(point[0]-s*.32,point[1]),at(*point),at(point[0],point[1]-t*.32)],fill=ink,width=round(.12*scale))
        for u,v in [(0,1),(0,-1),(1,0),(-1,0)]:
            if write(name,x+u*(a/2+.44+len(name)*.215),y+v*(c/2+.621),.525 if name[0] in "UQ" else .427):
                count+=1
                break
    art.save(target)
    return count


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("board")
    a=p.parse_args()
    b=json.loads((OUTPUT/(a.board+".json")).read_text("utf8"))
    print(print_board(b,OUTPUT/(a.board+".png")))
