import math
from functools import lru_cache
from shop import Part,V,O,X,Y,Z,box,polar,cylinder,ring,sector,span,orient_xz,compound,fused,smooth_sides,round_edges,section
from industrial import meridian,axis_round
from rotary import repeat
from wheel_tire import BEAD,FACE,add_tire
from wheel_motion import SWING

SOURCE="Mondo EP10 CN 73, 77.4, 79.3, 85.9, 88, 93.15-93.42 s. kpopRC 512.72 s"
FACE_SCOPE="Visible features from official footage. Section, retention, dimensions and plastic grades reconstructed."
OUTER=24.61
MOTOR_SEAT=3.1
FIX_R=10.31
ANGLES=(90.,210.,330.)


def arc_piece(a,h,r1,r2,lo,hi):
    return sector(0,0,r1,r2,math.radians(a-h),math.radians(a+h),lo,hi)


def index_screw(x,z):
    head=axis_round(cylinder(0,0,2.02,5.38,6.86),"Y",6.86,.63)
    cut=box(-1.25,6.,-.277,1.25,7.1,.277)
    head=head.cut(cut.fuse(orient_xz(cut.copy(),(0,0),math.pi*.5))).removeSplitter()
    shaft=cylinder(0,0,1.1,1.38,5.41)
    return orient_xz(head.fuse(shaft).removeSplitter(),(x,z),math.atan2(z,x)+.13)


@lru_cache(1)
def spindle():
    disc=smooth_sides(cylinder(0,0,OUTER,MOTOR_SEAT,4.89),.28)
    hub=cylinder(0,0,15.53,4.81,9.31)
    hub=hub.fuse(ring(0,0,15.73,14.74,4.81,9.74))
    hub=hub.fuse(smooth_sides(cylinder(0,0,2.84,9.10,9.96),.238))
    hub=hub.cut(cylinder(0,0,1.504,7.98,10.31))
    web=arc_piece(90,7.18,14.38,24.57,4.81,10.35)
    web=axis_round(web,"Y",10.35,.197)
    ribs=[disc,hub,web]
    pins=[]
    for i,angle in enumerate(ANGLES):
        for d in (-17.85,17.85):
            high=6.84 if (i==1 and d>0) or (i==2 and d<0) else 9.22
            ribs.append(arc_piece(angle+d,1.27,15.38,24.52,4.8,high))
        for sign in (-1,1):
            ribs.append(arc_piece(angle+sign*12.9,5.21,15.38,17.17,4.8,8.86))
        if i:
            root=arc_piece(angle,13.21,15.06,18.57,4.79,8.90)
            catch=arc_piece(angle,13.28,15.22,20.22,8.85,10.29)
            ribs.extend([root,axis_round(catch,"Y",10.29,.158)])
        ribs.append(arc_piece(angle+60,8.24,15.38,24.55,4.83,6.57))
        for d in (-9.15,9.15):
            ribs.append(arc_piece(angle+60+d,1.04,15.41,24.56,4.81,9.39))
    all_parts=fused(ribs)
    bores=[]
    for angle in ANGLES:
        x,z=polar(FIX_R,math.radians(angle))
        bores.extend([cylinder(x,z,1.16,2.63,5.55),cylinder(x,z,2.39,5.38,11.)])
        pins.append(index_screw(x,z))
        u,v=polar(9.3,math.radians(angle+60.))
        bores.append(cylinder(u,v,1.535,9.04,9.74))
    plate=all_parts.cut(compound(bores)).removeSplitter()
    plate=plate.cut(cylinder(0,0,5.46,2.84,4.39))
    marker=cylinder(0,21.94,1.41,10.35,10.385)
    return plate,compound(pins),marker


def add_spindle(w):
    plate,screws,marker=spindle()
    kw=dict(source=SOURCE,confidence=FACE_SCOPE)
    w.add("Wheel_Quick_Plate",plate.copy(),"轮端快拆驱动盘","PA6_NATURAL","wheel","三孔端面锁固，端面筋传扭，双肩防脱",
          ["Wheel_Drive_Screws","Wheel_Hub_Rotor_Cup","Wheel_Standard_Hub","Wheel_OffRoad_Hub"],joint="fastener_bolted",
          detail={"outside_diameter_mm":OUTER*2,"bolt_radius_mm":FIX_R,"mount_y_mm":MOTOR_SEAT,"process":"injection moulded, side actions on retainers"},**kw)
    w.add("Wheel_Drive_Screws",screws.copy(),"驱动盘十字沉孔螺钉","BLACK_OXIDE","wheel","三颗十字盘头螺钉锁入转杯端盖",
          ["Wheel_Quick_Plate","Wheel_Hub_Rotor_Cup"],joint="fastener_bolted",
          detail={"count":3,"thread_envelope_mm":2.2,"length_under_head_mm":4.0},**kw)
    w.add("Wheel_Index_Dot",marker.copy(),"驱动盘定位红点","INDEX_INK","wheel","轮端定位柱顶部移印",
          ["Wheel_Quick_Plate"],load=False,joint="printed",detail={"diameter_mm":2.82},**kw)


@lru_cache(1)
def sleeve():
    profile=[
        ((BEAD,7.25),(BEAD,25.56)),
        ((BEAD,25.56),(BEAD,25.87),(31.04,FACE),(30.74,FACE)),
        ((30.74,FACE),(29.19,FACE),(27.89,25.93),(26.48,25.79)),
        ((26.48,25.79),(26.06,25.76),(25.98,25.62),(25.98,25.26)),
        ((25.98,25.26),(25.98,23.82)),
        ((25.98,23.82),(28.1,23.82)),
        ((28.1,23.82),(29.53,23.82),(29.68,23.58),(29.68,22.5)),
        ((29.68,22.5),(29.68,13.77)),
        ((29.68,13.77),(29.68,12.58),(28.72,12.39),(27.86,12.39)),
        ((27.86,12.39),(26.04,12.39)),
        ((26.04,12.39),(26.04,7.29)),
        ((26.04,7.29),(26.04,6.81),(26.39,6.74),(26.73,6.74)),
        ((26.73,6.74),(30.6,6.74)),
        ((30.6,6.74),(31.02,6.74),(BEAD,6.86),(BEAD,7.25))]
    shell=meridian(profile)
    shell=shell.cut(ring(0,0,29.68,27.35,6.42,10.76))
    web=cylinder(0,0,26.66,10.75,12.39)
    web=web.cut(arc_piece(90,19.88,4.5,25.02,10.24,13.18))
    for a in (210+SWING*.5,330-SWING*.5):
        web=web.cut(arc_piece(a,16.34,18.73,22.82,10.24,13.24))
    for a in [30,150]:
        web=web.cut(arc_piece(a,13.,6.,14.,10.22,12.75))
    keys=[]
    for a in [30,150,270]:
        k=arc_piece(a,7.79,16.38,24.29,6.72,10.88)
        k=axis_round(k,"Y",6.72,.25)
        keys.append(k)
    tongue=arc_piece(90,7.16,13.74,27.61,10.70,17.77)
    tongue=axis_round(tongue,"Y",17.77,.203)
    root=arc_piece(90,6.87,25.91,29.98,12.23,19.52)
    for a in range(30,360,60):
        keys.append(arc_piece(a,1.11,26.05,29.92,12.26,24.01))
    hub=fused([shell,web,root,tongue,*keys,cylinder(0,0,4.0,11.78,17.94)])
    hub=hub.cut(cylinder(0,0,1.71,10.29,18.3))
    index=ring(0,21.94,1.63,.959,17.77,17.81).cut(sector(0,21.94,.22,2.,1.32,1.82,17.62,18.04))
    return hub,index


def leaf():
    base=meridian([
        ((2.89,18.1),(15.6,18.1)),
        ((15.6,18.1),(20.1,18.1),(22.,22.18),(25.61,22.18)),
        ((25.61,22.18),(25.61,24.54)),
        ((25.61,24.54),(25.61,25.48),(25.36,25.62),(24.72,25.62)),
        ((24.72,25.62),(22.96,25.62),(20.26,20.18),(16.87,20.18)),
        ((16.87,20.18),(2.89,20.18)),
        ((2.89,20.18),(2.89,18.1))])
    arc=math.radians(90.-SWING)
    dz=.16
    x=(math.sin(arc)*dz-dz)/math.cos(arc)
    mask=section([(dz,-x),(dz,34.),(34.,34.),(34.,-34.*math.tan(arc)+dz/math.cos(arc))],17.2,28.7)
    leaf=base.common(mask)
    veins=[]
    for upper in [True,False]:
        path=span((2.07,.6),(24.59,.911),.731,.823,18.21,27.33)
        if upper:
            path=path.mirror(O,Z)
        veins.append(orient_xz(path,(0,0),math.pi/2 if upper else math.radians(-90.+SWING)))
    inner=ring(0,0,4.14,2.89,18.1,27.33)
    body=leaf.fuse(fused(veins+[inner]).common(mask).cut(cylinder(0,0,2.89,17.01,29.) )).removeSplitter()
    body=body.cut(cylinder(0,0,3.62,26.11,27.71))
    body=axis_round(body,"Y",27.33,.18)
    stem=arc_piece(330,4.94,20.52,22.23,7.46,22.32)
    relief=meridian([((19.,19.86),(23.,23.37)),((23.,23.37),(23.,25.)),((23.,25.),(19.,25.)),((19.,25.),(19.,19.86))])
    stem=stem.cut(relief)
    pawl=arc_piece(330,4.94,19.13,22.23,7.46,8.69)
    grip=fused([body,stem,pawl])
    if len(grip.Solids)!=1:
        raise ValueError(("Disconnected pawl",len(grip.Solids)))
    return grip


@lru_cache(1)
def clutch():
    finger=leaf()
    fingers=[finger,finger.mirror(O,X)]
    crown=axis_round(cylinder(0,0,3.46,26.26,27.41),"Y",27.41,.42)
    pin=fused([cylinder(0,0,1.69,10.69,18.39),cylinder(0,0,2.68,18.03,26.51),crown])
    return *fingers,pin


def wheels(s,w,compound_tires=True):
    add_spindle(w)
    rim,locator=sleeve()
    first,second,pin=clutch()
    for off in (False,True):
        q="Wheel_OffRoad_" if off else "Wheel_Standard_"
        name="越野轮" if off else "标准轮"
        kw=dict(source=SOURCE,confidence=FACE_SCOPE,kind="wheel_offroad" if off else "wheel_std")
        w.add(q+"Hub",rim.copy(),name+"轮辋与端面键","PC_ABS_WHITE","wheel","三组端面筋对插，固定拨片轴心，胎圈压入止口",
              [q+"Tire","Wheel_Quick_Plate",q+"Pivot"],joint="dog_clutch",detail={"bead_od_mm":BEAD*2,"key_count":3,"process":"two-part injection moulding with core slide and ultrasonic weld"},**kw)
        w.add(q+"Index",locator.copy(),name+"空心定位环","INDEX_INK","wheel","解锁时对齐实心定位点",
              [q+"Hub"],load=False,joint="printed",**kw)
        w.add(q+"Pivot",pin.copy(),name+"捏片转轴","PC_ABS_WHITE","wheel","同心轴铆合定位，留旋转间隙",
              [q+"Hub",q+"Grip_A",q+"Grip_B"],joint="heat_staked",**kw)
        for finger,letter,sign in [(first,"A",1),(second,"B",-1)]:
            w.add(q+"Grip_"+letter,finger.copy(),name+"捏片 "+letter,"PC_ABS_WHITE","wheel","向内捏合释放背钩，轴向拔出。推开锁紧",
                  [q+"Pivot","Wheel_Quick_Plate"],joint="snap_lip_clamped",
                  detail={"signed_unlock_deg":-SWING*sign,"axial_limit_mm":.16,"process":"injection moulded and retained on pivot"},**kw)
        if compound_tires:
            add_tire(w,off)
