import math
from shop import (Part,V,O,Y,X,Z,Assembly,polar,cylinder,ring,box,span,smooth_sides,round_edges,
                  compound,section,fastener,circlip,fused)
from rotary import machine_parts,vented_plate,add_bearing,d_shaft,repeat
from timing_drive import add_loop
from kinematics import DRIVE

CX,CZ=DRIVE.axis
BASE_POINTS=[(x,y) for x in (CX-12.3,CX+6.3) for y in (-17.,17.)]
STUDS=[(CX+u,CZ+v) for u,v in (polar(9.9,math.radians(t)) for t in (90.,210.,330.))]


def mount_cup():
    wall=span((CX,CZ),(CX-8,-23.65),14.7,5.05,21.45,24.25)
    wall=smooth_sides(wall,.48)
    relief=span((CX-3,-12.3),(CX+4,-19.5),3.3,4.0,21.1,24.7)
    wall=wall.cut(relief)
    wall=wall.cut(cylinder(CX,CZ,4.93,21.15,24.5))
    for x,z in STUDS:
        wall=wall.cut(cylinder(x,z,1.09,21.2,24.5))
        wall=wall.cut(cylinder(x,z,1.91,22.89,24.55))
    return wall


def bracket(reg,group):
    plate=box(CX-15.,-24.25,-29.,CX+9.,24.25,-25.4)
    plate=round_edges(plate,2.1,lambda e:e.BoundBox.ZLength>3.)
    wall=mount_cup()
    deck=fused([plate,wall,wall.mirror(O,Y)])
    deck=deck.cut(box(49.34,-26,-23.8,72.,26.,-8.25))
    for side in (-1,1):
        deck=deck.cut(box(49.18,side*24-3.67,-30.0,72.,side*24+3.67,-25.08))
        deck=deck.cut(Part.makeCylinder(2.35,5.,V(55.,side*21.,-30.)))
    window=box(CX-10,-13,-30,CX+4,13,-25.)
    window=round_edges(window,3.4,lambda e:e.BoundBox.ZLength>4.99)
    deck=deck.cut(window)
    for x,y in BASE_POINTS:
        slot=span((-.6,0),(.6,0),1.37,1.37,-2.3,2.3)
        slot.rotate(O,X,90)
        slot.translate(V(x,y,-27.2))
        deck=deck.cut(slot)
    if len(deck.Solids)!=1:
        raise ValueError("Bracket not connected")
    reg.add_part(group,"Central_Hip_Motor_Bracket",deck,zh_name="中置双电机开窗滑座",subsystem="inner_frame",
        material="PA6_GF30",mount="底板四处长圆孔沿机身前后调带距，左右端面各三处沉孔固定定子",
        spec_anchor="inner_frame",explode=(18,0,-28),ref_ids=["REF-04","REF-28"],joint_type="fastener_bolted",
        mating_targets=["Main_Structural_Frame","Fasteners_Torso_M25","Hip_Drive_Motor_Left","Hip_Drive_Motor_Right"],
        load_bearing=True)
    reg.items[-1].update(motion="base",confidence="photographic arrangement, designed slots",evidence="kpopRC 478–481 s")


def input_machine(a,leg):
    anchor=["/Central_Hip_Motor_Bracket"]
    drive="Hip_Drive_Motor"
    source="kpopRC 478–481 s, td_047 and td_054"
    sleeve=ring(CX,CZ,5.21,4.506,5.65,20.18)
    flange=smooth_sides(ring(CX,CZ,12.35,4.51,19.86,21.45),.18)
    seat=sleeve.fuse(flange).removeSplitter()
    for x,z in STUDS:
        seat=seat.cut(cylinder(x,z,1.005,19.6,21.7))
    a.add(drive,seat,"髋驱动电机安装端盖","BLACK_ALU","base",
        "三点端面锁紧 · 内孔支承双微型轴承",anchor+["Hip_Stator_Laminations","Hip_Drive_Shaft"],
        joint="fastener_bolted",source=source)
    a.add("Hip_Belt_Tensioner",compound(fastener(x,z,22.89,1,2.,3.,1.78,1.22,1.5) for x,z in STUDS),
        "主动轮调距座端面固定螺钉","STEEL_BEARING","base","三颗 M2 锁固电机，整座沿底部四槽调距",
        anchor+[drive,"Hip_Timing_Belt"],joint="fastener_bolted",kind="fasteners",
        confidence="adjustable bracket reconstruction, no separate idler assumed",source=source)
    spindle=d_shaft(2.496,2.05,24.18,32.1)
    spindle=spindle.fuse(cylinder(0,0,2.496,2.44,24.21)).removeSplitter()
    spindle.translate(V(CX,0,CZ))
    a.add("Hip_Drive_Shaft",spindle,"髋电机驱动轴","STEEL_BEARING","driver",
        "Ø5 mm · D 形止转轴端",["Hip_Pinion","Hip_Rotor_Cup","Hip_Drive_Motor"],source=source)
    rotor=ring(CX,CZ,14.0,12.958,3.62,18.36)
    rotor=smooth_sides(rotor,.16)
    cap=vented_plate(CX,CZ,13.94,2.50,5.45,11.38,6,.70,2.5,3.99,.24)
    cap=smooth_sides(cap,.13)
    rotor=rotor.fuse(cap).removeSplitter()
    a.add("Hip_Rotor_Cup",rotor,"髋电机外转子杯","BLACK_ALU","driver",
        "转杯端板连接驱动轴，内壁固定磁瓦",["Hip_Drive_Shaft","Hip_Rotor_Magnets"],source=source)
    core,coil,mag=machine_parts((CX,12.2,CZ),"hip")
    a.add("Hip_Stator_Laminations",core,"髋电机定子叠片","SILICON_STEEL","base",
        "叠片内孔与端盖轴套配合",[drive,"Hip_Drive_Winding"],joint="press_fit_bearing",source=source)
    a.add("Hip_Drive_Winding",coil,"髋电机定子绕组","COPPER_COIL","base",
        "绕组套入定子槽，绕线带表示线包外层",["Hip_Stator_Laminations","Hip_Drive_Motor"],
        joint="press_fit_bearing",source=source,confidence="winding envelope, unverified turn count",load=False)
    a.add("Hip_Rotor_Magnets",mag,"髋电机弧形磁钢","MAGNET_N52","driver",
        "转杯内圆固定，径向气隙 0.38 mm",["Hip_Rotor_Cup","Hip_Stator_Laminations"],source=source)
    for k,y in [("A",7.15),("B",18.3)]:
        add_bearing(a,"Hip_Input_"+k,"MR95ZZ",(CX,y,CZ),("base","driver","driver_cage"),(drive,"Hip_Drive_Shaft"))
    a.add("Hip_Drive_Collars",compound(ring(CX,CZ,2.93,2.50,y,z) for y,z in
        [(4.,5.64),(8.66,16.79),(19.81,24.99)]),
        "髋电机轴向隔套","STEEL_BEARING","driver","轴肩、内圈与主动轮之间限位",
        ["Hip_Drive_Shaft","Hip_Pinion","Hip_Input_A_Inner_Race","Hip_Input_B_Inner_Race"])
    add_loop(a,leg)


def hip_inputs(reg,motor_group,left,right):
    for label,sign,g in [("Left",1,left),("Right",-1,right)]:
        input_machine(Assembly(reg,motor_group,label,sign),Assembly(reg,g,label,sign))
