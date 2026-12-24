from pack_comparison import ROOT,WORK,extract,Image,ImageDraw,AA,SILVER,STEEL,CHALK,line,framed
from assembly_layout import *
from PIL import ImageOps

PLATES=AS_BUILT/"align08"
SECTIONS=AS_BUILT/"sections08"
OFFICIAL=ROOT/"reference/official/Ep0-CN.mp4"
PHONE=ROOT/"deliveries/video1_preview/whole08.jpg"
REF=ROOT/"reference/user_images_20261212"
TILE=(17,23,29)
CANVAS=(2304,5140)

class Sheet:
    def __init__(self,pack="cast05",shot="front"):
        self.parts=get(PANEL)
        self.ps={v["id"]:v for v in self.parts["parts"]}
        self.images=AS_BUILT/pack
        self.movie=shot
        self.layout=get(STAGE/"layout.json")
        self.files={}
        self.frame=Image.new("RGB",CANVAS,TILE)
        self.ink=ImageDraw.Draw(self.frame)
        self.boxes=[]
        self.fg=[]
        self.new=get(AS_BUILT/"publication.json")
        assert self.new["web/assets/models/parts_manifest.json"]["sha"]==sha(PANEL)==self.layout["source"]
        assert self.parts["part_count"]==len(self.ps)
        self.take=sha(ROOT/"cad/assembly_take.py")
        audit=get(STAGE/"release_audit.json")
        if audit["source"]!=sha(PANEL) or audit["take"]!=self.take or audit["schedule"]!=sha(STAGE/"layout.json"):raise ValueError("release mismatch")
    def check(self,pad,overlay):
        x,y,u,v=pad
        if x<0 or y<0 or u>self.frame.width or v>self.frame.height:raise ValueError(("out of view",pad))
        for ba in self.fg if overlay else self.boxes:
            a,b,c,d=ba
            if min(u,c)>max(a,x) and min(v,d)>max(b,y):raise ValueError(("overlap",pad,ba))
        self.boxes.append(pad)
        if overlay:self.fg.append(pad)
    def put(self,x,y,src,right=False):
        art=src.resize((src.width//AA,src.height//AA),Image.Resampling.LANCZOS)
        x=int(x-art.width*right)
        box=(x,y,x+art.width,y+art.height)
        self.check(box,True)
        self.frame.paste(art,(int(x),y),art)
        return box
    def text(self,x,y,msg,n=42,role="cb",shade=CHALK,right=False):
        return self.put(x,y,line(msg,role,n,shade),right)
    def title(self,y,msg,attr):
        self.text(68,y,msg,49)
        self.text(2236,y+7,attr,38,"cn",SILVER,True)
    def read(self,src):
        self.files[str(src.relative_to(ROOT))]=sha(src)
        return ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    def tile(self,im,rect,center=None,size=None):
        x,y,w,h=rect
        u,v=center or (im.width*.5,im.height*.5)
        extent=size if size else min(im.width*h/w,im.height)
        bounds=(u-w/h*extent/2,v-extent/2,u+w/h*extent/2,v+extent/2)
        if min(*bounds[:2],im.width-bounds[2],im.height-bounds[3])<-.01:raise ValueError(("crop",im.size,bounds))
        self.frame.paste(extract(im,(u,v),extent,(w,h)),(x,y))
        self.check((x,y,x+w,y+h),False)
    def original(self):
        cap=cv2.VideoCapture(str(OFFICIAL))
        if abs(cap.get(5)-60000/1001)>.01:raise ValueError(cap.get(5))
        cap.set(1,148)
        ok,mat=cap.read()
        if not ok or abs(cap.get(1)-149)>.1:raise ValueError("video reference")
        cap.release()
        self.files[str(OFFICIAL.relative_to(ROOT))]=sha(OFFICIAL)
        air=Image.fromarray(cv2.cvtColor(mat,cv2.COLOR_BGR2RGB))
        a=self.put(68,46,framed("Inside *Beni*"))
        self.text(a[2]+40,60,"整机结构",68)
        self.text(2236,78,"BENI   /   08",43,"bold",STEEL,True)
        self.title(177,"外形对照","上排   实拍与商品图       /       下排   同方向渲染")
        h,w=648,712
        top=255
        body=top+h+12
        self.tile(air,(68,top,w,h),(945.,539.),766.)
        self.tile(self.read(REF/"user_img_06.jpg"),(796,top,w,h),(1130.,1568.),1637.)
        self.tile(self.read(REF/"rear_mount.jpg"),(1524,top,w,h),(500.,737.),901.)
        for i,(name,variant,caption,sub) in enumerate([
            ("grass","offroad","前视   /   越野轮","Mondo  EP0     00:02.47"),
            ("profile","offroad","侧视   /   越野轮","商品图     双斜捏片"),
            ("tail","standard","后视   /   标准轮","实机参考     上方另装支架")]):
            x=68+728*i
            path=PLATES/(name+".png")
            stamp=get(PLATES/(variant+".json"))[name]
            if stamp["hash"]!=sha(path) or stamp["manifest"]!=sha(PANEL) or max(abs(v) for v in stamp["ground"].values())>.001:raise ValueError(name)
            left,t,right,b=stamp["box"]
            u,v=(left+right)*.5,(t+b)*.5
            photo=self.read(path)
            extent=(b-t)/(.84 if name=="profile" else .822)
            v=max(extent*.5,min(photo.height-extent*.5,v))
            self.tile(photo,(x,body,w,h),(u,v),extent)
            self.text(x+2,body+h+26,caption,45)
            self.text(x+2,body+h+88,sub,37,"cn",SILVER)
        self.ink.line((68,1726,2236,1726),fill=(70,81,87),width=2)
    def interior(self):
        checks=get(SECTIONS/"planes.json")
        for n,d in checks.items():
            f=AS_BUILT/"cutaway"/n
            if sha(f/"section.json")!=d["hash"] or d["hash"]!=get(f/"verified.json")["sha"]:raise ValueError(n)
            if get(f/"section.json")["manifest"]!=sha(PANEL):raise ValueError(n)
        self.title(3097,"纵剖与局部放大","主摄与颈轴     /     电池、配电与驱动")
        for tag,rect,fill in [("cross",(68,3176,1000,1184),.989),("upper",(1084,3176,1152,584),1.),("center",(1084,3776,1152,584),1.)]:
            src=self.read(SECTIONS/(tag+".png"))
            self.tile(src,rect,size=min(src.height,src.width*rect[3]/rect[2])*fill)
        self.title(4413,"关节剖视","髋部驱动     /     膝部减速     /     轮端直驱")
        driver=self.ps["Hip_Pinion_Right"]["detail"]["count"]
        pulley=self.ps["Hip_Driven_Pulley_Right"]["detail"]["count"]
        inside=[q["detail"] for k,q in self.ps.items() if k.startswith("Knee_Planet") and k.endswith("_Right") and "teeth" in q["detail"]]
        winding=self.ps["Wheel_Hub_Motor_Core_Right"]["detail"]
        for i,(tag,name,feature) in enumerate([
            ("transmission","髋部同步带",f"{driver} 齿  /  {pulley} 齿"),
            ("planet","膝部行星轮",f"{len(inside)} 颗行星轮   ·   单轮 {inside[0]['teeth']} 齿"),
            ("hub","轮毂电机",f"单线圈 {winding['turns']} 匝")]):
            x=68+i*728
            src=self.read(SECTIONS/(tag+".png"))
            self.tile(src,(x,4493,712,397))
            self.text(x+2,4912,name,46)
            self.text(x+2,4976,feature,38,"cn",SILVER)
        self.ink.line((68,5050,2236,5050),fill=(70,81,87),width=2)
        self.text(68,5076,"内部布线与传动参数为工程推演。参考图为浅色胎，模型采用炭黑色胎面。",36,"cn",SILVER)
    def pair(self):
        stamp=get(PLATES/"standard.json")["key"]
        manifest=sha(PANEL)
        if stamp["hash"]!=sha(PLATES/"key.png") or stamp["manifest"]!=manifest or max(abs(v) for v in stamp["ground"].values())>.001:raise ValueError("hero assembly")
        image=self.images/"detail.png"
        take=get(self.images/"stills.json")["detail"]
        if take["hash"]!=sha(image) or take["source"]!=manifest or take["take"]!=self.take or take["schedule"]!=sha(STAGE/"layout.json"):raise ValueError("battery")
        before=self.frame
        shift=806
        y=1740
        def raised(b):
            x0,y0,x1,y1=b
            if y0<y:
                assert y1<y
                return b
            return x0,y0+shift,x1,y1+shift
        self.fg=[raised(b) for b in self.fg]
        self.boxes=[raised(b) for b in self.boxes]
        self.frame=Image.new("RGB",(before.width,before.height+shift),TILE)
        self.ink=ImageDraw.Draw(self.frame)
        self.frame.paste(before.crop((0,0,before.width,y)),(0,0))
        self.frame.paste(before.crop((0,y,before.width,before.height)),(0,y+shift))
        self.title(1766,"标准轮装配","整机闭壳     /     电池与背盖移开后露出配电板")
        self.tile(self.read(PLATES/"key.png"),(68,1840,936,684))
        self.tile(self.read(image),(1020,1840,1216,684))
    def finish(self):
        self.original()
        self.spread()
        self.interior()
        self.pair()
        out=STAGE/"assembly_plate.jpg"
        self.frame.save(out,quality=96,subsampling=0)
        for w in (480,1000):
            h=round(w/self.frame.width*self.frame.height)
            self.frame.resize((w,h),Image.Resampling.LANCZOS).save(PHONE.with_name("strip08_"+str(w)+".jpg"),quality=94)
        dump(out.with_suffix(".json"),dict(assets=self.files,assembly=sha(PANEL),size=self.frame.size,view=self.movie,digest=sha(out),labels=self.fg))
        print(out,self.frame.size,len(self.files),flush=True)
    def spread(self):
        md=self.parts["variants"]["standard"]
        self.title(1766,"整机分层","标准轮方案    "+f'{md["members"]:,} 个建模对象     /     '+str(self.parts["board_count"])+" 块电路板")
        name=self.movie
        src=self.images/(name+".png")
        data=get(self.images/"stills.json")[name]
        if data["hash"]!=sha(src) or data["source"]!=sha(PANEL) or data["take"]!=self.take or data["schedule"]!=sha(STAGE/"layout.json"):raise ValueError("staging")
        w,h=2168,1219
        x,y=68,1840
        self.tile(self.read(src),(x,y,w,h))
        v=View(**data["position"]["view"])
        plan=Plan(tuple(self.layout["spacing"]))
        pts=plan.apply(1.)
        def loc(k,dx=0.,dy=0.):
            center=pts[k].mean(0)
            p=v.project(center)
            return round(x+p[0]/1920.*w+dx),round(y+p[1]/1080.*h+dy)
        def call(px,py,top,main,detail,hit,length=336,right=False):
            x1=px-length if right else px
            x2=px if right else px+length
            self.text(px,py,top,42,"bold",CHALK,right)
            self.text(px,py+59,main,45,"cb",CHALK,right)
            self.text(px,py+121,detail,37,"cn",STEEL,right)
            y2=py+193
            start=x1 if right else x2
            targetx,targety=hit
            self.ink.line((x1,y2,x2,y2),fill=(196,205,210),width=3)
            self.ink.line((start,y2,targetx,targety),fill=(196,205,210),width=3)
            self.ink.ellipse((targetx-7,targety-7,targetx+7,targety+7),fill=(22,28,34),outline=(242,242,240),width=3)
        cells=[r["detail"]["size"] for k,r in self.ps.items() if k.startswith("Cell_") and k.endswith("_Wrap")]
        assert len(set(cells))==1
        call(132,1922,"Battery pack","电池模组",f"{len(cells)} × {cells[0]}",loc("Battery_Pack_Housing"),344)
        call(2173,1990,"Gimbal","头部云台","偏航  ±270°",loc("Head_Yaw_Rim"),335,True)
        call(1060,2783,"Wheel leg","轮腿总成","标准轮   Ø80 mm",loc("Thigh_Hip_Cup_Right"),350,True)
if __name__=="__main__":
    Sheet(*sys.argv[1:]).finish()
