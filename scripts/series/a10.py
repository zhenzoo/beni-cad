from __future__ import annotations
import skia as sk
from chapters import *
from course_data import Ride,PLAY,CHECKS,files
from course_studio import scenery
import course_pose as pose
from course_graph import rolling,overlay,stability,sweep,chart_mark,terrain,shock_plot,intersect,clip_view


class Film(Sequence):
    key="A10"
    name="ground-contact"
    opener=("Over *rough ground","越野重心与整机复验")
    closing=("Back *on its feet","从路面回到整机")
    runtime=350.
    chapters=((0.,"inputs","Same *ground","稳的是谁？"),
        (12.,"speed","One *turn","从轮子算回车速"),
        (24.,"energy","At *speed","跑到 8 m/s 要多少动能？"),
        (38.,"brake","At *rest","刹住时，也得对得上"),
        (53.5,"change","Off *road","捏住拨片，换轮"),
        (70.,"grass","The *profile","先把路面建出来"),
        (83.,"clay","Finding *contact","轮轴该升多高？"),
        (96.,"tread","Tread *by tread","贴着胎面看接触点"),
        (107.,"legs","Move *the knee","路面抬高，腿先收起"),
        (120.,"balance","All *the parts","每一件都要算进重心"),
        (133.,"sample","Same *wheels","只让关节做补偿"),
        (147.,"trial","Beyond *the fit","把补偿再调大一点"),
        (161.,"risk","Where *it fails","曲线越平，代价越高"),
        (174.,"blend","Into *the run","冲刺前，重算一次间隙"),
        (186.,"spring","At *the curb","先压低，再蹬伸"),
        (197.,"edge","Clear *the edge","胎纹会不会擦到路沿？"),
        (208.,"carry","Keep *rolling","落地后还有多远？"),
        (219.,"contact","A different *pivot","碰壁后，支点变了"),
        (232.,"back","Back *upright","翻回来，轮子重新接地"),
        (244.,"reject","Three *faults","怎样知道检查有效？"),
        (254.,"seats","Three *seats","换个工况，验三颗螺钉"),
        (267.,"drop","How *far","让它多缓冲半毫米"),
        (280.,"touch","Hidden *contact","收腿为什么要先回中？"),
        (294.,"gate","Before *folding","转回中间，还要停稳"),
        (307.,"fold","The *whole sweep","不能只验两个端点"),
        (319.,"camera","A tiny *jump","同一位置，怎么跳了？"),
        (333.,"final","One *more pass","再看一眼接缝"))
    stops=tuple(sorted(set([.25+2.7*i for i in range(130)]+[5.,11.9,17.4,21.2,30.,45.6,54.03,
        57.,58.3,61.5,63.6,65.8,69.2,74.,82.4,92.1,98.7,111.,114.,130.,144.,152.,167.,180.7,185.,
        188.,191.,194.35,196.12,199.1,201.5,204.5,207.,209.2,213.6,215.3,217.88,219.,222.3,225.9,
        230.,234.,236.,238.9,240.9,244.,250.,259.1,268.4,282.5,287.,290.4,301.6,305.4,311.,321.,341.4,349.5])))
    veils=((0.,0.),(3.,.32),(16.,.55),(24.,.33),(42.,.29),(59.,.94),(69.,.47),(78.,.79),(101.,.69),
        (131.,.75),(144.,.7),(160.,.78),(183.,.76),(204.,.64),(234.,.7),(249.,.62),(266.,.87),(278.,.43),
        (284.,.89),(294.,.66),(305.,.37),(323.,.32),(337.,.50),(350.,0.))
    audio=((1.2,"row"),(4.9,"wheel"),(8.4,"pulse"),(12.8,"focus"),(15.8,"wheel"),(19.2,"tap"),
        (22.8,"seat"),(25.3,"row"),(28.3,"row"),(31.2,"ok"),(34.6,"glass"),(37.1,"air"),(39.5,"wheel"),
        (42.1,"pulse"),(45.6,"servo"),(49.5,"row"),(53.9,"seat"),(56.5,"servo"),(58.4,"contact"),
        (61.2,"air"),(63.2,"focus"),(66.8,"seat"),(68.2,"tap"),(71.1,"wheel"),(74.5,"soft"),(78.9,"row"),
        (82.2,"air"),(85.7,"contact"),(89.2,"soft"),(92.5,"tap"),(96.8,"wheel"),(99.7,"tap"),
        (103.4,"focus"),(106.6,"contact"),(110.5,"servo"),(113.5,"row"),(117.3,"spring"),
        (121.5,"glass"),(124.8,"pulse"),(128.8,"row"),(132.6,"wheel"),(134.8,"row"),(139.1,"pulse"),
        (142.8,"tap"),(145.4,"ok"),(148.3,"focus"),(152.4,"servo"),(155.5,"row"),(159.6,"rise"),
        (162.5,"pulse"),(165.8,"fail"),(169.2,"row"),(172.2,"soft"),(175.7,"wheel"),(178.8,"tap"),
        (182.7,"fail"),(185.4,"ok"),(187.6,"servo"),(190.2,"spring"),(192.9,"pulse"),(194.35,"rise"),
        (197.4,"air"),(200.2,"glass"),(202.7,"pulse"),(205.3,"wheel"),(207.,"thud"),(209.6,"seat"),
        (213.4,"wheel"),(217.8,"thud"),(218.1,"fail"),(220.4,"servo"),(223.9,"contact"),(226.2,"air"),
        (229.4,"soft"),(232.4,"servo"),(235.5,"spring"),(237.6,"seat"),(239.8,"thud"),(243.,"ok"),
        (245.8,"focus"),(248.2,"fail"),(251.8,"row"),(254.6,"glass"),(257.7,"pulse"),(261.5,"row"),
        (264.6,"fail"),(268.,"focus"),(271.1,"contact"),(274.4,"ok"),(277.8,"air"),(280.2,"servo"),
        (283.,"seat"),(285.3,"servo"),(288.9,"fail"),(292.1,"servo"),(295.3,"tap"),(298.,"servo"),
        (300.4,"glass"),(303.9,"ok"),(307.,"spring"),(310.3,"seat"),(312.3,"servo"),(316.7,"seat"),
        (319.5,"row"),(323.8,"fail"),(326.9,"tap"),(330.8,"focus"),(334.2,"seat"),(337.3,"servo"),
        (340.6,"wheel"),(344.4,"seat"),(347.2,"ok"))
    track=((0.,HOME),(3.9,Cam((5.,0.,109.),519.,-24.,15.,.671)),(9.,Cam((2.,0.,103.),552.,-68.,9.,.686)),
        (12.8,Cam((0.,0.,97.),514.,-82.,7.,.68)),(17.1,Cam((-3.,-66.,48.),281.,-103.,9.,.68)),
        (20.,Cam((0.,-75.,44.),226.,-83.,7.,.686)),(24.8,Cam((2.,0.,99.),476.,-74.,13.,.679)),
        (29.8,Cam((0.,0.,93.),557.,-44.,9.,.672)),(34.4,Cam((3.,0.,110.),549.,-17.,18.,.671)),
        (38.4,Cam((2.,0.,91.),511.,12.,21.,.67)),(43.8,Cam((-2.,0.,116.),569.,-51.,17.,.672)),
        (49.1,Cam((3.,0.,117.),521.,-101.,8.,.688)),(53.9,Cam((7.,0.,113.),529.,-136.,13.,.68)),
        (58.2,Cam((2.,-48.,68.),369.,-122.,10.,.70)),(62.3,Cam((0.,-24.,111.),597.,-152.,18.,.679)),
        (65.9,Cam((1.,-39.,110.),575.,-142.,15.,.673)),(68.,Cam((0.,-51.,78.),415.,-131.,12.,.68)),
        (71.8,Cam((10.,0.,108.),539.,-111.,13.,.682)),(76.3,Cam((6.,0.,91.),567.,-85.,7.,.686)),
        (82.4,Cam((1.,0.,118.),573.,-57.,18.,.669)),(87.5,Cam((9.,0.,101.),563.,-84.,10.,.678)),
        (92.3,Cam((0.,-15.,85.),472.,-104.,8.,.687)),(97.5,Cam((5.,-74.,43.),219.,-116.,7.,.683)),
        (100.2,Cam((1.,-84.,39.),218.,-95.,9.,.678)),(104.4,Cam((5.,-14.,88.),475.,-72.,17.,.674)),
        (109.6,Cam((7.,0.,106.),562.,-78.,8.,.687)),(115.,Cam((0.,0.,110.),508.,-92.,5.,.698)),
        (121.6,Cam((-4.,-18.,89.),379.,-120.,9.,.681)),(126.2,Cam((11.,0.,105.),493.,-94.,10.,.69)),
        (131.5,Cam((0.,0.,113.),569.,-87.,5.,.716)),(137.8,Cam((-4.,0.,114.),580.,-88.,5.,.728)),
        (144.1,Cam((3.,0.,111.),558.,-91.,6.,.721)),(148.9,Cam((1.,0.,114.),563.,-113.,19.,.686)),
        (154.6,Cam((0.,0.,125.),508.,-159.,14.,.678)),(159.4,Cam((-12.,-56.,88.),351.,-121.,9.,.679)),
        (164.6,Cam((-8.,-39.,76.),360.,-78.,10.,.678)),(169.,Cam((4.,0.,101.),547.,-41.,11.,.673)),
        (173.8,Cam((5.,0.,106.),533.,-78.,12.,.687)),(179.8,Cam((12.,0.,111.),618.,-119.,9.,.662)),
        (184.2,Cam((4.,0.,113.),628.,-98.,7.,.654)),(189.7,Cam((6.,0.,106.),535.,-77.,8.,.651)),
        (193.8,Cam((7.,0.,137.),695.,-98.,6.,.64)),(197.8,Cam((43.,0.,189.),795.,-120.,14.,.66)),
        (201.5,Cam((34.,0.,196.),829.,-128.,11.,.663)),(205.5,Cam((2.,0.,195.),739.,-102.,7.,.676)),
        (209.1,Cam((0.,0.,202.),576.,-83.,10.,.677)),(213.7,Cam((12.,0.,181.),615.,-105.,8.,.653)),
        (217.8,Cam((5.,0.,184.),608.,-102.,9.,.651)),(220.8,Cam((3.,0.,188.),607.,-86.,9.,.646)),
        (225.5,Cam((-8.,0.,186.),617.,-103.,15.,.684)),(231.3,Cam((-9.,0.,184.),619.,-118.,11.,.686)),
        (236.1,Cam((3.,0.,185.),589.,-102.,7.,.663)),(241.2,Cam((-6.,0.,181.),554.,-85.,10.,.648)),
        (245.6,Cam((1.,0.,188.),598.,-96.,11.,.66)),(250.5,Cam((1.,0.,116.),528.,-79.,17.,.679)),
        (254.5,Cam((6.,0.,135.),419.,-38.,21.,.681)),(258.8,Cam((9.,0.,161.),219.,-13.,32.,.675)),
        (263.5,Cam((12.,0.,158.),148.,-63.,57.,.674)),(268.5,Cam((10.,0.,157.),135.,-122.,61.,.68)),
        (273.,Cam((10.,0.,153.),177.,-86.,29.,.683)),(278.6,Cam((1.,0.,111.),516.,-49.,17.,.68)),
        (282.8,Cam((8.,0.,117.),549.,32.,9.,.681)),(287.8,Cam((25.,49.,186.),154.,96.,19.,.68)),
        (291.6,Cam((24.,51.,188.),146.,61.,10.,.685)),(295.9,Cam((9.,0.,136.),485.,80.,13.,.679)),
        (300.8,Cam((10.,0.,114.),525.,49.,17.,.675)),(305.3,Cam((1.,0.,131.),538.,101.,8.,.688)),
        (310.1,Cam((9.,0.,157.),536.,80.,11.,.68)),(315.8,Cam((3.,0.,139.),577.,39.,23.,.68)),
        (320.,Cam((0.,0.,110.),526.,-12.,13.,.67)),(324.5,Cam((3.,0.,112.),561.,-72.,9.,.68)),
        (329.9,Cam((1.,0.,111.),553.,-82.,11.,.686)),(333.,Cam((0.,0.,114.),519.,-82.,11.,.686)),
        (337.5,Cam((0.,0.,109.),592.,-34.,13.,.675)),(341.,Cam((1.,0.,106.),572.,-20.,22.,.674)),
        (345.,Cam((4.,0.,132.),549.,10.,11.,.67)),(350.,HOME))

    @staticmethod
    def register(g):
        with np.load(PLAY) as z:
            info=__import__("json").loads(str(z["meta"]))["curb"]
        scenery(g,info["lip_mm"],info["wall_mm"])
        from exhibits import Inserts
        extra=Inserts(g)
        with np.load(CHECKS) as z:
            for i in range(2):
                extra.add("Intersect_"+str(i),"Head_Cowl_Ventral",z["v"+str(i)],z["f"+str(i)],np.eye(4),color=(1.,.71,.08))
        extra.apply()
        g.shared=g.named("Intersect_0","Intersect_1")

    def prepare(self):
        self.d=d=Ride(self.ref)
        pose.prepare(self)
        self.receipt=d.receipt
        self.sources=files()
        self.conclusion=(("同胎对照  /  重心起伏",f"{d.spans[3]:.2f} mm   →   {d.spans[2]:.2f} mm",CYAN),
            ("动作复验  /  轮底越过路沿",f"{d.margin['height_mm']:.0f} mm 路沿，着地后再前行 {d.margin['after_jump_mm']:.0f} mm",GOLD),
            ("模型仍缺少","真车路测、跌落试验和寿命数据",PAPER))

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,az=28.-8.*ramp(t,0.,3.),cx=.619,span=527.),k)
        s.show(self.covers,1.,2,.51*k)
        s.show(self.tread[0],1.-k,0)
        s.show(self.tread[1],k,1)
        s.mark(self.branch,.78*k,WARM)
        s.mark(self.tread[1]&~self.rubber,.61*k,ICE)
        s.mark(self.grips,.68*k,WARM)
        q=self.rig.idle.copy()
        q[1]+=.01*k
        self.rig.motion(s,q,radius=40.+10.*k)
        s.pin(s.fix("Knee_Hinge_Shaft_Left"),c=GOLD,a=k,r=15.)

    def hero_graph(self,p,a):
        p.save(a,label="hero")
        stability(p,self.d,1.,399,True)
        p.restore()

    def animate(self,s,t):
        p,base=pose.move(self,s,t)
        overlay(self,s,t,p,base)

    def draw_inputs(self,p,t):
        d=self.d
        caption(p,394,"这次换轮，也换了地面。",PAPER,1.,35)
        caption(p,463,"怎样把轮胎和关节的作用分开？",GOLD,growth(t,1.8),30)
        row(p,577,"路面输入","越野轨迹  /  120–206 帧",SOFT,growth(t,3.7),w=154)
        row(p,659,"两组共用",f"越野轮   /   半径 {d.result['first'][1]*1.e3:.0f} mm",PAPER,growth(t,5.8),w=154)
        row(p,735,"只改变一项","锁住髋膝   /   随地形调整",CYAN,growth(t,7.45),w=154)
        caption(p,855,"先用标准轮校准速度和转角。",MINT,growth(t,9.3),30)
        p.note("帧号来自原片越野轨迹。全片慢放，读数按模型时间。")

    def draw_speed(self,p,t):
        d=self.d
        v=d.road(t)
        caption(p,386,"标准轮  /  半径 40 mm",SOFT,1.,29)
        caption(p,467,"轮轴速度  =  半径 × 角速度",PAPER,growth(t,12.2),34)
        row(p,567,"轮轴前进",f"{v[7]:.2f} m/s",CYAN)
        row(p,646,"轮子旋转",f"{abs(v[8]):.1f} rad/s",GOLD,growth(t,14.7))
        row(p,724,"换算转速",f"{abs(v[8])*30./np.pi:,.0f} rpm",GOLD,growth(t,16.5))
        flag(p,t,834,False,"按 50 mm 反算，末速多出 2 m/s",19.5)
        p.note("检查轮缘相对地面的速度，纯滚动时接近零。")

    def draw_energy(self,p,t):
        d=self.d
        r=d.straight
        v=d.road(t)
        caption(p,382,"整机动能  /  J       加速时间  /  s",SOFT,1.,27)
        g=unit_chart(p,464,177,(0.,3.),(0.,68.),[0.,1.,2.,3.],[0.,20.,40.,60.])
        a=d.a["sprint02"]
        k=d.clock(t)/r["duration_s"]
        g.trace(a[:,0],a[:,9],GOLD,k,.93,3.1,True,True)
        g.trace(a[:,0],a[:,10],CYAN,k,1.,2.84)
        row(p,726,"轮轴速度",f"{v[7]:.2f} m/s   /   {v[0]:.2f} s",WHITE)
        row(p,794,"整机平动",f"{v[10]:.2f} J",CYAN,growth(t,26.5))
        row(p,859,"计入各件转动",f"{v[9]:.2f} J",GOLD,growth(t,29.4))
        p.note(f"末端平动  ½ × {r['mass_kg']:.4f} kg × 8²，再计入其余 {r['other_J']:.2f} J。")

    def draw_brake(self,p,t):
        d=self.d
        r=d.braking
        v=d.road(t)
        p.code(80,385,"Python   /   pitch_model.py",["f, r, data = model()","state = f(q=q, v=v, a=a)","slip = v[0] + r * v[5]"],growth(t,39.5,4.4)*2.)
        row(p,623,"剩余动能",f"{v[9]:.2f} J",CYAN,growth(t,39.))
        row(p,704,"制动样本",f"{r['samples']:,} 个   /   {r['duration_s']:.2f} s",GOLD,growth(t,42.7))
        row(p,780,"峰值滑移",f"{r['rolling_error_mps']:.2e} m/s",MINT,growth(t,45.5))
        flag(p,t,864,True,"轮角衔接，速度降到接近零",50.87,.57)
        p.note("这里检验无滑动模型的一致性。实际刹停距离需要路测。")

    def draw_change(self,p,t):
        d=self.d
        v,pinch,x,k=d.swap(t)
        caption(p,393,"两侧共用轮毂电机和快拆板。",PAPER,1.,31)
        p.code(80,475,"Python   /   wheel_motion.py",["seam(which, part, pinch,","     offset, roll, side)"],growth(t,56.,4.9))
        row(p,661,"单片拨角",f"{pose.SWING*pinch:.1f}°",GOLD)
        row(p,730,"沿轴抽出",f"{x:.1f} mm",CYAN)
        row(p,803,"轮胎外径","80 mm   →   100 mm",PAPER,growth(t,60.4))
        flag(p,t,882,True,"轴向归位，两片松开",68.57,.47)
        p.note("换轮在架空状态演示，检查轴向行程和拨片反向转动。")

    def draw_grass(self,p,t):
        d=self.d
        j=d.field_index(t)
        a=d.sky[:,0]
        x=np.linspace(.36,5.3,711)
        caption(p,394,"地面起伏  /  mm        前进距离  /  m",SOFT,1.,27)
        g=unit_chart(p,488,194,(0.,5.3),(-15.,15.),[0.,1.,2.,3.,4.,5.],[-12.,0.,12.])
        from trail_contact import lawn
        g.trace(x,lawn(x*1000.),CYAN,growth(t,70.38,3.56),1.,3.1,False)
        pos=d.qfn(j)[0]
        chart_mark(g,pos,lawn(pos*1000.),GOLD)
        row(p,759,"原片路段","草地    泥沙    凹凸直道",WHITE,growth(t,72.),w=174)
        row(p,834,"当前距离",f"{pos:.2f} m",GOLD)
        p.note("用同一条高度曲线生成地面，也用它求接触。草叶只作显示。")

    def draw_clay(self,p,t):
        d=self.d
        q,j,ground,_,_,_=d.contact(t)
        caption(p,396,"轮轴不一定在接触点正上方。",PAPER,1.,34)
        caption(p,483,"把整圈胎纹，沿路面逐点投影。",SOFT,growth(t,84.2),28)
        row(p,582,"轮下地面",f"{ground:+.2f} mm",CYAN)
        row(p,672,"轮轴高度",f"{q[1]*1000.:.2f} mm",GOLD)
        row(p,758,"与竖直半径法之差",f"{q[1]*1000.-50.-ground:+.2f} mm",WHITE,growth(t,87.7),w=299)
        caption(p,857,"取刚好不会穿入路面的最低轴高。",MINT,growth(t,90.2),28)
        p.note("橙色标出胎面支点。模型按刚性几何接触，未计算泥沙沉陷。")

    def draw_tread(self,p,t):
        d=self.d
        q,j,ground,_,_,_=d.contact(t)
        p.code(80,391,"Python   /   trail_contact.py",["pads = support(x, spins)","z = max(pads[:, 0])"],growth(t,97.6,2.64))
        row(p,598,"左右轮外缘采样",f"{len(d.a['left'])+len(d.a['right']):,} 点",GOLD,w=279)
        row(p,684,"轮轴高度",f"{q[1]*1000.:.2f} mm",CYAN)
        row(p,768,"直道路面峰谷差",f"{d.spans[0]:.2f} mm",PAPER,growth(t,101.4),w=281)
        row(p,852,"直道轮轴峰谷差",f"{d.spans[1]:.2f} mm",GOLD,growth(t,103.5),w=281)
        p.note("轮轴几乎跟着地面上下动。下一步看重心。")

    def draw_legs(self,p,t):
        d=self.d
        q,j,ground,_,_,_=d.contact(t)
        x=q[1]*1000.-50.
        caption(p,392,"先算轮轴相对 50 mm 变了多少。",PAPER,1.,30)
        row(p,494,"轮轴变化",f"{x:+.2f} mm",GOLD)
        row(p,576,"目标竖向补偿",f"{x:+.2f} × 0.81  =  {x*.81:+.2f} mm",CYAN,growth(t,108.7),w=202,sz=28)
        p.code(80,654,"Python   /   trail_survey.uneven",["h, b = inverse((root_x + 1.1 * grade,","                root_z + .81 * (z - 50)))"],growth(t,110.,3.8),w=605,sz=23)
        row(p,847,"髋角与膝角",f"{np.rad2deg(q[3]):.2f}°   /   {np.rad2deg(q[4]):.2f}°",PAPER,growth(t,112.4))
        p.note("由轮轴位置反求关节角度。0.81 是旧片所用的几何补偿系数。")

    def draw_balance(self,p,t):
        d=self.d
        j=d.field_index(t)
        caption(p,386,"重心  =  各件质量 × 各件位置，求和后除以总质量",PAPER,1.,29)
        p.code(80,502,"Python   /   trail_contact.py",["base, pairs = pose(row)","weights, mass = groups(row[\"tire\"])","xyz = center(row)"],growth(t,120.4,5.7)*2.)
        row(p,726,"带越野轮",f"{d.result['mass']:.4f} kg",WHITE,growth(t,121.4))
        row(p,797,"补偿后重心高度",f"{d.cf(j)[2]:.2f} mm",CYAN,growth(t,124.2),w=262)
        row(p,868,"锁定髋膝的对照",f"{d.fixed(j)[2]:.2f} mm",GOLD,growth(t,128.4),w=262)
        p.note("两条轨迹按同一前进位置、同一轮角和车身俯仰逐帧配对。")

    def draw_sample(self,p,t):
        d=self.d
        stability(p,d,clip((d.field_index(t)-120.)/86.))
        p.note(f"同一套轮胎，重心起伏减少 {d.gain:.1%}。轮胎本身的贡献还需另测。")

    def draw_trial(self,p,t):
        d=self.d
        caption(p,390,"新试算  /  起伏 mm     横轴为补偿系数",SOFT,1.,28)
        sweep(p,d,growth(t,147.2,6.7))
        row(p,755,"原值  0.81",f"{d.nominal[1]:.2f} mm",GOLD,growth(t,149.1))
        row(p,826,"试值  1.40",f"{d.trial[1]:.2f} mm",MINT,growth(t,151.43))
        row(p,893,"试值  3.20",f"{d.stats[-1,1]:.2f} mm",PAPER,growth(t,154.3))
        p.note("只改竖向补偿。青线来自本次试算，右侧保留旧片动作。")

    def draw_risk(self,p,t):
        d=self.d
        caption(p,390,"关节峰值角速度  /  rad/s    横轴为补偿系数",SOFT,1.,27)
        sweep(p,d,1.,True)
        row(p,740,"0.81   →   1.40",f"{d.nominal[2]:.2f}   →   {d.trial[2]:.2f} rad/s",CYAN)
        flag(p,t,811,False,f"系数 4.0 在第 {d.breaks[0]['at']} 帧失去可行解",164.)
        caption(p,880,f"1.40 的俯仰力矩残差仍有 {d.trial[3]:.3f} N·m。",GOLD,growth(t,167.6),26)
        p.note("按 24 Hz 轨迹差分估算受力。平缓的曲线不能替代实车控制验证。")

    def draw_blend(self,p,t):
        d=self.d
        x=np.arange(225,241)
        err=(d.a["prior_clearance"]-d.a["clearance"])[225:241]
        change=d.changed["clearance"]
        caption(p,384,"姿态改了，旧记录却还沿用上一版外轮廓。",PAPER,1.,29)
        caption(p,451,"墙距误差  /  mm      原越野轨迹帧号",SOFT,1.,25)
        g=unit_chart(p,526.,155.,(225.,240.),(-.01,1.36),[225.,230.,235.,240.],[0.,.4,.8,1.2])
        k=growth(t,175.1,5.2)
        g.trace(x,err,RED,k,1.,3.4)
        row(p,762,f"{change['first']}–{change['last']} 帧",f"旧值最多偏 {change['max_mm']:.3f} mm",RED,growth(t,177.9))
        g.trace(x,np.zeros_like(x),CYAN,growth(t,181.,2.))
        flag(p,t,850,True,"改完关节角，再算外轮廓和间隙",182.3)
        p.note("重新投影全部 458 个姿态，15 帧的读数更新。原动作不变。")

    def draw_spring(self,p,t):
        d=self.d
        q,j,level,gap,z,guide=d.contact(t)
        speed=np.interp(j,np.arange(len(d.sky)),d.a["speed"])
        caption(p,386,"越野轮  /  80 mm 路沿",SOFT,1.,29)
        row(p,502,"起跳段初速",f"{d.a['speed'][240]:.2f} m/s",PAPER)
        row(p,584,"当前轮轴速度",f"{speed:.2f} m/s",CYAN)
        row(p,664,"距路沿水平距离",f"{d.lip-guide:.0f} mm",GOLD,w=271)
        row(p,751,"膝关节",f"{np.rad2deg(q[4]):+.1f}°",PAPER)
        caption(p,847,"轮底脱离地面，接触支撑结束。",MINT,growth(t,194.5,.44),29)
        p.note("复用原片越障解。画面做了慢放，模型数据按求解时刻读取。")

    def draw_edge(self,p,t):
        d=self.d
        a=d.margin
        j=d.field_index(t)
        x=np.arange(259,293)
        caption(p,391,"对照起跳地面  /  高度 mm     越野轨迹帧号",SOFT,1.,25)
        g=unit_chart(p,479.,193.,(259.,292.),(0.,191.),[259,267,275,283,292],[0.,40.,80.,120.,160.])
        g.limit(80.,GOLD)
        g.trace(x,d.sky[x,1]*1.e3-50.,CYAN,clip((j-259.)/33.),1.,3.15,True,True)
        row(p,748,"轮底最高",f"{a['clearance_mm']:.1f} mm",CYAN,growth(t,199.7))
        row(p,819,"跨边缘最小净空",f"{a['minimum_tread_mm']:.2f} mm",MINT,growth(t,202.7),w=280)
        caption(p,890,"按左右两侧胎纹顶点分别检查。",SOFT,growth(t,204.4),26)
        p.note("净空取原片轮轴距边缘 51 mm 内的离散帧，未计轮胎变形。")

    def draw_carry(self,p,t):
        d=self.d
        q,j,level,gap,z,guide=d.contact(t)
        dx=guide-d.sky[d.result["land"],0]*1.e3
        caption(p,396,"着地后继续滚动，到前壳碰墙为止。",PAPER,1.,32)
        row(p,497,"前进距离",f"{dx:.1f} mm",CYAN)
        row(p,582,"车身到墙",f"{gap:.1f} mm",GOLD)
        progress(p,80,716,546,clip(dx/d.margin["after_jump_mm"]),"落地","第一次接触",GOLD)
        caption(p,863,"车头与墙相遇，前进距离在这里量。",MINT,growth(t,215.,.67),29)
        p.note("按移动部件最靠前的点查墙距，用几何限制控制动作。")

    def draw_contact(self,p,t):
        d=self.d
        q,j,level,gap,z,guide=d.contact(t)
        caption(p,389,"碰壁后，支撑从轮胎移到机壳。",PAPER,1.,30)
        row(p,493,"机身俯仰",f"{np.rad2deg(q[2]):z.1f}°",GOLD)
        row(p,583,"轮底离路面",f"{max(0.,q[1]*1.e3-50.-level):.1f} mm",CYAN)
        row(p,664,"最低点离地",f"{abs(z-level):.2f} mm",MINT,growth(t,222.7))
        caption(p,790,"把每个姿态压回接触面。",PAPER,growth(t,223.2),29)
        caption(p,850,"外壳触地时，轮子可以悬空。",SOFT,growth(t,226.1),28)
        p.note("此段按参考姿态与接触约束设计，未对实物碰撞求解。")

    def draw_back(self,p,t):
        d=self.d
        j=d.field_index(t)
        x=np.arange(330,421)
        caption(p,393,"整机俯仰  /  °       原越野轨迹帧号",SOFT,1.,27)
        g=unit_chart(p,490.,191.,(330.,420.),(0.,130.),[330,350,370,390,420],[0.,40.,80.,120.])
        g.trace(x,np.rad2deg(d.sky[x,2]),GOLD,clip((j-330.)/90.),1.,3.2,True,True)
        row(p,771,"最大俯仰",f"{np.rad2deg(d.margin['down_rad']):.1f}°",GOLD)
        row(p,852,"当前俯仰",f"{np.rad2deg(d.qfn(j)[2]):.1f}°",CYAN)
        p.note("复位动作校验着地和姿态。自主恢复控制还需接入真机。")

    def draw_reject(self,p,t):
        caption(p,388,"复制动作记录，故意改坏其中一项。",SOFT,1.,28)
        flag(p,t,510,False,"让车身穿墙 1 mm",244.72)
        flag(p,t,603,False,"让落地帧悬空 3 mm",246.67)
        flag(p,t,696,False,"抹去倒地姿态",248.47)
        flag(p,t,837,True,"三次都在对应条件被拦下",251.)
        p.note("逐项注入故障，核对每次报错的原因。")

    def draw_seats(self,p,t):
        d=self.d
        v=d.impact
        m=v["current"][0]
        caption(p,384,"独立跌落假设  /  头部支座",SOFT,1.,29)
        row(p,493,"头部质量上界",f"{v['head_kg']*1000.:.1f} g",PAPER)
        row(p,575,"落差与偏心",f"{v['drop_m']*1.e3:.0f} mm   /   {v['arm_mm']:.0f} mm",PAPER,growth(t,255.3))
        row(p,657,"缓冲行程",f"{m['stop_mm']:.1f} mm",GOLD,growth(t,257.2))
        row(p,741,"最大单点增载",f"{m['max_N']:.1f} N   /   限值 {m['limit_N']:.1f} N",RED,growth(t,260.2),w=231)
        flag(p,t,854,False,"三点支撑，最不利情况越界",263.4)
        p.note("峰均比取 2，安全系数 1.8。只查轴向受力和单向偏心。")

    def draw_drop(self,p,t):
        d=self.d
        m=d.impact["current"]
        v=d.impact["upper_440g"]
        caption(p,390,"单点增载  /  N     缓冲行程  /  mm",SOFT,1.,27)
        shock_plot(p,d,growth(t,269.,3.3),growth(t,267.1,1.93))
        row(p,751,"3.0 → 3.5 mm",f"{m[0]['max_N']:.1f} → {m[1]['max_N']:.1f} N",MINT,growth(t,269.7))
        row(p,817,"临界有效行程",f"{m[0]['critical_mm']:.3f} mm",CYAN,growth(t,271.5))
        row(p,886,"上界改为 440 g",f"需 {v[0]['critical_mm']:.3f} mm",GOLD,growth(t,274.3),w=291)
        p.note("由 Z3 和同一载荷公式互查。疲劳、预紧及实际跌落均未验证。")

    def draw_touch(self,p,t):
        d=self.d
        a=d.example(t)[0]
        caption(p,388,"两处相交体积之和  /  mm³     偏航角  /  °",SOFT,1.,26)
        volume=intersect(p,d,a)
        row(p,754,"头部偏航",f"{a:.2f}°",GOLD)
        row(p,823,"相交体积",f"{volume:.2f} mm³",RED if volume>.001 else CYAN)
        if 287.<t<292.62:
            p.verdict(80,892,False,"头壳与左大腿内壳相交",gate(t,287.1,292.5,.62),sz=26)
        p.note("固定收腿姿态，重算 57 个偏航角。黄色为 14° 时的实体交集。")

    def draw_gate(self,p,t):
        d=self.d
        q,a=d.turn(t)
        h=d.fold
        caption(p,395,"折叠之前，先检查云台能不能放行。",SOFT,1.,29)
        row(p,488,"偏航角门限",f"±{h['release_deg']:.2f}°",GOLD)
        row(p,565,"残余角速度","不超过 0.24°/s",CYAN,growth(t,295.1))
        row(p,647,"还需要","机身有外部支撑",PAPER,growth(t,296.3))
        row(p,734,"偏航指令",f"{a:.2f}°",CYAN,growth(t,298.9))
        if t<303.5:
            p.verdict(80,850,False,"偏航 0.21° 的反例被拒绝",gate(t,296.8,303.4,.64))
        else:
            flag(p,t,850,True,"角度、角速度与支撑同时满足",303.96)
        p.note("fold_pose.setpoint 先回中，再检查放行条件。这里演示模型联锁。")

    def draw_fold(self,p,t):
        d=self.d
        s=d.clean
        caption(p,390,"沿收腿路径，再查同一对壳体。",PAPER,1.,30)
        p.code(80,486,"Python   /   fold_pose.py",["hip, knee = folded_pose(u)","allowed = authorize(yaw, rate, held)"],growth(t,307.2,2.7))
        k=growth(t,307.2,4.)
        count=1+round(k*(len(s)-1))
        row(p,686,"本次回中抽查",f"{count}   /   {len(s)} 个姿态",CYAN)
        row(p,762,"最大相交体积",f"{s[:count,1:].sum(1).max():.2f} mm³",MINT)
        row(p,849,"原整机扫描下界",f"{d.fold['reference']:.3f} mm",GOLD,growth(t,312.4),w=270)
        p.note("原扫描用几何包络和关节采样，未计加工误差。")

    def draw_camera(self,p,t):
        info=self.d.camera
        caption(p,392,"原 Teardown  /  停车接复位",SOFT,1.,28)
        row(p,490,"车轮位置和相位","前后相同",PAPER)
        row(p,574,"瞄准点 X",f"{info['aim'][0]:.2f}  →  {info['aim'][1]:.2f} mm",GOLD,growth(t,320.6))
        row(p,655,"原轮轴投影偏差",f"{info['old_px']:.2f} px",RED,growth(t,322.2),w=267)
        k=growth(t,322.4,1.26)*(1.-growth(t,327.4,3.))
        u=360.
        v=801.
        delta=info["old_px"]*k+info["projected_px"]*(1.-k)
        for x,col in ((u,CYAN),(u-7.*delta,RED if delta>.75 else MINT)):
            p.line(x,v-45.,x,v+36.,col,1.,3.3)
            p.dot(x,v,12.5,col,1.,2.6)
        caption(p,874,f"轮轴投影差  /  放大 7 倍             {delta:.3f} px",PAPER,1.,27)
        p.note("把视角和地面纹理接回上一帧。下图演示修正方向。")

    def draw_final(self,p,t):
        d=self.d
        c=d.camera
        caption(p,388,"解码原片，比较第 2619 和 2620 帧。",PAPER,1.,30)
        row(p,501,"原版机位",f"{c['old_px']:.2f} px",RED)
        row(p,573,"调整后投影差",f"{c['projected_px']:.3f} px",GOLD,growth(t,334.))
        row(p,652,"成片配准偏差",f"{c['decoded_px']:.3f} px",MINT,growth(t,336.8))
        flag(p,t,747,True,"画面偏差小于 0.75 px",338.3)
        flag(p,t,845,False,f"人为平移 21 px，检出 {c['altered_px']:.2f} px",342.)
        p.note("用整机图块做相位相关。单看模型坐标，发现不了成片跳动。")
