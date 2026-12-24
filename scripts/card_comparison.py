from pack_comparison import ROOT,WORK,extract,strip,Image,ImageDraw,AA,SILVER,STEEL,CHALK,line,framed,json
from pathlib import Path
import sys

def create(job):
    src=WORK/job
    p=ROOT/"cad/mfg_parts/head"
    cards=[json.loads((p/(name+".json")).read_text("utf8")) for name in ("Sensor","ISP","CPU")]
    t=json.loads((src/"flow_timing.json").read_text("utf8"))
    counts={}
    for c in cards:
        k=c["id"]
        pins=lambda ref:sum(q["ref"]==ref and q["kind"]!="limit" and str(q["pin"]).isdigit() for q in c["pads"])
        counts[k]=dict(stack=len(c["layers"]),pads=len(c["pads"]),vias=len(c["vias"]),ff=pins("JF"),ft=pins("JX"),
            jb=pins("JB"),mem=sum(q["ref"]=="U2" for q in c["pads"]))
    a,b,c=counts.values()
    frame=Image.new("RGB",(2304,3220),(17,23,29))
    pen=ImageDraw.Draw(frame)
    def put(x,y,letters,right=False):
        lbl=letters.resize((letters.width//AA,letters.height//AA),Image.Resampling.LANCZOS)
        box=(int(x-lbl.width*right),y)
        if min(box)<0 or box[0]+lbl.width>=2304:raise ValueError(box)
        frame.paste(lbl,box,lbl)
    def text(x,y,caption,n=41,role="cb",color=CHALK,right=False):
        put(x,y,line(caption,role,n,color),right)
    def shot(n,box,center=(.50,.5),ratio=1.):
        pic=strip(job,"optics" if n==485 else "signal",f"{n:04}")
        x,y,w,h=box
        u,v=center
        frame.paste(extract(pic,(u*pic.width,v*pic.height),ratio*pic.height,(w,h)),(x,y))
    put(66,47,framed("Chip *stack*"))
    text(510,63,"板卡堆叠",68)
    text(2234,80,"BENI   /   05",43,"bold",STEEL,True)
    shot(480,(68,173,1270,748),(.513,.50),.995)
    shot(488,(1353,173,883,748),(.5,.50),1.)
    text(72,950,"头部装配",47)
    text(305,955,"主摄 · 双侧灯板 · 影像板 · 主控板",39,"cn",SILVER)
    text(1361,950,"后侧",47)
    text(1510,955,"卡座 · 板间排线 · 风扇",39,"cn",SILVER)
    for i,(n,tag,cap,back) in enumerate([
        (485,"主摄感光板","1/1.3″   ·   50 MP",False),
        (483,"影像处理板","A350   ·   LPDDR5",False),
        (481,"主控板","X5   ·   LPDDR4   ·   32 GB",False),
        (486,"主摄板背面",f"排线座   ·   {a['ff']} 针",True),
        (484,"影像板背面",f"背贴阻容   ·   {b['stack']} 层板",True),
        (482,"主控板背面",f"三路拾音   ·   {c['jb']} 针机身接口",True),
        (491,"影像板表层铜","信号线 · 过孔 · 焊盘",False),
        (487,"内存封装",f"LPDDR4   ·   {c['mem']} 个焊球",False),
        (489,"主控局部","X5   ·   主控芯片",False)]):
        x=68+i%3*728
        y=1060+i//3*669
        if n in (491,487,489):
            shot(n,(x,y,712,499),(.61 if n==491 else .5,.50),.946)
        else:shot(n,(x,y,712,499))
        text(x+6,y+519,tag,44)
        text(x+6,y+578,cap,36,"cn",SILVER)
    pen.line([(68,3093),(2234,3093)],fill=(73,79,86),width=2)
    text(67,3131,"工程重建   /   头部板卡",36,"cn",STEEL)
    text(2234,3131,"板形、器件选型、走线与堆叠为推演，原厂球位图待核",34,"cn",SILVER,True)
    out=ROOT/"deliveries/modules/05-boards.jpg"
    frame.save(out,quality=97,subsampling=0)
    with Image.open(out) as im:im.resize((1152,1610),Image.Resampling.LANCZOS).save(ROOT/"deliveries/video1_preview/signal_card.jpg",quality=96)
    print(counts)
if __name__=="__main__":create(sys.argv[1])
