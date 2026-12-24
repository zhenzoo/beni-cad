from torso_stage import *

GASKET_RULE="局部挡尘与边缘缓冲推演。整机防水等级未知，遵循 Mondo 避水要求"
WATER_SOURCE="Mondo Beni FAQ Water Resistance, Beni ZH V1.1 §3.2, KpopRC 354.71 and 528.528 s"
NECK_HOLE=13.61
PIVOT="Neck_Backing_Ring"
YAW="Neck_Yaw_Seat"
NECK_SLOTS=[(-4.15,0.,1.77,12.56),(-.54,0.,1.63,9.92)]
NECK_BUNDLES=[(4.64,-3.47,2.36),(4.64,3.47,2.36)]
USB_FACE=-49.14
USB_AXIS_Z=USB_Z
USB_AX=(0.,USB_AXIS_Z)
USB_INNER=(10.58,3.72)


def zring(outer,inner,a,b):
    return axial(outer,O,Z,a,b).cut(axial(inner,O,Z,a-.25,b+.25))


def neck_screws():
    return [Screw("Yaw_"+str(i+1),PIVOT,(x,y,38.28),(0,0,-1),8.,44.34-38.28,2.,1.736,1.316,YAW,False)
        for i,(x,y) in enumerate(NECK_HOLES)]


def collar():
    ring_base=zring(22.27,13.91,36.51,39.51)
    flange=zring(22.48,13.92,43.72,44.34)
    seat=zring(22.41,13.88,44.34,46.54)
    seat=round_edges(seat,.665,lambda e:e.BoundBox.ZMin>46.536 and e.BoundBox.XLength>43.)
    bosses=[]
    for i,item in enumerate(neck_screws()):
        ring_base=ring_base.cut(item.bore())
        seat=seat.cut(item.pilot())
        flange=flange.cut(item.segment(1.155,-6.20,-5.31))
        bosses.append(item.part())
    return ring_base,flange,seat,bosses


def grommet():
    gland=axial(NECK_HOLE,O,Z,39.34,45.58)
    bead=round_edges(axial(13.84,O,Z,39.54,41.62),.18)
    shank=axial(13.84,O,Z,43.72,45.96)
    body=fused([gland,bead,shank])
    for x,y,w,h in NECK_SLOTS:
        body=body.cut(cuboid(x-w*.5,y-h*.5,38.,x+w*.5,y+h*.5,47.,.63,Z))
    for x,y,r in NECK_BUNDLES:
        body=body.cut(axial(r,V(x,y,0.),Z,38.,47.))
    return valid(body,"neck feed")


def hip_skirt():
    film=ring(0,0,SIDEHOLE,COLLAR_RADIUS-.135,37.18,42.11)
    lip=ring(0,0,30.24,SIDEHOLE-.15,41.5,42.11)
    cut=cuboid(-.74,37.12,-31.,.74,42.22,-29.48,.12,Y)
    return valid(film.fuse(lip).removeSplitter().cut(cut),"drip edge")


def water_frame(width,height,r,depth,x0):
    return cuboid(x0,-width*.5,USB_AXIS_Z-height*.5,x0+depth,width*.5,USB_AXIS_Z+height*.5,r,X)


def port_seals():
    rim=water_frame(13.98,5.21,1.661,.382,USB_FACE-.382)
    rim=rim.cut(water_frame(10.72,3.801,1.249,.492,USB_FACE-.42))
    return valid(rim,"USB gasket")


def rail_clear():
    return box(-80.,-34.,-37.5,-41.,34.,35.625)


def lens_seat():
    head=drill(TIP-1.38,TIP-1.074,FRONT_LENS[1],FRONT_LENS[2],6.578)
    return head.cut(drill(TIP-1.46,TIP-.92,FRONT_LENS[1],FRONT_LENS[2],5.907))


def close_hip():
    s=hip_skirt()
    return compound([s,s.mirror(O,Y)])


def channel(thickness,deep,amount,trim,extra=()):
    envelope_band=envelope(thickness).cut(envelope(deep))
    cut_low=panel_tool(-amount).fuse(pan_tool(-amount))
    cut_high=panel_tool(amount).fuse(pan_tool(amount))
    s=envelope_band.common(cut_high).cut(cut_low).cut(cylinder(0,0,SIDEHOLE+trim,-46.,46.))
    block=box(-59.84,-46.,-29.4,78.,46.,25.51)
    s=s.common(block)
    for bump in extra:
        if s.BoundBox.intersect(bump.BoundBox):s=s.cut(bump)
    return s.removeSplitter()


def lips():
    strip=channel(.49,1.468,PANEL_GAP*.5,.44)
    ring=channel(WALL,WALL+.84,1.65,.56,
        [cylinder(x,z,3.12,-49.,49.) for x,z in FLANK_STUDS]+[box(-70.,-35.11,11.,-41.,35.11,29.),
          box(54.,-42.,-25.,76.,42.,-4.)])
    return strip,ring


def cable_spurs():
    x,y=DOCK_POINTS[1]
    origin=V(x,y,0.)
    leaf=cuboid(-17.76,15.17,-35.35,-13.21,18.82,-32.62,.56,Z)
    body=axial(1.28,origin,Z,-35.79,-34.72)
    rim=axial(1.68,origin,Z,-35.48,-35.35)
    lug=cuboid(-18.061,16.12,-34.94,-15.39,17.88,-34.72,.054,X)
    post=body.fuse(rim).fuse(lug).removeSplitter()
    return valid(post,"contact"),valid(leaf.cut(post),"dock insulator")


def plugged():
    return water_frame(15.5,6.4,1.67,57.86,-107.)


def throat():
    return water_frame(17.8,6.98,1.56,15.22,-64.49)


def press_pad():
    block=water_frame(14.42,5.68,1.72,3.72,USB_FACE-4.102)
    return round_edges(block,.24,lambda e:e.BoundBox.XMax<USB_FACE-4.10)


def lift_carrier(cage):
    old=cage.copy()
    old.translate(V(0.,0.,USB_AXIS_Z-38.39))
    shoulder=box(-46.326,-25.,41.12,-36.,25.,43.)
    insert=old.cut(shoulder).common(gusset().fuse(frame_slot()))
    for side in (-1,1):
        hole=cuboid(-50.,side*15.44-6.5,37.09,-37.,side*15.44+6.5,40.26,.985,X)
        insert=insert.cut(hole)
    old=insert.removeSplitter()
    return valid(old,"cage")


def frame_slot():
    angle=gusset()
    angle.translate(V(0.,0.,USB_AXIS_Z-38.39))
    return angle.common(box(-52.,-25.,35.,-46.196,25.,43.))


def ridge_relief(s):
    tool=cuboid(-54.,35.77,15.063,-42.61,46.,18.757,.61,Y)
    return valid(s.cut(compound([tool,tool.mirror(O,Y)])),"rib notches",2)


def prepare(shapes):
    shapes["bridge"]=lift_carrier(shapes["bridge"])
    shapes["flap"]=valid(shapes["flap"].cut(frame_slot()).cut(water_frame(14.42,5.68,1.72,4.61,USB_FACE-4.22)),"flap")
    shapes["optics"]=valid(shapes["optics"].cut(frame_slot()).cut(throat()),"USB relief")
    shapes["RibBlock"]=ridge_relief(shapes["RibBlock"])
    shapes["puck"]=press_pad()
    shapes["USB_Rim"]=port_seals()
    shapes["neck"],shapes["flange"],shapes["shoulder_seat"],nuts=collar()
    shapes["neck_bolts"]=compound(nuts)
    shapes["feed"]=grommet()
    shapes["wiper"]=close_hip()
    shapes["lens_ring"]=compound([lens_seat(),lens_seat().mirror(O,Y)])
    shapes["damp"],shapes["inner"]=lips()
    post,shoe=cable_spurs()
    shapes["plunger"]=compound([post,post.mirror(O,Y)])
    shapes["plinth"]=compound([shoe,shoe.mirror(O,Y)])


def dress(b,shapes,path=None,neck_only=False):
    def fit(key,src,title,mat,process,mates,motion="base",joint="clamped",travel=(0.,0.,0.),**opts):
        return b.put(key,shapes[src] if isinstance(src,str) else src,title,mat,process,mates,
             motion=motion,scope=GASKET_RULE,evidence=WATER_SOURCE,travel=travel,joint=joint,**opts)
    fit(PIVOT,"neck","颈部承力压环","ALU_6061","细喷砂阳极，三个 M2 沉孔朝下，凸台内面承压",
        [FRONT_SHELL,YAW],load=True)
    fit("Yaw_Seating_Shim","flange","颈环隔离垫","SILICONE_SEAL","厚度挡肩控制压缩量，定位孔套入螺钉",
        [YAW,FRONT_SHELL],travel=(0.,0.,18.),detail=dict(free=.764,compressed=.62))
    fit(YAW,"shoulder_seat","偏航轴下固定座","BLACK_ALU","精铣后黑色阳极，端面研磨，朝上安装",
        [FRONT_SHELL,PIVOT,"Yaw_Seating_Shim"],load=True,travel=(0.,0.,30.),expose=True)
    for bolt,item in zip(neck_screws(),shapes["neck_bolts"].Solids,strict=True):
        fit("Fastener_"+bolt.label,item,"颈部压紧螺钉 "+bolt.label,"STEEL_BEARING",
            "M2 × 8 mm，自底向上分次压紧，金属内螺纹使用预涂可拆防松胶",[PIVOT,YAW],
            joint="fastener_bolted",travel=(0.,0.,-42.),load=True,detail=bolt.report())
    fit("Neck_Wire_Grommet","feed","颈环过线胶套","GROMMET","内外双唇卡入，双排线槽与双束孔分离",
        [YAW,FRONT_SHELL],"base","snap_on",detail=dict(slots=NECK_SLOTS,bundles=NECK_BUNDLES))
    if neck_only:return
    fit("USB_Pressure_Pad","puck","翻盖压块","PC_ABS_WHITE","盖内超声焊接，避免封胶侵入口沿",
        ["USB_Port_Cover","USB_Soft_Gasket"],"flap","ultrasonic",(0.,0.,26.))
    fit("USB_Soft_Gasket","USB_Rim","充电口环垫","SILICONE_SEAL","在翻盖压块上包胶，闭合时抵住胶座四周",
        ["USB_Carrier","USB_Pressure_Pad"],"flap","overmould",(0.,0.,26.),detail=dict(free=.47,compressed=.382))
    fit("Panel_Seam_Trim","damp","机身接缝软边","GROMMET","分段共模，髋轴最低点留排出口",
        [FRONT_SHELL,REAR_SHELL],"belly","overmould",(-23.,0.,-45.))
    fit("Panel_Backing_Strip","inner","上下壳止口衬带","PA6_GF30","曲面条分段胶接，避让侧向加强筋和螺孔",
        [FRONT_SHELL,REAR_SHELL],"body_upper","adhesive_bonded",(0.,0.,38.))
    for side in ["Left","Right"]:
        def single(name):return by_side(shapes[name])[side]
        code="左" if side=="Left" else "右"
        fit("Hip_Entry_Wiper_"+side,single("wiper"),code+"髋口挡尘唇","GROMMET",
            "外圆贴合固定罩，底边开泄水槽，旋转区留隙",["Hip_Dust_Cowl_"+side,FRONT_SHELL],
            joint="overmould",detail=dict(drain_width_mm=1.48,drain_face="negative Z"))
        fit("Stereo_Seal_"+side,single("lens_ring"),code+"感知镜防尘垫","SILICONE_SEAL",
            "遮光环抵镜窗台阶，控制胶水边界",[FRONT_SHELL,"Stereo_Window_"+side],
            "body_upper","clamped",(9.,0.,0.),detail=dict(free=.39,compressed=.306))
        fit("Dock_Plunger_"+side,single("plunger"),code+"底座触针内端","ENIG",
            "铜触头背侧焊片，镀镍后镀金，底盖安装后压接",["Dock_Charging_Contact_"+side,"Dock_Block_"+side],
            joint="compression_contact")
        fit("Dock_Block_"+side,single("plinth"),code+"底座浮动缓冲座","SILICONE_SEAL",
            "嵌入触头，顶部局部胶固，针脚与主框绝缘",["Dock_Plunger_"+side,BACKBONE],joint="insert_mould")
