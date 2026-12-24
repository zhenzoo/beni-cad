from pathlib import Path
import json,math,sys
import numpy as np
import cv2
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"cad"))
from assembly_sources import AS_BUILT,installed,sha,get,dump
from card_art import FONT
SRC=ROOT/"cad/mfg_parts"
OUTPUT=SRC/"interfaces/art"
PITCH=60
DRIVERS={"U1":("TI","DRV8323RS"),"U2":("STM32","G431KBU"),"U3":("1450",),"Q1":("17575",),"L1":("470",)}
DEVICES={"Inertial_Mezzanine_IMU":("BMI270",),"PCB_Yaw_U1_Case":("G2353",),"PCB_Yaw_U2_Case":("DRV8313",),"PCB_Yaw_U3_Case":("1450",),"PCB_Yaw_U4_Case":("365R6",)}
SINGLE={"Charge":"USB_Mask","EyeCamL":"Stereo_Mask_Left","EyeCamR":"Stereo_Mask_Right","Pair":"Stereo_Bridge_Mask"}

def plate(code,surface,board,side,reverse,hue,tag,width,height,aspect):
    realw=round(width*PITCH)
    realh=round(height*PITCH)
    def at(x,y):return round((x/width*reverse+.5)*realw),round((.5-y/height)*realh)
    def ring(x,y,d):return at(x,y),max(1,round(d*.5*PITCH))
    def fill(p):
        return [np.array([at(*q) for q in pts],np.int32) for pts in [p["boundary"]]+p["cutouts"]]
    cu=np.zeros((realh,realw),np.uint8)
    for row in board["copper"]:
        if row["layer"]!=side:continue
        cv2.fillPoly(cu,fill(row),255,cv2.LINE_AA)
    if not cu.any():raise ValueError((code,side))
    free=np.ones_like(cu)
    if aspect=="round":
        free[:]=0
        cv2.circle(free,*ring(0,0,width-.66),1,-1)
        if board.get("hole"):cv2.circle(free,*ring(0,0,board["hole"]*2.+.44),0,-1)
    dark,land,edge,cap,core=((47,73,15),(63,107,22),(86,131,38),(101,137,51),(40,64,18)) if hue=="green" else ((28,29,27),(45,45,41),(52,53,47),(60,62,57),(12,13,13))
    image=np.full((realh,realw,3),dark,np.uint8)
    image[cu>127]=land
    image[cv2.morphologyEx(cu,cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>88]=edge
    for u,v,r in board.get("holes",[]):
        cv2.circle(free,*ring(u,v,r*2.+.71),0,-1)
    for via in board["vias"]:
        if "lo" in via and side not in (via["lo"],via["hi"]):continue
        u,v=via["x"],via["y"]
        cv2.circle(image,*ring(u,v,via["d"]),cap,-1,cv2.LINE_AA)
        cv2.circle(image,*ring(u,v,via["drill"]*.9),core,-1,cv2.LINE_AA)
        cv2.circle(free,*ring(u,v,via["d"]+.12),0,-1)
    def reserve(u,v,w,h):
        cv2.rectangle(free,at(u-w*.5-.112,v-h*.5-.112),at(u+w*.5+.112,v+h*.5+.112),0,-1)
    for q in board["pads"]:
        if q.get("layer",0)==side:reserve(q["x"],q["y"],q["w"],q["h"])
    marks=[q for q in board.get("parts",[]) if q.get("layer",0)==side and not (q["ref"]=="R7" and code.startswith(("Hip","Knee")))]
    for q in marks:reserve(q["u"],q["v"],q["du"],q["dv"])
    ink=(197,210,199)
    writes=[]
    def stamp(s,x,y,h=.436):
        size=h*PITCH/21.
        font=cv2.FONT_HERSHEY_DUPLEX
        stroke=max(1,round(.071*PITCH*min(1.,h/.54)))
        (a,b),d=cv2.getTextSize(s,font,size,stroke)
        px,py=at(x,y)
        u=px-a//2
        v=py+b//2
        if u<.13*PITCH or u+a>realw-.13*PITCH or v>realh-.13*PITCH or v-b<.13*PITCH:return False
        block=free[v-b-6:v+7,u-6:u+a+7]
        if not block.all():return False
        cv2.putText(image,s,(u,v),font,size,ink,stroke,cv2.LINE_AA)
        block[:]=0
        writes.append(s)
        return True
    if tag and marks:
        for y in np.arange(-height*.395,height*.40,.55):
            if any(stamp(tag,u,y,.6) for u in [0,-2.3,2.3,-4.6,4.6,-6.9,6.9]):break
    for p in sorted(marks,key=lambda q:-q["du"]*q["dv"]):
        u,v,w,h=(p[t] for t in ["u","v","du","dv"])
        if min(w,h)>1.1:
            for i in (-1.,1.):
                for j in (-1.,1.):
                    x=u+i*(w*.5+.22)
                    y=v+j*(h*.5+.22)
                    r=np.asarray([at(x-i*.35,y),at(x,y),at(x,y-j*.35)],np.int32)
                    x0,y0=r.min(0)
                    x1,y1=r.max(0)
                    if x0<6 or y0<6 or x1>realw-6 or y1>realh-6:continue
                    block=free[y0-5:y1+5,x0-5:x1+5]
                    if not block.all():continue
                    cv2.polylines(image,[r],False,ink,5,cv2.LINE_AA)
                    block[:]=0
        for j in (.48,.64,.79):
            if any(stamp(p["ref"],x,y) for x,y in [(u,v+h*.5+j),(u,v-h*.5-j),(u+w*.5+j+.655,v),(u-w*.5-j-.655,v)]):break
    name=code+"_"+surface+".png"
    path=OUTPUT/name
    if reverse<0:image=np.ascontiguousarray(image[:,::-1])
    if not cv2.imwrite(str(path),image,[cv2.IMWRITE_PNG_COMPRESSION,6]):raise IOError(name)
    return dict(image=name,layer=side+1,sha=sha(path),visible=writes,copper_pixels=int((cu>127).sum()),size=[realw,realh])

def engrave(name,lines,w,h):
    scale=(765 if w>3.1 else 448)/max(w,h)
    W,H=round(scale*w),round(scale*h)
    noise=np.random.default_rng(sum(map(ord,name))).normal(35.,4.,(H,W))
    v=np.clip(noise,23,53).astype("uint8")
    im=Image.fromarray(np.stack([v,v+1,v+1],axis=2))
    pen=ImageDraw.Draw(im)
    r=min(W,H)
    x,y,s=.103*r,.114*r,.031*r
    pen.ellipse((x-s,y-s,x+s,y+s),(23,24,25),outline=(75,79,79),width=2)
    for i,line in enumerate(lines):
        sz=round(r*(.269 if i==0 and len(lines)>1 else .166))
        font=ImageFont.truetype(str(FONT/("segoeuisl.ttf" if i==0 and len(lines)>1 else "segoeuib.ttf")),sz)
        if font.getlength(line)>.74*W:font=font.font_variant(size=round(sz*.74*W/font.getlength(line)))
        pen.text((.5*W,(.505+(i-(len(lines)-1)*.5)*.235)*H),line,font=font,fill=(154,155,147),anchor="mm")
    path=OUTPUT/(name+".png")
    im.save(path,compress_level=6)
    return dict(image=path.name,sha=sha(path),legend=lines)

def make():
    OUTPUT.mkdir(exist_ok=True)
    raw,docs,_=installed()
    boards={k:r for d in docs.values() for k,r in d["pcbs"]["boards"].items()}
    materials={k:r for k,(_,r) in raw.items()}
    plates={}
    cases={}
    for hand,sign in [("Left",1),("Right",-1)]:
        for code in ("Hip","Knee","Wheel","Star"):
            star=code=="Star"
            base="Wheel_Star" if star else code+"_ESC"
            ref=base+("_Laminate_" if star else "_Substrate_")+hand
            k=base+("_Coat_" if star else "_Mask_")+hand
            b=boards[ref]
            file="phase_star" if star else ("foc_knee_" if code=="Knee" else "foc_8323_")+hand.lower()
            src=SRC/(file+".json")
            card=get(src)
            if b["copper"]!=card["copper"]:raise ValueError((ref,"copper"))
            rx,ry,rz=b["origin_local_mm"]
            edge=42.2 if star else card["radius"]*2
            record=dict(source=src.name,signature=sha(src),orient="Y",origin=[rx,ry,rz],width=edge,height=edge,faces=[])
            for f,l in [("F",0),("B",5)]:
                rev=sign*(1 if not star else -1)*(1 if f=="F" else -1)
                tag=None if star else code.upper()+" / 6L"
                token=plate(k,f,card,l,rev,"green",tag,edge,edge,"round")
                token["normal"]=-rev
                record["faces"].append(token)
            plates[k]=record
            if star:continue
            for p in card["parts"]:
                tag=p["ref"]
                if tag.startswith("Q"):typ="Q1"
                else:typ=tag
                if typ not in DRIVERS:continue
                rid=base+"_"+("Coil_" if tag=="L1" else "")+tag+"_"+hand
                if rid not in materials:raise ValueError(rid)
                cases[rid]=dict(finish="esc_"+typ,orient="Y",angle=p["angle"],normal=-sign)
    for src in sorted((SRC/"interfaces").glob("*.json")):
        b=get(src)
        code=b["id"]
        if boards[b["board_id"]]["digest"]!=sha(src):raise ValueError(code)
        for face,l in [("F",0),("B",len(b["layers"])-1)]:
            if face=="B" and code in SINGLE:continue
            key=SINGLE.get(code,"PCB_"+code+"_Mask_"+face)
            mat=materials[key]["material_key"]
            reverse=-1 if l else 1
            color="green" if mat=="SOLDER_GREEN" else "black"
            entry=plate(key,face,b,l,reverse,color,None,b["width"],b["height"],"rect")
            entry["normal"]=reverse
            plates[key]=dict(source="interfaces/"+src.name,signature=sha(src),orient=b["orient"],origin=b["loc"],width=b["width"],height=b["height"],faces=[entry])
    markers={}
    for k,lines in DEVICES.items():
        normal=1 if k in ("PCB_Yaw_U2_Case","PCB_Yaw_U4_Case") else -1
        pname=k
        d=materials[k]["dims_mm"]
        markers[pname]=engrave(pname,lines,d[1],d[0])
        cases[k]=dict(finish=pname,orient="Z",angle=0,normal=normal)
    for code,lines in DRIVERS.items():
        source=next(k for k,f in cases.items() if f["finish"]=="esc_"+code)
        d=materials[source]["dims_mm"]
        markers["esc_"+code]=engrave("esc_"+code,lines,d[0],d[2])
    dump(OUTPUT/"print_map.json",dict(plates=plates,cases=cases,markers=markers))
    print("assembly artwork",len(plates),len(cases),len(markers))
    print("new mask legend",[(k,len(r["faces"][0]["visible"])) for k,r in plates.items()])

if __name__=="__main__":make()
