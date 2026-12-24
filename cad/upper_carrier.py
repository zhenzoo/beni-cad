import math
from functools import lru_cache
from shop import V,O,Y,X,Z,Part,ring,box,cylinder,span,smooth_sides,fused,compound,orient_xz,socket
from hip_output import BOLTS,KEYS
from kinematics import L1,EAR_LIFT,SPRING_PIVOT


@lru_cache(1)
def carrier():
    boss=(0.,0.)
    knee=(-L1,0.)
    blank=fused([cylinder(0.,0.,21.67,4.80,6.74),
                 span((-9.85,6.1),(-68.,7.),14.1,15.0,4.80,6.74),
                 cylinder(-L1,0.,9.92,4.80,6.74)])
    plate=smooth_sides(blank,.29)
    plate=plate.cut(cylinder(0,0,11.57,4.62,7.00))
    holes=[]
    for x,z in BOLTS:
        holes.extend([cylinder(x,z,1.363,4.53,6.98),cylinder(x,z,2.224,5.32,6.92)])
    holes.extend(cylinder(x,z,1.506,4.60,7.) for x,z in KEYS)
    for part in holes:
        plate=plate.cut(part)
    for i in range(3):
        center=(-27.48-12.35*i,5.0)
        tmp=span((0.,-6.5+i*.6),(0.,6.5-i*.6),3.0,3.0,4.52,6.90)
        plate=plate.cut(orient_xz(tmp,center,(-1)**i*.227))
    ear=smooth_sides(cylinder(-L1,0,7.85,6.38,12.18),.34)
    root=(-47.30,22.89)
    gusset=span((-60.,15.),root,4.35,2.53,5.73,10.87)
    rib=span((-21.5,16.73),root,3.22,2.54,6.09,11.13)
    tie=span((-49.85,root[1]),root,2.01,2.18,6.64,30.70+EAR_LIFT)
    fork=smooth_sides(span(knee,root,7.63,2.47,28.41+EAR_LIFT,35.09),.61)
    boss=smooth_sides(cylinder(*SPRING_PIVOT,4.45,5.85,10.80),.33)
    solid=fused([plate,ear,gusset,rib,tie,fork,boss])
    solid=solid.cut(cylinder(*SPRING_PIVOT,1.519,6.12,11.00))
    solid=solid.cut(cylinder(-L1,0,2.502,7.01,12.77))
    solid=solid.cut(socket(-L1,0,8.17,4.38,10.61,math.pi/6))
    solid=solid.cut(cylinder(-L1,0,4.017,28.1+EAR_LIFT,35.59))
    return solid


def baseplate(a):
    a.add("Thigh_Carrier",carrier().copy(),"大腿承力内板与双耳叉","ALU_6061","thigh",
        "两销四钉连接输出法兰，侧向开窗，双耳支撑膝轴",
        ["Hip_Flange","Hip_Pulley_Shear_Dowels","Hip_Flange_Screws","Knee_Hinge_Shaft","Knee_Spring_Pin","Thigh_Outer_Shell"],
        joint="fastener_bolted",source="kpopRC 505–516 s",
        confidence="inferred internal load path, not an OEM casting pattern")
