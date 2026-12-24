from head_swivel import *
from rotary import RACES,radial_bearing
from industrial import meridian

CLIP="Head_Yaw_Retainer"
GROOVE="Head_Yaw_Locknut"
FIXED_SEAT="Head_Yaw_Bond"
SPLIT=HARD*.5
PIN_ARC=3.
INNER_TRACK=(17.26,18.291)
OUTER_TRACK=(18.95,19.893)
WIDTH=1.347
D0=58.641
D1=D0+4.228
BALL=.794
BREF="https://www.smbbearings.com/firebrick/ckeditor/plugins/upload/Uploads/Documents/bearingpdfs/6704ZZ-thin-section-bearing-20x27x4mm.pdf"
CENTER_BORE=8.61

def polar_section(start,stop,a0,a1,z0,z1):
    s=sector(0.,0.,start,stop,math.radians(a0),math.radians(a1),-z1,-z0)
    return bop(s,X,-90.)

def repeat_z(piece,n,phase=0.):
    return compound([turned(piece,phase+i*360./n) for i in range(n)])

def crown(b):
    anchor(b)
    p=b.put
    crown=meridian([[(20.464,47.16),(22.172,47.16)],
        [(22.172,47.16),(22.782,47.16),(22.814,47.51),(22.814,48.361)],
        [(22.814,48.361),(22.814,53.326),(24.282,55.69),(27.42,55.69)],
        [(27.42,55.69),(20.464,55.69)],[(20.464,55.69),(20.464,47.16)]])
    crown=bop(crown,X,90.)
    p(CROWN,crown,"头部下颈罩",WHITE,"回转内芯脱模，曲面切向接入头壳，内径粘接隔振带",[FLOOR,BELL],R,"ultrasonic",True,True,
        dimension=dict(LipClearance=.62,Diameter=45.628))
    p("Head_Yaw_Band",rim(0.,0.,20.464,CUP,49.631,55.52),"转杯贴合带","BOND_FILM","薄膜滚压于定位面，避让机械限位",[BELL,CROWN],R,"adhesive_bonded",False,True)
    p("Head_Yaw_Rim",rim(0.,0.,22.949,20.423,57.11,58.436),"头壳内侧止推肩","PA6_GF30","热铆定位，外圈承压",[FLOOR,BELL],R,"heat_stake",False,True)
    p("Head_Yaw_Clamp",rim(0.,0.,21.423,19.79,58.436,59.358),"内侧压环","NI_STEEL","压入转杯外槽，与止推肩轴向夹紧",["Head_Yaw_Rim",BELL],R,"clamped",False,True)
    z=46.62
    p(FIXED_SEAT,rim(0.,0.,20.386,14.03,46.54,z),"轴座固定膜","BOND_FILM","轴座底面胶膜定厚，避开三个轴向 M2 孔",[BASE_PLATE,STEM],F,"adhesive_bonded",False,True)
    shaft=fused([rim(0.,0.,20.386,CENTER_BORE,z,47.71),rim(0.,0.,10.861,CENTER_BORE,47.48,D0),
            rim(0.,0.,10.,CENTER_BORE,D0-.159,D1+4.81)])
    for lo,hi in ((-79.,-51.),(-30.,4.4)):
        vent=polar_section(7.92,11.24,lo,hi,47.752,49.178)
        vent=round_edges(vent,.246,lambda e:e.BoundBox.ZLength<.00002 and e.Length<3.54)
        shaft=shaft.cut(vent)
    p(STEM,shaft,"中空偏航轴","ALU_6061","精车轴承台肩，两处径向出线槽铣圆角，硬质阳极后精磨，底面胶接",
          [FIXED_SEAT,YOKE,RACE+"1_Inner"],F,"adhesive_bonded",False,True,dimension=dict(Bore=CENTER_BORE*2,Journal=20.))
    nut=rim(0.,0.,10.809,10.023,D1+4.,D1+4.759)
    nut=nut.cut(repeat_z(disk(10.435,0.,.234,D1+4.283,D1+4.956),4))
    p(GROOVE,nut,"轴端锁环","BLACK_OXIDE","薄型外圆锁环，预涂螺纹固定胶",[STEM,RACE+"2_Inner"],F,"fastener_bolted",False,True)
    shell=rim(0.,0.,CUP,IRON+.056,48.882,58.436)
    skirt=rim(0.,0.,19.79,12.709,58.05,D0)
    rotor=fused([shell,skirt,rim(0.,0.,15.07,13.5,D0-.136,D1+4.)])
    rotor=round_edges(rotor,.213,lambda e:e.BoundBox.ZMin>D1+3.999 and e.BoundBox.XLength>29.)
    p(BELL,rotor,"外转子钢杯与轴承座","SILICON_STEEL","薄壁精车，止口定位两道轴承，外圆插入颈罩",
        [RACE+"1_Outer",RACE+"2_Outer","Head_Yaw_Magnets",CROWN],R,"press_fit_bearing",False,True,
        dimension=dict(OuterDiameter=CUP*2,BearingDiameter=27.,PolePitch=2*math.pi*IRON/POLES))
    stop=rim(0.,0.,14.99,12.903,D1+4,D1+4.443)
    stop=stop.cut(box(11.,-.733,D1+3.,16.,.733,D1+5.21))
    p(CLIP,stop,"轴承外挡环","SPRING_WIRE","冲压开口环，外圈压装后就位",[BELL,RACE+"2_Outer"],R,"snap_on",False,True)
    p("Head_Yaw_Spring_Outer",rim(0.,0.,13.492,12.739,D0+4.,D1),"外圈隔环","STEEL_BEARING","双面研磨，匹配内圈垫高",[RACE+"1_Outer",RACE+"2_Outer"],R,"clamped",False,True)
    p("Head_Yaw_Spring_Inner",rim(0.,0.,10.74,10.007,D0+4.,D1),"内圈隔环","STEEL_BEARING","差厚预紧选配，未设实测预紧量",[RACE+"1_Inner",RACE+"2_Inner"],F,"clamped",False,True)

def cheeks(b):
    anchor(b)
    p=b.put
    ring_width=PIN_ARC+SPLIT
    slide=rim(0.,0.,20.166,16.96,47.807,48.71)
    for lo,hi in [INNER_TRACK,OUTER_TRACK]:
        hole=polar_section(lo,hi,-ring_width,ring_width,47.5,49.04)
        slide=slide.cut(hole)
    p(SLIDER,slide,"双槽随动限位环","PA6_NATURAL","两个同向圆弧槽独立容纳固定销及转杯销，干膜润滑",[STEM,BELL],"yaw_follower","sliding",False,True,
      center_limits_deg=[-SPLIT,SPLIT],slot_half_deg=ring_width,travel_total_deg=2*HARD,hard_deg=HARD,software_deg=SWEEP)
    for m,tag,(r1,r2),z0,z1,host,cn in [(F,"Anchor",INNER_TRACK,47.71,48.573,STEM,"定轴"),(R,"Dog",OUTER_TRACK,47.989,48.882,BELL,"转杯")]:
        tooth=polar_section(r1+.078,r2-.078,-PIN_ARC,PIN_ARC,z0,z1)
        p("Head_Yaw_"+tag,tooth,cn+"止挡凸耳","BLACK_OXIDE","轴肩弧槽铣出，接触边清角",[host,SLIDER],m,"fixed",False,True)
    b.checks["stops"]=dict(inner=INNER_TRACK,outer=OUTER_TRACK,half_lug=PIN_ARC,half_slot=ring_width,half_limit=SPLIT,
        firmware_limit=SWEEP,physical_limit=HARD,rate=RATE)

def bearings(b):
    anchor(b)
    p=b.put
    b.scope="Head_Yaw_Bearings"
    RACES["6704ZZ"]=(20.,27.,4.,26,BALL*2.,BREF)
    shapes=radial_bearing("6704ZZ")
    for n,h in enumerate((D0,D1),1):
        prefix=RACE+str(n)+"_"
        kin="yaw_cage"
        for q,(suffix,cn,m,prop,mates) in zip(shapes,[
            ("Outer","外圈",R,"过盈配合，座孔定位肩承压",[BELL,prefix+"Balls"]),
            ("Inner","内圈",F,"内圈滑配，内圈肩与锁环定位",[STEM,prefix+"Balls"]),
            ("Balls","钢珠",kin,"环向分布与滚道接触",[prefix+"Outer",prefix+"Inner"]),
            ("Cage","保持架",kin,"冲压铆合，球窝隔离",[prefix+"Balls"]),
            ("Shield","双面防尘盖",R,"薄钢板压入外圈槽口",[prefix+"Outer"])],strict=True):
            shape=moved(bop(q,X,90.),(0.,0.,h+2.))
            p(prefix+suffix,shape,"6704ZZ "+cn,"STEEL_BEARING",prop,mates,m,"press_fit_bearing",False,True,
              bearing="6704ZZ",reference=BREF,ball_count_design=26,ball_diameter_design=BALL*2,
              dimension=dict(Bore=20.,Width=4.,OuterDiameter=27.))
    b.checks["bearing"]=dict(stations=[D0+2.,D1+2.],pitch=11.75,ball=BALL,cage_ratio=.5*(1.+BALL/11.75),source=BREF)

def magnetics(b):
    anchor(b)
    p=b.put
    zlo=CZ-STACK/2.
    zhi=CZ+STACK/2.
    lam=rim(0.,0.,BACK,10.888,zlo,zhi)
    pole=polar_section(SHOES,OD,-13.18,13.18,zlo,zhi)
    tooth=box(BACK-.11,-TOOTH*.5,zlo,SHOES+.111,TOOTH*.5,zhi)
    crown=pole.fuse(tooth).removeSplitter()
    stat=lam.fuse(repeat_z(crown,SLOTS)).removeSplitter()
    if len(stat.Solids)!=1:raise RuntimeError("slot profile")
    p(YOKE,stat,"偏航定子叠片","SILICON_STEEL","冲压叠片，槽内绝缘，轭内径胶合到定轴",
        [STEM,WINDING+"_01"],F,"adhesive_bonded",False,True,slots=SLOTS,stack_mm=STACK)
    p("Head_Yaw_Root_Adhesive",rim(0.,0.,10.888,10.861,zlo,zhi),"定子轴面粘接层","POTTING_GEL","厚度受控，轴向端面避开滚道",[STEM,YOKE],F,"adhesive_bonded")
    liner=box(12.164,-TOOTH/2-.071,zlo-.071,16.079,TOOTH/2+.071,zhi+.071).cut(
       box(12.,-TOOTH/2,zlo,16.34,TOOTH/2,zhi))
    p("Head_Yaw_Insulation",repeat_z(liner,SLOTS),"槽内绝缘纸","MICA_PAPER","折弯粘贴，退出极靴",[YOKE,WINDING+"_01"],F,"adhesive_bonded")
    span=360./POLES
    wd=span*.448
    piece=polar_section(OD+GAP,IRON,-wd,wd,zlo-.262,zhi+.262)
    piece=round_edges(piece,.061,lambda e:e.BoundBox.ZLength>3.)
    parts=repeat_z(piece,POLES,span/4.)
    p("Head_Yaw_Magnets",parts,"径向交替磁钢","MAGNET_N52","弧瓦交替磁极，治具定距后胶合",[BELL],R,"adhesive_bonded",False,True,
        pole_count=POLES,flux_pattern="NS"*(POLES//2),air_gap_mm=GAP,dimension=dict(TileThickness=MAGNET,AirGap=GAP))
    film=polar_section(IRON,IRON+.056,-wd+.41,wd-.41,zlo-.17,zhi+.17)
    p("Head_Yaw_MagnetFilm",repeat_z(film,POLES,span/4.),"磁钢结构胶","POTTING_GEL","钢杯内壁分区点胶，弧瓦间不填满",[BELL,"Head_Yaw_Magnets"],R,"adhesive_bonded")
    b.checks["gap"]=dict(stator_radius=OD,rotor_id=(OD+GAP)*2,radial=GAP,stop=HARD)

def build(b):
    crown(b)
    cheeks(b)
    magnetics(b)
    bearings(b)
