import argparse,time,hashlib
from field_sound import *
from location_mix import END,sound,check
import subprocess

SHOTS=STORY/"shots"
PLATE=STORY/"source"
OUT=ROOT/"deliveries/modules/06-head.mp4"
SAMPLE=[0,18,33,55,82,99,110,125,142,154,175,193,216,222,244,256,277,296,324,338,367,391,428,450,479,512,531,548,562,588,602,627,657,677,698,719,737,752,774,811,839,855]
def zoom(a,w,h,scale=1.,anchor=(.5,.5)):
    sy,sx=a.shape[:2]
    g=scale*max(w/sx,h/sy)
    return cv2.warpAffine(a,np.array([[g,0.,(w-sx*g)*anchor[0]],[0.,g,(h-sy*g)*anchor[1]]]),(w,h),flags=cv2.INTER_CUBIC)
def mask_plate(img,l=760,dark=.941):
    scale,shift=grade(l,dark)
    area=img[:,:l]
    cv2.multiply(area,scale,dst=area,dtype=cv2.CV_8U)
    cv2.add(area,shift,dst=area)
@lru_cache(12)
def grade(l,dark):
    x=smooth((l-np.arange(l))/(.64*l))*dark
    scale=np.repeat((1.-x[:,None]).astype(np.float32),3,axis=1)
    shift=(x[:,None]*np.array([28.,22.,17.])).round().astype(np.uint8)
    return np.tile(scale[None,:,:],(H,1,1)),np.tile(shift[None,:,:],(H,1,1))
def front(f):
    img=still(PLATE/f"{f:04}.png")
    fade=smooth(np.linspace(-.6,1.,img.shape[0],dtype=np.float32))[:,None,None]
    img=np.uint8(img*(1.-.64*fade))
    h=Text(f,img)
    a=envelope(f,155,185,3,4)
    h.top("In *sight*","跑者入画",a,79,797,81,62)
    return h.result()
@lru_cache(10)
def film(job,key):return still(WORK/job/"film"/f"{key:04}.png")
@lru_cache(1)
def incoming():
    rays=np.load(WORK/"lens05"/"rays.npz")
    cam=View(-90.,0.,(49.51,0.,68.75),16.16,960.,540.,226.)
    strips=[]
    for idx,t in enumerate((0.,.181818,.363636)):
        for v in (0.,.579,-.579):
            score=(rays["t"]-t)**2+(rays["p"]-v)**2+rays["q"]**2
            j=int(np.argmin(score))
            if not rays["admit"][j] or score[j]>.00001:raise ArithmeticError(("chief",j))
            for flip in ([1.] if not idx else [1.,-1.]):
                rows=rays["path"][j].copy()
                a=rows[:,0]
                b=68.75+rows[:,1]*flip
                xy=np.asarray([cam.project((x,-.024,z)) for x,z in zip(a,b)])[::-1]
                uv=(xy/[1920.,1080.]-.5)*1.005+.5
                span=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(uv,axis=0),axis=1))]
                strips.append((idx,uv,span/span[-1]))
    return strips
def lightpaths(pic,i):
    weight=np.zeros(pic.shape[:2],np.uint8)
    wh=np.array([pic.shape[1],pic.shape[0]])
    for order,uv,span in incoming():
        start=281+order*3
        v=ease(i,start,start+30)
        w=np.minimum(v,span)
        points=np.column_stack([np.interp(w,span,uv[:,axis]) for axis in (0,1)])*wh
        if points[-1,0]>=wh[0]:continue
        cv2.polylines(weight,[np.rint(points*16).astype(np.int32)],False,255,2,cv2.LINE_AA,4)
    if i>=329:return pic
    opacity=(1.-ease(i,315,329))*.31
    light=cv2.GaussianBlur(weight,(7,7),.89)
    return cv2.addWeighted(pic,1.,cv2.cvtColor(light,cv2.COLOR_GRAY2BGR),opacity,0.)
def plate(f):
    img=blank()
    if f<331:
        x,y,w,h=592,138,1278,719
        selected=7
        p=lightpaths(zoom(film("lens05",selected),w,h,1.005),f)
        blend(img,p,x,y,w,h)
        cut=Text(f,img)
        a=envelope(f,281,331,4,4)
        cut.top("Light *path*","镜内光路",a,78,153)
        cut.block("FOCUS","焦平面","588 nm",79,621,ease(f,287,296)*a,(x+w*.189,y+h*.493))
        cut.t("几何光学推演",79,972,"cn",32,a)
    elif f<371:
        x,y,w,h=612,153,1272,716
        p=zoom(film("lens05",8),w,h)
        view=View(0.,0.,(40.461,0.,68.75),12.11,960.,540.,123.)
        left,top=view.project((40.462,-4.92206,68.75+3.71548*.75))
        right,bot=view.project((40.462,4.92206,68.75-3.71548*.75))
        ux,vx=np.rint([w*left/W,w*right/W]).astype(int)
        uy,vy=np.rint([h*top/H,h*bot/H]).astype(int)
        detail=still(PLATE/f"{f:04}.png")
        tile=np.uint8(cv2.resize(detail,(vx-ux,vy-uy),interpolation=cv2.INTER_AREA)*.872+8.)
        p[uy:vy,ux:vx]=tile
        blend(img,p,x,y,w,h)
        cut=Text(f,img)
        a=envelope(f,330,371,4,4)
        cut.top("Real *image*","倒立实像",a)
        cut.block("CMOS","图像传感器","1/1.3″   ·   4K60",77,628,ease(f,331,338)*a,(x+ux+19,y+vy-37))
        cut.t("感光与读出模拟",79,972,"cn",32,a)
    elif f<447:
        isp=f<409
        key=5 if isp else 6
        start,end=(371,409) if isp else (409,447)
        t=ease(f,start-5,end+2)
        p=zoom(film("lens05",key),1564,880,1.001+t*.048)
        blend(img,p,343,83,1564,880,35)
        mask_plate(img,943,.983)
        cut=Text(f,img)
        a=envelope(f,start-1,end,4,4)
        cut.top("Image *processor*" if isp else "Subject *tracking*","影像处理" if isp else "目标跟踪",a,78,111,81,64)
        u,v=(.51,.69) if isp else (.505,.658)
        pos=(343+1564*(.5+(u-.5)*(1.001+t*.048)),83+880*(.5+(v-.5)*(1.001+t*.048)))
        cut.block("A350   /   ISP" if isp else "HORIZON X5","影像处理器" if isp else "地平线主控","RAW10   ·   4 LANES" if isp else "10 TOPS",78,658,ease(f,start,start+5)*a,pos)
        cut.t("器件布局与链路推演",78,972,"cn",32,a)
    elif f<683:
        for side,k in enumerate([2,3]):
            x=56+side*924
            y=288
            pp=zoom(film("ears03",k),886,499,1.003+.056*ease(f,647,687),(.51,.56))
            blend(img,pp,x,y,886,499)
        cut=Text(f,img)
        a=envelope(f,647,683,4,4)
        cut.write(heading("At the *diaphragm*",78),56,85,a,key="section")
        cut.t("从声孔到振膜",583,95,"cb",62,a,CHALK)
        for side,words in enumerate([("SOUND PORT","导声通道","7.88 mm"),("MEMS","感压振膜","T5838")]):
            x=56+side*924
            cut.block(*words,x,851,ease(f,650,655)*a,scale=.91)
    else:raise ValueError("insert")
    return cut.result()

def annotate(f,src,meta):
    img=cv2.resize(src,(W,H),interpolation=cv2.INTER_CUBIC)
    view=View(**meta["view"])
    if f<72:
        mask_plate(img,686,.41)
        h=Text(f,img)
        a=envelope(f,-1,72,5,4)
        h.t("BENI    /    06",79,83,"mono",31,a,DULL)
        h.top("The *gimbal*","头部云台",a,78,167,88,67)
        h.block("YAW","水平旋转","±270°   ·   5 rad/s",79,761,ease(f,14,26)*a)
    elif f<156:
        mask_plate(img,757,.91)
        h=Text(f,img)
        a=envelope(f,71,156,5,4)
        h.top("Card *slot*","存储卡槽",a,78,136,86,65)
        k=ease(f,117,143)
        rot=math.radians(16.*ease(f,131,155))
        offset=ease(f,131,155)
        x=-36.7-4.99*math.cos(rot)-16.2*k-5.2*offset
        z=72.28-4.99*math.sin(rot)+.09*offset
        tip=view.project((x,2.-.3*offset,z)) if f>=124 else view.project((-45.,.1,72.1))
        d=envelope(f,73,97,4,5) if f<=100 else envelope(f,123,156,5,4)
        h.block("microSD","可拆存储卡" if f>100 else "独立卡盖","1 TB MAX",78,685,d,tip)
    elif f<219:
        mask_plate(img,699,.84)
        h=Text(f,img)
        a=envelope(f,184,219,5,4)
        h.top("Main *camera*","主摄影像",a,79,104,79,61)
        h.block("WIDE ANGLE","对角视场","155°",79,687,ease(f,197,202)*a,view.project((55.6,-2.46,68.61)))
    elif f<282:
        mask_plate(img,676,.53)
        h=Text(f,img)
        a=envelope(f,218,282,5,5)
        h.top("Seven *elements*","镜组拆解",a,77,107,78,64)
        h.block("LENS GROUP","非球面镜片","7 枚   ·   14 面",78,762,ease(f,227,240)*a,view.project((50.2+(5.*4.06+1.11)*meta["slide"],-.56,64.43)))
        h.t("光学结构推演",78,970,"cn",30,a)
    elif f<648:
        h=Text(f,img)
        a=envelope(f,590,648,5,4)
        h.top("Microphone","麦克风拆解",a,77,115,82,63)
        h.block("ACOUSTIC MESH","声学阻尼网","Ø 3.38 mm",78,663,ease(f,602,617)*a,view.project((21.49,26.62,96.919+2.045*meta["slide"])))
        h.t("器件与固定方式推演",78,970,"cn",30,a)
    elif f<721:
        h=Text(f,img)
        a=envelope(f,682,721,5,4)
        h.top("Talk *back*","对讲外放",a,77,104,82,64)
        h.block("SPEAKER","底部扬声器","1 W   ·   8 Ω",78,663,ease(f,686,693)*a,view.project((33.56,-3.,58.56-1.64*meta["slide"])))
        h.t("内部结构推演",78,970,"cn",30,a)
    elif f<791:
        h=Text(f,img)
        a=envelope(f,720,791,4,5)
        h.top("Follow *through*","偏航跟踪",a,77,118,81,64)
        h.block("OUTER ROTOR","外转子电机","12 槽   ·   14 极",78,650,ease(f,723,731)*a,view.project((16.71,-8.95,56.3)))
        h.t("电机结构推演",78,970,"cn",30,a)
    else:
        h=Text(f,img)
        a=envelope(f,790,863,8,9)
        h.write(heading("Beni",84),79,70,a,key="Beni")
        h.t("GIMBAL    /    06",1825,92,"mono",30,a,DULL,True)
    return h.result()
def draw(f):
    if 156<=f<185:return front(f)
    if 282<=f<447 or 648<=f<683:return plate(f)
    if DATE0<=f<DATE0+6*SIZE:return still(STORY/"hearing"/f"{f:04}.png"),{}
    idx=251 if 252<=f<265 else f
    folder=STORY/"chamber" if 591<=f<648 or 683<=f<721 else STORY/"rotor" if 721<=f<791 else SHOTS
    view=read(folder/f"{idx:04}.json")
    return annotate(f,still(folder/f"{idx:04}.png"),view)
def test(indices):
    cv2.setNumThreads(2)
    path=STORY/"test"
    path.mkdir(exist_ok=True)
    for f in indices:
        frame,data=draw(f)
        cv2.imwrite(str(path/f"{f:04}.png"),frame,[cv2.IMWRITE_PNG_COMPRESSION,2])
        if not data:continue
        print(f,len(data["boxes"]),flush=True)
if __name__=="__main__":test([int(k) for k in sys.argv[1:]])
