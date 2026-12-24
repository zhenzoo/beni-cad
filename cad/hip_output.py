import math
from functools import lru_cache
from shop import Part,V,X,Y,Z,O,ring,cylinder,box,span,sector,polar,fastener,circlip,socket,compound,fused,smooth_sides,round_edges,orient_xz
from rotary import add_bearing,machine_parts,repeat,vented_plate,d_shaft
from timing_drive import belt_parts
from kinematics import DRIVEN,PITCH
from params import HIP_Y

POSTS=[polar(9.46,math.radians(a)) for a in (-90,30,150)]
BOLTS=[polar(17.65,math.radians(a)) for a in (45,135,225,315)]
KEYS=[(-17.95,0.),(17.95,0.)]
PORT=math.pi/2
TEARDOWN="kpopRC Ds3sKpndzTA 505.24 s, td_043"


def local(part):
    obj=part.copy()
    obj.translate(V(0.,-HIP_Y,0.))
    return obj


def cowl_rib(bead):
    x0,x1,y0,y1,w,r=(26.1,24.75,9.45,10.45,.41,.16) if bead else (25.05,23.12,10.,12.15,1.40,.37)
    def p(x,y):
        return V(x,y,-w)
    a=9.64 if not bead else 10.3
    q=1/math.sqrt(2)
    def bend(x,y,d):
        return Part.Arc(p(x,y),p(x+d*q,y+d*(1-q)),p(x+d,y+d)).toShape()
    outer=2.55 if bead else 2.14
    inner=1.62 if bead else 1.14
    end=24.48
    path=Part.Wire([
        Part.makeLine(p(a,y0),p(x0-outer,y0)),
        bend(x0-outer,y0,outer),
        Part.makeLine(p(x0,y0+outer),p(x0,end)),
        Part.makeLine(p(x0,end),p(x1,end)),
        Part.makeLine(p(x1,end),p(x1,y1+inner)),
        Part.Arc(p(x1,y1+inner),p(x1-inner*(1-q),y1+inner*(1-q)),p(x1-inner,y1)).toShape(),
        Part.makeLine(p(x1-inner,y1),p(a,y1)),
        Part.makeLine(p(a,y1),p(a,y0))])
    part=Part.Face(path).extrude(V(0.,0.,2*w))
    part=round_edges(part,r,lambda e:e.BoundBox.ZLength<1e-6)
    if bead:
        part=part.cut(box(0.,9.,-1.,11.2,13.,1.))
    return part


def gland_blank(r,y0,y1):
    p=span((11.84,-1.41),(11.84,1.41),r,r,y0,y1)
    return orient_xz(p,(0,0),PORT)


@lru_cache(1)
def crown():
    palm=smooth_sides(ring(0,0,11.58,5.385,10.,12.15),.29)
    lip=smooth_sides(ring(0,0,28.405,22.68,24.03,25.),.19)
    foot=smooth_sides(ring(0,0,25.28,22.64,22.38,24.7),.34)
    bar=cowl_rib(False).fuse(cowl_rib(True)).removeSplitter()
    bars=repeat(bar,8,start=0.)
    palm=palm.fuse(orient_xz(span((9.68,0),(15.85,0),4.8,3.47,10,12.15),(0.,0.),PORT)).removeSplitter()
    full=fused([palm,bars,lip,foot]).cut(cylinder(0,0,5.385,9.,12.56))
    for x,z in POSTS:
        full=full.cut(cylinder(x,z,.865,9.,12.54))
        full=full.cut(cylinder(x,z,1.5,9.,11.08))
    full=full.cut(gland_blank(1.635,9.12,12.6))
    full=full.cut(gland_blank(1.968,9.12,10.))
    anch=smooth_sides(gland_blank(1.94,8.98,10.),.135)
    waist=gland_blank(1.63,9.58,12.14)
    cap=smooth_sides(gland_blank(1.82,12.15,12.65),.08)
    plug=fused([anch,waist,gland_blank(1.63,11.85,12.44),cap]).cut(gland_blank(1.20,8.81,12.90))
    return full,plug


@lru_cache(1)
def stator_housing():
    cap=ring(0,0,10.53,5.13,12.15,14.77)
    cap=cap.cut(cylinder(0,0,8.007,13.,15.))
    cap=cap.cut(gland_blank(1.86,12.,14.99))
    tube=ring(0,0,9.052,7.14,14.62,26.95)
    tube=tube.cut(cylinder(0,0,8.007,14.44,18.14))
    seat=fused([cap,tube])
    for x,z in POSTS:
        seat=seat.cut(cylinder(x,z,.806,12.,14.95))
    return seat


@lru_cache(1)
def rotor():
    barrel=smooth_sides(ring(0,0,21.85,20.565,14.64,30.68),.26)
    cap=vented_plate(0,0,21.80,3.38,7.9,18.7,8,.73,28.39,31.09,math.pi/8)
    cap=smooth_sides(cap,.20)
    hub=smooth_sides(ring(0,0,6.75,3.35,28.19,31.74),.27)
    bell=fused([barrel,cap,hub])
    bell=bell.cut(cylinder(0,0,3.996,28.,32.))
    return bell


@lru_cache(1)
def through_axle():
    mandrel=fused([cylinder(0.,0.,3.996,10.75,54.30),d_shaft(3.996,3.458,54.28,59.86)])
    mandrel=mandrel.cut(cylinder(0,0,2.44,10.54,60.05))
    for a,b in [(11.43,12.05),(31.82,32.61),(53.57,54.25),(58.97,59.68)]:
        mandrel=mandrel.cut(ring(0,0,4.15,3.315,a,b))
    return mandrel


def journal():
    web=smooth_sides(ring(0,0,28.405,15.40,32.,33.55),.23)
    tube=ring(0,0,19.997,15.4,33.25,48.62)
    shoulder=ring(0,0,21.42,19.91,33.42,35.5)
    stem=fused([web,tube,shoulder])
    stem=stem.cut(ring(0,0,20.12,19.28,42.52,43.58))
    for x,z in KEYS:
        stem=stem.cut(cylinder(x,z,1.501,44.82,49.2))
    for x,z in BOLTS:
        stem=stem.cut(cylinder(x,z,1.254,43.79,49.1))
    return stem


def flange():
    plate=smooth_sides(ring(0,0,21.80,8.006,48.62,52.80),.30)
    pilot=ring(0,0,15.36,7.10,46.42,49.04)
    neck=ring(0,0,11.35,8.006,51.48,53.42)
    cover=fused([plate,pilot,neck]).cut(cylinder(0,0,8.006,48.5,53.57))
    for x,z in KEYS:
        cover=cover.cut(cylinder(x,z,1.507,48.,53.2))
    for x,z in BOLTS:
        cover=cover.cut(cylinder(x,z,1.34,48.,53.2))
    return cover


def output(a):
    driven="Hip_Driven_Pulley"
    bell="Knee_Coaxial_Motor_Rotor"
    stator="Knee_Motor_Copper_Stator"
    axle="Knee_Hollow_Spindle"
    carrier="Hip_Crown"
    hub="Hip_Journal"
    cap="Hip_Flange"
    journal_seat="Knee_Stator_Seat"
    race="Hip_Main_Bearing"
    shaft="Hip_Bearing_Inner_Race"
    a.add(driven,belt_parts()[3].copy(),"髋关节同步带从动轮","PA6_NATURAL","pulley",
          f"{DRIVEN} 齿 · {PITCH:g} mm 节距 · 连接罩架与轴颈",["Hip_Timing_Belt_Teeth",hub,carrier],
          joint="belt_meshed",source=TEARDOWN,confidence="inferred tooth count and geometry",
          detail={"pitch_mm":PITCH,"count":DRIVEN,"pitch_radius_mm":DRIVEN*PITCH/math.tau,"same_part":"Hip_Crown_"+a.label})
    top,plug=crown()
    a.add(carrier,local(top),"八辐轴向开窗罩","PA6_NATURAL","thigh",
          "径向筋连至外缘导边，中心锁固定子座",[driven,journal_seat,"Hip_Crown_Gland"],
          source=TEARDOWN,confidence="observed spoke count and architecture, reconstructed sections",
          detail={"spokes":8,"through_mm":10.77})
    a.add("Hip_Crown_Gland",local(plug),"电机出线护套","GROMMET","thigh",
          "两侧唇边夹持白色罩架开口",[carrier],joint="elastomer_seal",load=False,source=TEARDOWN,
          detail={"bore_mm":[5.22,2.40],"slot":[0,10.98-HIP_Y,11.84]})
    a.add("Hip_Crown_Fasteners",local(compound(fastener(x,z,11.08,-1,1.60,3.50,1.38,.95,1.25) for x,z in POSTS)),
          "定子座沉孔螺钉","STEEL_BEARING","thigh","3 × M1.6 · 沉入辐条根部",[carrier,journal_seat],
          joint="fastener_bolted",kind="fasteners",source=TEARDOWN,confidence="designed three-point motor mounting")
    a.add(journal_seat,local(stator_housing()),"同轴电机定子座","BLACK_ALU","thigh",
          "固定端承杯 · 后套支承定子铁芯",[carrier,"Knee_Stator_Core","Knee_Pilot_Outer_Race"],
          joint="fastener_bolted",source=TEARDOWN)
    core,coil,mag=machine_parts((0.,20.75-HIP_Y,0.),"knee")
    a.add("Knee_Stator_Core",core,"膝驱动定子叠片","SILICON_STEEL","thigh",
          "定子铁芯随大腿，外径 37.54 mm",[journal_seat,stator],joint="press_fit_bearing",
          confidence="design envelope for assumed 12-slot winding",source=TEARDOWN)
    a.add(stator,coil,"膝驱动漆包线圈","COPPER_COIL","thigh","12 槽 · 端部绕组回转",
          ["Knee_Stator_Core",journal_seat],joint="press_fit_bearing",source=TEARDOWN,
          confidence="visible coil envelope, count and conductor pattern inferred",load=False)
    a.add("Knee_Rotor_Magnets",mag,"膝驱动弧形磁钢","MAGNET_N52","crank","转杯内圆 · 径向气隙 0.42 mm",
          [bell,"Knee_Stator_Core"],confidence="inferred 14 poles",source=TEARDOWN)
    a.add(bell,local(rotor()),"同轴电机外转子杯","BLACK_ALU","crank",
          "后端开窗减重，中心压装中空轴",["Knee_Rotor_Magnets",axle],source=TEARDOWN)
    a.add(axle,local(through_axle()),"膝驱动空心输出轴","STEEL_BEARING","crank",
          "Ø8 mm · 轴端单面削平 · 贯通孔 Ø4.88 mm",[bell,"Knee_Drive_Crank","Knee_Pilot_Inner_Race","Knee_Aft_Inner_Race"],
          source=TEARDOWN,detail={"diameter_mm":7.992,"bore_mm":4.88,"end_flat_mm":3.458})
    for key,y,target in (("Pilot",15.50,journal_seat),("Aft",51.00,cap)):
        add_bearing(a,"Knee_"+key,"688ZZ",(0.,y-HIP_Y,0.),("thigh","crank","crank_cage"),(target,axle))
    circlips=compound(circlip(0,0,x,y,3.322,4.965,phase) for x,y,phase in
                      [(11.44,12.04,0.),(31.85,32.57,-.63),(53.59,54.23,1.87),(58.98,59.64,2.86)])
    a.add("Knee_Shaft_Clips",local(circlips),"输出轴开口挡圈","SPRING_WIRE","crank",
          "内圈、转子与曲柄分段轴向限位",[axle,bell,"Knee_Drive_Crank"],kind="fasteners")
    spacers=compound(ring(0,0,4.977,4.004,x,y) for x,y in [(12.05,13.),(18.,28.19),(32.58,48.47),(54.25,54.93)])
    a.add("Knee_Spindle_Spacers",local(spacers),"同轴电机内隔套","ALU_6061","crank",
          "夹持轴承内圈 · 端面止挡与驱动轴同步转动",[axle,bell,"Knee_Pilot_Inner_Race","Knee_Aft_Inner_Race"])
    a.add(hub,local(journal()),"髋端中空轴颈与挡边","PA6_NATURAL","thigh",
          "Ø40 mm 轴颈套入主轴承内圈，肩部定位",[driven,shaft,"Hip_Journal_Clip",cap],
          source=TEARDOWN,confidence="observed rolling joint, assumed removable flange and hub",
          detail={"same_part":driven+"_"+a.label,"journal_mm":39.994})
    add_bearing(a,"Hip_Main","6808",(0.,39.-HIP_Y,0.),("hip_case","thigh","hip_balls"),
                ("/Main_Structural_Frame",hub),(race,shaft,"Hip_Bearing_Balls_Cage","Hip_Bearing_Retainer","Hip_Bearing_Seals_2RS"))
    a.add("Hip_Journal_Clip",local(circlip(0,0,42.54,43.55,19.29,21.48,-.83)),"髋端外卡簧","SPRING_WIRE","thigh",
          "内圈外端槽内限位",[hub,shaft],kind="fasteners")
    a.add(cap,local(flange()),"可拆输出法兰","ALU_6061","thigh",
          "止口对中，二销四钉连接大腿支承和轴端承座",[hub,"Knee_Aft_Outer_Race","Thigh_Carrier"],
          joint="fastener_bolted",confidence="split flange to permit axial bearing installation",
          detail={"pilot_mm":30.72,"pilot_depth_mm":2.2,"bolt_centers_mm":BOLTS,"dowel_centers_mm":KEYS})
    dowels=compound(smooth_sides(cylinder(x,z,1.498,44.92,54.42),.12) for x,z in KEYS)
    a.add("Hip_Pulley_Shear_Dowels",local(dowels),"髋输出定位销","STEEL_BEARING","thigh",
          "2 × Ø3 mm · 两侧对称压装",[hub,cap,"Thigh_Carrier"],kind="fasteners")
    a.add("Hip_Flange_Screws",local(compound(fastener(x,z,53.32,1,2.5,9.00,2.12,1.35,2.) for x,z in BOLTS)),
          "髋轴法兰螺钉","STEEL_BEARING","thigh","4 × M2.5 · 沉孔螺钉避开曲柄扫掠",
          [hub,cap,"Thigh_Carrier"],joint="fastener_bolted",kind="fasteners")
