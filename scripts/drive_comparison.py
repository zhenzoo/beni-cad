from pathlib import Path
import hashlib
import json
import sys
from PIL import Image,ImageDraw,ImageOps

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender")]
from shot_type import line,AA
from optic_camera import WORK

PHOTOS=ROOT/"reference"/"videos"/"kpopRC_teardown_detail"
BG=(249,248,245)
INK=(28,29,29)
GRAY=(78,80,80)
RULE=(192,190,183)
PANEL=(245,244,240)


class Board:
    def __init__(self,width,height):
        self.width=width
        self.height=height
        self.im=Image.new("RGB",(width,height),BG)
        self.draw=ImageDraw.Draw(self.im)
        self.entries=[]

    def type(self,x,y,txt,face="cn",pt=37,fill=INK,align="l",maxw=1640):
        band=line(txt,face,pt,fill)
        dims=tuple(round(a/AA) for a in band.size)
        band=band.resize(dims,Image.Resampling.LANCZOS)
        w,h=band.size
        if align=="r":
            x-=w
        if min(x,y)<0 or w>maxw or x+w>self.width or y+h>self.height:
            raise RuntimeError((txt,(x,y,w,h),maxw))
        for x0,y0,x1,y1,other in self.entries:
            if min(x1,x+w)>max(x,x0) and min(y1,y+h)>max(y,y0):
                raise RuntimeError(("Overlap",txt,other))
        self.entries.append((x,y,x+w,y+h,txt))
        self.im.paste(band,(x,y),band)
        return x+w

    def rule(self,y):
        self.draw.line([(78,y),(self.width-78,y)],fill=RULE,width=2)

    def panel(self,x,y,w,h,path,area=None):
        with Image.open(path) as image:
            frame=image.convert("RGB")
            if area:
                frame=frame.crop(area)
            tile=ImageOps.fit(frame,(w,h),Image.Resampling.LANCZOS)
            self.im.paste(tile,(x,y))


def read_json(file):
    return json.loads(file.read_text(encoding="utf8"))


def source(k):
    name=f"td_{k:03d}.jpg"
    file=WORK/"frame_index.json"
    if not file.exists():
        return "kpopRC  /  "+name.removesuffix(".jpg")
    row=read_json(file)["images"][name]
    actual=PHOTOS/name
    if hashlib.sha256(actual.read_bytes()).hexdigest()!=row["sha256"]:
        raise ValueError(name)
    if row["rms_gray"]>16.:
        return "kpopRC  /  "+name.removesuffix(".jpg")
    m,s=divmod(round(row["time"]),60)
    return f"kpopRC  /  {m:02d}:{s:02d}"


def render(job,target,view):
    base=WORK/job
    fit=read_json(base/"transmission.json")
    pin=read_json(base/"linkage.json")
    left=fit["sides"]["Left"]
    count=left["teeth"]
    n=left["driven"]["groups"]
    small=left["driver"]["groups"]
    err=max(item["old_error_mm"] for item in pin["sides"]["Left"]["comparison"])
    residual=max(item["resolved_error_mm"]["distal"] for item in pin["sides"]["Left"]["comparison"])
    if residual>=.001:
        raise RuntimeError("Pin error")
    poster=Board(1840,2394)
    poster.type(80,56,"BENI     /     MECHANISM     01","bold",30,GRAY)
    poster.type(1760,56,"FREECAD    ×    BLENDER","mono",30,GRAY,"r")
    poster.rule(115)
    pos=poster.type(75,154,"Inside the leg.","r",103)
    poster.type(1760,183,"轮腿内侧传动","cn",67,INK,"r")
    poster.type(80,301,"实物拆解","cb",40)
    poster.type(939,301,"传动重建","cb",40)
    poster.type(1760,310,"CAD   /   MODEL","mono",28,GRAY,"r")
    entries=[
        (54,(856,236,1377,530),0,
         f"主动轮齿形可辨，沿圆周数得 {small} 齿",
         "D 形轴端带动主动轮，节距 2 mm"),
        (57,(95,4,1860,999),1,
         "八条径向筋跨过转子，铜线圈位于内侧",
         f"大带轮按 {n} 齿拟合，传动比 {left['ratio']:g} ∶ 1"),
        (48,(88,1,1502,796),view,
         "伸缩筒连接髋端曲柄与膝端摇臂",
         f"模型行程 {fit['linkage']['throw_mm']:g} mm，保留两端销轴")]
    for i,(index,crop,candidate,observation,design) in enumerate(entries):
        row=366+589*i
        if i==0:
            poster.type(899,row-56,"kpopRC   /   TEARDOWN","mono",29,GRAY,"r")
        poster.panel(80,row,820,460,PHOTOS/f"td_{index:03d}.jpg",crop)
        poster.panel(940,row,820,460,base/f"view{candidate}.png")
        poster.type(80,row+491,observation,"cn",34,INK,maxw=700)
        poster.type(900,row+495,source(index).split("  /  ")[-1],"mono",27,GRAY,"r")
        poster.type(940,row+491,design,"cn",35,INK,maxw=820)
        if i<2:
            poster.rule(row+552)
    poster.rule(2112)
    poster.type(80,2152,"模型复核","cb",36)
    poster.type(338,2153,f"旧片销孔最大错位 {err:.2f} mm，按相同膝角回放后，两端孔心误差小于 0.001 mm。","cn",33)
    poster.type(80,2224,"推定项","cb",36)
    poster.type(338,2224,f"{n} 齿大带轮、{left['neutral_belt_width_mm']:g} mm 带宽、轴端形状与弹簧参数均为重建值。","cn",33)
    poster.type(80,2307,"kpopRC   /   youtube.com/watch?v=Ds3sKpndzTA","mono",27,GRAY)
    poster.type(1760,2307,"01   /   01","mono",27,GRAY,"r")
    target.parent.mkdir(parents=True,exist_ok=True)
    poster.im.save(target,quality=97,subsampling=0)
    (base/"comparison.json").write_text(json.dumps(poster.entries,ensure_ascii=False,indent=1),encoding="utf8")
    print(target,poster.im.size)


PAPER=(248,245,239)
STEEL=(197,208,218)
SLATE=(17,23,29)


class Studio(Board):
    def __init__(self,height,title,emphasis,cn,code):
        super().__init__(1920,height)
        self.im.paste(SLATE,(0,0,self.width,self.height))
        x=self.type(58,40,title,"r",91,PAPER)
        x=self.type(x+18,40,emphasis,"i",91,PAPER)
        self.type(x+54,50,cn,"cb",65,PAPER)
        self.type(1860,65,"BENI    /    "+code,"bold",34,STEEL,"r")

    def tile(self,x,y,w,h,frame,crop=None):
        if crop:
            x0,y0,x1,y1=crop
            if not (0<=x0<x1<=frame.width and 0<=y0<y1<=frame.height):raise ValueError(crop)
            frame=frame.crop(crop)
        self.im.paste(ImageOps.fit(frame,(w,h),Image.Resampling.LANCZOS),(x,y))

    def footer(self,left,right):
        y=self.height-96
        self.draw.line([(60,y),(1860,y)],fill=(69,79,89),width=2)
        self.type(60,y+29,left,"cn",30,STEEL)
        self.type(1860,y+29,right,"cn",30,STEEL,"r")

    def publish(self,folder,name,inputs,info=None):
        from continuity_media import dump,sha
        out=folder/(name+".jpg")
        self.im.save(out,quality=97,subsampling=0)
        with Image.open(out) as raw:
            raw.load()
            if raw.size!=self.im.size or raw.getpixel((3,3))[0]>=40:raise ValueError("sheet")
        proof=dict(labels=self.entries,size=self.im.size,sha=sha(out),sources={p.relative_to(ROOT).as_posix():sha(p) for p in inputs})
        dump(folder/(name+"-sheet.json"),proof)
        if info is not None:
            info["sheet"]=proof["sha"]
            info["sources"].update(proof["sources"])
            info["sources"][(folder/(name+"-sheet.json")).relative_to(ROOT).as_posix()]=sha(folder/(name+"-sheet.json"))
            dump(folder/"verification.json",info)
        print(out,self.im.size,proof["sha"])


def install_sheet(job,name):
    import os,tempfile
    from continuity_media import ORIGINAL,OUT,CURRENT,get,dump,safe_job,sha
    folder=safe_job(job)
    receipt=folder/(name+"-sheet.json")
    info=get(receipt)
    if any(sha(ROOT/f)!=h for f,h in info["sources"].items()):raise ValueError("sheet source")
    path=OUT/"installed.json"
    index=get(path) if path.is_file() else {}
    fn=name+".jpg"
    current=CURRENT/fn
    previous=get(OUT/"before.json")[fn]["sha"]
    fresh=folder/fn
    if sha(ORIGINAL/fn)!=previous or sha(fresh)!=info["sha"]:raise ValueError("sheet input")
    if sha(current) not in (previous,index.get(fn,{}).get("sha"),info["sha"]):raise ValueError("unrelated edition")
    if "../deliveries/modules/"+fn not in (ROOT/"web/index.html").read_text("utf8"):raise ValueError("page link")
    with tempfile.NamedTemporaryFile(dir=CURRENT,prefix="."+name+"-",suffix=".partial",delete=False) as f:
        f.write(fresh.read_bytes())
        tmp=Path(f.name)
    if sha(tmp)!=info["sha"]:raise ValueError("sheet copy")
    os.replace(tmp,current)
    if sha(current)!=info["sha"]:raise ValueError(current)
    with Image.open(current) as im:
        im.load()
        if list(im.size)!=info["size"]:raise ValueError("poster size")
    index[fn]=dict(sha=info["sha"],job=job,review=sha(receipt))
    dump(path,index)
    print(current,info["sha"])

def continuous(job,tags,preview):
    from drive_sequence import m,safe_job,open_layers,expose,finish,get,sha,TAKES
    folder=safe_job(job)
    folder.mkdir(exist_ok=True,parents=True)
    name="01-transmission"
    info=None if preview else get(folder/"verification.json")
    if info is not None and (info["name"]!=name or info["sha"]!=sha(folder/(name+".mp4"))):raise ValueError("film")
    if preview:
        from drive_sequence import read,frame_check
        a,b={},{}
        for tag in tags:
            paths=get(TAKES/tag/"shots.json")["frames"]
            for subset,stream in ((a,"driveA"),(b,"driveB")):
                if any(k.startswith(stream+"_") for k in paths):
                    take=read(tag,stream,False)
                    if set(take)&set(subset):raise ValueError("duplicate shot")
                    subset.update(take)
    else:a,b=open_layers(tags,"driveA","driveB",m.SAMPLES)
    inputs=[Path(__file__),WORK/"frame_index.json",ROOT/"blender/shot_type.py"]
    for tag in tags:
        f=TAKES/tag/"shots.json"
        if info and info["sources"][f.relative_to(ROOT).as_posix()]!=sha(f):raise ValueError("edition")
        if not preview:inputs.append(f)
    def detail(k):return m.rack()[0][k]["detail"]
    pin=detail(m.SPROCKET)
    pulley=detail(m.DRIVEN_KEY)
    ratio=pulley["count"]/pin["count"]
    gear=detail("Knee_Sun_Right")
    if ratio!=m.DRIVE.ratio or gear["ratio"]!=1.+gear["annulus_teeth"]/gear["sun_teeth"]:raise ValueError("ratio")
    screw=m.rack()[3].fastener
    rod=detail(m.BRACE)
    spring=detail(m.ELASTIC)
    board=Studio(2676,"Inside the","leg","轮腿传动","01")
    board.type(60,171,"实物拆解","cb",43,PAPER)
    board.type(946,181,"kpopRC","mono",34,STEEL,"r")
    board.type(974,171,"工程重建","cb",43,PAPER)
    board.type(1860,181,"FREECAD   ×   BLENDER","mono",32,STEEL,"r")
    rows=[
        (49,(365,104,1667,836),"检修口内的连杆",84 if 84 in a else 77,(285,98,1835,970),
         f'检修盖沿轴向取下    /    {detail(m.FAST)["thread"]} × {screw[-1]:g} mm'),
        (54,(856,236,1377,530),f'主动轮可数出 {pin["count"]} 齿',183,(424,52,1912,889),
         f'D 形轴驱动带轮    /    节距 {pin["pitch_mm"]:g} mm'),
        (57,(95,4,1860,999),"八条径向筋和铜绕组",146,(242,0,1920,944),
         f'从动轮拟合 {pulley["count"]} 齿    /    减速比 {ratio:g} ∶ 1'),
        (48,(88,1,1502,796),"伸缩筒连接曲柄和摇臂",421,None,
         f'连杆孔距 {rod["centers_mm"]:g} mm    /    弹簧线径 {spring["wire_mm"]:g} mm')]
    used=[]
    for r,(index,area,observation,i,crop,design) in enumerate(rows):
        y=242+580*r
        src=PHOTOS/f"td_{index:03d}.jpg"
        inputs.append(src)
        with Image.open(src) as photo:board.tile(60,y,886,498,photo.convert("RGB"),area)
        if preview:
            for subset in (a,b) if m.layer_clock(i)["second"] else (a,):
                frame_check(i,subset[i][1],m.layer_clock(i),m.profile(i)["camera"])
                used.append(subset[i][0])
        shot,meta=expose(a,b,i)
        if meta["gears"]!=ratio:raise ValueError("mesh")
        rgb=Image.fromarray(finish(shot,.81)[:,:,::-1])
        board.tile(974,y,886,498,rgb,crop)
        board.type(60,y+516,observation,"cb",37,PAPER,maxw=665)
        board.type(946,y+521,source(index).split("  /  ")[-1],"mono",31,STEEL,"r")
        board.type(974,y+516,design,"cn",37,PAPER,maxw=886)
    board.footer("kpopRC    /    youtube.com/watch?v=Ds3sKpndzTA","从动轮齿数、轴形与弹簧参数为模型推定")
    if preview:inputs.extend(used+[ROOT/f for f in ("cad/beni_assembly.FCStd","web/assets/models/parts_manifest.json","scripts/drive_sequence.py","cad/module_transmission.py","blender/feature_traction.py","scripts/slate_finish.py")])
    board.publish(folder,name,inputs,info)


if __name__=="__main__":
    if sys.argv[1]=="--install":install_sheet(*sys.argv[2:])
    elif sys.argv[1] in ("--proof","--sequence"):
        continuous(sys.argv[2],sys.argv[3:],sys.argv[1]=="--proof")
    else:render(sys.argv[1],Path(sys.argv[2]),int(sys.argv[3]))
