from pack_comparison import ROOT,WORK,extract,strip,Image,ImageDraw,AA,SILVER,STEEL,CHALK,line,framed,json
from pathlib import Path
import sys,hashlib,cv2
import numpy as np

def source_front():
    cap=cv2.VideoCapture(str(ROOT/"reference/videos/kpopRC_teardown/kpoprc_teardown.mp4"))
    cap.set(cv2.CAP_PROP_POS_MSEC,91000)
    ok,bgr=cap.read()
    assert ok and int(cap.get(cv2.CAP_PROP_POS_FRAMES))-1==5455
    cap.release()
    return Image.fromarray(bgr[:,:,::-1])

def create(job,folder):
    base=WORK/job
    src=ROOT/"deliveries/video1_preview"
    def load(tag,name):
        return json.loads((WORK/tag/(name+".json")).read_text("utf8"))
    turn=load("swivel01","angle")
    fix=load("cap02","rear_clamp")
    seats=load("cap02","native_fit")
    if fix['sha']!=turn["hashes"]["cap02"] or any(q["native_mm3"]>1.e-6 for q in seats["checks"]) or seats["untested"]:raise RuntimeError("fit")
    if min(fix[str(i)]["overlap_mm"] for i in (1,2))<3.:raise ValueError("grip")
    check=load("swivel01","interlock")
    card=load("visor01","native_fit")["card"]
    sections=load(job,"section")
    screw=load("seat01","assembly")["parts"]
    screw=[k for k in screw if k["id"].startswith("Fastener_Yaw")]
    plates=load("nest02","assembly")["pcbs"]["boards"]
    phase=load("swind01","details")["motor"]
    assert len(screw)==3 and len(plates)==9
    if any(hashlib.sha256((WORK/tag/"assembly.FCStd").read_bytes()).hexdigest()!=digest for tag,digest in {**turn["hashes"],**sections["sha"]}.items()):raise AssertionError("hash")
    assert max(card["contacts_mm"])<.001 and min(card["withdrawn_gap"])>5. and len(card["withdrawal_0p9mm"])==19
    motion=(len(card["withdrawal_0p9mm"])-1)*.9
    if check["bound_mm"]<=0 or turn["states"]["beyond_physical"]!="unsat":raise RuntimeError("travel")
    assert sum(isinstance(val,int) for val in sections["status"].values())>30
    frame=Image.new("RGB",(2304,3424),(17,23,29))
    pen=ImageDraw.Draw(frame)
    boxes=[]
    def put(x,y,letters,right=False):
        lbl=letters.resize((letters.width//AA,letters.height//AA),Image.Resampling.LANCZOS)
        a=int(x-lbl.width*right)
        bounds=a,y,a+lbl.width,y+lbl.height
        if min(bounds)<0 or bounds[2]>=frame.width or bounds[3]>=frame.height:raise ValueError(bounds)
        for left,top,end,btm in boxes:
            if min(bounds[2],end)>max(a,left) and min(bounds[3],btm)>max(y,top):raise ValueError((bounds,[left,top,end,btm]))
        boxes.append(bounds)
        frame.paste(lbl,(a,y),lbl)
        return bounds
    def text(x,y,caption,n=41,role="cb",color=CHALK,right=False):
        return put(x,y,line(caption,role,n,color),right)
    def shot(n,box,center=(.50,.5),ratio=1.):
        pic=strip(job,folder,f"{n:04}")
        x,y,w,h=box
        u,v=center
        frame.paste(extract(pic,(u*pic.width,v*pic.height),ratio*pic.height,(w,h)),(x,y))
        boxes.append((x,y,x+w,y+h))
    def row(top,caption,detail):
        a=text(68,top,caption,47)
        text(2236,top+6,detail,35,"cn",SILVER,True)
    x0=68
    xx=[68,796,1524]
    h=404
    w=712
    def tag(l,y,spec):
        for x,a,b in zip(xx,l,spec):
            text(x+4,y,a,43)
            text(x+4,y+58,b,36,"cn",SILVER)
    def photo(img,pos,span,x):
        frame.paste(extract(img,pos,span,(w,h)),(x,938))
    m=put(66,47,framed("Camera *head*"))
    text(m[2]+44,60,"头部云台",68)
    text(2234,80,"BENI   /   06",43,"bold",STEEL,True)
    shot(0,(68,171,1076,611),(.5,.5),.996)
    shot(13,(1160,171,1076,611),(.5,.5),.996)
    text(72,806,"外观",44)
    text(205,809,"双侧橙耳 · 柔光眼罩 · 中央主摄",38,"cn",SILVER)
    text(1164,806,"内部",44)
    text(1297,809,f"{len(plates)} 块板卡 · 主摄镜组 · 柔性排线",38,"cn",SILVER)
    row(871,"原图对照","左起   KpopRC  01:31   /   Mondo 侧视   /   后视带转接件")
    photo(source_front(),(957.,190.),78.5*279./67.14,xx[0])
    photo(Image.open(ROOT/"reference/user_images_20261212/user_img_06.jpg").convert("RGB"),(1050.,1103.3),77.5*625.5/102.92,xx[1])
    photo(Image.open(ROOT/"reference/user_images_20261212/rear_mount.jpg").convert("RGB"),(497.88,507.),77.5*351.594/112.324,xx[2])
    for f,x in zip([1,2,3],xx):shot(f,(x,1355,w,h))
    tag(["正面","侧面","背面"],1782,["双目灯罩 · 中央单摄","一字紧固帽 · 下壳分缝","上四下二开孔 · 独立卡盖"])
    row(1936,"存储卡","microSD   /   金手指朝下")
    for x,f in zip(xx,[4,5,11]):shot(f,(x,2010,w,h))
    tag(["拆下卡盖","退出一半","取出卡片"],2435,["双柱定位 · 下沿指槽",f"退出   {motion/2:.1f} mm",f"{len(card['contacts_mm'])} 路触点 · 直线退出 {motion:.1f} mm"])
    row(2594,"云台剖面",f"水平转动   ±{turn['manual']:.0f}°     /     最高角速度   {turn['peak_speed']:.1f} rad/s")
    shot(7,(xx[0],2669,596,472),(.50,.5),.972)
    shot(6,(682,2669,943,472),(.5,.5),.883)
    shot(8,(1642,2669,594,472),(.5,.5),.999)
    for x,a,b in [(68,"颈座底面",f"{len(screw)} 颗 M2 螺钉"),(682,"中轴剖切","两只轴承 · 中空走线孔 · 外转子"),(1642,"偏航定子",f"{phase['slot_count']} 槽 · 每槽 {phase['wire']['turns']*phase['wire']['layers']} 匝")]:
        text(x+4,3160,a,43)
        text(x+4,3218,b,36,"cn",SILVER)
    pen.line([(68,3300),(2234,3300)],fill=(73,79,86),width=2)
    text(68,3336,"按灯眼间距与壳宽估算比例",34,"cn",STEEL)
    text(2234,3336,"内部结构为工程推演，镜头光路与跨轴走线待核",34,"cn",SILVER,True)
    out=ROOT/"deliveries/modules/06-head.jpg" if folder=="shoulder" else base/("comparison_"+folder+".jpg")
    frame.save(out,quality=97,subsampling=0)
    with Image.open(out) as im:
        im.resize((1152,1712),Image.Resampling.LANCZOS).save(src/("gimbal_"+folder+".jpg"),quality=96)
        print(out,im.size)
if __name__=="__main__":create(sys.argv[1],sys.argv[2])
