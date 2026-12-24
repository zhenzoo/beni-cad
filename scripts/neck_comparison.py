from pack_comparison import ROOT,WORK,extract,strip,Image,ImageDraw,AA,SILVER,STEEL,CHALK,line,framed,json
import hashlib

def create(job="neckcut01",folder="film"):
    src=ROOT/"deliveries/video1_preview"
    def load(tag,name):
        return json.loads((WORK/tag/(name+".json")).read_text("utf8"))
    turn=load("yw03","angle")
    wire=load("clock01","review")
    fit=load("clock01","fit")
    native=load("clock01","native_fit")
    phase=load("swind01","details")["motor"]
    sections=load(job,"section")
    circuit=load("yw03","commutation")
    roll=wire["roll"]
    pins=wire["pins"]
    files={k:hashlib.sha256((WORK/k/"assembly.FCStd").read_bytes()).hexdigest() for k in fit["digests"]}
    for batch in (fit["digests"],native["digests"],sections["sha"],pins["digests"]):
        for name,sha in batch.items():
            if files[name]!=sha:raise ValueError(name)
    if fit["unknown"] or fit["unresolved"] or fit["invalid"] or native["untested"]:raise AssertionError("geometry")
    if {tuple(t[:2]) for t in fit["hits"]}!={(t["a"],t["b"]) for t in native["checks"] if t["native_mm3"]<=1.e-6}:raise AssertionError("interference")
    if turn["states"]["beyond_manual"]!="unsat" or pins["contacts"]!=60:raise ValueError("wiring")
    if not (roll["min_separation_screen_mm"]>.09 and wire["proof"]["large_bundle"]=="sat"):raise ValueError("spiral")
    for name in ["Yaw","Encoder"]:
        net=circuit["connectivity"][name]
        if net["reachable"]!=net["islands"]:raise ValueError(name)
    count=phase["wire"]["turns"]*phase["wire"]["layers"]
    deg=turn["manual"]
    frame=Image.new("RGB",(2304,3660),(17,23,29))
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
    m=put(65,47,framed("Yaw *drive*"))
    text(m[2]+46,60,"偏航驱动",68)
    text(2236,80,"BENI   /   06",43,"bold",STEEL,True)
    shot(0,(68,174,2168,1220))
    boxes.pop()
    def leader(x,y,u,v,elbow,z,labels,right=False):
        padding=-2 if right else 2
        a=text(x+padding,y,labels[0],45,"bold",CHALK,right)
        text(x+padding,y+65,labels[1],42,"cb",CHALK,right)
        text(x+padding,y+126,labels[2],36,"cn",SILVER,right)
        p,q=(round(68+2168*u),round(174+1220*v))
        route=[(x,z),(elbow,z),(p,q)]
        for color,width in [((27,30,32),4),((210,217,215),2)]:
            pen.line(route,fill=color,width=width,joint="curve")
            pen.ellipse((p-8,q-8,p+8,q+8),outline=color,width=width)
    leader(120,295,.4235,.248,648,483,("Bearings","双轴承支撑","2 × 6704ZZ"))
    leader(120,956,.401,.808,575,1141,("Driver board","偏航驱动板","8 层   /   DRV8313"))
    leader(2184,321,.602,.372,1641,511,("Coiled flex","跨轴卷绕排线",f"{pins['contacts']} 路   /   厚 {roll['thickness_mm']:.2f} mm"),True)
    leader(2184,969,.694,.535,1800,928,("Hall board","霍尔检测板","3 × DRV5013"),True)
    def panels(top,a,b):
        for x,(n,title,spec) in zip([68,1160],[a,b]):
            shot(n,(x,top,1076,610),(.5,.5),.983)
            text(x+4,top+630,title,45)
            text(x+4,top+689,spec,36,"cn",SILVER)
    panels(1414,(6,"穿轴供电","独立电源线对   /   螺旋排线绕外圈"),
        (7,"三相绕组",f"{phase['slot_count']} 槽   /   每槽 {count} 匝   /   转子气隙 {turn['angular_gap_mm']:.3f} mm"))
    panels(2184,(4,"三相驱动","DRV8313   /   RHH · 36 引脚"),
        (5,"换相控制","MSP430G2353   /   PW · 20 引脚"))
    row(2955,"排线收放",f"旋转段长度   {roll['base_length_mm']:.1f} mm     /     {roll['poses']:,} 个姿态最小径向间距   {roll['min_separation_screen_mm']:.3f} mm")
    for x,n,label in zip([68,796,1524],[11,12,13],[f"−{deg:.0f}°","0°",f"+{deg:.0f}°"]):
        shot(n,(x,3030,712,404),(.5,.5),.996)
        text(x+5,3454,label,51,"bold")
    pen.line([(68,3536),(2235,3536)],fill=(73,79,86),width=2)
    text(68,3574,f"云台水平转速上限   {turn['peak_speed']:.1f} rad/s",34,"cn",STEEL)
    text(2236,3574,"内部为工程推演，原厂电路、弯折寿命与信号完整性待核",34,"cn",SILVER,True)
    out=ROOT/"deliveries/modules/06-yaw.jpg"
    frame.save(out,quality=97,subsampling=0)
    with Image.open(out) as im:
        im.resize((1152,1830),Image.Resampling.LANCZOS).save(src/"gimbal_motor.jpg",quality=96)
        print(out,im.size)
if __name__=="__main__":create()
