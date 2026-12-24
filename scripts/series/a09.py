from __future__ import annotations
import skia as sk
from scipy.interpolate import PchipInterpolator
from chapters import *
from stunt import Travel
import leap_data as J


def clip3(p):
    p.save()
    p.canvas.clipRect(sk.Rect.MakeXYWH(702.,39.,1199.,990.))


def mark(p,xy,c,k,r=12.):
    p.dot(*xy,r+1.4,INK,k*.55)
    p.dot(*xy,r,c,k,2.5)
    p.dot(*xy,4.,c,k)


def segment(p,cam,start,end,k,c=CYAN,width=2.4):
    a,b=cam.project([start,end])
    p.line(*a,*b,INK,k*.61,width+2.)
    p.line(*a,*b,c,k,width)


def post(p,cam,x,y,z,top,k,c,offset=15.):
    segment(p,cam,[x,y,z],[x,y,top],k,c)
    for q in (z,top):
        segment(p,cam,[x-offset,y,q],[x+offset,y,q],k,c)
        mark(p,cam.project([x,y,q]),c,k,6.)


def ground_scale(p,cam,dx,alpha):
    if alpha<.005:
        return
    clip3(p)
    dist=25.
    i0=math.floor(dx/dist)
    ticks=np.arange(i0-26,i0+28)
    xyz=np.c_[ticks*dist-dx,np.full(len(ticks),-122.),np.full(len(ticks),.6)]
    toe=xyz.copy()
    toe[:,1]+=np.where(ticks%4==0,-17.,-6.)
    for j,(a,b) in enumerate(zip(cam.project(xyz),cam.project(toe))):
        k=clip(1.-(abs(xyz[j,0])/630.)**2)*alpha
        c=SOFT if ticks[j]%4 else GOLD
        p.line(*a,*b,c,k*.72,2.3)
    segment(p,cam,xyz[0],xyz[-1],alpha*.42,SOFT,1.9)
    p.restore()


def path_draw(p,cam,q,clock,cm,wheel,projected_x,show,legs,force,instant):
    clip3(p)
    idx=q.at(clock)
    if max(legs,force)>.0001:
        h,k,foot=instant
        for a,b in zip((h,k),(k,foot)):
            segment(p,cam,a,b,legs,CYAN,3.1)
        for a,c in zip(instant,(CYAN,GOLD,MINT)):
            mark(p,cam.project(a),c,legs,14.)
        touch=foot-[0.,0.,40.]
        fx,fz=q.contact[:2,idx]
        if fz>.02 and force>.001:
            v=np.array([fx,0.,fz])
            xy=cam.project([touch,touch+v*1.45])
            arrow(p,*xy,GOLD,force,5.,19.)
            mark(p,xy[0],GOLD,force,9.)
    if show>.001:
        last=min(q.high,max(q.low+1,idx))
        ix=np.unique(np.r_[np.arange(q.low,last,4),last])
        track=q.cm[:,ix]*1000.
        xy=np.c_[track[0]-projected_x,np.zeros(len(ix)),track[1]]
        lower=np.c_[q.q[0,ix]*1000.-projected_x,np.full(len(ix),-96.6),q.q[1,ix]*1000.-40.]
        for trace,c in ((xy,CYAN),(lower,GOLD)):
            dots=cam.project(trace)
            p.path(dots,INK,.81*show,5.)
            p.path(dots,c,.83*show,2.82)
            for pt in dots[::18]:
                p.dot(*pt,3.74,c,.84*show)
        mark(p,cam.project(cm),CYAN,show,15.)
        mark(p,cam.project(wheel),GOLD,show,10.)
    p.restore()


def dimension(p,cam,z,h,a,b):
    clip3(p)
    if a>.001:
        post(p,cam,-154.,-96.6,0.,z,a,GOLD)
        segment(p,cam,[-154.,-96.6,z],[0.,-96.6,z],a*.54,GOLD,1.6)
    if b>.001:
        post(p,cam,143.,0.,h[0],h[1],b,CYAN)
        segment(p,cam,[143.,0.,h[1]],[0.,0.,h[1]],b*.72,CYAN,1.7)
    p.restore()


def read_scale(p,times,current,c,k,alpha=1.):
    q=unit_chart(p,505,195,(-375.,820.),(0.,33.),[-300.,0.,300.,600.,800.],[0.,8.,15.,24.,32.])
    q.limit(15.)
    q.trace(times,current,c,k,alpha,3.35,area=True)
    return q


def logchart(p,v,k,top=475.):
    end=len(v)-1
    marks=[0,round(end*.25),round(end*.5),round(end*.75),end]
    chart=Chart(p,158,top,467,206,(0,end),(-10.,2.))
    chart.axes(ticks(marks),[(1.,"10"),(-2.,"0.01"),(-5.,"1e−5"),(-8.,"1e−8")])
    chart.trace(np.arange(end+1),np.log10(v[:,0]),CYAN,k,1.,2.4)
    return int(round(k*end))


def temperatures(p,grid,temp,cells,k,i,j):
    x,y=154.,501.
    dx,dy=45.,34.
    for u,row0 in enumerate(grid):
        for v,z in enumerate(row0):
            u0=x+dx*v
            v0=y+dy*(8-u)
            c=tint((14,77,97),CYAN,clip((z-13.28)/1.84)) if z<=15. else RED
            a=ramp(k*11.,u*.97+v*.25,u*.97+v*.25+1.)
            p.rect(u0,v0,dx-3,dy-3,c,a,2.3)
            if z>15.:
                p.dot(u0+21.,v0+15.,5.2,INK,a)
    for u in range(0,9,2):
        p.text(f"{temp[u]:.0f}",x-14,y+(8-u)*dy+5,22,SOFT,"mono",align=1.)
        p.text(f"{cells[u]*1000:.0f}",x+dx*u+21.,y+9*dy+9.,22,SOFT,"mono",align=.5)
    p.text("°C",97.,453.,24,SOFT,"mono")
    p.text("mΩ",576.,816.,24,SOFT,"mono")
    p.rect(x+j*dx-3.,y+(8-i)*dy-3.,dx+3.,dy+3.,WHITE,1.,2.5,3.)

class Film(Sequence):
    key="A09"
    name="jump-envelope"
    opener=("Before *liftoff","起跳动力学与供电")
    closing=("The *margin","下一跳，留多少余量")
    runtime=310.
    chapters=((0.,"leap","Watch *the wheels","跳起的 25 cm 量哪里？"),
              (11.,"timing","Four *frames","四帧，蹬伸结束"),
              (23.,"peaks","Two *crests","轮底和镜头错开两帧"),
              (35.,"pose","Six *coordinates","每一帧，只解六个量？"),
              (48.,"mass","Every *gram","从零件算回整机"),
              (61.,"force","On *the ground","地面对轮子做了什么？"),
              (74.,"ballistic","Free *flight","离地后，支撑力得归零"),
              (87.,"solve","Set *the target","给定高度，让它找动作"),
              (101.,"check","Between *nodes","再查两个节点中间"),
              (114.,"energy","Launch *energy","3.42 焦耳从哪里来？"),
              (127.,"reach","Tuck *the legs","多出来的高度靠收腿"),
              (141.,"land","Catch *the fall","落地的力更大"),
              (154.,"shaft","From *torque","从三根轴追到电机"),
              (168.,"load","At *the peak","最费电在离地之前"),
              (182.,"conditions","Equal *conditions","先把两次跳跃拉齐"),
              (195.,"battery","The *pulse","25 cm 要多大电流？"),
              (209.,"fail","Solver *succeeded","求解成功，也要退回"),
              (222.,"lessons","Before *this build","此前两次栽在哪儿？"),
              (235.,"replay","Try *twenty","把目标降到 20 cm"),
              (249.,"sweep","A warmer *motor","同时改变温度和内阻"),
              (264.,"cell","Less *charge","再把开路电压降低"),
              (277.,"comparison","Both *paths","两条轨迹，同一起点"),
              (296.,"limits","After *the jump","还缺一次实物对照"))
    stops=tuple(sorted(set([u+.2 for u in range(0,310,3)]+[4.65,5.51,6.1,9.1,10.52,16.5,18.,24.4,
        29.55,30.8,35.9,66.,69.7,74.4,85.1,108.4,110.2,120.5,127.2,131.1,138.7,144.5,148.,150.,154.,
        169.,171.8,199.,201.4,214.,217.4,229.,235.5,241.1,244.,251.9,259.,267.,282.5,286.6,291.6,297.8,309.6])))
    veils=((0.,0.),(3.,.27),(36.,.26),(44.,.5),(52.,.89),(59.,.59),(63.,.3),(92.,.36),
           (103.,.39),(121.,.29),(146.,.19),(157.,.74),(183.,.86),(197.,.35),(211.,.31),(228.,.47),
           (238.,.34),(253.,.77),(271.,.7),(278.,.1),(299.,.2),(309.,0.))
    audio=((1.2,"wheel"),(3.1,"spring"),(4.3,"rise"),(6.1,"air"),(9.4,"thud"),
        (11.7,"focus"),(15.1,"row"),(18.3,"spring"),(20.9,"row"),(23.8,"pulse"),(26.1,"air"),
        (29.1,"row"),(31.2,"contact"),(33.7,"thud"),(36.2,"focus"),(38.2,"wheel"),(40.3,"row"),
        (43.2,"servo"),(46.1,"tap"),(49.1,"glass"),(52.7,"row"),(55.4,"pulse"),(58.8,"row"),
        (62.1,"seat"),(64.6,"contact"),(67.9,"spring"),(71.7,"tap"),(74.8,"rise"),(77.4,"row"),
        (80.3,"glass"),(83.8,"ok"),(85.7,"thud"),(88.4,"tap"),(91.1,"servo"),(94.1,"row"),
        (98.4,"ok"),(102.3,"pulse"),(105.2,"row"),(108.6,"glass"),(111.6,"row"),(115.2,"seat"),
        (118.8,"spring"),(121.1,"rise"),(124.4,"row"),(127.5,"servo"),(129.9,"glass"),(132.9,"air"),
        (136.2,"row"),(139.2,"pulse"),(142.5,"air"),(146.5,"thud"),(149.5,"spring"),(152.5,"wheel"),
        (155.3,"servo"),(158.4,"pulse"),(161.7,"row"),(165.4,"contact"),(168.7,"focus"),(172.2,"tap"),
        (175.2,"row"),(178.5,"pulse"),(182.9,"glass"),(185.6,"row"),(188.3,"row"),(191.7,"seat"),
        (195.7,"pulse"),(199.5,"rise"),(203.7,"fail"),(206.4,"wheel"),(210.1,"tap"),(213.5,"ok"),
        (216.8,"row"),(219.5,"fail"),(222.8,"servo"),(226.2,"fail"),(229.7,"row"),(232.2,"fail"),
        (235.8,"wheel"),(239.5,"spring"),(241.8,"rise"),(245.7,"thud"),(247.7,"ok"),(249.9,"glass"),
        (253.2,"row"),(256.2,"pulse"),(259.5,"fail"),(262.1,"tap"),(265.,"glass"),(268.2,"row"),
        (272.5,"fail"),(275.5,"wheel"),(278.5,"servo"),(281.9,"spring"),(284.7,"rise"),(287.9,"row"),
        (290.6,"thud"),(291.6,"thud"),(294.3,"wheel"),(297.4,"focus"),(300.1,"row"),(303.1,"row"),(306.6,"seat"))
    track=((0.,HOME),(2.8,Cam((11.,0.,109.),549.,-13.,10.,.664)),(5.7,Cam((10.,0.,180.),825.,-54.,9.,.687)),
      (8.1,Cam((6.,0.,196.),861.,-100.,5.,.695)),(11.6,Cam((5.,0.,108.),570.,-63.,8.,.67)),
      (15.,Cam((1.,0.,96.),471.,-40.,12.,.679)),(18.7,Cam((1.,0.,76.),394.,-16.,9.,.681)),
      (22.1,Cam((1.,0.,138.),606.,-22.,5.,.681)),(25.7,Cam((1.,0.,253.),776.,-36.,8.,.68)),
      (29.7,Cam((1.,0.,300.),592.,-92.,9.,.681)),(32.6,Cam((1.,0.,196.),851.,-109.,13.,.682)),
      (36.5,Cam((8.,0.,107.),514.,-66.,11.,.682)),(40.5,Cam((0.,-39.,78.),368.,-81.,14.,.69)),
      (45.,Cam((-8.,-39.,69.),345.,-115.,6.,.681)),(49.,Cam((0.,0.,112.),507.,-73.,7.,.679)),
      (53.,Cam((1.,0.,116.),456.,-32.,23.,.671)),(57.5,Cam((7.,0.,116.),467.,-2.,26.,.673)),
      (61.8,Cam((1.,0.,93.),480.,-55.,14.,.676)),(66.4,Cam((0.,-30.,72.),358.,-89.,7.,.684)),
      (71.8,Cam((0.,-22.,107.),476.,-108.,5.,.685)),(75.9,Cam((8.,0.,191.),771.,-89.,4.,.689)),
      (80.4,Cam((11.,0.,224.),870.,-61.,11.,.679)),(84.3,Cam((2.,0.,197.),835.,-36.,8.,.679)),
      (87.8,Cam((5.,0.,108.),543.,-48.,11.,.669)),(92.4,Cam((0.,-10.,83.),442.,-71.,14.,.674)),
      (97.3,Cam((0.,-12.,91.),471.,-100.,14.,.679)),(102.,Cam((0.,0.,127.),576.,-122.,22.,.68)),
      (106.,Cam((3.,0.,191.),804.,-94.,6.,.684)),(110.5,Cam((0.,0.,195.),847.,-69.,4.,.679)),
      (114.2,Cam((1.,0.,103.),527.,-42.,11.,.678)),(118.6,Cam((2.,0.,90.),441.,-79.,7.,.685)),
      (123.,Cam((2.,0.,146.),606.,-96.,6.,.686)),(128.2,Cam((-20.,0.,220.),906.,-89.,3.,.683)),
      (133.,Cam((-18.,0.,222.),907.,-90.,2.,.687)),(138.1,Cam((0.,0.,222.),895.,-87.,3.,.681)),
      (142.9,Cam((0.,0.,232.),829.,-54.,8.,.681)),(146.8,Cam((4.,0.,113.),548.,-21.,11.,.67)),
      (151.3,Cam((11.,0.,101.),473.,-35.,14.,.678)),(155.2,Cam((-5.,-16.,88.),463.,-68.,16.,.681)),
      (159.6,Cam((-21.,-72.,61.),263.,-86.,7.,.676)),(163.3,Cam((-20.,-48.,77.),231.,-115.,10.,.682)),
      (167.6,Cam((11.,-16.,93.),254.,-81.,19.,.677)),(171.9,Cam((23.,-19.,69.),235.,-64.,22.,.687)),
      (176.5,Cam((13.,-16.,60.),189.,-99.,18.,.681)),(181.,Cam((1.,0.,74.),322.,-143.,19.,.686)),
      (185.6,Cam((-35.,0.,64.),245.,-192.,11.,.674)),(190.4,Cam((-58.,0.,65.),162.,-213.,8.,.677)),
      (195.,Cam((-53.,0.,66.),171.,-177.,26.,.677)),(199.5,Cam((-38.,0.,79.),275.,-147.,18.,.677)),
      (203.5,Cam((1.,0.,112.),585.,-109.,10.,.685)),(206.,Cam((1.,0.,215.),902.,-94.,4.,.683)),(209.15,Cam((1.,0.,106.),557.,-86.,7.,.683)),
      (213.7,Cam((2.,0.,201.),853.,-59.,11.,.682)),(218.1,Cam((0.,0.,222.),872.,-17.,10.,.677)),
      (222.4,Cam((7.,0.,112.),529.,-32.,12.,.677)),(226.1,Cam((8.,-53.,75.),354.,-77.,13.,.675)),
      (231.4,Cam((1.,-45.,84.),394.,-112.,11.,.675)),(235.1,Cam((2.,0.,104.),506.,-147.,14.,.673)),
      (239.4,Cam((2.,0.,116.),538.,-110.,7.,.683)),(243.5,Cam((0.,0.,201.),831.,-67.,6.,.683)),
      (247.9,Cam((0.,0.,125.),578.,-28.,9.,.677)),(251.9,Cam((1.,0.,90.),424.,-70.,18.,.675)),
      (255.5,Cam((10.,-21.,66.),217.,-99.,11.,.681)),(259.5,Cam((-8.,-9.,64.),299.,-134.,22.,.685)),
      (264.2,Cam((-43.,0.,62.),243.,-174.,2.,.677)),(268.7,Cam((-56.,0.,64.),201.,-207.,6.,.681)),
      (273.45,Cam((0.,0.,204.),803.,-151.,9.,.68)),(278.1,Cam((0.,0.,137.),774.,-99.,11.,.672)),
      (282.,Cam((1.,0.,151.),875.,-84.,7.,.676)),(286.,Cam((4.,0.,214.),1019.,-93.,5.,.68)),
      (290.8,Cam((6.,0.,202.),995.,-94.,7.,.675)),(294.8,Cam((2.,0.,113.),819.,-69.,13.,.671)),
      (299.4,Cam((11.,0.,104.),504.,-32.,24.,.679)),(305.,Cam((9.,0.,123.),495.,12.,16.,.666)),(310.,HOME))

    @staticmethod
    def register(g):
        from exhibits import Inserts
        copies=Inserts(g)
        g.original=np.flatnonzero(g.body&g.std)
        start=g.n
        for i in g.original:
            src=g.names[i]
            u,v=g.vertex_span[i]
            n,_,j,_,_=g.commands[i]
            coords=g.v[u:v]
            idx=g.index[j:j+n]-np.uint32(u)
            copies.add("Twin_"+src,src,coords[:,:3],idx,np.eye(4),normals=coords[:,3:6])
        copies.apply()
        g.copy=np.arange(start,g.n)
        for i,j in zip(g.original,g.copy,strict=True):
            u,v=g.vertex_span[i]
            a,b=g.vertex_span[j]
            g.v[a:b,6:8]=g.v[u:v,6:8]
        ensure(np.max(abs(g.centers[g.copy]-g.centers[g.original]))<.005,"twin instance")

    def prepare(self):
        g=self.g
        self.sources=J.files()
        self.receipt=J.connect(g,self.ref["jump"]["measured"])
        self.rig=Travel(g)
        self.high=h=g.high
        self.low=l=g.low
        self.main=self.std&g.body
        self.axles=g.starts("Hip_Drive_Winding","Hip_Rotor_Magnets","Hip_Drive_Shaft","Knee_Motor_Copper","Knee_Motor_Rotor",
            "Wheel_Hub_Motor_Core","Wheel_Hub_Rotor_Cup","Knee_Planet_","Hip_Pinion","Hip_Pulley","Hip_Timing_Belt")
        self.copper=g.starts("Hip_Drive_Winding","Knee_Motor_Copper","Wheel_Hub_Motor_Core")
        self.axes=["Hip_Drive_Winding_Right","Knee_Motor_Copper_Stator_Right","Wheel_Hub_Motor_Core_Right"]
        self.shell=self.main&~(self.pack|self.axles)
        self.cartridges=g.starts("Cell_","BMS_","Battery_9Pin","Conn_Battery_9","Pack_Foil")
        self.cans=g.starts("Cell_")
        self.mains=g.starts("Cell_1_Tab","Cell_2_Tab","Cell_3_Tab","Cell_4_Tab","Cell_1_Top","Cell_2_Top","Cell_3_Top","Cell_4_Top")
        self.tire=self.rig.tires[0]&self.main
        self.lower=(self.left|self.right)&self.main&~self.tire
        self.roller=g.starts("Wheel_Index_Dot","Wheel_Standard_Index")
        self.stripe=g.starts("Thigh_Hip_Inlay","Knee_Hinge_Shaft","Shin_Metal_Link")
        self.energy=h.ref["vertical_J"]
        self.force=h.contact[1].max()
        self.temp_peak=g.grid["amps"]
        self.cycles=[]
        self.scripts(h,l)
        from leap_framing import Framing
        self.compose=Framing(self)
        self.receipt["crest_margin_px"]=[self.compose.before,self.compose.after]
        self.marks=PchipInterpolator([11.6,15.15,17.7,20.1,24.82,28.67,32.1,33.6,34.64],[4533,4535,4541,4545,4556,4558,4570,4573,4585])
        self.conclusion=(("轮底离地  /  重心相对起跳的最高增量",f"{h.wheel.max():.0f} cm   /   {h.lift.max():.2f} cm",GOLD),
            ("20 cm 与 25 cm  /  同工况峰值电流",f"{l.amps.max():.2f} A   /   {h.amps.max():.2f} A",CYAN),
            ("尚待实物确认","脉冲放电、温升和接地摩擦",PAPER))
        ensure(self.copper.sum()==6 and self.mains.any() and self.tire.any(),"motor and energy topology")

    def scripts(self,h,l):
        def play(data,*times):
            ticks,v=map(np.array,zip(*times))
            curve=PchipInterpolator(ticks,v)
            ensure(np.all(np.diff(v)>=0.) and v[0]==0. and v[-1]==data.finish,"forward replay")
            self.cycles.append((ticks[0],ticks[-1],data,curve))
        play(h,(0.,0.),(1.9,0.),(3.66,h.crouch),(4.2,h.start),(5.4,h.apex),(8.35,h.apex),(9.65,h.end),(10.9,h.finish))
        play(h,(11.9,0.),(12.7,0.),(15.15,h.crouch-.105),(17.7,h.crouch),(20.1,h.start),(24.82,h.apex),
             (28.67,h.apex),(32.1,h.end),(33.6,h.end+.078),(34.64,h.finish))
        play(h,(35.8,0.),(37.4,0.),(41.,.17),(45.2,h.crouch),(51.,h.crouch),(57.,h.crouch),
             (64.,h.crouch),(68.55,h.start-.04105),(72.95,h.start),(76.,h.start+.069),(80.1,h.apex),
             (82.6,h.apex),(85.5,h.end),(86.85,h.finish))
        play(h,(88.,0.),(89.5,0.),(93.4,h.crouch),(99.,h.crouch),(102.5,h.start),(105.87,h.apex),(107.95,h.apex),
             (111.2,h.end),(113.,h.finish))
        play(h,(114.25,0.),(115.2,0.),(118.5,h.crouch),(120.6,h.start),(122.5,h.start),(125.8,h.start+.087),
             (130.7,h.apex),(140.6,h.apex),(144.,h.end-.083),(145.8,h.end),(146.55,h.impact),(148.2,h.impact+.049),(152.8,h.finish))
        play(h,(154.3,0.),(155.5,0.),(160.8,.178),(165.4,h.crouch-.038),(169.8,h.peak),(202.4,h.peak),(204.2,h.start),
             (206.,h.apex),(207.85,h.end),(209.05,h.finish))
        f=self.g.failure
        play(f,(210.1,0.),(210.65,0.),(212.45,f.start),(214.6,f.apex),(217.15,f.apex),(219.7,f.end),(221.48,f.finish))
        play(l,(222.5,0.),(227.,0.),(231.,0.),(237.,0.),(239.8,l.crouch),(241.,l.start),(243.15,l.apex),
             (244.8,l.apex),(246.,l.end),(248.32,l.finish))
        play(l,(249.25,0.),(250.1,0.),(254.2,l.peak),(269.,l.peak),(271.6,l.start),(273.5,l.apex),
             (275.2,l.end),(276.7,l.finish))
        play(h,(277.6,0.),(279.,0.),(282.4,h.crouch),(284.42,h.start),(287.2,h.apex),(288.4,h.apex),
             (290.6,l.end),(291.5,h.end),(294.9,h.finish),(299.,h.finish))
        for i in range(1,len(self.cycles)):
            ensure(self.cycles[i-1][1]<self.cycles[i][0],"end overlap")

    def phase(self,t):
        for i,(lo,hi,d,c) in enumerate(self.cycles):
            if lo<=t<=hi:
                x=float(np.clip(c(t),0.,d.finish))
                return d,x,d.value(x)
            if t<lo:
                left=self.cycles[i-1]
                k=ramp(t,left[1],lo)
                u=left[2].value(left[2].finish)
                v=d.value(0.)
                v[5]=(math.floor(u[5]/math.tau))*math.tau
                return d,0.,u*(1.-k)+v*k
        d=self.high
        q=d.value(d.finish)
        q[5]+=math.tau*math.ceil(-q[5]/math.tau)
        return d,d.finish,q*(1.-ramp(t,299.,304.))+self.rig.idle*ramp(t,299.,304.)

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,span=503.,az=35.-9.*ramp(t,0.,3.25),el=14.,cx=.617),k)
        s.body(1.-.119*k,.64*k)
        s.show(self.lower|self.tire,1.,0)
        s.mark(self.lower,.37*k,WARM)
        s.mark(self.stripe|self.roller,.88*k,ICE)
        for key in ("Knee_Hinge_Shaft_Left","Wheel_Standard_Index_Left"):
            s.pin(s.fix(key),a=k,r=15.,c=GOLD)

    def hero_graph(self,p,a):
        p.save(a,label="hero")
        h,l=self.high,self.low
        caption(p,397,"同工况峰值电流  /  A",SOFT,1.,29)
        q=read_scale(p,h.since,h.amps,GOLD,1.)
        q.trace(l.since,l.amps,CYAN,1.,1.,3.6)
        row(p,782,"轮底 25 cm",f"{h.amps.max():.2f} A",GOLD)
        row(p,847,"轮底 20 cm",f"{l.amps.max():.2f} A",CYAN)
        caption(p,920,"横轴为离地前后毫秒数，虚线为 15 A 比较线。",SOFT,1.,23)
        p.restore()

    def animate(self,s,t):
        g=self.g
        h=self.high
        s.limit=.467
        s.cam=self.compose.move(s.cam,t)
        d,x,q=self.phase(t)
        w=gate(t,275.95,296.1,3.1)
        start=ramp(t,0.,1.76)
        if t<1.9:
            q=self.rig.idle*(1.-start)+q*start
        select=gate(t,34.9,48.8,3.1)+gate(t,61.,74.8,2.9)
        shell=gate(t,48.6,61.,4.6)
        wheel=gate(t,.5,10.1,2.)+gate(t,12.,34.6,2.4)
        axis=gate(t,152.8,186.5,5.)+gate(t,249.3,262.3,3.3)
        cells=gate(t,177.1,203.1,4.8)+gate(t,255.7,271.7,4.6)
        strip=max(axis,cells)
        s.show(self.shell,(1.-.83*strip)*(1.-.69*shell),2,.16*select+.48*strip)
        s.show(self.pack&self.main,(1.-.81*strip-.74*shell)*(1.-.72*cells),2)
        s.show(self.axles&~self.main,max(axis,.81*shell),0)
        s.show(self.axles&self.main,1.-.79*strip,2)
        s.show(self.cartridges,max(cells,.84*shell),1)
        s.mark(self.cans,.42*cells,ICE)
        s.mark(self.mains,.87*cells,WARM)
        s.mark(self.roller,.64*wheel,WARM)
        s.mark(self.stripe,.48*select,ICE)
        s.mark(self.copper,.71*max(strip,shell),WARM)
        s.mark(self.tire,.23*wheel,WARM)
        if w>.002:
            s.mark(self.tire|self.lower,.43*w,WARM)
        offset=-154.*w
        if w>.00001:
            tmp=Stage(g)
            other=self.low.value(x)
            self.rig.motion(tmp,other,-offset)
            s.show(g.copy,.91*w,1)
            s.mark(g.copy,.21*w,ICE)
        basis=self.rig.motion(s,q,offset)
        self.compose.validate(s,t,basis@self.rig.rise,q,offset,other if w>.00001 else None)
        if w>.00001:
            s.transform[g.copy]=tmp.transform[g.original]
            s.left=tmp.left
        c=d.cmfn(x)
        c[0]+=q[0]-d.value(x)[0]
        cm=np.array([offset+(c[0]-q[0])*1000.,0.,c[1]*1000.])
        bot=np.array([offset,-96.6,q[1]*1000.-40.])
        s.metrics.update(trace=d.key,clock_s=x,centre_mm=cm.tolist(),axle_gap_mm=bot[2],batch_A=np.interp(x,d.t,d.amps))
        root=basis[:3,3]
        shin=root+basis[:3,:3]@[-70.*math.cos(q[3]),0.,-70.*math.sin(q[3])]
        side=(root+[0.,-56.,0.],shin+[0.,-72.,0.],bot+[0.,0.,40.])
        ensure(np.linalg.norm(shin[[0,2]]+75.*np.array([math.sin(q[2:5].sum()),-math.cos(q[2:5].sum())])-bot[[0,2]]-[0.,40.])<.001,"3D knee position")
        floor=gate(t,1.1,10.7,1.)+gate(t,12.8,34.15,1.3)+gate(t,59.8,86.3,2.)+gate(t,114.65,152.2,2.)+gate(t,236.,247.8,1.6)
        if floor:
            s.overlay(ground_scale,s.cam,q[0]*1.e3,.88*floor)
        ink=gate(t,4.18,10.1,1.25)+gate(t,73.3,86.,1.9)+gate(t,102.4,111.8,1.4)+gate(t,120.3,145.8,2.7)+gate(t,240.8,246.3,1.2)
        lever=select+.49*gate(t,87.7,103.,3.)+gate(t,127.,136.,2.4)+gate(t,221.95,234.8,2.2)
        force=gate(t,62.,76.1,2.4)+gate(t,143.,151.7,1.65)
        if any(k>.001 for k in (ink,lever,force)):
            s.overlay(path_draw,s.cam,d,x,cm,bot,q[0]*1.e3,ink,lever,force,side)
        for i,k in enumerate(self.axes):
            a=gate(t,154.8+1.25*(2-i),166.8,2.3)+gate(t,169.5,176.3,2.)+gate(t,250.7,257.,1.5)
            if a:
                s.pin(s.fix(k),a=a,c=(GOLD,CYAN,MINT)[i],r=15.)
        s.pin(cm,a=gate(t,48.1,61.15,2.7)+gate(t,114.4,120.5,2.5),r=18.,c=CYAN)
        if 128.<t<141.8:
            s.overlay(dimension,s.cam,bot[2],[d.cm[1,d.low]*1000.,cm[2]],gate(t,128.25,141.7,2.),gate(t,132.4,141.7,2.))
        if 10.8<t<35.:
            a=gate(t,11.3,34.6,2.)
            s.pin(s.fix("Head_Prime_Window"),a=a,c=CYAN,r=14.)
            s.pin(bot,a=a,c=GOLD,r=12.)
        if 212.<t<220.:
            s.overlay(dimension,s.cam,bot[2],[d.cm[1,d.low]*1000.,cm[2]],gate(t,212.4,219.85,1.83),0.)
        if 221.<t<235.:
            s.pin(side[1],a=gate(t,222.2,229.,1.5),c=RED,r=25.)
        if w>.001:
            s.pin(bot,a=w,r=14.,c=GOLD)
            s.pin(np.array([-offset,-96.6,other[1]*1000.-40.]),a=w,r=14.,c=CYAN)
            s.metrics["second_clock_s"]=min(x,self.low.finish)

    def draw_leap(self,p,t):
        d,x,q=self.phase(t)
        caption(p,390,"手册写着能跳 25 cm。",PAPER,1.,33)
        caption(p,461,"先把它当作轮胎最低点的离地高度。",SOFT,growth(t,1.3),27)
        row(p,576,"轮底离地",f"{max(0.,(q[1]-.04)*100):.2f} cm",GOLD,growth(t,2.1))
        row(p,661,"重心高于起跳点",f"{max(0.,(d.cmfn(x)[1]-d.cm[1,d.low])*100):.2f} cm",CYAN,gate(t,4.17,9.34,1.),w=240)
        caption(p,805,"轮子比重心升得高。",PAPER,gate(t,5.,9.68,.87),36)
        p.note("标准轮慢放。手册未指明跳高的测量基准。")

    def draw_timing(self,p,t):
        g=self.g
        take=g.timing["jump"]
        caption(p,388,f"官方教程 EP4   /   {g.fps:.2f} 帧每秒",PAPER,1.,31)
        v=int(round(float(self.marks(np.clip(t,11.6,34.64)))))
        p.text(f"{v:04}",80,480,70,GOLD,"bold")
        p.text("帧",272,512,33,SOFT)
        row(p,623,"压到最低","第 4541 帧",SOFT,growth(t,12.3))
        row(p,702,"离地","第 4545 帧",PAPER,growth(t,15.4))
        row(p,783,"蹬伸",f"4 帧   /   {1000*take['drive_s']:.1f} ms",GOLD,growth(t,18.4))
        caption(p,883,f"模型从髋部最低处到离地用时 {(self.high.start-self.high.crouch)*1000:.1f} ms。",CYAN,growth(t,20.1),24)
        p.note("实拍标点有快门模糊。右侧按动作阶段对齐。")

    def draw_peaks(self,p,t):
        g=self.g
        a=g.land
        caption(p,388,"原片帧号   /   图像高度变化  /  px",SOFT,1.,27)
        q=unit_chart(p,479,211,(4533.,4585.),(-150.,510.),[4533,4545,4558,4570,4585],[-100,0,200,400])
        for j,c in [(1,GOLD),(2,CYAN)]:
            y=a[0,j]-a[:,j]
            q.trace(a[:,0],y,c,growth(t,23.16+1.1*j,4.2))
            n=y.argmax()
            p.dot(q.x(a[n,0]),q.y(y[n]),6.5,c,growth(t,26.+j))
        row(p,771,"轮底最高  /  镜头最高","4556 帧   /   4558 帧",PAPER,growth(t,26.3),w=273)
        row(p,850,"腾空 25 帧",f"{g.timing['jump']['air_s']*1000:.0f} ± {g.timing['jump']['uncertainty_s']*1000:.0f} ms",GOLD,growth(t,29.4))
        p.note("黄线看轮底，青线看镜头。像素只用来辨认节奏。")

    def draw_pose(self,p,t):
        d,x,q=self.phase(t)
        caption(p,393,"把左右对称的动作放到侧面看。",PAPER,1.,32)
        row(p,491,"轮轴  /  前进与高度",f"{q[0]*1000:.0f}  /  {q[1]*1000:.0f} mm",GOLD,growth(t,35.9),w=250)
        row(p,570,"俯仰角",f"{math.degrees(q[2]):+.1f}°",PAPER,growth(t,38.1))
        row(p,649,"髋关节",f"{math.degrees(q[3]):+.1f}°",CYAN,growth(t,39.5))
        row(p,728,"膝关节",f"{math.degrees(q[4]):+.1f}°",GOLD,growth(t,41.))
        row(p,807,"车轮转角",f"{math.degrees(q[5]):+.1f}°",MINT,growth(t,43.1))
        p.note("由六个坐标求关节位置，逐帧复查销心。侧倾另算。")

    def draw_mass(self,p,t):
        g=self.g
        m=self.high.weight
        standard=g.timing["spec"]["mass_kg"]
        caption(p,392,"同一部件，位置和质量一起算。",PAPER,1.,32)
        p.code(80,473,"Python   /   pitch_model.py",["mass = row[\"kg\"]","cg += mass*p","cg = cg/data[\"total_kg\"]"],solve(t,(48.8,0.),(52.3,1.),(55.2,2.)),sz=24)
        row(p,699,"标准轮装配估重",f"{m:.3f} kg",CYAN,growth(t,52.9))
        row(p,775,"手册质量",f"{standard:.1f} kg",SOFT,growth(t,55.2))
        row(p,851,"差值",f"+{(m-standard)*1000:.0f} g",GOLD,growth(t,57.4))
        p.note("每组零件都计入质量和惯量。两次跳跃用同一版装配。")

    def draw_force(self,p,t):
        d,x,q=self.phase(t)
        caption(p,389,"离地前  /  ms      接地力  /  N",SOFT,1.,27)
        plot=unit_chart(p,470,224,(-130.,0.),(-30.,92.),[-120,-80,-40,0],[-20,0,40,80])
        ix=(d.since>=-130.)&(d.since<=.01)
        u=clip((x-d.start+.130)/.130)
        plot.trace(d.since[ix],d.contact[1,ix],GOLD,u)
        plot.trace(d.since[ix],d.contact[0,ix],CYAN,u)
        row(p,761,"蹬伸支撑力峰值",f"{d.contact[1,:d.low].max():.2f} N",GOLD,growth(t,66.2))
        row(p,844,"水平力的边界",f"支撑力 × {d.spec['spec']['mu']:.3f}",CYAN,growth(t,69.1))
        p.note("黄线为双轮总支撑力，青线为水平力。后者受摩擦限制。")

    def draw_ballistic(self,p,t):
        d,x,q=self.phase(t)
        a=1000.*max(0.,min(d.end,x)-d.start)
        caption(p,395,"双轮离地后，只看空中这一段。",PAPER,1.,32)
        peak=abs(d.contact[1,d.low:d.high+1]).max()
        row(p,502,"空中支撑力","小于 0.000001 N" if peak<1.e-6 else f"{peak:.6g} N",MINT,growth(t,74.8))
        row(p,586,"模型腾空时间",f"{a:.0f} ms",CYAN,growth(t,76.4))
        row(p,669,"拟合时间目标","391 ms",SOFT,growth(t,78.6))
        caption(p,781,"重心竖直方向按抛物线校正。",GOLD,growth(t,80.8),30)
        caption(p,850,"与实拍接近，不能单独证明预测准确。",SOFT,growth(t,83.1),27)
        p.note("模型保留重力和水平阻力，收腿改变机身相对位置。")

    def draw_solve(self,p,t):
        h=self.high
        data=self.g.events[h.key+"_residual"]
        k=growth(t,89.1,8.5)
        caption(p,390,"IPOPT 迭代次数  /  约束误差  /  对数轴",SOFT,1.,26)
        i=logchart(p,data,k)
        row(p,743,"当前迭代",f"{i}   /   {len(data)-1}",GOLD,growth(t,87.9))
        row(p,818,"约束误差",f"{data[i,0]:.2e}",CYAN,growth(t,89.))
        caption(p,900,f"{h.search['nodes']} 个时刻，共同约束轮底、关节和供电。",PAPER,growth(t,94.5),25)
        p.note("CasADi 自动求导，IPOPT 从旧轨迹继续优化。误差会反弹。")

    def draw_check(self,p,t):
        d=self.high
        caption(p,394,"节点之间可能越界。",PAPER,1.,35)
        p.code(80,473,"Python   /   trajectory_check.py",["seg = CubicHermiteSpline(","    t0, d[\"q\"], d[\"v\"], axis=1)","q, v, a = [seg(t,i) for i in (0,1,2)]"],solve(t,(102.,0.),(103.6,1.),(105.6,2.)),sz=23)
        row(p,677,"位置与速度插值",f"{d.search['nodes']} → {len(d.t):,} 点",GOLD,growth(t,104.6))
        row(p,759,"重采样频率","1,800 Hz",CYAN,growth(t,106.8))
        row(p,841,"空中竖向加速度校正",f"最大 {d.corrected['adjust'][2][1]:.2f} m/s²",PAPER,growth(t,109.),w=282)
        p.note("插值并校正空中运动，再算接地力、关节力矩和电流。")

    def draw_energy(self,p,t):
        d=self.high
        caption(p,392,"只取离地时重心向上的速度。",PAPER,1.,31)
        row(p,502,"速度",f"{d.ref['lift_mps']:.3f} m/s",CYAN,growth(t,115.2))
        caption(p,599,f"½ × {d.weight:.3f} × {d.ref['lift_mps']:.3f}²",SOFT,growth(t,117.8),35)
        row(p,697,"竖直平动动能",f"{self.energy:.2f} J",GOLD,growth(t,120.6))
        row(p,794,"全部动能",f"{d.energy[0,d.low]:.2f} J",SOFT,growth(t,123.1))
        p.note("全部动能含前进与转动。电池还要承担损耗。")

    def draw_reach(self,p,t):
        d=self.high
        caption(p,395,"两个峰值，分别读数。",PAPER,1.,34)
        x=d.since[d.air]
        plot=unit_chart(p,478,217,(0.,395.),(0.,27.),[0,100,200,300,390],[0,10,20,25])
        plot.trace(x,d.wheel[d.air],GOLD,growth(t,127.8,3.9))
        plot.trace(x,d.lift[d.air],CYAN,growth(t,130.5,4.))
        row(p,776,"轮底距地",f"{d.wheel.max():.2f} cm",GOLD,growth(t,130.2))
        row(p,850,"重心比离地时升高",f"{d.lift.max():.2f} cm",CYAN,growth(t,133.2),w=258)
        p.note("横轴为毫秒，纵轴为厘米。腿向上折，轮底升得更高。")

    def draw_land(self,p,t):
        d=self.high
        caption(p,389,"接地前后  /  ms      竖直支撑力  /  N",SOFT,1.,27)
        x=d.since-d.since[d.high]
        j=(x>-55.)&(x<170.)
        graph=unit_chart(p,481,210,(-55.,170.),(0.,121.),[-50,0,50,100,150],[0,40,80,120])
        clock=self.phase(t)[1]
        graph.trace(x[j],d.contact[1,j],GOLD,clip(((clock-d.end)*1000.+55.)/225.))
        row(p,766,"落地峰值",f"{self.force:.1f} N",GOLD,growth(t,146.65))
        row(p,850,"接地后到峰值",f"{1000*(d.impact-d.end):.1f} ms",PAPER,growth(t,148.7))
        p.note("折膝吸收冲击。整机合力还需分解到各受力零件。")

    def draw_shaft(self,p,t):
        d=self.high
        caption(p,392,"每侧三根驱动轴   /   力矩峰值",PAPER,1.,31)
        for j,(k,c) in enumerate((("髋",GOLD),("膝",CYAN),("轮",MINT))):
            row(p,484+82*j,k+"关节" if j<2 else "轮毂轴",f"{abs(d.torque[j]).max():.3f} N·m",c,growth(t,157.4-j*1.25))
        caption(p,769,"同一时刻，力矩乘角速度就是轴功率。",PAPER,growth(t,161.3),27)
        caption(p,851,"三处峰值发生在不同时刻，不能相加。",GOLD,growth(t,164.),25)
        p.note("沿轮毂、膝传动回到髋驱动，按两侧分别算电流。")

    def draw_load(self,p,t):
        d=self.high
        r=d.supply
        time=-1000.*(d.peak-d.start)
        caption(p,392,f"离地前 {time:.1f} ms   /   同一个采样点",PAPER,1.,31)
        total=2.*sum(r["dc_left"])
        row(p,492,"六轴机械功率",f"{sum(r['shaft_pair']):.1f} W",SOFT,growth(t,169.9))
        row(p,569,"六路驱动取电",f"{total:.1f} W",GOLD,growth(t,172.2))
        row(p,646,"配电线路损耗",f"{r['lines']:.1f} W",GOLD,growth(t,174.2))
        row(p,723,"其他电子负载",f"{self.g.supply['spec']['aux']:.1f} W",GOLD,growth(t,176.3))
        row(p,836,"电池端输出",f"{r['bus']*r['peak']:.1f} W",CYAN,growth(t,178.5))
        p.note("关节转得慢，仍要出力。电流在绕组上产生铜耗。")

    def draw_conditions(self,p,t):
        d=self.high
        raw=d.spec["spec"]
        fixed=self.g.supply["spec"]
        caption(p,392,"25 cm 的旧结果，用的是另一组输入。",PAPER,1.,29)
        row(p,481,"原峰值",f"{d.initial.max():.2f} A",GOLD,growth(t,182.9))
        row(p,574,"开路电压",f"{raw['voltage']:.2f} → {fixed['ocv']:.2f} V",PAPER,growth(t,184.9))
        row(p,651,"绕组温度",f"{raw['temp']:.0f} → {fixed['temp']:.0f} °C",PAPER,growth(t,186.6))
        row(p,728,"等效磁场",f"{raw['field']:.2f} → {fixed['field']:.2f} T",PAPER,growth(t,188.3))
        row(p,824,"单节内阻",f"保持 {fixed['cell']*1000:.0f} mΩ",CYAN,growth(t,190.3))
        p.note("保留各自的动作，只统一电气条件，逐点重算电压和电流。")

    def draw_battery(self,p,t):
        d=self.high
        r=d.supply
        caption(p,389,"离地前后  /  ms     电池电流  /  A",SOFT,1.,27)
        graph=read_scale(p,d.since,d.amps,GOLD,growth(t,195.7,5.7))
        graph.trace(d.since,d.initial,SOFT,growth(t,195.2,4.1),.62,2.1,mark=False)
        row(p,773,"同工况复算峰值",f"{r['peak']:.2f} A   /   {r['bus']:.2f} V",GOLD,growth(t,198.9))
        flag(p,t,851,False,f"超过 15 A 共 {d.ref['above15_ms']:.2f} ms",201.8)
        p.note("灰线为旧结果。15 A 是设计比较线，原厂脉冲上限待核。")

    def draw_fail(self,p,t):
        g=self.g
        m=g.replay["retime01"]["replay"]
        caption(p,390,"尝试重排发力时间，尽量跳高。",PAPER,1.,31)
        flag(p,t,471,True,"IPOPT 返回求解成功",210.)
        row(p,571,"轮底高度",f"{m['wheel_m']*100:.2f} cm   /   目标 25 cm",PAPER,growth(t,212.4))
        row(p,643,"峰值电流",f"{m['peak_A']:.3f} A   /   比较线 15 A",RED,growth(t,214.7))
        row(p,715,"摩擦力缺口",f"{m['traction_miss_N']:.2f} N",RED,growth(t,216.1))
        row(p,787,"俯仰力矩残差",f"{m['moment_Nm']:.3f} N·m",RED,growth(t,217.3))
        flag(p,t,862,False,"重采样没有通过，舍弃这版",218.65)
        p.note("还发现回流。地面力矩残差超过 0.05 N·m。")

    def draw_lessons(self,p,t):
        g=self.g
        (pre,rev)=g.prior
        caption(p,388,"早期模型   /   只看两次失败原因",SOFT,1.,28)
        row(p,471,"膝角下限","−45.00°",PAPER,growth(t,222.7))
        row(p,547,"第一次最小角度",f"{pre[:,1].min():.2f}°",RED,growth(t,223.9))
        flag(p,t,619,False,"越过膝部行程",225.36)
        row(p,743,"第二次最低电流",f"{rev[:,2].min():.2f} A",RED,growth(t,228.))
        flag(p,t,830,False,"电流反向，回充能力未确认",230.12)
        p.note("这两条是旧版记录。右侧仅标出当前装配的位置。")

    def draw_replay(self,p,t):
        d=self.low
        caption(p,392,f"重新求解 {d.search['iterations']} 次迭代，再查 {len(d.t):,} 点。",PAPER,1.,29)
        q=read_scale(p,self.high.since,self.high.amps,GOLD,1.,.37)
        q.trace(d.since,d.amps,CYAN,growth(t,235.4,6.9),1.,3.9)
        row(p,776,"峰值电流",f"{d.amps.max():.2f} A",CYAN,growth(t,238.3))
        flag(p,t,854,True,f"低于比较线 {15.-d.amps.max():.2f} A",241.9)
        p.note("横轴为毫秒，纵轴为安培。青线改为 20 cm，未达 25 cm。")

    def draw_sweep(self,p,t):
        grid=self.g.grid
        caption(p,390,"固定 20 cm 的动作，再算 81 组峰值。",PAPER,1.,28)
        i=int(round(8.*growth(t,250.3,4.65)))
        j=int(round(8.*growth(t,255.,4.4)))
        temperatures(p,grid["amps"],grid["temp"],grid["cell"],growth(t,249.2,4.6),i,j)
        c=RED if grid["amps"][i,j]>15. else CYAN
        row(p,878,f"{grid['temp'][i]:.1f} °C   /   {grid['cell'][j]*1e3:.1f} mΩ",f"{grid['amps'][i,j]:.2f} A",c,1.,w=323)
        p.note("温度向上，内阻向右。五个红点均超过 15 A。")

    def draw_cell(self,p,t):
        c=self.g.currents
        caption(p,392,"保持同一条轨迹，叠加工况。",PAPER,1.,30)
        points=[("基线  /  15.95 V","common"),("只升至 65 °C","winding_65"),("只增到 21 mΩ","cell_21"),
                ("升温与内阻同时变","both"),("再降至 14.4 V","reduced_ocv")]
        bars=[(label,max(c["eco05_"+k]),CYAN if i<3 else RED) for i,(label,k) in enumerate(points)]
        p.bars(bars,80,490,563,82,growth(t,264.8,6.8),15.,".2f"," A")
        caption(p,907,"后两组都越过了比较线。",RED,growth(t,271.1),26)
        p.note("单项改变还有余量，叠加后 20 cm 也超出比较线。")

    def draw_comparison(self,p,t):
        d,x,q=self.phase(t)
        h,l=self.high,self.low
        caption(p,395,"对齐离地时刻，按同一时钟播放。",PAPER,1.,30)
        q=unit_chart(p,479,216,(0.,400.),(0.,26.),[0,100,200,300,400],[0,10,20,25])
        for j,(seq,c) in enumerate(((h,GOLD),(l,CYAN))):
            k=clip((x-seq.start)/(seq.end-seq.start))
            gap=np.interp(x,seq.t,seq.wheel)
            q.trace(seq.since[seq.air],seq.wheel[seq.air],c,k,1.,3.)
            row(p,774+72*j,("左侧  /  25 cm","右侧  /  20 cm")[j],f"{max(0.,gap):.2f} cm",c,growth(t,278.2))
        p.note("横轴为毫秒，纵轴为厘米。两边同步慢放，较低的一跳先落地。")

    def draw_limits(self,p,t):
        caption(p,392,"从三个量开始做实物对照。",PAPER,1.,32)
        row(p,492,"逐帧标点","轮底、镜头与接地时间",CYAN,growth(t,296.8),w=198)
        row(p,598,"同步采样","电池端电流和电压",GOLD,growth(t,299.))
        row(p,704,"跟踪热状态","线圈温度与电池内阻",PAPER,growth(t,301.4))
        caption(p,845,"下一步，给地面加上起伏。",CYAN,growth(t,304.1),30)
        p.note("补齐实测供电、回充和摩擦数据，再更新轨迹。")
