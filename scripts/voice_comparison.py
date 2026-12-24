from pack_comparison import ROOT,WORK,extract,strip,Image,ImageDraw,AA,SILVER,STEEL,CHALK,line,framed,json
import numpy as np
import math,hashlib

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def create(job="ears03",folder="film"):
    base=WORK/job
    def doc(name):return json.loads((base/(name+".json")).read_text("utf8"))
    src=ROOT/"deliveries/video1_preview"
    mic=doc("aperture")
    cap=doc("capture")
    section=doc("section")
    amp=doc("../voice04/electroacoustics")
    for tag,d in {**mic["sha"],**section["sha"],**amp["file_hashes"]}.items():
        if sha(WORK/tag/"assembly.FCStd")!=d:raise ValueError(tag)
    for name,d in cap["origins"].items():
        if sha(base/name)!=d:raise ValueError(name)
    assert sha(base/"capture.m4a")==cap["codec"]["file_sha"] and cap["approach_db"]>6.
    data=np.load(base/"spatial.npz")
    track=data["decoded"]
    markers=doc(folder+"/0000")
    assert len(markers)==3 and len(mic["units"])==3 and cap["codec"]["info"]["sample_rate"]=="48000"
    assert amp["amp"]["fixture"]["over_one"]=="unsat" and amp["geometry"]["plenum_points"]==210
    frame=Image.new("RGB",(2304,3912),(17,23,29))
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
    def shot(n,box,center=(.50,.5),ratio=.996):
        pic=strip(job,folder,f"{n:04}")
        x,y,w,h=box
        u,v=center
        frame.paste(extract(pic,(u*pic.width,v*pic.height),ratio*pic.height,(w,h)),(x,y))
        boxes.append((x,y,x+w,y+h))
    def row(top,caption,detail):
        a=text(68,top,caption,47)
        text(2236,top+6,detail,35,"cn",SILVER,True)
    m=put(65,47,framed("Spatial *audio*"))
    text(m[2]+44,60,"三麦拾音",68)
    text(2236,80,"BENI   /   06",43,"bold",STEEL,True)
    frame.paste(strip(job,folder,"0000").resize((2168,1220),Image.Resampling.LANCZOS),(68,172))
    def lead(x,y,n,head,details,metric,right=False):
        u,v=markers["Mic"+str(n)]
        p=round(68+u*2168)
        q=round(172+v*1220)
        z=y+193
        text(x,y,head,46,"bold",CHALK,right)
        text(x,y+64,details,43,"cb",CHALK,right)
        text(x,y+128,metric,36,"cn",SILVER,right)
        elbow=p+round(abs(q-z)*(.83 if right else -.83))
        if n==3:elbow=1654
        if n==2:elbow=595
        if n==1:elbow=1701
        for color,width in [((24,27,29),5),((211,218,223),2)]:
            pen.line([(x,z),(elbow,z),(p,q)],fill=color,width=width,joint="curve")
            pen.ellipse((p-15,q-15,p+15,q+15),outline=color,width=width)
        pen.ellipse((p-13,q-13,p+13,q+13),outline=(28,31,34),width=2)
    lead(2183,278,3,"Rear port","后方拾音孔","PDM 1   /   上升沿",True)
    lead(2183,925,1,"Front left","左前拾音孔","PDM 0   /   上升沿",True)
    lead(121,925,2,"Front right","右前拾音孔","PDM 0   /   下降沿")
    row(1415,"候选孔位",f"前排间距   {mic['distances_mm'][0][1]:.1f} mm     /     前后斜距   {mic['distances_mm'][0][2]:.1f} mm")
    def panels(top,a,b):
        for x,(n,title,spec) in zip([68,1160],[a,b]):
            shot(n,(x,top,1076,610),(.5,.5),.993)
            text(x+4,top+630,title,45)
            text(x+4,top+688,spec,36,"cn",SILVER)
    panels(1494,(2,"顶盖到振膜",f"前声道   {mic['units'][0]['depth_mm']:.2f} mm   /   透声膜与阻尼网"),
           (3,"麦克风剖面","左侧信号调理   /   右侧振膜与进声孔"))
    panels(2250,(4,"底部进声","T5838   /   3.072 MHz   /   1.8 V"),
           (1,"主控板与三条排线","两路共用一根数据线，后麦独立输出"))
    row(3010,"脚步由远及近",f"{cap['seconds']:.0f} s   /   模拟录制   /   48 kHz   ·   16 bit   ·   AAC")
    w=2166
    fields=abs(track).max(1)
    a=np.arange(w)*len(fields)//w
    env=np.maximum.reduceat(fields,a)
    peak=env.max()
    for i,h in enumerate(env):
        r=round(78*(h/peak)**.68)
        pen.line([(68+i,3167-r),(68+i,3167+r)],fill=(186,206,211),width=1)
    for x,n,title,spec in zip([68,796,1524],[6,8,9],["底面出音孔","扬声器与后腔","主板音频功放"],["7 孔   /   前腔织网","1 W   /   8 Ω   /   PEEK 振膜","AW88166   /   双线输出"]):
        shot(n,(x,3282,712,404))
        text(x+2,3704,title,43)
        text(x+2,3764,spec,36,"cn",SILVER)
    pen.line([(68,3829),(2234,3829)],fill=(83,92,99),width=2)
    text(68,3850,"内置录音默认关闭   /   降噪四档",34,"cn",SILVER)
    text(2236,3850,"孔位、选型和音频处理为工程推演   /   脚步素材 Mixkit 1236",34,"cn",SILVER,True)
    out=ROOT/"deliveries/modules/06-audio.jpg"
    frame.save(out,quality=97,subsampling=0)
    with Image.open(out) as im:
        im.resize((1152,1956),Image.Resampling.LANCZOS).save(src/"gimbal_audio.jpg",quality=96)
        print(out,im.size)

if __name__=="__main__":create()
