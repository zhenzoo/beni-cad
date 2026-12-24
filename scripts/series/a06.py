from __future__ import annotations
from chapters import *
import frame_geometry as F


def footprint(p,cam,pts,alpha,col=RED):
    xy=cam.project(pts)
    hull=cv2.convexHull(np.float32(xy)).reshape(-1,2)
    p.path(hull,col,.15*alpha,0.,True)
    p.path(hull,INK,.6*alpha,6.,True)
    p.path(hull,col,alpha,2.9,True)
    p.rings(*xy.mean(0),alpha,col,21.)


def line_pair(p,cam,start,end,k,c):
    if k<.001:
        return
    a,b=cam.project([start,end])
    p.rings(*a,k,c,10.)
    arrow(p,a,b,c,k,3.,14.)


def probe_graph(p,vals,y,active=None):
    vals=np.array(vals)[-5:]
    q=unit_chart(p,y,182,(0,10),(0,105),[0,2.5,5,7.5,10],[0,25,50,75,100])
    xx=10.-vals[:,0]
    q.trace(xx,vals[:,1],RED,area=True,mark=True)
    q.trace(xx,vals[:,2],MINT,mark=False)
    for i,X in enumerate(xx):
        p.dot(q.x(X),q.y(vals[i,1]),5.,RED)
        p.dot(q.x(X),q.y(vals[i,2]),4.,MINT)
    if active is not None:
        u=clip((10.-active)*.1)
        p.rings(q.x(u*10.),q.y(np.interp(u*10.,xx,vals[:,1])),1.,GOLD,12.)


class Film(Sequence):
    key="A06"
    name="body-fit"
    opener=("Body *fit","机身配准与干涉检查")
    closing=("Everything *fits","合壳之前，还要看哪里？")
    runtime=221.
    chapters=((0.,"datum","Read the *side","先找一把尺"),
              (11.,"photo","Three *guides","从像素换算到毫米"),
              (24.,"slide","Two *directions","电池仓该往哪移？"),
              (37.,"rear","Inside *the bay","看背板上的九个触点"),
              (50.,"first","Old *location","板放回旧位置，会怎样？"),
              (62.,"hip","Move *the board?","只往前推板，行吗？"),
              (74.,"fit","Move *together","让仓座和板各归其位"),
              (89.,"lift","Lift *the cap","外壳装好，还插得进吗？"),
              (102.,"block","Last *millimetres","卡在最后几毫米"),
              (114.,"cut","Trim *the lip","沿插头外形让位"),
              (127.,"return","Close *the lid","原路退回，再合盖"),
              (139.,"loom","Under *the plate","跟一束线穿过机身"),
              (151.,"channel","Cut a *channel","四根线挤在槽口"),
              (163.,"capacitor","One *last hit","移开线，又碰了电容"),
              (175.,"gaps","Between *wires","再查每一对线"),
              (190.,"base","Closing *the case","装回下盖，逐孔检查"),
              (205.,"close","All *together","合壳后重新看整机"))
    stops=(1.,6.,10.,13.,18.,22.6,25.,29.9,32.8,35.1,38.,41.,46.3,49.,53.,56.1,60.,63.6,67.,70.8,
           75.,79.,82.6,86.,90.,94.,97.,100.,104.,108.,111.6,114.9,117.5,122.9,125.,130.,135.8,139.9,
           144.5,148.4,152.,154.7,157.3,160.8,164.1,166.8,169.,172.7,176.2,179.1,182.4,184.3,187.,
           190.5,195.,198.,201.3,203.9,207.6,211.,216.,219.)
    audio=((.6,"focus"),(4.2,"air"),(7.4,"tap"),(11.1,"glass"),(13.1,"row"),(15.5,"tap"),(18.4,"row"),
           (22.,"ok"),(25.,"air"),(28.1,"fail"),(30.,"servo"),(34.4,"seat"),(37.1,"glass"),
           (39.2,"air"),(42.6,"tap"),(45.4,"pulse"),(48.3,"row"),(50.6,"servo"),(53.8,"fail"),
           (56.8,"contact"),(61.,"air"),(64.,"servo"),(67.1,"fail"),(71.,"tap"),(74.4,"air"),
           (76.6,"servo"),(80.5,"seat"),(82.2,"pulse"),(86.1,"ok"),(89.3,"glass"),(93.2,"servo"),
           (96.2,"row"),(99.1,"tap"),(102.4,"servo"),(106.2,"contact"),(109.5,"fail"),(113.1,"air"),
           (116.4,"servo"),(119.2,"seat"),(122.7,"servo"),(125.1,"ok"),(127.4,"air"),(130.5,"servo"),
           (133.2,"tap"),(135.1,"seat"),(138.6,"pulse"),(142.1,"air"),(144.6,"row"),(147.2,"fail"),
           (150.7,"glass"),(154.2,"contact"),(157.6,"servo"),(160.8,"ok"),(164.1,"air"),(167.1,"fail"),
           (170.1,"servo"),(172.9,"seat"),(175.4,"glass"),(178.1,"row"),(180.4,"row"),(183.1,"pulse"),
           (186.2,"ok"),(189.9,"air"),(192.5,"servo"),(196.6,"tap"),(199.3,"fail"),(202.3,"ok"),
           (205.3,"air"),(208.5,"row"),(212.3,"row"),(215.5,"seat"),(218.,"focus"))
    veils=((0.,0.),(7.,.7),(11.,.97),(210.,.87),(221.,0.))
    track=((0.,HOME),
           (5.,Cam((22.,0.,125.),396.,61.,11.,.666)),
           (10.2,Cam((10.,0.,109.),489.,90.,0.,.662,.499,92.)),
           (19.4,Cam((10.,0.,109.),456.,90.,0.,.668,.506,111.)),
           (23.9,Cam((2.,0.,105.),326.,90.,0.,.678,.52,111.)),
           (29.6,Cam((-38.,0.,105.),204.,90.,0.,.661,.5,122.)),
           (34.1,Cam((-39.,0.,105.),210.,90.,0.,.66,.5,122.)),
           (38.,Cam((-39.,0.,115.),264.,123.,13.,.66)),
           (41.4,Cam((-69.,0.,113.),314.,153.,12.,.663)),
           (45.8,Cam((-21.,0.,108.),159.,180.,0.,.677,.501,94.)),
           (49.4,Cam((-21.,0.,108.),151.,180.,0.,.676,.501,94.)),
           (53.9,Cam((-21.,0.,108.),170.,139.,10.,.665)),
           (58.,Cam((-19.,0.,108.),163.,129.,10.,.664)),
           (62.,Cam((-13.,0.,109.),196.,106.,19.,.669)),
           (66.7,Cam((-12.,3.,108.),172.,127.,21.,.674)),
           (71.3,Cam((-10.,25.,110.),85.,142.,17.,.678)),
           (74.6,Cam((-12.,0.,109.),197.,119.,19.,.674)),
           (79.8,Cam((-21.,1.,109.),190.,98.,13.,.674)),
           (82.7,Cam((-23.,1.,129.),95.,90.,4.,.676)),
           (86.4,Cam((-22.,0.,136.3),67.,148.,17.,.684)),
           (90.8,Cam((-26.,0.,115.),260.,169.,23.,.671)),
           (95.6,Cam((-45.,0.,141.),148.,159.,19.,.674)),
           (100.7,Cam((-80.,0.,149.),201.,118.,13.,.671)),
           (104.9,Cam((-46.,0.,147.),77.,109.,12.,.672)),
           (109.5,Cam((-39.6,0.,146.6),46.,133.,14.,.671)),
           (112.8,Cam((-37.,0.,145.8),40.,153.,14.,.679)),
           (116.,Cam((-44.,0.,146.),72.,155.,22.,.679)),
           (119.5,Cam((-39.,0.,146.3),59.,164.,15.,.678)),
           (124.,Cam((-41.,0.,146.),57.,122.,8.,.682)),
           (127.4,Cam((-44.,0.,146.),86.,106.,7.,.684)),
           (131.2,Cam((-53.,0.,142.),162.,135.,21.,.662)),
           (135.7,Cam((-40.,0.,126.),218.,156.,28.,.661)),
           (140.4,Cam((-12.,0.,110.),222.,182.,8.,.676)),
           (144.1,Cam((-16.,0.,111.),168.,188.,-7.,.678)),
           (148.2,Cam((-16.,-8.,107.),33.,192.,-17.,.679)),
           (151.3,Cam((-16.,11.,110.),142.,161.,5.,.67)),
           (155.1,Cam((-18.,34.,113.5),28.,133.,15.,.679)),
           (160.2,Cam((-18.,34.,113.5),26.,106.,17.,.681)),
           (163.8,Cam((-14.,9.,110.),166.,113.,16.,.668)),
           (167.7,Cam((-15.6,-15.,108.),28.,170.,-12.,.681)),
           (171.6,Cam((-15.6,-15.,108.),25.,153.,-27.,.682)),
           (175.6,Cam((-16.,-10.,108.),126.,179.,-16.,.681)),
           (180.,Cam((-16.,-10.,107.),79.,197.,-39.,.68)),
           (184.,Cam((-16.,-6.,106.),71.,141.,-58.,.688)),
           (188.,Cam((-4.,0.,109.),178.,107.,-53.,.677)),
           (192.4,Cam((6.,0.,95.),246.,70.,-72.,.677)),
           (196.,Cam((12.,0.,91.),276.,20.,-86.,.674)),
           (199.2,Cam((63.,11.,77.),105.,23.,-62.,.676)),
           (203.,Cam((68.,15.,76.),67.,36.,-51.,.681)),
           (207.6,Cam((11.,0.,98.),254.,64.,-33.,.669)),
           (212.5,Cam((9.,0.,117.),339.,93.,13.,.673)),
           (216.7,Cam((9.,0.,129.),398.,58.,19.,.664)),(221.,HOME))

    @staticmethod
    def register(g):
        F.calculate(g)

    def prepare(self):
        g=self.g
        self.sources=F.sources()
        self.receipt=r=F.proof(g)
        self.info=g.info
        self.rd=g.cad
        self.photo=self.info["photo"]
        self.delta=np.array(r["delta"])
        self.origin=g.offset
        self.axis=self.origin+np.array([F.REAR,0.,F.BAT_Z])
        self.map=self.photo["side"]
        self.hero=self.front&self.exterior
        self.cap=g.named("USB_Port_Cover")
        self.lid=g.named("Rear_Service_Cover")
        self.armor=g.named("Front_Torso_Shell")
        self.fasten=g.starts("Fastener_Base_")
        self.packskin=self.exterior&self.pack
        self.covering=self.hero|(self.exterior&self.spine)
        self.extras=self.exterior&~(self.covering|self.packskin)
        self.connector=g.starts("USB_")&~self.exterior|g.named("Conn_Main_USBC_16P")
        self.carrier=g.starts("PDB_")&~self.exterior&~g.named("PDB_Carrier_Board")&~g.starts("PDB_C8")
        self.trials={k[6:]:g.named(k) for k in g.names if k.startswith("trial_")}
        self.past=g.starts("trial_wire2_")
        self.final=g.starts("trial_wire6_")
        self.left_vm=g.starts("trial_wire6_L-HIP_")
        self.capsule=g.named("trial_part")
        self.fails=g.starts("trial_x_L-HIP")
        self.point=g.spaces[2]["worst"]
        self.good=g.spaces[6]["worst"]
        self.oldpair=g.named(*["trial_wire2_"+self.point[k] for k in ("from","to")])
        self.nearest=g.named(*["trial_wire6_"+self.good[k] for k in ("from","to")])
        self.studs=self.info["surface"]["hardware"]
        self.errors=r["wire_errors"]
        self.vents=np.array(self.rd["insertion"])
        self.origin_layer=np.array([F.PDB_X+.6,0.,F.PDB_PIN_YZ[0][1]])+self.origin
        self.seats=np.array([v["seat"] for v in self.studs["result"].values()])+self.origin
        self.ref_back=self.map["side_pick_xz"]["pack_top"][0]
        self.before,self.after=self.photo["before_after_abs_mm"]
        self.conclusion=(("背板投影偏差",f"{self.before:.2f} → {self.after:.2f} mm",GOLD),
                         ("插头与旧壳重叠",f"{self.rd['open']:.2f} → 0 mm³",CYAN),
                         ("16 根线 · 120 对",f"采样最小净距 {self.good['gap']:.3f} mm"))
        ensure(len(self.seats)==23 and len(r["wall"])==42 and r["pairs"]==363,"structural check")
        ensure(len(self.rd["cover"])==11 and len(self.vents)==23,"service")
        ensure(self.errors==[10,1,0,0,0] and self.fails.sum()==4,"trials")

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,az=121.-5.*ramp(t,0.,4.8),el=22.,cx=.621,span=474.),k)
        s.spotlight(self.hero,k,.35,.27,WARM)
        s.mark(self.cap,.77*k,ICE)
        s.mark(self.lid,.18*k,WARM)
        s.focus(self.packskin,k*.52,accent=.18,rgb=ICE)

    def hero_graph(self,p,a):
        p.save(a,label="plug-fit")
        caption(p,398,"插入末段 / mm    壳体重叠 / mm³",SOFT,1.,27)
        probe_graph(p,self.vents,486)
        caption(p,755,"旧上壳",RED,1.,26,80,156)
        caption(p,755,"修订后",MINT,1.,26,254,162)
        caption(p,826,f"{self.rd['open']:.2f} → 0 mm³",GOLD,1.,60)
        p.restore()

    def animate(self,s,t):
        g=self.g
        trl=self.trials
        def show(name,a,layer=0,h=0.,rgb=WARM):
            sel=trl[name]
            if a>.0001:
                s.show(sel,a,layer).mark(sel,h,rgb)
            return sel
        def tag(name,d,rad=20.,col=RED):
            if d>.0001:
                s.pin(s.fix("trial_"+name),a=d,r=rad,c=col)
        def hit(name,d,outline=False):
            if d>.0001:
                layer=2 if name=="x_hip" else 1 if name in ("x_bay","x_nose") else 0
                sel=show(name,d,layer,.96,HOT)
                s.props[sel,0]=.88
                if outline:
                    a,b=g.vertex_span[g.lookup["trial_"+name]]
                    s.overlay(footprint,s.cam,g.v[a:b,:3],d)
                else:
                    tag(name,d)
        s.ground=1.-gate(t,14.,216.,7.)
        s.limit=.45
        clear=gate(t,14.,216.,7.)
        main=solve(t,(0.,1.),(12.,1.),(22.,.33),(27.,.24),(34.,.16),(37.,.86),(40.,.34),
                   (45.,0.),(49.,0.),(52.5,0.),(86.7,0.),(89.,.44),(93.,.17),(96.,0.),
                   (130.,0.),(136.,.8),(140.,.42),(144.,0.),(186.,0.),(192.,.63),(195.,1.),(221.,1.))
        s.show(self.extras,1.-clear,0,.56*clear)
        guard=g.named("Chest_Protection_Plate")
        service=86.7<t<143.8
        s.show(self.covering&~(self.cap|guard|self.armor),main,2,.47*clear)
        s.show(guard,main*(1.-gate(t,187.,211.,4.))*(1.-gate(t,86.,144.,3.)),1 if t>185. else 2,.47*clear)
        if not service:
            s.show(self.cap|self.armor,main,2,.47*clear)
        s.mark(self.armor,.26*gate(t,2.,12.,4.),WARM)
        s.mark(self.lid,.29*gate(t,190.,208.,4.2),ICE)
        s.mark(self.fasten,.72*gate(t,191.,206.,3.),WARM)
        old=gate(t,24.4,34.,3.9)
        back=solve(t,(0.,0.),(38.3,0.),(42.6,78.),(50.,78.),(55.1,0.))
        pack=solve(t,(0.,1.),(36.,1.),(41.6,.82),(45.,0.),(86.,0.),(90.,.69),(96.,0.),
                   (104.,0.),(133.,0.),(136.,1.),(137.,.88),(140.,0.),
                   (187.,0.),(195.,1.),(221.,1.))
        s.show(self.packskin,pack,0 if 35.<t<49. else 1)
        s.shift(self.packskin,-old*self.delta+[-back,0.,0.])
        s.mark(self.packskin,.28*gate(t,15.,42.,6.),WARM)
        if 23.<t<37.:
            q=self.axis+[0.,34.,37.5]
            h=gate(t,24.2,36.7,1.63)
            s.overlay(line_pair,s.cam,q-self.delta,q,h,GOLD)
            s.pin(q,a=h,r=13.,c=MINT)
        s.metrics.update(shell_reference_x=round(F.REAR-old*self.delta[0],3),withdrawal=back)
        if t<35.:
            return
        board=gate(t,49.1,88.9,3.3)
        eye=gate(t,39.1,51.7,3.5)
        s.show(self.carrier|g.named("PDB_Carrier_Board")|g.starts("PDB_C8"),eye,1,.14)
        s.mark(g.starts("PDB_Port_"),.32,ICE)
        offset=solve(t,(0.,0.),(49.6,0.),(53.2,-29.83-F.PDB_X),(63.,-29.83-F.PDB_X),
                     (66.5,9.86),(75.,9.86),(80.4,0.))
        revert=gate(t,49.55,80.,4.)
        a=solve(t,(0.,0.),(49.3,0.),(53.,.42),(55.4,.36),(57.,0.),(74.8,0.),(78.7,.54),(84.,.16),(86.5,0.))
        s.shift(show("bay",a,2,.31,ICE),-self.delta*revert)
        s.shift(show("nose",.32*gate(t,57.,62.6,1.3),2,.31,ICE),-self.delta*revert)
        driver=gate(t,60.1,86.,4.2)
        show("drive",driver*(.89-.69*gate(t,64.5,75.,2.)),1,.39,ICE)
        blades=show("blade",max(eye,gate(t,77.,87.5,3.4)),1,.51)
        s.shift(blades,-self.delta*revert)
        card=show("board",board*(1.-.74*gate(t,52.1,80.,3.)),0,.25)
        s.shift(card,(offset,0.,0.))
        if 43.2<t<49.7:
            for i,(y,z) in enumerate(F.PDB_PIN_YZ):
                k=gate(t,43.8+i*.17,49.6,.9)
                s.pin(self.origin+[F.PDB_X-1.2,y,z],a=k,c=GOLD,r=9.)
        for name,f in (("x_bay",gate(t,53.2,57.3,1.)),("x_nose",gate(t,57.3,62.,1.)),("x_hip",gate(t,66.5,74.8,1.45))):
            hit(name,f)
        if 80.4<t<88.6:
            for i,(y,z) in enumerate(F.PDB_PIN_YZ):
                s.pin(self.origin+[-39.3,y,z],a=gate(t,81.5+i*.26,88.5,1.),c=MINT,r=9.)
        s.metrics.update(board_dx=round(offset,4),bay_back=float(revert*self.delta[0]))
        if t<86.:
            return
        port=gate(t,86.8,144.,6.)
        fixed=float(t>=117.76)
        see=gate(t,99.,131.,4.5)
        level=max(main,port)*(1.-.74*see) if service else 0.
        if service:
            s.show(self.covering&~(self.cap|guard|self.armor),level,2,.48)
        show("early",level*(1.-fixed),2,.15,ICE)
        show("front",level*fixed,2,.15,ICE)
        lift=gate(t,93.,135.,3.8)
        cap=show("cap",gate(t,88.9,140.,3.8)*(1.-.81*see),0,.43)
        s.shift(cap,(-lift,0.,lift*13.))
        s.show(self.connector,gate(t,90.,97.,2.6),1,.32)
        gap=solve(t,(0.,55.),(99.,55.),(105.1,7.5),(107.7,2.5),(109.5,0.),(113.,0.),
                  (116.,25.),(120.,25.),(124.,0.),(127.5,0.),(132.,55.))
        mask=gate(t,97.,133.,2.7)
        plug=show("plug",mask*(1.-.64*gate(t,104.,114.,3.)),1,.57,ICE)
        s.shift(plug,(-gap,0.,0.))
        hit("x_plug",gate(t,109.5,113.,.72),True)
        tag("x_plug",gate(t,117.,120.,.85),17.,GOLD)
        s.metrics.update(cap_lift=lift*13.,probe_gap=gap)
        if t<136.5:
            return
        loom=gate(t,138.,194.,5.5)
        a=gate(t,142.4,191.,4.1)
        z=gate(t,152.,164.5,2.8)
        c=gate(t,164.,174.9,2.5)
        fresh=growth(t,157.,2.6)
        backing=gate(t,140.,147.,3.3)
        s.show(self.carrier|g.named("PDB_Carrier_Board"),backing,1,.4)
        phase=1.-growth(t,157.,2.6)
        shade=gate(t,149.,163.5,3.5)*(.12+.45*z)*(1.-.77*gate(t,156.,159.5,1.64))
        show("plate" if t<157.8 else "slot",shade,2,.19,ICE)
        if t>174.:
            show("slot",.38*gate(t,175.,189.,4.5),1,.19,ICE)
        s.show(self.past,loom*phase,0)
        s.mark(self.oldpair,.78*gate(t,143.,153.,3.),HOT)
        s.mark(g.starts("trial_wire2_L-HIP_"),.43*z,WARM)
        collision=gate(t,146.,150.4,.93)
        if collision:
            s.pin(self.origin+self.point["spot"],a=collision,r=24.,c=RED)
        for i,letter in enumerate(("A","B","GND","VM")):
            f=gate(t,152.3+.72*i,157.,.64)
            hit("x_L-HIP_"+letter,f,letter=="VM")
        stable=loom*fresh
        q=trl["wire6_R-HIP_VM"]
        s.show(self.final&~q,stable*(1.-.72*c),1 if t<161. else 0)
        s.mark(self.left_vm,.43*z,JADE)
        s.mark(self.nearest,.79*gate(t,176.,190.,3.2),ICE)
        historic=gate(t,162.,172.5,2.65)
        s.show(q,stable*(1.-historic),1 if t<161. else 0)
        s.mark(q,.77*c,JADE)
        show("wire3_R-HIP_VM",historic,1,.67,WARM)
        show("part",gate(t,163.6,174.8,2.3)*.81,2,.35,ICE)
        hit("x_C8",gate(t,166.4,169.65,.86),True)
        tag("x_C8",gate(t,172.6,174.6,.76),21.,MINT)
        if 178.<t<190.:
            pt=np.asarray(self.good["spot"])+self.origin
            s.pin(pt,a=gate(t,180.,188.,2.),r=23.,c=MINT)
        if 191.<t<207.:
            for i,pt in enumerate(self.seats[[4,5,6,7,10,11,12,13]]):
                s.pin(pt,a=gate(t,191.3+i*.36,198.,1.16),r=11.,c=GOLD)
            point=self.seats[4]
            off=self.origin+np.array(self.studs["misaligned"]["seat"])
            s.overlay(line_pair,s.cam,point,off,gate(t,198.3,201.3,.75),RED)
            s.pin(point,a=gate(t,201.5,205.8,1.),c=MINT,r=19.)

    def draw_datum(self,p,t):
        caption(p,397,"同一个机身，三种尺度",PAPER,1.,36)
        row(p,510,"越野轮","直径 100 mm",GOLD,growth(t,1.4))
        row(p,592,"抽取式电池","高 75 mm",CYAN,growth(t,3.9))
        row(p,674,"标准轮站姿","整机长 166 mm",PAPER,growth(t,6.5))
        caption(p,810,"拿掉长度约束，再估一次。",GOLD,growth(t,8.1),31)
        p.note("两种轮胎分开看。侧视图用越野轮，166 mm 来自标准轮站姿规格。")

    def draw_photo(self,p,t):
        scale,base=crop(p,self.g.side_photo,(0,0,1360,1498),(82,354,533,426))
        def point(x,y):
            return base+[x,y]*scale
        for j,(x,y) in enumerate([(1114,567),(553,241),(686,954)]):
            p.rings(*point(x,y),growth(t,11.5+j*.65),CYAN,11.)
        p.rings(*point(*self.map["fitted_hip_pixels"]),growth(t,13.6),MINT,10.)
        for j,(name,x,y,z) in enumerate(F.PROFILE_KEYS):
            p.rings(*point(x,y),growth(t,14.2+j*.29),GOLD,8.5)
        for x,y,w,h,b,k in ((301,953,1071,953,13.,CYAN),(1287,150,1287,702,15.,GOLD),
                            (73,584,1287,584,17.9,MINT)):
            u=growth(t,b)
            s=point(x,y)
            e=point(w,h)
            p.line(*s,*e,INK,.76*u,4.5)
            p.line(*s,*e,k,u,2.35)
        row(p,805,"髋轴附近",f"{self.map['scale']:.3f} px/mm",GOLD,growth(t,14.8))
        row(p,866,"放开整机长度",f"{self.receipt['holdout_mm']:.2f} mm",MINT,growth(t,19.))
        p.note("京东商品侧图 06。拟合透视、姿态与比例，按轮径和电池高复核长度。")

    def draw_slide(self,p,t):
        b=gate(t,24.4,34.,3.9)
        x=F.REAR-b*self.delta[0]
        z=F.BAT_Z-b*self.delta[2]
        caption(p,390,"以髋轴为原点  /  mm",SOFT,1.,27)
        row(p,470,"侧图后缘",f"{self.ref_back:.2f}",CYAN)
        row(p,539,"模型后缘 X",f"{x:.2f}",PAPER)
        row(p,608,"电池中心 Z",f"{z:+.2f}",PAPER)
        row(p,677,"沿 X 偏差",f"{abs(x-self.ref_back):.2f}",tint(MINT,RED,b))
        p.code(80,774,"FreeCAD   /   bay_pose.py",["v = V(*shift())","s.translate(v)"],growth(t,30.,2.))
        p.note(f"电池与仓座一起后移 {-self.delta[0]:.2f} mm、下移 {-self.delta[2]:.2f} mm。前后偏差只取图中后缘。")

    def draw_rear(self,p,t):
        scale,base=crop(p,self.g.rear_photo,(51,80,960,940),(80,354,562,444))
        def pixel(q):
            return base+(np.asarray(q)-[51,80])*scale
        for i,m in enumerate(F.PIN_PIXELS):
            p.rings(*pixel(m),growth(t,38.9+.17*i),GOLD,7.)
        for i,m in enumerate(F.MOUNT_PIXELS):
            p.rings(*pixel(m),growth(t,41.+.44*i),CYAN,11.)
        pts=np.array([pixel(v) for v in F.PCB_PIXELS+[F.PCB_PIXELS[0]]])
        traced(p,pts,growth(t,42.8,3.6),MINT,w=2.55)
        for i,m in enumerate(F.PORT_PIXELS.values()):
            p.rings(*pixel(m),growth(t,46.+.43*i),GOLD,10.)
        row(p,821,"首尾针横跨","172 px  /  16.4 mm",GOLD,growth(t,40.4))
        row(p,886,"按 2.05 mm 节距",f"{F.SCALE:.2f} px/mm",MINT,growth(t,42.5))
        p.note("实拆背板照片 05。由触点校尺，再标三处固定孔、板边和五个线座。")

    def draw_first(self,p,t):
        p.code(80,390,"FreeCAD   /   datum_board.py",["Part.makePolygon(poly)","Part.Face(wire).extrude(v)","board.makeFillet(.45, edges)"],solve(t,(50.,0.),(51.6,1.),(53.3,2.)))
        row(p,590,"旧板位 X","−29.83 mm",SOFT)
        hits=self.rd["hits"]
        p.bars((("与仓座",hits["dock_before"],RED),("与内盒",hits["inside_before"],EMBER)),
               y=676,w=560,k=growth(t,53.4,2.1),unit=" mm³",a=growth(t,53.3),h=79)
        flag(p,t,865,False,"板芯已经穿过仓壁",57.9)
        p.note("把同一块新板芯放在旧基准上比较。两组交集分开计算，不能相加。")

    def draw_hip(self,p,t):
        dx=solve(t,(62.,-29.83-F.PDB_X),(63.,-29.83-F.PDB_X),(66.5,9.86))
        row(p,393,"只让板前移",f"X  {F.PDB_X+dx:+.2f} mm",GOLD)
        p.code(80,490,"Open CASCADE   /   FreeCAD",["drop.translate(V(9.86,0,0))","hit = drop.common(body)","hit.Volume"],solve(t,(62.,0.),(65.3,1.),(67.6,2.)))
        caption(p,713,f"{self.rd['hits']['move_board_only']:.2f} mm³",RED,growth(t,66.5),64)
        flag(p,t,834,False,"板边进入髋部传动区",68.6)
        p.note("试算点相对最终板位前移 9.86 mm。红色来自传动件与板芯的实体交集。")

    def draw_fit(self,p,t):
        k=growth(t,75.,5.4)
        row(p,388,"板芯前表面 X",f"{F.PDB_X+9.86*(1.-k):+.2f} mm",PAPER)
        row(p,464,"仓座平移","−11.85 / −4.05 mm",GOLD,growth(t,76.2))
        progress(p,80,582,551,k,"复算","归位",CYAN)
        row(p,680,"板芯与传动","0 mm³",MINT,growth(t,80.5))
        row(p,750,"板芯与仓座","0 mm³",MINT,growth(t,81.9))
        flag(p,t,846,True,"九片中心对齐九个针位",84.1)
        p.note("这里只查板芯、仓座、内盒和传动件的静态位置。装好元件后还要复查。")

    def draw_lift(self,p,t):
        z=gate(t,93.,135.,3.8)*13.
        caption(p,397,"USB-C  /  先打开防尘盖",GOLD,1.,35)
        row(p,508,"检具截面","15.5 × 6.4 mm",PAPER,growth(t,90.8))
        row(p,581,"抬升高度",f"{z:.2f} mm",CYAN,growth(t,92.3))
        progress(p,80,708,558,z/13.,"0","13 mm")
        flag(p,t,826,True,f"{len(self.rd['cover'])} 个盖位无实体相交",97.1)
        p.note("青色检具代表插头外包络。先检查盖和机身，再测试插头能否到位。")

    def draw_block(self,p,t):
        caption(p,397,"旧上壳  /  检具与壳体重叠",PAPER,1.,32)
        p.code(80,496,"FreeCAD   /   solve_frame.py",["probe = move(gauge,-d,0.,0.)","part = probe.common(shell)","part.Volume"],solve(t,(102.,0.),(105.5,1.),(107.5,2.)))
        row(p,692,"距终点 2.5 mm",f"{self.vents[-2,1]:.2f} mm³",GOLD,growth(t,107.5))
        row(p,769,"完全推入",f"{self.rd['open']:.2f} mm³",RED,growth(t,109.4))
        flag(p,t,861,False,"上壳下沿挡住了插头",110.7)
        p.note("同一检具、同一轴线。透过壳壁看红色交集，判断需要退让的位置。")

    def draw_cut(self,p,t):
        d=solve(t,(113.,0.),(116.,25.),(120.,25.),(124.,0.))
        caption(p,391,"插入末段 / mm    壳体重叠 / mm³",SOFT,1.,27)
        probe_graph(p,self.vents,480,d if t>120. else None)
        caption(p,743,"旧上壳",RED,1.,25,80,157)
        caption(p,743,"修订后",MINT,growth(t,116.6),25,242,172)
        flag(p,t,828,True,f"沿轴 {len(self.vents)} 个采样位置无重叠",124.)
        p.note("退回检具，换上已让位的上壳，再走同一路径。图中每个点相隔 2.5 mm。")

    def draw_return(self,p,t):
        h=self.info["service"]
        row(p,400,"插头仿形检具","退出",CYAN,growth(t,127.5))
        row(p,488,"防尘盖","复位",PAPER,growth(t,130.9))
        row(p,576,"电池抽出路径",f"{len(h['withdrawal'])} 个位置",GOLD,growth(t,133.))
        flag(p,t,735,True,"盖、检具与电池分项通过",135.1)
        p.note("抽出电池时另做静态采样。结果只说明几何通路，防水等级和电气性能留待实测。")

    def draw_loom(self,p,t):
        caption(p,397,"4 个线座，每座 4 根线",GOLD,1.,35)
        row(p,506,"线束之间","120 对",PAPER,growth(t,140.))
        row(p,586,"初版最小净距",f"{self.point['gap']:+.3f} mm",RED,growth(t,143.9))
        p.code(80,674,"SciPy   /   cKDTree",["ds, ids = a.query(b.data)","gap = min(ds) - r1 - r2"],growth(t,144.6,1.5),a=growth(t,141.3))
        flag(p,t,854,False,f"{len(self.g.spaces[2]['hits'])} 对线的绝缘层重叠",146.7)
        p.note("取两根线最近的中心距，再减掉两边的外半径。负数表示挤压。")

    def draw_channel(self,p,t):
        caption(p,388,"左髋线座  /  与支架重叠体积",SOFT,1.,29)
        p.bars([("信号 A",self.rd["replay"][0][1],GOLD),("信号 B",self.rd["replay"][1][1],GOLD),
                ("回流 GND",self.rd["replay"][2][1],EMBER),("供电 VM",self.rd["replay"][3][1],RED)],
                y=461,k=growth(t,151.7,2.8),w=566,h=71,fmt=".4f",unit=" mm³")
        p.code(80,761,"FreeCAD   /   body_feed.py",["channel = plate.cut(tool)"],0.,a=growth(t,156.4))
        flag(p,t,887,True,"修槽后，四根线都已让开",159.8)
        p.note("同一处槽口逐根求交。对比早期支架与修槽后的支架，走线也按对应版次复验。")

    def draw_capacitor(self,p,t):
        caption(p,393,"右髋供电线  /  C8 电容",CYAN,1.,33)
        a,b=self.rd["component"]
        row(p,508,"改线后",f"{a:.5f} mm³",RED,growth(t,165.2))
        flag(p,t,604,False,"绝缘层擦到元件",166.7)
        progress(p,80,724,557,growth(t,169.85,2.65),"第三版","第六版",GOLD)
        row(p,854,"重算交集",f"{b:.5f} mm³",MINT,growth(t,172.45))
        p.note("固定插座和电容，调整导线的中间路径。改线后连同其他 15 根一起复查。")

    def draw_gaps(self,p,t):
        caption(p,387,"每版发现的冲突 / 处",SOFT,1.,28)
        series=np.arange(2,7)
        q=unit_chart(p,476,193,(2,6),(0,11),series,[0,2,4,6,8,10])
        q.trace(series,np.array(self.errors),GOLD,growth(t,176.1,6.),mark=True)
        for i,n in enumerate(self.errors):
            p.dot(q.x(i+2),q.y(n),6.,RED if n else MINT,growth(t,176.+i*1.49))
        row(p,760,"最后一版净距",f"{self.good['gap']:+.3f} mm",MINT,growth(t,182.4))
        flag(p,t,848,True,"复查 16 根线、120 对间距",185.5)
        p.note("第 2 至 6 版统计线间负净距和线与零件的干涉。弯曲寿命仍需样件。")

    def draw_base(self,p,t):
        h=self.studs["result"]["Base_1_Left"]
        delta=np.linalg.norm(np.subtract(h["seat"],self.studs["misaligned"]["seat"]))
        caption(p,397,"底盖  /  左前紧固点",PAPER,1.,33)
        row(p,499,"模型选用",f"M{h['diameter']:.0f} × {h['length']:.1f} mm",GOLD,growth(t,191.2))
        row(p,574,"夹持厚度",f"{h['grip']:.2f} mm",PAPER,growth(t,193.))
        row(p,649,"名义啮合",f"{h['nominal_engagement']:.2f} mm",CYAN,growth(t,194.6))
        flag(p,t,752,False,f"偏移 {delta:.2f} mm 后失去对孔",198.)
        flag(p,t,842,True,"回到原位，螺杆和工具可达",201.4)
        p.note("偏移用来检查判据能否报错。螺纹按大径包络建模，未据此推断装配力矩。")

    def draw_close(self,p,t):
        r=self.receipt
        row(p,399,"壳体平面取样",f"{len(r['wall'])} 处  /  2.10 mm",GOLD)
        row(p,483,"紧固点检查",f"{r['fasteners']} 处",PAPER,growth(t,206.3))
        row(p,567,"机身装配求交",f"{r['pairs']} 对",CYAN,growth(t,208.3))
        flag(p,t,685,True,"所检装配对无实体干涉",210.4)
        caption(p,802,"下一步，沿针脚追到板上。",GOLD,growth(t,214.4),34)
        p.note("壁厚取自未开孔壳体的平面区域。各项按对应设计版次检查，待实物复核。")
