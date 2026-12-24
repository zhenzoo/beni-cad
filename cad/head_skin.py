from head_profile import *
from head_card import rim,disk,plate,profile,bop,moved,turned
from industrial import meridian,axis_round

TOP="Head_Cowl_Dorsal"
FLOOR="Head_Cowl_Ventral"
LID="Head_MicroSD_Cover"
CARD="Head_MicroSD_Card"
EYE_BOLT=(16.62,74.46)
PINX,BASE=-23.32,55.69
MIC=[(21.44,27.75),(21.44,-27.75),(-31.87,0.)]
HOLD=[(-32.,-30.),(-32.,30.),(16.,-30.),(16.,30.)]
EARX,EARZ=-15.24,75.8
SPEAKER=(30.21,0.)
TOP_Z=97.67

def cam_bolt(x,y,z,d,length,axis,head=0.,height=0.,tool=0.):
    f=fastener(0.,0.,0.,1,d,length,head,height,tool)
    f.Placement=App.Placement(V(x,y,z),App.Rotation(Y,axis)).multiply(f.Placement)
    return f

def xring(x,x2,y,z,ro,ri):
    return sweep(x,y,z,ro,x2-x).cut(sweep(x-.15,y,z,ri,x2-x+.32))

def foot_vents():
    return [(x,y*i) for i in (-1,1) for x in (25.61,28.84,35.12,38.35) for y in (16.7,22.31)]

def speaker_cuts(z0,z1,r=1.882):
    x,y=SPEAKER
    holes=[]
    for k in range(7):
        a=math.pi*k/3.
        h=0. if k==6 else 4.68
        u,v=x+h*math.sin(a),y+h*math.cos(a)
        pts=[(u+r*math.cos(i*math.pi/3),v+r*math.sin(i*math.pi/3)) for i in range(6)]
        g=profile(pts,z0,z1-z0)
        holes.append(round_edges(g,.191,lambda e:e.BoundBox.ZLength>.001))
    return compound(holes)

def mic_drills():
    return [disk(x,y,.363,94.21,102.1) for x,y in MIC]

def sd_hatch(x0,x1,dev=0.):
    return aperture(x0,x1,0.,SLOT,23.62-2*dev,5.67-2*dev,1.22-dev)

def fan_port(x0,x1,dev):
    return compound([aperture(x0,x1,y,z,w+2*dev,h+2*dev,1.08+dev) for y,z,w,h in vents()])

def counterbore(y):
    a=math.radians(42.)
    d=V(-math.sin(a),0.,-math.cos(a))
    p=V(-38.18,math.copysign(31.911,y),62.91)
    def core(r,t0,t1):
        return Part.makeCylinder(r,t1-t0,p+t0*d,d)
    return p,d,core

def blank():
    inner=housing(1.42)
    outer=housing()
    a=throat(outer.cut(inner))
    postx=[counterbore(y)[2](2.25,4.762,12.4) for x,y in HOLD[:2]]
    g=[plate(x,y,1.747,4.34,54.,57.66,.819) for x,y in foot_vents()]
    top=[disk(PINX,y,.668,95.,98.35) for y in [-5.36,-2.68,0.,2.68,5.36]]
    top+=[disk(PINX,y,1.255,95.,98.35) for y in (-8.58,8.58)]
    a=a.cut(compound(postx+g+top+mic_drills()+[disk(0.,0.,20.61,53.,58.1)]))
    a=a.cut(speaker_cuts(54.,57.66))
    sideholes=compound([cylinder(EARX,EARZ,3.54,36.,44.),cylinder(*EYE_BOLT,2.01,48.,57.)])
    a=a.cut(compound([sideholes,sideholes.mirror(O,Y)]))
    upper,lower=divided(a)
    for k,s in [("upper",upper),("lower",lower)]:
        print(k,len(s.Solids),round(s.Volume,2),s.isValid(),flush=True)
        if len(s.Solids)!=1 or not s.isValid():raise ValueError(k)
    return upper,lower,inner

def skin(b):
    upper,lower,inner=blank()
    b.scope="Head_Housing"
    p=b.put
    p(TOP,upper,"头部上壳与双目灯罩口",WHITE,"后孔侧抽，镜头窗与两灯眼前抽，外表面细喷涂及粗晒纹",
      [FLOOR,"Head_FinL_Insert","Head_FinR_Insert"],"cowl_upper","fastener_bolted",True,True,(0.,0.,53.),
      dimension=dict(Wall=1.42,EyeCentre=Y0*2,EyeBore=PUPIL*2,OpticalDrop=Z0-CAM),mic_xy=MIC,vent_count=len(vents()),lid_center=SLOT)
    p(FLOOR,lower,"头部下壳与颈口",WHITE,"底抽七孔声窗，双列风道开孔，沉头孔沿后肩弧面法向装配",
      [TOP,"Head_Crown"],"cowl_lower","fastener_bolted",True,True,(0.,0.,-48.),
      dimension=dict(Wall=1.42,NeckCut=41.22),audio_ports=7,inlet_count=len(foot_vents()))
    for i in [-1,1]:
        tag="L" if i>0 else "R"
        frame=plate(31.98,i*19.505,17.8,12.318,57.11,57.302,1.13)
        frame=frame.cut(plate(31.98,i*19.505,15.97,10.777,56.8,57.863,.64))
        p("Head_Inlet"+tag+"_PSA",frame,"进风网背胶","BOND_FILM","冲型避空，四周压贴",[FLOOR],"cowl_lower","adhesive_bonded")
        p("Head_Inlet"+tag+"_Mesh",plate(31.98,i*19.505,17.8,12.318,57.302,57.381,1.13),
          "底壳防尘织网","JACKET_INK","聚酯纤维冲切与热压，按外包络表示",["Head_Inlet"+tag+"_PSA"],"cowl_lower","adhesive_bonded")
    trim=fan_port(-43.98,-43.79,.384).cut(fan_port(-44.21,-43.61,.028))
    p("Head_Exhaust_PSA",trim,"排风格栅背胶","BOND_FILM","刀模冲型，围绕风道粘接",[TOP],"cowl_upper","adhesive_bonded")
    p("Head_Exhaust_Mesh",fan_port(-43.79,-43.65,.384),"后壳排风网","JACKET_INK","聚酯薄网，按外包络表示",["Head_Exhaust_PSA"],"cowl_upper","adhesive_bonded")
    supports=[]
    for n,(x,y) in enumerate(HOLD,1):
        parent="Head_Post"+str(n)+"_Foot"
        code="Head_Bed"+str(n)
        brace=disk(x,y,2.895,53.51,64.332).common(inner)
        base=brace
        boss=disk(x,y,2.895,64.332,69.66).cut(disk(x,y,1.79,67.26,71.))
        if n<3:
            origin,dirn,c=counterbore(y)
            mouth=c(2.807,1.71,8.11).common(inner).cut(c(2.25,4.762,10.)).cut(c(1.085,1.,8.613))
            stem=c(2.781,-3.043,1.71)
            rib=plate(-34.98,y*1.039,9.17,4.632,64.332,66.231,1.495)
            nest=stem.fuse(rib).fuse(boss).removeSplitter()
            nest=nest.cut(c(1.638,-2.762,3.459)).cut(c(1.069,-3.3,3.))
            nest=nest.cut(c(3.013,1.71,9.12))
            if len(nest.Solids)!=1:raise RuntimeError(("shoulder",n,len(nest.Solids)))
            base=base.cut(nest).cut(c(2.915,-4.,9.))
            base=base.fuse(mouth)
            boss=nest
            p(code+"_Tap",c(1.617,-2.761,1.696).cut(c(1.028,-3.,2.)),"斜置铜嵌件","BRASS","沿后下圆角的法向热压嵌入",[code+"_Upper"],"card_saddle","heat_stake")
            seat=origin+4.762*dirn
            p(code+"_Screw",cam_bolt(seat.x,seat.y,seat.z,2.,7.,dirn,1.842,1.386,1.437),"后肩 M2×7 螺钉","BLACK_OXIDE",
               "沿后下圆角法向锁紧至上支座",[code,code+"_Tap",FLOOR],"cowl_screw","fastener_bolted",True,True,tuple(dirn*19.),angle_deg=42.)
        p(code,base,"承板支座下段 "+str(n),WHITE,"随底壳成形，底缘设支承肩",[FLOOR],"cowl_lower","molded",False,True)
        p(code+"_Upper",boss,"承板支座上段 "+str(n),"PA6_GF30","上下定位面止挡，嵌件热压，避空板底",[code,parent],"card_saddle","clamped",False,True)
    b.checks["skin"]=dict(vent=vents(),bottom=foot_vents(),central=SPEAKER,microphones=MIC,eye_radius=PUPIL,optic=CAM,full=(upper.Volume,lower.Volume))

def fin(b):
    b.scope="Head_Ear_Fittings"
    p=b.put
    x,z=EARX,EARZ
    outer=ear(42.57,50.45)
    relief=section([(.13,72.74),(-14.24,59.01),(-47.2,96.75),(-36.04,108.03)],42.,48.631)
    relief=round_edges(relief,1.923,lambda e:e.BoundBox.YLength>1.)
    relief=relief.cut(cylinder(x,z,6.697,41.,49.66))
    relief=relief.cut(cylinder(x,z,17.619,41.,49.66).cut(cylinder(x,z,16.389,40.,50.)))
    fin=outer.cut(relief).cut(cylinder(x,z,5.14,49.04,53.91)).cut(cylinder(x,z,2.246,40.8,50.))
    washer=ring(x,z,5.92,2.32,42.4,42.57)
    thread=ring(x,z,3.523,2.014,37.25,42.33)
    land=ring(x,z,4.42,3.54,37.26,40.98)
    tip=screw(49.04,50.94)
    spindle=cylinder(x,z,2.,38.04,49.04)
    spindle=spindle.makeChamfer(.218,[e for e in spindle.Edges if e.BoundBox.YMax<38.05])
    for s in (-1,1):
        side="L" if s>0 else "R"
        key="Head_Fin"+side
        put=lambda k,a,title,mat,process,targets,mv,joint,show=False,load=False:p(k,mirror(s,a),title,mat,process,targets,mv+side,joint,show,load,(0.,s*22.,0.))
        put(key+"_Boss",land,"天线耳嵌件座",WHITE,"上壳一体加强筋",[TOP],"fin_base","molded",False,True)
        put(key+"_Insert",thread,"耳座 M4 螺纹衬套","BRASS","热压成形，端面低于壳面",[key+"_Boss",TOP],"fin_base","heat_stake",True,True)
        put(key+"_Pad",washer,"天线耳缓冲垫","SILICONE_SEAL","压紧限制轴向串动",[key,TOP],"fin","clamped")
        put(key,fin,"橙色天线耳",AMBER,"内侧抽芯，环形与悬臂加强，缎面喷涂",[key+"_Pad",key+"_Spindle"],"fin","fastener_bolted",True)
        put(key+"_Spindle",spindle,"耳扣螺纹杆","NI_STEEL","钢体滚丝，头部包覆注塑",[key+"_Insert",key+"_Grip"],"fin_screw","fastener_bolted",False,True)
        put(key+"_Grip",tip,"橙色一字手拧帽",AMBER,"厚注塑一字槽与钢杆包覆成形",[key+"_Spindle",key],"fin_screw","overmould",True,True)
        lock_y=Y0+EYES-2.242
        lock=cam_bolt(EYE_BOLT[0],lock_y,EYE_BOLT[1],2.,6.,Y,1.699,1.108,1.427)
        anchor=ring(*EYE_BOLT,2.485,1.021,lock_y-6.463,lock_y)
        anchor=anchor.common(housing(1.42))
        seat=ring(*EYE_BOLT,1.957,1.021,lock_y-.30,lock_y).cut(housing(1.42))
        put("Head_Eye"+side+"_Socket",anchor.fuse(seat).removeSplitter(),"灯杯侧向螺钉座",WHITE,"外侧滑块，内壁设加强柱",[FLOOR],"side_base","molded",False,True)
        put("Head_Eye"+side+"_Lock",lock,"灯杯侧边 M2 内六角","BLACK_OXIDE","由外向内拧紧，螺钉头隐藏于侧孔",["Head_Eye"+side+"_Socket",TOP,FLOOR],"side_lock","fastener_bolted",True,True)

def build(b):
    skin(b)
    fin(b)
