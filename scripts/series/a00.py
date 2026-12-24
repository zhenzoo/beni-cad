from __future__ import annotations
from chapters import *
from a02 import Film as Thigh,knots
from design_time import Clock


class Film(Sequence):
    key="A00"
    name="design-timeline"
    opener=("Beni *rebuilt","逆向工程全记录")
    closing=("Beyond *the model","下一步，拿样机来测")
    runtime=170.
    tail=9.
    chapters=((0.,"look","Back *to the start","第一眼，腿就太方"),
        (12.,"belt","The *pin test","能转，推杆却会脱销"),
        (25.,"pivot","One *small clue","弹簧筒到底跟谁动？"),
        (37.,"shell","After *the draft","外形对了，还装不上"),
        (50.,"board","Two *names","电路通了，铜层却没了"),
        (63.,"ray","Out *of frame","主摄边缘为什么发暗？"),
        (75.,"mic","Damp *the peak","缩短声道，尖峰还在"),
        (87.,"restart","Where *it stopped","断电之后，从哪接？"),
        (99.,"work","Leave *it inside","这条带要留在机内"),
        (112.,"match","One *continuous shot","车停了，画面还在跳"),
        (124.,"totals","What *changed","到底改了多少轮？"),
        (140.,"risk","One *more test","求解收敛，还得过供电"),
        (154.,"method","How *to repeat it","把做法留给下一次"))
    audio=((1.1,"soft"),(4.5,"fail"),(7.4,"row"),(13.,"wheel"),(17.,"tap"),(20.1,"fail"),
        (25.9,"servo"),(31.3,"tap"),(35.4,"rise"),(39.8,"fail"),(45.5,"seat"),(47.,"ok"),
        (51.3,"air"),(54.9,"fail"),(57.6,"seat"),(60.,"ok"),(65.1,"glass"),(70.9,"tap"),
        (73.2,"glass"),(78.5,"pulse"),(83.3,"soft"),(89.9,"fail"),(94.6,"seat"),(101.5,"servo"),
        (105.6,"tap"),(109.8,"ok"),(115.2,"wheel"),(120.1,"seat"),(125.1,"rise"),(129.6,"tap"),
        (135.2,"ok"),(143.8,"pulse"),(147.8,"fail"),(150.3,"seat"),(155.2,"glass"),
        (159.2,"row"),(161.8,"row"),(164.2,"row"),(166.4,"ok"))
    stops=tuple(t+5.5 for t,_,_,_ in chapters)
    dates=(("begin","block","source"),("drive","limit","probe"),("probe","pivot"),("shell","trim","fit"),
        ("copper","board"),("lens",),("mic",),("off","back"),("case","paint"),("floor","seam","finish"))

    @staticmethod
    def register(g):
        Thigh.register(g)

    def prepare(self):
        g=self.g
        self.thigh=h=Thigh(g)
        self.d=d=Clock()
        self.sources=[*d.sources,*h.sources]
        self.receipt=d.receipt
        self.residual=h.sample
        ensure(np.allclose(d.episodes[2]["replay"]["projection"]["bench"]["mean_mm"],self.residual),"marked edge")
        self.covering=h.hero
        self.power=g.starts("Knee_ESC_")&g.select(lambda k,r:k.endswith("_Left"))
        self.coil=g.named("Knee_ESC_Coil_L1_Left")
        self.copper=g.named("Knee_ESC_L1_Left")
        self.belt=g.named(*[k+"_Left" for k in ("Hip_Timing_Belt_Teeth","Hip_Timing_Belt","Hip_Pinion","Hip_Driven_Pulley")])
        self.peg=g.starts("Knee_Coil","Knee_Link","Knee_Drive_","Knee_Hinge_","Knee_Rocker_","Knee_Spring_",
                          "Knee_Upper_","Knee_Piston_","Knee_Slider_")&self.left
        self.pins=g.named("Knee_Coil_Left","Knee_Link_Output_Bush_Left","Knee_Drive_Link_Left")
        self.eyes=g.starts("Head_Prime_","PCB_Sensor_")
        self.iris=g.starts("Head_Prime_Glass_")
        self.ear=g.starts("Head_Mic1_","PCB_Mic1_")
        self.net=g.named("Head_Mic1_Screen")
        self.axle=g.starts("Wheel_Hub_Motor_","Wheel_Hub_Rotor_")&self.left
        self.slide=g.named("Hip_Flange_Left","Hip_Flange_Screws_Left","Hip_Pulley_Shear_Dowels_Left")
        self.lh=self.left&self.exterior
        self.leggear=g.starts("Knee_Motor_","Knee_Planet_","Hip_Drive_")&self.std
        ensure(all(v.any() for v in (self.peg,self.ear,self.lh,self.axle,self.iris,self.leggear)),"focus masks")
        self.conclusion=(("先量实物","材料、公差、接头阻抗",GOLD),
                         ("再接硬件","电流、温升、相机时序",CYAN),
                         ("最后做整机试验","电磁兼容、跌落与寿命",PAPER))
        def side(x,y,z,span,az,el):
            return Cam(tuple(h.world(x,y,z)),span,az,el,.675,.505,91.)
        def view(x,y,z,span,az,el,f=77.):
            return Cam((x,y,z),span,az,el,.67,.51,f)
        self.track=((0.,HOME),(4.4,side(-31,19,5,289.,78,8)),(9.1,side(-31,24,6,229.,90,0)),
           (12.,side(-31,24,6,246.,90,0)),(16.2,view(25,29,110,176,72,21)),(19.4,view(18,34,108,195,97,7)),
           (24.,view(-17,63,103,205,91,5)),(29.,view(-21,66,103,188,102,18)),(34.,view(-22,61,101,204,70,14)),
           (38.3,side(-34,24,5,248.,68,10)),(42.,side(-70.8,34,-8.32,63,57,-17)),
           (43.86,side(-70.8,34,-8.32,63,56,-17)),(47.8,side(-29,24,6,271,67,5)),
           (51.7,view(11,13,107,162,8,24)),(55.2,view(14,8,108,78,-68,15)),
           (59.5,view(14,7,108,69,-102,8)),(64.18,view(13,7,135,331,-31,19)),
           (66.9,view(41,0,176,142,17,11)),(69.8,view(49,0,176,76,24,13)),
           (73.,view(45,0,176,94,63,4)),(76.,view(37,15,193,115,72,30)),
           (79.,view(35,28,202,29,77,27)),(83.6,view(35,28,202,24,121,1)),
           (88.,view(16,8,156,302,149,19)),(92.,view(10,0,107,526,158,19)),
           (95.,view(10,0,107,548,139,21)),(99.,view(10,0,107,537,78,18)),
           (102.6,view(18,25,111,235,42,12)),(107.,view(16,53,106,266,33,21)),
           (111.2,view(13,11,109,506,44,13)),(116.3,view(0,47,56,247,68,10)),
           (119.,view(0,51,55,246,75,9)),(124.,HOME),
           (130.,view(10,0,103,518,67,18)),(136.,view(9,0,110,544,146,25)),
           (140.,view(9,0,110,528,174,16)),(146.,view(-11,0,111,381,148,15)),
           (151.,view(7,0,107,508,95,14)),(155.,HOME),(161.,replace(HOME,az=19.,el=10.)),
           (166.,replace(HOME,az=36.,el=15.)),(169.85,HOME))
        self.veils=((0.,0.),(5.,.32),(12.,.32),(16.,.86),(35.,.85),(38.,1.),(48.,.91),(60.,.77),
                    (64.,.49),(68.,.72),(84.,.78),(89.,0.),(100.,.08),(105.,.8),(112.,0.),(116.,.44),(124.,0.))

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,az=52.-4.*ramp(t,0.,4.),el=10.,span=512.,cx=.622),k)
        s.spotlight(self.covering,k,.76,.37,WARM)
        s.focus(self.eyes,k,accent=.19,rgb=ICE)
        s.mark(self.axle,.21*k,ICE)

    def hero_graph(self,p,a):
        p.save(a,label="master")
        caption(p,360,"多地形跟拍轮式机器人",SOFT,sz=29)
        self.thigh.profile(p,5,81,448,528)
        for j,(label,c) in enumerate((("实拍标点",GOLD),("旧壳",RED),("重建",CYAN))):
            x=84+181*j
            p.dot(x+5,741,5.5,c)
            p.text(label,x+24,729,25,SOFT)
        row(p,812,"轮廓偏差",f"{self.residual[0]:.2f} → {self.residual[-1]:.2f} mm",MINT,sz=34)
        row(p,892,"8 个模组",f"{self.d.loops} 个纠偏回路",PAPER,sz=34)
        p.restore()

    def animate(self,s,t):
        h=self.thigh
        s.limit=.427+.071*gate(t,15.,54.,2.6)+.052*gate(t,64.,85.,2.45)
        u=gate(t,0.,17.,4.1)
        dim=solve(t,(0.,1.),(4.,.36),(8.,.06),(13.,.14),(16.,.11),(25.,.13),(34.,.14),(37.,0.),(47.,0.),
                     (51.,.08),(54.,.015),(60.,.016),(63.5,.8),(67.,.1),(74.,.17),(76.,.21),(79.,.021),
                     (84.,.027),(89.,.96),(98.,.82),(102.,.17),(108.,.15),(111.5,1.),(115.,.48),(119.,.54),
                     (123.,1.),(129.,.85),(139.,.87),(144.,.37),(150.,.38),(154.,1.),(170.,1.))
        s.body(dim,.55*(1.-dim))
        s.ground=1.-gate(t,1.,89.6,5.4)-gate(t,98.,112.,3.)-.75*gate(t,114.,123.,2.)
        s.focus(h.hero,u*(1.-gate(t,4.,13.,2.6)),accent=.35,layer=1)
        old=gate(t,4.1,14.,2.45)
        s.show(h.plates[0],old,0)
        if 4.<t<12.6:
            s.overlay(self.marks,s.cam,t)
        chain=gate(t,11.6,24.7,3.55)
        service=gate(t,98.,111.8,3.65)
        s.focus(self.belt,chain+service,accent=.35,rgb=WARM)
        if 18.5<t<24.5:
            s.pin(s.fix("Hip_Pinion_Left"),a=gate(t,18.5,22.,.9),c=GOLD,r=18.)
        indicator=gate(t,19.,34.5,2.85)
        s.focus(self.peg,indicator,accent=.12,rgb=ICE,layer=1).mark(self.pins,.44*indicator,WARM)
        if 20.7<t<36.4:
            s.pin(s.fix("Knee_Link_Output_Bush_Left"),c=RED,a=gate(t,20.7,26.,1.),r=17.)
            s.pin(s.fix("Knee_Rocker_Pin_Left"),c=GOLD,a=gate(t,27.,36.4,1.),r=17.)
        if 34.5<t<52.:
            left=gate(t,34.5,46.,2.35)
            right=gate(t,43.65,52.,2.35)
            shell=solve(t,(34.,.8),(38.,.23),(40.,.12),(45.,.12),(48.,.91))
            s.show(h.frameset[4],left*.57,0).mark(h.frameset[4],.23,ICE)
            s.show(h.outside[4],left*shell*ramp(t,43.64,42.6),1)
            s.show(h.frameset[5],right*.89,1).mark(h.frameset[5],.21,ICE)
            s.show(h.outside[5],right*shell*ramp(t,46.,47.12),0)
            s.show(h.strike4,gate(t,37.,45.88,1.22),2).mark(h.strike4,1.,(1.,.045,.025))
            s.props[h.strike4,0]=.71
            s.pin(h.world(*h.sites[1][:3]),a=gate(t,38.,44.,1.2),c=RED,r=18.)
        power=gate(t,48.6,64.1,3.7)
        loss=gate(t,52.,59.35,1.87)
        s.focus(self.power,power*(1.-loss*.77),accent=.14,rgb=ICE)
        s.show(self.g.named("Knee_ESC_Mask_Left"),.09*power,2)
        s.show(self.g.named("Knee_ESC_Substrate_Left"),.88*power,1)
        s.show(self.copper,power*(1.-loss),0).mark(self.copper,.69*power,WARM)
        s.show(self.coil,power,1).mark(self.coil,.43*power,ICE)
        if 52.4<t<61.:
            s.pin(s.fix("Knee_ESC_Coil_L1_Left"),c=CYAN,a=gate(t,52.4,61.,1.1),r=22.)
        optic=gate(t,63.3,77.85,3.1)
        lens=gate(t,67.1,76.8,1.85)
        s.focus(self.eyes,optic*(1.-.88*lens),accent=.16,rgb=WARM)
        s.focus(self.iris,optic,accent=.41,rgb=ICE,layer=1)
        ear=gate(t,74.2,88.4,3.6)
        s.focus(self.ear,ear*(1.-.6*gate(t,79.3,86.,1.3)),accent=.22,rgb=ICE)
        s.focus(self.net,ear,accent=.94,rgb=WARM,layer=1)
        s.props[self.net,0]=.66*ear
        if 78.8<t<85.4:
            s.pin(s.fix("Head_Mic1_Screen"),c=GOLD,a=gate(t,78.8,85.4,1.25),r=15.)
        s.focus(self.pack&self.exterior,gate(t,87.,99.5,3.),accent=.44)
        s.focus(self.slide,service,accent=.51,rgb=ICE,layer=1)
        if 100.<t<111.:
            s.pin(s.fix("Hip_Flange_Left"),a=gate(t,100.,105.3,1.3),c=CYAN,r=18.)
            s.pin(s.fix("Hip_Timing_Belt_Teeth_Left"),a=gate(t,105.,111.,1.3),c=GOLD,r=19.)
        wheel=gate(t,112.,123.,2.9)
        s.focus(self.axle,wheel,accent=.34,rgb=ICE)
        if 114.<t<121.9:
            s.pin(s.fix("Wheel_Hub_Motor_Core_Left"),a=gate(t,114.,121.9,1.),r=21.,c=CYAN)
        for i,obj in enumerate((self.lh,self.front&self.exterior,self.head&self.exterior,self.pack&self.exterior)):
            s.mark(obj,.35*gate(t,124.+3.3*i,128.8+3.3*i,1.7),WARM if i%2==0 else ICE)
        electric=gate(t,139.5,154.,3.8)
        s.focus(self.pack&self.exterior,electric,accent=.42,rgb=WARM)
        s.focus(self.leggear,electric,accent=.29,rgb=ICE,layer=1)
        s.metrics.update(retained_belt=float(service),recalled_shape=float(old),top_copper=float(1.-loss))

    def marks(self,p,cam,t):
        h=self.thigh
        pts=np.array([cam.project(h.world(x,38.,z)) for x,z in h.points])
        p.save(gate(t,5.2,12.6,1.4),label="landmarks")
        knots(p,pts,ramp(t,5.48,9.38),GOLD,5.)
        p.restore()

    def time(self,p,t,j):
        start=self.chapters[j][0]
        end=self.chapters[j+1][0]
        choices=self.dates[j]
        k=clip((t-start)/(end-start))
        index=min(int(k*len(choices)),len(choices)-1)
        x,y,width=80,853,562
        for i,key in enumerate(choices):
            op=gate(k,i/len(choices),(i+1)/len(choices),.034)
            p.text(self.d.stamp(key),x,y,30,PAPER,"mono",a=op)
        current=self.d.fraction(choices[0])
        for i in range(1,len(choices)):
            span=i/len(choices)
            current=mix(current,self.d.fraction(choices[i]),ramp(k,span-.08,span+.05))
        p.line(x,y+62,x+width,y+62,STROKE,.67,2.3)
        p.line(x,y+62,x+width*current,y+62,CYAN,.96,3.4)
        for item in self.dates:
            for key in item:
                p.dot(x+width*self.d.fraction(key),y+62,3.3,SOFT,.73)
        p.dot(x+width*current,y+62,9.,GOLD)
        p.text("12.12",x,y+86,22,SOFT,"mono")
        p.text("12.14",x+width,y+86,22,SOFT,"mono",align=1.)

    def labels(self,p,t,j,a):
        if a<.001:
            return
        p.save(a,label=self.phases[j])
        if j<len(self.dates):
            self.time(p,t,j)
        getattr(self,"draw_"+self.phases[j])(p,t)
        p.restore()

    def draw_look(self,p,t):
        caption(p,376,"第一版预览   /   64 秒",SOFT)
        flag(p,t,465,False,"大腿太方，起跳太僵",3.95)
        h=self.thigh
        row(p,564,"拆机侧面",f"{len(h.points)} 个外轮廓点",GOLD,growth(t,6.2))
        row(p,645,"髋到膝","70 mm 定标",CYAN,growth(t,7.15))
        row(p,727,"平均偏差",f"{self.residual[0]:.2f} mm",RED,growth(t,8.46))

    def draw_belt(self,p,t):
        data=self.d.episodes[3]
        q=data["earlier"]
        row(p,368,"齿带节线",f"{q['nominal_mm']} mm",GOLD)
        row(p,448,"拟合轴距",f"{q['old_spacing_mm']:.2f} → {q['trial_spacing_mm']:.3f} mm",CYAN,growth(t,13.6))
        flag(p,t,539,False,"到了限位，摇臂撞上套筒",16.44)
        row(p,631,"局部外移","3.95 mm",MINT,growth(t,18.1))
        row(p,719,"脱销反例"," / ".join(f"{v[2]:.2f}" for v in data["old_pin_and_new_pin"][1:])+" mm",RED,growth(t,20.5))

    def draw_pivot(self,p,t):
        caption(p,371,"拆机动作   /   对照小腿销眼",SOFT)
        p.bars([("销眼位移",100.,CYAN),("外筒肩相对壳口",self.d.pivot,GOLD)],
            x=80,y=458,w=556,h=88,k=ramp(t,25.5,28.),fmt=".1f",unit="%")
        flag(p,t,649,False,"撤回原来的串联假设",30.5)
        caption(p,747,"按可见销心，重建摆臂与力臂",PAPER,growth(t,32.2))

    def draw_shell(self,p,t):
        v=self.thigh.clash
        p.text("只看轮廓，几乎分不出这两版",80,370,30,SOFT,width=575)
        row(p,457,"第四轮",f"{self.residual[4]:.4f} mm",CYAN)
        row(p,535,"第五轮",f"{self.residual[5]:.4f} mm",CYAN,growth(t,39.))
        flag(p,t,630,False,f"第四轮重叠 {v['4'][0]:.3f} mm³",40.1)
        flag(p,t,731,True,f"缩叉耳、移筋根，重叠 {v['5'][0]:g} mm³",45.9)

    def draw_board(self,p,t):
        caption(p,372,"同一个名字，写进了两个位置",SOFT)
        row(p,462,"电感位号","L1",CYAN)
        row(p,537,"第一层铜","L1",GOLD,growth(t,51.9))
        flag(p,t,624,False,"重名覆盖，导出少了一层",53.5)
        flag(p,t,718,True,"分开命名，逐层读回铜区",57.85)

    def draw_ray(self,p,t):
        caption(p,374,f"被挡光线   /   每轮共 {max(self.d.rays):,} 条",SOFT)
        names=("前框挡住边角","前移镜组","扩大通光孔","装入头壳","修正壳口")
        colors=(RED,GOLD,CYAN,RED,MINT)
        rays=self.d.rays
        for j,(title,n,c) in enumerate(zip(names,rays,colors)):
            y=443+72*j
            a=growth(t,63.72+1.69*j)
            p.text(title,80,y,26,SOFT,a=a)
            lost=max(rays)-n
            p.text(f"{lost:,}",643,y-1,29,c,"bold",a=a,align=1.)
            p.line(80,y+42,642,y+42,STROKE,.45*a,2.)
            p.line(80,y+42,80+562*a*lost/(max(rays)-min(rays)),y+42,c,a,4.6)

    def draw_mic(self,p,t):
        caption(p,374,"三路麦克风   /   频率响应模型",SOFT)
        flag(p,t,459,False,"短了 2.5 mm，峰值仍然高",76.45)
        row(p,544,"阻尼网","移到上壳内侧",GOLD,growth(t,78.8))
        row(p,620,"假设比声阻","520 Pa·s/m",CYAN,growth(t,80.4))
        m=max(self.d.episodes[8]["acoustics"]["max_abs_db"])
        row(p,723,"100 Hz 至 6 kHz",f"偏差 ≤ {math.ceil(m*100)/100:.2f} dB",MINT,growth(t,82.44))

    def draw_restart(self,p,t):
        caption(p,373,"留下模型、输入和上一次的结果",SOFT)
        row(p,457,"断电时","电池已渲完，过渡没拍完",GOLD)
        row(p,542,"恢复后","逐帧比对电池原片",CYAN,growth(t,90.5))
        flag(p,t,632,True,"348 帧一致，原片保留",92.7)
        flag(p,t,732,False,"过渡第 15 张异常，单独重拍",94.94)

    def draw_work(self,p,t):
        caption(p,373,"装回左腿时，再看一遍髋部",SOFT)
        flag(p,t,458,False,"同步带跟着腿穿过了外壳",100.4)
        row(p,549,"先松开","外侧法兰螺钉",CYAN,growth(t,102.5))
        row(p,627,"留在机内","髋轴与同步带",GOLD,growth(t,105.1))
        flag(p,t,723,True,"重渲 337 帧，另补 18 帧透视",107.15)

    def draw_match(self,p,t):
        caption(p,370,"停车接复位   /   轮轴投影偏差",SOFT)
        p.bars([("原机位",21.24,RED),("统一瞄准点",.14,CYAN)],x=80,y=458,w=556,h=92,k=ramp(t,113.,116.),unit=" px")
        row(p,663,"成片实帧","接缝偏差 0.139 px",MINT,growth(t,117.6))
        row(p,749,"拆解正片","3,108 帧   /   129.5 秒",PAPER,growth(t,119.83))

    def draw_totals(self,p,t):
        d=self.d
        m=d.units
        caption(p,370,"从接手到拆解片   /   含中断",SOFT)
        p.text(d.span,80,441,52,GOLD,"cb")
        row(p,551,"装配存档",f"{m['files']} 份",PAPER,growth(t,125.2))
        row(p,622,"各组的首版",f"{m['families']} 份",SOFT,growth(t,126.55))
        row(p,693,"几何重复",f"{len(m['copies'])} 份",SOFT,growth(t,127.9))
        row(p,764,"可追溯改版",f"{m['updates']} 次",MINT,growth(t,129.2),sz=34)
        p.line(80,859,635,859,STROKE,.53,2.)
        done=0
        dt=mix(d.grid[0][0],d.grid[-1][0],ramp(t,125.2,134.45))
        for x,group,change in d.grid:
            if x>dt:
                break
            xx=80+555*(x-d.grid[0][0])/(d.grid[-1][0]-d.grid[0][0])
            p.line(xx,849 if not change else 832,xx,869,SOFT if not change else MINT,.8,2.1)
            done+=int(change)
        p.text("12.12  12:25",80,891,23,SOFT,"mono")
        p.text(f"已改 {done} 次",352,887,25,MINT,"cb",align=.5)
        p.text("12.13  07:41",635,891,23,SOFT,"mono",align=1.)
        p.note("下方只计分模组存档。未保存的尝试、求解和重拍另算。")

    def draw_risk(self,p,t):
        a,b=self.d.amps
        u,v=self.d.runs
        caption(p,370,"起跳复算   /   求解器内部迭代",SOFT)
        row(p,455,"25 cm",f"{u} 步",PAPER,growth(t,140.4))
        row(p,528,"20 cm",f"{v} 步",PAPER,growth(t,141.6))
        caption(p,623,"同一常温电池模型   /   15 A 设计比较线",SOFT,growth(t,142.9),27)
        p.bars([("25 cm 峰值",a,RED),("20 cm 峰值",b,MINT)],x=80,y=698,w=550,h=92,k=ramp(t,143.2,147.9),unit=" A",limit=15.)
        flag(p,t,894,False,"25 cm 超出假设的供电范围",147.5)
        p.note("实际脉冲电流上限还要测。20 cm 的热态也要另算。")

    def draw_method(self,p,t):
        lines=(("取证","拆机照、动作帧、公开规格"),("建模","定标后改参数，重开实体"),
               ("计算","沿关节、光路和电流复算"),("验证","注入已知错误，看能否拒绝"),
               ("呈现","用同版几何重拍局部镜头"),("验收","对照成片，回到第一个错误"))
        for i,(label,s) in enumerate(lines):
            a=growth(t,154.28+1.76*i)
            y=381+92*i
            p.dot(87,y+16,6.,GOLD,a)
            p.text(label,119,y,31,SOFT,a=a)
            p.text(s,222,y,31,PAPER,"cb",width=445,a=a)
        p.note(f"{self.d.loops} 个纠偏回路，各留一条能复查的失败证据。",growth(t,165.8))
