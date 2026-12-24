from pack_comparison import ROOT,WORK,extract,strip,Image,ImageDraw,AA,SILVER,STEEL,CHALK,line,framed,json
import hashlib

def create(job="lens05",folder="film"):
    src=ROOT/"deliveries/video1_preview"
    def get(name):return json.loads((WORK/job/(name+".json")).read_text("utf8"))
    solids=get("native_optics")
    ray=get("rays")
    io=get("readout")
    img=io["media"]
    flex=io["data"]["flex"]
    glass=solids["geometry"]
    gap=min(q["glass_gap_mm"] for q in solids["lands"])
    if solids["sha"]!=ray["hashes"][job] or any(hashlib.sha256((WORK/k/"assembly.FCStd").read_bytes()).hexdigest()!=v for k,v in ray["hashes"].items()):raise AssertionError("geometry")
    assert len(glass)==7 and gap>.045 and max(q["max_mm"] for q in glass)<.000015
    assert ray["occluded_all"] and ray["offset_obstructed"] and all(a["clear_chief"] and min(a["frequencies"])==ray["aperture_stations"] for a in ray["coverage"])
    assert img["bit_exact"] and img["swapped_lane_samples"] and io["packing"]==["unsat","sat"]
    frame=Image.new("RGB",(2304,3384),(17,23,29))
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
    m=put(65,47,framed("Main *camera*"))
    text(m[2]+44,60,"主摄成像",68)
    text(2236,80,"BENI   /   06",43,"bold",STEEL,True)
    def panels(top,a,b):
        for x,(n,title,spec) in zip([68,1160],[a,b]):
            shot(n,(x,top,1076,610),(.5,.5),.995)
            text(x+4,top+630,title,45)
            text(x+4,top+688,spec,36,"cn",SILVER)
    panels(170,(1,"中央主摄","1/1.3″ CMOS   /   4K 60 fps   /   10 bit"),
        (3,"镜片与隔圈",f"推演结构   /   {len(glass)} 片非球面镜片   /   {len(solids['lands'])} 枚隔圈"))
    row(952,"光线从右侧进入",f"模型按对角 {ray['diagonal_fov_deg']:.0f}° 设计   /   F{ray['nominal_f_number']:.1f}   /   单色追迹 588 nm")
    shot(7,(68,1034,1632,918))
    boxes.pop()
    def leader(f,y,a,b,c,elbow,u,v):
        x=1752
        text(x,y,a,44,"bold")
        text(x,y+65,b,42)
        text(x,y+128,c,36,"cn",SILVER)
        p,q=round(68+1632*u),round(1034+918*v)
        for color,width in [((15,22,29),4),((201,211,219),2)]:
            pen.line([(2140,f),(elbow,f),(p,q)],fill=color,width=width,joint="curve")
            pen.ellipse((p-8,q-8,p+8,q+8),outline=color,width=width)
    leader(1118,1150,"IR filter","红外截止片","位于感光面前方",704,.214,.287)
    leader(1383,1414,"Aperture stop","固定光阑",f"孔径   {2*solids['bore_radius']:.2f} mm",1230,.567,.32)
    leader(1662,1692,"Front element","前组镜片","双面非球面",1456,.688,.704)
    for j,(n,a,b) in enumerate([(None,"跑道实拍","Mixkit   /   32799"),(8,"感光面上的倒像","上下、左右同时反转"),(10,"主摄排线","影像板与主控板分层连接")]):
        x=68+j*728
        if n is None:
            pic=Image.open(WORK/"glass01"/"field32799.png").convert("RGB")
            frame.paste(extract(pic,(pic.width*.5,pic.height*.5),pic.height,(712,404)),(x,1972))
        else:shot(n,(x,1972,712,404))
        text(x+4,2395,a,43)
        text(x+4,2452,b,36,"cn",SILVER)
    panels(2530,(5,"A350   /   影像处理",f"传感器排线   {flex['Image']['terminals']} 触点   /   4 路 RAW10"),
        (6,"X5   /   视觉计算",f"板间排线   {flex['Bridge']['terminals']} 触点   /   压缩预览流"))
    pen.line([(68,3268),(2236,3268)],fill=(85,89,94),width=2)
    out=ROOT/"deliveries/modules/06-optics.jpg"
    text(68,3304,f"镜片最小名义间距   {gap:.3f} mm",34,"cn",STEEL)
    text(2236,3304,"镜组、排线与板上布局为工程推演   /   倒像为实拍素材映射",34,"cn",SILVER,True)
    frame.save(out,quality=97,subsampling=0)
    with Image.open(out) as im:
        im.resize((1152,1692),Image.Resampling.LANCZOS).save(src/"gimbal_optics.jpg",quality=96)
        print(out,im.size)

if __name__=="__main__":create()
