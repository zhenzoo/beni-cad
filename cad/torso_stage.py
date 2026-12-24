from torso_liner import *
from params import MATERIALS
from pack_shell import ORIGIN,cleat

SKIN_GROUP="Mod_01_Main_Housing_Shells"
PACK_GROUP="Mod_02_Battery_Pack"
FRAME_GROUP="Mod_03_Chassis_Frame_And_Bay"
PDB_GROUP="Mod_04_Torso_Power_Electronics"
DRIVE_GROUP="Mod_06_Central_Hip_Motor_Module"
CHEST="Chest_Protection_Plate"


class Torso:
    def __init__(self,reg,groups,catalog):
        self.reg=reg
        self.groups=groups
        self.catalog=catalog

    def put(self,key,obj,title,mat,process,mates,*,motion="base",kind="inner_frame",expose=False,
            joint="fastener_bolted",load=False,group=FRAME_GROUP,detail=None,evidence=SERVICE,
            scope=PROJECTION,travel=(0.,0.,0.),refs=("REF-04","REF-28"),optional=False):
        if key in self.reg.objs or mat not in MATERIALS:raise ValueError((key,mat))
        shape=obj.copy()
        if shape.isNull() or shape.Volume<1.e-6 or not shape.isValid():raise ValueError(key)
        g=self.groups[group]
        v=self.reg.add_part(g,key,shape,title,kind,mat,process,
            "compute_elec" if group==PDB_GROUP else "inner_frame",explode=travel,is_outer_shell=expose,
            ref_ids=list(refs),joint_type=joint,mating_targets=mates,load_bearing=load)
        r=self.reg.items[-1]
        r.update(motion=motion,confidence=scope,evidence=evidence,detail=detail or {})
        if optional:r["optional"]=True
        v.addProperty("App::PropertyString","KinematicGroup","Motion").KinematicGroup=motion
        v.addProperty("App::PropertyString","EvidenceSource","Engineering").EvidenceSource=evidence
        v.addProperty("App::PropertyString","EvidenceScope","Engineering").EvidenceScope=scope
        v.addProperty("App::PropertyStringList","MountingTargets","Engineering").MountingTargets=mates
        if optional:v.Visibility=False
        return v


def by_side(shape,axis=1):
    pieces=sorted(shape.Solids,key=lambda s:s.CenterOfMass[axis],reverse=True)
    if len(pieces)!=2 or pieces[0].CenterOfMass[axis]*pieces[1].CenterOfMass[axis]>=0:raise ValueError("Mirror")
    return dict(Left=pieces[0],Right=pieces[1])


def generate():
    face,tray=fit_skin(panels())
    v,tag,ink=badge(front_roof(face))
    q,pads,posts,seal=underplate(tray)
    rail=cheek()
    cradle,inserts=bracket_posts()
    guide=cleat()
    guide.translate(ORIGIN+V(*shift()))
    def mirror(x):return compound([x,x.mirror(O,Y)])
    out=dict(optics=mount_face(v),tray=q,guard=chest_guard(),RibBlock=mirror(rail),flap=flap(),bridge=usb_cage(),
        toe=compound(pads),DockContact=compound(posts),sponge=compound(seal),BodyBadge=tag,Letter=ink,Plate_Profile=subframe(),
        Sleeve=mirror(barrel()),Petal=mirror(shoulder()),Bearing_Washer=mirror(washer()),Rail=cradle,
        gold_brass=compound(inserts),screw=compound([s.part() for s in frame_mounts()+board_mounts()]),guide=guide)
    return out


def screw_set(b,shapes):
    add=b.put
    seq=frame_mounts()+board_mounts()
    screws=shapes["screw"].Solids
    bush=shapes["gold_brass"].Solids
    if len(screws)!=len(seq) or len(bush)!=len(board_mounts()):raise ValueError("hardware")
    for i,(s,screw) in enumerate(zip(seq,screws)):
        order="base"
        if s.piece==REAR_SHELL:order="pan_screw"
        if s.piece==PDB:order="board_screw"
        if s.piece==BAY:order="dock_screw"
        offset=V(*s.direction)*22.
        key="Fastener_"+s.label
        text=f"M{s.diameter:g} × {s.length:g} mm，六瓣内梅花，名义啮合 {s.length-s.grip:.2f} mm"
        targets=[s.piece,s.receiver]
        if s.piece==PDB:
            n=s.label.rsplit("_",1)[1]
            name="PDB_Retainer_"+n
            add(name,ring_x_board(s),"板边压紧垫片 "+n,"BLACK_OXIDE","黑化后清洗，压在禁布环内",[key,PDB],
                motion="board_screw",travel=(-22.,0.,0.),joint="clamped",load=True)
            targets.append(name)
        if s.receiver!=BACKBONE:
            insert=bush[i-len(frame_mounts())]
            add(s.receiver,insert,"配电框铜螺套 "+s.label,"BRASS","环槽螺套沿定位孔热压，防脱筋限位",[RECEIVER,key],
                load=True,joint="heat_stake",detail=dict(thread="M2 × 0.4",bore="post installation Ø3.18"))
        fix=add(key,screw,"固定螺钉 "+s.label,"BLACK_OXIDE" if s.piece in (PDB,REAR_SHELL) else "STEEL_BEARING",
            text,targets,motion=order,travel=tuple(offset),load=True,detail=s.report(),expose=s.exposed)
        fix.addProperty("App::PropertyLength","Diameter","Fit").Diameter=s.diameter
        fix.addProperty("App::PropertyLength","Grip","Fit").Grip=s.grip
        fix.addProperty("App::PropertyLength","ShankLength","Fit").ShankLength=s.length


def ring_x_board(s):
    return s.segment(s.radius+.22,-.24,0.).cut(s.segment(1.14,-.29,.15))


def shell_parts(b,shapes):
    add=b.put
    def skin(k,src,label,mat,motion,process,mates,joint="fastener_bolted",travel=(0,0,38),**kw):
        return add(k,shapes[src],label,mat,process,mates,motion=motion,travel=travel,expose=True,
            joint=joint,kind="housing",group=SKIN_GROUP,**kw)
    skin(FRONT_SHELL,"optics","前躯与肩部连续面","PC_ABS_WHITE","body_upper","前后分模，侧向滑块，低拔模区域脱模后喷涂细砂纹",
            [REAR_SHELL,BACKBONE,"Neck_Backing_Ring"],load=True,detail=dict(nominal_wall_mm=WALL,split_mm=PANEL_GAP,
            profiles=profiles(0.),inner=profiles(WALL),shape="C2 Bezier shoulder patches",lens_axis=FRONT_LENS))
    skin(REAR_SHELL,"tray","后维护盖与一体底舱","PC_ABS_WHITE","belly","侧部滑块，八个底部孔、四个侧孔，沿髋座圆弧止口合拢",
            [FRONT_SHELL,BACKBONE,BAY],travel=(-23.,0.,-45.),load=True,detail=dict(screws=[s.label for s in frame_mounts() if s.piece==REAR_SHELL],
            reference=BOTTOM_REFERENCE,clearance_mm=PANEL_GAP))
    skin(CHEST,"guard","选配前胸护板","PC_ABS_WHITE","guard","弹性包边，脚垫和光窗避让",
            [FRONT_SHELL],"snap_on",(36,0,0),optional=True,evidence="Beni ZH V1.1 §3 accessories / luoboyi 01",
            scope="optional protection plate inferred from accessory photo, fit trial")
    skin("Mondo_Brand_Badge","BodyBadge","橙色胸标","PC_ABS_ORANGE","body_upper","浅槽定位，背胶冷压",
        [FRONT_SHELL],"adhesive_bonded",travel=(10.,0.,11.))
    skin("Mondo_White_Ink","Letter","胸标移印","BOARD_INK","body_upper","白色耐磨油墨，随胸标移印",
        ["Mondo_Brand_Badge"],"pad_print",travel=(10.,0.,11.))
    skin("USB_Port_Cover","flap","充电口软盖","PC_ABS_WHITE","flap","盖底压块压紧，背侧抬起",
        [FRONT_SHELL,"USB_Carrier"],"snap_on",travel=(-9,0,28))
    add("USB_Carrier",shapes["bridge"],"充电座定位框","PC_ABS_WHITE","外壳台阶限位，插孔朝后，顶部压铣让位，分腔减重",
        [FRONT_SHELL,"Conn_Main_USBC_16P"],motion="body_upper",joint="clamped")
    add(BACKBONE,shapes["Plate_Profile"],"承力主框架","ALU_6061","铣削减重窗与滑座承面，螺纹孔先攻后遮蔽阳极",
        [BRACKET,RECEIVER,"Hip_Bearing_Clamp_Left","Hip_Bearing_Clamp_Right"],load=True,
        detail={"deck_z_mm":LINK_BOTTOM,"bearing_pilot_mm":2*PILOT,"motor_bolt_xy":BASE_POINTS})
    add(RECEIVER,shapes["Rail"],"配电板三点骨架","PA6_GF30","外缘立筋连接两侧，三处板柱与四处仓柱热压螺套",
        [PDB,BACKBONE,BAY],load=True,detail=dict(pdb_mm=PDB_MOUNTS,photo=REAR_REFERENCE))
    add(BAY,shapes["guide"],"电池仓双轨锁扣座","PC_ABS_WHITE","侧扣导轨，两侧各两颗螺钉，工具孔沿导轨贯通",
        ["Battery_QuickRelease_Latch","Battery_QuickRelease_Latch_Right",RECEIVER],motion="bay",joint="bolted_rail",load=True)
    for side,sign in (("Left",1),("Right",-1)):
        cap="Hip_Bearing_Clamp_"+side
        race="Hip_Main_Bearing_"+side
        case="Hip_Dust_Cowl_"+side
        for key,src,title,mat,process,mates,joint,outer in [
            ("Guide_Liner_","RibBlock","仓侧衬壳与加强筋","PC_ABS_WHITE","顺导轨方向脱模，肩部扣合，肋端限位",[BAY,REAR_SHELL],"clamped",False),
            ("Hip_Bearing_Clamp_","Sleeve","旋转支承压圈","ALU_6061","内止口定位外圈，端面与机架压合",[race,BACKBONE,case],"press_fit",False),
            ("Hip_Dust_Cowl_","Petal","髋座圆护罩","PC_ABS_WHITE","薄壁圆壳包住轴承座，配轴端隔尘环",[cap,"Thigh_Hip_Dust_Seal_"+side],"snap_on",True),
            ("Hip_Race_Shim_","Bearing_Washer","外圈定位垫","STEEL_BEARING","研磨平行面，贴紧外圈端面",[case,race],"clamped",False)]:
            add(key+side,by_side(shapes[src])[side],title+(" · 左" if sign>0 else " · 右"),mat,process,mates,
                joint=joint,expose=outer,travel=(0.,sign*26.,0.),load=not outer,motion="bay" if src=="RibBlock" else "base")
        for pref,src,title,mat,proc in [("Dock_Charging_Contact_","DockContact","充电触点","ENIG","铜柱端面镀金，环形绝缘衬套压装"),
            ("Dock_Isolator_","sponge","触点密封环","SILICONE_SEAL","嵌件二次包覆，微凸止水")]:
            add(pref+side,by_side(shapes[src])[side],title+(" · 左" if sign>0 else " · 右"),mat,proc,
                [REAR_SHELL,"Dock_Isolator_"+side if src=="DockContact" else "Dock_Charging_Contact_"+side],
                motion="belly",expose=True,joint="insert_mould",travel=(-23,0,-45))
    for n,(s,xy) in enumerate(zip(shapes["toe"].Solids,PAD_POINTS)):
        if (s.CenterOfMass-V(*xy,s.CenterOfMass.z)).Length>.001:raise ValueError("Wrong foot")
        add("Base_Cushion_"+str(n+1),s,"脚垫 "+str(n+1),"GROMMET","压敏胶贴入凸台，纹理面朝地",
            [REAR_SHELL],motion="belly",expose=True,joint="adhesive_bonded",travel=(-23,0,-45),
            detail={"plane_mm":BED-1.02,"datum":xy})
    screw_set(b,shapes)
