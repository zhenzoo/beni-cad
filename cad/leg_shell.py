import math
from functools import lru_cache
from shop import (Part,V,O,Y,X,Z,cylinder,ring,box,compound,fused,fastener,socket,section,
                  round_edges,smooth_sides,span,orient_xz)
from industrial import casting,round_box,axis_round,meridian,rounded_profile
from kinematics import L1, L2, EAR_LIFT

HOOD=[[-90.95,-1.3,7.52],[-90.95,18.17,10.25],[-74.59,29.21,14.7],[12.55,29.83,17.15],[29.2,16.09,10.22],[29.2,-4.59,6.05],[-7.56,-4.59,13.78],[-20,-11.84,9.2],[-74.2,-11.84,13.74]]
SERVICE=[[-10.44,1.17,3.53],[-10.44,23.87,3.67],[14.9,23.87,4.71],[20.63,18.4,4.03],[20.63,1.17,3.28]]
EYE=(12.20,19.40)
FRONT=37.77
WALL=1.55
START=10.1
BACK=START-.15
FLASH=5.38
SEAT=35.94
DRAFT=3.0
REFERENCE="kpopRC td_047/48/49/50/55, Mondo product views, user_img_06"
BASIS="Photographic outline and visible hardware. Hidden hooks, socket sizes and material grades are design assumptions."


def latch_frame():
    ring=casting(SERVICE,33.96,36.43,.91,.12,.25)
    opening=[(-7.99,3.22,2.),(-7.99,21.62,2.),(4.3,21.62,4.6),
             (11.68,17.23,5.39),(18.66,9.21,5.87),(18.66,3.22,1.67)]
    ring=ring.cut(casting(opening,33.40,36.60))
    post=smooth_sides(cylinder(*EYE,3.21,30.46,35.96),.28)
    ring=ring.fuse(post).removeSplitter()
    ring=ring.cut(cylinder(*EYE,1.772,31.10,36.8))
    ring=ring.cut(cylinder(*EYE,1.112,30.97,36.94))
    for x,z in [(-9.06,11.61),(2.25,2.17),(18.94,18.17)]:
        ring=ring.cut(cylinder(x,z,.54,33.66,36.85))
    for x,z,w,h in [(-2.73,22.81,6.26,.91),(19.66,11.62,.91,5.72)]:
        ring=ring.cut(round_box(x-w/2,33.24,z-h/2,x+w/2,37.0,z+h/2,.17))
    return ring


def snap_hooks():
    a=round_box(-5.49,33.02,22.49,.03,36.32,23.1,.13)
    b=round_box(19.36,33.02,9.26,19.96,36.32,13.98,.13)
    lip1=box(-5.39,33.32,22.92,-.07,33.9,23.44)
    lip2=box(19.81,33.32,9.41,20.22,33.90,13.83)
    return [a.fuse(lip1).removeSplitter(),b.fuse(lip2).removeSplitter()]


def access_panel(full):
    lid=full.common(casting(SERVICE,SEAT,38.14,-.11,.19,.16))
    lid=axis_round(lid,"Y",FRONT,.172)
    lid=fused([lid]+snap_hooks())
    lid=lid.cut(cylinder(*EYE,1.14,35.22,38.17))
    lid=lid.cut(cylinder(*EYE,2.06,36.42,38.12))
    screw=fastener(*EYE,36.42,1,2.,5.,1.795,1.13,1.28)
    parts=[ring(*EYE,1.766,1.01,31.16,32.62),
           ring(*EYE,1.62,1.01,32.60,33.09),ring(*EYE,1.766,1.01,33.05,34.52),
           ring(*EYE,1.61,1.01,34.50,34.91),ring(*EYE,1.766,1.01,34.87,35.83)]
    insert=fused(parts)
    return lid,screw,insert


def knee_lip():
    return ring(-L1,0.,7.09,5.62,35.09,36.46)


def throat(y0,y1):
    cut=box(-86.71,y0,-27.,-5.68,y1,.08)
    cut=round_edges(cut,2.9,lambda e:e.BoundBox.YLength>y1-y0-.1)
    return cut


def rim_sections():
    lower=casting(HOOD,8.72,9.43,-.94)
    lower=lower.cut(casting(HOOD,8.52,9.52,-2.53))
    upper=casting(HOOD,9.31,11.50,-1.66,.19)
    upper=upper.cut(casting(HOOD,9.24,11.76,-2.51))
    return fused([upper,lower])


def clips():
    rim=rim_sections()
    seq=[]
    for a,b in [(-75.2,-61.4),(-38.4,-26.6),(-5.8,4.8)]:
        step=box(a,8.23,24.86,b,12.55,31.)
        tab=rim.common(step)
        d=(b-a)*.5
        x=(a+b)*.5
        z=29.21+(x+74.59)*.62/(12.55+74.59)
        detent=box(-d+.55,10.48,-1.89,d-.55,11.12,-1.21)
        detent=round_edges(detent,.18,lambda e:e.BoundBox.XLength>1.1)
        land=box(-d+.32,10.36,-2.08,d-.32,11.25,-1.08)
        slope=math.atan2(.62,12.55+74.59)
        seq.append((tab.fuse(orient_xz(detent,(x,z),slope)).removeSplitter(),orient_xz(land,(x,z),slope)))
    for start,step in [(-90.95,1.),(29.2,-1.)]:
        a,b=(start-.1,start+3.5) if step>0 else (start-3.5,start+.1)
        slot=box(a,8.35,4.3,b,12.36,12.12)
        tab=rim.common(slot)
        x=start+step*1.55
        bump=round_box(x-.41,10.50,4.83,x+.41,11.11,11.5,.25)
        land=round_box(x-.55,10.32,4.47,x+.55,11.32,11.85,.21)
        seq.append((tab.fuse(bump).removeSplitter(),land))
    return seq


def relief():
    curve=Part.BezierCurve()
    curve.setPoles([V(x,y,0.) for x,y in [(31.,2.95),(36.,2.95),(42.,2.95),(45.,3.63),(50.,3.63),(54.,3.63)]])
    edges=[curve.toShape()]
    for u,v in [((54.,3.63),(102.,3.63)),((102.,3.63),(102.,0.)),((102.,0.),(31.,0.)),((31.,0.),(31.,2.95))]:
        edges.append(Part.makeLine(V(*u,0.),V(*v,0.)))
    return Part.Face(Part.Wire(edges)).revolve(O,Y,360.)

def draw_hood(a,b,offset,crown,edge=0.,back=False):
    ratio=math.tan(math.radians(DRAFT))
    def station(y):
        delta=y-BACK if back else START-y
        return rounded_profile(HOOD,y,offset+ratio*delta)
    shape=Part.makeLoft([station(a),station(b)],True,True)
    if crown:
        shape=axis_round(shape,"Y",a if back else b,crown)
    if edge:
        shape=axis_round(shape,"Y",b if back else a,edge)
    return shape


@lru_cache(1)
def plastics():
    full=draw_hood(START,FRONT,0.,FLASH,.21)
    face=full.cut(draw_hood(START-.19,FRONT-WALL,-WALL,FLASH-WALL))
    face=face.cut(throat(9.5,32.12))
    face=face.cut(cylinder(0.,0.,7.72,9.06,13.05))
    face=face.fuse(knee_lip()).removeSplitter()
    face=face.cut(cylinder(-L1,0.,5.696,34.66,38.27))
    face=face.cut(Part.makeCone(5.696,7.46,1.12,V(-L1,36.94,0.),Y))
    bridge=round_box(-8.42,24.6,-4.61,24.81,32.75,-2.36,.42)
    face=face.fuse(bridge).removeSplitter()
    face=face.fuse(latch_frame()).removeSplitter()
    face=face.cut(casting(SERVICE,SEAT,38.54,.117,0.,.07))
    lid,screw,insert=access_panel(full)
    rear=draw_hood(3.01,BACK,-.02,5.70,.23,True)
    rear=rear.cut(draw_hood(4.63,10.18,-1.59,4.13,back=True))
    rear=rear.cut(cylinder(0,0,22.14,2.81,10.47))
    rear=rear.cut(throat(2.81,10.39))
    port=[(-83.41,-3.16,3.05),(-83.41,14.69,4.11),(-75.09,20.66,3.66),
          (-61.49,20.66,3.92),(-58.48,3.76,3.09),(-64.62,-3.16,3.09)]
    rear=rear.cut(casting(port,2.64,7.71)).cut(relief()).removeSplitter()
    for hook,land in clips():
        rear=rear.fuse(hook).removeSplitter()
        face=face.cut(land)
    return face,rear,lid,screw,insert


def hip_stamp():
    x=14.3
    z=-9.5
    def p(a,b):
        return V(a,24.,b)
    edges=[Part.makeLine(p(-x,z),p(x,z)),
           Part.Arc(p(x,z),p(x+1.14,z-.74),p(x+.71,z-2.13)).toShape(),
           Part.Arc(p(x+.71,z-2.13),p(0,-18.95),p(-x-.71,z-2.13)).toShape(),
           Part.Arc(p(-x-.71,z-2.13),p(-x-1.14,z-.74),p(-x,z)).toShape()]
    return Part.Face(Part.Wire(edges)).extrude(Y*4.)


@lru_cache(1)
def hip_cup():
    r=26.17
    main=axis_round(cylinder(0,0,r,2.96,25.97),"Y",25.97,3.92)
    core=axis_round(cylinder(0,0,r-1.53,2.50,24.44),"Y",24.44,2.39)
    cup=main.cut(core).cut(box(-31.,2.14,-4.79,31.,29.,31.0))
    opening=box(-30.,4.64,-22.20,-9.1,24.35,-4.36)
    opening=round_edges(opening,.47,lambda e:e.BoundBox.XLength>14.0)
    cup=cup.cut(opening)
    stamp=hip_stamp()
    stamp.translate(V(0,1.49,0))
    cover=cup.common(stamp)
    inset=stamp.copy()
    inset.scale(.985,V(0.,25.49,-13.71))
    panel=cover.common(inset)
    panel=axis_round(panel,"Y",25.97,.15)
    cup=cup.cut(stamp)
    heel=ring(0,0,26.17,21.99,-1.68,2.82)
    heel=axis_round(heel,"Y",-1.68,.47)
    heel=axis_round(heel,"Y",2.82,.28)
    step=ring(0,0,23.7,22.24,2.76,3.01).cut(box(-27.,2.,-26.,27.,4.,-4.55))
    heel=heel.fuse(step).removeSplitter()
    skirt=ring(0,0,26.17,21.93,2.82,4.63)
    skirt=skirt.common(box(-28,2.71,-28,28,4.9,-4.80))
    cup=cup.fuse(skirt).removeSplitter()
    seal=ring(0,0,25.82,22.07,-2.32,-1.68)
    seal=axis_round(seal,"Y",-2.32,.16)
    return heel,cup,panel,seal


def dress_leg(a,s):
    from shin import shank
    face,rear,lid,screw,insert=plastics()
    shoulder,cup,badge,seal=hip_cup()
    case="Thigh_Outer_Shell"
    door="Thigh_Service_Hatch"
    cap="Thigh_Hip_Cup"
    inner="Thigh_Return_Shell"
    flange="Thigh_Hip_Shoulder"
    access="Thigh_Service_Screw"
    brass="Thigh_Service_Insert"
    details=dict(case=True,load=False,source=REFERENCE,confidence=BASIS)
    a.add(case,face.copy(),"大腿外侧罩","PC_ABS_WHITE","thigh",
        "髋端沿圆肩贴合，五处内扣承接内盖，膝端绕开外轴肩",["Thigh_Carrier",door,brass,inner,cap,"Knee_Hinge_Shaft"],
        joint="snap_lip_clamped",detail={"profile_xzr":HOOD,"wall_mm":WALL,"outer_face_mm":FRONT,"crown_radius_mm":FLASH,
        "draft_deg":DRAFT,"finish":"textured A face, finer grain on draw walls","process_ref":"https://www.protolabs.com/resources/design-tips/improving-part-moldability-with-draft/","seam_mm":START-BACK,"axis":"+Y","process":"injection moulding, textured cavity, side actions at hidden latch pockets"},**details)
    a.add(inner,rear.copy(),"大腿内侧回边盖","PC_ABS_WHITE","thigh","两侧和顶面内扣入槽，膝侧留出线口",
        [case,flange,"Thigh_Carrier"],joint="snap_lip_clamped",out=(0,-15,0),
        detail={"hooks":5,"process":"injection moulding, flexible strip ejection"},**details)
    a.add(door,lid.copy(),"髋端检修盖","PC_ABS_WHITE","thigh","先插上缘和侧边卡舌，再由单颗螺钉压紧内座",
        [case,access],joint="snap_lip_clamped",detail={"profile_xzr":SERVICE,"fit_mm":.227,"hooks":2,"counterbore_mm":4.12},**details)
    a.add(access,screw.copy(),"检修盖内六角螺钉","BLACK_ALU","thigh","M2 × 5 mm · 黑色低头螺钉沉入检修盖",
        [door,brass],kind="fasteners",joint="fastener_bolted",source=REFERENCE,load=False,
        confidence="One black head observed. Hardware size and finish inferred.",detail={"position_xz_mm":EYE,"thread":"M2","material_override":"black coated stainless"})
    a.add(brass,insert.copy(),"检修盖螺纹嵌件","BRASS","thigh","双槽黄铜嵌件热熔入内座",[case,access],
        kind="fasteners",joint="heat_set_insert",source=REFERENCE,load=False,confidence=BASIS,detail={"thread":"M2","od_mm":3.532})
    a.add(flange,shoulder.copy(),"髋轴环形包边","PC_ABS_WHITE","thigh","沿髋端法兰装入，内侧黑色唇边对应轴承",
        ["Hip_Flange",inner,cap,"Thigh_Hip_Dust_Seal"],joint="snap_lip_clamped",
        detail={"outer_radius_mm":26.17,"clear_bore_mm":43.98},**details)
    a.add(cap,cup.copy(),"髋轴下半圆壳","PC_ABS_WHITE","thigh","沿髋轴环定位，内侧开推杆摆动窗",
        [flange,case,"Thigh_Hip_Inlay"],joint="snap_lip_clamped",
        detail={"outer_radius_mm":26.17,"wall_mm":1.53,"lip_radius_mm":3.92},**details)
    a.add("Thigh_Hip_Inlay",badge.copy(),"圆壳月牙嵌片","PA6_NATURAL","thigh","下半圆预留沉槽，背胶贴合",
        [cap],joint="adhesive_bonded",**details)
    a.add("Thigh_Hip_Dust_Seal",seal.copy(),"髋根防尘圈","GROMMET","thigh","轴肩内侧防尘唇",
        [flange],joint="elastomer_seal",**details)
    shank(s)
