from __future__ import annotations
from chapters import *
from drive_fields import register,belt_history,sources,PIN,CASES,K, map_points
from rig import Limb
from rig_motion import punched_centers
from axis_ratio import register as gear_phase
import skia as sk

D=K.DRIVE
ALT=K.TimingDrive(96)
ORANGE=(1.,.41,.12)
INKBLUE=(.12,.48,.88)
BARE=("Hip_Drive_Motor","Hip_Drive_Winding","Hip_Drive_Shaft","Hip_Rotor_Cup","Hip_Rotor_Magnets")
BELT=("Hip_Timing_Belt","Hip_Timing_Belt_Teeth")
LINK=("Knee_Drive_Crank","Knee_Drive_Link","Knee_Link_Input_Bush","Knee_Crank_Pin","Knee_Link_Input_Spacer",
      "Knee_Link_Output_Bush","Knee_Control_Pin","Knee_Link_Output_Spacer","Knee_Rocker","Knee_Hinge_Shaft")
SPRING=("Knee_Spring_Suspension","Knee_Guide_Collar","Knee_Guide_Seal","Knee_Coil","Knee_Slider",
        "Knee_Big_End_Bush","Knee_Small_End_Bush","Knee_Spring_Pin","Knee_Rocker_Pin","Knee_Rocker_Collar")
SUN=("Knee_Sun","Knee_Sun_Tip","Knee_Sun_Shaft","Knee_Motor_Copper_Stator","Knee_Coaxial_Motor_Rotor",
     "Knee_Carrier_Plate","Knee_Carrier_Shafts","Knee_Hollow_Spindle","Knee_Follower_Plate","Knee_Rotor_Magnets")
PLANETS=tuple(f"Knee_Planet{n}" for n in range(1,5))
ROLL=("Wheel_Hub_Rotor_Cup","Wheel_Hub_Rotor_Return","Wheel_Hub_Rotor_Magnets","Wheel_Hub_Motor_Core",
      "Wheel_Hub_Shaft","Wheel_Hub_Stator_Core","Wheel_Hub_Stator_Seat","Wheel_Hub_Seat_Screws","Wheel_Hub_Return_Screws")


def cover_point(p,v,a,c,r=9.):
    p.rings(*v,a,c,r)


def stroke_chart(p,y,field,u=1.,v=1.,caption_y=0):
    q=unit_chart(p,y,210,(7.,21.5),(-1.,35.),[8,11,14,17,20],[0,10,20,30])
    for test,colour,clip_t in zip(field,(RED,CYAN),(u,v)):
        ar=test["trace"]
        q.trace(ar[:,0],ar[:,1],colour,k=clip_t,weight=3.25)
    if caption_y:
        q.legend([("仅尾端约束",RED),("加定位段",CYAN)],caption_y,25)


def dial(p,v,pt,r,col,alpha=1.,step=16):
    p.dot(*pt,r,col,alpha*.09)
    p.dot(*pt,r,col,alpha,2.4)
    p.dot(*pt,5,col,alpha)
    angles=np.arange(step)*(math.tau/step)+v
    for d in np.stack((np.cos(angles),np.sin(angles)),axis=1):
        p.line(*(pt+(r-8)*d),*(pt+r*d),col,alpha,1.6)


def side(r,speeds,comp,colors,progression):
    q=unit_chart(r,459,204,(0,160),(0.,.665),[0,40,80,120,160],[0,.2,.4,.6])
    q.limit(.6,RED,.87)
    for i,c,n in zip((0,1,2,3),colors,progression):
        q.trace(speeds,np.array(comp[i]["envelope_Nm"]),c,k=n,weight=3.2)
    return q


class Film(Sequence):
    key="A03"
    name="drive-and-support"
    opener=("Drive *and load","传动与支撑仿真")
    closing=("Under *load","能转，还要能承力")
    runtime=224.
    chapters=((0.,"mark","Belt *marking","先读带子上的字"),
        (11.,"teeth","Count *the teeth","小轮有多少齿？"),
        (22.,"centres","Centre *distance","把轴距反算出来"),
        (36.,"pitch","Half *a tooth","故意缩短一毫米"),
        (46.,"ambiguity","Two *solutions","两种齿数都能闭合"),
        (58.,"gear","From hip *to knee","从髋部转到膝部"),
        (69.,"slip","Tracking *the pin","推杆怎么脱销了？"),
        (84.,"sleeve","What *slides?","谁在往复运动？"),
        (101.,"spring","Torque *curve","弹簧力矩对得上吗？"),
        (117.,"energy","Virtual *work","再用能量验方向"),
        (128.,"pilot","The *shoulder","谁来承受横向力？"),
        (141.,"mesh","One *load case","同一根销，加载两次"),
        (152.,"stress","Local *stress","沿销轴看应力"),
        (171.,"response","Pin *deflection","贴合能改变多少？"),
        (182.,"wheel","At *the wheel","轮端力矩够吗？"),
        (194.,"limits","Drive *limits","把电池和驱动接上"),
        (215.,"limits_end","Remaining *gap","额定值还不能下结论"))
    stops=(3.6,8.2,14.3,18.6,24.,28.,31.,34.,39.,44.,49.8,55.6,61.9,66.,70.4,73.7,77.7,
           82.,86.,90.5,94.8,98.6,104.7,109.1,114.3,120.1,125.2,130.5,135.,139.7,
           143.6,149.4,154.,157.,160.,164.,168.3,174.6,179.,184.,189.7,192.5,196.7,202.,208.,212.2,218.1,222.2)
    audio=((1.1,"glass"),(3.8,"air"),(5.8,"row"),(8.4,"row"),(11.4,"focus"),(14.1,"soft"),(18.7,"ok"),
           (22.3,"air"),(25.2,"fail"),(28.4,"servo"),(32.2,"seat"),(34.3,"ok"),(36.6,"tap"),
           (39.8,"fail"),(43.2,"seat"),(46.3,"focus"),(49.4,"row"),(53.6,"row"),(57.9,"servo"),
           (61.3,"wheel"),(65.2,"contact"),(69.7,"air"),(72.4,"tap"),(74.9,"fail"),(78.3,"servo"),
           (80.8,"ok"),(84.3,"focus"),(85.8,"tap"),(88.9,"tap"),(92.1,"tap"),(95.3,"tap"),
           (98.1,"row"),(101.4,"spring"),(104.1,"fail"),(108.6,"glass"),(112.9,"ok"),
           (117.9,"pulse"),(121.4,"fail"),(124.2,"ok"),(128.3,"servo"),(131.6,"row"),
           (135.2,"row"),(138.2,"seat"),(142.1,"tap"),(146.6,"contact"),(149.8,"soft"),
           (152.4,"pulse"),(155.1,"tap"),(159.6,"soft"),(162.3,"seat"),(166.1,"row"),
           (171.2,"glass"),(175.3,"row"),(178.3,"ok"),(182.3,"air"),(185.4,"wheel"),(190.1,"fail"),
           (195.2,"glass"),(198.4,"row"),(201.3,"row"),(204.6,"row"),(207.8,"row"),
           (211.6,"fail"),(215.7,"rise"),(220.4,"air"))
    veils=((0.,0.),(3.,.96),(219.,.94),(224.,0.))

    @staticmethod
    def register(g):
        register(g)

    def prepare(self):
        g=self.g
        self.report,self.orig,self.raw,self.curve=belt_history(g)
        self.sources=sources()
        self.arm=Limb(g)
        self.origin=self.arm.frame[:3,3]
        self.e=self.orig["calibration"]
        self.earlier=self.e["estimated"]
        self.dist=self.earlier["old_spacing_mm"]
        self.slack=self.earlier["slack_at_prior_axes_mm"]
        self.gear_fit=self.report["partial_fit"]
        self.drive=self.ref["drive"]
        self.n=self.drive["negative"]
        self.solved=self.drive["measured"]
        self.approx=self.solved["spring"]["max_error_Nm"]
        self.samples=len(self.curve["angles"])
        self.pin=np.asarray(g.centers[g.lookup[PIN]])
        self.endpoint=self.report["old_pin_and_new_pin"]
        self.field=[a["solved"] for a in g.fields]
        self.fe=[g.named("fea_"+k) for k in CASES]
        self.defl=[v["axial_projection_mm"]*1000. for v in self.field]
        self.delta=self.defl[0]/self.defl[1]
        self.limit=self.report["limits"]
        self.speeds=self.limit["speed_rad_s"]
        self.esc=self.limit["stages"]
        self.max_torque=self.esc[3]["envelope_Nm"][0]
        self.turns=self.report["turns"]
        self.ratio=self.report["collar_over_eye"]
        self.rib=self.report["nominal_fit_mm"]
        self.frames=self.orig["motion"]["manual_points"]
        self.pin_face=self.g.origins[g.lookup[PIN]]
        self.receipt=dict(**self.report,spring=self.drive,body_axes=K.KNEE_LIMITS,
                          deflection_ratio=self.delta,other_solution_mm=ALT.center)
        self.conclusion=(("同步带 · 210 mm","两种大轮都能闭合",GOLD),
                         ("销轴 · 同样的 200 N",f"位移降至原来的 {100/self.delta:.1f}%",MINT),
                         ("双轮同载 · 14.4 V，静止时每轮",f"{self.max_torque:.2f} < 0.60 N·m",RED))
        ensure(self.samples==1003 and all(a["turns"]==n for a,n in zip(self.esc,(30,24,30,24))),"turn count")
        ensure(abs(self.delta-self.ref["pin"]["measured"]["ratio"])<.01,"support ratio")
        def left(*parts):
            return g.named(*(s+"_Left" for s in parts))
        self.motor=left(*BARE)
        self.cogs=left("Hip_Pinion","Hip_Driven_Pulley")
        self.teeth=left(*BELT)
        self.big=left("Hip_Driven_Pulley")
        self.small=left("Hip_Pinion")
        self.speed=self.motor|self.cogs|self.teeth
        self.train=left(*SUN,*PLANETS,"Knee_Annulus")
        self.gear=g.rows[g.lookup["Knee_Annulus_Left"]]["detail"]
        ensure(g.rows[g.lookup["Hip_Flange_Screws_Left"]]["solid_count"]==4,"fasteners")
        ensure(g.rows[g.lookup["Wheel_Hub_Stator_Core_Left"]]["detail"]["slots"]==12,"motor slots")
        self.sat=left(*PLANETS)
        self.star=left("Knee_Sun","Knee_Sun_Tip","Knee_Sun_Shaft")
        self.ties=left(*LINK)
        self.rod=left(*SPRING)
        self.coil=left("Knee_Coil")
        self.sleeve=left("Knee_Spring_Suspension")
        self.piston=left("Knee_Slider","Knee_Small_End_Bush")
        self.input=g.named(PIN)
        self.eye=left("Knee_Link_Input_Bush")
        self.boss=left("Knee_Link_Input_Spacer")
        self.screws=left("Hip_Flange_Screws")
        self.wheel=left(*ROLL)
        self.coils=left("Wheel_Hub_Motor_Core")
        self.outer=left("Wheel_Hub_Rotor_Cup","Wheel_Hub_Rotor_Return")
        self.magnets=left("Wheel_Hub_Rotor_Magnets")
        self.hubparts=left("Wheel_Hub_Seat_Screws","Wheel_Hub_Return_Screws")
        self.hero=self.speed|self.train|self.rod|self.ties|self.wheel
        self.shin=self.left&g.starts("Shin_")&g.body
        self.shield=self.left&g.starts("Thigh_")&g.body
        self.seat=left("Knee_Drive_Crank","Knee_Drive_Link")
        self.track_data()

    def track_data(self):
        def c(target,span,az=84.,el=8.,cx=.665,cy=.502,lens=83.):
            return Cam(tuple(target),span,az,el,cx,cy,lens)
        def pin(x,y,span,az,el):
            return c(self.pin+np.array([x,y,0.]),span,az,el,.67,.492,79.)
        self.track=((0.,HOME),(5.4,c((27,28,109),280,58,18)),(9.8,c((33,29,112),154,80,7)),
             (14.4,c((60,28,116),40,94,3)),(20.,c((60,28,116),51,119,18)),(24.,c((31,28,109),145,94,6)),
             (29.,c((28,28,109),164,89,1)),(35.8,c((29,28,109),162,77,13)),
             (39.8,c((57,28,116),58,53,21)),(45.,c((50,27,115),88,77,9)),
             (49.7,c((21,28,110),149,91,8)),(55.1,c((17,28,108),136,115,17)),
             (59.8,c((22,36,110),192,80,13)),(63.5,c((14,37,108),96,69,18)),
             (66.4,c((14,37,108),92,94,6)),(71.,c((-23,62,108),190,101,13)),
             (75.,c((-61,64,105),88,86,5)),(78.9,c((-59,64,101),117,64,14)),
             (83.8,c((-25,66,104),219,84,7)),(89.1,c((-24,66,94),174,104,1)),
             (96.,c((-23,65,89),154,80,-7)),(101.7,c((-24,66,96),190,66,4)),
             (108.,c((-20,66,91),149,88,7)),(115.,c((-23,65,98),196,112,16)),
             (120.8,c((-29,65,101),218,88,9)),(127.4,c((-20,64,105),196,74,16)),
             (131.4,c((6,60,116),113,42,21)),(135.1,pin(0,0,48,25,29)),
             (140.,pin(0,-.4,35,4,35)),(145.,pin(0,0,29,-14,41)),(151.3,pin(0,0,28,-7,51)),
             (157.,pin(0,0,28,4,53)),(165.,pin(0,0,28,4,53)),(170.6,pin(0,0,28,15,44)),
             (176.6,pin(0,0,32,26,32)),(181.6,c((-15,64,93),227,63,19)),
             (185.6,c((1,82,48),237,85,8)),(189.9,c((1,84,40),104,98,14)),
             (196.,c((1,84,40),124,126,21)),(204.,c((1,84,40),114,60,15)),
             (211.6,c((1,84,40),127,91,5)),(216.9,c((2,76,64),284,67,7)),
             (223.9,HOME))

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,az=54.-4.*ramp(t,0.,4.6),el=12.,span=505.,cx=.634),k)
        s.spotlight(self.hero,k,.32,.36,WARM)
        s.mark(self.speed,.78*k,WARM)
        s.mark(self.ties|self.rod,.76*k,ICE)
        s.mark(self.input,.86*k,HOT)

    def hero_graph(self,p,a):
        p.save(a,label="load")
        caption(p,363,"200 N · 轴向位置 / mm   横向位移 / μm",SOFT,sz=28)
        stroke_chart(p,455,self.g.fields,caption_y=745)
        caption(p,836,"加载区平均位移",SOFT,sz=27)
        caption(p,901,f"{self.defl[0]:.2f} → {self.defl[1]:.2f} μm",GOLD,sz=53)
        p.restore()


    def animate(self,s,t):
        a=self.arm
        g=s.g
        camera=gate(t,0.,224.,4.9)
        base=solve(t,(0.,1.),(4.8,.13),(8.,.0),(49.3,0.),(53.84,.14),(56.26,0.),(80.,0.),(84.,.083),(89.,0.),
                     (123.,0.),(177.32,0.),(182.,.12),(184.43,0.),(214.16,0.),(218.2,.16),(224.,1.))
        s.body(base,.63*camera)
        s.ground=1.-gate(t,5.,218.,3.9)
        s.focus(self.hero,gate(t,.15,7.4,3.42)*.89,accent=.25)
        s.focus(self.hero,gate(t,212.8,223.8,4.9)*.79,accent=.29)
        s.focus(self.shin,gate(t,180.,187.8,3.8)*.94,accent=.21,rgb=ICE,layer=1)
        h=solve(t,(0.,a.h0),(5.,a.h0),(9.,.44),(14.,.2),(19.,a.h0),(33.5,a.h0),(38.,.44),
                (43.,.11),(48.,.37),(54.,.52),(58.,a.h0))
        k=solve(t,(0.,a.k0),(57.,a.k0),(62.,.48),(65.,-.11),(68.75,.5),
                (71.3,.5),(73.6,self.endpoint[1][1]),(76.6,self.endpoint[2][1]),(80.,.46),
                (84.,.33),(87.3,-.45),(90.3,.5),(93.5,-.46),(96.8,.48),(102.,-.495),
                (107.,.39),(113.,-.71),(118.,.52),(123.,-.27),(127.85,a.k0))
        w=solve(t,(0.,0.),(182.,0.),(189.,2.),(200.,6.3),(211.,11.7),(217.,math.tau*2.))
        if t<64.:
            q=gate(t,2.2,63.,4.1)
            slide=gate(t,20.1,32.5,3.4)
            s.focus(self.speed,q,accent=.0)
            s.mark(self.teeth,.61*q,ORANGE)
            s.mark(self.small,.32*q,WARM)
            dim=gate(t,9.,21.8,3.1)
            if dim>0.:
                s.show(self.motor,1.-.9*dim,1)
                s.mark(self.small,.56*dim,WARM)
            hide=gate(t,18.8,34.8,2.1)
            if hide>0.:
                s.show(self.teeth,1.-hide,1)
                s.show(self.motor,(1.-dim*.9)*(1.-.76*hide),2)
                s.mark(self.big,.22*hide,ICE)
            alt=ramp(t,56.44,61.5)
            if alt>0.:
                s.show(self.speed,q*(1.-.95*alt),2)
            if 21.8<t<36.:
                s.overlay(self.tangent,s.cam,t)
            s.metrics["centre_mm"]=D.center-slide*(D.center-self.dist)
        if 55.8<t<185.:
            pg=gate(t,56.,72.,3.9)
            pt=solve(t,(56.,0.),(61.,.27),(66.,.51),(69.,.98),(78.,1.),(83.,.57),(90.,.1),
                     (114.,.14),(125.,.44),(131.,1.),(137.,.035),(142.,0.))
            ph=gate(t,61.,132.,5.)
            spring=gate(t,76.,135.,5.9)
            parts=self.train&~self.star&~self.sat
            s.focus(parts,pg*(1.-.62*gate(t,61.,68.6,2.4)),layer=1)
            s.focus(self.star,pg,accent=.76,rgb=WARM)
            s.focus(self.sat,pg,accent=.43,rgb=ICE)
            s.focus(self.ties,pt,accent=.23,rgb=ICE)
            s.focus(self.rod,spring,accent=.1)
            s.mark(self.ties&g.starts("Knee_Drive_Link"),.79*ph,WARM)
            if 81.<t<127.:
                temp=gate(t,81.,126.,3.)
                s.show(self.sleeve,spring*(1.-.89*temp),layer=1)
                s.mark(self.coil,.7*temp,WARM)
                s.mark(self.piston,.62*temp,ICE)
            if 126.<t<142.:
                screw=gate(t,126.,134.7,2.8)
                s.focus(self.screws,screw,accent=.51,rgb=WARM)
                boss=gate(t,129.7,141.8,2.75)
                s.show(self.boss,max(pt,boss),2)
                s.mark(self.boss,.71*boss,ICE)
                s.show(self.eye,max(pt,boss)*(1.-.97*gate(t,132.,142.,2.4)),2)
                s.show(self.seat,pt*(1.-boss*.76),1)
                s.mark(self.seat,.31,ICE)
            s.focus(self.input,gate(t,127.,154.,2.04),accent=.31)
            s.focus(self.input,gate(t,174.8,182.77,2.18),accent=.29)
            s.focus(self.ties&~self.input,gate(t,177.64,184.,2.8)*.92,accent=.38,rgb=ICE,layer=1)
            s.focus(self.rod,gate(t,177.,184.85,2.75)*.88,accent=.33)
            if 141.2<t<179.:
                self.analysis(s,t)
        if t>178.:
            show=gate(t,178.4,218.8,5.3)
            s.focus(self.wheel,show,accent=.13)
            k1=gate(t,184.5,214.,3.15)
            if k1>0.:
                s.show(self.outer,(1.-.88*k1)*show,2)
                s.show(self.hubparts,show*(1.-.77*k1),1)
                s.mark(self.magnets,.42*k1,ICE)
                s.mark(self.coils,.68*k1,WARM)
        if 1.e-6<t<223.8:
            frame=a.pose(s,h,k,spin=w)
            if 18.<t<35.:
                dx=math.sqrt(self.dist**2-D.axis[1]**2)-D.axis[0]
                s.shift(self.small|self.motor,(dx*slide,0.,0.))
            if 68.<t<84.5:
                pts=punched_centers(frame)
                s.pin(pts["output_seat"],a=gate(t,68.3,84.,1.7),c=MINT,r=15.)
                s.pin(pts["crank"],a=gate(t,68.3,84.,1.7),c=GOLD,r=14.)
            if 83.<t<104.:
                pts=punched_centers(frame)
                s.pin(pts["tip"],a=gate(t,84.,102.5,1.25),c=CYAN,r=15.)
                s.pin(pts["anchor"],a=gate(t,84.,102.5,1.25),c=GOLD,r=15.)
        s.overlay(self.angle_readout,t,k,h)

    def tangent(self,p,cam,t):
        a=gate(t,22.1,35.6,1.)
        gap=gate(t,20.1,32.5,3.4)
        r=D.large
        small=D.small
        middle=D.center-gap*(D.center-self.dist)
        z=D.axis[1]
        axis=(math.sqrt(middle**2-z*z),z)
        d=math.atan2(z,axis[0])
        beta=math.acos((r-small)/middle)
        point=lambda q:cam.project(self.origin+np.array([q[0],32.,q[1]]))
        core=point((0.,0.))
        pin=point(axis)
        p.save(a)
        for start,stop,radius,pt in ((d+beta,d+math.tau-beta,r,(0.,0.)),(d-beta,d+beta,small,axis)):
            curve=[point(K.add(pt,K.normal(x),radius)) for x in np.linspace(start,stop,150)]
            traced(p,curve,1.,GOLD,.95,3.45,False)
        for angle in (d-beta,d+beta):
            direction=K.normal(angle)
            p.line(*point(K.add((0,0),direction,r)),*point(K.add(axis,direction,small)),GOLD,.95,3.)
        p.line(*core,*pin,INK,.6,5.)
        p.line(*core,*pin,CYAN,1.,2.3)
        p.rings(*core,1.,CYAN)
        p.rings(*pin,1.,CYAN)
        p.restore()

    def analysis(self,s,t):
        enter=gate(t,141.2,179.,3.07)
        transition=ramp(t,159.3,162.9)
        out=gate(t,151.3,177.21,2.15)
        for mask,j in zip(self.fe,(0,1)):
            opacity=out*(1.-transition if j==0 else transition)
            s.show(mask,opacity,j+1)
            s.props[mask,2]=1.
            s.props[mask,0]=.56
            s.rough[mask,0]=.05
            s.rough[mask,1]=.55
        if out>.0:
            s.show(self.input,1.-out,0)
            s.mark(self.input,.31,WARM)
        s.metrics["pin_load_N"]=200.
        s.overlay(self.anchor_plot,s.cam,t,enter,transition)

    def anchor_plot(self,p,cam,t,k,m):
        T=self.pin_face
        def at(y,x=0.,z=0.):
            a,b=K.REST.input_pin
            return cam.project(map_points(T,np.array([a+x,y,b+z])))
        p.save(k)
        for y,r,a,c in ((9.11,1.49,1.,MINT),(12.75,1.86,m,CYAN)):
            line=[at(y,r*math.sin(q),r*math.cos(q)) for q in np.linspace(0.,math.tau,88)]
            p.path(line,INK,.54*a,5.)
            p.path(line,c,a,2.45)
            p.dot(*at(y),5.1,c,a)
        u=gate(t,145.1,174.25,1.35)
        for y in (15.9,17.4,18.9):
            arrow(p,at(y,-6.),at(y,-2.04),GOLD,u,2.72,13.)
        p.restore()

    def angle_readout(self,p,t,k,h):
        if 58.<t<69.:
            u=gate(t,60.,68.63,1.)
            d=gear_phase(k-K.STAND_KNEE)
            angle=math.degrees(d["knee_motor"])
            row(p,837,"电机相对角",f"{angle:+.1f}°",GOLD,u)
        if 101.<t<117.:
            u=gate(t,102.,116.7,.83)
            theta=math.degrees(k)
            index=int(np.argmin(abs(self.curve["angles"]-k)))
            x=144.+466.*(theta+45.)/110.
            y=468.+202.*(.14-self.curve["new"][index])/.69
            p.line(x,468.,x,670.,CYAN,.4*u,1.9)
            p.rings(x,y,u,CYAN,7.4)
            row(p,884,"当前膝角",f"{theta:+.1f}°",GOLD,u)

    def draw_mark(self,p,t):
        a=self.raw["marking"]
        z=self.e["marking"]["rect"]
        shift=ramp(t,2.25,5.84)
        region=[mix(v,b,shift) for v,b in zip((130,95,1000,578),(z[0]-41,z[1]-30,z[2]-z[0]+82,z[3]-z[1]+60))]
        crop(p,a,region,(80.,365.,575.,308.))
        row(p,716,"实拍带身",self.e["marking"]["legible"],GOLD,growth(t,4.1))
        row(p,784,"齿距",f"{D.pitch:.0f} mm",PAPER,growth(t,5.7))
        row(p,853,"节线长度",f"{D.loop:.0f} mm",PAPER,growth(t,7.4))
        p.note("kpopRC 拆机特写 · 沿带齿的节线算一圈，先锁定长度。")

    def draw_teeth(self,p,t):
        cx,cy=self.e["driver"]["center"]
        k=ramp(t,11.32,14.5)
        w=mix(642.,314.,k)
        scale,b=crop(p,self.raw["driver"],(cx-w/2.,cy-w*.321,w,w*.642),(80.,360.,551.,352.))
        xy=b+scale*[w/2,w*.321]
        f=scale[0]*53.
        u=growth(t,13.3)
        p.dot(*xy,f,CYAN,u*.78,2.4)
        dial(p,0.,xy,f+22,GOLD,ramp(t,14.,17.8))
        row(p,762,"扫描亮度周期","四档阈值",PAPER,growth(t,13.8))
        row(p,840,"共同主频",f"每圈 {D.n} 次",GOLD,growth(t,16.64))
        p.note("沿小轮同心圆取样，利用齿与槽交替出现的周期计数。")

    def draw_centres(self,p,t):
        u=gate(t,20.1,32.5,3.4)
        distance=D.center-u*(D.center-self.dist)
        path=K.pitch_perimeter(distance,D.large,D.small)
        p.code(80,371,"Python  /  kinematics.py",["mid = (hi + lo) / 2","pitch_perimeter(mid, r, v)",
               "self.center = (hi + lo) / 2"],2*ramp(t,27.7,32.1))
        caption(p,599,"两段直线 + 两段圆弧",SOFT,sz=28)
        row(p,674,"轴心距离",f"{distance:.3f} mm",GOLD)
        row(p,743,"当前节线路径",f"{path:.3f} mm")
        p.verdict(80,843,False,f"多出 {self.slack:.3f} mm 带长",gate(t,24.3,29.06,.81))
        flag(p,t,843,True,"带长与路径闭合",32.54)
        p.note("固定 16 齿和 88 齿，用二分法移动主动轮，直到总长为 210 mm。")

    def draw_pitch(self,p,t):
        p.code(80,365,"Python  /  TimingDrive",["self.teeth = int(round(length / pitch))",
            'raise ValueError("Non-integral belt")'],ramp(t,38.,39.7),sz=22)
        bad=1.-ramp(t,41.7,42.7)
        w=self.n["half_pitch_mm"]
        for i in range(11):
            x=85.+i*49
            c=tint(GOLD,RED,bad) if i==10 else CYAN
            p.path([(x,605),(x+7,580),(x+32,580),(x+39,605),(x+49,605)],c,1.,2.5)
        p.line(85+49.*(11.-bad*.5),562,85+49.*(11.-bad*.5),627,tint(MINT,RED,bad),1.,3.4)
        row(p,686,"缩短 1 mm",f"{w:.0f} / 2 = {w/2:.1f} 齿",RED)
        row(p,753,"恢复原长",f"{D.loop:.0f} / 2 = {D.teeth} 齿",MINT,growth(t,42.34))
        p.verdict(80,856,False,"非整数齿，构造器拒绝",gate(t,39.13,42.34,.56))
        flag(p,t,856,True,"105 齿逐齿跟随带轮",42.36)
        p.note("左图为齿距示意。209 mm 是故意注入的错误输入。")

    def draw_ambiguity(self,p,t):
        j=0 if t<51.23 else 1
        a=gate(t,46.03,51.23,.62) if j==0 else gate(t,51.23,58.,.64)
        im=self.raw["groove"+str(j)]
        p.save(a)
        crop(p,im,(0.,0.,im.width(),im.height()),(80.,353.,566.,260.))
        r=self.e["driven"][j]
        caption(p,632,f"kpopRC · {r['t']:.1f} s 局部齿槽投影偏差",SOFT,sz=25)
        for n,q,centre in ((88,722,D.center),(96,792,ALT.center)):
            mae=self.crease(j,n)
            row(p,q,f"{n} 齿",f"{centre:.3f} mm   /   {mae:.3f} px",CYAN if n==96 else GOLD)
        p.restore()
        caption(p,881,"选用 88 齿，原厂齿数仍待实测",PAPER,sz=31)
        p.note("两种轴距都能闭合。要定齿数，还缺完整齿圈或独立轴距。")

    def crease(self,j,n):
        return self.gear_fit[j][str(n)]["mae_px"]


    def draw_gear(self,p,t):
        z=self.gear
        caption(p,369,"两台电机分别驱动两个关节",SOFT,sz=29)
        row(p,457,"髋部带轮",f"{D.n} → {D.N} 齿    /    {D.ratio:.1f} 倍",GOLD)
        row(p,533,"膝部太阳轮",f"{z['sun_teeth']} 齿",GOLD,growth(t,60.3))
        row(p,604,"四颗行星轮",f"每颗 {z['planet_teeth']} 齿",CYAN,growth(t,61.83))
        row(p,672,"固定内齿圈",f"{z['annulus_teeth']} 齿",PAPER,growth(t,63.28))
        caption(p,754,f"减速比   1 + {z['annulus_teeth']} / {z['sun_teeth']}  =  {z['ratio']:.0f}",PAPER,growth(t,64.47),35)
        p.note("膝部内部齿轮按容纳空间重建。原厂减速结构尚未确认。")

    def draw_slip(self,p,t):
        caption(p,375,"旧片回放 · 销轴与孔中心的错位",SOFT,sz=28)
        for j,(sec,angle,err,new) in enumerate(self.endpoint):
            b=growth(t,69.1+j*2.35)
            y=450+j*79
            p.text(f"{sec:.2f} s",80,y,26,SOFT,"mono",a=b)
            p.text(f"{math.degrees(angle):+.1f}°",377,y,26,SOFT,"cn",a=b,align=1.)
            p.text(f"{err:.2f} mm",640,y,31,RED if j else PAPER,"cb",a=b,align=1.)
        p.line(80,678,645,678,STROKE,.52)
        caption(p,727,"旧推杆跟着大腿，孔眼却随小腿转。",PAPER,growth(t,74.9),30)
        caption(p,795,"改成两端销心共同决定连杆姿态。",CYAN,growth(t,77.43),29)
        count=self.orig["link_history"]["sides"]["Left"]["count"]
        flag(p,t,882,True,f"修正后每侧 {count:,} 个姿态闭合",79.82)
        p.note("右图为修正后的连杆。金圈与青圈各自跟住一端销轴。")

    def draw_sleeve(self,p,t):
        j=min(3,max(0,int((t-84.)/3.61)))
        anchor=84.+3.61*j
        q=self.frames[j]
        image=self.raw["stroke"+str(j)]
        p.save(gate(t,anchor,anchor+3.61 if j<3 else 101.,.52))
        scale,b=crop(p,image,(0.,0.,image.width(),image.height()),(80.,365.,580.,321.))
        for key,colour in (("outer_collar",GOLD),("small_eye",CYAN)):
            pt=np.asarray(q[key])*scale+b
            p.rings(*pt,1.,colour,11.)
        caption(p,718,f"kpopRC   /   {q['time']:.2f} s   ·   外筒肩与销眼",SOFT,sz=27)
        p.restore()
        caption(p,796,"四帧对齐膝轴，比较两点水平行程",PAPER,sz=30)
        row(p,875,"外筒肩 / 销眼",f"{self.ratio*100:.1f}%",GOLD,growth(t,96.15))
        p.note("外筒肩近乎静止。主要伸缩量交给内部滑杆。")

    def draw_spring(self,p,t):
        caption(p,375,"膝角 / °      弹簧力矩 / N·m",SOFT,sz=28)
        c=unit_chart(p,468,202,(-45,65),(-.55,.14),[-45,-20,0,25,45,65],[-.5,-.25,0],x=144,width=466)
        x=np.degrees(self.curve["angles"])
        for name,col,start in (("old",RED,101.4),("reference",GOLD,102.56),("new",CYAN,108.8)):
            c.trace(x,self.curve[name],col,k=ramp(t,start,start+2.78),weight=3.1)
        c.legend([("旧件",RED),("公开模型",GOLD),("重建",CYAN)],742,24)
        old=self.n["old_spring"]["max_error_Nm"]
        z=ramp(t,108.5,109.5)
        caption(p,813,f"最大偏差   {old:.3f} → {self.approx:.3f} N·m",MINT,z,31)
        caption(p,813,"线径、预压和摇臂一起调整",PAPER,1.-ramp(t,107.42,108.43),29)
        p.note("线径 1.08 → 0.92 mm，预压 1.30 → 6.47 mm。均为重建参数。")

    def draw_energy(self,p,t):
        p.code(80,381,"Python  /  engineering_cases.py",
               ["h = 1e-6","K.closure(t - h).spring_Nmm","K.closure(t + h).spring_Nmm"],ramp(t,117.3,120.6)*2.)
        caption(p,619,"势能随角度的负斜率应等于力矩",PAPER,sz=31)
        flip=self.n["reversed_spring"]["max_error_Nm"]
        p.verdict(80,700,False,f"反向后偏差 {flip:.3f} N·m",growth(t,120.63))
        p.verdict(80,792,True,f"正向偏差 {self.approx:.3f} N·m",growth(t,123.12))
        caption(p,886,f"目标曲线取自 Open-Beni，共 {self.samples:,} 个角度",CYAN,growth(t,123.63),26)
        p.note("在内部采样点独立求导，与机构计算的力矩相差不到十亿分之一 N·m。")

    def draw_pilot(self,p,t):
        dia,bore=self.rib
        caption(p,374,"髋部法兰的四颗 M2.5 螺钉",PAPER,sz=31)
        caption(p,433,"避开曲柄扫掠区，锁紧力矩待实测",SOFT,sz=27)
        p.line(80,529,650,529,STROKE,.5)
        caption(p,585,"连杆输入销 · M3 尾端锁紧",PAPER,growth(t,130.7),32)
        row(p,680,"定位段直径",f"{dia:.3f} mm",GOLD,growth(t,132.5))
        row(p,747,"凸台孔径",f"{bore:.3f} mm",CYAN,growth(t,134.1))
        row(p,821,"名义单边间隙",f"{(bore-dia)*.5:.3f} mm",MINT,growth(t,135.87))
        p.note("加定位段是为了分担横向载荷。实际能否贴合，还要看配合公差。")

    def draw_mesh(self,p,t):
        lo,hi=self.field
        p.code(80,365,"CalculiX  /  C3D10",["ccx -i loose","ccx -i piloted"],growth(t,144.4))
        row(p,552,"节点",f"{lo['nodes']:,} 个",PAPER)
        row(p,619,"十节点四面体",f"{lo['cells']:,} 个",PAPER)
        row(p,685,"环带横向合力","200 N",GOLD,growth(t,145.))
        row(p,757,"仅固定尾端",f"{lo['fixed']:,} 个节点",MINT,growth(t,146.2))
        row(p,828,"加定位段约束",f"{hi['fixed']:,} 个节点",CYAN,growth(t,147.6))
        p.note("热图只放在这根销上。两次线性静力求解使用同一张网格。")

    def draw_stress(self,p,t):
        a=1.-ramp(t,158.9,160.35)
        b=growth(t,162.01,1.28)
        caption(p,370,"等效应力 / MPa  ·  相同色标",SOFT,sz=28)
        speed_band(p,89,442,532)
        for x,num in ((89,"0"),(355,"120"),(620,"≥ 240")):
            p.text(num,x,478,25,SOFT,align=0. if x==89 else .5 if x==355 else 1.)
        for j,(preset,alpha,c) in enumerate((("只固定尾端",a,RED),("定位段也贴合",b,CYAN))):
            f=self.field[j]
            p.save(alpha)
            caption(p,578,preset,c,sz=38)
            row(p,675,"体积第 99 百分位",f"{f['stress_p99_MPa']:.1f} MPa",c)
            row(p,743,"局部峰值",f"{f['stress_peak_MPa']:.1f} MPa",PAPER)
            p.restore()
        caption(p,583,"同一载荷，改变支撑",GOLD,gate(t,160.1,162.49,.56),33)
        caption(p,843,"色标上限为 240 MPa，峰值单独列出",SOFT,sz=28)
        p.note("表面显示相邻单元的体积加权平均值。数值读自积分点。")

    def draw_response(self,p,t):
        caption(p,371,"轴向位置 / mm      横向位移 / μm",SOFT,sz=28)
        stroke_chart(p,458,self.g.fields,1.,ramp(t,171.57,174.16),741)
        caption(p,825,f"加载区   {self.defl[0]:.2f} → {self.defl[1]:.2f} μm",GOLD,growth(t,174.48),35)
        caption(p,893,f"原位移是贴合后的 {self.delta:.2f} 倍",MINT,growth(t,176.41),30)
        p.note("曲线为每 0.5 mm 截段节点的均值。加载区单独对受力环带取平均。")

    def draw_wheel(self,p,t):
        caption(p,371,"沿小腿下到轮毂",SOFT,sz=29)
        row(p,466,"定子铁芯","12 槽",PAPER,growth(t,184.28))
        row(p,539,"早期线圈","30 匝",GOLD,growth(t,185.65))
        row(p,614,"旧驱动级","峰值相电流 8 A",PAPER,growth(t,186.95))
        row(p,690,"轮端参考上限",f"{self.report['motor_limit_Nm']:.2f} N·m",CYAN,growth(t,188.24))
        flag(p,t,794,False,f"乐观估计也只有 {self.report['best_8A_stall_Nm']:.2f} N·m",189.41)
        caption(p,895,"静止、0.95 T 假设，尚未扣掉整机压降",SOFT,growth(t,189.77),25)
        p.note("0.60 N·m 取自 Open-Beni。重建绕组仍需台架测量。")

    def draw_limits(self,p,t):
        caption(p,364,"转速 / rad/s    每轮可用力矩 / N·m",SOFT,sz=28)
        colors=(RED,FAINT,GOLD,CYAN)
        starts=(194.4,197.9,201.1,204.35)
        runs=[ramp(t,b,b+2.56) for b in starts]
        side(p,self.speeds,self.esc,colors,runs)
        for i,(v,clr,k) in enumerate(zip(self.esc,colors,runs)):
            y=738+i*41
            p.line(80,y+11,101,y+11,clr,k,3.)
            p.text(f"{v['turns']} 匝  ·  "+("集成驱动" if i<2 else "外置功率管"),120,y,25,clr,a=k,width=275)
            p.text(f"静止 {v['envelope_Nm'][0]:.3f}",640,y,25,clr,"cn",align=1.,a=k)
        p.note("双轮同载 · 14.4 V、0.75 T、铜温 80 °C、辅助功耗 10 W、整包上限 15 A。")

    def draw_limits_end(self,p,t):
        caption(p,366,"双轮同载 · 24 匝和外置功率管",SOFT,sz=30)
        row(p,466,"静止",f"{self.max_torque:.3f} N·m",GOLD)
        row(p,537,"160 rad/s",f"{self.esc[3]['envelope_Nm'][-1]:.3f} N·m",CYAN)
        flag(p,t,656,False,"仍未达到每轮 0.60 N·m",215.38)
        caption(p,759,"低速受整包电流限制",PAPER,growth(t,216.76),30)
        caption(p,824,"高速受电压余量限制",PAPER,growth(t,218.11),30)
        p.note("还缺实际磁场、温升和电池脉冲数据。这里给出的是模型边界。")
