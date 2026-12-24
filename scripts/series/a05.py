from __future__ import annotations
from chapters import *
import battery_geometry as B

def mechanism(t):
    stroke=solve(t,(0.,0.),(43.5,0.),(46.,.86),(48.,.86),(50.4,1.72),(55.,1.72),(58.,1.4),(60.,1.4),
                 (62.4,1.72),(73.3,1.72),(75.,0.),(94.,0.),(95.5,1.72),(111.6,1.72),(113.,0.),
                 (230.4,0.),(232.5,1.72),(235.3,1.72),(237.,0.))
    withdraw=solve(t,(0.,0.),(40.,0.),(42.,.74),(52.,.74),(53.7,0.),(68.3,0.),(75.9,65.),
                   (80.5,65.),(84.1,11.),(87.3,11.),(90.1,65.),(94.2,65.),(98.4,0.),
                   (108.,0.),(114.9,72.),(229.4,72.),(235.1,0.))
    reversed_deg=180.*gate(t,76.,94.,3.64)
    return stroke,withdraw,reversed_deg


def positions(t):
    return gate(t,177.8,207.,5.)*9.8


def pressure(p,s,y,k=1.,tip=None):
    q=unit_chart(p,y,196,(0.,1.72),(0.,22.),[0,.43,.86,1.29,1.72],[0,5,10,15,20])
    q.trace(s[:,0],s[:,1],GOLD,k,area=True,mark=tip is None)
    if tip is not None:
        p.rings(q.x(tip),q.y(np.interp(tip,s[:,0],s[:,1])),1.,CYAN,11.)


def project_line(p,cam,a,b,k,col=GOLD):
    if k<.001:
        return
    p1,p2=cam.project([a,b])
    p.line(*p1,*p2,INK,.78*k,5.)
    p.line(*p1,*p2,col,k,2.1)
    for pt in (p1,p2):
        p.rings(*pt,k,col,9.)


class Film(Sequence):
    key="A05"
    name="battery-pack"
    opener=("Battery *pack","电池包配合与导电仿真")
    closing=("One *assembly","电池包能装上，能供电吗？")
    runtime=244.
    chapters=((0.,"find","Round *the back","绕到背后找电池"),
              (11.,"gauge","One *known height","先把实拍换算成毫米"),
              (25.,"shell","Too *wide","多算了一对侧扣"),
              (38.,"catch","Inside *the latch","按到一半，拔得出吗？"),
              (54.,"margin","Last *tenth","留给误差多少空间？"),
              (67.,"pull","Follow *the rails","先退扣，再抽出"),
              (77.,"flip","Upside *down","上下装反会怎样？"),
              (92.,"contact","Nine *contacts","插刀怎样接上簧片？"),
              (107.,"inside","Four *in series","拆到密封壳以内"),
              (120.,"cap","Two *obstructions","装回抽头，挡住了什么？"),
              (134.,"holes","All *sixteen","让出十六个窗口"),
              (149.,"pad","A floating *pad","还有一块垫子悬着"),
              (164.,"board","Battery *control","从采样线追到保护板"),
              (177.,"logic","Missing *vias","少了孔铜，还通吗？"),
              (190.,"grid","Voltage *field","看一条正极铜路的电位"),
              (205.,"watts","At *eight amps","功率损耗落在哪里？"),
              (218.,"timing","Clock *margin","能导电，就能通信吗？"),
              (229.,"home","Back *on board","沿原轨道装回"))
    stops=(2.,5.9,9.,12.8,16.2,20.7,23.2,26.8,29.8,32.,36.6,39.1,42.7,46.6,50.8,53.6,55.5,
           58.9,63.1,66.,69.4,72.2,75.4,78.5,81.,84.9,86.7,89.,93.,96.,98.7,101.7,104.3,106.,110.2,
           115.2,119.,122.6,126.,129.8,132.8,135.7,139.3,143.2,146.8,150.6,154.7,158.4,162.2,165.2,
           168.,173.,176.,178.5,181.9,185.6,188.,192.3,196.8,200.,203.,207.5,210.6,214.,216.7,219.5,
           223.1,226.2,230.8,233.9,237.,241.7)
    audio=((.5,"focus"),(4.5,"air"),(8.6,"tap"),(11.3,"glass"),(14.4,"row"),(18.2,"row"),(21.8,"row"),
           (25.2,"servo"),(27.6,"fail"),(31.1,"air"),(34.8,"ok"),(38.4,"focus"),(40.3,"servo"),
           (42.,"contact"),(46.,"fail"),(50.5,"seat"),(54.3,"glass"),(57.3,"fail"),(60.5,"servo"),
           (63.2,"ok"),(67.2,"tap"),(68.5,"servo"),(73.1,"air"),(75.2,"seat"),(77.1,"wheel"),
           (81.6,"servo"),(84.2,"fail"),(88.1,"air"),(91.5,"glass"),(94.5,"servo"),(98.6,"seat"),
           (101.3,"tap"),(103.3,"fail"),(105.9,"ok"),(108.7,"servo"),(114.7,"air"),(116.4,"pulse"),
           (120.2,"glass"),(124.6,"contact"),(126.3,"fail"),(129.8,"row"),(132.7,"fail"),(135.5,"focus"),
           (139.,"tap"),(143.4,"servo"),(146.6,"ok"),(149.2,"glass"),(153.3,"fail"),(155.9,"servo"),
           (159.6,"ok"),(164.2,"pulse"),(167.7,"tap"),(170.4,"tap"),(175.5,"soft"),(178.3,"servo"),
           (182.5,"fail"),(186.4,"ok"),(190.4,"pulse"),(193.7,"row"),(197.1,"row"),(201.4,"glass"),
           (205.1,"air"),(208.4,"row"),(211.6,"row"),(214.1,"ok"),(218.6,"pulse"),(222.3,"ok"),
           (225.5,"fail"),(229.3,"air"),(231.3,"servo"),(235.4,"seat"),(237.2,"ok"))
    veils=((0.,0.),(6.,.68),(10.,.95),(234.,.86),(244.,0.))

    @staticmethod
    def register(g):
        B.install(g)

    def prepare(self):
        g=self.g
        self.sources=B.sources()
        self.receipt=B.review(g)
        self.data=g.history["9"]
        self.cc=g.cc
        self.pwr=g.pwr
        self.lock=self.pwr["release"]
        self.tests=self.data["fit_outer"]["tests"]
        self.latch=np.array(self.cc["latch"])
        self.budget=self.lock["min_release_clearance_mm"]
        self.board=self.receipt["circuit"]
        self.e=g.history["video"]
        self.w=self.receipt["gauges"]
        self.tax=self.cc["tests"]["6"]
        self.gap=self.cc["foam"]["8"]["gap"]
        self.mW=self.pwr["model"]["milliohm"]
        self.result=self.pwr["at_8A"]
        self.measure=self.pwr["grid"]
        self.plus=self.pwr["plus_mV"]
        self.total=self.pwr["model"]["modeled_sum_mohm"]
        self.ir=self.result["heat_W"]
        self.conclusion=(("双侧扣 · 设定公差下",f"最小脱扣余量 {self.budget:.2f} mm",GOLD),
                         ("四串电芯 · 重建导电路径",f"8 A 下约 {self.ir:.2f} W",CYAN),
                         ("还需实物","电芯、温升和保护动作"))
        self.cladding=self.pack&self.exterior
        self.grips=[(sign,self.roles("tab_"+side),self.roles("return_"+side)) for sign,side in [(1,"Left"),(-1,"Right")]]
        self.hero=self.cladding
        self.early=g.starts("sample_0_")
        self.oldtap=g.starts("sample_6_")
        self.oldfoam=g.starts("sample_8_")
        self.bay=g.named("sample_9_"+B.BAY)
        self.tab=g.named(B.TAB,B.TAB+"_Right","Battery_Grip_Texture_Left","Battery_Grip_Texture_Right")
        self.springs=g.starts("Battery_Return_Spring_")
        self.links=g.starts("Battery_Link_")
        self.rows=[g.named(q) for q in (B.BLADES,B.LEAVES)]
        self.contact=self.rows[0]|self.rows[1]
        self.socket=g.named("Conn_Battery_9Pin_Receptacle")
        self.blade=g.named("PDB_Blade_Housing","PDB_Blade_Carrier","PDB_Blade_Tabs")
        self.case=g.named(B.BACK)
        self.nose=g.named(B.NOSE)
        self.cell=g.starts("Cell_")
        self.caps=self.cell&self.match("^Cell_[0-9]+_(Cap|Collar)$")
        self.nickel=g.starts("Pack_Bridge_")
        self.sense=g.starts("Pack_Tap_")
        self.foam=g.named(B.FOAM)
        self.examine=g.named(*B.PICKS,*B.BRIDGES)
        self.through=g.starts("probe_probe")
        self.hits=(g.named("probe_overlap6_1"),g.named("probe_overlap6_14"))
        self.interior=self.pack&~(self.cladding|self.springs|self.cell|self.links|self.socket|self.contact|self.nickel|self.sense|self.foam|g.starts("BMS_"))
        self.bms=g.starts("BMS_")
        self.rails=g.starts("BMS_Foil")
        self.pad=g.named("BMS_Posts")
        self.outside=self.exterior&~(self.pack|self.blade|self.contact|g.named(B.BAY))
        self.sticks=[g.named(f"BMS_Foil{j}") for j in range(1,7)]
        self.field=[g.named(f"volts_{j}") for j in range(1,7)]
        self.board_edge=g.named("BMS_U1","BMS_U2","BMS_Q1","BMS_Q2","BMS_R1","BMS_F1")
        self.focus_q2=g.named("BMS_Q2")
        self.signals=g.named("Battery_Link_03","Battery_Link_04")
        self.centers=g.pack_base+np.array(self.cc["probe_centers"])
        self.pin=np.mean(self.cc["foam"]["8"]["points"],axis=0)+g.pack_base
        self.pivot=np.array([0.,0.,g.pack_base[2]+2.])
        self.eye=g.centers[g.lookup["Battery_Return_Spring_Left_1"]]
        self.full=g.centers[g.lookup[B.BACK]]
        self.pc=g.centers[g.lookup[B.SPINE]]
        self.mc=self.g.named("BMS_R40")
        ensure(self.mc.sum()==1,"MC resistor")
        ensure(self.board["parts"]==69 and self.board["vias"]==203,"circuit")
        self.track=((0.,HOME),
          (3.,Cam((55.,0.,147.),300.,13.,8.,.65)),(8.7,Cam((-14.,0.,116.),440.,151.,16.,.636)),
          (13.4,Cam((-59.,0.,106.),247.,168.,8.,.663)),(20.,Cam((-60.,0.,106.),174.,180.,0.,.68,.49,92.)),
          (26.,Cam((-60.,0.,106.),181.,180.,0.,.68,.49,92.)),(32.8,Cam((-56.,0.,106.),181.,198.,6.,.68)),
          (36.7,Cam((-56.,0.,106.),190.,161.,11.,.67)),(41.,Cam((-57.,23.,106.),106.,107.,12.,.674)),
          (45.,Cam((-53.,26.,106.),72.,70.,8.,.68)),(50.3,Cam((-53.,26.,106.),68.,69.,9.,.68)),
          (55.,Cam((-59.,27.,106.),91.,128.,11.,.68)),(59.,Cam((-64.,27.,108.),78.,162.,5.,.67)),
          (64.9,Cam((-62.,25.,107.),95.,107.,13.,.681)),(69.,Cam((-48.,11.,110.),211.,95.,18.,.67)),
          (76.2,Cam((-90.,1.,106.),274.,61.,18.,.68)),(81.5,Cam((-80.,-5.,106.),242.,47.,11.,.68)),
          (85.1,Cam((-56.,-20.,89.),100.,-43.,-7.,.667)),(87.1,Cam((-57.,-24.,88.),65.,-60.,-13.,.67)),
          (91.3,Cam((-87.,-5.,111.),272.,-72.,17.,.682)),(95.,Cam((-75.,0.,127.),183.,-86.,22.,.671)),
          (98.8,Cam((-31.,0.,136.),81.,-42.,27.,.685)),(102.,Cam((-32.,0.,136.),54.,-4.,20.,.695)),
          (105.8,Cam((-31.,0.,136.),58.,18.,39.,.698)),(109.5,Cam((-43.,0.,123.),155.,48.,24.,.679)),
          (114.8,Cam((-125.,0.,106.),219.,44.,16.,.675)),(119.,Cam((-127.,0.,106.),181.,88.,31.,.674)),
          (122.8,Cam((-130.,4.,129.),124.,145.,53.,.671)),(126.3,Cam((-138.,11.,138.),48.,161.,65.,.676)),
          (128.6,Cam((-138.,11.,138.),52.,181.,63.,.676)),(132.,Cam((-127.,2.,102.),196.,205.,-4.,.677)),
          (135.7,Cam((-138.,-9.,74.),63.,221.,-65.,.682)),(140.,Cam((-138.,-11.,74.),45.,198.,-69.,.682)),
          (144.,Cam((-127.,0.,104.),202.,159.,-12.,.675)),(148.2,Cam((-128.,1.,131.),121.,118.,62.,.676)),
          (151.7,Cam((-134.,15.,139.),75.,85.,33.,.68)),
          (155.5,Cam((-134.,16.,141.),19.,73.,21.,.676)),
          (158.8,Cam((-142.8,13.,140.1),21.,72.,18.,.676)),
          (162.5,Cam((-131.,4.,128.),94.,132.,39.,.677)),
          (166.,Cam((-132.,1.,106.),187.,156.,21.,.687)),(169.5,Cam((-148.,0.,106.),131.,176.,7.,.685)),
          (173.2,Cam((-148.,0.,104.),78.,185.,4.,.683)),(177.6,Cam((-148.,0.,106.),144.,151.,16.,.677)),
          (182.,Cam((-148.,0.,106.),163.,125.,24.,.684)),(187.,Cam((-148.,0.,106.),157.,102.,13.,.688)),
          (191.5,Cam((-148.,-11.,115.),112.,108.,13.,.679)),(198.,Cam((-148.,-11.,115.),112.,134.,21.,.679)),
          (203.5,Cam((-148.,-11.,115.),112.,115.,-9.,.68)),(207.,Cam((-144.,-5.,113.),158.,142.,20.,.68)),
          (212.1,Cam((-132.,0.,106.),191.,115.,23.,.681)),(217.2,Cam((-126.,1.,108.),188.,54.,18.,.681)),
          (220.6,Cam((-111.,0.,130.),120.,23.,22.,.68)),(225.,Cam((-106.,0.,137.),62.,8.,11.,.68)),
          (229.,Cam((-122.,0.,112.),174.,56.,10.,.671)),(233.,Cam((-86.,0.,111.),302.,82.,18.,.674)),
          (237.5,Cam((-54.,0.,112.),264.,148.,15.,.664)),(244.,HOME))

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,az=151.-3.*ramp(t,0.,4.6),el=16.,cx=.627,span=497.),k)
        s.spotlight(self.hero,k,.44,.12,WARM)
        s.mark(self.tab,k*.69,ICE)
        s.mark(self.nose|self.case,k*.47,WARM)

    def hero_graph(self,p,a):
        p.save(a,label="catch")
        caption(p,388,"按压量 / mm    侧扣与仓座相交体积 / mm³",SOFT,1.,27)
        pressure(p,self.latch,475)
        caption(p,772,"从外壳卡扣到六层保护板",PAPER,1.,32)
        caption(p,837,f"8 A    /    {self.ir:.2f} W",GOLD,1.,54)
        p.restore()

    def animate(self,s,t):
        g=self.g
        press,d,turn=mechanism(t)
        pose=tr(-d)@axis_angle([1.,0.,0.],math.radians(turn),self.pivot)
        m=self.pack
        s.warp(m,pose)
        for sign,sel,spring in self.grips:
            s.transform[sel]=pose@tr(y=-sign*press)
            spec=self.data["spring"]
            scale=1.-press/spec["installed_mm"]
            b=sign*spec["start_y"]
            s.transform[spring]=pose@tr(y=b)@np.diag([1.,scale,1.,1.])@tr(y=-b)
        s.metrics.update(press_mm=press,pull_mm=d,roll_deg=turn)
        def pin(k,h,col=GOLD,r=16.):
            if h>.005:
                s.pin(s.fix(k),a=h,c=col,r=r)
        fit=gate(t,35.,71.,4.)
        fade=gate(t,38.5,67.5,3.2)
        bad=gate(t,81.,91.,3.1)
        plug=gate(t,93.5,112.9,4.25)
        opened=gate(t,114.8,230.,4.7)
        dist=solve(t,(0.,1.),(6.4,.98),(11.,.51),(15.,.05),(20.,0.),(32.,0.),(36.,.22),(40.6,0.),
                   (64.,0.),(68.4,.38),(75.,.18),(82.6,0.),(89.9,.11),(94.9,.06),(97.7,0.),
                   (107.,0.),(112.4,.21),(116.,0.),(227.,0.),(232.7,.35),(237.6,.73),(244.,1.))
        proto=gate(t,24.,34.3,3.05)
        unit=self.cladding&~self.tab
        shell=(1.-proto)*(1.-.9*fade)*(1.-.87*bad)*(1.-.93*plug)*(1.-.94*opened)
        dim=gate(t,8.,239.,5.)
        section=gate(t,121.1,165.,3.3)+gate(t,168.,221.,5.)
        s.ground=1.-gate(t,13.,240.,5.)
        s.show(self.outside,dist,2,.53*dim)
        s.show(unit,shell*(1.-section),2 if 116.<=t<=134. else 1)
        s.show(self.early,proto,2)
        s.show(self.tab,(1.-proto)*(1.-.82*bad)*(1.-.88*plug)*(1.-opened)*(1.-.38*fade),2 if 114.6<t<228.7 else 0)
        s.mark(self.tab,max(fit*.71,.41*gate(t,68.,76.,2.),.31*gate(t,231.,239.,3.)),WARM)
        s.mark(self.case,.27*gate(t,5.,16.,3.),WARM)
        s.mark(self.nose,.62*bad,WARM)
        s.show(self.springs,fit,1).mark(self.springs,.49,ICE)
        seat=gate(t,34.,116.,3.8)+gate(t,228.,241.,3.7)
        s.show(self.bay,seat*(1.-.69*fade)*(1.-.63*bad)*(1.-.99*plug),0,.25)
        s.mark(self.bay,.51*fit+.43*bad,ICE)
        s.show(self.blade,seat*(1.-.86*plug),1)
        s.show(self.socket,seat*(1.-.78*plug),1)
        s.show(self.contact,seat,0)
        s.mark(self.rows[0],plug*.47,WARM)
        s.mark(self.rows[1],plug*.59,ICE)
        if t>114.6:
            keep=gate(t,114.6,231.,3.)*(1.-section)
            s.show(self.rows[1],max(seat,keep),0)
            s.show(self.socket,max(seat,.47*keep),1)
        pin(B.TAB,gate(t,33.6,40.3,2.1))
        for j,(key,amt) in enumerate((("press0",gate(t,42.,43.5,.44)),("press10",gate(t,46.,48.,.53)),
                                     ("inverted",gate(t,84.1,87.3,.63)),("misplug",gate(t,102.,104.6,.56)))):
            name="probe_"+key
            i=g.lookup[name]
            if amt>0.:
                s.show(i,amt,0).mark(i,.97,HOT)
                s.props[i,0]=.83
                if j<3:
                    start,end=g.vertex_span[i]
                    def trace(p,pts=g.v[start:end,:3],a=amt):
                        xy=s.cam.project(pts)
                        hull=B.cv2.convexHull(xy.astype(np.float32)).reshape(-1,2)
                        p.path(hull,RED,.46*a,0.,True)
                        p.path(hull,RED,a,3.6,True)
                    s.overlay(trace)
                pin(name,amt,RED,22.)
        miss=.98*gate(t,100.7,105.9,1.29)
        s.shift(self.rows[0],(0.,miss,0.))
        s.metrics["mismatch_mm"]=miss
        s.mark(self.rows[0],.57*plug,np.array(WARM)+(np.array(HOT)-WARM)*miss/.98)
        s.limit=.436+.045*gate(t,48.,177.,4.9)
        if t<110.:
            if fit>.001:
                s.limit=.46
            return
        near=gate(t,116.1,168.9,4.5)+gate(t,205.8,220.6,3.3)
        access=gate(t,120.3,149.8,3.3)
        board=gate(t,162.,230.5,5.)
        padview=gate(t,148.,164.,3.54)
        chamber=solve(t,(110.,0.),(114.5,.36),(118.5,1.),(122.,.39),(146.,.39),(151.,0.),(162.,0.),
                     (166.,.26),(171.,0.),(205.,0.),(209.,.44),(216.,.49),(221.,0.),(227.,0.),(231.,0.))
        s.show(self.cell,chamber,0,.05)
        s.show(self.caps,max(chamber,access),1)
        s.mark(self.caps,.26*access,ICE)
        s.show(self.interior,opened*(1.-section)*.16,2)
        s.show(self.links,gate(t,110.,229.,4.)*(1.-.95*section),0)
        s.mark(self.signals,.78*gate(t,216.,229.,3.),ICE)
        s.show(self.nickel|self.sense,near*(1.-padview),0)
        before=gate(t,119.5,139.6,2.6)
        s.show(self.examine,near*(1.-before)*(1.-padview),0)
        s.show(self.oldtap,before,1).shift(self.oldtap,(-d,0.,0.))
        s.mark(self.sense,.46*access,WARM)
        s.mark(self.oldtap,.31*access,HOT)
        s.show(self.through,access*.77,0).shift(self.through,(-d,0.,0.)).mark(self.through,.87,JADE)
        s.props[self.through,0]=.5
        for index,item in enumerate((1,14)):
            a=gate(t,122.+7.*index,129.+10.*index,1.9)
            mask=self.hits[index]
            s.show(mask,a,2).mark(mask,.97,HOT).shift(mask,(-d,0.,0.))
            s.props[mask,0]=1.
            if a>.001:
                point=self.centers[item]+[-d,0.,0.]
                s.pin(point,a=a,c=RED,r=24.)
                s.mark(g.named("probe_probe"+str(item)),.93,HOT)
        fresh=gate(t,140.,149.,2.)
        if fresh:
            for i in [0,1,2,3,8,9,10,11]:
                s.pin(self.centers[i]+[-d,0.,0.],a=fresh*growth(t,143.,1.32),c=MINT,r=11.)
        if padview:
            first=1.-growth(t,155.8,2.4)
            s.show(self.oldfoam,padview*first,0).shift(self.oldfoam,(-d,0.,0.)).mark(self.oldfoam,.64,WARM)
            s.show(self.foam,padview*(1.-first),1).mark(self.foam,.91,JADE)
            s.props[self.foam,0]=.23
            s.show(self.case,padview*.33,2).mark(self.case,.59,ICE)
            pt=self.cc["foam"]["9"]["points"][0]+g.pack_base+[-d,0.,0.]
            if t>157.:
                s.pin(pt,a=gate(t,157.9,162.7,1.2),c=MINT,r=17.)
            pts=np.array(self.cc["foam"]["8"]["points"])+g.pack_base+[-d,0.,0.]
            s.overlay(project_line,s.cam,*pts,gate(t,151.8,156.4,1.54),RED)
        spread=positions(t)
        factor=spread/9.8
        heat=gate(t,188.,207.,3.2)
        for j,(rail,mesh) in enumerate(zip(self.sticks,self.field)):
            u=(j-2.5)*spread
            s.show(rail,max(board,near*.37)*(1.-padview)*(1.-.86*heat),1)
            s.shift(rail,(u,0.,0.))
            s.show(mesh,heat,0).shift(mesh,(u-d,0.,0.))
            s.props[mesh,2]=1.
            s.props[mesh,0]=.94
        s.show(self.bms&~self.rails,max(board,near*.51)*(1.-factor)*(1.-section*near*.93),2)
        s.mark(self.board_edge,.38*gate(t,164.,181.,3.8),ICE)
        s.mark(self.focus_q2,.61*gate(t,169.,180.,3.4),WARM)
        if 164.<t<177.9:
            pin("BMS_U1",gate(t,166.1,173.,2.),CYAN)
            pin("BMS_Q2",gate(t,171.,177.8,1.66),GOLD)
        z=gate(t,179.,189.8,1.86)
        if z:
            unplug=gate(t,181.7,186.9,1.2)
            for px,py in g.via_pair:
                def span(p,px=px,py=py):
                    points=np.array([s.fix("BMS_Foil"+str(k))[0] for k in range(1,7)])
                    start=np.array([points[0],px,self.pivot[2]+py])
                    last=np.array([points[-1],px,self.pivot[2]+py])
                    a,b=s.cam.project([start,last])
                    p.line(*a,*b,CYAN,z*(1.-unplug),4.)
                    for pt in (a,b):
                        p.rings(*pt,z,tint(CYAN,RED,unplug),11.)
                s.overlay(span)
        if heat:
            s.exposure=1.+.24*heat

    def draw_find(self,p,t):
        caption(p,399,"先转到后仓，保持整机方向",PAPER,1.,32)
        row(p,531,"外观依据","官方 EP2 与背面实拍",GOLD,growth(t,2.6))
        row(p,605,"操作依据","使用手册第 68、87 页",PAPER,growth(t,5.6))
        row(p,679,"内部依据","四串电芯与保护板推演",SOFT,growth(t,8.1))
        p.note("能从外部确认的是外形、侧扣和接口。密封包里的结构仍需拆机。")

    def draw_gauge(self,p,t):
        v=B.VIEWS[1]
        z=self.e["map"]
        pic=self.g.photo
        scale,origin=crop(p,pic,(0,35,pic.width(),pic.height()-54),(80,363,520,407))
        def pixel(x,y):
            return origin+(np.array([x,y])*z-[0.,35.])*scale
        a,b,c,d=v.bounds
        u,y,h,j=v.pads
        guide=growth(t,12.8)
        width=growth(t,15.1)
        for p0,p1,col,r in [(pixel(57.,b),pixel(57.,d),CYAN,guide),(pixel(u,397.),pixel(h,397.),GOLD,width)]:
            p.line(*p0,*p1,INK,.79*r,5.)
            p.line(*p0,*p1,col,r,2.3)
            p.rings(*p0,r,col,9.)
            p.rings(*p1,r,col,9.)
        for x,y in v.lens:
            p.rings(*pixel(x,y),growth(t,18.5),MINT,9.)
        caption(p,795,"MONDO  /  EP2    00:25.72",SOFT,1.,24)
        caption(p,848,f"{h-u} ÷ {d-b} × 75 = {v.geometry()['grip_mm']:.2f} mm",GOLD,growth(t,16.1),35)
        p.note("取图中侧扣宽 451 px，整高 542 px。按设计高 75 mm 校尺，仍有透视偏差。")

    def draw_shell(self,p,t):
        caption(p,389,"含扣外宽   /   三张图独立换算",SOFT,1.,28)
        for j,(src,ref) in enumerate(zip(("商品图","EP2","装机背视"),self.w)):
            val=ref["apparent"]["grip_mm"]
            row(p,451+62*j,src,f"{val:.2f} mm",PAPER,growth(t,25.+.56*j))
        row(p,681,"原模型",f"{self.g.old_width:.1f} mm",RED,growth(t,27.5))
        row(p,748,"修订后含侧扣",f"{B.GRIP_WIDTH:.1f} mm",MINT,growth(t,32.2))
        row(p,817,"白盖设计宽",f"{B.COVER:.1f} mm",CYAN,growth(t,34.3))
        p.note("三张图都小于旧模型。保留电池总高与安装轴，分开画白盖和侧扣。")

    def draw_catch(self,p,t):
        h,d,a=mechanism(t)
        caption(p,390,"按压量 / mm     左扣与仓座相交体积 / mm³",SOFT,1.,28)
        pressure(p,self.latch,471,tip=h)
        row(p,771,"每侧内收",f"{h:.2f} mm",GOLD)
        row(p,839,"固定外拉 0.74 mm",f"{np.interp(h,self.latch[:,0],self.latch[:,1]):.2f} mm³",
            RED if h<1.46 else MINT,gate(t,41.9,52.,.53),w=272)
        p.note("FreeCAD 对 21 个按压位置做实体求交。图线连接采样点，红色标出重叠区。")

    def draw_margin(self,p,t):
        h,d,a=mechanism(t)
        p.code(80,390,"Z3   /   pack_lock.py",["26.93 + d - s >= 25.46 + g","s >= 1.69,  s <= 1.75","counter(rule, *terms)"],
               solve(t,(54.,0.),(57.,0.),(59.3,1.),(61.7,2.)))
        row(p,588,"凸肩与扣座偏差","各 ±0.06 mm",SOFT)
        row(p,655,"当前按压量",f"{h:.2f} mm",GOLD)
        p.verdict(80,753,False,"只按 1.40 mm 仍可卡住",gate(t,56.5,61.,.68))
        p.verdict(80,753,True,f"最差组合仍余 {self.budget:.2f} mm",growth(t,62.1))
        row(p,843,"四根弹簧合力估算",f"{self.lock['spring'][-1]['two_paddles_N']:.2f} N",GOLD,growth(t,63.6),w=270)
        p.note("对 1.72 ± 0.03 mm 行程寻找未脱扣的反例。弹簧合力未计摩擦。")

    def draw_pull(self,p,t):
        h,d,a=mechanism(t)
        caption(p,392,"手册动作    /    两侧同时按下",PAPER,1.,31)
        row(p,519,"压入量",f"{h:.2f} mm",GOLD)
        row(p,594,"退出量",f"{d:.1f} mm",CYAN)
        progress(p,85,712,551,min(d/55.,1.),"在仓内","55 mm")
        flag(p,t,832,True,f"{len(self.cc['withdrawn'])} 个退出位置未发现干涉",74.)
        p.note("抽出路径复查侧扣、内盒和九针搭接。超出 55 mm 的部分用于展示。")

    def draw_flip(self,p,t):
        h,d,a=mechanism(t)
        p.code(80,386,"FreeCAD   /   Part.Shape",["key.rotate(ORIGIN, X, 180.)","move(key, -11., 0.)","first.common(second)"],
               solve(t,(77.,0.),(80.,0.),(82.,1.),(84.1,2.)))
        row(p,602,"翻转角",f"{a:.0f}°",GOLD)
        row(p,667,"离就位还差",f"{d:.1f} mm",PAPER)
        row(p,737,"内盒与仓座相交",f"{self.cc['turned_mm3']:.2f} mm³",RED,gate(t,84.1,87.3,.53),w=230)
        flag(p,t,850,False,"插刀还没碰到，导轨先拦住",84.2)
        p.note("把抽出的电池转过 180° 再推入。红色实体取自这一次反插求交。")

    def draw_contact(self,p,t):
        caption(p,392,"9 片插刀，9 对簧片",PAPER,1.,34)
        row(p,508,"外侧四片",f"先接触   /   {self.lock['mean_pin_wipe_mm']['outer']:.2f} mm",GOLD,growth(t,94.3))
        row(p,572,"中间五片",f"后接触   /   {self.lock['mean_pin_wipe_mm']['inner']:.2f} mm",CYAN,growth(t,96.))
        p.verdict(80,682,True,"就位后九路间隙均低于 1 μm",gate(t,98.35,101.43,.6))
        p.verdict(80,682,False,"插刀横移 0.98 mm，撞插座",gate(t,101.45,105.88,.74))
        row(p,790,"误插重叠体积",f"{self.cc['misplug_mm3']:.2f} mm³",RED,gate(t,102.,105.3,.61))
        p.note("两组距离是设计搭接行程。只验几何接触，针脚定义和实测接触电阻待核。")

    def draw_inside(self,p,t):
        caption(p,396,"从这里进入内部推演",GOLD,1.,33)
        row(p,518,"电芯候选","4 × 18650   /   串联",PAPER,growth(t,109.5))
        row(p,590,"单节设计包络","Ø18.6 × 65.2 mm",PAPER,growth(t,111.9))
        row(p,662,"包内与外壳",f"{self.receipt['mounted']} 项",CYAN,growth(t,114.1))
        caption(p,784,"先看正极顶盖与金属引线",PAPER,growth(t,116.5),32)
        p.note("电芯型号和导电结构按尺寸、电压与器件资料推演。原厂物料表未知。")

    def draw_cap(self,p,t):
        caption(p,390,"给每个窗口放一根检查圆柱",PAPER,1.,31)
        p.code(80,492,"FreeCAD   /   pack_clearance.py",["Part.makeCylinder(.38, 2.43, v, Z*s)","obj.common(probe).Volume"],growth(t,122.75))
        row(p,668,"第 1 节 · B1",f"{self.tax[0][-1]:.4f} mm³",RED,growth(t,124.6))
        row(p,741,"第 4 节 · KT",f"{self.tax[1][-1]:.4f} mm³",RED,growth(t,132.55))
        flag(p,t,837,False,"铜片侵入了检查圆柱",125.77)
        p.note("Ø0.76 mm 圆柱穿过帽盖。只检查这条几何通道，不推算排气能力。")

    def draw_holes(self,p,t):
        caption(p,386,"挪开抽头，让采样支路绕行",PAPER,1.,32)
        row(p,499,"初版遮挡","2 处",RED)
        row(p,561,"修订后遮挡","0 处",MINT,growth(t,139.6))
        for j in range(16):
            x,y=136+132*(j//4)+26*(j%2),710+26*((j//2)%2)
            c=RED if j in (1,14) else MINT
            col=tint(c,MINT,growth(t,137.5+1.5*(j==14),.8))
            p.dot(x,y,9.,col,1.)
            if j%4==0:
                p.text(f"第 {j//4+1} 节",x+13,y-72,24,PAPER,align=.5)
        flag(p,t,838,True,"4 节 × 4 窗，逐处复查",142.5)
        p.note("新旧件用同一坐标系对比。绿色圆柱是几何检查工具，实际电池里没有。")

    def draw_pad(self,p,t):
        p.code(80,383,"FreeCAD   /   solve_battery.py",["result = foam.distToShape(reference)","distance, pairs, kind = result"],growth(t,151.75))
        row(p,566,"旧端垫离外壳",f"{self.gap:.4f} mm",RED,growth(t,152.2))
        row(p,646,"重设支承后",f"{self.cc['foam']['9']['gap']:.4f} mm",MINT,growth(t,158.35))
        flag(p,t,785,True,"补上支承，垫块接触外壳",159.4)
        p.note("标出两个面之间最近的一对点。接触间距归零后，还要检查压缩量与耐久。")

    def draw_board(self,p,t):
        caption(p,389,"六层电池保护板    /    工程候选",PAPER,1.,31)
        for i,(role,chip) in enumerate([("电量计","TI   BQ40Z50-R2"),("独立过压保护","TI   BQ296100"),("功率管","TI   CSD17575Q3")]):
            row(p,498+72*i,role,chip,CYAN if not i else GOLD if i==2 else PAPER,growth(t,165.65+i*2.25))
        d=self.board
        caption(p,761,f"{d['parts']} 个器件    {d['lands']} 个焊盘    {d['nets']} 个网络",SOFT,growth(t,172.),28)
        caption(p,839,f"跨层连接靠 {d['vias']} 个过孔",PAPER,growth(t,174.),33)
        p.note("从电芯抽头回到板端器件。型号与布线属于可复算的重建设计。")

    def draw_logic(self,p,t):
        caption(p,391,"MC 网络    /    U1 第 19 脚到 R40",PAPER,1.,30)
        p.code(80,489,"Python   /   layout_pack.py",["recover(board[\"copper\"])","make_graph(m, missing)","make_graph(m, board)"],
            solve(t,(177.,0.),(181.,0.),(182.3,1.),(185.7,1.),(187.2,2.)))
        row(p,683,"移除两处孔铜","R40 第 1 脚断开",RED,growth(t,182.65))
        flag(p,t,798,True,"还原过孔，重新连通",186.94)
        p.note("铜层沿厚度拉开显示。两条亮线是同一网络的两处层间连接。")

    def draw_grid(self,p,t):
        caption(p,389,"8 A    /    只看正极输出铜路",PAPER,1.,32)
        speed_band(p,89,503,545)
        for i,x in enumerate([0.,self.plus/2,self.plus]):
            p.text(f"{x:.2f}",89+i*272.5,543,25,PAPER,"mono",align=.5 if i==1 else float(i>0))
        row(p,633,"Q2 到 J1 电压降",f"{self.plus:.2f} mV",GOLD,growth(t,191.6),w=261)
        for i,(r,c) in enumerate(zip(self.measure,(PAPER,CYAN))):
            row(p,715+62*i,f"网格 {r['pitch_mm']:.3f} mm",f"六段共 {r['series_mohm']:.3f} mΩ",c,growth(t,193.9+i*2.25),w=240)
        caption(p,868,f"加密后变化 {self.pwr['relative_change']*100.:.2f}%",MINT,growth(t,199.5),32)
        p.note("颜色表示相对 J1 的电位，单位 mV。右侧仅正极一段，电阻比较覆盖六段。")

    def draw_watts(self,p,t):
        q=self.mW
        groups=(("镍片",q["nickel_centres"],GOLD),("端部引线与抽头",q["connector_leads"]+q["end_taps"],CYAN),
                ("保护板铜箔",q["PCB"],MINT),("功率管、保险与分流",q["shunt"]+q["FET_pair"]+q["fuse"],PAPER))
        caption(p,381,"8 A    /    串联路径电阻",PAPER,1.,31)
        p.bars(groups,x=80,y=453,w=574,h=70,k=growth(t,206.,3.4),unit=" mΩ")
        row(p,760,"合计",f"{self.total:.2f} mΩ",PAPER,growth(t,209.73))
        caption(p,840,f"8² × {self.total/1000.:.5f} ≈ {self.ir:.2f} W",GOLD,growth(t,212.15),39)
        p.note("P = I²R。未计电芯、焊接界面、外部触点和电阻随温度的变化。")

    def draw_timing(self,p,t):
        caption(p,390,"数据与时钟    /    搜索违规组合",SOFT,1.,30)
        row(p,497,"标称时钟","80 kHz ± 1%",PAPER)
        row(p,568,"总线电容","45 至 140 pF",PAPER,growth(t,219.6))
        flag(p,t,671,True,"设定范围内未找到违例",221.6)
        flag(p,t,786,False,"上限放到 250 pF，有反例",224.7)
        p.note("用 Z3 检查脉宽和信号边沿。协议、保护固件与抗干扰性能仍需实测。")

    def draw_home(self,p,t):
        pairs=self.receipt["pairs"]
        caption(p,390,"把检查放回同一套装配",PAPER,1.,33)
        row(p,497,"外壳与仓座",f"{pairs['outer']} 对",GOLD,growth(t,229.7))
        row(p,566,"包内构件",f"{pairs['inside']} 对",GOLD,growth(t,231.5))
        row(p,635,"板卡与周边",f"{pairs['contact']} 对",GOLD,growth(t,233.4))
        flag(p,t,763,True,"检查组合未检出实体重叠",235.8)
        p.note("取单模块工程的实体配合。整机仓座、线束与主架在 A06 一起复核。")
