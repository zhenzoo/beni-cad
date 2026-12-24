from __future__ import annotations
from chapters import *
import circuit_geometry as cg
import circuit_graphics as fx
from circuit_records import records


class Film(Sequence):
    key="A13"
    name="from-model-to-circuit"
    opener=("From CAD *to PCB","从模型到电路")
    closing=("Before *power","上电之前")
    runtime=124.
    tail=7.
    feather=.65
    chapters=((0.,"past","Inside *the head","上一轮，先拆开看"),
              (8.25,"photo","One row *or two?","实拍改掉了旧假设"),
              (17.75,"draft","Draw *the circuit","先画原理图"),
              (26.25,"copper","Route *the net","第 14 路怎样接通？"),
              (33.75,"swap","The twin *error","两边一起画错呢？"),
              (42.75,"links","To *the lights","沿主控板找到前脸灯"),
              (50.25,"rise","Rise *time","灯板信号慢在哪里？"),
              (60.25,"bay","Behind *the pack","电池后还有一块板"),
              (71.75,"map","Map *each pin","先做断电测绘板"),
              (81.5,"input","A *separate test","独立试板测 5 V 输入"),
              (91.75,"carrier","Eleven *feeds","载板怎样分配 3 A？"),
              (99.75,"feeds","Share *the load","加宽走线，调整电阻"),
              (108.,"ground","The return *path","回流脚仍然超限"),
              (115.,"files","From PCB *to STEP","导出，再装回去检查"))
    audio=((.4,"air"),(3.9,"glass"),(6.25,"row"),(8.9,"focus"),(11.29,"tap"),(12.62,"fail"),
           (14.35,"seat"),(17.24,"air"),(19.84,"tap"),(21.05,"row"),
           (23.41,"contact"),(25.38,"pulse"),(26.63,"row"),(28.74,"tap"),(30.01,"fail"),
           (32.06,"ok"),(34.2,"tap"),(35.8,"pulse"),(38.15,"fail"),(40.32,"ok"),(42.45,"air"),
           (45.35,"focus"),(47.91,"row"),(50.1,"glass"),(51.19,"pulse"),(53.31,"fail"),(55.11,"row"),
           (57.47,"ok"),(59.89,"soft"),(62.41,"air"),(64.04,"contact"),(65.57,"servo"),(67.34,"tap"),
           (68.19,"seat"),(69.65,"focus"),(71.9,"air"),(73.96,"row"),(76.54,"contact"),(78.78,"pulse"),
           (81.07,"air"),(83.62,"seat"),(85.19,"tap"),(87.28,"pulse"),(89.09,"soft"),(91.5,"air"),
           (94.17,"row"),(96.58,"focus"),(98.06,"servo"),(100.29,"fail"),(102.19,"pulse"),
           (104.88,"ok"),(107.98,"row"),(110.81,"fail"),(114.5,"air"),(117.31,"seat"),
           (119.44,"row"),(121.46,"rise"))
    stops=(3.12,6.5,9.79,12.26,15.35,18.3,21.4,24.66,27.,28.78,30.96,32.88,35.85,39.1,41.22,44.43,
           47.78,49.65,53.75,57.6,60.,63.14,65.75,68.67,70.65,73.6,76.,79.4,82.52,85.97,89.24,93.67,
           96.49,99.16,101.35,105.25,108.8,112.09,116.87,120.72,123.37)

    @staticmethod
    def register(g):
        cg.attach(g)

    def prepare(self):
        g=self.g
        self.o=g.origin12[:3,3]
        self.sources=cg.sources()
        self.receipt,data=records()
        self.lines,self.map_routes,self.ramps,self.rail_pos,self.samples,self.amps=data
        self.elec=self.receipt["bus"]
        self.supply=self.receipt["power"]
        self.rampdata=self.receipt["probe"]
        self.pic=source_image(cg.rev.PHOTOS/"28-img14.jpg")
        self.target=np.array(g.trial12["contacts"])+self.o
        self.target[:,2]=self.o[2]+72.33
        self.receipt["contacts"]=dict(old=g.replay12["old_jf"],observed=g.replay12["matrix"],
                                      photo=digest(cg.rev.PHOTOS/"28-img14.jpg"),assigned=False)
        self.cpu=g.starts("PCB_CPU_")&~g.starts("PCB_CPU_Copper_","PCB_CPU_Vias")
        self.isp=g.starts("PCB_ISP_")&~g.starts("PCB_ISP_Copper_","PCB_ISP_Vias")
        self.camboard=g.starts("PCB_Sensor_")&~g.starts("PCB_Sensor_Vias","PCB_Sensor_Copper_")
        self.bridge=g.starts("Head_Flex_Bridge")
        self.flex=g.starts("Head_Flex_Image")
        self.optics=g.starts("Head_Prime_")
        self.eyes=g.starts("PCB_EyeL_","PCB_EyeR_")
        self.led=g.named("PCB_EyeL_Set_F_D_Lid","PCB_EyeR_Set_F_D_Lid")
        self.leftport=g.named("PCB_CPU_JEL_Fingers")
        self.chip=g.named("PCB_CPU_U1_Case")
        self.legacy=g.starts("PCB_ISP_JF_")
        self.matrix=g.named("CameraBTB","CameraContacts")
        self.tip=g.named("CameraContacts")
        self.frontglass=g.starts("Head_Prime_Window","Head_Prime_Face","Head_Prime_Lip")
        self.battery=self.pack&self.exterior
        self.latch=[g.named("Battery_QuickRelease_Latch","Battery_Grip_Texture_Left"),
                    g.named("Battery_QuickRelease_Latch_Right","Battery_Grip_Texture_Right")]
        self.cell=g.named(*g.sets12["Service"])
        self.door=g.named("BayGuard")
        self.shell=g.named("BayRevision")
        self.extra=g.starts("Upper")
        self.tabs=np.array([[g.card12["tail"]["contact_plane_x"],v,21.5] for v in g.trial12["pads"]])+self.o
        self.boards={}
        for name in cg.CENTER:
            self.boards[name]=g.starts("Film."+name+".")
        self.wires={k:g.named(k) for k in g.ledger13}
        self.loose=g.select(lambda n,_:n in g.ledger13 and g.ledger13[n][1].startswith(("J","R","D","C")))
        self.narrow=g.select(lambda n,_:n.endswith(".old"))
        self.wide=g.select(lambda n,_:n.endswith(".taper"))
        self.jf=self.boards["JF27"]
        self.jlines=[g.named(f"Film.JF27.route.T{i:02d}.wire") for i in range(1,28)]
        self.jpads=[g.named(f"Film.JF27.pad.T{i:02d}.land") for i in range(1,28)]
        self.jcoords=[self.local("JF27",[(x,4.),(x,12.)]) for x in (9.6,10.)]
        self.connection=[self.local("Map18",q) for q in self.map_routes]
        self.c1=g.starts("Film.SenseC.C1.")
        self.taps={k:self.local("X5Bench",[p])[0] for k,p in self.rail_pos.items()}
        self.conclusion=(("已复算","原理图、布线和电路响应",CYAN),
                         ("首件待测","原机针序、接触电阻",GOLD),
                         ("目前只供评审","未通电，未放行生产"))
        self.path()

    def local(self,k,arr,z=.066):
        m=self.g.poses13[k]
        a=np.column_stack((arr,np.full(len(arr),self.g.art13[k]["top"]+z)))
        return a@m[:3,:3].T+m[:3,3]

    def path(self):
        def c(x,y,z,span,az,el,cx=.68,cy=.5,lens=95.):
            return Cam(tuple(self.o+[x,y,z]),span,az,el,cx,cy,lens)
        def b(name,span,az,el,cx=.68,cy=.5,lens=96.,offset=(0,0,0)):
            return c(*(np.array(cg.CENTER[name])+offset),span,az,el,cx,cy,lens)
        top=c(15.5,0.,71.5,23.,0.,88.5,.68,.49,96.)
        pair=b("JF27",24.,0.,81.,.68,.5,135.)
        probe=b("Map18",104.,174.,66.,.68,.49)
        rdk=b("X5Bench",183.,172.,66.)
        feed=c(-107.6,-260.,1.,31.,180.,81.,.68,.49,135.)
        ground=c(-106.66,-252.48,1.,14.7,174.,77.,.68,.5,155.)
        self.track=((0.,HOME),(3.4,c(24.,0.,68.,259.,-5.,11.,.658)),
                    (6.48,c(16.,0.,74.,171.,-65.,24.,.68,.507,103.)),
                    (8.73,c(17.,0.,71.,75.,-36.,60.,.68,.51,113.)),
                    (11.38,top),(15.07,top),(17.65,c(15.,4.,73.,86.,-18.,62.)),
                    (19.85,c(12.,24.,78.,112.,-14.,52.)),
                    (22.74,b("JF27",42.,12.,51.)),(25.6,pair),(27.8,b("JF27",23.,-4.,77.)),
                    (30.12,pair),(41.12,pair),(43.92,c(12.,17.,82.,117.,-28.,54.)),
                    (46.21,c(3.,6.,85.,148.,-16.,54.)),
                    (48.79,c(32.,14.,82.,157.,28.,36.)),
                    (51.75,c(50.,19.,78.,137.,11.,10.)),
                    (54.75,c(51.,29.66,78.,71.,-9.,5.)),
                    (58.,c(49.,29.66,78.,67.,10.,-3.)),
                    (61.44,c(33.,8.,58.,282.,26.,13.,.657)),
                    (64.33,c(-18.,0.,12.,433.,117.,18.,.652)),
                    (66.58,c(-68.,0.,8.,272.,166.,13.,.677)),
                    (68.83,c(-40.,-1.,17.,141.,173.,7.)),
                    (71.28,c(-35.,3.,22.,98.,186.,10.)),
                    (74.37,c(-74.,-42.,9.,287.,197.,24.)),
                    (77.43,probe),(79.9,b("Map18",98.,187.,60.)),
                    (82.96,c(-110.,-110.,1.,221.,186.,44.)),
                    (85.51,b("SenseC",85.,166.,56.)),
                    (88.76,b("SenseC",70.,191.,49.,offset=(-1.,-3.,1.))),
                    (90.45,b("SenseC",71.,194.,54.,offset=(-1.,-3.,1.))),
                    (93.73,c(-110.,-193.,1.,291.,186.,48.)),(96.25,rdk),
                    (98.53,c(-109.,-246.,1.,86.,193.,55.)),
                    (100.95,feed),(106.92,feed),(109.19,c(-108.,-256.,1.,34.,175.,71.)),
                    (111.42,ground),(113.48,ground),(116.68,b("X5Bench",119.,151.,49.)),
                    (118.82,b("X5Bench",218.,169.,36.)),
                    (121.65,c(-58.,-92.,3.,622.,104.,19.,.639,.492,77.)),(124.,HOME))

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,az=42.-3.*ramp(t,0.,4.8),span=494.,cx=.623,el=15.),k)
        s.body(1.-.18*k,.27*k)
        s.focus(self.exterior&self.head,.44*k)
        s.show(self.exterior&self.head,1.-.57*k,2,.20*k)
        s.focus(self.eyes,k,accent=.33,rgb=ICE)
        s.focus(self.cpu|self.isp,.92*k,accent=.08,rgb=ICE)
        s.mark(self.led,.82*k,WARM)
        s.focus(self.frontglass,k,accent=.27,rgb=ICE)
        s.focus(self.g.starts("Head_FinL","Head_FinR")&self.exterior,k,accent=.15,rgb=WARM)
        s.veil=.72*k

    def hero_graph(self,p,a):
        p.save(a,label="LED")
        fx.rise_chart(p,self.lines,1.,1.)
        caption(p,814,"前脸灯总线   /   200 pF 上升时间",SOFT,sz=28)
        before,after=self.elec["ns"]
        caption(p,881,f"{before:.0f} → {after:.0f} ns",GOLD,sz=62)
        p.restore()

    def animate(self,s,t):
        g=self.g
        A=lambda a,b,c:gate(t,a,b,c)
        shell=1.-A(1.25,62.07,3.84)-A(63.46,124.,5.94)
        s.ground=shell
        s.body(shell,layer=2)
        s.limit=.456
        s.overlay(self.shade,t)
        s.veil=solve(t,(0.,0.),(4.,.78),(9.,.99),(60.,.92),(62.,.37),
                     (65.,.78),(69.,.99),(119.,.96),(124.,0.))
        s.metrics.update(segment=round(t,5))
        if t<62.07:
            self.head_motion(s,t,shell)
        if 17.4<t<45.:
            self.jig(s,t)
        if 63.46<t<124.:
            self.rear_motion(s,t,shell)
        if t>71.:
            self.bench(s,t)

    def shade(self,p,t):
        k=gate(t,1.,61.,3.)+gate(t,64.,123.,4.)
        p.shade(0,0,772,0,[(INK,.4*k),(INK,.46*k),(INK,0.)],[0.,.83,1.],box=(0,0,772,1080))
        p.shade(0,937,0,1080,[(INK,0.),(INK,.58*k)], [0.,1.],box=(0,937,835,145))

    def head_motion(self,s,t,shell):
        g=self.g
        A=lambda a,b,c:gate(t,a,b,c)
        H=lambda a,b:ramp(t,a,b)
        old=A(1.42,22.47,3.49)
        led=A(41.68,61.35,3.04)
        fold=A(5.68,10.9,2.2)
        close=A(7.6,18.76,2.6)
        change=H(12.84,14.71)
        s.show(self.optics,old*(1.-A(5.4,23.,2.46)),1)
        s.show(self.optics&self.exterior,max(shell,old*(1.-A(5.4,23.,2.46))),1)
        s.show(self.cpu|self.bridge,old*(1.-A(6.29,22.55,2.25))+led*(1.-A(48.,61.99,3.1)),0)
        s.shift(self.cpu,[0.,0.,18.*fold])
        s.show(self.bridge,(1.-A(4.7,61.,1.6))*(old+led),1)
        s.show(self.isp&~self.legacy,(old+led)*(1.-close)*(1.-A(47.2,61.,2.21)),1,.18)
        s.show(self.camboard|self.flex,old*(1.-A(7.45,23.,2.12)),1)
        s.shift(self.camboard,[7.2*fold,0.,0.])
        s.show(self.legacy,old*(1.-change))
        s.show(g.named("PCB_ISP_JF_Case","PCB_ISP_JF_Latch"),old*(1.-change)*(1.-.64*close),1)
        s.mark(g.named("PCB_ISP_JF_Fingers"),.52*close,WARM)
        s.mark(self.flex,.61*A(4.48,8.83,1.),WARM)
        s.mark(self.chip,.49*(A(3.61,7.41,1.)+A(44.,48.,1.)),ICE)
        s.show(self.matrix,old*change)
        s.show(g.named("CameraBTB"),old*change*.57,1)
        s.mark(self.tip,.57*change,ICE)
        s.show(g.named("CameraTail","CamPixel"),old*change*H(16.2,18.63),1)
        rings=A(13.41,17.86,1.26)
        if rings>0.:
            for i,q in enumerate(self.target):
                s.overlay(fx.point,s.cam,q,rings*H(13.52+.084*(i%20),13.84+.084*(i%20)),GOLD if i<20 else CYAN,6.4)
        f=A(44.63,61.36,2.01)
        s.show(self.eyes,f,0)
        s.mark(self.eyes,.19*f,ICE)
        s.mark(self.leftport,.91*A(45.,49.78,1.41),WARM)
        s.mark(self.led,.85*A(48.2,60.26,1.67),WARM)
        s.props[self.led,0]=A(54.,60.5,1.8)*.49
        s.overlay(fx.lead,s.cam,s.fix("PCB_CPU_U1_Case"),A(4.4,6.81,.74),521,CYAN)
        s.overlay(fx.lead,s.cam,s.fix("PCB_ISP_JF_Fingers"),A(6.95,10.65,1.04),801,GOLD)
        s.overlay(fx.lead,s.cam,s.fix("PCB_CPU_JEL_Fingers"),A(45.8,48.6,1.),681,GOLD)
        s.overlay(fx.point,s.cam,s.fix("PCB_EyeL_U1_Case"),A(48.19,50.49,.63),CYAN,12.)
        s.metrics.update(matrix=change,stack_mm=18.*fold,photo_rows=len(self.g.scans12))

    def jig(self,s,t):
        A=lambda a,b,c:gate(t,a,b,c)
        H=lambda a,b:ramp(t,a,b)
        live=A(17.4,45.,2.97)
        missing=A(29.4,32.42,.51)
        swap=A(34.56,40.59,.82)
        s.show(self.jf,live)
        s.mark(self.jf,.06*live,ICE)
        start=self.jcoords[1][0][0]
        progress=H(23.62,25.8)
        for i,(pad,route) in enumerate(zip(self.jpads,self.jlines)):
            k=progress if i==13 else H(25.58+i*.069,26.56+i*.069)
            sel=H(19.65+.068*i,20.53+.068*i)
            s.show(pad,live*sel)
            s.show(route,live*(k>.001)*(1.-missing if i==13 else 1.))
            if 0.<k<1.:
                s.transform[route,0,0]=k
                s.transform[route,0,3]=(1.-k)*start
            if i in (12,13):
                color=ICE if i==12 else WARM
                alpha=H(33.25,34.2) if i==12 else H(21.4,22.63)
                s.mark(pad|route,alpha*.78,color)
                s.props[route,0]=.26*alpha
        s.overlay(fx.route,s.cam,self.jcoords[1],progress,A(23.,29.24,1.),GOLD,5.)
        s.overlay(fx.numbering,s.cam,self.jcoords,A(33.15,42.12,.95),swap,True)
        s.overlay(fx.point,s.cam,self.jcoords[1].mean(0),missing,RED,24.)
        s.overlay(self.draw_pin,s.cam,self.jcoords[1],A(23.51,33.42,1.37),missing)
        s.metrics.update(draw=progress,open=missing,swapped=swap,copper=float(s.opacity[self.jlines[13]][0]),
                         routed=sum(int(s.opacity[q][0]>.95) for q in self.jlines))

    def draw_pin(self,p,cam,points,a,missing):
        if a<.001:
            return
        for pos,label,sign in zip(cam.project(points),("J1 · 14","J2 · 14"),(1,-1)):
            x,y=pos
            yy=y+sign*73.
            if 738<x<1760 and 27<yy<1050:
                p.line(x,y,x,y+sign*47,GOLD,a,2.2)
                fx.key(p,x,yy-13,a,label,GOLD)
        if missing>.01:
            x,y=cam.project(points.mean(0))
            for h in (-1,1):
                p.line(x-10,y-10*h,x+10,y+10*h,RED,missing,4.)

    def rear_motion(self,s,t,shell):
        A=lambda a,b,c:gate(t,a,b,c)
        H=lambda a,b:ramp(t,a,b)
        g=self.g
        travel=solve(t,(63.,0.),(64.91,0.),(65.77,13.),(67.42,80.))
        grip=A(63.78,66.21,.52)
        s.show(self.battery,(1.-A(66.03,123.83,1.57)),0)
        s.shift(self.battery,[-travel*(1.-H(68.,69.)),0.,0.])
        for i,sel in enumerate(self.latch):
            s.shift(sel,[0.,(-1 if i==0 else 1)*1.72*grip,0.])
            s.mark(sel,grip*.73,WARM)
        bay=A(64.92,76.23,3.21)
        s.show(self.cell,bay,0)
        s.show(self.shell,bay*(1.-.8*H(68.21,70.25)),2,.2)
        s.show(g.starts("PDB_Blade_"),bay*(1.-H(69.,70.64)),1)
        for j,k in enumerate(("BayScrew2","BayScrew4")):
            lift=H(66.58+j*.18,67.95+j*.18)
            sel=g.named(k)
            s.show(sel,bay*(1.-H(67.21+j*.18,68.+j*.18)),0)
            s.warp(sel,axis_angle([1.,0.,0.],-lift*math.tau*16,s.fix(k))).shift(sel,[-lift*15.,0.,0.])
        s.show(self.door,bay*(1.-H(68.63,69.57)),0)
        s.mark(self.door,.59*A(66.6,69.43,.85),WARM)
        s.shift(self.door,[-H(68.22,69.73)*32.,0.,0.])
        s.mark(g.named("ServiceShell"),.5*A(69.04,74.21,1.1),ICE)
        s.show(g.named("UpperTail"),bay*(1.-H(69.63,70.8)*.76),1)
        s.mark(self.extra,.67*A(69.63,74.13,1.1),WARM)
        s.overlay(fx.route,s.cam,self.tabs,H(69.54,71.66),A(69.3,73.32,.79),GOLD,2.8)
        s.metrics.update(pack=travel,service=bay)

    def bench(self,s,t):
        A=lambda a,b,c:gate(t,a,b,c)
        H=lambda a,b:ramp(t,a,b)
        g=self.g
        raw=self.boards["Map18"]
        probe=A(71.45,85.84,2.91)
        u=A(80.26,97.,2.68)
        v=A(90.71,122.46,3.27)
        s.show(raw,probe)
        s.show(raw&self.loose,probe*H(77.24,78.8))
        s.shift(raw&self.loose,[0.,0.,5.7*(1.-H(77.35,78.87))])
        for i,path in enumerate(self.connection):
            k=H(73.19+i*.112,74.99+i*.112)
            wire=self.wires[f"Film.Map18.route.M{i+1:02d}.wire"]
            s.show(wire,probe*k)
            s.mark(wire,.4*probe,JADE)
            s.overlay(fx.route,s.cam,path,k,A(73.72,77.73,.87),CYAN,2.35)
        s.overlay(fx.route,s.cam,self.connection[13],H(77.45,79.15),A(77.21,81.88,.94),GOLD,4.4)
        card=self.boards["SenseC"]
        s.show(card,u)
        s.shift(card&self.loose,[0.,0.,4.*(1.-H(81.5,84.61))])
        for j,k in enumerate(("CC1","CC2","VBUS")):
            f=(A(82.65+.7*j,86.11+.6*j,1.) if j<2 else A(85.8,91.82,1.15))
            wire=self.wires["Film.SenseC.route."+k+".wire"]
            s.mark(wire,.9*f,ICE if j==0 else WARM)
            s.props[wire,0]=.34*f
        s.mark(self.c1,.54*A(85.62,91.55,1.25),WARM)
        s.overlay(fx.point,s.cam,s.fix("Film.SenseC.C1.ceramic"),A(86.61,90.83,.86),GOLD,27.)
        rdk=self.boards["X5Bench"]
        s.show(rdk,v)
        bare=A(96.23,117.54,2.58)
        s.show(rdk&self.loose,v*(1.-bare),1)
        s.shift(rdk&self.loose,[0.,0.,7.9*bare])
        improve=1.-A(97.14,104.32,1.43)
        s.show(self.narrow,v*(1.-improve),0)
        s.show(self.wide,v*improve,1)
        flow=A(94.43,109.33,1.32)
        s.mark(self.narrow,flow*.79,WARM)
        s.mark(self.wide,flow*.78,ICE)
        pins=self.supply["rail"]
        for j,pin in enumerate(pins):
            rad=7.7 if pin not in (253,255) else 11.
            s.overlay(fx.point,s.cam,self.taps[pin],flow*H(94.06+j*.19,94.86+j*.19),GOLD if improve<.5 else CYAN,rad)
        limit=A(108.25,115.08,1.06)
        s.mark(self.wires["Film.X5Bench.route.GND.wire"],.74*limit,ICE)
        s.overlay(fx.point,s.cam,self.taps[260],limit,RED,21.)
        s.overlay(fx.lead,s.cam,self.taps[260],limit,676,RED)
        s.overlay(self.measure,s.cam,A(100.6,107.57,.72),improve)
        s.metrics.update(map18=probe,sense=u,x5=v,taper=improve,limit=limit,packages=1.-bare)

    def measure(self,p,cam,a,f):
        if a<=.001:
            return
        x,y=cam.project(self.local("X5Bench",[(79.,42.571)])[0])
        c=tint(GOLD,CYAN,f)
        p.rings(x,y,a,c,13.)
        p.path([(x,y+13.),(x,y+56.),(x+24.,y+82.)],INK,.6*a,4.)
        p.path([(x,y+13.),(x,y+56.),(x+24.,y+82.)],c,a,1.8)
        p.rect(x+10,y+82,283,56,INK,.87*a,6.)
        p.text("253  ·  0.18 mm",x+33,y+97,29,GOLD,"mono",a=a*(1.-ramp(f,0.,.48)),width=244)
        p.text("253  ·  0.24 mm",x+33,y+97,29,CYAN,"mono",a=a*ramp(f,.52,1.),width=244)

    def end(self,s,t):
        super().end(s,t)
        s.mark(self.head&self.exterior,.11*gate(t,0.,self.tail,2.1),ICE)

    def draw_past(self,p,t):
        q=self.elec["counts"]
        caption(p,398,"上一轮   /   FreeCAD + Blender",SOFT,sz=28)
        caption(p,469,"把主控板和影像板拆开",PAPER,sz=41)
        caption(p,554,"能看堆叠，也能查装配干涉。",SOFT,sz=30)
        k=growth(t,3.54)
        fx.numeral(p,694,"这一次  /  可追溯的独立路径",f"{q['legacy']} → {q['unique']} 条",CYAN,k,58)
        p.note(f"复核 {q['boards']} 块重建板，剔除重名和反向重复后增加 {q['new']} 条。",k)

    def draw_photo(self,p,t):
        fx.photo(p,self.pic,self.g.scans12,t)
        pair=self.receipt["contacts"]
        k=ramp(t,12.84,14.71)
        row(p,751,"旧模型",f"单排 {pair['old']} 针",GOLD,sz=31)
        row(p,837,"实拍可见","两排，各 20 个触点",CYAN,growth(t,10.56),sz=34)
        p.note("同一机位换上双排候选件。针距与电气定义仍待测。",k)

    def draw_draft(self,p,t):
        caption(p,382,"KiCad    /    JF27 工具试板",CYAN,sz=32)
        fx.enlarged(p,"KiCad",448,ramp(t,18.04,20.15),ramp(t,20.59,22.32))
        p.code(80,726,"scripts/eda/kicad.py",["schematic(path, case)",'pcb(path, case, source["lands"])'],ramp(t,21.7,23.32))
        p.note("用旧版 27 针做对照试板。先定义两端，再生成焊盘。")

    def draw_copper(self,p,t):
        caption(p,383,"顶层铜线   /   T14",SOFT,sz=28)
        row(p,453,"连线","J1.14 → J2.14",GOLD,sz=33)
        row(p,531,"线宽","0.16 mm",PAPER,sz=33)
        row(p,607,"实际长度","8.00 mm",PAPER,sz=33)
        t1=ramp(t,29.55,30.)
        t2=ramp(t,31.83,32.34)
        k=1.-ramp(t,29.21,29.53)
        p.verdict(80,771,True,"27 路全部布通",k*growth(t,28.24,.45))
        p.verdict(80,771,False,"删除 T14，检出断线",t1*(1.-t2))
        p.verdict(80,850,True,"补回铜线，重新通过",t2)
        p.note("两款软件都能用布线规则检查找到这处缺口。",t1)

    def draw_swap(self,p,t):
        caption(p,395,"故障注入   /   原理图与封装",SOFT,sz=29)
        caption(p,456,"同步交换 J2 的 14、15 脚",GOLD,sz=37)
        k=growth(t,35.33,.56)
        h=growth(t,37.6,.54)
        z=growth(t,40.02,.58)
        row(p,572,"KiCad","内检未报错",PAPER,k)
        row(p,644,"LibrePCB","内检未报错",PAPER,k)
        p.verdict(80,758,False,"独立针表查出两处错脚",h*(1.-z))
        p.verdict(80,821,True,"恢复针序，逐脚吻合",z)
        p.note("两份图可以彼此一致，也可以一起违背接线要求。",h)

    def draw_links(self,p,t):
        caption(p,395,"新增路径   /   LED 数据线",SOFT,sz=29)
        seq=[("主控芯片","U1  ·  BND182"),("主控排线座","JEL  ·  3 脚"),
             ("左灯板接口","JE  ·  3 脚"),("灯光驱动","U1  ·  17 脚")]
        for j,(k,val) in enumerate(seq):
            y=495+j*89
            a=growth(t,43.5+1.31*j,.68)
            if j:
                p.line(98,y-61,98,y+11,CYAN,a*.72,2.1)
            p.rings(98,y+16,a,CYAN,8.)
            row(p,y,k,val,PAPER,a,x=134,w=210,sz=29)
        p.note("附录 B 提供拆解线索。脚号来自重建网络，待实机测绘。")

    def draw_rise(self,p,t):
        a=ramp(t,50.61,52.86)
        b=ramp(t,54.12,56.49)
        fx.rise_chart(p,self.lines,a,b)
        before,after=self.elec["ns"]
        z=ramp(t,54.1,54.56)
        k=ramp(t,52.2,52.64)
        p.verdict(80,807,False,f"{before:.0f} ns，超过 300 ns",k*(1.-z))
        p.verdict(80,807,True,f"改用 1.6 kΩ，降至 {after:.0f} ns",b)
        row(p,887,"40 组边界试算","24 组不合格 → 0 组",CYAN,growth(t,56.51),w=211,sz=28)
        p.note("ngspice 试算   /   1.8 V、200 pF，测 30% 到 70% 的上升时间。")

    def draw_bay(self,p,t):
        caption(p,393,"拆机记录   /   附录 B",SOFT,sz=29)
        caption(p,467,"先取下电池，再移开挡件",PAPER,sz=40)
        u=growth(t,64.81)
        v=growth(t,67.52)
        row(p,587,"外露接口","充电口",SOFT,u,sz=32)
        row(p,665,"挡件下方","独立 USB-C 小板",CYAN,v,sz=32)
        row(p,743,"向上的排线","记录为 18 芯",GOLD,growth(t,68.29),sz=32)
        p.note("小板的位置和排线方向来自拆机记录。每根线做什么还未知。",v)

    def draw_map(self,p,t):
        caption(p,391,"Map18   /   18 路互相独立",GOLD,sz=31)
        fx.enlarged(p,"Map18",448,ramp(t,72.11,74.02),ramp(t,76.71,78.41))
        p.code(80,737,"scripts/eda/port_design.py",["b.wire_to(a, k, nets[p])"],0.,a=growth(t,73.22))
        caption(p,877,"第 14 脚 → 第 14 个测点",CYAN,growth(t,77.71),sz=35)
        p.note("把每一芯引到独立测试孔。只查通断，不预设 USB 针序。")

    def draw_input(self,p,t):
        k=ramp(t,84.43,84.96)
        a=ramp(t,84.89,86.99)
        b=ramp(t,87.41,89.2)
        p.save(1.-ramp(t,84.03,84.42))
        caption(p,402,"SenseC   /   电源支路",GOLD,sz=34)
        fx.load_circuit(p,ramp(t,81.91,83.22))
        p.restore()
        p.save(k)
        fx.current_chart(p,self.ramps,a,b)
        old,new=self.rampdata["peak"]
        row(p,842,"输入峰值",f"{old:.2f} → {new:.2f} mA",CYAN,b,w=156,sz=34)
        p.restore()
        p.note("仅改变 0 到 5 V 的上升时间。独立试板未接原机或电池。")

    def draw_carrier(self,p,t):
        caption(p,402,"X5Bench  /  RDK X5 模组试验载板",SOFT,sz=29)
        row(p,518,"铜层","4 层",PAPER)
        row(p,603,"供电端","11 个触点",GOLD,growth(t,93.35))
        row(p,688,"单针上限","300 mA",PAPER,growth(t,94.62))
        caption(p,829,"平均 273 mA，会超限吗？",GOLD,growth(t,96.08),sz=37)
        p.note("这里检验独立载板的分流。平均值看不出哪根针最吃力。")

    def draw_feeds(self,p,t):
        k=ramp(t,102.89,104.32)
        fx.feeders(p,self.samples,self.supply["rail"],k)
        before,after=self.supply["hot"]
        p.verdict(80,785,False,f"初版峰值 {before:.2f} mA",1.-ramp(t,102.6,103.24))
        p.verdict(80,785,True,f"改后峰值 {after:.2f} mA",ramp(t,103.36,104.03))
        row(p,874,"均流电阻","1.0 Ω → 1.1 Ω",CYAN,sz=30)
        p.note("3 A、70 ℃，每版试算 2,048 种阻值组合。虚线为上限。")

    def draw_ground(self,p,t):
        caption(p,398,"71 个地脚   /   偏差试算",SOFT,sz=28)
        row(p,478,"其余地脚","90 mΩ",PAPER)
        row(p,554,"第 260 脚","10 mΩ",GOLD,growth(t,108.79))
        k=growth(t,110.03)
        fx.numeral(p,663,"第 260 脚分得的电流",f"{self.supply['return_ma']:.2f} mA",RED,k,59)
        p.verdict(80,858,False,"超过 300 mA，暂停放行",growth(t,110.97))
        p.note("3 A、20 ℃ 仿真。接触电阻更低的脚分流更多，需测首件。")

    def draw_files(self,p,t):
        caption(p,402,"KiCad   /   三套评审包",CYAN,sz=31)
        row(p,509,"铜层与板框","Gerber",PAPER)
        row(p,594,"钻孔坐标","Excellon",PAPER,growth(t,115.95))
        row(p,679,"贴装与方向","IPC-2581",PAPER,growth(t,116.88))
        row(p,764,"装配回读","STEP → FreeCAD",PAPER,growth(t,117.77))
        n=sum(q["turns"] for q in self.receipt["boards"].values())
        caption(p,870,f"交接副本校正了 {n} 处贴装角度",GOLD,growth(t,118.95),sz=33)
        p.note("以原生板图和装配实体核对元件朝向。交接包只供评审。")
