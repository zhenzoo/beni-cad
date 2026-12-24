from __future__ import annotations

from chapters import *
import revision_geometry as source


def rail(t, *marks):
    return solve(t, *marks)


def travel(t):
    return rail(t, (0.,0.), (11.,0.), (12.33,12.), (15.8,72.), (96.5,72.), (100.,12.), (101.33,0.))


def release(t):
    return rail(t, (0.,0.), (8.,0.), (9.,.86), (9.74,.86), (10.85,1.72), (12.33,1.72), (13.2,0.),
                (99.,0.), (100.,1.72), (101.45,1.72), (102.42,0.))


def slide(t):
    return rail(t,(0.,0.),(49.25,0.),(50.84,1.),(53.5,1.),(56.37,14.),(57.13,14.),(60.66,0.))


def depth(t):
    return rail(t,(0.,52.),(75.,52.),(77.8,0.),(86.22,0.),(89.48,52.))


def reveal(t):
    return ramp(t,20.22,22.08)


def match(t):
    return ramp(t,115.83,117.85)


def mount(t):
    return rail(t,(0.,28.),(141.18,28.),(143.5,13.82),(145.6,13.82),
                (147.43,28.),(148.41,28.),(150.72,0.),(151.72,0.),(154.,28.))


def point(p,cam,xyz,u,c=GOLD,r=12.):
    if u<.001:
        return
    x,y=cam.project(xyz)
    if 687.<x<1879. and 38.<y<1042.:
        p.rings(x,y,u,c,r)


def band(p,cam,points,k,a,c=GOLD):
    if a<.001:
        return
    seen=cam.project(points)
    if np.max(seen[:,1])>1070. or np.min(seen[:,1])<22.:
        return
    traced(p,seen,k,c,a,3.4)
    for j,(x,y) in enumerate(seen):
        p.rings(x,y,ramp(k*len(points),j-.5,j+.54)*a,c,8.)


def leader(p,cam,xyz,u,y,c):
    if u<.001:
        return
    x,h=cam.project(xyz)
    if 715.<x<1890. and 37.<h<1043.:
        p.leader((x,h),x=623,y=y,c=c,a=u,elbow=78)


def panel(p,y,label,value,colour=GOLD,alpha=1.,size=59):
    caption(p,y,label,SOFT,alpha,28)
    caption(p,y+56,value,colour,alpha,size)


def out(a):
    return ramp(a,.52,.0)


def incoming(a):
    return ramp(a,.48,1.)


def fillgraph(p,base,top,k):
    qty=("电池与挡片","挡片与插座","背夹与阻焊","壳脚与阻焊","背夹盲孔底")
    left=427
    lo=left-144
    p.line(left,411,left,720,STROKE,.67,1.6)
    for i,(a,b) in enumerate(zip(base,top,strict=True)):
        level=422+61*i
        v=mix(a,b,k)
        w=1480*v
        c=RED if v<0 else GOLD if v<.03-.00001 else CYAN
        p.text(qty[i],80,level-2,26,PAPER,width=211)
        p.line(lo,level+10,left+175,level+10,STROKE,.16,1.)
        p.rect(min(left,left+w),level+2,max(1.,abs(w)),16,c,.88,3.)
        p.text(f"{v:+.2f}",692,level-2,24,c,"mono",align=1.)
    p.text("间隙下限  /  mm",80,757,24,SOFT)
    p.text("负值表示相交",692,757,24,SOFT,align=1.)


class Film(Sequence):
    key="A12"
    name="inside-the-bay"
    opener=("Hidden *boards","电池仓与主摄改版")
    closing=("Order *matters","装配顺序决定能否装入")
    runtime=164.
    tail=7.
    feather=.78
    chapters=((0.,"orbit","Around *the back","从双目绕到电池"),
              (7.25,"latch","Release *both sides","按下两侧卡扣"),
              (16.32,"revision","Behind *the pack","电池后面多了什么？"),
              (25.12,"keeper","Lift *the guard","先拆上方两颗螺钉"),
              (35.95,"circuit","A second *port","独立小板与上行排线"),
              (45.25,"late","An impossible *fit","先装配电板会怎样？"),
              (54.17,"early","Reverse *the order","换个顺序再试"),
              (62.45,"fit","Five *clearances","给装配误差留位置"),
              (71.75,"grip","A tighter *grip","插头能进，手指呢？"),
              (81.,"reach","Clear *the wall","把捏持点往后移"),
              (89.77,"close","Back *in place","封回电池仓"),
              (101.96,"locate","Find *the lens","回到正面的主摄"),
              (111.,"ear","Two *mounting ears","四角固定改成双耳"),
              (121.16,"trace","Follow *the flex","沿排线找到板端"),
              (129.95,"matrix","Count *the contacts","实拍里有几排触点？"),
              (140.,"press","Before *the top board","先压接，再叠板"),
              (154.35,"window","Through *the glass","最后合上保护片"))
    audio=((1.26,"air"),(6.45,"focus"),(8.87,"tap"),(10.86,"seat"),(12.58,"servo"),(15.6,"air"),
           (18.72,"row"),(20.74,"glass"),(23.18,"contact"),(26.67,"tap"),(27.51,"servo"),(30.8,"air"),
           (33.17,"seat"),(36.7,"focus"),(39.45,"row"),(41.31,"pulse"),(44.32,"air"),(47.66,"tap"),
           (50.9,"fail"),(54.12,"air"),(57.84,"servo"),(60.55,"seat"),(62.27,"ok"),(63.79,"tap"),
           (66.24,"row"),(69.71,"ok"),(72.12,"air"),(75.83,"servo"),(77.8,"fail"),(81.64,"tap"),
           (83.63,"seat"),(85.12,"ok"),(87.73,"air"),(91.44,"seat"),(94.1,"servo"),(97.36,"air"),
           (101.4,"seat"),(104.47,"rise"),(109.41,"glass"),(112.58,"row"),(116.88,"soft"),(119.1,"tap"),
           (121.74,"air"),(125.7,"row"),(129.77,"fail"),(131.66,"focus"),(133.96,"row"),(136.57,"pulse"),
           (139.34,"air"),(141.61,"servo"),(143.73,"fail"),(147.36,"air"),(149.39,"servo"),(150.77,"seat"),
           (153.32,"ok"),(156.7,"glass"),(159.84,"soft"),(162.64,"rise"))
    stops=(2.,6.5,9.1,11.7,14.,18.9,23.6,26.5,28.,31.6,34.5,37.7,41.05,44.1,48.65,51.94,55.,57.45,
           61.12,64.,68.95,73.53,77.9,80.06,83.62,85.52,88.2,91.52,94.66,99.2,103.42,108.,112.66,115.,
           118.35,122.,126.66,129.04,131.4,134.43,138.33,141.82,144.5,147.53,150.94,153.88,157.83,161.26)

    @staticmethod
    def register(g):
        source.attach(g)

    def prepare(self):
        g=self.g
        self.sources=source.references()
        self.receipt=d=g.replay12
        self.ref28=source_image(source.PHOTOS/"28-img14.jpg")
        self.ref27=source_image(source.PHOTOS/"27-img12.jpg")
        self.o=g.origin12[:3,3]
        self.target=np.array(g.trial12["contacts"])
        self.target[:,2]=72.3275
        self.card=g.card12
        self.study=g.match12["service"]
        self.sweep=np.array(g.trial12["samples"])
        self.lo=self.study["first"]
        self.hi=self.study["best"]
        self.sizes=np.array([[item["min_mm"] for item in t["checks"].values()] for t in (self.lo,self.hi)])
        self.bay=g.named("Battery_Bay_Housing")
        self.wall=g.named("BayRevision")
        self.tray=g.named(*(k for k,q in g.study12["parts"].items() if q["motion"]=="tray" and q["file"]=="Service"))
        self.traces=g.starts("Upper")
        self.guard=g.named("BayGuard")
        self.upper=g.named("BayScrew2","BayScrew4")
        self.support=g.named("BayScrew1","BayScrew3")
        self.blades=g.starts("PDB_Blade_")
        self.board=g.named("PDB_Carrier_Board","PDB_Soldermask")
        self.electrics=g.starts("PDB_")&~(self.board|self.blades|g.named("PDB_Cradle"))
        self.handle=g.starts("Lead_")
        self.baseline=g.named("BaselineGrip","BaselineCable")
        self.gauge=g.named("PlugGauge")
        self.pinch=g.starts("Hand_")
        self.bezel=g.named("OpenBezel")
        self.tool=g.starts("Press_")
        self.aperture=g.named("SeatBond","ChangeSeal","ChangeGlass","GuardFrame")
        self.pivot=g.named("CameraLug","PrimeTie1","PrimeTie2")
        self.unit=g.named(*g.sets12["Camera"])

        self.link=g.named("CameraTail","CameraContacts","CameraBTB")
        self.onboard=g.named("CameraBTB","CameraContacts")
        self.frontglass=g.starts("Head_Prime_")&~g.named("Head_Prime_Carrier")&~g.starts("Head_Prime_M14")
        self.screws=g.starts("Head_Prime_M14")
        self.legacy=(g.starts("PCB_Sensor_","Head_Flex_Image","PCB_ISP_JF_")|self.screws|g.named("Head_Prime_Carrier"))
        self.isp=g.starts("PCB_ISP_")&~self.legacy&~g.starts("PCB_ISP_Copper_","PCB_ISP_Vias")
        self.cpu=g.starts("PCB_CPU_")&~g.starts("PCB_CPU_Copper_","PCB_CPU_Vias")
        self.bridge=g.starts("Head_Flex_Bridge")
        self.battery=self.exterior&self.pack
        self.beam=g.named("Battery_QuickRelease_Latch","Battery_Grip_Texture_Left")
        self.far=g.named("Battery_QuickRelease_Latch_Right","Battery_Grip_Texture_Right")
        self.apron=self.exterior&(self.front|self.spine)
        self.window=g.starts("Head_Prime_Window","Head_Prime_Top","Head_Prime_Bright","Head_Prime_Lip",
                             "Head_Prime_FaceSeat","Head_Prime_Escutcheon","Head_Prime_Seal")
        self.covering=self.exterior&self.head&~(self.legacy|self.frontglass)
        self.satellite=self.exterior&~(self.head|self.apron|self.battery)
        self.pins=np.array([[self.card["tail"]["contact_plane_x"],v,21.5] for v in g.trial12["pads"]])
        self.conclusion=(("电池仓", "先放维护小板，再放配电板",GOLD),
                         ("主摄", "排线压接后，再叠上层板",CYAN),
                         ("上电前", "保持断电，先测针序与间隙"))
        self.camera_path()


    def camera_path(self):
        def c(x,y,z,span,az,el,cx=.672,cy=.5,lens=85):
            return Cam(tuple(self.o+[x,y,z]),span,az,el,cx,cy,lens)
        rear=c(-38.,-2.,13.,92.,180.,1.,.688,.49,114.)
        front=c(42.,0.,68.75,48.,4.,2.,.679,.497,145.)
        above=c(15.5,0.,71.5,23.,0.,88.5,.68,.49,96.)
        self.track=((0.,HOME),
                    (3.8,c(-1.,0.,2.,424.,82.,17.,.631)),
                    (7.54,c(-50.,0.,0.,242.,143.,18.,.646)),
                    (11.,c(-58.,0.,-.7,191.,148.,15.,.652)),
                    (14.2,c(-72.,0.,0.,272.,127.,11.,.663)),
                    (17.08,c(-48.,0.,7.,192.,166.,7.)),
                    (19.87,rear),(22.73,rear),
                    (26.,c(-41.,-3.,17.8,55.,180.,0.,.686,.5,135.)),
                    (30.2,c(-47.,-3.,17.8,68.,157.,14.,.674,.5,108.)),
                    (33.44,c(-46.,-3.,17.8,74.,156.,16.,.679)),
                    (36.6,c(-39.,-3.,17.8,43.,176.,3.,.676)),
                    (40.,c(-36.,0.,21.,63.,197.,8.,.668)),
                    (43.68,c(-35.,13.6,26.4,36.,184.,4.,.67)),
                    (46.82,c(-35.,0.,19.,85.,130.,19.,.692)),
                    (49.22,c(-34.47,0.,18.,42.,96.,9.,.684,.512,125.)),
                    (53.32,c(-34.47,0.,18.,42.,96.,9.,.684,.512,125.)),
                    (56.88,c(-34.,0.,16.,93.,65.,26.,.676,.49,100.)),
                    (60.66,c(-35.,2.,16.,77.,84.,24.,.682)),
                    (63.11,c(-35.,0.,17.,67.,99.,15.,.68)),
                    (67.36,c(-37.,-3.,18.,55.,132.,13.,.684)),
                    (71.12,c(-41.,-3.,18.,75.,165.,16.,.682)),
                    (74.8,c(-82.,-4.,15.,224.,236.,42.,.678,.507,91.)),
                    (77.93,c(-72.,-5.,17.,166.,261.,58.,.683,.48,93.)),
                    (80.3,c(-66.,-8.,17.,141.,261.,65.,.684,.493,112.)),
                    (84.9,c(-71.,-5.,17.,164.,267.,62.,.677,.48,100.)),
                    (88.93,c(-90.,-4.,15.,235.,232.,33.,.674)),
                    (91.82,c(-46.,-3.,18.,115.,181.,7.,.682)),
                    (95.82,c(-42.,-3.,16.,134.,162.,11.)),
                    (99.31,c(-65.,0.,1.,285.,130.,15.,.67)),
                    (102.43,c(-54.,0.,0.,253.,143.,11.,.661)),
                    (106.39,c(-4.,0.,11.,431.,71.,16.,.649)),
                    (110.56,c(29.,0.,68.,237.,11.,7.,.67)),
                    (113.71,c(47.,0.,68.,83.,10.,5.,.68, .5,112.)),
                    (115.66,front),(118.45,front),
                    (122.27,c(41.,0.,68.75,54.,-51.,10.,.678)),
                    (125.68,c(23.,0.,73.,99.,-92.,16.,.679,.502,106.)),
                    (129.44,c(17.,0.,72.,52.,-55.,54.,.677)),
                    (132.55,above),(136.08,above),
                    (138.57,c(15.5,0.,71.5,15.,-3.,76.,.68,.505,115.)),
                    (142.73,c(16.,0.,81.,73.,-61.,12.,.682,.54,130.)),
                    (145.84,c(16.,0.,81.,60.,-74.,10.,.68,.524,130.)),
                    (148.46,c(16.,0.,78.,62.,-71.,16.,.68,.527,117.)),
                    (151.19,c(15.55,0.,73.,24.,-43.,8.,.68,.525,121.)),
                    (154.35,c(26.,0.,71.,111.,-64.,16.,.677)),
                    (157.53,c(55.,0.,68.75,58.,-27.,16.,.677)),
                    (159.82,c(39.,0.,63.,136.,5.,6.,.677)),
                    (164.,HOME))

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,az=42.-2.*ramp(t,0.,4.6),span=494.,cx=.623,el=14.),k)
        s.body(1.-.46*k,.37*k)
        s.focus(self.head&self.exterior,.63*k)
        s.focus(self.battery,.83*k,accent=.82,rgb=WARM)
        s.focus(self.frontglass,k,accent=.53,rgb=ICE)
        s.focus(self.tray|self.guard|self.upper,k,accent=.61,rgb=ICE)
        s.focus(self.onboard,k,accent=.52,rgb=ICE)
        s.mark(self.window,.82*k,ICE)
        s.mark(self.covering,.16*k,ICE)
        s.focus(self.beam,k,accent=.52,rgb=WARM)
        s.focus(self.apron&self.front,.06*k)
        s.veil=.62*k

    def hero_graph(self,p,a):
        p.save(a,label="stack")
        caption(p,388,"五处间隙  /  mm",SOFT,sz=28)
        for x,txt,col in ((433,"初版",GOLD),(574,"改后",CYAN)):
            p.dot(x,402,6.5,col)
            p.text(txt,x+19,388,25,col)
        for x,label in [(286,"−0.08"),(424,"0"),(596,"+0.10")]:
            p.line(x,474,x,727,STROKE,.55,1.4)
            p.text(label,x,739,23,SOFT,"mono",align=.5)
        for j,(old,end) in enumerate(zip(*self.sizes,strict=True)):
            y=499+j*50
            p.text(("电池","插座","背夹","壳脚","盲孔底")[j],80,y-11,25,PAPER)
            x1=424+old*1720
            x2=424+end*1720
            p.line(238,y,638,y,STROKE,.14,1.)
            p.line(x1,y,x2,y,SOFT,.72,2.9)
            p.dot(x1,y,6.8,GOLD)
            p.dot(x2,y,7,CYAN)
        caption(p,813,"最小余量  ·  公差试算",SOFT,sz=28)
        caption(p,879,f"{self.lo['worst_mm']:.2f} → +{self.hi['worst_mm']:.2f} mm",GOLD,sz=61)
        p.restore()


    def animate(self,s,t):
        g=self.g
        f=gate(t,4.,106.8,6.65)
        h=gate(t,106.8,164.,5.1)
        s.limit=.485
        s.veil=solve(t,(0.,0.),(6.6,.84),(13.,.99),(96.,.99),(103.,.6),(106.,.32),(111.,.9),(157.,.94),(164.,0.))
        s.ground=1.-gate(t,4.4,106.3,8.)-gate(t,107.,164.,5.)
        s.show(self.satellite,1.-f-h,2,(f+h)*.41)
        s.show(self.apron,(1.-h)*(1.-gate(t,13.,100.6,5.2)),1,.31*f)
        s.show(self.covering,(1.-f)*(1.-gate(t,109.,163.7,5.36)),2,.5*h)
        s.show(self.frontglass|self.screws|g.named("Head_Prime_Carrier"),1.-f,2)
        s.show(self.battery,(1.-h)*(1.-gate(t,14.,98.14,3.25)),0)
        s.metrics.update(segment=round(t,5),pack=travel(t),pressed=release(t))
        if t<106.8:
            self.bay_motion(s,t)
        else:
            self.head_motion(s,t)

    def bay_motion(self,s,t):
        g=self.g
        R=lambda x,y:ramp(t,x,y)
        A=lambda x,y,w:gate(t,x,y,w)
        push=release(t)
        draw=travel(t)
        k=A(7.6,13.47,1.04)+A(98.,102.9,1.2)
        s.mark(self.battery,.32*A(4.,16.2,4.1))
        s.mark(self.beam|self.far,.76*k,ICE)
        s.shift(self.battery,[-draw,0.,0.])
        s.shift(self.beam,[0.,-push,0.]).shift(self.far,[0.,push,0.])
        if t<7.25:
            s.mark(g.named("USB_Port_Cover"),.71*A(3.,7.1,1.2),ICE)
        for i,m in enumerate((self.beam,self.far)):
            tag=("Battery_Grip_Texture_Left","Battery_Grip_Texture_Right")[i]
            s.overlay(point,s.cam,s.fix(tag),A(7.3,12.3,1.)*(1. if not i else .51),CYAN,20.)
        anchor=A(12.5,100.,4.12)
        change=reveal(t)
        worn=anchor*(1.-change)
        s.show(self.bay,worn,2 if t<19. else 1,.12)
        s.show(self.blades,anchor*(1.-A(41.,91.,5.2)),0)
        s.show(self.wall,anchor*change*rail(t,(0.,1.),(24.,1.),(29.,.25),(38.,.13),(43.,0.),(54.,0.),
                                           (56.,.4),(61.,.67),(68.,.39),(73.,.79),(77.,.45),(80.,.29),(85.,.32),
                                           (89.5,.85),(96.,1.)),2,.21)
        s.mark(self.wall,.21*A(20.2,26.2,2.),WARM)
        phase=anchor*change
        door=rail(t,(0.,0.),(31.36,0.),(34.9,44.),(89.75,44.),(93.,0.))
        open_stage=A(32.87,91.86,1.99)
        s.show(self.guard,phase*(1.-open_stage),0)
        s.mark(self.guard,.56*A(21.,27.,1.35),WARM)
        s.shift(self.guard,[-door,0.,0.])
        s.show(self.support,phase*(1.-A(45.,64.,2.26)),2)
        for n,j in enumerate(("BayScrew2","BayScrew4")):
            sel=g.named(j)
            clock=t-.51*n
            lift=rail(clock,(0.,0.),(26.58,0.),(28.75,6.4),(30.69,37.),(92.54,37.),(94.35,6.4),(96.15,0.))
            exposure=1.-gate(clock,29.,94.19,1.42)
            s.show(sel,phase*exposure,0)
            s.mark(sel,.79*A(25.3,31.2,1.13),ICE)
            s.warp(sel,axis_angle([1.,0.,0.],-min(6.4,lift)*math.tau/.4,s.fix(j))).shift(sel,[-lift,0.,0.])
            s.overlay(point,s.cam,s.fix(j),A(25.04,29.,1.02),CYAN,26.)
        s.show(self.tray,phase,0)
        focus=A(38.,46.,2.85)
        s.mark(g.named("ServiceBoard"),.16*A(36.,48.,2.8),JADE)
        s.mark(g.named("ServiceShell"),.4*A(32.5,40.4,2.),ICE)
        s.mark(g.named("UpperTracks","UpperFeet"),.64*focus,WARM)
        s.show(g.named("UpperTail"),phase*(1.-.79*focus),1)
        s.show(g.named("ServiceBody","ServiceTongue"),phase*(1.-A(70.85,91.4,1.9)),0)
        s.show(g.named("SeatSample"),A(70.85,91.4,1.9),1)
        trace_at=self.card["tail"]["centreline_yz"]
        route=np.array([[-35.3,y,z] for y,z in trace_at])+self.o
        s.overlay(band,s.cam,self.pins+self.o,R(38.65,41.36),A(38.1,43.98,1.19),GOLD)
        s.overlay(band,s.cam,route,R(40.85,44.14),A(40.48,45.76,1.2),CYAN)
        s.overlay(leader,s.cam,s.fix("BayGuard"),A(21.6,25.18,.9),756,GOLD)
        s.overlay(leader,s.cam,s.fix("ServiceShell"),A(34.,39.44,1.3),571,CYAN)
        s.show(self.bezel,A(71.7,91.2,1.45),1)
        s.shift(self.bezel,[-24.*(1.-A(71.13,91.94,2.7)),0.,0.])
        extra=A(43.55,69.86,4.)
        carrier=extra*(1.-A(53.27,62.45,1.75))
        s.show(self.board,carrier*(1.-.66*A(49.32,54.68,1.2)),1)
        s.show(self.electrics,carrier*.77*(1.-A(47.6,63.09,2.1)),2)
        s.mark(self.board,.22*extra,ICE)
        bias=slide(t)
        s.shift(self.tray,[bias,0.,0.])
        clash=A(50.23,54.18,.79)
        red=g.named("CrossBoard")
        s.show(red,clash,2)
        s.mark(red,.86,HOT)
        s.props[red,0]=.96
        s.overlay(leader,s.cam,s.fix("CrossBoard"),clash,811,RED)
        s.show(g.named("ServiceBoard"),phase*(1.-.64*clash),0)
        s.mark(g.named("ServiceBoard"),.42*A(45.9,63.,2.4),WARM)
        s.overlay(leader,s.cam,s.fix("ServiceBoard"),A(55.3,61.76,1.25),574,GOLD)
        h=A(73.7,89.8,1.56)
        wide=1.-R(81.21,83.89)
        jog=depth(t)
        s.show(self.gauge,h,0).shift(self.gauge,[-jog,0.,0.])
        s.show(self.baseline,h*wide,0).shift(self.baseline,[-jog,0.,0.])
        s.show(self.handle,h*(1.-wide),0).shift(self.handle,[-jog,0.,0.])
        for index,part in enumerate(("Hand_thumb","Hand_index","Hand_palm")):
            sign=(1.,-1.,0.)[index]
            mask=g.named(part)
            s.show(mask,.93*h,1)
            s.shift(mask,[wide*10.-jog,wide*sign*2.175,0.])
        s.show(g.named("CrossHand"),A(77.8,81.35,.75),0)
        s.mark(g.named("CrossHand"),.88,HOT)
        s.props[g.named("CrossHand"),0]=.99
        s.mark(g.named("Hand_index"),.18*A(77.6,81.35,.77),HOT)
        s.show(g.named("Hand_index"),.93*h*(1.-.62*A(77.66,81.35,.77)),1)
        s.mark(g.named("Lead_neck"),.73*A(81.45,87.52,1.55),ICE)
        s.overlay(leader,s.cam,s.fix("CrossHand"),A(77.66,81.26,.87),805,RED)
        s.overlay(leader,s.cam,self.o+[-67.-jog,-7.,17.8],A(83.02,87.1,1.),718,CYAN)
        s.metrics.update(housing=change,keeper=door,card=bias,old_bay=float(s.opacity[self.bay][0]),
                         local_check=round(clash,5),hand_width=mix(*self.receipt["grip"][::-1],wide),
                         gauge=jog,old_hand=wide,grip_alpha=[float(s.opacity[v][0]) for v in (self.baseline,self.handle)],
                         bezel_alpha=float(s.opacity[self.bezel][0]))

    def head_motion(self,s,t):
        g=self.g
        R=lambda x,y:ramp(t,x,y)
        A=lambda x,y,w:gate(t,x,y,w)
        rev=match(t)
        expose=A(110.56,162.84,4.33)
        screen=A(109.7,162.4,4.5)
        s.show(self.legacy&self.exterior,(1.-rev)*(1.-screen),0)
        s.show(self.frontglass,(1.-.86*expose)*(1.-A(122.,156.,4.)),1)
        s.show(self.window,(1.-screen),1)
        s.mark(self.window,.31*A(107.2,113.21,2.4),ICE)
        s.show(self.screws|g.named("Head_Prime_Carrier"),1.-rev,2 if t>=114.9 else 0)
        s.mark(self.screws,.68*A(111.,117.7,1.36),WARM)
        for i in range(4):
            s.overlay(point,s.cam,s.fix("Head_Prime_M14_"+str(i+1)),A(112.,116.7,1.48),GOLD,14.)
        cropped=A(124.2,155.27,3.72)
        s.show(self.unit&~(self.link|self.aperture),rev*(1.-cropped),0)
        s.show(g.named("CameraSeatFilm"),rev*(1.-cropped)*(1.-A(111.,125.,2.)),1)
        s.show(g.named("CameraRegister"),rev*(1.-cropped)*(1.-A(114.6,124.,2.5)),1)
        s.mark(self.pivot,.43*A(116.,123.,2.),ICE)
        s.mark(g.named("Head_Prime_Carrier"),.18*A(110.61,117.,2.2),WARM)
        for v in self.g.links12["hardware"]:
            s.overlay(point,s.cam,self.o+[44.05,*v["locator"]],A(117.4,121.89,.91),GOLD,13.)
        for j in (1,2):
            s.overlay(point,s.cam,s.fix("PrimeTie"+str(j)),A(116.85,122.,1.),CYAN,18.)
        back=A(122.99,136.16,2.35)
        stack=A(121.42,157.63,3.34)
        approach=A(125.,141.,4.4)
        contacts=A(128.,141.46,3.8)
        cards=(self.legacy&~(self.screws|g.named("Head_Prime_Carrier")))
        sensor=g.starts("PCB_Sensor_")&~g.starts("PCB_Sensor_Copper_","PCB_Sensor_Vias")
        s.show(cards&~g.starts("PCB_Sensor_"),back,0)
        s.show(sensor,back*(1.-approach),1)
        s.show(self.isp,stack*(1.-.75*contacts)*(1.-A(132.69,141.91,1.66)),2,.11)
        s.show(self.cpu|self.bridge,stack*(1.-A(124.92,142.74,2.76))*(1.-A(145.,155.7,2.46)),1)
        s.show(g.starts("Head_Flex_Image"),back*(1.-contacts),0)
        s.show(g.named("PCB_ISP_JF_Case","PCB_ISP_JF_Latch"),back*(1.-.57*contacts),1)
        s.mark(g.named("PCB_ISP_JF_Fingers"),.63*contacts,WARM)
        s.show(self.onboard,rev*(1.-back),2)
        s.show(g.named("CameraBTB"),rev*(1.-back)*(1.-.44*contacts),1)
        s.show(g.named("CameraTail"),rev*(1.-back)*(1.-contacts),1)
        s.mark(g.named("CameraContacts"),.46*contacts,WARM)
        for i,contact in enumerate(self.target):
            s.overlay(point,s.cam,self.o+contact,A(134.43,139.9,.91)*R(134.5+.095*(i%20),134.83+.095*(i%20)),CYAN if i<20 else GOLD,6.2)

        evt=A(141.,154.21,1.61)
        height=mount(t)
        s.show(self.tool,evt,0)
        s.shift(self.tool,[0.,0.,height])
        s.mark(self.tool,.49*evt,ICE)
        s.mark(g.named("PCB_CPU_Core"),.81*A(142.91,146.39,1.1),HOT)
        s.overlay(leader,s.cam,self.o+[15.48,0.,86.14],A(143.08,146.56,.89),702,RED)
        s.overlay(leader,s.cam,self.o+[15.48,0.,73.12+height],A(149.7,152.86,.83),737,CYAN)
        fitted=R(155.,159.31)
        s.show(self.aperture,rev*R(153.7,155.3),0)
        s.show(g.named("ChangeGlass"),.31*rev*R(153.7,155.3),1)
        for i,key in enumerate(("GuardFrame","ChangeSeal","ChangeGlass")):
            s.shift(g.named(key),[(1.-fitted)*(i+1)*4.,0.,0.])
        s.mark(self.aperture,.28*A(154.3,159.73,1.67),ICE)
        s.metrics.update(camera_new=rev,jf_original=back,board_access=height,window_seat=fitted)


    def end(self,s,t):
        s.key="closing"
        self.animate(s,self.runtime)
        s.cam.az+=7.*ramp(t,0.,self.tail)
        s.overlay(self.end_titles,t)

    def draw_orbit(self,p,t):
        k=ramp(t,2.9,4.49)
        panel(p,545,"先找参照","前置双目",PAPER,out(k),51)
        panel(p,545,"机背上方","外露充电口",CYAN,incoming(k),51)
        p.note("取下电池，才能看到另一个插口。",growth(t,3.13))

    def draw_latch(self,p,t):
        q=self.receipt
        k=release(t)
        row(p,481,"单侧按入",f"{k:.2f} mm",CYAN)
        progress(p,80,576,505,k/1.72,"松开","按到底",CYAN,26)
        off=ramp(t,10.08,10.88)
        p.verdict(80,736,False,"半按时，锁钩仍会挂住",gate(t,8.51,10.37,.45),sz=31)
        p.verdict(80,736,True,"两侧解锁，水平向后退",off,sz=31)
        row(p,840,"电池退出",f"{travel(t):.1f} mm",GOLD,growth(t,10.45))
        p.note(f"直退 {q['release_after']:.0f} mm 后再松开两侧按键。",growth(t,9.65))

    def draw_revision(self,p,t):
        a=reveal(t)
        caption(p,430,"同一机位   /   电池仓内壁",SOFT,sz=27)
        row(p,551,"第一版","九触点电源座",PAPER)
        row(p,645,"候选版","新增独立小板",CYAN,a)
        caption(p,735,"挡片盖住第二个插口",GOLD,a,34,w=518)
        p.note("拆机记录提到第二个 USB-C 口。尺寸按候选件重建。")

    def draw_keeper(self,p,t):
        a=ramp(t,30.6,31.56)
        panel(p,431,"电池仓内壁","四处固定",PAPER,out(a))
        panel(p,431,"上方螺钉退出","取下挡片",GOLD,incoming(a))
        row(p,680,"下方两颗","留在原位",SOFT)
        row(p,760,"上方两颗","M2 × 6 mm",CYAN,out(a))
        row(p,760,"挡片退出",f"{rail(t,(31.36,0.),(34.9,44.)):.1f} mm",CYAN,incoming(a))
        p.note("候选紧固件沿孔轴退出，保留下方两点支承。")

    def draw_circuit(self,p,t):
        r=self.card
        u=ramp(t,38.55,40.27)
        l,w=r["board"]["size_mm"]
        caption(p,425,"立式 USB-C 插座",PAPER,1.,39)
        row(p,554,"机械占位",r["socket"]["model"],CYAN,out(u),right=575,w=154)
        row(p,554,"小板外形",f"{l:g} × {w:g} mm",SOFT,incoming(u),right=580,w=161)
        panel(p,665,"上行排线",f"{self.receipt['flex_count']} 路",GOLD,u)
        p.note("走向按拆机记录重建。上端去向与每一路的功能待测。")

    def draw_late(self,p,t):
        d=self.receipt
        row(p,419,"装好后的板间距",f"{d['board_mm']:.3f} mm",CYAN,w=282)
        row(p,512,"距落座还差",f"{slide(t):.2f} mm",GOLD,growth(t,48.76))
        p.code(80,599,"FreeCAD   /   Part",["part = shifted(board, 1.0)","hit = part.common(carrier)","hit.Volume"],
               rail(t,(47.,0.),(49.,1.),(51.,2.)),growth(t,46.06),w=539,sz=24)
        a=growth(t,50.59)
        v=d["interference"]["CrossBoard"]["solid_mm3"]
        caption(p,809,f"相交 {v:.2f} mm³",RED,a,43,w=515)
        p.note("配电板已经固定，小板从内侧装入时会被挡住。")

    def draw_early(self,p,t):
        q=self.g.access12["paths"]["checks"]["cassette_early"]
        k=ramp(t,60.66,61.44)
        caption(p,425,"先让出小板的装入路径",PAPER,sz=37)
        row(p,564,"小板离座",f"{slide(t):.2f} mm",GOLD,right=575)
        row(p,659,"沿轴抽查",f"{q['samples']} 个位置",SOFT,growth(t,56.29))
        p.verdict(80,787,True,"贴合仓壁后再装配电板",k,sz=31)
        p.note("单独检查小板与仓壁。贴合面允许接触。")

    def draw_fit(self,p,t):
        old,new=self.sizes
        a=ramp(t,65.76,68.08)
        fillgraph(p,old,new,a)
        lo,hi=self.lo["worst_mm"],self.hi["worst_mm"]
        caption(p,839,f"{lo:+.2f} → {hi:+.2f} mm",GOLD,growth(t,67.07),48)
        p.note(f"调整小板、挡片与盲孔位置。{self.receipt['tested']:,} 组试算中，{self.receipt['feasible']} 组满足假设公差。")

    def draw_grip(self,p,t):
        k=self.receipt
        old,new=k["grip"]
        caption(p,407,"成年男性手部包络   /   P95",SOFT,sz=29)
        row(p,514,"握柄宽度",f"{old:.2f} mm",GOLD,growth(t,73.11))
        row(p,608,"指尖距插口","12 mm",GOLD,growth(t,74.31))
        a=growth(t,77.53,.74)
        v=k["interference"]["CrossHand"]["solid_mm3"]
        caption(p,782,f"食指相交 {v:.2f} mm³",RED,a,40,w=518)
        p.note("换上开口压板，用断电量规试插。直指模型未计软组织压缩。")

    def draw_reach(self,p,t):
        k=self.receipt
        row(p,395,"握柄宽度",f"{k['grip'][0]:g} → {k['grip'][1]:g} mm",CYAN)
        row(p,469,"指尖距插口",f"12 → {k['insertion']:g} mm",GOLD)
        a=growth(t,82.3)
        p.save(a,label="positions")
        caption(p,551,"距终点 / mm     食指离壁 / mm",SOFT,sz=24)
        g=unit_chart(p,616,181,(0.,12.),(0.,5.),[0,4,8,12],[0,2.5,5],x=128,width=442)
        x,y=self.sweep[:12].T
        g.trace(x,y,CYAN,ramp(t,82.37,84.9),area=True)
        s=float(min(12.,depth(t)))
        p.dot(g.x(s),g.y(np.interp(s,x,y)),7.,GOLD,growth(t,84.14))
        caption(p,881,f"终点净距  {k['index_end']:.2f} mm",CYAN,growth(t,83.32),37)
        p.restore()
        p.note(f"抽查 {len(self.sweep)} 个位置。整段 52 mm 路径的凸包余量为 {k['finger_mm']:.3f} mm。")

    def draw_close(self,p,t):
        a=ramp(t,95.85,97.24)
        caption(p,443,"退出量规，换回挡片",PAPER,out(a),38)
        caption(p,443,"沿导轨送回电池",PAPER,incoming(a),38)
        row(p,583,"开口压板","退出仓口",SOFT,out(ramp(t,90.25,91.36)))
        row(p,583,"开口压板","已移出",CYAN,growth(t,91.32)*out(a))
        row(p,667,"上方螺钉","沿原孔轴复位",GOLD,growth(t,92.21)*(1.-a))
        row(p,583,"离完全落座",f"{travel(t):.1f} mm",GOLD,incoming(a))
        p.note("断电检查到此为止。仍需核实插口与排线针序。")

    def draw_locate(self,p,t):
        k=ramp(t,106.38,108.75)
        caption(p,547,"机背  /  电池仓",SOFT,out(k),34)
        panel(p,478,"头部  /  两盏眼灯之间","主摄模组",CYAN,incoming(k),54)
        p.note("沿光轴看镜头座，再沿排线找影像板。",k)

    def draw_ear(self,p,t):
        a=match(t)
        p.save(growth(t,111.18),label="photo27")
        caption(p,381,"背面实拍   /   斜槽在左上",SOFT,sz=27)
        for j,ear in enumerate(self.g.links12["hardware"]):
            left=(72,1000)[j]
            scale,corner=crop(p,self.ref27,(left,262,191,725),(84+274*j,442,143,300))
            for n,label in enumerate(("photo_main","photo_locator")):
                xy=np.array(ear[label])-[left,262]
                px,py=corner+scale*xy
                u=growth(t,112.32+.63*(j*2+n))
                c=(CYAN,GOLD)[n]
                p.rings(px,py,u,c,19.)
                p.line(px+21,py,px+78,py,c,u,1.8)
                title="固定孔" if n==0 else ("斜槽","圆孔")[j]
                p.text(title,px+91,py-12,25,c,a=u,width=101)
        caption(p,802,"原模型   四角固定",GOLD,out(a),35)
        caption(p,802,"候选件   双耳交错",CYAN,incoming(a),35)
        row(p,886,"同图孔心最大偏差",f"{self.receipt['measurements']:.2f} px",PAPER,a,w=272)
        p.restore()
        p.note("右侧为正面模型，斜槽在左下。缺少标尺，孔距待测。")

    def draw_trace(self,p,t):
        u=ramp(t,125.36,126.84)
        caption(p,433,"回看第一版主摄排线",PAPER,sz=37)
        row(p,558,"影像板接口","单排 JF",CYAN,growth(t,123.7))
        panel(p,690,"旧模型焊端",f"{self.receipt['old_jf']} 位  ·  0.4 mm",GOLD,u,51)
        p.note("旧试板保留作对照。实拍中的排线端与它不同。",u)

    def draw_matrix(self,p,t):
        rows=self.g.scans12
        a=ramp(t,133.81,135.71)
        caption(p,387,"拆机图 28   /   PF00024-02",SOFT,sz=26)
        scale,corner=crop(p,self.ref28,(335,1032,390,174),(80,448,563,255))
        for i,q in enumerate(rows[1:]):
            xy=np.column_stack([q["x"],np.full(len(q["x"]),(q["lo"]+q["hi"])*.5)])
            for j,v in enumerate(corner+scale*(xy-[335,1032])):
                w=ramp(t,130.75+.115*j+.9*i,131.12+.115*j+.9*i)
                p.dot(*v,6.,INK,w*.67)
                p.dot(*v,4.35,(GOLD,CYAN)[i],w)
        row(p,756,"可见触点",f"{self.receipt['matrix'][0]} 排 × {len(rows[1]['x'])} 位",GOLD,growth(t,132.7),sz=40)
        p.verdict(80,858,False,"旧版单排接口不匹配",a,sz=33)
        p.note("三条取样带均测到 20 个亮峰。间距和针序仍待实测。")

    def draw_press(self,p,t):
        a=ramp(t,146.,147.65)
        caption(p,430,"压头从上方落下",PAPER,sz=38)
        row(p,534,"先叠主控板","压头被挡",RED,growth(t,143.28)*out(a))
        row(p,534,"上层留空","排线先压接",CYAN,incoming(a))
        caption(p,681,"与主控板冲突",RED,gate(t,143.25,146.71,.69),37,w=507)
        caption(p,716,f"工具余量  {self.receipt['pressed']:.3f} mm",CYAN,growth(t,149.5),38,w=514)
        p.note("按候选接口检查压头通道。压接力与实际焊盘待核。")

    def draw_window(self,p,t):
        r=self.receipt
        caption(p,406,"未镀膜平片  ·  单次直透估算",SOFT,sz=27)
        p.bars([("轴上",100*r["ray_fraction"]["axial"],PAPER),("对角边缘",100*r["ray_fraction"]["diagonal"],GOLD)],
               y=511,k=ramp(t,155.,157.4),limit=100,fmt=".1f",unit="%",h=92)
        row(p,774,"四角几何通光",f"{r['ray_count']} 条光线",CYAN,growth(t,157.07),w=241)
        p.note("光线能通过开孔，斜射时玻璃表面的反射仍会让边角变暗。")
