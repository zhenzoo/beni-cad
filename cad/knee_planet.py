from shop import *
from axis_ratio import *
from rotary import d_shaft
from hip_output import through_axle,journal,local
from functools import lru_cache

SCOPE="Unobserved reduction. Design inside measured model journal. One transverse module, four equally spaced gears, two independent shafts. Torque and backlash require tests."
SOURCE="Open-Beni L2 armature and output limit. Geometry derived from journal, 688 bearings, 4.88 mm loom bore and unchanged crank datum."
KEYS=[xy(math.pi/8+i*math.pi/2,15.417) for i in range(4)]
REPLACE=["Knee_Hollow_Spindle","Knee_Shaft_Clips","Knee_Spindle_Spacers","Hip_Journal"]
MOTORS={"Knee_Coaxial_Motor_Rotor":"knee_motor","Knee_Rotor_Magnets":"knee_motor","Knee_Pilot_Inner_Race":"knee_motor","Knee_Pilot_Balls":"knee_motor_cage","Knee_Pilot_Cage":"knee_motor_cage"}
def wire(n,y,inner=False):
    rows=[]
    for kind,ps in profile(n,inner,phase=math.pi/n if inner else 0.):
        v=[V(x,y,z) for x,z in ps]
        if kind=="line":edge=Part.makeLine(*v)
        elif kind=="arc":edge=Part.Arc(*v).toShape()
        elif kind=="involute":
            c=Part.BSplineCurve()
            c.interpolate(v)
            edge=c.toShape()
        else:raise KeyError(kind)
        rows.append(edge)
    out=Part.Wire(rows)
    if not out.isClosed():raise RuntimeError("open profile")
    return out

def circle(r,y):
    return Part.Wire(Part.makeCircle(r,V(0.,y,0.),Y))

def gear(n,r,y0,y1):
    w=wire(n,y0)
    return Part.makeFace([w,circle(r,y0)],"Part::FaceMakerBullseye").extrude(Y*(y1-y0))

def drill(base,holes,r,y0,y1):
    return base.cut(compound(cylinder(x,z,r,y0,y1) for x,z in holes))

def cheek(lo,hi,hole):
    a=ring(0,0,11.53,hole,lo,hi)
    a=drill(a,[pin_pos(i) for i in range(N)],PIN+.009,lo-.1,hi+.1)
    for i in range(4):
        u=i*math.pi/2+math.pi/4
        x,z=xy(u,8.78)
        a=a.cut(cylinder(x,z,2.215,lo-.25,hi+.25))
    return smooth_sides(a,.092)

@lru_cache(None)
def components():
    blanks={}
    def put(k,q):
        if not q.isValid() or q.Volume<=0:raise ValueError(k)
        blanks[k]=local(q)
    put("Knee_Sun",gear(ZS,BORE,GEAR0,GEAR1))
    ring0=33.62
    ring1=43.72
    outer=circle(15.362,ring0)
    inner=wire(ZR,ring0,True)
    annulus=Part.makeFace([outer,inner],"Part::FaceMakerBullseye").extrude(Y*(ring1-ring0))
    put("Knee_Annulus",drill(annulus,KEYS,.736,ring0-.5,ring1+.3))
    put("Hip_Journal",drill(journal(),KEYS,.737,33.579,46.502))
    put("Knee_Key_Pins",compound(smooth_sides(cylinder(x,z,.729,33.611,46.398),.078) for x,z in KEYS))
    put("Knee_Ring_Spacer",ring(0,0,14.45,13.845,ring1,46.42))
    put("Knee_Bond",ring(0,0,15.295,14.51,33.55,ring0).cut(compound(cylinder(x,z,.75,33.,34.) for x,z in KEYS)))
    planet=gear(ZP,BEARING+.008,GEAR0,GEAR1)
    pins=[]
    shells=[]
    washers=[]
    for j in range(N):
        u,theta=planet_angles(j)
        x,z=pin_pos(j)
        light=planet.copy()
        light=drill(light,[xy(math.tau*k/5,3.365) for k in range(5)],.848,GEAR0-.5,GEAR1+.5)
        light.rotate(O,-Y,math.degrees(theta))
        light.translate(V(x,0,z))
        put("Knee_Planet"+str(j+1),light)
        pins.append(smooth_sides(cylinder(x,z,PIN,33.073,44.182),.135))
        shells.append(ring(x,z,BEARING,PIN+.021,GEAR0,GEAR1))
        for a,b in [(34.344,34.494),(41.424,41.574)]:washers.append(ring(x,z,2.403,PIN+.05,a,b))
    put("Knee_Carrier_Shafts",compound(pins))
    put("Knee_Thrust_Washers",compound(washers))
    put("Knee_Gear_Bearings",compound(shells))
    put("Knee_Carrier_Plate",cheek(33.031,34.338,4.227))
    put("Knee_Follower_Plate",cheek(41.579,44.218,3.465))
    put("Knee_Pilot_Liner",ring(0,0,3.45,2.92,41.514,45.306))
    a=through_axle()
    stub=a.common(cylinder(0,0,4.52,9.,34.106))
    stub=stub.fuse(ring(0,0,3.034,BORE,34.,GEAR0)).removeSplitter()
    put("Knee_Sun_Shaft",stub)
    put("Knee_Sun_Tip",ring(0,0,2.902,BORE,GEAR1,45.26))
    shaft=a.common(cylinder(0,0,4.32,44.218,61.))
    put("Knee_Hollow_Spindle",shaft.cut(cylinder(0,0,3.465,44.,45.345)))
    for side,clips,shims in [
            ("Motor",[(11.44,12.04,0.),(31.85,32.57,-.63)],[(12.05,13.),(18.,28.19),(32.58,32.992)]),
            ("Shaft",[(53.59,54.23,1.87),(58.98,59.64,2.86)],[(44.218,48.47),(54.25,54.93)])]:
        put("Knee_"+side+"_Clips",compound(circlip(0,0,x,y,3.322,4.965,phase) for x,y,phase in clips))
        put("Knee_"+("Spindle" if side=="Shaft" else side)+"_Spacers",compound(ring(0,0,4.977,4.004,x,y) for x,y in shims))
    return blanks

def install(a):
    parts=components()
    seen=set()
    def put(k,name,mat,motion,fix,tgt,info=None,joint="shaft_keyed_circlip"):
        a.add(k,parts[k].copy(),name,mat,motion,fix,tgt,source=SOURCE,confidence=SCOPE,detail=info,joint=joint)
        seen.add(k)
    steel="STEEL_BEARING"
    output="crank"
    drive="knee_motor"
    rings=[f"Knee_Planet{i+1}" for i in range(N)]
    sun="Knee_Sun";ann="Knee_Annulus";seat="Hip_Journal"
    prop="Knee_Carrier_Shafts"
    plate="Knee_Follower_Plate"
    bridge="Knee_Carrier_Plate"
    shaft="Knee_Hollow_Spindle"
    feed="Knee_Sun_Shaft"
    put(ann,"80 齿内齿圈",steel,"thigh","四键传扭与端垫定位",[seat,"Knee_Key_Pins"]+rings,gear_data())
    put(seat,"轴颈与减速器止口","PA6_NATURAL","thigh","轴承止肩与内圈键槽",[ann,"Hip_Driven_Pulley","Hip_Bearing_Inner_Race","Hip_Journal_Clip","Hip_Flange"],dict(journal_mm=39.994))
    put("Knee_Key_Pins","内齿圈传力销",steel,"thigh","四处半圆键槽轴向压入",[seat,ann,"Hip_Flange"],dict(diameter_mm=1.458,count=4))
    put("Knee_Bond","齿圈座垫膜","BOND_FILM","thigh","环形压合",[ann,seat])
    put("Knee_Ring_Spacer","端盖定位环","ALU_6061","thigh","法兰顶紧内齿圈",[ann,"Hip_Flange"])
    put(feed,"减速器中空输入轴",steel,drive,"与太阳轮由同一轴坯车制后滚齿",[sun,"Knee_Coaxial_Motor_Rotor","Knee_Pilot_Inner_Race"],dict(bore_mm=4.88))
    put("Knee_Sun_Tip","输入轴导向轴颈",steel,drive,"轴端与太阳轮同坯",[sun,"Knee_Pilot_Liner"])
    put(sun,"20 齿太阳轮",steel,drive,"整体轴齿滚切",[feed]+rings,gear_data())
    for i,k in enumerate(rings):
        put(k,f"行星齿轮 {i+1}",steel,"planet"+str(i+1),"销轴铜套支承与止推垫片限位",[sun,ann,"Knee_Gear_Bearings"],dict(index=i,center=pin_pos(i),teeth=ZP,face_mm=FACE))
    put(prop,"行星架四销",steel,output,"双侧压铆夹紧行星架",[bridge,plate,"Knee_Gear_Bearings"],dict(diameter_mm=2*PIN))
    put("Knee_Thrust_Washers","止推垫圈","BRASS",output,"齿轮端面限位",[bridge,plate]+rings)
    put("Knee_Gear_Bearings","含油滑动轴套","BRASS",output,"轴销支承",[prop]+rings)
    put(bridge,"行星架前板","ALU_6061",output,"四销铆接与压合",[prop])
    put(plate,"行星架输出盘",steel,output,"整体车削输出轴与传力盘",[prop,shaft])
    put("Knee_Pilot_Liner","同轴输出盘导向套","BRASS",output,"压入输出盘",["Knee_Sun_Tip",plate,shaft])
    put(shaft,"膝关节输出半轴",steel,output,"削平榫压入曲柄",[plate,"Knee_Aft_Inner_Race","Knee_Drive_Crank"],dict(bore_mm=4.88,end_flat_mm=3.458))
    for i,j,k in [("Shaft","Spindle",shaft),("Motor","Motor",feed)]:
        mot=drive if j=="Motor" else output
        put("Knee_"+i+"_Clips","轴端开口挡圈","SPRING_WIRE",mot,"轴槽限位",[k])
        put("Knee_"+j+"_Spacers","轴颈隔套","ALU_6061",mot,"内圈与端面定位",[k])
    if seen!=set(parts):raise ValueError(seen^set(parts))
