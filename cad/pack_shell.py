import math
import FreeCAD as App
import Part
from shop import V,O,X,Y,Z,box,compound,section,fused,round_edges
from params import BAT_L,BAT_W,BAT_H,BAT_X_CENTER,BAT_Z_CENTER,MATERIALS
from pack_profile import *

ORIGIN=V(BAT_X_CENTER-.5*BAT_L,0,BAT_Z_CENTER)
assert (BAT_L,BAT_W,BAT_H)==(LENGTH,GRIP_WIDTH,HEIGHT)


def curve(points):
    if len(points)==2:return Part.makeLine(*[V(*p) for p in points])
    c=Part.BezierCurve()
    c.setPoles([V(*p) for p in points])
    return c.toShape()


def surface(net):
    nu,nv=len(net),len(net[0])
    s=Part.BSplineSurface()
    s.buildFromPolesMultsKnots([[V(*q) for q in row] for row in net],
        [nu,nu],[nv,nv],[0.,1.],[0.,1.],False,False,nu-1,nv-1)
    return s.toShape()


def soft_volume(stations):
    sections=[outline(*q) for q in stations]
    faces=[Part.Face(Part.Wire([curve(q) for q in s])) for s in [sections[0],sections[-1]]]
    for group in (sections[:-1],sections[-2:]):
        for net in zip(*group):faces.append(surface(net))
    sh=Part.makeShell(faces)
    if not sh.isClosed():raise ValueError("open profile")
    body=Part.makeSolid(sh)
    if body.Volume<0:body.reverse()
    if not body.isValid():raise ValueError("invalid surface")
    return body


def cuboid(x0,y0,z0,x1,y1,z1,r=0.,axis=None):
    s=box(x0,y0,z0,x1,y1,z1)
    if r:
        s=round_edges(s,r,None if axis is None else lambda e:abs(e.tangentAt(0).dot(axis))>.99999)
    return s


def rectwire(x,a,b,r):
    p=outline(x,a,b,r)
    return Part.Wire([curve(q) for q in p])


def strip(x,a,b,r,length):
    return Part.Face(rectwire(x,a,b,r)).extrude(X*length)


def drill(x0,x1,y,z,r):
    return Part.makeCylinder(r,x1-x0,V(x0,y,z),X)


def recess(z):
    pts=[(-.7,0),(-.7,7.24),(-.02,7.24),(.17,6.96),(.49,6.45),(.6,6.34),(.6,5.9),(.83,5.9),(.83,3.0),(2.2,3.0),(2.2,0)]
    v=[V(x,y,z) for x,y in pts]
    cutter=Part.Face(Part.makePolygon(v+[v[0]])).revolve(V(0,0,z),X,360)
    sel=lambda e:e.Length>35 and abs(e.CenterOfMass.x-.6)<.01
    return round_edges(cutter,.07,sel)


def press():
    z=BUTTON_Z
    button=drill(.185,.57,0,z,BUTTON_R)
    button=round_edges(button,.148)
    stem=drill(.518,1.97,0,z,2.78)
    return button.fuse(stem).removeSplitter()


def aperture(y):
    top=LED_Z+1.06
    base=LED_Z-1.06
    c=fused([drill(-.7,2.2,y,z,1.09) for z in (base,top)]+[box(-.7,y-1.09,base,2.2,y+1.09,top)])
    return c


def socket_void():
    return cuboid(8.82,22.96,-16.31,25.2,33.0,16.31,.42,Y)


def lid():
    body=soft_volume(blank())
    hollow=soft_volume(samples(1.67,18.,4.42,42.4,71.6,4.95,3.52,.009))
    body=body.cut(hollow)
    if body.Volume<100:raise RuntimeError("Empty battery lid")
    body=body.cut(recess(BUTTON_Z))
    for y in LED_Y:body=body.cut(aperture(y))
    front=lambda e:abs(e.BoundBox.XMin)<1.e-5 and abs(e.BoundBox.XMax)<1.e-5 and e.BoundBox.ZMin>16 and e.BoundBox.ZMax<23 and e.Length<5
    body=round_edges(body,.225,front)
    ct=socket_void()
    for s in (1,-1):
        body=body.cut(ct if s>0 else ct.mirror(O,Y))
    return body


def lend(slot,margin=0.):
    front,back=slot
    return strip(front,22.52+margin,36.96+margin,6.,back-front).cut(
        strip(front-.08,21.44-margin,35.81-margin,4.9,back-front+.16))


def clip_bank():
    pair=[]
    for s in (-1,1):
        wedge=[(22.93,1.50),(22.93,2.10),(27.,2.10),(27.,2.61),(27.28,2.61),(28.0,1.96),(28.0,1.50)]
        q=section([(z*s,y) for y,z in wedge],0,2.9)
        q.rotate(O,V(1,1,1),120)
        q.rotate(O,V(1,1,1),120)
        q.translate(V(12.8,0,0))
        pair.append(q)
    return compound(pair)


def on_axis_y(x,z,y0,y1,r):
    return Part.makeCylinder(r,y1-y0,V(x,y0,z),Y)


def base_plate():
    body=lid()
    rim=lend((16.14,JOIN+.3))
    s=body.cut(rim)
    catch=clip_bank()
    for a in [-1,1]:
        body=catch if a>0 else catch.mirror(O,Y)
        s=s.fuse(body)
        for z in (-9.7,9.7):
            peg=on_axis_y(14.12,z,22.94,25.19,1.04)
            peg=round_edges(peg,.24,lambda e:e.CenterOfMass.y>25.15)
            s=s.fuse(peg if a>0 else peg.mirror(O,Y))
    return s


def extrude_xy(profile,lo,hi):
    p=[V(x,y,lo) for x,y in profile]
    return Part.Face(Part.makePolygon(p+p[:1])).extrude(Z*(hi-lo))


def grip():
    shell=cuboid(9.11,25.085,-16.,24.56,31.39,16.,1.27)
    interior=cuboid(10.16,24.18,-14.88,23.35,30.15,14.88,.72)
    skin=shell.cut(interior)
    rib=box(11.65,26.22,-4.25,16.85,27.,4.25).cut(box(12.3,26.,-2.20,16.23,27.21,2.20))
    anchor=[box(11.65,26.7,z-.48,16.85,30.23,z+.48) for z in (-3.78,3.78)]
    for z in (-9.7,9.7):
        peg=on_axis_y(14.12,z,28.02,30.2,1.04)
        anchor.append(round_edges(peg,.22,lambda e:e.CenterOfMass.y<28.05))
    arm=extrude_xy([(20.6,24.51),(30.6,24.51),(34.6,25.02),(34.6,25.56),(30.5,26.93),
                    (29.12,26.93),(29.12,25.46),(24.28,25.46),(24.28,28.55),(20.6,28.55)],-12.55,12.55)
    arm=round_edges(arm,.158,lambda e:e.BoundBox.ZLength>24.)
    lightening=cuboid(22.88,23.3,-11.6,28.05,24.91,11.6,.32,Y)
    arm=arm.cut(lightening)
    return fused([skin,rib,arm]+anchor)


def knurl():
    dots=[]
    for row in range(-13,14):
        for c in range(-5,6):
            x=16.75+1.1*c+(.55 if row%2 else 0.)
            z=row*1.04
            if (x-16.75)**2/36+(z/14.)**6>1:continue
            dots.append(Part.makeCone(.185,.113,.11,V(x,31.39,z),Y))
    return compound(dots)


def spring(z,stroke=0.):
    from shop import coil
    s=coil(6.25,.18,1.475,7.19-stroke)
    s.rotate(O,Z,90)
    s.translate(V(14.12,22.96,z))
    return s


def guide(sign,z):
    x=19.55
    outer=25.32 if sign==1 and z>0 else 24.56
    track=extrude_xy([(x,22.0),(36.4,22.),(36.4,outer-1.08),(34.7,outer),(x,outer)],z-1.53,z+1.53)
    return round_edges(track,.255)


def label_plate(dx=0.):
    return cuboid(50.8, -17.22-dx, -31.33-dx,51.+dx,17.22+dx,21.65+dx,1.28,X)


def nose():
    split=JOIN+SPLIT*.5
    case=soft_volume(samples(51.,split-51.,-3.74,TUB,74.86,5.05,3.27,-.0166))
    neck=strip(split,26.2,37.45,6.04,2.18)
    neck=round_edges(neck,1.136,lambda e:e.BoundBox.XMin>split+2.17)
    neck=neck.cut(socket_void()).cut(socket_void().mirror(O,Y))
    shell=case.fuse(neck)
    rim=lend((16.34,split+.51),-.126)
    shell=shell.fuse(rim)
    inner=soft_volume(samples(49.42,-34.,-2.78,41.64,71.42,4.01,2.32,-.0122))
    shell=shell.cut(inner)
    opening=cuboid(44.07,-13.84,CONTACT-4.53,52.,13.84,CONTACT+4.53,.395,X)
    shell=shell.cut(opening)
    shell=shell.cut(label_plate(.116))
    shell=shell.cut(drill(49.2,51.5,0,23.92,.91))
    for side in (1,-1):
        for z in (-18.95,18.95):
            rail=guide(side,z)
            shell=shell.fuse(rail if side>0 else rail.mirror(O,Y))
    return shell


def optic(y):
    s=fused([drill(.327,2.36,y,z,.991) for z in (LED_Z-1.06,LED_Z+1.06)]+
              [box(.327,y-.991,LED_Z-1.06,2.36,y+.991,LED_Z+1.06)])
    s=round_edges(s,.134,lambda e:e.BoundBox.XMax<.34)
    lip=cuboid(1.67,y-1.47,LED_Z-2.61,1.94,y+1.47,LED_Z+2.61,1.28,X)
    return s.fuse(lip)


def shroud():
    outer=cuboid(44.3,-13.72,CONTACT-4.42,50.9,13.72,CONTACT+4.42,.29,X)
    inner=cuboid(45.22,-13.04,CONTACT-3.79,51.4,13.04,CONTACT+3.79,.195,X)
    inner=inner.fuse(box(45.6,-12.61,CONTACT+3.59,51.,12.61,CONTACT+5.))
    s=outer.cut(inner)
    for k,y in enumerate([CONTACT_PITCH*(i-4.5) for i in range(10)]):
        d=.425 if k in [0,9] else .242
        fin=cuboid(45.,y-d,CONTACT-3.84,50.5,y+d,CONTACT+3.65,.109,Z)
        s=s.fuse(fin)
    for y in CONTACT_Y:
        s=s.cut(box(43.8,y-.55,CONTACT-2.6,45.3,y+.55,CONTACT+2.6))
    return s.removeSplitter()


def blade_slot(y,deflection=.035):
    sides=[]
    for s in (1.,-1.):
        profile=[(44.45,.383),(45.46,.383),(48.93,.085+deflection),(49.41,.085+deflection),(50.29,.319),
                 (50.29,.47),(49.39,.234+deflection),(48.96,.234+deflection),(45.46,.532),(44.45,.532)]
        sides.append(extrude_xy([(x,y+s*f) for x,f in profile],CONTACT-2.51,CONTACT+2.51))
    sides.append(box(44.30,y-.532,CONTACT-2.51,44.45,y+.532,CONTACT+2.51))
    return fused(sides)


def beam(side):
    s=cuboid(19.94,22.65,-30.5,52.72,31.12,30.5,1.52,Y)
    s=s.cut(cuboid(18.,22.25,-16.58,25.06,34.5,16.58,.4,Y))
    for z in (-18.95,18.95):
        outer=25.62 if side==1 and z>0 else 24.84
        slot=cuboid(19.,21.72,z-1.735,48.3,outer,z+1.735,.32,Y)
        s=s.cut(slot)
    s=s.cut(cuboid(23.,22.,-16.59,45.15,25.46,16.59,.12,Y))
    s=s.cut(cuboid(28.93,25.04,-13.21,39.,27.23,13.21,.102,Y))
    s=s.cut(cuboid(25.46,27.95,-15.95,45.45,32.,15.95,.93,Y))
    s=s.cut(cuboid(23.18,26.35,20.86,46.1,32.,28.43,.62,Y))
    s=s.cut(cuboid(23.18,26.35,-28.37,46.1,32.,-20.86,.62,Y))
    return s if side>0 else s.mirror(O,Y)


def cleat():
    main=cuboid(51.31,-31.12,-37.04,53.04,31.12,37.18,4.3,X)
    main=main.cut(cuboid(50.,-14.09,25.76,54.,14.09,36.06,.62,X))
    core=fused([main,beam(1),beam(-1)])
    for y in (-27.,27.):
        for z in (-24.87,24.87):
            core=core.cut(drill(44.,55.,y,z,1.13))
            core=core.cut(drill(18.95,49.,y,z,2.16))
    return core


def plug():
    s=cuboid(51.06,-13.43,CONTACT-4.35,53.87,13.43,CONTACT+4.35,.76,X)
    for y in (-11.87,11.87):
        s=s.fuse(cuboid(46.32,y-.805,CONTACT-3.52,51.7,y+.805,CONTACT+3.59,.29))
    s=s.fuse(cuboid(46.32,-12.47,CONTACT+3.73,51.55,12.47,CONTACT+4.31,.19))
    for y in CONTACT_Y:s=s.cut(box(50.,y-.12,CONTACT-2.41,54.1,y+.12,CONTACT+2.41))
    return s


def blade(y):
    x=46.14 if abs(y)>5.1 else 47.17
    return cuboid(x,y-.12,CONTACT-2.41,54.08,y+.12,CONTACT+2.41,.48,Y)


def seal_strip():
    return lend((16.14,16.34),-.134)


def led_skirt():
    parts=[]
    for y in LED_Y:
        p=cuboid(1.94,y-1.54,LED_Z-2.71,2.69,y+1.54,LED_Z+2.71,1.02,X)
        q=cuboid(1.9,y-1.12,LED_Z-2.23,2.77,y+1.12,LED_Z+2.23,1.,X)
        parts.append(p.cut(q))
    return compound(parts)


def bellows():
    p=drill(1.67,1.97,0,BUTTON_Z,5.7).cut(drill(1.58,2.,0,BUTTON_Z,3.06))
    q=drill(1.97,2.26,0,BUTTON_Z,4.1)
    q=q.fuse(drill(2.26,2.51,0,BUTTON_Z,1.28))
    return p.fuse(q).removeSplitter()


class Pack:
    def __init__(self,reg,group,mode="pack"):
        self.reg=reg
        self.group=group
        self.mode=mode

    def put(self,key,shape,title,material,mount,targets=(),joint="fitted",motion=None,
            evidence=CANDIDATE,scope="engineering reconstruction",cover=False,detail=None,
            subsystem="power",refs=("REF-04",),load=False):
        if key in self.reg.objs:raise ValueError(key)
        if material not in MATERIALS:raise ValueError(("Missing material",material))
        action=motion or self.mode
        q=shape.copy()
        q.translate(ORIGIN)
        obj=self.reg.add_part(self.group,key,q,zh_name=title,subsystem=subsystem,material=material,mount=mount,
             spec_anchor="power_bms",explode=(-78,0,0) if self.mode=="pack" else (0,0,0),
             ref_ids=list(refs),joint_type=joint,mating_targets=list(targets),load_bearing=load,is_outer_shell=cover)
        self.reg.items[-1].update(motion=action,evidence=evidence,confidence=scope,detail=detail or {})
        obj.addProperty("App::PropertyString","KinematicGroup","Motion").KinematicGroup=action
        obj.addProperty("App::PropertyString","EvidenceSource","Engineering").EvidenceSource=evidence
        obj.addProperty("App::PropertyString","EvidenceScope","Engineering").EvidenceScope=scope
        return obj


def side_label(s):
    return "Left" if s>0 else "Right"


def external(b):
    add=b.put
    confirmed=dict(evidence=CAMERA_REF+" / "+FACE_REF,scope="observed exterior, fitted dimensions")
    add("Battery_Pack_Housing",base_plate(),"电池圆肩端盖","PC_ABS_WHITE","纹面侧抽脱模，外露白面喷珠光细砂，槽内点胶合盖",
        ["Battery_Pack_Nose","Battery_Pack_ORing_Seal"],"bonded_lap",cover=True,
        detail=dict(width=COVER,depth=JOIN-SPLIT*.5,datum=compare(),shape="degree five Bezier blends, zero meridian curvature at face"),**confirmed)
    add("Battery_Pack_Nose",nose(),"电池内盒与防反插导轨","PC_ABS_WHITE","导向位抛光，滑块成形侧筋，定位唇压入后盖",
        ["Battery_Pack_Housing","Battery_Bay_Housing"],"keyed_rail",cover=True,**confirmed)
    add("Battery_Pack_ORing_Seal",seal_strip(),"搭口胶缝","BOND_FILM","密封胶沿周边连续施胶，保留装配间隙",
        ["Battery_Pack_Housing","Battery_Pack_Nose"],"bonded_lap",cover=True)
    add("Battery_Power_Button",press(),"内凹电源键","PC_ABS_WHITE","内侧按压杆搭接硅胶膜",
        ["Battery_Key_Diaphragm"],"plunger",motion="button",cover=True,**confirmed)
    add("Battery_Key_Diaphragm",bellows(),"按键回弹膜","SILICONE_SEAL","外环压合，中央触发轻触开关",
        ["Battery_Pack_Housing","Battery_Power_Button"],"overmould",cover=True)
    add("Battery_SOC_LED_Bars",compound([optic(y) for y in LED_Y]),"四格电量导光窗","LED_EYE_EMISSIVE",
        "内肩压靠壳体，边缘遮光",["Battery_Pack_Housing","Battery_Indicator_Mask"],"insert_mould",cover=True,**confirmed)
    add("Battery_Indicator_Mask",led_skirt(),"灯窗隔光垫","GROMMET","四腔分别遮光，接触灯板",
        ["Battery_SOC_LED_Bars"],"compression",cover=True)
    for s in (1,-1):
        name=side_label(s)
        m="tab_"+name
        key="Battery_QuickRelease_Latch"+("" if s==1 else "_Right")
        def mirror(shape):
            return shape if s>0 else shape.mirror(O,Y)
        short="左" if s==1 else "右"
        add(key,mirror(grip()),short+"侧回弹锁舌","PC_ABS_WHITE","限位钩导向，双簧压回，斜面入扣",
            ["Battery_Bay_Housing","Battery_Pack_Housing"],"spring_catch",m,load=True,
            detail=dict(press_mm=LATCH_TRAVEL,hook_height_mm=1.47,side=s),**confirmed)
        add("Battery_Grip_Texture_"+name,mirror(knurl()),short+"扣防滑点纹","PC_ABS_WHITE",
            "与按压面同模", [key],"moulded_relief",m,**confirmed)
        for i,z in enumerate([-9.7,9.7]):
            add("Battery_Return_Spring_"+name+"_"+str(i+1),mirror(spring(z)),short+"扣复位弹簧 "+str(i+1),
                 "SPRING_WIRE","两端由注塑柱定位，装配预压",[key,"Battery_Pack_Housing"],"spring_seat","return_"+name,
                 detail=dict(axis=[0,s,0],start_y=22.96*s,installed_mm=7.19,wire=.36,mean=2.95,turns=6.25,free_mm=7.72))
    add("Battery_Data_Plate",label_plate(),"I0982A 铭牌","FPC_POLYIMIDE","背胶贴入内盒沉台",
        ["Battery_Pack_Nose"],"pressure_sensitive",cover=True,**confirmed)
    add("Conn_Battery_9Pin_Receptacle",shroud(),"九位插座与隔筋","PC_ABS_CHARCOAL",
        "嵌件注塑，内侧周边粘接",["Battery_Pack_Nose","Battery_9Pin_Female_Contacts"],"recessed_mate",
        detail=dict(pitch_estimate_mm=CONTACT_PITCH,contacts=9),**confirmed)
    add("Battery_9Pin_Female_Contacts",compound([blade_slot(y) for y in CONTACT_Y]),"九组对夹簧片","BRASS",
        "黄铜镀镍金，插座内分槽限位",["Conn_Battery_9Pin_Receptacle","Battery_9Pin_Blade_Contacts"],
        "spring_blade",detail=dict(mated_deflection_mm=.035))


def receiver(group):
    add=group.put
    add("Battery_Bay_Housing",cleat(),"电池仓双轨锁扣座","PC_ABS_WHITE","两面导向，扣座与机架四点连接",
        ["Battery_QuickRelease_Latch","Battery_QuickRelease_Latch_Right"],"bolted_rail",load=True,subsystem="inner_frame")
    add("PDB_Blade_Housing",plug(),"配电板防呆插头","PC_ABS_CHARCOAL","插头沿仓壁上沿定位",
        ["Battery_Bay_Housing","PDB_Carrier_Board"],"keyed_mate",evidence=FACE_REF)
    add("Battery_9Pin_Blade_Contacts",compound([blade(y) for y in CONTACT_Y]),"九路镀金片","BRASS",
        "外侧四片先接触，中间五片后接触",["PDB_Blade_Housing","Battery_9Pin_Female_Contacts"],
        "insert_mould",evidence=FACE_REF,scope="observed pin lengths, pitch estimated")
