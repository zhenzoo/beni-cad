import math
from functools import lru_cache
from shop import (Part,V,O,X,Y,Z,cylinder,ring,box,span,compound,fused,round_edges,smooth_sides,orient_xz)
from industrial import arc,bezier,line,round_box,axis_round,casting
from rotary import d_shaft
from suspension import rocker
from kinematics import L2,EAR_LIFT,ARM

OUTER=25.18
BORE=23.71
INNER=-4.77
RIM=7.42
BASE=-7.75
DATUM=-L2
WIRE_PATH=[(-5.75,-20.2,2.37),(-5.75,-52.26,3.10),(5.75,-52.26,3.10),(5.75,-20.2,2.37)]


def projected_blank():
    x=12.68
    z=DATUM+math.sqrt(OUTER*OUTER-x*x)
    def p(x,z):
        return x,-10.,z
    side=7.92
    length=4.22
    tx=x-length*(z-DATUM)/OUTER
    tz=z+length*x/OUTER
    boundary=[
        line(p(-side,-7.95),p(side,-7.95)),
        line(p(side,-7.95),p(side,-43.28)),
        bezier(p(side,-43.28),p(side,-48.56),p(tx,tz),p(x,z)),
        arc(p(x,z),p(0,DATUM-OUTER),p(-x,z)),
        bezier(p(-x,z),p(-tx,tz),p(-side,-48.56),p(-side,-43.28)),
        line(p(-side,-43.28),p(-side,-7.95))]
    blank=Part.Face(Part.Wire(boundary)).extrude(Y*19.)
    def g(y,z):
        return -30.,y,z
    lo=EAR_LIFT-3.88
    path=[
        line(g(lo,-4.),g(lo,-43.30)),
        bezier(g(lo,-43.30),g(lo,-51.03),g(BASE,-49.23),g(BASE,-57.47)),
        line(g(BASE,-57.47),g(BASE,-104.)),
        line(g(BASE,-104.),g(RIM,-104.)),
        line(g(RIM,-104.),g(RIM,-4.)),
        line(g(RIM,-4.),g(lo,-4.))]
    clip=Part.Face(Part.Wire(path)).extrude(X*60.)
    return blank.common(clip)


def stator_socket():
    p=axis_round(cylinder(0.,DATUM,6.49,INNER-.4,-4.01),"Y",-4.01,.17)
    return p.cut(d_bore())


def d_bore():
    drum=d_shaft(5.012,4.402,BASE-.50,-1.26)
    drum.translate(V(0,0,DATUM))
    return drum


def wheel_channel():
    pts=[(-8.22,-57.54),(-5.39,-57.54),(-5.39,-52.80),(2.70,-49.80),(4.58,-49.03),
         (4.58,-46.73),(2.50,-47.72),(-7.15,-51.08),(-7.15,-55.29),(-8.22,-55.29)]
    rim=[V(-2.42,y,z) for y,z in pts]
    return Part.Face(Part.makePolygon(rim+rim[:1])).extrude(X*4.84)


def wire_tunnel():
    path=round_box(-2.52,1.72,-57.,2.52,5.67,-16.92,1.78)
    entry=round_box(-5.74,-.65,-22.12,-1.80,5.05,-12.88,1.15)
    cross=round_box(-5.21,1.73,-19.55,1.18,5.14,-15.22,1.65)
    return fused([path,entry,cross])


@lru_cache(1)
def component():
    blank=projected_blank()
    blank=axis_round(blank,"Y",RIM,1.04)
    blank=axis_round(blank,"Y",BASE,1.59)
    bore=axis_round(cylinder(0.,DATUM,BORE,INNER,RIM+.32),"Y",INNER,.56)
    metal=blank.cut(bore).cut(d_bore()).fuse(stator_socket()).removeSplitter()
    metal=metal.cut(wire_tunnel())
    from wheel_hub import support_bores
    bores=support_bores()
    bores.translate(V(0,0,DATUM))
    metal=metal.cut(bores)
    metal=metal.cut(round_box(-2.88,-8.02,-61.4,2.88,-4.61,-57.96,1.08))
    metal=metal.cut(wheel_channel())
    recess=casting(WIRE_PATH,-8.56,1.19,.138,front=.145)
    metal=metal.cut(recess)
    metal=metal.cut(round_box(-3.41,-2.39,-49.03,3.41,2.14,-21.71,1.52))
    panel=casting(WIRE_PATH,-8.31,1.19,-.052,front=.171).common(blank)
    panel=panel.cut(round_box(-2.81,-5.89,-53.32,2.81,1.62,-26.46,1.25))
    panel=panel.cut(bore).cut(wheel_channel())
    metal=metal.cut(cylinder(*ARM,1.513,-1.,9.1))
    metal=metal.cut(cylinder(0,0,8.47,-1.5,9.1))
    split=metal.cut(rocker()).removeSplitter()
    lip=ring(0,DATUM,24.93,23.80,7.42,7.74)
    seal=axis_round(lip,"Y",7.74,.142)
    return split,panel,seal


def shank(a):
    member,lid,seal=component()
    source="Open-Beni L2, kpopRC td_047/48/52/55"
    a.add("Shin_Metal_Link",member.copy(),"小腿梁与定子杯","ALU_6061","shin",
        "与膝摇臂同坯加工，D 形孔止转，弧肩连接电机定子座",
        ["Knee_Rocker","Shin_Wire_Lid","Wheel_Hub_Shaft","Shin_Hub_Lip"],
        joint="integral_moulded",case=True,source=source,
        confidence="Metal shank observed. Alloy, cavity, casting split and wire route are reconstructed.",
        detail={"same_part":"Knee_Rocker_"+a.label,"center_pitch_mm":L2,"stem_width_mm":15.84,"hub_od_mm":2*OUTER,
        "shaft_bore_mm":10.024,"flat_mm":4.402,"process":"6061-T6 machined, bead blast and clear anodize","upper_y_offset_mm":EAR_LIFT})
    a.add("Shin_Wire_Lid",lid.copy(),"小腿内侧线槽盖","PA6_NATURAL","shin",
        "内侧台阶定位，周边弹性胶固定",["Shin_Metal_Link"],joint="adhesive_bonded",case=True,
        source=source,load=False,detail={"process":"moulded, bonded on stepped seat"})
    a.add("Shin_Hub_Lip",seal.copy(),"轮端迷宫防尘唇","GROMMET","shin",
        "定子杯口包胶，避开旋转外罩",["Shin_Metal_Link"],joint="elastomer_seal",case=True,
        source=source,load=False,detail={"height_mm":.32})
