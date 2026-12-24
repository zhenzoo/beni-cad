import math
from functools import lru_cache
from shop import (Part,V,X,Y,Z,O,polar,orient_xz,box,ring,cylinder,span,fastener,circlip,
    section,compound,fused,socket,rotational,coil,round_edges,smooth_sides)
from rotary import add_bearing,d_shaft
from kinematics import (REST,ARM,PIN_Y,SPRING_TOTAL,SPRING_WIRE,SEAT,PISTON_OFFSET,COIL_D,THROW,
    SAG,L1,PIN_SPAN,EAR_LIFT,UPPER,PLUNGER)

SOURCE="kpopRC Ds3sKpndzTA 490–494 s, 495–500 s, td_055"
STROKE=REST.length
TAIL=47.40
PISTON=1.64
GUIDE=PIN_SPAN-PLUNGER+PISTON
SHOULDER=TAIL+THROW-SAG


def rod_part(part):
    oriented=orient_xz(part.copy(),REST.proximal,REST.angle)
    oriented.translate(V(0,PIN_Y,0))
    return oriented


def rod_eye():
    eye=span((0.,0.),(5.56,0.),4.21,2.53,-2.32,2.32)
    eye=smooth_sides(eye,.49)
    return eye.cut(cylinder(0,0,2.514,-3,3))


@lru_cache(1)
def casing():
    profile=[
        (5.31,0),(5.31,4.88),(5.65,5.37),(6.28,5.37),(6.28,5.96),
        (6.64,6.15),(8.84,6.15),(9.06,6.05),(10.03,6.05),(10.21,6.15),
        (TAIL-.27,6.15),(TAIL,5.96),(TAIL,5.38),(SEAT,5.38),(SEAT,0.)]
    body=rotational(profile).fuse(rod_eye()).removeSplitter()
    aperture=box(TAIL-3.06,4.95,-.68,TAIL-1.62,6.47,.68)
    aperture=round_edges(aperture,.24,lambda e:e.BoundBox.YLength>1.48)
    holes=[]
    for k in range(8):
        c=aperture.copy()
        c.rotate(O,X,k*45.)
        holes.append(c)
    return body.cut(compound(holes))


@lru_cache(1)
def slider():
    x=STROKE-PLUNGER
    stop=x+PISTON
    end=STROKE-6.05
    inside=STROKE-PISTON_OFFSET
    profile=[(x,3.91),(x,5.09),(x+.22,5.31),(stop-.21,5.31),(stop,5.13),
        (stop,4.475),(SHOULDER,4.475),(SHOULDER,4.86),(SHOULDER+.24,4.97),
        (SHOULDER+1.05,4.97),(SHOULDER+1.39,4.52),(end-.90,4.52),
        (end,3.12),(end,0.),(inside,0.),(inside,3.82),(x+.25,3.82)]
    bar=rotational(profile)
    toe=rod_eye()
    toe.rotate(O,Z,180)
    toe.translate(V(STROKE,0.,0.))
    return bar.fuse(toe).removeSplitter()


def cartridge():
    seat=rotational([(GUIDE,4.531),(GUIDE,5.34),(TAIL-1.02,5.34),
                     (TAIL-1.02,4.82),(TAIL,4.82),(TAIL,4.531)])
    tabs=[]
    for k in range(8):
        tab=box(TAIL-2.96,5.15,-.53,TAIL-1.72,6.01,.53)
        tab=round_edges(tab,.17,lambda e:e.BoundBox.YLength>.84)
        tab.rotate(O,X,k*45.)
        tabs.append(tab)
    seat=seat.fuse(compound(tabs)).removeSplitter()
    wiper=rotational([(TAIL-.96,4.86),(TAIL-.96,5.35),(TAIL-.15,5.35),
                      (TAIL,5.18),(TAIL,4.86)])
    return seat,wiper


def spring_part():
    wire=coil(SPRING_TOTAL,SPRING_WIRE*.5,COIL_D*.5,REST.spring_length)
    wire.translate(V(SEAT,0,0))
    return wire


def lever():
    point=REST.input_pin
    arm=span((0.,0.),point,6.81,4.31,6.95,10.8)
    arm=smooth_sides(arm,.53)
    arm=arm.cut(d_shaft(4.008,3.487,6.50,11.2))
    arm=arm.cut(cylinder(*point,1.522,6.47,11.29))
    return arm


def flanged_bush(dist):
    body=ring(dist,0.,2.505,2.008,-2.575,2.58)
    lip=ring(dist,0.,3.258,2.008,-2.581,-2.32)
    return body.fuse(lip).removeSplitter()


def pin(positive,center):
    head_r=3.15
    part=smooth_sides(cylinder(0,0,head_r,2.59,4.08),.20)
    part=part.cut(socket(0,0,2.49,3.21,4.40))
    reach=0. if positive else EAR_LIFT
    shoulder=cylinder(0,0,1.994,-2.62-reach,2.62)
    end=-10.24 if positive else -7.40-reach
    post=cylinder(0,0,1.49,end,-2.53-reach)
    post=post.makeChamfer(.16,[e for e in post.Edges if e.BoundBox.YMax<end+.01])
    result=fused([part,shoulder,post])
    x,z=center
    if not positive:
        result.rotate(O,X,180)
    result.translate(V(x,PIN_Y,z))
    return result


def rocker():
    down=span((0.,0.),ARM,10.63,4.46,-3.97,3.96)
    up=span((0.,0.),UPPER,10.63,4.69,-3.97,3.96)
    blank=down.fuse(up).removeSplitter()
    blank=smooth_sides(blank,.63)
    blank=blank.cut(cylinder(0,0,7.16,-4.28,4.26))
    blank=blank.cut(cylinder(0,0,8.008,-2.5,4.26))
    blank=blank.cut(cylinder(*UPPER,1.513,-4.30,1.10))
    blank=blank.cut(cylinder(*ARM,1.513,-4.30,1.10))
    blank=blank.cut(ring(0,0,8.33,7.95,2.55,3.31))
    blank.translate(V(0.,EAR_LIFT,0.))
    return blank


def axle():
    cap=smooth_sides(cylinder(0.,0.,5.44,35.09,37.06),.28)
    cap=cap.cut(socket(0.,0.,2.64,35.88,37.34))
    shaft=cylinder(0.,0.,3.996,12.18,35.11)
    pilot=cylinder(0.,0.,2.485,7.24,12.32)
    pilot=pilot.makeChamfer(.30,[e for e in pilot.Edges if e.BoundBox.YMax<7.25])
    result=fused([cap,shaft,pilot])
    result.translate(V(-L1,0,0))
    return result


def tie():
    x,z=REST.input_pin
    beam=span((x,z),(x-L1,z),3.27,3.27,PIN_Y-2.08,PIN_Y+2.08)
    eyes=[cylinder(*p,4.21,PIN_Y-2.32,PIN_Y+2.32) for p in (REST.input_pin,REST.output_pin)]
    beam=fused([beam]+eyes)
    beam=round_edges(beam,.18,lambda e:e.BoundBox.YLength<1.e-5 and (abs(e.BoundBox.YMax-PIN_Y)>2.29 or e.Length>45))
    for p in (REST.input_pin,REST.output_pin):
        beam=beam.cut(cylinder(*p,2.514,PIN_Y-3,PIN_Y+3))
    slot=span((x-8.7,z),(x-L1+8.7,z),1.85,1.85,PIN_Y+.78,PIN_Y+2.4)
    beam=beam.cut(smooth_sides(slot,.28))
    slot.translate(V(0,-3.18,0))
    return beam.cut(smooth_sides(slot,.28)).removeSplitter()


PILOT_END=20.52
BOSS_FACE=20.014
BOSS_BASE=24.+EAR_LIFT-3.97
REGISTER=1.86
MAX_FIT=.002
RUNOUT=.134

def drive_joint(is_input):
    x,z=REST.output_pin
    pinblank=pin(False,REST.output_pin)
    pinblank=pinblank.cut(ring(x,z,2.41,REGISTER,PILOT_END,24.32)).removeSplitter()
    def edge(shape,d,y):
        hit=[e for e in shape.Edges if abs(e.CenterOfMass.y-y)<.0001 and abs(e.Length-math.tau*d)<.005]
        if len(hit)!=1:raise ValueError(("support",d,y,len(hit)))
        return hit
    relief=BOSS_BASE-.238
    pinblank=pinblank.cut(ring(x,z,2.32,1.49,relief,24.61)).removeSplitter()
    pinblank=pinblank.makeFillet(RUNOUT,edge(pinblank,1.49,relief))
    pinblank=pinblank.makeFillet(.053,edge(pinblank,REGISTER,PILOT_END))
    flange=ring(x,z,3.11,REGISTER+MAX_FIT,BOSS_FACE,BOSS_BASE+(.02 if is_input else 0.))
    flange=flange.cut(cylinder(x,z,2.002,BOSS_FACE-.35,PILOT_END)).removeSplitter()
    flange=flange.makeChamfer(.064,edge(flange,REGISTER+MAX_FIT,PILOT_END))
    if is_input:
        for piece in (pinblank,flange):
            piece.rotate(V(x,PIN_Y,z),X,180.)
            piece.translate(V(L1,0.,0.))
        pinblank=pinblank.cut(cylinder(x+L1,z,2.12,5.,7.16)).removeSplitter()
        pinblank=pinblank.makeChamfer(.16,edge(pinblank,1.49,7.16))
    return pinblank,flange

def output_support(a):
    custom=dict(source=SOURCE,confidence="Inferred joint redesign. Integral machined boss with ground pilot and thread relief. Thread modeled by outer envelope. Fit and assembly preload unmeasured.")
    for first,prefix,part,seat,tag,label,material in [
        (True,"Knee_Link_Input","Knee_Crank_Pin","Knee_Drive_Crank","crank","输入","BLACK_ALU"),
        (False,"Knee_Link_Output","Knee_Control_Pin","Knee_Rocker","rocker","输出","ALU_6061")]:
        pinblank,flange=drive_joint(first)
        point=REST.input_pin if first else REST.output_pin
        name=prefix+"_Spacer"
        m=2.*PIN_Y-PILOT_END if first else PILOT_END
        a.add(part,pinblank,"上连杆"+label+"肩轴","STEEL_BEARING",tag,"Ø3.988 mm 轴颈穿衬套，Ø3.72 mm 定位段入凸台，M3 尾端锁紧",
            [seat,prefix+"_Bush",name],joint="fastener_bolted",kind="fasteners",
            detail={"pin_mm":point,"runout_mm":RUNOUT,"seat_mm":m,"nominal_mm":3.,"pilot_diameter_mm":2*REGISTER,
                "thread_envelope_mm":2.98,"thread_model":False},**custom)
        a.add(name,flange,label+"臂一体定位凸台",material,tag,"随力臂同坯加工，肩端沉孔定位，光孔承接径向载荷",
            [seat,part,prefix+"_Bush"],joint="integral_moulded",kind="drivetrain",
            detail={"same_part":seat+"_"+a.label,"boss_od_mm":6.22,"bore_mm":2*(REGISTER+MAX_FIT),"face_mm":m,
            "pilot_length_mm":BOSS_BASE-.238-PILOT_END,"shaft_radial_gap_mm":MAX_FIT,"bush_axial_clearance_mm":BOSS_FACE-PIN_Y-(2.581 if first else 2.58)},**custom)

def link_ends(a):
    bar="Knee_Drive_Link"
    a.add(bar,tie(),"膝驱动连杆","BLACK_ALU","coupler","双面减重槽 · 端面凸台贴合轴套",
        ["Knee_Link_Input_Bush","Knee_Link_Output_Bush"],source=SOURCE,
        confidence="parallel four-bar inferred from moving pivot and access window",detail={"centers_mm":L1,"holes_mm":5.028})
    for prefix,point,name,zh in [("Knee_Link_Input",REST.input_pin,"Knee_Crank_Pin","输入"),("Knee_Link_Output",REST.output_pin,"Knee_Control_Pin","输出")]:
        sleeve=flanged_bush(0.)
        sleeve.translate(V(point[0],PIN_Y,point[1]))
        a.add(prefix+"_Bush",sleeve,"上连杆"+zh+"衬套","BRASS","coupler","压入连杆眼孔 · 凸边轴向定位",
            [bar,name],source=SOURCE,joint="press_fit_bearing",detail={"bore_mm":4.016,"outer_mm":5.01})
    output_support(a)


def linkage(a,s):
    from upper_carrier import baseplate
    baseplate(a)
    rod="Knee_Spring_Suspension"
    slide="Knee_Slider"
    crank="Knee_Drive_Crank"
    rocker_arm="Knee_Rocker"
    spring="Knee_Coil"
    gland="Knee_Guide_Collar"
    shaft="Knee_Hinge_Shaft"
    busha="Knee_Big_End_Bush"
    bushb="Knee_Small_End_Bush"
    cpin="Knee_Spring_Pin"
    rpin="Knee_Rocker_Pin"
    a.add(crank,lever(),"膝驱动曲柄","BLACK_ALU","crank","D 形孔锁定驱动轴，偏心端安装肩轴",
        ["Knee_Hollow_Spindle","Knee_Crank_Pin","Knee_Shaft_Clips"],source=SOURCE,detail={"pin_mm":REST.input_pin,"bore_mm":3.044})
    link_ends(a)
    a.add(rod,rod_part(casing()),"推杆弹簧筒","PA6_NATURAL","rod",
        "筒底承受簧力，外端八处方扣锁住导向环",[busha,gland,spring],
        source=SOURCE,confidence="observed telescoping outside, derived internal arrangement",
        detail={"pin_mm":REST.proximal,"bore_mm":5.028,"cylinder_mm":10.76,"outer_mm":12.30,"seat_mm":SEAT})
    bearing,seal=cartridge()
    a.add(gland,rod_part(bearing),"推杆导向衬套","PA6_NATURAL","rod","八爪卡入筒壁，内端限制活塞伸出",
        [rod,slide],joint="snap_lip_clamped",source=SOURCE,detail={"inner_mm":9.062,"stop_mm":GUIDE})
    a.add("Knee_Guide_Seal",rod_part(seal),"防尘圈","GROMMET","rod","压入导向环外缘",[rod,gland],
        joint="elastomer_seal",load=False,source=SOURCE)
    a.add(spring,rod_part(spring_part()),"压缩弹簧","SPRING_WIRE","coil",
        "一端抵住筒底，另一端随活塞移动",[rod,slide],source=SOURCE,confidence="compression spring hypothesis, force curve unmeasured",
        detail={"wire_mm":SPRING_WIRE,"mean_mm":COIL_D,"turns":SPRING_TOTAL,"span_mm":REST.spring_length,"max_compression_mm":THROW})
    a.add(slide,rod_part(slider()),"活塞与伸缩杆","PA6_NATURAL","slider",
        "内端压簧，外肩限制压缩行程，杆端衬套连接膝摇臂",[spring,bushb,gland],source=SOURCE,
        detail={"pin_mm":REST.distal,"piston_offset_mm":PISTON_OFFSET,"stop_x_mm":SHOULDER})
    for key,pos,motion,name,target,end in [(busha,0.,"rod","筒底带肩轴套",rod,cpin),(bushb,STROKE,"slider","摇臂端带肩轴套",slide,rpin)]:
        a.add(key,rod_part(flanged_bush(pos)),name,"BRASS",motion,"Ø4 mm 滑动副 · 凸缘靠端面定位",[target,end],
            joint="press_fit_bearing",source=SOURCE,detail={"pin_mm":REST.proximal if pos==0. else REST.distal,"bore_mm":4.016})
    a.add(cpin,pin(True,REST.proximal),"储能筒固定端销","STEEL_BEARING","thigh","M3 螺尾锁入内板凸台，光轴穿衬套",
        ["Thigh_Carrier",busha,"Knee_Anchor_Collar"],kind="fasteners",source=SOURCE)
    p=REST.proximal
    gap=ring(*p,3.21,1.514,10.8,PIN_Y-2.62)
    a.add("Knee_Anchor_Collar",gap,"固定端隔套","STEEL_BEARING","thigh","限位肩轴并隔开筒身与内板",
        ["Thigh_Carrier",cpin,busha],kind="fasteners",source=SOURCE)
    a.add(rpin,pin(False,REST.distal),"摇臂端肩轴","STEEL_BEARING","rocker","M3 尾端旋入小腿摇臂，光轴穿衬套",
        [rocker_arm,bushb],kind="fasteners",source=SOURCE)
    ring_end=ring(*REST.distal,3.088,2.012,PIN_Y+2.599,PIN_Y+2.62+EAR_LIFT)
    a.add("Knee_Rocker_Collar",ring_end,"摇臂端支撑套","STEEL_BEARING","rocker","轴向分隔摇臂与推杆",
        [rpin,rocker_arm,bushb],kind="fasteners",source=SOURCE)
    s.add(rocker_arm,rocker(),"小腿双端摇臂","ALU_6061","shin","内端固定轴承外圈，上端接驱动连杆，下端压缩弹簧",
        ["Shin_Metal_Link",rpin,"Knee_Control_Pin","Knee_Bearing_Races"],source=SOURCE,detail={"arm_mm":ARM,"upper_mm":UPPER,"seat_mm":16.016})
    a.add(shaft,axle(),"膝关节阶梯轴","STEEL_BEARING","thigh","外侧内六角 · 贯穿双耳 · 内侧 M5 固定",
        ["Thigh_Carrier","Knee_Inner_Race","Knee_Recessed_Nut","Knee_Spacers"],kind="fasteners",source=SOURCE)
    nut=socket(-L1,0.,8.0,7.08,10.61,math.pi/6)
    nut=nut.makeChamfer(.29,[e for e in nut.Edges if e.BoundBox.YMax<7.081])
    nut=nut.cut(cylinder(-L1,0.,2.505,6.92,10.74))
    a.add("Knee_Recessed_Nut",nut,"膝轴内侧六角螺母","STEEL_BEARING","thigh",
        "M5 薄型螺母 · 六角止转孔承面压紧内耳",[shaft,"Thigh_Carrier"],joint="fastener_bolted",
        source="kpopRC td_047",kind="fasteners",confidence="visible nut, inferred shank diameter",detail={"af_mm":8.0,"height_mm":3.53})
    add_bearing(a,"Knee","688ZZ",(-L1,24.+EAR_LIFT,0.),("rocker","thigh","knee_balls"),(rocker_arm,shaft),
        ("Knee_Bearing_Races","Knee_Inner_Race","Knee_Bearing_Balls","Knee_Cage","Knee_Shields"))
    collars=compound([ring(-L1,0.,5.086,4.003,20.12,21.5),ring(-L1,0.,5.086,4.003,26.5,28.41)])
    collars.translate(V(0.,EAR_LIFT,0.))
    a.add("Knee_Spacers",collars,"膝轴定位隔套","STEEL_BEARING","thigh","定位内圈，两端避让防尘盖",
        ["Knee_Inner_Race","Thigh_Outer_Shell",shaft],source=SOURCE)
    keeper=circlip(-L1,0.,26.57,27.29,7.22,8.306,.45)
    keeper.translate(V(0.,EAR_LIFT,0.))
    a.add("Knee_Circlip",keeper,"膝关节孔用挡圈","SPRING_WIRE","rocker","轴承外圈端面挡圈",
        ["Knee_Bearing_Races",rocker_arm],kind="fasteners",source=SOURCE)
