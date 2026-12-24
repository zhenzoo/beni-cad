from __future__ import annotations
from chapters import *
import stack_geometry as F


def tuned(p,data,y,k=1.):
    s=np.arange(1,5)
    vals=np.asarray([row[1] for row in data])
    q=unit_chart(p,y,211,(1.,4.),(0.,2.25),s,[0.,.5,1.,1.5,2.])
    q.trace(s,vals,GOLD,k,area=True)
    for j in range(4):
        a=ramp(k*3.,j-.16,j+.08)
        col=(PAPER,PAPER,MINT,RED)[j]
        p.dot(q.x(s[j]),q.y(vals[j]),6.25,col,a)
        x=q.x(s[j])+(23 if not j else 0)
        p.text(f"{vals[j]:.5f}",x,q.y(vals[j])-41,24,col,"bold",a=a,width=114,align=.5)


def spot(p,cam,xyz,k,a,c=CYAN,r=8.):
    if a<.001:
        return
    for i,(u,v) in enumerate(cam.project(xyz)):
        if u>771. and u<1886. and v>65. and v<1030.:
            d=ramp(k*len(xyz),i,i+1)
            p.dot(u,v,r+2.4,INK,a*d*.66)
            p.dot(u,v,r,c,a*d*.97)


def network(p,cam,panel,nets,colors,k,a,gap=0.,width=3.8):
    if a<.001:
        return
    for name,color in zip(nets,colors,strict=True):
        segs=panel.trace[name]
        for index,(layer,pts) in enumerate(segs):
            w=(.5*(len(panel.foil)-1)-layer)*gap
            loc=cam.project(pts+w*panel.axis)
            traced(p,loc,clip(k*len(segs)-index),color,a,width)
        for v in panel.vias:
            if v["net"]!=name:
                continue
            u=[v["lo"],v["hi"]]
            dz=gap*(.5*(len(panel.foil)-1)-np.array(u))
            pts=panel.loc(v["x"],v["y"],u)+np.outer(dz,panel.axis)
            a0,b0=cam.project(pts)
            p.line(*a0,*b0,color,a*k,2.9)
            for q in (a0,b0):
                p.rings(*q,a*k,color,7.)


def pair(p,cam,x,y,a,c=CYAN):
    if a<.001:
        return
    start,end=cam.project([x,y])
    p.line(*start,*end,INK,a*.87,6.)
    p.line(*start,*end,c,a,2.85)
    for v in (start,end):
        p.rings(*v,a,c,9.)


def height(t):
    return gate(t,10.2,21.8,2.88)


def spread(t):
    return 2.52*gate(t,38.6,80.9,6.8)


def layers(t):
    return 1.48*gate(t,133.44,144.64,3.94)


class Film(Sequence):
    key="A07"
    name="board-stack"
    opener=("Board *stack","头部板卡与信号验证")
    closing=("Trace *the path","从感光面追到主控")
    runtime=280.
    chapters=((0.,"layers","Into *the head","先看三块板"),
              (10.,"datum","Shift *the stack","两块板往上移"),
              (23.,"census","Count *the parts","九块板，多少装配位？"),
              (35.,"cad","Build *it again","把感光板重新做一遍"),
              (49.,"scale","Check *the reading","同一片铜，两个体积？"),
              (64.,"foil","One *missing foil","抽走第四层会怎样？"),
              (76.,"post","One *lost via","再去掉一根孔铜"),
              (91.,"socket","Edge *to edge","首尾两针隔多远？"),
              (104.,"fold","After *the fold","排线折回，针序也翻转"),
              (116.,"isp","Image *processor","从影像处理器到内存"),
              (130.,"pair","Tuning *in pairs","两条线相差多长？"),
              (143.,"choice","Four *routes","为何留下第三轮？"),
              (153.,"paste","Solder *paste","开口相同，钢网多厚？"),
              (166.,"inter","Between *boards","从影像板转上主控板"),
              (180.,"ram","Find *the memory","沿 X5 找到 LPDDR4"),
              (196.,"caps","Flip *the board","背面的电容怎么摆？"),
              (209.,"heat","Trace *the heat","芯片上方还有一层"),
              (223.,"rate","Every *frame","原始数据走得通吗？"),
              (239.,"budget","After *encoding","先编码，再传输"),
              (250.,"clock","A smaller *window","时钟余量还有多少？"),
              (263.,"rules","What *we know","板卡验证走到哪一步？"))
    stops=(1.,6.,9.,12.4,15.7,20.3,23.7,26.6,31.3,34.2,36.5,40.,43.,46.3,49.5,52.2,55.4,58.6,
           62.1,65.,68.3,72.,75.,78.6,80.7,82.7,85.,87.7,90.2,92.2,95.6,98.8,102.3,106.2,109.3,113.7,
           117.4,120.7,124.6,127.9,130.6,133.2,136.1,138.6,142.,145.,149.2,152.3,155.3,158.7,161.1,164.2,
           167.2,171.5,174.4,177.1,181.5,184.7,188.1,192.8,195.2,198.6,201.5,205.8,208.4,211.3,215.8,218.6,
           222.,225.4,228.8,232.6,236.5,240.5,243.7,247.9,251.4,255.8,259.,261.,264.,268.,272.,276.,279.)
    audio=((.6,"focus"),(4.3,"air"),(8.5,"glass"),(11.2,"servo"),(14.5,"contact"),(17.1,"tap"),(20.5,"seat"),
           (23.7,"pulse"),(26.1,"row"),(29.3,"row"),(32.7,"focus"),(35.5,"glass"),(38.6,"servo"),
           (41.2,"row"),(43.9,"pulse"),(47.1,"seat"),(50.3,"tap"),(52.7,"fail"),(55.2,"air"),(59.1,"ok"),
           (63.7,"focus"),(66.2,"soft"),(69.1,"fail"),(72.9,"seat"),(76.6,"servo"),(79.5,"air"),
           (82.5,"contact"),(84.6,"fail"),(87.8,"ok"),(91.2,"air"),(94.3,"tap"),(98.5,"row"),(101.7,"pulse"),
           (104.4,"glass"),(107.3,"fail"),(110.6,"ok"),(113.4,"air"),(116.2,"seat"),(119.8,"focus"),
           (122.9,"servo"),(126.6,"row"),(130.5,"pulse"),(134.2,"tap"),(138.2,"row"),(141.1,"glass"),
           (143.7,"row"),(145.1,"row"),(147.5,"ok"),(149.6,"fail"),(153.6,"air"),(156.4,"tap"),
           (158.6,"fail"),(161.,"servo"),(164.1,"ok"),(166.7,"focus"),(170.2,"pulse"),(173.8,"contact"),
           (176.1,"fail"),(178.4,"ok"),(181.3,"air"),(184.7,"tap"),(188.4,"row"),(191.8,"seat"),
           (195.1,"servo"),(199.,"row"),(202.,"row"),(206.4,"ok"),(209.1,"glass"),(212.4,"focus"),
           (216.2,"servo"),(219.8,"seat"),(222.7,"soft"),(225.3,"pulse"),(229.1,"tap"),(232.8,"fail"),
           (236.1,"ok"),(239.5,"air"),(242.5,"row"),(246.7,"ok"),(250.2,"glass"),(253.7,"pulse"),
           (256.6,"fail"),(259.2,"ok"),(262.7,"air"),(266.2,"row"),(269.8,"tap"),(273.1,"seat"),(277.4,"rise"))
    veils=((0.,0.),(7.,.78),(12.,.95),(266.,.88),(280.,0.))
    track=((0.,HOME),
           (5.1,Cam((29.,0.,157.),302.,19.,15.,.651)),(10.,Cam((23.,0.,188.),207.,64.,17.,.671)),
           (14.,Cam((17.,0.,186.),183.,84.,6.,.674)),(19.4,Cam((17.,0.,186.),183.,89.,6.,.674)),
           (23.2,Cam((16.,0.,187.),212.,68.,16.,.677)),(28.8,Cam((18.,0.,189.),205.,31.,29.,.674)),
           (33.3,Cam((43.,0.,180.),115.,12.,12.,.677)),(37.7,Cam((53.54,0.,176.65),57.,4.,5.,.681)),
           (42.7,Cam((53.54,0.,176.65),68.,43.,23.,.683)),(48.4,Cam((53.54,0.,176.65),68.,60.,14.,.682)),
           (55.7,Cam((53.54,0.,176.65),61.,48.,7.,.681)),(62.,Cam((53.54,0.,176.65),65.,72.,12.,.684)),
           (66.4,Cam((53.54,0.,176.65),75.,110.,10.,.698)),(71.,Cam((53.54,0.,176.65),75.,121.,7.,.695)),
           (76.3,Cam((53.8,2.,175.),64.,83.,12.,.68)),(80.7,Cam((53.54,5.2,170.3),14.,55.,9.,.68)),
           (84.2,Cam((53.55,5.3,169.96),2.4,76.,15.,.677,.5,87.)),
           (88.6,Cam((53.55,5.3,169.95),3.15,94.,-7.,.677,.5,97.)),
           (94.8,Cam((53.3,0.,176.8),56.,164.,13.,.679)),(99.2,Cam((53.2,0.,179.1),26.,183.,8.,.676)),
           (104.,Cam((50.2,0.,178.),46.,218.,13.,.686)),(108.4,Cam((43.,0.,176.3),61.,268.,-4.,.68)),
           (113.2,Cam((31.,0.,178.),63.,322.,32.,.677)),(116.6,Cam((20.,0.,178.),110.,341.,45.,.677)),
           (121.2,Cam((3.,0.,179.),67.,357.,72.,.681)),(124.,Cam((2.6,-6.,179.),82.,360.,80.,.682)),
           (128.1,Cam((4.,-13.7,179.),55.,365.,64.,.676)),(131.5,Cam((2.,-8.,179.),74.,369.,58.,.676)),
           (136.7,Cam((1.,-8.,180.),73.,414.,33.,.681)),(141.5,Cam((1.,-9.,183.),41.,444.,31.,.686)),
           (145.7,Cam((1.,-7.,179.),72.,417.,68.,.683)),(149.8,Cam((2.,0.,179.),134.,380.,68.,.682)),
           (154.1,Cam((1.,17.,179.),45.,377.,73.,.673)),(158.,Cam((-.242,15.4,178.95),10.,374.,83.,.678)),
           (162.6,Cam((-.242,15.4,178.95),9.,344.,74.,.678)),(167.1,Cam((-5.,8.,179.),63.,322.,55.,.678)),
           (170.6,Cam((-10.,4.,180.),49.,276.,22.,.68)),(174.8,Cam((-17.,4.7,186.),73.,220.,9.,.677)),
           (178.4,Cam((-16.,5.4,192.),51.,151.,-28.,.677)),(182.5,Cam((-3.,0.,194.),135.,114.,22.,.678)),
           (186.6,Cam((5.7,1.3,195.),70.,42.,64.,.681)),(189.5,Cam((5.,-5.,195.),93.,16.,75.,.674)),
           (193.8,Cam((5.4,-11.7,195.),65.,3.,58.,.638)),(197.3,Cam((2.,-9.,194.),130.,13.,9.,.674)),
           (201.6,Cam((4.,-6.,193.),105.,28.,-54.,.681)),(206.9,Cam((3.,-7.,193.),76.,8.,-84.,.683)),
           (211.8,Cam((4.,1.,194.),97.,42.,21.,.684)),(216.2,Cam((6.,1.3,199.),65.,65.,9.,.681)),
           (220.1,Cam((4.,1.,195.),73.,94.,6.,.684)),(224.8,Cam((20.,0.,187.),177.,73.,14.,.678)),
           (229.6,Cam((47.,0.,177.),101.,66.,17.,.673)),(234.,Cam((35.,0.,177.),99.,49.,25.,.678)),
           (239.1,Cam((3.,0.,179.),101.,26.,25.,.67)),(244.,Cam((-11.,5.,186.),91.,51.,10.,.678)),
           (249.7,Cam((2.,0.,194.),131.,84.,21.,.676)),(254.6,Cam((3.,0.,192.),113.,56.,46.,.674)),
           (260.,Cam((7.,0.,195.),90.,12.,69.,.685)),(264.7,Cam((16.,0.,187.),177.,42.,36.,.679)),
           (270.3,Cam((16.,0.,187.),222.,63.,13.,.676)),(275.2,Cam((20.,0.,153.),386.,49.,16.,.659)),(280.,HOME))

    @staticmethod
    def register(g):
        F.attach(g)

    def prepare(self):
        g=self.g
        self.sources=F.files()
        self.receipt=F.evidence(g)
        self.zk=g.audit
        self.metrics=self.zk["stats"]
        self.foreign=g.history
        self.negative=self.zk["negative"]
        self.ports=self.zk["mating"]
        self.land=self.zk["land"]
        self.timing=self.zk["timing"]
        self.socket=self.land["span"]
        self.width=self.zk["pairs"][0]
        self.best=self.width["delta"]
        self.loops=self.foreign["tune"]
        self.tics=self.foreign["thermal"]["PCB_CPU_U1_Case"]
        self.lift=g.sensor["lift"]
        self.cmos,self.isp,self.cpu=[g.panels[k] for k in ("Sensor","ISP","CPU")]
        self.unit=g.named("example_via")
        self.board=g.starts("PCB_CPU_")
        self.process=g.starts("PCB_ISP_")
        self.raw=g.starts("PCB_Sensor_")&~g.starts("PCB_Sensor_Copper_","PCB_Sensor_Vias")
        self.active=self.raw|self.board|self.process
        self.mobile=g.starts("Head_Flex_Image","Head_Flex_Bridge")
        self.moat=g.starts("Head_Flex_Image")
        self.up=g.starts("Head_Flex_Bridge")
        self.tubes=g.named("native_Vias")
        self.planes=[g.named("native_Copper_"+str(i+1).zfill(2)) for i in range(8)]
        self.inner=[g.named("PCB_ISP_Copper_"+str(i+1).zfill(2)) for i in range(12)]
        self.die=g.starts("PCB_Sensor_U1")
        self.x5=g.starts("PCB_CPU_U1_")
        self.lp4=g.starts("PCB_CPU_U2_","PCB_CPU_Set_F_U2_")
        self.a350=g.starts("PCB_ISP_U1_")
        self.lp5=g.starts("PCB_ISP_U2_","PCB_ISP_Set_F_U2_")
        self.pmu=g.starts("PCB_ISP_U4_")
        self.contact=g.starts("PCB_Sensor_JF_")
        self.izif=g.starts("PCB_ISP_JX_")
        self.jzif=g.starts("PCB_CPU_JI_")
        self.couple=g.starts("PCB_ISP_JF_")
        self.hats=g.starts("Head_X5","Head_ISP")
        self.flow=g.starts("Head_Fan")
        self.extra=g.starts("PCB_Mic","PCB_UWB_","PCB_Eye")
        self.spreader=g.named("Head_X5Pad")
        self.lower=g.named("Head_X5Plate")
        self.fins=g.named("Head_X5Fins")
        self.heat=self.spreader|self.lower|self.fins
        self.glass=g.starts("Head_Prime_")
        self.mech=g.starts("Head_Post")
        self.skin=self.exterior&~(self.hats|self.flow|self.glass)
        self.other=self.skin&~self.head
        self.case=self.skin&self.head
        self.toe=g.named("Head_Prime_Barrel")
        self.hero=self.exterior&self.head
        self.markup=self.cmos.post(g.sensor["via"])
        self.terminals=self.cmos.link("JF")
        self.pads=np.asarray([self.cpu.at(q["u"],q["v"],-self.cpu.b["thickness"]*.5-.15)
                              for q in self.cpu.pieces.values() if q.get("location_basis")=="X5 V1P2 STEP"])
        self.ji=self.cpu.link("JI")
        self.jx=self.isp.link("JX")
        self.gap=np.array([p for p in self.cmos.vias if p["lo"]<=3<=p["hi"]],dtype=object)
        self.shifted=self.cmos.loc([p["x"] for p in self.gap],[p["y"] for p in self.gap],3)
        self.paste=self.isp.loc(*self.land["pin"],0)
        self.shield=self.cmos.loc(0.,0.,3)
        self.wires=self.zk["pairs"]
        self.vol=g.vol[3]
        self.rawerr=(self.vol[3]-self.vol[2])/self.vol[2]*100.
        self.relief=np.max(abs(g.vol[:,2]-g.vol[:,1]))
        self.candidates=sum(r["components"] for r in self.metrics.values())
        self.edges=sum(t["islands"] for t in self.metrics.values())
        ensure(self.negative["absent_foil"]["unmatched"]==len(self.gap),"missing via links")
        ensure(len(self.ji)==len(self.jx)==28,"bridge")
        ensure(len(self.pads)==166 and self.width["net"]==F.PAIR[0],"routes")
        ensure(np.max(abs(self.g.vol[:,4]-self.g.vol[:,2]))<.003 and self.rawerr>50.,"volume probe")
        ensure(abs(self.vol[1]-self.vol[2])<1e-6,"measured copper")
        self.conclusion=(("主摄 / 板间",f"{len(self.terminals)} 针与 {len(self.ji)} 针",GOLD),
                         (f"{len(self.wires)} 对差分路线",f"最大长度差 {self.best:.5f} mm",CYAN),
                         ("仍需实测","原板互连、时序和眼图"))

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,span=472.,az=29.-4.*ramp(t,0.,4.5),el=19.,cx=.625),k)
        s.body(1.-.48*k,.67*k)
        s.show(self.hero,1.-.91*k,2)
        s.show(self.active|self.mobile|self.tubes,k,0)
        for q in self.planes:
            s.show(q,k,0)
        s.mark(self.x5|self.a350|self.die,.71*k,WARM)
        s.mark(self.mobile,.79*k,ICE)
        s.mark(self.board&~self.x5,.21*k,ICE)
        s.show(self.mech,k,1,.31*k)

    def hero_graph(self,p,a):
        p.save(a,label="routing")
        caption(p,391,"四轮布线  /  最大长度差  /  mm",SOFT,1.,27)
        tuned(p,self.loops,504)
        caption(p,796,f"{len(self.wires)} 对差分线，保留第三轮",PAPER,1.,31)
        caption(p,861,f"{self.best:.5f} mm",GOLD,1.,54)
        p.restore()

    def animate(self,s,t):
        g=self.g
        origin=height(t)
        clear=gate(t,1.9,279.,7.)
        cover=gate(t,4.5,276.5,5.2)
        doors=gate(t,7.7,273.,3.9)
        s.ground=1.-clear
        s.limit=.462+.059*gate(t,20.,259.,4.5)
        s.show(self.other,1.-clear,2,.41*clear)
        s.show(self.case,1.-cover,2,.34*cover)
        s.show(self.glass,1.-doors,2,.17*doors)
        s.show((self.flow|self.hats)&self.exterior,1.-cover,2)
        s.mark(self.toe,.58*gate(t,1.4,10.,3.4),WARM)
        stack=gate(t,5.4,31.6,5.)+gate(t,259.,276.4,4.7)
        top=gate(t,21.,32.5,3.4)+gate(t,260.,274.4,4.)
        s.show(self.extra,top,1,.19)
        s.mark(self.extra,.3*gate(t,25.,29.,1.7),ICE)
        s.show(self.mech,stack,1,.25)
        sensor=gate(t,6.,115.,4.6)+gate(t,220.,275.,5.)
        image=gate(t,21.8,33.,3.)+gate(t,100.,119.,4.2)+gate(t,221.,274.,4.4)
        upper=gate(t,21.8,31.5,3.)+gate(t,164.3,188.,5.)+gate(t,221.,274.,4.4)
        low=gate(t,5.9,33.,5.)+gate(t,105.,181.,5.)+gate(t,220.,275.,4.6)
        high=gate(t,6.5,29.9,4.6)+gate(t,171.,275.,5.)
        s.show(self.board,high,2 if 16.<t<100. else 0)
        s.show(self.process,low,1 if t<100. or t>170. else 0)
        s.mark(self.x5,.56*gate(t,7.6,28.,3.)+.67*gate(t,180.,191.,3.)+.51*gate(t,241.,263.,4.5),WARM)
        s.mark(self.lp4,.58*gate(t,187.3,197.,3.5),ICE)
        s.mark(self.a350,.63*gate(t,7.,29.,3.)+.52*gate(t,114.,125.,3.4)+.66*gate(t,233.,246.,4.5),WARM)
        s.mark(self.lp5,.54*gate(t,121.,133.,3.7),ICE)
        s.mark(self.pmu,.78*gate(t,151.,164.,3.),WARM)
        if t<24.:
            s.shift(self.board|self.process|self.mech,(0.,0.,-origin*self.lift))
            if t>10.:
                h=gate(t,10.9,22.7,2.)
                base=self.cpu.root+[-35.,0.,0.]
                s.overlay(pair,s.cam,base-[0.,0.,self.lift],base,h,GOLD)
        if 186.<t<196.:
            d=gate(t,186.6,195.2,2.5)
            s.overlay(pair,s.cam,s.fix("PCB_CPU_U1_Case"),s.fix("PCB_CPU_U2_Case"),d,GOLD)
        if 198.4<t<209.:
            s.overlay(spot,s.cam,self.pads,growth(t,199.3,6.3),gate(t,198.6,208.9,1.76),CYAN,4.7)
        s.show(self.moat,image,2 if 93.<t<210. else 1)
        s.show(self.up,upper,2 if 130.<t<210. else 1)
        s.mark(self.moat,.48*gate(t,99.,117.,3.)+.47*gate(t,226.,239.,4.),WARM)
        s.mark(self.up,.57*gate(t,168.,184.,4.3)+.54*gate(t,239.,250.,3.9),ICE)
        s.mark(self.couple,.64*gate(t,109.,118.,3.),ICE)
        s.mark(self.izif,.73*gate(t,166.,175.,2.9),WARM)
        s.mark(self.jzif,.73*gate(t,171.,181.,2.9),ICE)
        if 164.<t<182.:
            flip=gate(t,174.6,177.5,.72)
            h=gate(t,165.,181.2,2.9)
            for i,(j,c) in enumerate([(26,CYAN),(25,GOLD)]):
                s.pin(self.jx[1+i],a=h,c=c,r=11.)
                s.pin(self.ji[j],a=h,c=tint(c,RED,flip),r=10.)
            s.mark(self.jzif,.55*h+.4*flip,np.asarray(ICE)*(1.-flip)+np.asarray(HOT)*flip)
        for panel,when,tinting in ((self.isp,gate(t,164.,172.8,2.9),164.8),(self.cpu,gate(t,174.5,183.,2.8),175.1)):
            if when:
                s.overlay(network,s.cam,panel,F.DIFF,(CYAN,GOLD),growth(t,tinting,3.),when)
        s.metrics.update(lift_mm=self.lift*(1.-origin),layer_gap=spread(t),isp_spread=layers(t))
        pull=spread(t)
        opened=gate(t,36.8,94.4,3.3)
        via=gate(t,77.1,92.,3.9)
        s.show(self.raw,sensor*(1.-opened),1 if 35.<t<101. else 0)
        s.mark(self.die,.58*gate(t,6.,36.,4.)+.68*gate(t,222.,236.,4.),WARM)
        s.mark(self.contact,.57*gate(t,93.,109.,4.),WARM)
        s.show(self.tubes,sensor*(1.-opened),1 if 35.<t<101. else 0)
        lost=gate(t,65.3,74.9,2.7)
        for i,layer in enumerate(self.planes):
            axis=(3.5-i)*pull
            if i==3:
                s.mark(layer,.93*gate(t,44.,75.5,3.),WARM)
            if i in (0,7):
                s.mark(layer,.53*via,ICE)
            showcase=gate(t,44.5,77.,4.)
            alpha=1.-.69*showcase if i!=3 else 1.-lost
            s.show(layer,sensor*(1.-.76*via)*alpha,2 if i==3 and 36.<t<77. else 0)
            if pull:
                s.shift(layer,(axis,0.,lost*14. if i==3 else 0.))
        glow=gate(t,45.,65.9,2.8)+gate(t,73.1,77.,1.4)
        if glow:
            s.overlay(spot,s.cam,self.shifted+[.5*pull,0.,lost*14.],growth(t,45.,4.1),glow*(1.-lost),GOLD,5.5)
        h=gate(t,67.2,73.7,1.36)
        if h:
            s.overlay(spot,s.cam,self.shifted+[.5*pull,0.,0.],growth(t,67.5,2.1),h,RED,6.6)
        broken=gate(t,83.2,87.9,1.26)
        s.show(self.unit,via*(1.-broken),2)
        s.mark(self.unit,.71,JADE)
        s.props[self.unit,0]=.64
        if 81.<t<90.8:
            for p in self.markup:
                s.pin(p,a=gate(t,81.,90.5,1.6),c=tint(MINT,RED,broken),r=18.)
        if 93.<t<111.:
            k=gate(t,94.,105.,3.2)
            s.overlay(spot,s.cam,self.terminals,growth(t,94.8,4.4),k,GOLD,5.6)
            s.overlay(pair,s.cam,self.terminals[0],self.terminals[-1],gate(t,98.7,105.,1.6),CYAN)
        if 103.6<t<116.:
            fail=gate(t,105.,110.6,1.4)
            h=gate(t,103.9,115.6,2.)
            s.mark(self.moat,h*.68,np.asarray(WARM)*(1.-fail)+np.asarray(HOT)*fail)
            s.pin(self.terminals[25],a=h,c=tint(CYAN,RED,fail),r=14.)
            s.pin(self.isp.pad("JF",2),a=h,c=tint(CYAN,RED,fail),r=14.)
        if 127.<t<167.:
            flat=gate(t,129.6,148.2,3.72)
            mask=gate(t,154.,165.8,3.62)
            base=max(mask,flat)
            copper=g.starts("PCB_ISP_Copper_")
            s.show(self.process&~copper,low*(1.-base),1)
            s.show(self.pmu,low*(1.-mask)*(1.-flat),1)
            step=layers(t)
            for j,q in enumerate(self.inner):
                s.shift(q,(0.,0.,(5.5-j)*step))
                s.mark(q,.11*flat,ICE)
            if flat:
                s.overlay(network,s.cam,self.isp,F.PAIR,(GOLD,CYAN),growth(t,132.,4.7),flat,step,4.2)
            if mask:
                s.pin(self.paste,a=mask,c=tint(RED,MINT,growth(t,159.,2.3)),r=22.)
        d=gate(t,209.,226.,4.42)
        if d:
            u=gate(t,211.,220.2,3.1)
            for i,q in enumerate((self.spreader,self.lower,self.fins)):
                s.show(q,d,1)
                s.shift(q,(0.,0.,(2.7+3.4*i)*u))
                s.mark(q,.59 if not i else .29,(ICE,WARM,ICE)[i])
            s.mark(self.x5,d*.54,WARM)
            s.pin(s.fix("Head_X5Pad"),a=gate(t,213.,220.,1.8),c=CYAN,r=14.)
        if 261.<t<275.:
            s.show(self.hats,gate(t,262.,274.8,3.9),1)
            s.show(self.hats&self.exterior,max(1.-cover,gate(t,262.,274.8,3.9)),1)
            s.show(self.flow,gate(t,261.,272.3,4.3),1,.32)
            s.show(self.flow&self.exterior,max(1.-cover,gate(t,261.,273.,4.3)),1)

    def draw_layers(self,p,t):
        caption(p,393,"一帧画面，要走过三块板。",PAPER,1.,36)
        for j,(title,name) in enumerate((("主摄感光板","接收光信号"),("影像板","A350   /   处理图像"),("主控板","X5   /   计算与控制"))):
            k=growth(t,1.1+j*2.05,1.53)
            row(p,513+90*j,title,name,GOLD,k)
        caption(p,834,"先定位置，再逐针核对。",CYAN,growth(t,6.7))
        p.note("沿主摄光轴进头部。金色标出感光面、影像处理器和视觉计算芯片。")

    def draw_datum(self,p,t):
        caption(p,390,"正面要对镜头，侧面要合后盖。",PAPER,1.,34)
        row(p,491,"主摄安装面","保持不动",SOFT,growth(t,10.9))
        row(p,569,"影像板与主控板",f"+{self.lift*(1.-height(t)):.2f} mm",GOLD,growth(t,11.9))
        progress(p,80,689,555,1.-height(t),"旧板位","当前板位",CYAN)
        caption(p,824,f"跟随后盖一起上移 {self.lift:.2f} mm",PAPER,growth(t,17.3),34)
        p.note("结合实拍复核头部轮廓。位移取自重建模型的安装基准。")

    def draw_census(self,p,t):
        k=self.zk
        caption(p,391,"把测试点和空位从物料里扣掉。",PAPER,1.,33)
        for i,(key,val,c) in enumerate((("设计位置",f"{self.candidates} 个",PAPER),("测试点与印制天线",f"{k['testpads']} + {k['antenna']} 个",SOFT),
                ("空焊位",f"{k['dnp']} 个",SOFT),("可装元件",f"{k['parts']} 个",GOLD),("候选焊盘",f"{k['pins']:,} 个",CYAN))):
            row(p,483+69*i,key,val,c,growth(t,23.6+i*1.36))
        caption(p,861,f"另有 {k['limits']} 个逻辑端点",GOLD,growth(t,31.6))
        p.note("九板重建清单。芯片缺原始球位表时，只标信号用途，不补造焊盘。")

    def draw_cad(self,p,t):
        r=self.g.sensor["records"]
        b=sum(q["type"]=="BRep" for q in r.values())
        caption(p,393,"从元件表和分层铜图重建。",PAPER,1.,35)
        p.code(80,482,"FreeCAD   /   solve_sensor.py",["hc.populate(deck)","d.recompute()","d.saveAs(str(fn))"],solve(t,(36.,0.),(38.,1.),(40.2,2.)))
        row(p,684,"重开 FCStd",f"{b} 个实体对象",CYAN,growth(t,40.8))
        row(p,758,"闭合网格",f"{len(r)-b} 个",GOLD,growth(t,42.8))
        row(p,832,"感光板铜层",f"{len(self.planes)} 层",PAPER,growth(t,44.8))
        p.note("拉开层间距看铜图。黄色高亮第四层，接下来只量这一片。")

    def draw_scale(self,p,t):
        v=self.vol
        caption(p,390,"第四层铜  /  体积  /  mm³",SOFT,1.,28)
        row(p,485,"分层原图",f"{v[0]:.7f}",PAPER)
        row(p,553,"直接读网格",f"{v[3]:.7f}",RED,growth(t,50.7))
        flag(p,t,627,False,f"比独立积分高 {self.rawerr:.1f}%",52.5)
        row(p,731,"移到局部原点",f"{v[4]:.7f}",CYAN,growth(t,54.8))
        row(p,802,"逐三角面求体积",f"{v[2]:.7f}",MINT,growth(t,57.1))
        caption(p,884,"重新测量，铜层几何保持原样。",MINT,growth(t,59.7),28)
        p.note("给所有顶点减去同一个中心坐标，再用双精度累加有向四面体体积。")

    def draw_foil(self,p,t):
        d=self.negative["absent_foil"]
        a=d["remaining"]
        caption(p,393,"只查还剩下的铜区，会漏检。",PAPER,1.,34)
        row(p,508,"完整感光板",f"{self.metrics['Sensor']['islands']} 个铜区",PAPER)
        row(p,587,"抽走第四层",f"{a['reachable']} / {a['islands']} 仍可达",GOLD,growth(t,66.))
        row(p,666,"逐层查过孔",f"{d['unmatched']} 处失去落点",RED,growth(t,68.1))
        flag(p,t,756,False,"过孔检查发现缺层",69.4)
        caption(p,874,"复原铜层，重新核对每一个过孔。",MINT,growth(t,72.1),29)
        p.note("红点落在原来的第四层。每一处都要有对应网络的铜与过孔相接。")

    def draw_post(self,p,t):
        d=self.negative["missing_via"]
        r=self.g.sensor
        caption(p,394,f"感光板  /  {d['net']} 供电",GOLD,1.,33)
        row(p,485,"孔径",f"{r['drill']:.3f} mm",CYAN,growth(t,77.2))
        row(p,553,"铜层中心跨距",f"{r['via_span']:.2f} mm",CYAN,growth(t,79.6))
        caption(p,667,"去掉这根跨层连接",PAPER,growth(t,81.8),30)
        caption(p,732,"   ·   ".join(d["missing"]),RED,growth(t,83.7),34)
        flag(p,t,811,False,f"{len(d['missing'])} 个端点断开",84.8)
        caption(p,900,"放回原孔，三个端点恢复连接。",MINT,growth(t,87.),26)
        p.note("放大局部。绿色圆柱标出跨层通路，两个圆环标记首尾铜面。")

    def draw_socket(self,p,t):
        d=self.land
        caption(p,397,"沿感光板背面，数到排线座。",PAPER,1.,34)
        u=growth(t,94.8,4.4)
        for j in range(len(self.terminals)):
            x=91+21*j
            h=growth(u*27,j,1.)
            p.line(x,513,x,579,STROKE,.4,7.)
            p.line(x,513,x,579,GOLD,h,7.)
        row(p,639,"针数",f"{d['count']} 针",GOLD,growth(t,95.7))
        row(p,707,"相邻中心距",f"{d['pitch']:.1f} mm",CYAN,growth(t,97.5))
        caption(p,823,f"{d['count']-1} × {d['pitch']:.1f} = {d['span']:.1f} mm",PAPER,growth(t,99.1),44)
        p.note("用重建焊盘的首尾中心作基准。27 针之间只有 26 个间隔。")

    def draw_fold(self,p,t):
        d=self.negative["reversed_FPC"]
        caption(p,393,"沿排线检查两端的信号名。",PAPER,1.,34)
        row(p,490,"影像板 2 脚","CLK+",GOLD)
        row(p,565,"同序直连","CAM_1V8",RED,growth(t,105.3))
        flag(p,t,643,False,f"错误接法有 {d['errors']} 处不匹配",106.9)
        row(p,752,"感光板 26 脚","CLK+",CYAN,growth(t,109.5))
        flag(p,t,833,True,"按折回方向映射针序",111.)
        p.note("同序会把时钟接到电源。27 芯排线上，第 2 脚对第 26 脚。")

    def draw_isp(self,p,t):
        q=self.metrics["ISP"]
        caption(p,394,"影微创新 A350",GOLD,1.,42)
        caption(p,484,"主摄数据先在影像板上处理。",PAPER,growth(t,117.6))
        row(p,601,"重建内存","LPDDR5",CYAN,growth(t,120.6))
        row(p,675,"影像板层数",f"{q['layers']} 层",PAPER,growth(t,123.1))
        row(p,749,"模型最小铜间距",f"{q['minimum_copper_mm']:.5f} mm",GOLD,growth(t,125.1))
        caption(p,866,"从两颗芯片之间取一对时钟线。",PAPER,growth(t,126.8),29)
        p.note("先看到两颗芯片的相对位置，再淡去封装，展开板内的铜层。")

    def draw_pair(self,p,t):
        d=self.width
        caption(p,389,"LPDDR5   /   WCK1   /   A",SOFT,1.,29)
        row(p,493,"调线前相差",f"{d['initial']:.4f} mm",RED,growth(t,130.8))
        for i,key in enumerate(("net","mate")):
            row(p,600+i*72,d[key],f"{d['length'][i]:.5f} mm",(GOLD,CYAN)[i],growth(t,132.6+i*2.))
        caption(p,780,f"调线后相差 {self.best:.5f} mm",MINT,growth(t,137.1),37)
        caption(p,865,"短线加折返，再查相邻铜区。",PAPER,growth(t,139.3),29)
        p.note("按走线中心和过孔跨距累加长度。图中层间距已拉开，计算取原尺寸。")

    def draw_choice(self,p,t):
        caption(p,390,f"{len(self.wires)} 对线  /  每轮最大长度差  /  mm",SOFT,1.,28)
        tuned(p,self.loops,499,solve(t,(143.,0.),(145.2,1/3),(147.4,2/3),(149.6,1.)))
        flag(p,t,782,True,f"第三轮   {self.best:.5f} mm",147.)
        caption(p,875,"再改一轮，最差的线对反而更差。",RED,growth(t,149.3),29)
        p.note("每轮调整可绕行的网络，再回查整组。保留最小的最大长度差。")

    def draw_paste(self,p,t):
        a=np.array(self.land["paste"])
        u=growth(t,158.5,3.7)
        caption(p,390,"ACT88760   /   A1 焊盘   /   面积比",SOFT,1.,28)
        q=unit_chart(p,470,204,(70.,80.),(.60,.75),[70.,75.,80.],[.60,.65,.70,.75])
        q.limit(.66)
        q.trace(a[:,0],a[:,1],CYAN,u)
        p.dot(q.x(80.),q.y(a[0,1]),6.,RED)
        row(p,751,"钢网 80 µm",f"{a[0,1]:.3f}  <  0.66",RED,growth(t,155.6))
        row(p,825,"钢网 70 µm",f"{a[-1,1]:.3f}  >  0.66",MINT,growth(t,160.7))
        p.note("开口面积除以侧壁面积。减薄钢网可减小侧壁面积，这里只验几何条件。")

    def draw_inter(self,p,t):
        caption(p,392,"28 芯排线，换到主控板。",PAPER,1.,35)
        row(p,505,"影像板 2 脚","XUSB+   →   27 脚",CYAN,growth(t,167.))
        row(p,582,"影像板 3 脚","XUSB−   →   26 脚",GOLD,growth(t,169.1))
        caption(p,680,"把主控侧正负两根对调。",PAPER,growth(t,172.2))
        flag(p,t,757,False,f"{len(self.negative['pair_flip'])} 处极性错误",174.2)
        caption(p,867,"还原后，逐针对应。",MINT,growth(t,176.8),31)
        p.note("电气通路要核对两端信号名。针数相同，也可能接反正负。")

    def draw_ram(self,p,t):
        a=self.zk["ram"]
        u,v=a["module"]
        caption(p,392,"地平线旭日 X5  /  LPDDR4",GOLD,1.,35)
        caption(p,475,"先把两份参考设计的 X5 对齐。",PAPER,growth(t,181.5))
        for j,key in enumerate(("module","evb")):
            row(p,570+j*73,("核心板","开发板")[j],f"{len(self.foreign['ref'][key]['rows'])} 个参考件",SOFT,growth(t,183.6+1.6*j))
        row(p,753,"内存横向偏移",f"{u:+.4f} mm",CYAN,growth(t,187.6))
        row(p,827,"内存纵向偏移",f"{v:+.5f} mm",CYAN,growth(t,190.1))
        p.note("两份 RDK X5 参考模型的中心距一致。偏移量用板内坐标表示。")

    def draw_caps(self,p,t):
        k=growth(t,199.3,6.3)
        caption(p,396,"翻到 X5 背面。",PAPER,1.,40)
        caption(p,491,"芯片周围的去耦位置从哪来？",SOFT,growth(t,196.8),29)
        caption(p,601,f"{int(k*len(self.pads)):03d}   /   {len(self.pads)}",CYAN,1.,60)
        progress(p,80,739,549,k,"封装中心对齐","参考点映射",CYAN)
        flag(p,t,838,True,"复核重建板坐标",205.)
        p.note("青点标出采用参考设计坐标的器件。实机背面的完整物料仍待拆机核对。")

    def draw_heat(self,p,t):
        q=self.tics
        caption(p,389,"从 X5 到导热垫，再到散热片。",PAPER,1.,32)
        row(p,479,"垫片厚度",f"{q['thickness']:.3f} mm",CYAN,growth(t,209.9))
        row(p,552,"接触面积",f"{q['area_mm2']:.2f} mm²",PAPER,growth(t,211.7))
        row(p,625,"假设导热率","3 W/(m·K)",GOLD,growth(t,213.2))
        caption(p,734,"R = t / (k A)",SOFT,growth(t,215.1),31)
        caption(p,809,f"{q['interface_K_per_W'][1]['resistance']:.3f} K/W",MINT,growth(t,216.8),47)
        p.note("只估算这片垫子的厚向热阻。还缺接触热阻、气流和芯片功耗。")

    def draw_rate(self,p,t):
        z=self.timing
        caption(p,389,"3840 × 2160  /  60 帧  /  10 bit",PAPER,1.,31)
        row(p,478,"原始数据",f"{z['raw']:,.2f} Mbit/s",PAPER,growth(t,224.2))
        row(p,548,"加 20% 开销",f"{z['need']:,.2f} Mbit/s",GOLD,growth(t,226.1))
        p.bars((("4 × 1 Gbit/s",4000.,RED),("4 × 2 Gbit/s",8000.,MINT)),y=655,w=553,h=78,k=growth(t,228.6,5.1),
            limit=z["need"],fmt=".0f",unit=" Mbit/s",a=growth(t,228.2))
        flag(p,t,863,True,"每路按 2 Gbit/s，预算够用",234.2)
        p.note("红线是所需总带宽。把四路的假设速率减半，约束求解器就能找到反例。")

    def draw_budget(self,p,t):
        z=self.timing
        caption(p,390,"录像、声音、预览  /  Mbit/s",SOFT,1.,28)
        caption(p,480,"120  +  0.256  +  24",PAPER,growth(t,239.5),39)
        row(p,586,"编码后合计",f"{z['coded']:.3f} Mbit/s",CYAN,growth(t,241.))
        row(p,657,"USB 预算",f"{z['limit']:.0f} Mbit/s",GOLD,growth(t,242.2))
        flag(p,t,742,False,"传原始数据，带宽不足",243.7)
        flag(p,t,835,True,"传编码流，预算内可行",246.1)
        p.note("把 USB 的有效吞吐量暂按 480 Mbit/s 的六成估算。真机吞吐仍需测试。")

    def draw_clock(self,p,t):
        m=np.array(self.timing["margin"])
        caption(p,392,"横轴为输出延迟，纵轴为建立余量  /  ns",SOFT,1.,27)
        q=unit_chart(p,476,210,(0.,5.),(-2.,3.),[0.,1.,2.,3.,4.,5.],[-2.,-1.,0.,1.,2.,3.])
        k=solve(t,(251.1,.0),(254.,46./86.),(257.4,1.),(260.4,46./86.))
        q.limit(0.)
        q.trace(m[:,0],m[:,1],GOLD,k)
        for i,r in enumerate([46,86]):
            h=growth(t,253.2+i*3.4)
            c=(MINT,RED)[i]
            p.dot(q.x(m[r,0]),q.y(m[r,1]),7,c,h)
            row(p,766+i*73,f"延迟 {m[r,0]:.1f} ns",f"{m[r,1]:+.2f} ns",c,h)
        p.note("SDIO 写余量 = 20 − 10.5 − 0.45 − 6 − 输出延迟，单位 ns。")

    def draw_rules(self,p,t):
        z=self.timing
        caption(p,394,"Z3  /  寻找违反约束的输入",PAPER,1.,32)
        p.code(80,481,"Python   /   solve_stack.py",["all_ok = z3.And(*rules.values())","check.add(*facts, z3.Not(all_ok))","check.check()"],solve(t,(264.,0.),(266.,1.),(268.2,2.)))
        row(p,685,"基准假设","存在可行输入",PAPER,growth(t,268.5))
        row(p,750,f"{len(z['claims'])} 项约束","未找到反例",MINT,growth(t,270.1))
        row(p,815,"改坏输入",f"{len(z['negatives'])} 组均能检出",RED,growth(t,272.1))
        caption(p,897,"实机布线、眼图和电磁兼容待测。",GOLD,growth(t,274.1),27)
        p.note("先确认假设彼此相容。结论只覆盖给定的时序与传输预算。")
