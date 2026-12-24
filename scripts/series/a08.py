from __future__ import annotations
import skia as sk
from chapters import *
import sense_geometry as F



def zone(p):
    p.save()
    p.canvas.clipRect(sk.Rect.MakeXYWH(757.,36.,1149.,1009.))


def border(p,cam,a,b,k,c=GOLD):
    u,v=cam.project([a,b])
    p.line(*u,*v,INK,k*.82,7.)
    p.line(*u,*v,c,k,2.7)
    p.rings(*u,k,c,11.)
    p.rings(*v,k,c,11.)


def scatter(p,xy,sx,sy,scale,c,a):
    for x,y in xy:
        p.dot(sx+scale*x,sy-scale*y,4.5,c,.71*a)


def cross(p,cam,eye,center,datum,part,a):
    if a<.002:
        return
    zone(p)
    x=69.87-1.7*part
    w,e=eye["Window"]["bounds"]
    theta=math.hypot(*eye["Die"]["span"][1:])/3.08
    b=math.asin(math.sin(theta)/1.518)
    r=eye["Stop"]["clear_mm"]
    r1=r+(w[0]-x)*math.tan(theta)
    r2=r1+(e[0]-w[0])*math.tan(b)
    r3=r2+(72.65-e[0])*math.tan(theta)
    margin=eye["Frit"]["clear_mm"]-r1
    c=tint(CYAN,RED,ramp(margin,.06,-.03))
    q=datum.copy()
    q[1:]=center[1:]
    for az in np.linspace(0.,math.tau,25)[:-1]:
        pts=np.array([[u,j*math.cos(az),j*math.sin(az)] for u,j in ((x,r),(w[0],r1),(e[0],r2),(72.65,r3))])
        h=cam.project(pts+q)
        p.path(h,c,.62*a,1.79)
    for u,j in ((x,r),(w[0],r1)):
        ang=np.linspace(0.,math.tau,90)
        ring=np.c_[np.full_like(ang,u),j*np.cos(ang),j*np.sin(ang)]
        p.path(cam.project(ring+q),c,a,3.)
    p.restore()


def projected(p,cam,paths,on,k,width=2.4,ink=GOLD):
    if on<.001:
        return
    tracks,mask=paths
    zone(p)
    view=cam.project(tracks.reshape((-1,3))).reshape(len(tracks),-1,2)
    length=np.linalg.norm(np.diff(tracks,axis=1),axis=-1).cumsum(axis=1)
    use=min(len(view),19)
    selected=np.unique(np.rint(np.linspace(0,len(view)-1,use)).astype(int))
    for j,points in enumerate(view):
        dx=length[j]
        z=clip(k)*dx[-1]
        i=min(int(np.searchsorted(dx,z)),len(dx)-1)
        start=0. if i==0 else dx[i-1]
        tip=points[i]+(points[i+1]-points[i])*clip((z-start)/max(1.e-8,dx[i]-start))
        c=ink if mask[j] else RED
        trail=[*points[:i+1],tip]
        if j in selected:
            p.path(trail,INK,on*.45,width+2.)
            p.path(trail,c,on*(.97 if j==0 else .64),width+(.6 if j==0 else 0))
            p.dot(*tip,4.6,c,.96*on)
        else:
            p.path(trail,c,on*.13,width*.68)
        if not mask[j] and k>.82:
            h=on*ramp(k,.82,.98)
            p.dot(*points[-1],5.1,RED,h)
            if j%7==0:
                p.rings(*points[-1],h,RED,9.8)
    p.restore()


def spectrum(y):
    colors=((39,89,154),(87,210,218),(243,180,108),(234,71,56))
    k=clip((y+9.)/30.)*3.
    i=min(int(k),2)
    return tint(colors[i],colors[i+1],k-i)


def acoustics(p,cam,axis,base,on,k):
    if on<.002:
        return
    zone(p)
    a=math.radians(cam.az)
    side=np.array([-math.sin(a),math.cos(a),0.])
    sample=np.unique(np.r_[np.arange(0,len(base),4),np.where(abs(np.diff(base[:,1]))>.005)[0],
                           np.where(abs(np.diff(base[:,1]))>.005)[0]+1,len(base)-1])
    b=base[sample]
    mids=axis+np.outer(b[:,0],[0.,0.,1.])
    off=b[:,1,None]*side
    l,r=cam.project(mids-off),cam.project(mids+off)
    h=cam.project(mids)
    for i in range(len(sample)-1):
        col=spectrum(b[i,2])
        local=1.-b[i,0]/b[-1,0]
        opacity=on*(.42+.51*clip((k*1.12-local)/.12))
        p.path((l[i],l[i+1],r[i+1],r[i]),col,opacity,0.,True)
        p.line(*l[i],*r[i],col,opacity,.91)
    p.path(l,SOFT,.88*on,1.67)
    p.path(r,SOFT,.88*on,1.67)
    dist=(1.-k)*b[-1,0]
    start=int(np.argmin(abs(b[:,0]-dist)))
    p.line(*l[start],*r[start],PAPER,.95*on,3.8)
    p.rings(*h[start],.95*on,PAPER,8.)
    p.restore()


def chamber(p,y,c=SOFT):
    caption(p,y,"声压相对入口   /   dB",c,1.,23,80,245)
    p.shade(355,y+12,639,y+12,[(spectrum(i),1.) for i in (-9.,1.,11.,21.)],[0.,1/3,2/3,1.],(355,y+6,284,11))
    for i,x in enumerate((-9,1,11,21)):
        p.text(str(x),355+i*284/3,y+33,21,SOFT,"mono",align=.5)


def comparison(p,nums,y,k=1.):
    x=np.arange(len(nums))*128.+97.
    vals=np.asarray(nums)
    heights=y+180.-1.9*vals
    pts=np.c_[x,heights]
    for j in (0,89):
        p.line(x[0],y+180-1.9*j,x[-1],y+180-1.9*j,STROKE,.44,1.42)
    traced(p,pts,k,GOLD,1.,3.6,False)
    for i,(z,u) in enumerate(pts):
        a=ramp(k*4.,i-.4,i+.02)
        c=MINT if vals[i]==89 else (RED if vals[i]==0 else GOLD)
        p.dot(z,u,8.,c,a)
        p.text(str(int(vals[i])),z,u-55,31,c,"bold",align=.5,a=a)
        p.text(("前框","前移","压圈","装壳","让位")[i],z+8.,y+211,24,SOFT,"cn",align=.5,a=.42+.58*a)


def response(p,db,k,idx,band=False):
    x=db["hz"]*.001
    if band:
        q=unit_chart(p,476,219,(.1,6.),(-1.05,1.05),[.1,1,2,3,4,5,6],[-1.,-.5,0.,.5,1.])
        j=x<=6.
        for n,y in enumerate(db["channels"]):
            q.trace(x[j],y[j],(GOLD,CYAN,MINT)[n],clip(2.*k-.5*n),a=.9,weight=(5.8,2.6,3.1)[n])
        return
    q=unit_chart(p,476,219,(0.,16.),(-12.,24.),[0.,4.,8.,12.,16.],[-12.,0.,12.,24.])
    curves=[db["before"],db["cropped"],db["channels"][0]]
    for i in range(idx+1):
        y=curves[i]
        c=(RED,GOLD,CYAN)[i]
        h=1. if i==idx else .33
        q.trace(x[::4],y[::4],c,k if i==idx else 1.,a=h,weight=3.6 if i==idx else 2.)
        x0=np.argmax(y)
        if i<2:
            p.dot(q.x(x[x0]),q.y(y[x0]),6.,c,h*(ramp(k,.86,.96) if i==idx else 1.))


def hall_angle(t):
    return gate(t,64.,78.,5.93)*360./7.


def path_time(t,data):
    return clip((t-84.85)/data[-1,0])*data[-1,0]


def step(t,on,off,start=3.,end=3.):
    return growth(t,on,start)*(1.-growth(t,off-end,end))


class Film(Sequence):
    key="A08"
    name="light-and-sound"
    opener=("Light *and sound","云台、镜头与声孔")
    closing=("Inside *the shell","装壳，再验一次")
    runtime=381.
    chapters=((0.,"locate","Which *eyes?","先分清三只眼睛"),
              (10.,"baseline","Stereo *baseline","两个中心相距多远？"),
              (23.,"pupil","Look *through","退后一点就会被挡"),
              (37.,"mount","Under *the head","从颈部找固定点"),
              (49.,"align","Read *the rotor","把三个霍尔转一点"),
              (63.,"phase","Switch *the coils","磁场怎样指挥绕组？"),
              (78.,"load","At *full speed","速度先碰到电流上限"),
              (91.,"drive","Ease *the turn","同样转角，用更长时间"),
              (108.,"glass","Seven *elements","主摄里有七片镜片"),
              (120.,"merit","Fit *the light","怎样算出镜片的形状？"),
              (133.,"early","The *upper corner","从最外侧打入光线"),
              (146.,"move","Shift *forward","把整组镜片往前推"),
              (159.,"rim","Open *the ring","还差十七条光线"),
              (171.,"case","Back *to zero","一装回外壳，又归零"),
              (184.,"tool","Make *the relief","只切掉挡光的两处"),
              (198.,"balance","Measure *the cut","切掉了多少材料？"),
              (210.,"again","All *the way","再走一遍同样的光路"),
              (223.,"slack","A narrow *margin","镜组还能后退多少？"),
              (236.,"spot","On *the sensor","一个点落到哪里？"),
              (248.,"listen","Three *ports","沿着顶壳找三处声孔"),
              (261.,"duct","Into *the duct","从声孔一直走到振膜"),
              (275.,"resonance","First *peak","为什么这一段特别响？"),
              (288.,"crop","A shorter *duct","缩短导声孔就够了吗？"),
              (301.,"screen","Move *the mesh","膜网前移，再加阻尼"),
              (315.,"band","Three *responses","装回去，三路一起测"),
              (329.,"slots","Digital *audio","信号怎么回到主控？"),
              (342.,"exit","Sound *out","换到机头的下方"),
              (354.,"power","At *one watt","给扬声器留多少余量？"),
              (368.,"finish","Test *the whole","把所有零件装回去"))
    stops=tuple(sorted(set([1.5,5.,8.3,9.9,12.4,16.5,19.7,22.4,25.6,28.4,31.6,33.4,36.4,
        38.7,41.8,44.3,47.9,49.7,52.4,54.9,57.3,61.7,64.2,66.3,69.4,72.5,76.8,79.3,83.,
        86.,88.6,90.2,92.5,95.,99.,102.4,106.8,108.9,111.8,115.4,119.8,121.,124.8,128.1,131.8,
        133.9,136.3,139.4,142.7,145.4,148.5,151.9,155.,158.1,160.8,162.7,166.5,169.5,172.8,
        175.3,178.1,181.7,184.5,187.2,190.5,193.1,195.8,197.2,200.,203.6,206.5,209.4,212.6,
        215.6,218.7,221.5,224.7,227.5,231.8,234.5,237.3,239.5,243.1,246.7,249.8,253.,256.,259.,
        261.7,264.1,267.5,271.3,274.,276.8,279.4,282.6,285.7,288.8,291.6,294.7,297.8,300.4,
        303.1,306.,309.,311.2,314.4,317.,320.,323.,326.2,328.5,332.2,335.2,338.6,341.7,344.1,347.3,
        351.5,353.4,356.,359.2,362.8,365.8,367.2,369.8,372.4,376.8,379.9])))
    audio=((1.,"focus"),(3.7,"glass"),(6.5,"pulse"),(10.8,"air"),(13.6,"row"),(17.5,"contact"),(21.,"row"),
           (24.2,"glass"),(27.5,"servo"),(30.9,"fail"),(34.6,"ok"),(38.2,"air"),(41.9,"focus"),(44.,"tap"),(47.3,"seat"),
           (50.1,"glass"),(53.6,"servo"),(56.6,"row"),(60.3,"ok"),(63.5,"pulse"),(65.5,"servo"),(68.1,"row"),
           (71.3,"contact"),(74.9,"fail"),(78.2,"seat"),(81.7,"air"),(84.8,"servo"),(88.5,"fail"),
           (92.4,"row"),(95.4,"pulse"),(98.1,"ok"),(101.9,"servo"),(105.9,"seat"),(109.1,"air"),(112.3,"glass"),
           (115.1,"row"),(118.7,"focus"),(121.3,"tap"),(124.3,"row"),(127.8,"pulse"),(130.9,"glass"),(133.7,"air"),
           (137.1,"glass"),(140.5,"fail"),(143.3,"contact"),(146.8,"servo"),(150.3,"glass"),(154.2,"tap"),(157.2,"fail"),
           (160.3,"servo"),(163.9,"glass"),(167.6,"ok"),(171.7,"seat"),(175.4,"glass"),(178.2,"fail"),(182.,"tap"),
           (185.1,"servo"),(188.6,"seat"),(191.3,"contact"),(195.6,"air"),(199.3,"tap"),(202.8,"row"),
           (206.8,"ok"),(211.1,"glass"),(214.7,"pulse"),(218.9,"ok"),(222.5,"air"),(225.6,"servo"),(228.9,"row"),
           (231.9,"fail"),(234.3,"seat"),(237.6,"glass"),(240.5,"focus"),(244.8,"pulse"),(249.3,"seat"),
           (252.2,"air"),(255.8,"tap"),(259.4,"focus"),(262.4,"air"),(265.8,"soft"),(268.3,"glass"),(272.2,"pulse"),
           (276.2,"row"),(279.5,"soft"),(283.3,"fail"),(286.1,"tap"),(289.4,"servo"),(292.9,"pulse"),(296.4,"fail"),
           (299.1,"glass"),(302.3,"air"),(305.7,"servo"),(308.1,"seat"),(311.4,"ok"),(315.8,"air"),(318.9,"row"),
           (321.6,"row"),(324.8,"row"),(328.1,"ok"),(331.6,"glass"),(335.3,"pulse"),(338.1,"fail"),(340.6,"seat"),
           (343.2,"air"),(346.8,"soft"),(350.3,"focus"),(353.5,"contact"),(356.3,"pulse"),(360.3,"fail"),
           (363.7,"ok"),(366.9,"seat"),(370.7,"row"),(373.2,"row"),(376.1,"rise"),(379.4,"glass"))
    veils=((0.,0.),(8.,.38),(13.,.99),(372.,.96),(381.,0.))
    track=((0.,HOME),
           (5.,Cam((19.,0.,125.),405.,4.,2.,.645)),(9.8,Cam((75.,0.,92.),214.,4.,4.,.662)),
           (14.,Cam((76.,0.,92.),177.,2.,6.,.675)),(18.9,Cam((73.,0.,92.),166.,16.,21.,.68)),
           (23.2,Cam((74.,28.,92.),65.,-3.,17.,.681)),(27.5,Cam((81.,30.,92.),34.,-61.,15.,.68)),
           (32.1,Cam((83.,30.,92.),30.,-95.,3.,.679)),(35.,Cam((81.,30.,92.),35.,-112.,13.,.681)),
           (39.6,Cam((23.,0.,124.),345.,-84.,26.,.65)),(44.1,Cam((15.,0.,150.),149.,-55.,-29.,.673)),
           (48.3,Cam((13.,0.,153.),92.,-49.,-65.,.686)),(52.,Cam((14.,0.,159.),98.,-23.,-82.,.671)),
           (56.8,Cam((15.,0.,159.),87.,13.,-85.,.68)),(61.6,Cam((14.,0.,159.),85.,34.,-60.,.684)),
           (65.7,Cam((14.,0.,161.),95.,66.,-19.,.68)),(69.9,Cam((14.,0.,161.),94.,79.,34.,.68)),
           (74.5,Cam((14.,0.,161.),89.,110.,74.,.68)),(78.9,Cam((14.,0.,162.),142.,65.,31.,.676)),
           (84.2,Cam((14.,0.,173.),262.,35.,21.,.676)),(92.8,Cam((16.,0.,174.),285.,14.,18.,.668)),
           (99.1,Cam((16.,0.,175.),303.,-9.,11.,.671)),(105.1,Cam((18.,0.,175.),301.,-28.,8.,.666)),
           (109.,Cam((45.,0.,176.),190.,-16.,6.,.669)),(113.,Cam((64.,0.,176.6),76.,-12.,12.,.68)),
           (117.5,Cam((61.,0.,176.6),43.,-53.,13.,.677)),(122.4,Cam((61.,0.,176.6),41.,-78.,4.,.682)),
           (127.,Cam((61.,0.,176.6),40.,-93.,-11.,.678)),(132.4,Cam((62.,0.,176.6),44.,-114.,-24.,.677)),
           (136.8,Cam((65.,-6.,181.),67.,-97.,-37.,.682)),(141.4,Cam((66.5,-8.5,183.),47.,-79.,-48.,.684)),
           (146.1,Cam((65.,-5.6,180.),59.,-60.,-43.,.68)),(151.,Cam((63.,-2.,178.),42.,-81.,-39.,.684)),
           (155.8,Cam((68.,-2.6,178.8),25.,-56.,-48.,.694)),(159.4,Cam((68.8,-3.5,179.2),14.,-21.,-32.,.682)),
           (163.6,Cam((68.7,-3.5,179.2),17.,-12.,-17.,.675)),(168.7,Cam((64.,-2.,179.),55.,-57.,-36.,.688)),
           (173.7,Cam((47.,0.,180.),144.,-29.,-8.,.672)),(177.8,Cam((54.,0.,178.),113.,-11.,7.,.67)),
           (182.4,Cam((66.,-7.,182.),53.,-44.,-19.,.678)),(187.,Cam((67.,0.,178.),78.,-7.,6.,.677)),
           (191.5,Cam((69.,0.,178.),79.,17.,5.,.674)),(196.1,Cam((69.,0.,179.),80.,19.,-12.,.68)),
           (201.,Cam((69.,0.,179.),86.,-2.,-18.,.68)),(205.5,Cam((69.,0.,179.),81.,-27.,5.,.681)),
           (211.1,Cam((68.,-1.,178.),88.,-56.,-23.,.677)),(215.6,Cam((63.,-4.,179.),65.,-87.,-37.,.683)),
           (220.4,Cam((61.,-.3,176.6),47.,-111.,-39.,.689)),(224.5,Cam((66.4,-5.5,181.),34.,-87.,-31.,.678)),
           (230.1,Cam((69.6,-8.4,183.),20.,-71.,-28.,.679)),(234.6,Cam((65.,-3.,179.),46.,-76.,-33.,.685)),
           (239.2,Cam((56.,1.,176.),36.,-54.,-22.,.686)),(243.9,Cam((54.,0.,176.6),25.,-10.,3.,.683)),
           (248.7,Cam((31.,0.,185.),298.,-3.,33.,.668)),(253.5,Cam((13.,0.,188.),287.,22.,72.,.676)),
           (257.4,Cam((11.,0.,190.),248.,35.,84.,.683)),(261.6,Cam((34.,26.,205.),44.,43.,62.,.69)),
           (265.8,Cam((35.1,27.75,203.5),18.,53.,23.,.674)),(270.,Cam((35.1,27.75,202.5),16.5,81.,12.,.681)),
           (275.2,Cam((35.1,27.75,203.),19.,123.,6.,.684)),(280.,Cam((35.1,27.75,203.5),20.,136.,1.,.684)),
           (285.,Cam((35.1,27.75,203.5),19.,115.,-8.,.682)),(290.3,Cam((35.1,27.75,203.6),20.,87.,0.,.68)),
           (295.9,Cam((35.1,27.75,202.),15.,66.,6.,.681)),(300.5,Cam((35.1,27.75,202.4),16.,42.,13.,.67)),
           (306.,Cam((35.1,27.75,203.5),20.,9.,6.,.681)),(310.4,Cam((35.1,27.75,203.4),20.,-31.,4.,.685)),
           (315.8,Cam((35.1,27.75,203.),22.,-60.,8.,.679)),(320.7,Cam((21.,0.,200.),183.,-66.,34.,.682)),
           (325.5,Cam((12.,0.,199.),233.,-29.,56.,.679)),(330.1,Cam((15.,0.,197.),189.,-16.,45.,.677)),
           (335.6,Cam((10.,0.,196.),123.,-17.,33.,.68)),(339.,Cam((9.,0.,195.),135.,-42.,21.,.676)),
           (344.2,Cam((16.,0.,177.),268.,-96.,-19.,.678)),(348.7,Cam((40.,0.,168.),116.,-67.,-67.,.673)),
           (352.6,Cam((44.,0.,167.),45.,-34.,-43.,.68)),(357.4,Cam((44.,0.,167.),41.,9.,-14.,.685)),
           (362.3,Cam((44.,0.,167.),49.,54.,-27.,.681)),(367.5,Cam((33.,0.,168.),118.,89.,-18.,.682)),
           (372.6,Cam((14.,0.,165.),310.,50.,8.,.668)),(377.,Cam((11.,0.,118.),473.,34.,15.,.649)),(381.,HOME))

    @staticmethod
    def register(g):
        F.attach(g)

    def prepare(self):
        g=self.g
        self.sources=F.files()
        self.receipt=F.evidence(g)
        self.upper=[q["upper"] for q in g.relay["cases"]]
        self.cases=g.relay["cases"]
        self.stereo=g.flow["stereo"]
        self.drive=g.flow["drive"]
        self.panel=g.flow["audio"]
        self.dose=g.control
        self.base=g.world
        self.both=g.starts("Stereo_")&~g.starts("Stereo_Flex_","Stereo_Pad_","Stereo_Bridge")
        self.near=g.select(lambda k,r:"_Left" in k)&self.both
        self.far=self.both&~self.near
        self.baffles=g.starts("Stereo_Seal_","Stereo_Barrel_","Stereo_Gland_","Stereo_Seats_","Stereo_Cell_","Stereo_Backstop_")
        self.dies=g.starts("Stereo_Die_")
        self.obscure=g.starts("Stereo_Frit_","Stereo_Face_")
        self.mount=g.starts("Fastener_Yaw_")
        self.basis=g.starts("Neck_","Yaw_Seating_")|self.mount
        self.rotor=self.roles("yaw_rotor")
        self.mag=g.named("Head_Yaw_Magnets")
        self.shell=self.rotor&~self.mag
        self.outer=g.starts("Head_Yaw_")|g.starts("PCB_Encoder_")
        self.fixed=g.starts("Head_Yaw_Winding_","Head_Yaw_Stator")
        self.wind=[g.starts("Head_Yaw_Winding_"+str(j+1).zfill(2)) for j in range(12)]
        self.probe=g.starts("PCB_Encoder_H")
        self.card=g.starts("PCB_Encoder_")&~self.probe
        self.bearings=g.starts("Head_Yaw_Bearing")
        self.trackgear=self.outer&~(self.rotor|self.fixed|self.probe|self.card|self.bearings)
        self.neck=self.head&self.exterior
        self.tubes=g.starts("Head_Prime_")
        self.lenses=g.starts("Head_Prime_Glass_")
        self.reflect=g.named("Head_Prime_Window","Head_Prime_Ferrule","Head_Prime_Lip")
        self.plate=g.named(F.SENSOR)
        self.sensor=g.starts("PCB_Sensor_")
        self.uppercase=g.named(F.CAP)
        self.chips=g.named("chips")
        self.tool=g.named("tool")
        self.oldcap=g.named("cap02")
        self.rev=g.named("cap03")
        self.final=g.named("iris01")
        self.parts=[(g.starts(n+"_Head_Prime_Glass_"),g.starts(n+"_Head_Prime_Lip",n+"_Head_Prime_Ferrule"),
                     g.starts(n+"_Head_Prime_Iris",n+"_Head_Prime_IR")) for n in F.FRAMES]
        self.initial=g.starts("before_Head_Mic1_")
        self.oldweb=g.named("before_Head_Mic1_Screen")
        self.mics=[g.starts("Head_Mic"+str(j)+"_","PCB_Mic"+str(j)+"_") for j in (1,2,3)]
        self.ears=self.mics[0]|self.mics[1]|self.mics[2]
        self.diaphragm=g.named(*[f"PCB_Mic{j}_U1_Diaphragm" for j in (1,2,3)])
        self.screen=g.named("Head_Mic1_Screen")
        self.ch1=self.mics[0]&g.starts("Head_Mic1_")
        self.set1=self.mics[0]&~self.ch1
        self.zif=g.starts("Head_Flex_Mic")
        self.pcb=g.starts("PCB_CPU_")
        self.codec=g.starts("PCB_CPU_U6_")
        self.loud=g.starts("Head_Speaker_")
        self.leads=g.starts("Head_Speaker_Line_","Head_Speaker_Tube_","Head_Speaker_Plug_","Head_Speaker_Rear")
        self.cone=g.named("Head_Speaker_Cone","Head_Speaker_Dome")
        self.surround=g.named("Head_Speaker_Grille","Head_Speaker_Foam","Head_Speaker_Tray","Head_Speaker_Mount")
        self.coil=g.named("Head_Speaker_Coil")
        self.shellpieces=self.exterior&~self.neck&~self.both
        self.readout=self.g.noise
        self.stations=g.relay["cases"][-1]["admit"]
        self.meshshift=self.panel["ports"][1]["film_mm"]-self.panel["ports"][0]["film_mm"]
        self.angle=self.drive["angles"][0][0]-self.drive["angles"][1][0]
        ensure(self.mount.sum()==3 and all(mask.sum() for mask in self.wind),"motor selection")
        ensure(self.screen.sum()==1 and self.oldweb.sum()==1 and self.plate.sum()==1 and self.codec.any(),"transducers")
        ensure(len(self.g.ray)==5 and len(self.g.scatter)==89,"upper field")
        self.conclusion=(("偏航峰速  /  假设气隙磁密 0.19 T",f"{self.drive['trajectory']['peak_rads']:.2f} rad/s",GOLD),
                         ("八个方向  /  588 nm",f"{self.stations:,} 次采样通过",CYAN),
                         ("三麦   /   100 Hz 至 6 kHz",f"模型最大偏差 {max(g.deviation):.2f} dB",MINT))

    def hero_shot(self,s,k,t):
        s.cam=position(HOME,replace(HOME,span=457.,az=22.5-ramp(t,0.,4.)*6.,el=21.,cx=.627),k)
        s.body(1.-.215*k,.84*k)
        s.show(self.neck|self.both,1.,2)
        s.mark(self.tubes|self.obscure,.74*k,WARM)
        s.mark(self.basis,.46*k,ICE)
        for j,q in enumerate(self.g.ports):
            s.pin(q,a=k,c=CYAN,r=9.)
        s.pin(self.g.optic+[55.,0.,0.],a=k,c=GOLD,r=30.)

    def hero_graph(self,p,a):
        p.save(a,label="hero")
        caption(p,396,"装回头壳，光线还能通过吗？",PAPER,1.,34)
        comparison(p,self.upper,539)
        caption(p,842,f"同一上角   /   每轮 {len(self.g.scatter)} 条光线",SOFT,1.,29)
        p.restore()

    def eyes(self,s,t):
        g=self.g
        clear=gate(t,9.,40.4,4.3)
        local=gate(t,15.,39.9,4.7)
        live=gate(t,7.,43.5,3.)
        away=gate(t,18.,39.1,4.)
        s.show(self.shellpieces,1.-.985*clear,2,.33*clear)
        s.show(self.neck,1.-clear,2,.31*clear)
        s.show(self.far&self.exterior,1.-away,0)
        s.show(self.near&self.exterior,1.,0)
        s.show(self.far&~self.exterior,live*(1.-away),0)
        s.show(self.near&~self.exterior,live,0)
        s.show(self.near&self.baffles,1.-.95*local,1)
        s.show(self.near&self.obscure,1.-.71*local,1)
        s.mark(self.obscure,.61*gate(t,1.,20.,3.),WARM)
        s.mark(g.starts("Stereo_Window_"),.66*gate(t,6.3,22.,3.),ICE)
        s.mark(self.tubes,.49*gate(t,4.,9.5,1.6),ICE)
        s.mark(self.near&g.starts("Stereo_L"),.32*local,ICE)
        s.mark(self.dies,.65*live,ICE)
        for i,pt in enumerate(g.sense):
            h=gate(t,1.8,5.7,1.3)+gate(t,10.,21.,2.3)
            s.pin(pt,a=h,c=GOLD,r=15.)
        s.pin(g.optic+[55.,0.,0.],a=gate(t,4.,9.4,2.),c=CYAN,r=19.)
        s.overlay(border,s.cam,*g.sense,gate(t,11.3,20.9,2.1),CYAN)
        h=gate(t,26.7,34.9,3.4)
        s.overlay(cross,s.cam,g.scale,g.sense[0],g.world,h,gate(t,23.6,36.3,2.4))
        s.metrics["pupil_translation_mm"]=1.7*h

    def axis_motion(self,s,t):
        g=self.g
        enter=gate(t,40.3,85.,5.4)
        drop=gate(t,43.,81.1,4.4)
        pose=self.dose["regulated"]
        current=path_time(t,pose)
        rotation=np.interp(current,pose[:,0],pose[:,1]) if t>84.85 else hall_angle(t)
        s.warp(self.neck|self.rotor,axis_angle((0.,0.,1.),np.deg2rad(rotation),g.world))
        s.warp(self.roles("yaw_cage"),axis_angle((0.,0.,1.),np.deg2rad(rotation*.5),g.world))
        fade=gate(t,40.1,370.,6.3)
        inhead=gate(t,40.5,84.9,5.)
        s.show(self.both&self.exterior,1.-fade,2,.48*fade)
        s.show(self.shellpieces&~self.basis,1.-.974*fade,2,.65*fade)
        s.show(self.basis,1.-.992*gate(t,46.,83.4,4.3),1,.14)
        s.show(self.neck,1.-inhead,2,.15*inhead)
        s.mark(self.mount,.82*gate(t,40.,50.,3.),WARM)
        for j in range(3):
            if t<50.:
                s.pin(s.fix("Fastener_Yaw_"+str(j+1)),a=step(t,41.6+j,49.,1.,2.),c=GOLD,r=14.)
        s.show(self.outer&~self.exterior,enter,0)
        s.show(self.fixed,enter,0)
        s.show(self.trackgear,enter*(1.-.91*drop),1)
        s.show(self.bearings,enter*(1.-.9*drop),1)
        s.show(self.mag,enter,0)
        s.show(self.shell,enter*(1.-.82*drop),1)
        s.show(self.shell&self.exterior,1.-.82*drop,1)
        s.mark(self.mag,.64*enter,ICE)
        pick=gate(t,47.1,64.6,3.)
        drift=gate(t,50.1,61.6,2.8)
        s.show(self.card,enter*(1.-.89*pick),1)
        s.show(self.probe,enter,0)
        s.warp(self.probe,axis_angle((0.,0.,1.),np.deg2rad(drift*self.angle),g.world))
        s.mark(self.probe,.74*pick,WARM)
        for j in range(3):
            s.pin(s.fix("PCB_Encoder_H%d_Case"%(j+1)),a=pick,c=tint(CYAN,GOLD,drift),r=17.)
        flux=self.dose["hall1"]
        point=int(np.rint(hall_angle(t)*14.))%720
        st=int(flux[point,5])
        code=((0,1,-1),(1,0,-1),(1,-1,0),(0,-1,1),(-1,0,1),(-1,1,0))
        for i,mask in enumerate(self.wind):
            phase="AacCBbaACcbB"[i]
            state=code[st]["ABC".index(phase.upper())]*(1 if phase.isupper() else -1)
            s.mark(mask,(.24+.59*abs(state))*gate(t,61.,79.1,2.6),WARM if state>0 else ICE)
        s.metrics.update(yaw_deg=float(rotation),hall_step=st+1,offset_deg=drift*self.angle)

    def optics(self,s,t):
        g=self.g
        out=gate(t,110.,248.8,4.6)
        enter=gate(t,110.1,133.7,5.8)
        frame=gate(t,168.9,183.74,4.4)
        view=gate(t,112.,246.8,4.1)
        focus=gate(t,116.,246.,4.1)
        if t<119.:
            s.show(self.basis,1.-out,2,.15)
            s.show((self.both|self.shellpieces)&self.exterior&~self.basis,(1.-out)*.026,2,.65)
        s.show(self.neck&~(self.tubes|self.uppercase),1.-out+frame*.29,2)
        s.show(self.uppercase,1.-out,2)
        s.show(self.tubes&self.exterior&~(self.lenses|self.reflect),1.-out,2)
        s.show(self.lenses&self.exterior,1.-view,2)
        s.show(self.reflect&self.exterior,1.-view,2)
        s.show(self.sensor&~self.plate,view*(1.-.83*focus)*(1.-step(t,123.,219.,4.6,5.8)),1)
        s.show(self.plate,view,0)
        s.mark(self.plate,.51*view,WARM)
        for i,(crystal,rim,stop) in enumerate(self.parts):
            k=(gate(t,128.,148.9,2.9),gate(t,146.,162.6,2.9),enter*(1.-growth(t,128.,2.9))+step(t,159.7,246.8,2.9,4.1))[i]
            j=gate(t,114.,120.5,2.6)
            see=gate(t,119.,245.,3.)
            layer=(1,2,0)[i]
            s.show(crystal,k*(1.-.56*see-.23*j),layer)
            s.show(stop,k*.92,layer)
            s.show(rim,k*(1.-.82*see+.79*gate(t,152.7,166.6,2.7)),layer)
            s.mark(crystal,.5*k,ICE)
            s.mark(stop,.64,WARM)
            s.mark(rim,.65,JADE if i==2 else HOT)
        if t<131.:
            for i in range(7):
                a=gate(t,112.8+i*.55,117.2+i*.55,1.1)
                use=g.named("lens05_Head_Prime_Glass_"+str(i+1))
                s.mark(use,.48+.42*a,np.array(ICE)*(1.-a)+np.array(WARM)*a)
        old=step(t,130.7,145.95,4.,2.65)
        v=step(t,170.,195.,3.6,3.)
        cut=step(t,192.,245.2,3.,3.7)
        s.show(self.oldcap,old*(.14+.21*gate(t,134.2,145.4,3.)),2)
        s.show(self.rev,v*(.34+.52*gate(t,171.3,184.,3.6)),1)
        s.show(self.final,cut*(.19+.42*gate(t,191.9,212.4,3.9)),2)
        carve=gate(t,183.8,192.,2.86)
        s.show(self.tool,carve*.39,2)
        s.mark(self.tool,.67,ICE)
        s.shift(self.tool,(9.*(1.-growth(t,185.7,4.3)),0.,0.))
        k=step(t,183.3,210.8,3.6,3.8)
        s.show(self.chips,k,0)
        s.mark(self.chips,.92,HOT)
        s.shift(self.chips,(7.9*growth(t,191.1,4.8),0.,2.9*growth(t,191.1,4.8)))
        if 117.<t<132.:
            axis=(g.axis,np.ones(len(g.axis),bool))
            s.overlay(projected,s.cam,axis,gate(t,117.6,131.5,2.5),growth(t,118.,6.),2.2,CYAN)
        for i,(on,off) in enumerate([(134.,146.),(149.,160.),(162.4,172.),(174.,184.9),(210.4,223.)]):
            if on<t<off:
                h=gate(t,on,off,2.1)
                s.overlay(projected,s.cam,g.ray[F.PROGRAM[i]],h,growth(t,on+.17,4.),2.68,MINT)
                if i in (0,3):
                    stop,admit=g.ray[F.PROGRAM[i]]
                    spot=stop[~admit,-1].mean(0)
                    s.pin(spot,a=gate(t,on+4.2,off,1.2),c=RED,r=28.)
        if 222.<t<236.:
            a=gate(t,222.3,235.8,1.94)
            h=.04*gate(t,225.5,234.6,3.)
            s.shift(self.parts[2][0]|self.parts[2][1]|self.parts[2][2],(-h,0.,0.))
            data=g.ray["assembly02"][0]-[h,0.,0.]
            s.overlay(projected,s.cam,(data,np.ones(len(data),bool)),a,1.,2.36,GOLD)
            s.metrics["retract_mm"]=h
        if 235.<t<247.6:
            fan=g.fan.copy()
            az=-math.atan2(3.,4.)
            c,z=math.cos(az),math.sin(az)
            fan=(fan-g.optic)@np.array([[1.,0.,0.],[0.,c,z],[0.,-z,c]])+g.optic
            a=gate(t,235.7,246.8,2.4)
            s.overlay(projected,s.cam,(fan,np.ones(len(fan),bool)),a,growth(t,236.,4.9),3.19,CYAN)

    def voice(self,s,t):
        g=self.g
        passage=gate(t,259.2,343.85,4.7)
        at=gate(t,260.4,319.5,4.)
        all_open=gate(t,315.1,342.6,5.2)
        early=gate(t,268.,306.1,4.2)
        first=gate(t,260.,343.1,4.3)
        if t<259.:
            s.show(self.neck,1.,2)
        s.show(self.neck&~self.ears,1.-passage+.19*all_open,2,.18*passage)
        s.show(self.ears&self.exterior,1.-passage,1)
        s.show(self.ears&~self.mics[0],max(1.-passage,all_open) if t>319. else all_open,0)
        s.show((self.ears&self.exterior)&~self.mics[0],max(1.-passage,all_open),1)
        if t>342.:
            s.show((self.ears&~self.exterior)&~self.mics[0],all_open,0)
        primary=max(1.-passage,first)
        s.show(self.ch1,primary*(1.-early)*(1.-.59*at),1)
        s.mark(self.ch1,.43*at,ICE)
        s.show(self.screen,primary*(1.-early),1)
        s.mark(self.screen,.62*first,ICE)
        s.show(self.set1,first*(1.-.82*at),0)
        s.show(self.diaphragm&self.set1,first,0)
        s.mark(self.diaphragm,.84*first,WARM)
        dim=gate(t,287.8,302.6,2.6)
        s.show(self.initial,early*(.26-.21*dim),2)
        s.show(self.oldweb,early*(.89-.79*dim),2)
        s.mark(self.oldweb,.84*early,WARM)
        s.show(self.zif,all_open,0)
        s.show(self.pcb,gate(t,324.,343.5,5.4),1)
        s.mark(self.zif,.66*gate(t,328.,343.,3.2),ICE)
        s.mark(self.codec,.85*gate(t,331.,343.,3.2),WARM)
        region=gate(t,261.,275.,2.)
        if region:
            u=growth(t,262.5,8.9)
            pt=g.ports[0]+(g.caps[0]-g.ports[0])*u
            s.overlay(border,s.cam,g.ports[0],pt,region,CYAN)
        for j,p in enumerate(g.ports):
            a=gate(t,249.8+j*1.75,262.,1.9)+gate(t,319.+j*1.6,334.,1.9)
            if a:
                s.pin(p,a=a,c=(GOLD,CYAN,MINT)[j],r=15.)
        if 272.<t<319.:
            for j,(cue,stop,hz) in enumerate(((272.3,290.,9190),(287.4,302.9,13240),(302.1,318.9,6000))):
                if cue<t<stop:
                    h=gate(t,cue,stop,2.34)
                    k=solve(t,(cue,.0),(cue+5.,1.),(stop-4.,.0),(stop,1.))
                    s.overlay(acoustics,s.cam,g.caps[0],g.control[f"path{j}_{hz}"],h,k)
        if t>341.:
            expose=gate(t,347.4,371.9,4.4)
            visible=gate(t,345.6,371.4,4.6)
            s.show(self.neck&~self.ears,(1.-passage+.19*all_open)*(1.-expose),2,.18*passage+.31*expose)
            s.show(self.loud,visible,0)
            s.show(self.leads,visible*step(t,346.,368.,4.,4.)*.23,1,.31)
            s.show(self.surround,visible*(1.-.92*gate(t,350.,365.6,3.9)),1)
            s.mark(self.surround,.44*visible,WARM)
            s.mark(self.cone,.84*visible,ICE)
            s.mark(self.coil,.77*visible,WARM)
            s.show(self.shellpieces|self.both&self.exterior,growth(t,366.4,7.),2)
            s.pin(s.fix("Head_Speaker_Dome"),a=gate(t,344.,350.,1.8),c=GOLD,r=22.)

    def animate(self,s,t):
        s.ground=1.-gate(t,3.,380.9,5.6)
        s.limit=.506
        if t<40.:
            self.eyes(s,t)
        elif t<109.:
            self.axis_motion(s,t)
        elif t<249.:
            self.optics(s,t)
        else:
            self.voice(s,t)

    def draw_locate(self,p,t):
        caption(p,398,"先别把头上的两盏灯当成双目。",PAPER,1.,32)
        row(p,520,"机身前方","双目感知",GOLD,growth(t,1.7))
        row(p,608,"头部中央","主摄镜头",CYAN,growth(t,4.3))
        caption(p,781,"先量下方这一对。",PAPER,growth(t,7.),37)
        p.note("实拍校对外部位置。看不到的镜组、驱动和声腔按重建模型验证。")

    def draw_baseline(self,p,t):
        caption(p,392,"从左边的感光面量到右边。",PAPER,1.,35)
        caption(p,488,f"{self.stereo['baseline']:.2f} mm",GOLD,growth(t,11.8),53)
        row(p,634,"每眼感光芯片","SC035HGS",PAPER,growth(t,13.5))
        row(p,708,"每片焊球","32 个",CYAN,growth(t,15.6))
        row(p,782,"单眼带宽上界",f"{self.stereo['budget']:.2f} Mbit/s",CYAN,growth(t,17.7))
        caption(p,885,"按 90 Mbit/s 分配会过载。",RED,growth(t,19.8),28)
        p.note("单眼按 640 × 480、10 bit、最高 30.1 帧/秒和 35% 开销估算。")

    def draw_pupil(self,p,t):
        z=self.dose["stereo"][0]
        u=gate(t,26.7,34.9,3.4)
        x=1.7*u
        gap=np.interp(x,z[0,0]-z[:,0],z[:,2])
        caption(p,393,"入瞳后退距离与窗口余量  /  mm",SOFT,1.,28)
        q=unit_chart(p,480,205,(0.,1.7),(-1.,2.),[0.,.5,1.,1.5],[-1.,0.,1.,2.])
        q.limit(0.)
        q.trace(z[0,0]-z[:,0],z[:,2],CYAN,1.,a=.66,mark=False)
        p.dot(q.x(x),q.y(gap),9.3,MINT if gap>0. else RED)
        row(p,756,"入瞳后退",f"{x:.2f} mm",PAPER)
        row(p,832,"窗口边缘余量",f"{gap:+.2f} mm",MINT if gap>0. else RED)
        p.note("按 1.54 mm 等距焦距估算视场。光束越过遮光边，余量就变成负数。")

    def draw_mount(self,p,t):
        caption(p,394,"从机身往上看，先找紧固点。",PAPER,1.,34)
        row(p,502,"早期模型","4 点固定",SOFT,growth(t,38.3))
        row(p,586,"拆机视角","3 处螺钉",GOLD,growth(t,41.7))
        caption(p,715,"用三处螺钉重新定位颈座。",PAPER,growth(t,43.8),33)
        caption(p,808,"绕竖轴转动，跟到内部电机。",CYAN,growth(t,46.2),29)
        p.note("这里验证偏航。独立俯仰和滚转机构仍缺实物证据。")

    def draw_align(self,p,t):
        a,b=self.drive["angles"]
        h=gate(t,50.1,61.6,2.8)
        caption(p,392,"霍尔传感器用磁场读转子位置。",PAPER,1.,31)
        row(p,495,"第一只安装角",f"{b[0]+h*self.angle:.2f}°",GOLD)
        caption(p,581,"相同扰动下的最小转矩系数",SOFT,growth(t,52.3),27)
        p.bars((("原位置",a[1],RED),("调整后",b[1],CYAN)),y=654,w=545,h=77,k=growth(t,53.2,4.),a=growth(t,52.8))
        caption(p,846,"最不利的位置，也能留出更多转矩。",MINT,growth(t,58.),28)
        p.note("三个传感器相隔 120°。系数用来比较换相位置，转矩还要乘磁场和电流项。")

    def draw_phase(self,p,t):
        marks=self.dose["hall1"]
        qvalue=hall_angle(t)
        i=min(719,round(qvalue*14.))
        caption(p,390,"转角  /  度     三路轴向磁场  /  mT",SOFT,1.,28)
        q=unit_chart(p,476,212,(0.,52.),(-40.,40.),[0.,10.,20.,30.,40.,50.],[-40.,-20.,0.,20.,40.])
        for j,col in enumerate((GOLD,CYAN,MINT)):
            q.trace(marks[::3,0],marks[::3,j+1],col,1.,a=.8,mark=False)
            p.dot(q.x(marks[i,0]),q.y(marks[i,j+1]),6.8,col)
        p.line(q.x(qvalue),476,q.x(qvalue),688,PAPER,.52,1.87)
        row(p,763,"霍尔编码",f"{int(marks[i,4]):03b}    →    第 {int(marks[i,5])+1} 组",GOLD)
        flag(p,t,846,False,"交换两根相线，局部转矩反向",73.6)
        p.note("14 极、12 组绕组。转子每转约 51.43°，三路磁信号走完一个电周期。")

    def draw_load(self,p,t):
        v=self.drive
        d=v["trajectory"]
        caption(p,398,"固定气隙磁场和阻力，先跑原轨迹。",PAPER,1.,31)
        row(p,489,"假设磁密",f"{d['field_T']:.2f} T",SOFT,growth(t,78.7))
        row(p,557,"阻力矩",f"{d['drag']*1000:.3f} mN·m",PAPER,growth(t,80.6))
        row(p,625,"峰速","5.00 rad/s",GOLD,growth(t,82.2))
        row(p,693,"相电流峰值",f"{v['before']:.3f} A",RED,growth(t,84.1))
        flag(p,t,819,False,f"超过 {v['limit']:.3f} A 设计限幅",86.7)
        p.note("惯量乘角加速度，再加阻力矩。除以转矩常数就得到所需相电流。")

    def draw_drive(self,p,t):
        a=self.dose["initial"]
        b=self.dose["regulated"]
        qval=path_time(t,b)
        caption(p,390,"时间  /  s     相电流绝对值  /  A",SOFT,1.,28)
        q=unit_chart(p,472,207,(0.,25.),(0.,1.5),[0.,5.,10.,15.,20.,25.],[0.,.5,1.,1.5])
        q.limit(self.drive["limit"],GOLD)
        q.trace(a[::10,0],abs(a[::10,4]),RED,1.,a=.59,mark=False)
        q.trace(b[::13,0],abs(b[::13,4]),CYAN,qval/b[-1,0])
        row(p,754,"原轨迹",f"{a[-1,0]:.2f} s   /   {self.drive['before']:.3f} A",RED)
        row(p,820,"放慢后",f"{b[-1,0]:.2f} s   /   {self.drive['trajectory']['A']:.3f} A",CYAN)
        caption(p,899,"峰速降到 2.80 rad/s，转动角度保持。",MINT,growth(t,97.6),26)
        p.note("蓝线跟随右侧轨迹。两次计算都含 8% 惯量余量，未计实机跟踪误差。")

    def draw_glass(self,p,t):
        caption(p,396,"两盏灯之间，才是主摄。",PAPER,1.,37)
        row(p,501,"对角视场目标","155°",GOLD,growth(t,109.))
        row(p,577,"镜片与折射面","7 片   /   14 面",CYAN,growth(t,111.7))
        row(p,653,"计算波长","588 nm",PAPER,growth(t,113.4))
        row(p,729,"近轴光圈",f"f/{self.g.ring:.1f}",PAPER,growth(t,115.))
        caption(p,855,"先让一束轴上光穿过镜组。",CYAN,growth(t,117.2),29)
        p.note("镜片曲面和折射率来自重建处方。单色校核不覆盖色差和真实画质。")

    def draw_merit(self,p,t):
        caption(p,391,"把偏差合成一组残差。",PAPER,1.,34)
        p.code(80,471,"SciPy   /   prime_fit.py",["x[stage] = update","return merit(x,fields,blur,aim,stop,w)","q = least_squares(fun, x[stage], …)"],solve(t,(120.8,0.),(123.2,1.),(125.5,2.)),sz=23)
        row(p,677,"光线","出射角与同束发散",CYAN,growth(t,122.2))
        row(p,751,"镜片","厚度、间距和边缘余量",GOLD,growth(t,125.1))
        caption(p,858,"改曲面系数，再沿十四个面追光。",PAPER,growth(t,128.),29)
        p.note("用最小二乘法减小加权残差。镜组能成像后，还要单独查机械遮挡。")

    def draw_early(self,p,t):
        r=self.cases[0]
        caption(p,391,"上角   /   半视场 77.5°",SOFT,1.,29)
        caption(p,480,"0   /   89",RED,growth(t,134.3),57)
        row(p,625,"镜组内部未通过",f"{r['internal']} 条",GOLD,growth(t,136.1))
        row(p,698,"被旧头壳挡住",f"{r['blockers'][F.CAP]} 条",RED,growth(t,138.5))
        flag(p,t,815,False,"上角没有一条到达感光面",140.7)
        p.note("只绘出能通过镜组内部的 79 条候选。红色端点停在第一次碰到的壳面。")

    def draw_move(self,p,t):
        r=self.cases[1]
        m=self.cases[0]
        caption(p,394,"前移 0.937 mm，同时重调曲面。",GOLD,1.,32)
        row(p,493,"镜组内部未通过",f"{m['internal']} 条   →   {r['internal']} 条",MINT,growth(t,147.5))
        row(p,581,"前唇遮挡",f"{r['blockers']['Head_Prime_Lip']} 条",RED,growth(t,150.1))
        row(p,659,"压圈遮挡",f"{r['blockers']['Head_Prime_Ferrule']} 条",RED,growth(t,152.4))
        caption(p,780,f"{r['upper']}   /   89",GOLD,growth(t,154.),57)
        p.note("固定观察同一个上角。绿线到达感光面，红线在镜片前缘停下。")

    def draw_rim(self,p,t):
        score=self.g.plate
        caption(p,391,"压圈内缘最小半径  /  mm",SOFT,1.,29)
        for i,k in enumerate(("lens04","lens05")):
            row(p,491+83*i,("旧压圈","新压圈")[i],f"{score[k+'_Head_Prime_Ferrule']:.3f} mm",(RED,MINT)[i],growth(t,159.4+i*2.3))
        caption(p,688,"前唇、压圈和前片边缘一起修订。",PAPER,growth(t,163.3))
        flag(p,t,800,True,"上角 89 条全部通过",166.2)
        p.note("这一步用旧前框做局部验证。还要装到整机的头壳里再测。")

    def draw_case(self,p,t):
        caption(p,393,"处方和入射方向都保持不变。",PAPER,1.,33)
        comparison(p,self.upper,524,.5+.25*growth(t,173.,3.6))
        flag(p,t,843,False,"89 条都撞到上壳",176.7)
        p.note("装上完整头壳，按每条光线第一次相交的位置标红。同一条只算一次。")

    def draw_tool(self,p,t):
        q=self.g.solid
        caption(p,391,"用圆锥体画出让位区域。",CYAN,1.,32)
        p.code(80,477,"FreeCAD   /   solve_visor.py",["key = 'DorsalFinished'","cut = d.addObject('Part::Cut', key)","cut.Base, cut.Tool = a, b"],solve(t,(184.8,0.),(186.9,1.),(189.6,2.)),sz=23)
        row(p,686,"锥面根部半径",f"{q['radius']:.3f} mm",CYAN,growth(t,186.))
        row(p,755,"距两侧灯腔",f"{min(q['clearance']):.3f} mm",MINT,growth(t,190.8))
        caption(p,855,"红色是两处实际切下的材料。",GOLD,growth(t,193.7),29)
        p.note("圆锥从主摄轴线向外张开，切完后保留与灯腔之间的距离。")

    def draw_balance(self,p,t):
        r=self.g.refine
        a,b,c,d=r["history"][-1]["volumes"]
        caption(p,392,"比较两种算法  /  mm³",SOFT,1.,29)
        row(p,492,"切削前后相减",f"{a-b:.5f}",GOLD,growth(t,198.9))
        row(p,563,"只量红色材料",f"{c:.5f}",CYAN,growth(t,200.5))
        row(p,663,"快速读数相差",f"{abs(self.g.solid['direct_residual']):.6f}",RED,growth(t,202.))
        row(p,734,"精细积分后相差",f"{r['conservative']:.6f}",MINT,growth(t,204.3))
        flag(p,t,836,True,"重开模型，改半径再恢复",206.6)
        p.note("同一套实体换不同积分精度。原壳体积应接近新壳与切除体积之和。")

    def draw_again(self,p,t):
        caption(p,392,"还是原先的上角，还是 89 条。",PAPER,1.,31)
        comparison(p,self.upper,527,.75+.25*growth(t,211.,3.7))
        flag(p,t,828,True,f"八向共 {self.stations:,} 次采样通过",215.8)
        caption(p,910,f"另一对角线横移 0.48 mm，挡住 {self.g.relay['displaced']} 条。",GOLD,growth(t,218.2),25)
        p.note("沿完整的十四个面重新追迹，再用头壳和压圈三角网格逐段求交。")

    def draw_slack(self,p,t):
        a=np.array(self.g.corner["axis_sensitivity"])[:5]
        h=.04*gate(t,225.5,234.6,3.)
        x=np.interp(h,a[:,0],a[:,1])
        caption(p,391,"镜组后移量与最小径向余量  /  mm",SOFT,1.,27)
        q=unit_chart(p,479,212,(0.,.08),(-.22,.2),[0.,.02,.04,.06,.08],[-.2,-.1,0.,.1,.2])
        q.trace(a[:,0],a[:,1],GOLD,1.,a=.84,mark=False)
        q.limit(0.)
        p.dot(q.x(h),q.y(x),8.9,RED if x<0. else MINT)
        row(p,760,"镜组后移",f"{h:.3f} mm",PAPER)
        row(p,838,"径向余量",f"{x:+.5f} mm",RED if x<0. else MINT)
        p.note("按锥口两端估算。余量为负时，不能再保证全部采样方向畅通。")

    def draw_spot(self,p,t):
        caption(p,390,"上角光斑  /  相对质心  /  µm",SOFT,1.,27)
        k=growth(t,237.1,4.3)
        for r in (1,2,3,4,5,6):
            p.dot(345,630,r*29.,STROKE,.56,1.1)
        p.line(147,630,543,630,STROKE,.45,1.2)
        p.line(345,439,345,818,STROKE,.45,1.2)
        p.text("6 µm",539,606,22,SOFT)
        scatter(p,self.g.scatter[:round(k*89)],345,630,29.,CYAN,1.)
        row(p,867,"均方根半径",f"{self.cases[-1]['corner_rms_um']:.3f} µm",GOLD,growth(t,241.2))
        p.note("上方来的光落到感光面下方。光斑只量单色几何像差，未计衍射。")

    def draw_listen(self,p,t):
        caption(p,392,"回到完整头壳，沿顶面找入口。",PAPER,1.,32)
        for j,q in enumerate(self.panel["ports"][1:]):
            row(p,504+j*77,("左前","右前","后方")[j]+"声路",f"{q['depth_mm']:.3f} mm",(GOLD,CYAN,MINT)[j],growth(t,249.8+1.75*j))
        caption(p,812,"入口到振膜，后方短了约 1.36 mm。",PAPER,growth(t,255.9),29)
        p.note("三处长度沿重建声孔中心线测量。先放大金色标记的左前通道。")

    def draw_duct(self,p,t):
        h=growth(t,262.5,8.9)
        caption(p,392,"空气依次经过哪些位置？",PAPER,1.,37)
        for i,(k,d) in enumerate((("顶壳声孔","引入声压"),("阻尼网","限制体积流量"),("导声管与板孔","连接传感器"),("微机电振膜","随声压响应"))):
            row(p,506+78*i,k,d,(PAPER,CYAN,CYAN,GOLD)[i],growth(t,261.7+i*2.5))
        progress(p,80,854,552,h,"外部","振膜",CYAN)
        p.note("先让外壳透明，再沿孔轴进入内部。接下来换回早期声腔做对照。")

    def draw_resonance(self,p,t):
        a=self.readout
        i=int(np.argmax(a["before"]))
        caption(p,390,"频率  /  kHz     声压变化  /  dB",SOFT,1.,28)
        response(p,a,growth(t,275.8,4.6),0)
        row(p,769,"原声孔峰值",f"{a['hz'][i]/1000:.2f} kHz   /   +{a['before'][i]:.2f} dB",RED,growth(t,279.1))
        caption(p,816,"试听同一声源   /   原声孔模型",SOFT,1.,23)
        chamber(p,865)
        p.note("按每一小段的长度、半径和损耗传递声压。右侧是 9.19 kHz 的局部分布。")

    def draw_crop(self,p,t):
        a=self.readout
        i=int(np.argmax(a["cropped"]))
        caption(p,389,"导声孔缩短 2.5 mm   /   kHz 与 dB",SOFT,1.,28)
        response(p,a,growth(t,288.7,4.4),1)
        row(p,772,"峰值移到",f"{a['hz'][i]/1000:.2f} kHz   /   +{a['cropped'][i]:.2f} dB",GOLD,growth(t,292.1))
        caption(p,818,"试听同一声源   /   缩短空气柱",SOFT,1.,23)
        chamber(p,867)
        p.note("只缩短声学模型中的空气柱。峰值搬到更高频率，共振仍在。")

    def draw_screen(self,p,t):
        caption(p,391,"缩短没解决，就改阻尼。",PAPER,1.,35)
        p.code(80,479,"Python   /   voice_line.py",["a, b, c = duct(f, d, r, loss)","p, U = a*p + b*U, c*p + a*U","return 1. / p"],solve(t,(302.2,0.),(305.3,1.),(309.6,2.)),sz=24)
        row(p,684,"膜网向外移",f"{self.meshshift:.3f} mm",GOLD,growth(t,303.6))
        row(p,758,"假设比声阻","520 Pa·s/m",CYAN,growth(t,307.))
        caption(p,808,"试听同一声源   /   新膜网与声腔",SOFT,1.,23)
        chamber(p,858)
        p.note("同时按新腔体重取截面。右侧切到 6 kHz，声阻仍需用实际膜网测量。")

    def draw_band(self,p,t):
        caption(p,392,"100 Hz 至 6 kHz   /   偏差  /   dB",SOFT,1.,27)
        response(p,self.readout,growth(t,315.9,6.7),2,True)
        row(p,762,"左前与右前",f"{max(self.g.deviation[:2]):.3f} dB",CYAN,growth(t,319.6))
        row(p,836,"后方声路",f"{self.g.deviation[2]:.3f} dB",MINT,growth(t,322.8))
        p.note("两条前向曲线几乎重合。各取频带内的最大绝对偏差，尚未实测。")

    def draw_slots(self,p,t):
        caption(p,391,"三路数字麦克风，沿排线回板。",PAPER,1.,32)
        row(p,486,"数字音频时钟","3.072 MHz",CYAN,growth(t,330.2))
        row(p,556,"采样率","48 kHz",PAPER,growth(t,332.1))
        caption(p,674,"把两个通道错放在同一时隙。",PAPER,growth(t,333.3),29)
        flag(p,t,746,False,"通道发生争用",335.2)
        flag(p,t,835,True,"还原时隙，再验采样条件",337.6)
        p.note("用 Z3 检查传输和静音的逻辑条件。实际采集和固件时序仍需上板测试。")

    def draw_exit(self,p,t):
        caption(p,392,"录音从顶部进，放音从下方出。",PAPER,1.,32)
        row(p,505,"扬声器外形","11 × 15 × 2.5 mm",GOLD,growth(t,343.2))
        row(p,582,"底部开口","7 个",CYAN,growth(t,345.5))
        row(p,659,"前腔采样",f"{self.panel['samples']} 点",PAPER,growth(t,348.4))
        caption(p,784,"穿过格栅，落到振膜和音圈。",CYAN,growth(t,350.6),30)
        p.note("这一步查开口和前腔的连通。网布按均匀介质简化，响度需要实测。")

    def draw_power(self,p,t):
        a=self.dose["power"]
        caption(p,391,"电阻  /  Ω     最坏增益下的功率  /  W",SOFT,1.,27)
        q=unit_chart(p,478,209,(6.4,9.6),(.6,1.4),[6.4,7.2,8.,8.8,9.6],[.6,.8,1.,1.2,1.4])
        q.limit(1.,GOLD)
        q.trace(a[:,0],a[:,1],RED,growth(t,354.7,3.7))
        q.trace(a[:,0],a[:,2],CYAN,growth(t,359.8,3.6))
        row(p,769,"2.83 V 有效值",f"最高 {self.panel['uncapped']:.3f} W",RED,growth(t,356.7))
        row(p,846,"2.45 V 有效值",f"最高 {self.panel['peak']:.3f} W",MINT,growth(t,361.2))
        p.note("按纯电阻负载和最大 1.03 倍增益计算。未覆盖阻抗随频率变化和温升。")

    def draw_finish(self,p,t):
        caption(p,393,"每次装回整机，都重做局部测试。",PAPER,1.,32)
        row(p,513,"偏航","看电流与转角",GOLD,growth(t,369.2))
        row(p,595,"主摄","重跑八向采样",CYAN,growth(t,371.3))
        row(p,677,"三麦","分开看三条频响",MINT,growth(t,373.2))
        caption(p,830,"下一步回到实机校准。",PAPER,growth(t,375.4),33)
        p.note("仿真可筛掉不成立的方案。跟踪精度、真实画质和收放音效果要留给实测。")
