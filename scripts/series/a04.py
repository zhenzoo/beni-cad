from __future__ import annotations
from chapters import *
from rig import Limb
from flex_geometry import R,C,TIRES,seam,SWING,bind,sources,calculate,endpoints,stream,surface,PLATE,L1,map_points,move

TONE=(ICE,WARM,(1.,.46,.22),JADE)
LABELS=(CYAN,GOLD,EMBER,MINT)
NETS=("A","B","GND","VM")


def bend_angle(t,k0):
    return solve(t,(0.,k0),(84.,k0),(88.,.50),(91.,.5),(95.,math.radians(-45.)),(98.,math.radians(-45.)),
                 (103.,math.radians(65.)),(105.,math.radians(65.)),(109.,.5),(119.,.5),(123.,math.radians(-45.)),
                 (125.,math.radians(-45.)),(130.,math.radians(65.)),(133.,math.radians(65.)),
                 (139.,math.radians(-45.)),(141.,math.radians(-45.)),(146.,.5),(149.4,math.radians(-45.)),
                 (151.,math.radians(-45.)),(159.,math.radians(65.)),(163.,math.radians(65.)),
                 (167.,.5),(179.,.5),(183.,math.radians(-19.)),(188.,k0))


def radius_plot(p,rows,y,h,q=1.,mark=True):
    graph=unit_chart(p,y,h,(-45.,65.),(9.24,10.36),[-45,-20,0,20,45,65],[9.3,9.6,9.9,10.2])
    xs=np.linspace(-45.,65.,441)
    graph.trace(xs,np.interp(xs,rows[:,0],rows[:,1]),CYAN,k=q,weight=3.6,mark=mark,area=True)
    return graph


def photo(p,images,shot,when,alpha=1.):
    pic=images[shot]
    p.save(alpha,label="source")
    crop(p,pic,(0,0,pic.width(),pic.height()),(80,369,525,378))
    caption(p,773,"MONDO   /   EP10     "+when,SOFT,1.,25)
    p.restore()


def pose_wheel(t):
    pinch=solve(t,(0.,0.),(24.6,0.),(28.,1.),(67.,1.),(70.,0.),(75.,0.),(77.,1.),(81.8,1.),(84.,0.))
    axial=solve(t,(0.,0.),(13.,0.),(15.9,1.06),(21.1,1.06),(23.1,0.),
                (29.4,0.),(31.2,4.1),(35.2,68.),(46.9,68.),(51.,8.),(54.,0.),
                (59.,0.),(61.2,9.),(64.,9.),(66.4,0.),(77.,0.),(78.9,68.),(80.,68.),(81.7,0.))
    twist=9.*gate(t,45.,64.,2.27)
    return pinch,axial,twist


class Film(Sequence):
    key="A04"
    name="wheel-and-flex"
    opener=("Release *and flex","快拆与卷绕仿真")
    closing=("Full *travel","能拆，能转，还要耐用")
    runtime=206.
    chapters=((0.,"index","Red *on red","轮子靠什么定位？"),
              (11.,"stuck","Pull *while locked","还没捏，能拔走吗？"),
              (24.,"open","Two *hooks","捏片带动了谁？"),
              (37.,"plate","At *the axle","什么留在轮轴上？"),
              (49.,"twist","Nine *degrees","红点错开一点呢？"),
              (62.,"seat","Back *in place","退回，对准，再推入"),
              (74.,"route","From wheel *to knee","沿着导线往回找"),
              (89.,"slack","A moving *end","导线忽短忽长"),
              (106.,"copper","One *ribbon","四条铜线，卷进膝盖"),
              (119.,"rigid","A fixed *profile","只转一端，长度就变了"),
              (134.,"fit","Hold *the length","让线圈自己收放"),
              (149.,"bend","Tightest *bend","哪一处弯得最急？"),
              (164.,"test","One *loose end","看起来接上就够吗？"),
              (180.,"life","After *one turn","还有什么没测？"))
    audio=((1.4,"air"),(5.7,"glass"),(8.6,"tap"),(11.1,"focus"),(13.3,"servo"),(15.8,"fail"),(19.5,"pulse"),
           (21.4,"tap"),(24.6,"servo"),(27.9,"seat"),(29.3,"wheel"),(33.5,"air"),(35.2,"ok"),(37.5,"glass"),
           (41.7,"row"),(44.2,"row"),(48.7,"air"),(51.5,"servo"),(54.1,"fail"),(59.2,"wheel"),
           (62.1,"tap"),(64.1,"servo"),(66.5,"seat"),(70.3,"ok"),(74.2,"air"),(77.2,"wheel"),(81.7,"seat"),
           (84.2,"pulse"),(89.4,"glass"),(91.2,"servo"),(95.3,"fail"),(98.2,"servo"),(103.4,"fail"),
           (106.1,"focus"),(110.3,"tap"),(112.1,"row"),(113.4,"row"),(115.2,"row"),(119.3,"glass"),
           (123.5,"fail"),(127.9,"servo"),(130.3,"tap"),(134.4,"air"),(137.6,"row"),(141.1,"row"),
           (145.3,"ok"),(149.7,"pulse"),(151.3,"servo"),(159.5,"glass"),(164.5,"tap"),(168.7,"contact"),
           (170.3,"fail"),(174.4,"servo"),(176.4,"ok"),(180.4,"focus"),(188.7,"rise"))
    stops=(3.,6.,9.,13.5,16.7,20.2,22.9,25.1,28.,32.5,35.8,39.,42.,46.,49.7,54.7,58.,60.8,
           63.1,66.6,70.7,73.,77.2,79.4,82.4,86.,90.8,95.,98.5,103.8,107.,110.5,114.,117.,120.8,124.3,
           130.7,135.,138.,143.4,146.8,151.3,154.6,159.7,162.8,165.2,170.8,175.1,178.2,181.2,186.,191.)
    veils=((0.,0.),(5.,.88),(188.,.86),(194.,0.))

    @staticmethod
    def register(g):
        bind(g)

    def prepare(self):
        g=self.g
        self.raw,self.scan,self.receipt=calculate(g)
        self.sources=sources()
        self.receipt["wrong_sign"]=g.index_test
        self.arm=Limb(g,-1)
        self.trials=[g.named("trial_"+job+"A","trial_"+job+"B") for job in ("wheel02","wheel03")]
        self.remnant=g.named("trial_contact")
        self.chapters=(self.chapters[0],(11.,"prior","First *attempt","捏片转反了"),*((t+12.,*rest) for t,*rest in self.chapters[1:]))
        self.audio=tuple((t if t<11. else t+12.,key) for t,key in self.audio)+((11.2,"focus"),(14.5,"fail"),(16.8,"servo"),(20.8,"ok"))
        self.audio=tuple(sorted(self.audio))
        self.stops=tuple(sorted([*(v if v<11. else v+12. for v in self.stops),12.8,15.3,18.4,20.9,22.3]))
        self.veils=tuple((v if v<11. else v+12.,f) for v,f in self.veils)
        self.pictures=g.pics
        self.ready=g.flex_data["release"]["Right"]
        self.radius=self.receipt["radius_mm"]
        self.hooks,self.rim=self.receipt["verified_controls"][0]
        self.unlocked=self.receipt["release_sweep"]
        self.fixed=self.receipt["fixed_fit_mm"]
        self.short,self.long=self.receipt["vm_min_max_mm"]
        self.tires=[g.starts(q)&self.right for q in TIRES]
        self.grip=[g.starts(q+"Grip_")&self.right for q in TIRES]
        self.rubber=[g.starts(*(q+n for n in ("Tread_","Tire_","Tube_","Sidewall_")))&self.right for q in TIRES]
        self.plate=g.named(PLATE,"Wheel_Index_Dot_Right","Wheel_Drive_Screws_Right")
        self.center=g.origins[g.lookup[PLATE]]
        self.inv=np.linalg.inv(self.center)
        self.collision=[g.named("intersect_hookA","intersect_hookB"),g.named("intersect_rim")]
        self.shaft=g.starts("Wheel_Hub_")&self.right
        self.link=g.named("Shin_Metal_Link_Right","Knee_Hinge_Shaft_Right","Shin_Wire_Lid_Right")
        self.ends=g.starts("Knee_Terminal_")&self.right
        self.end_b=g.starts("Knee_Terminal_B_")&self.right
        self.wires=g.starts("Shin_Harness_","Shin_Tail_","Knee_Pass_")&self.right
        self.face=g.named("Knee_Terminal_A_Mask_Right","Knee_Terminal_B_Mask_Right")
        self.axle=g.named("Wheel_Index_Dot_Right")
        self.hero=self.tires[0]|self.plate|self.link|self.wires|self.ends
        self.old=g.old_loom=g.starts("old_")
        self.wind=g.etched=g.starts("wind_")
        self.film=g.named("wind_Outer")
        self.foil=g.named("wind_Inner")
        self.rails=[g.named("wind_"+q) for q in NETS]
        self.originals=[g.named("old_"+q) for q in NETS]
        self.index=[q+"Index_Right" for q in TIRES]
        self.complete=self.exterior&~(self.tires[0]|self.plate|self.shaft|self.wires|self.ends|self.link)
        self.eye=g.origins[g.lookup["Knee_Spool_VM_Right"]]
        self.knee=map_points(self.eye,np.array([-L1,-9.,0.]))
        self.conclusion=(("两侧 × 两种轮胎",f"{self.unlocked} 个解锁与退出位置",GOLD),
                         ("右膝 · −45° 至 65°",f"弯曲半径最小 {self.radius:.2f} mm",CYAN),
                         ("留给实物","插拔力、疲劳与通电寿命"))
        def hub(span,az,el,y=-92.,x=0.,z=40.,cx=.674):
            return Cam((x,y,z),span,az,el,cx,.5,69.)
        def hinge(span,az,el,x=0.,y=0.,z=0.,cx=.673):
            a=self.knee+[x,y,z]
            return Cam(tuple(a),span,az,el,cx,.493,74.)
        self.track=((0.,HOME),(5.3,hub(281,-46,15,-64,0.,67.)),(9.2,hub(163,-84,9)),(12.8,hub(121,-105,3)),
                    (16.9,hub(86,-129,-12,-89)),(20.1,hub(64,-114,5,-89,7.,34.)),
                    (24.3,hub(137,-83,8)),(28.1,hub(126,-89,2)),(31.4,hub(161,-49,10,-97)),
                    (35.5,hub(218,-25,14,-121)),(39.5,hub(144,-48,18,-94)),(43.3,hub(122,-67,7,-88)),
                    (47.7,hub(245,-32,9,-127)),(51.3,hub(152,-70,17,-96)),(55.3,hub(102,-104,8,-89)),
                    (58.1,hub(104,-129,16,-89)),(62.5,hub(135,-79,8,-99)),(66.2,hub(149,-87,1)),
                    (70.7,hub(226,-77,16)),(74.9,hub(267,-49,11,-86)),(79.,hub(259,-27,5,-115)),
                    (82.3,hub(241,-43,15,-92,-10.,51.)),(86.8,hub(236,-85,8,-58,-24.,70.)),
                    (90.5,hinge(146,-85,9,14.,0.,-7.)),(94.4,hinge(95,-116,15,10.,0.,-3.)),
                    (99.7,hinge(89,-65,19,9.,0.,-5.)),(104.3,hinge(99,-68,9,10.,0.,-8.)),
                    (109.,hinge(80,-116,12)),(113.2,hinge(71,-146,6)),(117.,hinge(66,-157,17)),
                    (121.4,hinge(61,-106,8)),(126.,hinge(63,-89,1)),(132.,hinge(66,-89,0)),
                    (136.,hinge(70,-72,20)),(140.7,hinge(60,-104,8)),(146.,hinge(64,-139,12)),
                    (150.8,hinge(66,-90,0)),(160.9,hinge(64,-90,0)),(164.,hinge(76,-122,25)),
                    (168.,hinge(46,-114,9,4.,0.,-5.)),(171.2,hinge(24,-101,14,4.,0.,-9.)),
                    (175.,hinge(23,-71,22,4.,0.,-9.)),(179.7,hinge(73,-62,7)),
                    (183.7,hinge(143,-98,8)),(188.3,hub(280,-66,19,-46,-10.,80.)),(194.,HOME))
        current=along(11.,*self.track)
        self.track=tuple([*(r for r in self.track if r[0]<11.),(11.,current),(14.6,hub(103,-90,1)),
                          (18.9,hub(107,-84,7)),(23.,current),*((t+12.,cam) for t,cam in self.track if t>11.)])

    def labels(self,p,t,j,a):
        super().labels(p,t-12. if t>=23. else t,j,a)

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,az=-37.,el=16.,span=506.,cx=.63),k)
        s.spotlight(self.hero,k,.36,.17,WARM)
        s.mark(self.grip[0],k*.74,WARM)
        s.mark(self.wires|self.ends,k*.85,ICE)
        s.focus(self.wind,k,accent=.89,rgb=ICE)

    def hero_graph(self,p,a):
        p.save(a,label="radius")
        caption(p,397,"膝角 / °      排线最小弯曲半径 / mm",SOFT,1.,28)
        radius_plot(p,self.scan,486,177)
        caption(p,776,"卷绕段长 120.4 mm",PAPER,1.,32)
        caption(p,842,f"最紧处  R {self.radius:.2f} mm",CYAN,1.,49)
        p.restore()

    def animate(self,s,t):
        g=self.g
        t0=t
        t=min(t0,11.) if t0<23. else t0-12.
        k=bend_angle(t,self.arm.k0)
        s.limit+=.082*gate(t,166.,179.,3.28)
        world=self.arm.pose(s,self.arm.h0,k)
        active=gate(t,0.,194.,6.)
        mute=solve(t,(0.,1.),(6.,.22),(10.,.06),(13.,0.),(68.,0.),(73.,.16),
                   (78.,.05),(86.,.14),(90.,0.),(180.,0.),(187.,.2),(194.,1.))
        s.ground=1.-gate(t,3.,190.,4.)
        s.show(self.complete,mute,2,.66*active)
        switch=growth(t,38.4,1.8)*(1.-growth(t,78.5,1.32))
        exchange=gate(t,35.7,47.7,2.1)
        legacy=gate(t0,11.,23.,1.43)
        show=solve(t,(0.,1.),(84.,1.),(89.,.14),(91.,0.),(182.,0.),(188.,1.))
        highlight=gate(t,12.5,24.,2.6)
        twist=gate(t,51.1,62.,2.85)
        fault=highlight+twist
        pinch,offset,roll=pose_wheel(t)
        s.metrics.update(pinch=pinch,axial_mm=offset,index_error_deg=roll)
        s.show(self.plate,show*(1.-.71*fault)*(1.-.82*legacy),1)
        s.mark(self.plate,.35*active,ICE).mark(self.axle,.82*active,HOT)
        s.show(self.shaft&self.exterior,max(mute,show*(.1+.88*(1.-active)+.8*exchange)),2)
        s.show(self.link,solve(t,(0.,1.),(8.,.18),(13.,0.),(31.,0.),(35.,.32),(46.,.27),
               (52.,0.),(69.,0.),(74.,.58),(85.,.74),(91.,.08),(103.,.08),(110.,0.),(178.,0.),(184.,.53),(194.,1.)),2)
        s.show(self.wires,solve(t,(0.,1.),(9.,.08),(13.,0.),(73.,0.),(83.,.96),(88.,.98),(91.,0.),
                    (106.,0.),(109.,.43),(113.,0.),(178.,0.),(183.,.94),(194.,1.)),1)
        s.mark(self.wires,.6*gate(t,76.,191.,7.),ICE)
        for j,(sel,tire) in enumerate(zip(self.tires,TIRES)):
            release=(switch if j else 1.-switch)
            alpha=show*release*(1.-.85*fault)*(1.-exchange*(.68 if j else .16))
            s.show(sel,alpha*(1.-.91*legacy),2)
            s.mark(self.grip[j],(.21+.58*gate(t,20.2,33.,3.)+.35*gate(t,64.,73.,3.))*active,WARM)
            s.mark(g.named(self.index[j]),.81*active,HOT)
            s.mark(sel&~(self.grip[j]|self.rubber[j]|g.named(self.index[j])),.34*fault,ICE)
            lift=gate(t,35.2,47.6,2.5)*(114. if not j else -114.)
            lift+=gate(t,77.25,81.27,1.24)*(110. if j else -110.)
            for i in np.flatnonzero(sel):
                local=seam(tire,g.names[i],pinch,offset,roll,-1)
                s.transform[i]=tr(z=lift)@world["wheel"]@local@self.inv
                got=np.linalg.inv(world["wheel"])@s.transform[i]@g.origins[i]
                err=math.degrees(math.atan2(got[2,0],got[0,0]))-roll
                expected=(-1. if "_Grip_A_" in g.names[i] else 1. if "_Grip_B_" in g.names[i] else 0.)*SWING*pinch
                ensure(abs(err-expected)<.0001 and abs(got[1,3]+offset)<.0001,"wheel stroke")
        if legacy:
            swap=growth(t0,16.,1.35)
            for j,sel in enumerate(self.trials):
                amt=legacy*(swap if j else 1.-swap)
                stroke=gate(t0,12.36,16.28,.72)/41. if not j else gate(t0,17.5,22.64,1.98)
                for ix,tag in enumerate(("A","B")):
                    i=g.lookup["trial_wheel0"+str(j+2)+tag]
                    s.show(i,amt,1 if j else 0)
                    s.mark(i,.46,ICE if ix else WARM)
                    transform=seam(TIRES[0],"Wheel_Standard_Grip_"+tag+"_Right",0.,0.,g.index_test[j]["angles"][ix]*stroke,-1)
                    s.transform[i]=self.center@transform@self.inv
            bad=gate(t0,13.08,15.56,.51)
            s.show(self.remnant,bad,1).mark(self.remnant,.92,HOT)
            s.props[self.remnant,0]=.9
            if bad:
                s.pin(g.centers[g.lookup["trial_contact"]],a=bad,c=RED,r=29.)
        for j,amt in enumerate((gate(t,15.9,21.1,.62),gate(t,54.,59.,.62))):
            sel=self.collision[j]
            s.show(sel,amt).mark(sel,.9,HOT)
            s.props[sel,0]=.76
            if amt and not j:
                for i in np.flatnonzero(sel):
                    s.pin(g.centers[i],a=amt,c=RED,r=21.)
        dot=gate(t,27.,32.35,1.12)+gate(t,60.8,69.,1.7)
        if dot:
            s.pin(s.fix(self.index[int(t>40)]),a=dot,c=GOLD,r=19.)
        red=gate(t,37.,46.,2.)
        if red:
            s.pin(s.fix("Wheel_Index_Dot_Right"),a=red,c=GOLD,r=19.)
        historic=gate(t,86.,109.,2.8)
        wind=gate(t,105.9,187.1,3.3)
        peel=gate(t,110.4,180.9,3.6)
        if historic:
            for i,mask in enumerate(self.originals):
                s.show(mask,historic*(1. if i==3 else .37),0 if i==3 else 1).mark(mask,.81,TONE[i])
            stream(s,k,True)
        if wind:
            s.show(self.ends,wind*(1.-peel*.48),1).show(self.face,wind*(1.-peel),2)
            s.mark(self.end_b,.45,WARM)
            s.show(self.wind,wind,0).show(self.film,wind*(1.-peel),2)
            s.show(self.foil,wind*(1.-.9*peel),1)
            for j,mask in enumerate(self.rails):
                s.mark(mask,peel*.78,TONE[j])
            stream(s,k)
            err,pins=endpoints(k,world)
            ensure(err<1.e-6,"right endpoint")
            shift=.5*gate(t,167.9,176.,1.7)
            if shift:
                s.shift(self.end_b,(shift,0.,0.))
            corrupted=dict(world,shin=move(x=shift)@world["shin"])
            observed=endpoints(k,corrupted)[0]
            ensure(abs(observed-shift)<1.e-6,"injected position")
            s.metrics.update(joint_error_mm=err,injected_mm=observed)
            a=gate(t,120.,133.,2.)
            if a:
                for pt,col in zip(pins,[CYAN,GOLD]):
                    s.pin(pt,a=a,c=col,r=12.)
            draw=gate(t,149.4,163.8,1.75)+gate(t,169.,176.2,1.5)
            radius=gate(t,149.4,163.8,1.9)
            if draw:
                pts,n,c=surface(k)
                index=np.argmax(abs(c))
                loc=pts[index]-.5*R.THICKNESS*n[index]+[0.,-R.CENTERS["VM"],0.]
                tip=map_points(world["thigh"],loc)
                base=map_points(world["thigh"],loc-n[index]*(1./c[index]-R.THICKNESS*.5))
                near=pins[1]
                def overlay(p):
                    if radius:
                        pt,oo=s.cam.project(tip),s.cam.project(base)
                        p.rings(*pt,radius,GOLD,14.)
                        p.dot(*oo,5,GOLD,radius)
                        arrow(p,oo,pt,GOLD,radius)
                        spline=map_points(world["thigh"],pts-.5*R.THICKNESS*n+[0.,-R.CENTERS["VM"],0.])
                        p.path(s.cam.project(spline),CYAN,.81*radius,2.5)
                    else:
                        a,b=s.cam.project([near,near+[shift,0.,0.]])
                        p.rings(*a,draw,CYAN,10.)
                        p.rings(*b,draw,RED,10.)
                        p.line(*a,*b,RED,draw,2.4)
                s.overlay(overlay)
        if 109.<t<181.:
            s.exposure=1.+.28*gate(t,109.,181.,3.8)

    def draw_index(self,p,t):
        photo(p,self.pictures,"latched","01:17.4")
        caption(p,855,"锁紧时，捏片盖住了定位环",GOLD,growth(t,3.8),35)
        p.note("实拍能看清捏片的开合。背钩形状按动作反推。")

    def draw_prior(self,p,t):
        old,new=self.g.index_test
        caption(p,392,"同一根轴，两片朝相反方向转",SOFT,1.,29)
        row(p,487,"旧版 A 与 B","+20.5°   /   −20.5°",PAPER,growth(t,11.52))
        row(p,551,"刚转过 0.5°",f"相交 {old['volume']:.3f} mm³",RED,growth(t,13.08))
        row(p,689,"修正 A 与 B","−20.5°   /   +20.5°",PAPER,growth(t,16.56))
        row(p,754,"同样转过 0.5°",f"相交 {new['volume']:.3f} mm³",MINT,growth(t,18.08))
        flag(p,t,861,True,"方向改对，两个钩让开了",19.82)
        p.note("取两版原始卡扣与旋向，对比首个非零采样点。左轮几何镜像到右侧。")

    def draw_stuck(self,p,t):
        _,dist,_=pose_wheel(t)
        p.code(80,393,"Python   /   wheel_release.py",["seam(t, key, 0, 1.06, 0, -1)","result = v ^ w","vol = abs(result.volume())"],
               solve(t,(11.,0.),(14.,0.),(15.,1.),(16.7,2.)))
        row(p,610,"向外拉",f"{dist:.2f} mm",GOLD)
        row(p,685,"背钩 A 与 B",f"共 {self.hooks:.2f} mm³",RED,gate(t,15.95,21.,.6))
        p.verdict(80,812,False,"两只钩都顶住了驱动盘",gate(t,16.7,22.,1.))
        caption(p,824,"先退回原位",SOFT,growth(t,22.,.83))
        p.note("用两个实体的相交体积检测卡住的位置。红色只标相交部分。")

    def draw_open(self,p,t):
        photo(p,self.pictures,"release","01:25.9")
        pinch,offset,twist=pose_wheel(t)
        row(p,838,"两片反向转动",f"各 {SWING*pinch:.1f}°",GOLD)
        row(p,906,"沿轴退出",f"{offset:.1f} mm",MINT,growth(t,28.2))
        p.note("先让两只钩脱开肩部，再沿轮轴向外拉。角度和距离取自重建模型。")

    def draw_plate(self,p,t):
        photo(p,self.pictures,"plate","01:28.0")
        row(p,832,"留在轮轴上","驱动盘与 3 颗螺钉",CYAN,growth(t,39.))
        row(p,899,"随轮胎取走","轮毂、捏片、转轴",PAPER,growth(t,41.6))
        p.note("用驱动盘上的红点，给下一只轮子找方向。")

    def draw_twist(self,p,t):
        pinch,dist,angle=pose_wheel(t)
        caption(p,397,"故意装歪一次",PAPER)
        progress(p,85,513,542,min(1.,dist/15.),"推到底","退出 15 mm")
        row(p,644,"相对驱动盘",f"{angle:.1f}°",GOLD)
        row(p,714,"轮毂与盘相交",f"{self.rim:.2f} mm³",RED,gate(t,54.,59.,.72))
        flag(p,t,826,False,"捏片已松，轮毂仍会相撞",55.1)
        p.note("橙红色是轮毂与驱动盘重叠的实体。错转 9° 用来检查判据。")

    def draw_seat(self,p,t):
        p.code(80,383,"Python   /   wheel_motion.py",["seam(which, part, pinch,","     offset, roll, side)"],growth(t,63.6))
        pinch,dist,angle=pose_wheel(t)
        row(p,548,"定位误差",f"{angle:.1f}°",GOLD)
        row(p,609,"轴向距离",f"{dist:.1f} mm",GOLD)
        row(p,670,"单片释放角",f"{SWING*pinch:.1f}°",GOLD)
        caption(p,764,"2 侧 × 2 种轮 × 87 个位置",SOFT,growth(t,67.7),29)
        flag(p,t,844,True,f"{self.unlocked} 个采样点未发现穿入",70.)
        p.note("验背钩、轮毂和盘的几何配合。橡胶变形与卡扣插拔力另测。")

    def draw_route(self,p,t):
        m=self.ready["installed_mass_g"]
        caption(p,392,"同一个接口，两种轮组",PAPER,1.,34)
        for j,key in enumerate(TIRES):
            tone=(GOLD,CYAN)[j]
            x=225.+j*274
            radius=self.ready["geometry"][key+"Tread_Right"]["radius_mm"]
            color=SOFT if t<76. else tone
            for r in (radius,23.):
                p.dot(x,609,r*2.31,color,.74,2.4)
            p.dot(x,609,4.6,color)
            p.text(("标准轮","越野轮")[j],x,766,28,tone,"cb",align=.5)
            p.text(f"R {radius:.2f} mm",x,816,25,PAPER,"mono",align=.5)
            p.text(f"{m[key]:.2f} g",x,861,25,SOFT,"mono",align=.5)
        p.note("胎纹网格半径与单轮估算质量。换回标准轮，沿电机引线找膝关节。")

    def draw_slack(self,p,t):
        k=math.degrees(bend_angle(t,self.arm.k0))
        caption(p,394,"膝角 / °     旧电源线所缺长度 / mm",SOFT,1.,27)
        q=unit_chart(p,475,212,(-45.,65.),(-13.,20.),[-45,-20,0,20,45,65],[-10,0,10,20])
        q.trace(self.raw[:,0],self.raw[:,4],MINT,growth(t,89.,2.6),mark=False)
        val=np.interp(k,self.raw[:,0],self.raw[:,4])
        p.rings(q.x(k),q.y(val),1.,GOLD,9.)
        row(p,773,"弯到 −45°",f"缺 {self.long:.2f} mm",RED,growth(t,94.4))
        row(p,843,"转到 65°",f"多 {-self.short:.2f} mm",GOLD,growth(t,102.6))
        p.note("第一版按 28.65° 裁线。曲线表示跟随导向点铺线需要增减的长度。")

    def draw_copper(self,p,t):
        caption(p,388,"把往复位移交给卷绕段",PAPER,1.,32)
        caption(p,462,"单层压延铜   /   展开截面",SOFT,1.,26)
        x=89.
        scale=548./R.WIDTH
        for a in (-1,1):
            y=567 if a<0 else 643
            p.line(x,y,x+548,y,GOLD,.67,16.)
        for j,(wire,w) in enumerate(R.TRACKS):
            i=NETS.index(wire)
            u=x+scale*(R.CENTERS[wire]-R.LOW)
            col=LABELS[i]
            h=growth(t,108.2+j*.87,.72)
            p.line(u-w*scale*.5,605,u+w*scale*.5,605,col,h,45.)
            p.text(wire,u,607,22,INK,"bold",a=h,align=.5,baseline=True)
        row(p,719,"电源与回流","各 1.35 mm 宽",GOLD,growth(t,111.4))
        row(p,781,"两条信号线","各 0.22 mm 宽",CYAN,growth(t,113.))
        row(p,843,"铜层与两层膜","35 + 2 × 12.5 μm",PAPER,growth(t,114.8))
        p.note("左图沿厚度放大。右侧剥去外层保护膜，追踪同层四条铜线。")

    def draw_rigid(self,p,t):
        angle=bend_angle(t,self.arm.k0)
        r,b,_=R.value(R.NX,R.BASE+angle,R.fit(.5))
        length=float((R.BASE+angle)*.5*(R.WEIGHTS@np.hypot(r,b)))
        row(p,397,"只改角度",f"{math.degrees(angle):+.1f}°",GOLD)
        caption(p,493,"冻结卷绕形状的反例",SOFT,1.,27)
        p.bars([("固定参数所需长度",length,RED),("可用长度",R.LENGTH,CYAN)],x=80,y=566,w=560,h=88,limit=R.LENGTH,unit=" mm")
        row(p,768,"所需长度的偏差",f"{length-R.LENGTH:+.2f} mm",RED)
        p.verdict(80,862,False,"两个极限都无法等长",growth(t,129.7))
        p.note("左侧把形状系数锁在 28.65° 的值。右侧是保持等长的卷绕模型。")

    def draw_fit(self,p,t):
        k=bend_angle(t,self.arm.k0)
        out=R.solve(k,1701)
        p.code(80,396,"Python   /   roll_path.py",["mid = (lo + hi) * .5","if residual(mid) < 0: lo = mid","else: hi = mid","section_at(x, k)"],
               solve(t,(134.,0.),(135.8,0.),(136.8,1.),(138.,2.),(140.,3.)))
        row(p,665,"形状系数",f"{out['fit']:+.3f}",GOLD)
        row(p,735,"积分所得弧长",f"{out['length']:.4f} mm",CYAN)
        flag(p,t,837,True,"40 轮二分，找回同一长度",143.)
        p.note("用 64 点积分估算弧长。太短就调大形状系数，太长就调小。")

    def draw_bend(self,p,t):
        k=math.degrees(bend_angle(t,self.arm.k0))
        caption(p,391,"膝角 / °      排线最小弯曲半径 / mm",SOFT,1.,27)
        radius_plot(p,self.scan,474,211,max(.0001,(k+45.)/110.))
        value=1./np.max(abs(surface(math.radians(k))[2]))-.5*R.THICKNESS
        row(p,768,f"当前 {k:+.1f}°",f"R {value:.2f} mm",GOLD)
        row(p,839,"全程最小",f"R {self.radius:.2f} mm",MINT,growth(t,159.))
        p.note("沿中线逐点求曲率，再扣除半层板厚。黄线指向此刻最紧的弯。")

    def draw_test(self,p,t):
        shift=.5*gate(t,167.9,176.,1.7)
        p.code(80,398,"Python   /   flex_geometry.py",["world[\"shin\"] = move(x=.5) @ shin","endpoints(k, world)"],growth(t,169.))
        row(p,596,"转动端偏移",f"{shift:.3f} mm",RED if shift>.01 else MINT)
        p.verdict(80,712,False,"焊点脱开，退回修改",gate(t,169.6,175.,.72))
        p.verdict(80,712,True,"复位后，端点重新对齐",growth(t,176.))
        caption(p,820,"112 个姿态   /   两侧边缘及四条铜线",SOFT,growth(t,170.8),28)
        p.note("把小腿端故意平移 0.50 mm，比较卷绕段终点和焊盘的理论接合位置。")

    def draw_life(self,p,t):
        row(p,407,"路径检查","−45° 至 65°",CYAN)
        row(p,483,"等长卷绕",f"{R.LENGTH:.1f} mm",CYAN)
        row(p,559,"非相邻段采样间隙",f"最小 {self.scan[:,3].min():.3f} mm",CYAN,w=276)
        caption(p,698,"下一次要拿样件回答",SOFT,growth(t,183.),28)
        caption(p,770,"来回弯折，哪条线最先断？",GOLD,growth(t,184.7),39)
        p.note("间隙按离散中心点距离扣除板厚。耐久与通电寿命需要循环试验。")
