from __future__ import annotations
from episode import *
from profiles import (SHELL,EXTRA,CARRIER,PHOTOS,SOURCE,NAMES,L1,L2,get_data,measure,map_points)
from exhibits import source_image,crop

STAGES=((0,"scale","Two *pivots","给拆机照定标"),
        (15.5,"holdout","A second *view","换张图再量一次"),
        (25.5,"residual","Signed *distance","哪里收，哪里补"),
        (39.,"loft","Nine *corners","九处圆角，两道截面"),
        (49.5,"wall","Thin *walls","切出内腔"),
        (61.5,"proportion","The *profile","它到底薄了多少？"),
        (72.,"first","First *fit","第一轮，曲柄顶壳"),
        (85.,"second","Relief *cut","第二轮，给转轴让位"),
        (94.,"third","Solid *checks","第三轮，逐对求交"),
        (101.,"fourth","Draft *angle","第四轮，拔模又撞了"),
        (118.5,"fifth","Local *clearance","第五轮，给叉耳让位"),
        (129.,"trend","Two *tests","外形和装配分开判"),
        (139.5,"reject","A false *fit","故意让检修盖错位"),
        (151.,"render","Pixel *motion","渲染后，还动了吗？"),
        (165.,"return","Back *in place","把外盖装回轮腿"))
END=173.


def simplified(pts):
    return cv2.approxPolyDP(pts,.15,True)[:,0,:]


def cursor(p,q,a,clr):
    x,y=q
    p.line(x-17,y,x+17,y,INK,a,4.6)
    p.line(x,y-17,x,y+17,INK,a,4.6)
    p.line(x-17,y,x+17,y,clr,a,2.)
    p.line(x,y-17,x,y+17,clr,a,2.)
    p.rings(x,y,a,clr,11.)


def bullet(p,y,title,value,c=PAPER,k=1.):
    p.text(title,80,y,28,SOFT,a=k,width=198)
    p.text(value,651,y-1,31,c,"cb",a=k,width=362,align=1.)


def knots(p,pts,k,color=CYAN,rad=4.):
    count=len(pts)
    v=k*(count+1)
    for j,q in enumerate(pts):
        if j>=v:
            return
        r=ease(v-j)
        if j>0:
            tip=pts[j-1]+r*(q-pts[j-1])
            p.line(*pts[j-1],*tip,INK,.54,3.1)
            p.line(*pts[j-1],*tip,color,.94,1.55)
        p.dot(*q,rad+1.4,INK,r)
        p.dot(*q,rad,color,r)
    p.line(*pts[-1],*pts[0],color,ease(v-count),1.6)


class Film(Episode):
    key="A02"
    name="thigh-profile"
    opener=("Photo *to solid","轮腿外形重建")
    closing=("Shape *and fit","一条腿，两把尺")
    runtime=END
    stops=(4.7,9.2,14.,18.9,23.7,29.,34.7,38.,42.8,47.4,52.,56.,60.,65.,69.8,74.,78.7,82.,88.,92.,97.8,
           104.,108.7,114.6,119.7,124.9,131.4,137.,141.7,145.3,149.6,153.8,157.,162.5,166.,170.9)
    phases=tuple(v[1] for v in STAGES)
    cues=(("focus",0.),*((k,5.5+t) for k,t in (
          ("glass",1.35),("tap",3.32),("tap",5.25),("row",8.1),("air",10.),
          ("row",13.41),("glass",16.5),("soft",18.),("tap",21.28),("ok",23.8),
          ("air",25.9),("row",29.1),("tap",32.),("tap",35.6),("rise",39.4),("row",42.3),
          ("servo",45.7),("seat",47.9),("air",50.3),("tap",52.5),("tap",56.5),
          ("servo",59.1),("glass",62.5),("row",64.5),("row",66.15),("row",68.),
          ("soft",72.3),("servo",73.4),("fail",77.45),("contact",80.7),
          ("row",85.6),("servo",87.65),("ok",90.),("tap",95.),("ok",98.6),
          ("rise",101.5),("fail",104.6),("tap",108.8),("tap",114.35),("air",119.2),
          ("seat",122.65),("ok",125.1),("glass",129.7),("pulse",134.6),("soft",140.1),
          ("contact",143.3),("fail",144.8),("seat",147.6),("ok",148.4),("glass",152.),
          ("servo",155.3),("ok",159.),("seat",163.5),("air",166.2),("rise",173.25))))

    @staticmethod
    def register(g):
        measure(g)

    def prepare(self):
        g=self.g
        self.obs,contours,self.history,d,self.vars,self.pose=g.testcase
        self.sources=[*SOURCE,*get_data()]
        self.pics={k:source_image(v) for k,v in PHOTOS.items()}
        self.proofs=[source_image(p) for p in get_data()[1:]]
        self.lines=[simplified(c) for c in contours]
        self.points=np.array(self.obs["bench"]["section_xz_mm"])
        self.corner=np.array(self.vars["HOOD"])
        self.data=d
        self.reg=d["projection"]
        self.distance=self.reg["bench"]["signed_mm"]
        self.maxid=int(np.argmax(abs(self.distance[0])))
        self.minid=int(np.argmin(self.distance[0]))
        self.peaks=[]
        for j in (self.maxid,self.minid):
            v=contours[0]
            self.peaks.append(v[np.linalg.norm(v-self.points[j],axis=1).argmin()])
        self.clash=d["volumes_mm3"]
        self.sites=d["sites"]
        self.cad=self.ref["cad"]
        self.preview=self.ref["preview"]
        self.vol=self.cad["measured"]["volumes_mm3"]
        self.frames=self.preview["measured"]
        self.move=float(self.frames["travel_mm"][1])
        self.negative=self.cad["negative"]
        self.fixed=float(self.cad["measured"]["interface_mm3"])
        self.receipt=dict(replay=d,controls=self.cad,blender=self.preview,scale_source="Open-Beni",
            scope="Two registered silhouettes, local part volumes and a two-frame lid test. No factory metrology.")
        for view,data in self.reg.items():
            result=self.ref["profile"]["measured"][view]
            for i,which in ((0,"prior"),(-1,"new")):
                ensure(np.allclose(data["signed_mm"][i],result[which]["residuals_mm"],atol=.001),view)
        ensure(self.maxid==12 and self.distance[0,self.minid]<0 and abs(self.distance[-1,self.maxid])<.1,"signed loss")
        ensure(abs(d["offset_mm3"]-self.negative["intersection_mm3"])<1.e-4,"hatch confirmation")
        ensure(self.negative["intersection_mm3"]>1. and self.fixed<1.e-5 and min(self.frames["shift_px"])>30,"visible test")
        self.hero=g.named(*NAMES)
        self.valid=g.named(*["cad_p"+str(i) for i in range(9)])
        self.lid=g.named("cad_p2")
        self.view_lid=g.named("cad_p2","cad_p3")
        self.grow=[g.named("cad_"+s) for s in ("loft","wall135","wall155")]
        self.strike1=g.starts("fault_1_")
        self.strike4=g.starts("fault_4_")
        self.inset=g.named(*["1_"+n for n in EXTRA])
        self.plates=[g.named(*[f"{j}_{key}" for key in self.history[str(j)]["ids"] if key not in EXTRA and key!=CARRIER]) for j in range(6)]
        self.outside=[g.named(f"{j}_{SHELL}") for j in range(6)]
        self.frameset=[g.named(f"{j}_{CARRIER}") if j else None for j in range(6)]
        self.delta=np.subtract(d["revised_mm"],d["original_mm"])
        self.sample=self.reg["bench"]["mean_mm"]
        self.conclusion=(("拆机图 18 点平均偏差，含髋盖",f"{self.sample[0]:.2f} → {self.sample[5]:.2f} mm",GOLD),
                         ("左侧内架与外罩的相交体积",f"{self.clash['4'][0]:.3f} → 0 mm³",MINT),
                         ("还需要实物确认","壁厚、卡扣和制造公差"))
        self.setup()

    def world(self,x,y,z):
        return map_points(self.pose,np.array([x,y,z]))

    def setup(self):
        def cam(x,y,z,span,az,el,cx=.664,cy=.508,lens=83.,roll=0.):
            return Cam(tuple(self.world(x,y,z)),span,az,el,cx,cy,lens,roll)
        self.path=((0.,HOME),(5.8,cam(-29,15,6,374,68,7,.667,.497,72.)),
           (14.7,cam(-30,21,5,282,87,2,.667,.51)),
           (23.9,cam(-30,21,6,281,98,-3,.67,.49)),
           (29.,cam(-31,23,5,219,90,0,.67,.51,152.)),
           (38.,cam(-31,23,5,220,90,0,.67,.51,152.)),
           (43.,cam(-30,24,6,244,124,15,.658,.5)),
           (46.5,cam(-30,24,6,241,174,19,.666,.49)),
           (51.,cam(-30,24,7,229,240,21,.668,.5)),
           (56.9,cam(-31,24,7,217,289,11,.664,.501)),
           (61.,cam(-31,24,7,245,224,26,.67,.503)),
           (66.,cam(-31,24,7,231,116,18)),
           (70.5,cam(-31,24,7,217,88,3,.67,.5)),
           (73.7,cam(-23,17,6,230,35,20)),
           (77.8,cam(0,10,1,89,-47,14,.67,.5)),
           (81.7,cam(0,10,-2,52,-81,-12,.672,.485,88.)),
           (85.8,cam(0,10,-2,55,-108,-17,.67,.501,83.)),
           (91.9,cam(0,11,1,97,-44,13)),
           (96.5,cam(-30,25,7,251,39,27)),
           (101.5,cam(-30,25,7,235,101,11)),
           (105.3,cam(-50,32,7,169,93,5)),
           (109.6,cam(-70.8,34,-8.32,63,57,-17,.67,.49)),
           (111.,cam(-70.8,34,-8.32,63,56,-17,.67,.49)),
           (113.4,cam(-58,30,7,135,66,-2)),
           (116.5,cam(-47.3,34,25.8,55,118,17,.666,.486)),
           (118.8,cam(-47.3,34,25.8,56,120,16,.666,.486)),
           (122.5,cam(-62,33,7,142,100,12)),
           (127.,cam(-32,24,6,242,80,-8)),
           (132.7,cam(-31,24,5,238,108,18)),
           (139.6,cam(-30,24,6,227,82,4)),
           (143.3,cam(4,36,12,86,65,15)),
           (148.9,cam(4,36,12,95,116,22)),
           (153.,cam(-30,24,5,236,71,8)),
           (158.6,cam(-25,29,6,253,52,7)),
           (163.5,cam(-31,24,6,246,74,13)),
           (167.4,cam(-31,22,6,279,65,11)),
           (172.8,HOME))

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,az=62.-4.*ramp(t,0.,4.),el=9.,span=508.,cx=.63),k)
        s.spotlight(self.hero,k,.52,.78,WARM)
        s.mark(self.g.named(CARRIER),.32*k,ICE)

    def profile(self,p,i,x,y,w,old=True,pts=True):
        def plot(co):
            return np.array([x,y])+(np.array([30.,31.])-co)*(w/124.)
        if old:
            p.path(plot(self.lines[0]),RED,.9,2.7,True)
        if i:
            p.path(plot(self.lines[i]),CYAN,1.,3.,True)
        if pts:
            for pt in plot(self.points):
                p.dot(*pt,6.,INK)
                p.dot(*pt,4.,GOLD)
        return plot

    def hero_graph(self,p,a):
        p.save(a,label="fit")
        p.text("实拍标点与完整外轮廓",80,365,29,SOFT)
        self.profile(p,5,87,464,564)
        for j,(label,c) in enumerate((("拆机图",GOLD),("旧件",RED),("第五轮",CYAN))):
            x=84+190*j
            p.dot(x+5,778,5.5,c)
            p.text(label,x+24,766,25,SOFT)
        p.text("平均投影偏差",80,849,28,SOFT)
        p.text(f"{self.sample[0]:.2f} → {self.sample[5]:.2f} mm",80,904,54,GOLD,"cb",width=575)
        p.restore()

    def animate(self,s,t):
        s.cam=along(t,*self.path)
        v=gate(t,0.,END,5.6)
        visible=solve(t,(0.,1.),(6.,.21),(22.,.16),(28.,0.),(164.,0.),(168.,.22),(END,1.))
        s.ground=1.-gate(t,18.,169.,7.)
        s.body(visible,.53*v)
        k=1.-gate(t,24.,167.4,3.05)
        s.focus(self.hero,k*v,accent=.34,layer=1)
        s.veil=.995*(gate(t,69.1,128.,2.85)+gate(t,139.,151.6,1.8))
        s.limit=.423
        gate0=gate(t,23.9,46.,2.9)
        if gate0>.0001:
            s.show(self.plates[0],gate0*solve(t,(38.4,1.),(43.,.24),(46.,0.)),0)
        if 26.2<t<39.1:
            s.overlay(self.residual,s.cam,t)
        if 39.<t<50.:
            s.overlay(self.wires,s.cam,t)
        s.show(self.grow[0],gate(t,43.5,52.,1.8),1)
        s.show(self.grow[1],gate(t,50.25,57.4,1.65),0)
        s.show(self.grow[2],gate(t,55.74,61.8,1.66),1)
        s.show(self.valid,gate(t,60.14,74.5,1.68),0)
        if 65.1<t<71.4:
            s.overlay(self.outline_overlay,s.cam,t)
        if 72.25<t<130.:
            self.inside(s,t)
        if 126.4<t<168.5:
            h=gate(t,126.4,168.5,2.68)
            s.show(self.valid,h,0)
            fault=gate(t,142.1,148.,1.6)
            probe=gate(t,143.38,146.7,.61)
            s.show(self.lid,h*(1.-.77*probe),1)
            s.mark(self.lid,.81*gate(t,138.7,164.7,2.07),WARM)
            s.shift(self.lid,self.pose[:3,0]*fault*self.negative["hatch_offset_mm"])
            mask=self.g.named("fault_hatch")
            s.show(mask,probe,2).mark(mask,1.,(1.,.033,.02))
            s.props[mask,0]=.61
            travel=gate(t,154.8,163.95,2.75)
            s.shift(self.view_lid,self.pose[:3,1]*travel*self.move)
            s.metrics.update(lid_error_mm=3.*fault,lid_travel_mm=travel*self.move)
            s.props[self.view_lid,0]=.045*gate(t,138.7,164.7,2.07)
        if 0.<t<25.4:
            s.overlay(self.centres,s.cam,t)

    def inside(self,s,t):
        first=gate(t,72.25,89.3,2.1)
        second=gate(t,87.2,96.25,2.1)
        third=gate(t,94.15,104.65,2.1)
        fourth=gate(t,102.55,122.38,2.1)
        fifth=gate(t,120.28,130.,2.1)
        shade=solve(t,(72.,.93),(77.,.35),(86.,.32),(91.,.78),(97.,.23),(100.,.59),
                    (105.,.16),(119.,.11),(124.,.2),(128.,.91))
        for i,k in enumerate((first,second,third,fourth,fifth),1):
            if k>.0001:
                shell_alpha=k*shade
                if i==3:
                    shell_alpha*=1.-ramp(t,101.,102.55)
                elif i==4:
                    shell_alpha*=ramp(t,104.65,105.88)*ramp(t,120.27,119.08)
                elif i==5:
                    shell_alpha*=ramp(t,122.39,123.85)
                s.show(self.outside[i],shell_alpha,2 if i==4 else i%2)
                if i>=3:
                    s.show(self.frameset[i],k*mix(.9,.53,gate(t,103.,123.,2.)),0 if i==4 else 2)
                    s.mark(self.frameset[i],.24,ICE)
        open_k=gate(t,73.,94.15,2.15)
        alarm=gate(t,76.,89.17,1.49)
        s.show(self.inset,open_k*(1.-.67*alarm),2)
        s.mark(self.inset,.37,ICE)
        s.show(self.strike1,alarm*ramp(t,87.19,85.98),0)
        s.mark(self.strike1,1.,(1.,.039,.028))
        s.props[self.strike1,0]=.68
        second_alarm=gate(t,103.45,122.1,1.35)
        s.show(self.strike4,second_alarm,1)
        s.mark(self.strike4,1.,(1.,.04,.027))
        s.props[self.strike4,0]=.79
        if 76.<t<88.5:
            s.pin(self.world(0.,10.55,-3.8),a=gate(t,77.,87.,.8),c=RED,r=18.)
        if 103.<t<120.:
            for site,op,cl in ((self.sites[1],104.,112.61),(self.sites[0],113.4,120.)):
                s.pin(self.world(*site[:3]),a=gate(t,op,cl,1.),c=RED,r=18.)

    def centres(self,p,c,t):
        a=gate(t,3.5,23.8,1.65)
        pt=c.project([self.world(0.,39.,0.),self.world(-L1,39.,0.)])
        p.line(*pt[0],*pt[1],INK,a,4.)
        p.line(*pt[0],*pt[1],GOLD,a,2.)
        for u in pt:
            cursor(p,u,a,GOLD)

    def residual(self,p,cam,t):
        alpha=gate(t,26.2,39.1,1.7)
        lower=gate(t,29.7,38.66,.97)
        upper=gate(t,33.06,38.94,.87)
        def place(q):
            return cam.project(self.world(q[0],38.,q[1]))
        points=np.array([place(q) for q in self.points])
        p.save(alpha,label="coordinates")
        knots(p,points,ramp(t,26.2,29.7),GOLD,5.)
        for j,(index,k,color) in enumerate(((self.maxid,lower,RED),(self.minid,upper,CYAN))):
            x,y=points[index]
            u,v=place(self.peaks[j])
            p.line(x,y,u,v,INK,k,7.)
            p.line(x,y,u,v,color,k,3.)
            p.rings(x,y,k,color,11.)
            p.rings(u,v,k,color,9.)
        p.restore()

    def wires(self,p,cam,t):
        p.save(gate(t,39.,49.1,1.2),label="sketch")
        c=self.corner
        knots(p,cam.project([self.world(x,self.vars["START"],z) for x,z,_ in c]),ramp(t,39.1,41.9),GOLD,5.)
        a,b=[cam.project(q) for q in self.g.rings]
        for j,(ring,clr) in enumerate(((a,CYAN),(b,MINT))):
            n=round(ramp(t,40.6+j*1.54,42.8+j*1.54)*len(ring))
            p.path(ring[:n],INK,.63,5.)
            p.path(ring[:n],clr,1.,2.35)
        u=ramp(t,42.3,44.5)
        for pt,target in zip(a[::24],b[::24]):
            p.line(*pt,*(pt+u*(target-pt)),MINT,u*.61,1.4)
        p.restore()

    def outline_overlay(self,p,cam,t):
        a=gate(t,65.2,71.38,1.15)
        knots(p,np.array([cam.project(self.world(x,37.77,z)) for x,z in self.points]),a,CYAN,4.)

    def observe(self,p,t,view):
        rec=self.obs[view]
        scale=self.reg[view]
        n=scale["points"]
        second=view=="profile"
        rect=rec["crop_xywh"]
        start=15.5 if second else 0.
        elapsed=t-start
        l=635 if not second else 571
        offset,base=crop(p,self.pics[view],rect,(80,365,l,412))
        factor=offset*np.array(rect[2:4])/np.array(rect[4:6])
        landmarks=base+np.array(rec["corners_px"])*factor
        ensure((landmarks>=base).all() and (landmarks<=base+factor*np.array(rect[4:6])).all(),"photo transform")
        ht=base+np.array([rec["hip"],rec["knee"]])*factor
        v=ramp(elapsed,1.42 if second else 2.36,2.62 if second else 4.8)
        w=ramp(elapsed,3.48 if second else 10.88,4.9 if second else 12.43)
        for i,(pair,u,clr) in enumerate(((ht,v,GOLD),([ht[1],landmarks[-1]],w,MINT))):
            s0,s1=pair
            p.line(*s0,*(s0+u*(s1-s0)),INK,u,5.5)
            p.line(*s0,*(s0+u*(s1-s0)),clr,u,2.4)
            cursor(p,s0,u,clr)
            cursor(p,s1,u,clr)
        knots(p,landmarks[:n],ramp(elapsed,4.7 if second else 6.18,7.15 if second else 10.35),CYAN,4.15)
        if second:
            bullet(p,804,"侧视校准图",f"{n} 个外缘点",CYAN)
            bullet(p,865,"膝到轮轴",f"{scale['holdout_mm']:.2f} mm",MINT,w)
            p.note(f"这段没参与定标。Open-Beni 参考值 {L2:.0f} mm。")
        else:
            bullet(p,804,"髋到膝",f"{scale['pitch_px']:.1f} px  /  {L1:.0f} mm",GOLD,v)
            basic=ramp(t,11.8,12.61)
            p.save(1.-ramp(t,11.26,11.92))
            bullet(p,865,"校准图比例",f"{scale['scale']:.2f} px/mm",PAPER,ramp(t,5.25,6.22))
            p.restore()
            bullet(p,865,"膝到轮轴",f"{scale['holdout_mm']:.2f} mm",MINT,basic)
            p.note("kpopRC 拆机图 · 左为膝轴，右为髋轴，青色为外缘标点。")

    def before(self,p,t):
        plot=self.profile(p,0,93,440,555)
        p.text("照片上每一点，到旧轮廓有多远？",80,360,29,SOFT)
        for j,(index,k,color) in enumerate(((self.maxid,ramp(t,29.7,30.7),RED),(self.minid,ramp(t,33.06,34.),CYAN))):
            pt=plot(self.points[index])
            end=plot(self.peaks[j])
            p.line(*pt,*end,color,k,3.3)
            p.rings(*pt,k,color,8.)
            dist=self.distance[0,index]
            bullet(p,751+65*j,("下缘收回","上缘补出")[j],f"{abs(dist):.2f} mm",color,k)
        p.text("平均绝对偏差  =  距离绝对值之和 ÷ 18",80,903,27,PAPER,width=592)
        p.note("用偏差选择改形方向，设计者重画截面，未运行自动梯度下降。")

    def build(self,p,t):
        p.code(80,381,"FreeCAD  /  leg_shell.py",["rounded_profile(HOOD, y, offset)",
               "Part.makeLoft([station(a),", "               station(b)], True, True)"],
               solve(t,(42.,0.),(43.8,1.),(46.2,2.)),sz=24)
        coords=self.corner[:,[0,1]]
        pts=np.array([107.,606.])+(np.array([30.,31.])-coords)*4.37
        knots(p,pts,ramp(t,39.25,42.06),GOLD,4.5)
        line=(self.g.rings[0]-self.pose[:3,3])@self.pose[:3,:3]
        uv=np.array([107.,606.])+(np.array([30.,31.])-line[:,[0,2]])*4.37
        p.path(uv[:int(ramp(t,40.55,43.2)*len(uv))],CYAN,1.,2.8)
        p.text("每个拐角单独定半径",80,866,35,PAPER,"cb")
        p.note("用圆弧连接相邻直线，再把两个闭合截面放样成实体。")

    def wall(self,p,t):
        phase=ramp(t,55.74,57.4)
        p.code(80,378,"FreeCAD  /  engineering_cad.py",["for wall in (1.35, leg.WALL):",
                "    cut = a.cut(leg.draw_hood(", "        leg.START - .19,", "        leg.FRONT - wall,",
                "        -wall, leg.FLASH - wall))"],solve(t,(51.,0.),(52.3,1.),(53.,2.),(54.,3.),(56.,4.)),sz=25)
        p.text("壁厚灵敏度复算",80,672,28,SOFT)
        p.line(89,760,624,760,STROKE,.49,2.)
        p.line(89,760,89+535*phase,760,GOLD,1.,3.)
        for j,(label,name) in enumerate((("1.35 mm","wall135"),("1.55 mm","wall155"))):
            x=89+535*j
            selected=(1.-phase if j==0 else phase)
            p.dot(x,760,6.5,tint(SOFT,GOLD,selected))
            p.text(label,x,792,31,tint(SOFT,GOLD,selected),"bold",align=j)
            p.text(f"{self.vol[name]:,.0f} mm³",x,855,37,tint(SOFT,PAPER,selected),"cb",align=j)
        p.dot(89+phase*535,760,12,GOLD,.82,2.5)
        p.note("比较切腔后的体积。1.35 mm 是新增对照，模型沿用 1.55 mm。")

    def sizing(self,p,t):
        self.profile(p,5,87,430,562)
        p.text("外罩包络   /   mm",80,359,27,SOFT)
        p.text("旧件",387,721,26,RED,align=1.)
        p.text("重建",632,721,26,CYAN,align=1.)
        for i,(title,a,b) in enumerate(zip(("长","厚","高"),self.data["original_mm"],self.data["revised_mm"])):
            y=777+i*58
            p.save(ramp(t,62.5+i*1.85,63.42+i*1.85))
            p.text(title,80,y,29,SOFT)
            p.text(f"{a:.2f}",387,y,31,PAPER,"bold",align=1.)
            p.text(f"{b:.2f}",632,y,31,CYAN,"bold",align=1.)
            p.restore()
        p.note(f"只薄了 {abs(self.delta[1]):.2f} mm。拉长、抬下缘和补圆盖让它显得更瘦。")


    def rubbing(self,p,t,j):
        if j in (6,7):
            k=ramp(t,88.,89.41)
            p.code(80,382,"FreeCAD  /  solve_leg.py",["joint = part.common(shell)",
                    "v = sum(abs(s.Volume)", "        for s in joint.Solids)"],solve(t,(74.,0.),(75.,1.),(76.,2.)))
            p.text("左侧三件与外罩相交的体积",80,588,27,SOFT)
            for i,(label,q) in enumerate(zip(("空心轴","卡簧","驱动曲柄"),self.clash["1"])):
                y=659+i*65
                p.save(ramp(t,75.1+i*.98,76.1+i*.98))
                p.text(label,80,y,28,PAPER)
                p.text(f"{q:.3f} mm³",430,y,31,RED,"cb",align=1.)
                p.text("→   0",593,y,31,MINT,"cb",a=k,align=1.)
                p.restore()
            if j==6:
                p.verdict(80,886,False,"三件都穿进了外罩",ramp(t,77.4,78.4))
                p.note("用原存档重算。红色部分是两个实体共用的空间。")
            else:
                p.verdict(80,886,True,"外形不变，三处重叠归零",k)
                p.note("只检查这三处。还要把整组候选接触逐对算完。")
        elif j==8:
            pairs=self.data["pairs"][0]
            p.text("三角网格初筛",80,388,31,SOFT)
            p.text(f"{pairs} 对候选接触",80,451,48,PAPER,"cb")
            steps=ramp(t,94.6,98.4)*pairs
            for i in range(pairs):
                x,y=102+(i%7)*78,590+(i//7)*38
                p.line(x,y,x+40,y,STROKE,.47,4.)
                p.line(x,y,x+40*ease(steps-i),y,MINT,1.,5.)
            p.verdict(80,862,True,"实体求交未发现穿透",ramp(t,98.1,99.))
            p.note("网格命中仍需核实。这里只能说明这一版的静止姿态。")
        elif j==9:
            p.code(80,368,"FreeCAD  /  leg_shell.py",["DRAFT = 3.0","ratio = math.tan(math.radians(DRAFT))",
                    "delta = y - BACK if back else START - y"],ramp(t,101.83,103.7)*2.,sz=22)
            p.text("侧壁有了斜度，内侧净空也变了。",80,583,30,PAPER)
            p.verdict(80,659,False,f"左侧相交 {self.clash['4'][0]:.3f} mm³",ramp(t,104.2,105.2))
            for i,q in enumerate(self.sites[::-1]):
                k=ramp(t,105.7+i*7.6,106.8+i*7.6)
                bullet(p,756+i*78,("叉耳附近","筋根附近")[i],f"{q[3]:.3f} mm³",RED,k)
            p.note("44 对候选里，左右各有一对穿透。镜头跟随左侧。")
        else:
            p.text("保留外形，修改承力内架",80,373,32,SOFT)
            orig,now=[self.data["sections_mm"][k] for k in ("4","5")]
            bullet(p,464,"外侧叉耳半径",f"{orig[0]:.2f} → {now[0]:.2f} mm",GOLD,ramp(t,119.6,120.5))
            bullet(p,545,"筋根",f"下移 {orig[1]-now[1]:.2f} mm",GOLD,ramp(t,120.8,121.7))
            bullet(p,626,"髋端","增加闭合搭边",GOLD,ramp(t,122.1,122.97))
            p.line(80,716,640,716,STROKE,.5)
            p.verdict(80,769,True,"内架与罩壳重叠归零",ramp(t,123.56,124.5))
            p.text(f"静态候选 {self.data['pairs'][-1]} 对，未检出穿透",80,856,32,PAPER,"cb",a=ramp(t,124.61,125.8))
            p.note("运动要另验。单轴能转到的位置，整机未必能到。")

    def trend(self,p,t):
        data=self.sample
        p.text("拆机图 · 18 点平均投影偏差 / mm",80,372,28,SOFT)
        q=Chart(p,127,458,494,200,(0,5),(0,7.5))
        q.axes([(i,str(i)) for i in range(6)],[(i,str(i)) for i in (0,2,4,6)])
        q.trace(np.arange(6),data,CYAN,k=ramp(t,129.5,132.53),weight=3.3,area=True)
        p.text("0 为旧模型，横轴为版本",80,737,24,SOFT)
        bullet(p,809,"第四轮",f"{data[4]:.4f} mm   ·   干涉",RED,ramp(t,132.3,133.24))
        bullet(p,880,"第五轮",f"{data[5]:.4f} mm   ·   通过",MINT,ramp(t,134.03,134.97))
        p.note("外形几乎没变，最后一次修改解决了装配冲突。")

    def fault(self,p,t):
        p.code(80,384,"FreeCAD  /  engineering_cad.py",["displaced = cover.copy()",
            "displaced.translate(App.Vector(3.,0.,0.))","defect = fixed.common(displaced).Volume"],
            solve(t,(141.,0.),(142.2,1.),(144.1,2.)),sz=23)
        p.text("检修盖沿局部 X 轴移动 3 mm",80,619,30,SOFT)
        p.verdict(80,717,False,f"相交 {self.negative['intersection_mm3']:.2f} mm³",ramp(t,144.1,145.2))
        p.verdict(80,818,True,"复位后 0 mm³",ramp(t,147.7,148.7))
        p.note("新注入的反例。门槛必须能拒绝装错位置的盖板。")

    def blender(self,p,t):
        p.code(80,364,"Blender  /  engineering_preview.py",['obj.keyframe_insert(data_path="location",',
           '                    frame=frame)','bpy.ops.render.render(write_still=True)'],
           solve(t,(152.7,0.),(154.5,1.),(157.9,2.)),sz=22)
        u=ramp(t,156.,157.4)
        for j,k in enumerate((1.-u,u)):
            p.stamp(self.proofs[j],80,550,508,285.75,k)
        delta=np.linalg.norm(self.frames["shift_px"])
        bullet(p,879,"两帧读回",f"{self.move:.0f} mm   /   {delta:.1f} px",MINT,ramp(t,157.89,158.8))
        p.note("橙色用于追踪盖板。两张渲染图只验证起点与终点。")

    def return_home(self,p,t):
        p.text("另一张侧视图",80,394,31,SOFT)
        q=self.reg["profile"]["mean_mm"]
        p.bars([("旧模型",q[0],RED),("第五轮",q[-1],CYAN)],y=491,h=108,k=ramp(t,165.3,167.),unit=" mm")
        p.text("仍有局部误差",80,766,32,PAPER,"cb")
        p.text(f"拆机图最差点还差 {abs(self.distance[-1]).max():.2f} mm",80,839,33,GOLD,"cb")
        p.note("画面比较投影轮廓。加工公差还要靠样件测量。")

    def panels(self,p,t,j,a):
        if a<=.001:
            return
        p.save(a,label=self.phases[j])
        if j<2:
            self.observe(p,t,("bench","profile")[j])
        elif j==2:
            self.before(p,t)
        elif j==3:
            self.build(p,t)
        elif j==4:
            self.wall(p,t)
        elif j==5:
            self.sizing(p,t)
        elif j<=10:
            self.rubbing(p,t,j)
        else:
            (self.trend,self.fault,self.blender,self.return_home)[j-11](p,t)
        p.restore()

    def content(self,s,t):
        self.animate(s,t)
        j=next(i for i,r in reversed(list(enumerate(STAGES))) if r[0]<=t)
        start,s.key,en,zh=STAGES[j]
        end=STAGES[j+1][0] if j+1<len(STAGES) else END
        a=gate(t,start,end,.8)
        s.title(en,zh,a)
        s.overlay(self.panels,t,j,a)
