import numpy as np,cv2,os,json,math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from layout_esc import OUTPUT
from head_process import land_shape

FOLDER=OUTPUT/"head"
PRINT=FOLDER/"art"
FONT=Path(os.environ.get("WINDIR",Path.home()))/"Fonts"
DENSITY=52
MARKS={
"CPU":{"U1":["HORIZON","X5"],"U2":["LPDDR4"],"U3":["e·MMC","32 GB"],"U4":["HPU3501A"],"U5":["AIC","8800D40X2"],"U6":["DYNW"],"U7L":["1450"],"U7R":["1450"],"U7H":["1450"],"U8":["53604"],"U9":["53604"]},
"ISP":{"U1":["IMAGE PROCESSOR","A350"],"U2":["LPDDR5"],"U3":["W25N02"],"U4":["ACT88760"],"U5":["42670"]},
"UWB":{"U1":["MK8000"]},"EyeL":{"U1":["LP5009"]},"EyeR":{"U1":["LP5009"]}}
NAMES={"CPU":"VISION  /  X5","ISP":"VIDEO  /  A350","UWB":"UWB","Sensor":"CAM","EyeL":"L","EyeR":"R"}
def path(k,tag):return PRINT/(k+"_"+tag+".png")

def mask(data,l):
    k=data["id"]
    w,h=data["width"],data["height"]
    ww,hh=round(w*DENSITY),round(h*DENSITY)
    copper=np.zeros((hh,ww),np.uint8)
    sign=-1 if l else 1
    def xy(x,y):return round((sign*x/w+.5)*ww),round((.5-y/h)*hh)
    for region in data["copper"]:
        if region["layer"]!=l:continue
        contours=[np.array([xy(*p) for p in b],np.int32) for b in [region["boundary"]]+region["cutouts"]]
        cv2.fillPoly(copper,contours,255,cv2.LINE_AA)
    image=np.empty((hh,ww,3),dtype=np.uint8)
    image[:]=(61,85,29)
    image[copper>94]=(81,115,43)
    image[cv2.morphologyEx(copper,cv2.MORPH_GRADIENT,np.ones((4,4),np.uint8))>75]=(92,126,52)
    for v in data["vias"]:
        if l not in (v["lo"],v["hi"]):continue
        at=xy(v["x"],v["y"])
        cv2.circle(image,at,round(v["d"]*DENSITY*.6),(111,139,71),-1,cv2.LINE_AA)
        cv2.circle(image,at,round(v["drill"]*DENSITY*.47),(51,66,22),-1,cv2.LINE_AA)
    busy=np.zeros_like(copper)
    for u,v,r in data["holes"]:
        cv2.circle(busy,xy(u,v),round((r+1.3)*DENSITY),255,-1)
        cv2.circle(image,xy(u,v),round((r+.54)*DENSITY),(161,183,164),4,cv2.LINE_AA)
        for j in range(8):
            a=j*math.pi*.25
            cv2.circle(image,xy(u+(r+.593)*math.cos(a),v+(r+.593)*math.sin(a)),4,(66,83,52),-1,cv2.LINE_AA)
    for row in data["parts"]+data["pads"]:
        if row["layer"]!=l:continue
        u,v,r,s=[row[t] for t in (("u","v","du","dv") if "u" in row else ("x","y","w","h"))]
        cv2.rectangle(busy,xy(u-r*.5-.084,v+s*.5+.084),xy(u+r*.5+.084,v-s*.5-.084),255,-1)
    ink=(201,216,212)
    def stamp(text,x,y,hmm):
        size=hmm*DENSITY/22
        f=cv2.FONT_HERSHEY_DUPLEX
        weight=max(1,round(size*1.41))
        (a,b),d=cv2.getTextSize(text,f,size,weight)
        for i,j in [(0,0),(-.31,0.),(.31,0.)]:
            px,py=xy(x+i,y+j)
            q=px-a//2
            r=py+b//2
            if q<25 or q+a>ww-25 or r>hh-25 or r-b<25:continue
            cell=busy[r-b-5:r+5,q-5:q+a+5]
            if cell.max():continue
            cv2.putText(image,text,(q,r),f,size,ink,weight,cv2.LINE_AA)
            cell[:]=255
            return True
        return False
    for p in data["parts"]:
        if p["layer"]!=l or p.get("device") or p["pkg"]=="TP":continue
        u,v,r,s=[p[t] for t in ("u","v","du","dv")]
        if min(r,s)>1.4:
            for a in [-1,1]:
                for c in [-1,1]:
                    x=u+a*(r*.5+.16)
                    y=v+c*(s*.5+.16)
                    cv2.polylines(image,[np.array([xy(x-a*.38,y),xy(x,y),xy(x,y-c*.38)],np.int32)],False,ink,4,cv2.LINE_AA)
        for x,y in ((u-r*.5+.63*sign,v+s*.5+.55),(u,v-s*.5-.57),(u+r*.5+1.25,v),(u-r*.5-1.25,v),(u,v+s*.5+.59)):
            if stamp(p["ref"],x,y,.428):break
    if k in ("CPU","ISP"):
        seq=np.linspace(-w*.5+6,w*.5-6,19)
        for y in (h*.5-1.45,-h*.5+1.45,h*.5-2.66,-h*.5+2.66):
            if any(stamp(NAMES[k],x,y,.772) for x in seq):break
        for a in (-1,1):
            for c in (-1,1):
                cv2.circle(image,xy(a*(w*.5-1.64),c*(h*.5-5.74)),15,(105,181,215),-1,cv2.LINE_AA)
    if l:image=np.ascontiguousarray(image[:,::-1])
    if not cv2.imwrite(str(path(k,"B" if l else "F")),image,[cv2.IMWRITE_PNG_COMPRESSION,4]):raise ValueError(k)

def device(k,p,lines):
    ww,hh=p["du"],p["dv"]
    scale=1024./max(ww,hh)
    w,h=round(ww*scale),round(hh*scale)
    rng=np.random.default_rng(sum(map(ord,k+p["ref"])))
    a=np.clip(rng.normal(40,4,(h,w)),28,58).astype("uint8")
    pix=np.stack([a,a+1,a+1],axis=-1)
    im=Image.fromarray(pix)
    ink=ImageDraw.Draw(im)
    r=min(w,h)
    x,y,b=.114*r,.116*r,r*.029
    ink.ellipse((x-b,y-b,x+b,y+b),(24,24,24),outline=(67,67,66),width=4)
    ink.ellipse((x-.61*b,y-.61*b,x+.61*b,y+.61*b),(31,32,33))
    hero=k in ["CPU","ISP"] and p["ref"]=="U1"
    for i,name in enumerate(lines):
        base=round(r*((.116 if not i else .296) if hero else .20))
        src="segoeuisl.ttf" if i==0 and hero else "segoeuib.ttf"
        font=ImageFont.truetype(str(FONT/src),base)
        size=min(base,int(base*w*(.70 if not hero else .67)/font.getlength(name)))
        font=ImageFont.truetype(str(FONT/src),size)
        yy=.51 if len(lines)==1 else (.35 if i==0 else .586)
        ink.text((w*.5,h*yy),name,(163,164,157) if i==0 else (182,183,175),font,anchor="mm")
    if p["layer"]:im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    im.save(path(k,p["ref"]),compress_level=2)

if __name__=="__main__":
    PRINT.mkdir(exist_ok=True)
    for src in sorted(FOLDER.glob("*.json")):
        b=json.loads(src.read_text("utf8"))
        k=b["id"]
        for l in [0,len(b["layers"])-1]:mask(b,l)
        for p in b["parts"]:
            if p["ref"] in MARKS.get(k,{}):device(k,p,MARKS[k][p["ref"]])
        print(k,len([t for t in PRINT.glob(k+"_*.png")]))
