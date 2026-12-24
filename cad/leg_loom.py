import math
import json
from pathlib import Path
from functools import lru_cache
from shop import (App,Part,Assembly,V,O,Y,Z,X,box,compound,section,cylinder,ring,polar,orient_xz,
                  span,fused,round_edges,smooth_sides)
from industrial import bezier,line,arc,round_box
from kinematics import L2,L1,STAND_HIP,STAND_KNEE,turn
from params import HIP_Y
from leg_power import STATIONS,SOURCE,LIMIT,board,perimeter,panel,circle,block
from wheel_hub import WIRE,SLOTS,WINDING_A,WINDING_B,TERMINAL_Y,TURNS,LAYERS,round_wire,repeat
from shin import DATUM
from cable_routes import phase_runs,power_drop

PHASE_ROUTE=Path(__file__).resolve().parent/"mfg_parts"/"phase_star.json"
SHIFT=V(0,0,DATUM)
CORE={"VM":.326,"GND":.326,"A":.161,"B":.161,"U":.303,"V":.303,"W":.303}
OUTSIDE={"VM":.502,"GND":.502,"A":.316,"B":.316,"U":.419,"V":.419,"W":.419}
PALETTE={"VM":"JACKET_RED","GND":"JACKET_INK","A":"JACKET_TEAL","B":"JACKET_PEARL","U":"JACKET_GRAY","V":"JACKET_INK","W":"JACKET_PEARL"}


def taps():
    return ["Shin_Metal_Link","Shin_Wire_Lid","Shin_Hub_Lip","Wheel_Hub_Cowl","Wheel_Hub_Back_Cap","Wheel_Hub_Motor_Core"]


def rewrite(a,k,p,title,mat,motion,fix,mates,detail=None,joint="soldered_smd"):
    a.add(k,p,title,mat,motion,fix,mates,joint=joint,kind="electronics",load=False,
          source=SOURCE,confidence=LIMIT,detail=detail or {},spec="compute_elec",out=(0,-15,0))


def revise_wheel(s):
    from shin import shank
    from wheel_hub import add_covers
    shank(s)
    add_covers(s)
    winding,length=round_wire()
    model=repeat(winding,SLOTS)
    model.translate(SHIFT)
    s.add("Wheel_Hub_Motor_Core",model,"轮毂三层连续绕组","WINDING","shin","三层轴向换行，首尾锡接环形转接板",
          ["Wheel_Hub_Stator_Core","Wheel_Hub_Stator_Seat","Wheel_Star_Joints"],joint="wound_insert",source=SOURCE,confidence=LIMIT,
          detail=dict(coils=SLOTS,turns=TURNS*LAYERS,layers=LAYERS,turns_per_layer=TURNS,conductor_d_mm=.34,wire_d_mm=WIRE,
                      single_length_mm=length,axial_end=TERMINAL_Y,terminals_local=[[WINDING_A,TERMINAL_Y,-.73],[WINDING_B,TERMINAL_Y,.73]],pitch_mm=.479))


def star():
    b=json.loads(PHASE_ROUTE.read_text(encoding="utf8"))
    pin=[p for p in b["pads"] if p["ref"]=="J"]
    holes=[(v["x"],v["y"],.111) for v in b["vias"]]+[(v["x"],v["y"],.309) for v in pin]
    z0=-3.70
    y=z0
    layers=[]
    dielectric=[]
    fill=[]
    feet=[]
    mask=[]
    used=(0,2,4,5)
    for j,l in enumerate(used):
        for poly in b["copper"]:
            if poly['layer']!=l:continue
            layers.append(panel(perimeter(poly['boundary'],y),[perimeter(q,y) for q in poly["cutouts"]],-.07))
        if j:
            for q in pin:layers.append(cylinder(q["x"],q["y"],.316,y-.07,y))
        y-=.07
        if j+1==len(used):break
        cuts=[circle(0,0,b["hole"],y)]+[circle(x,z,r,y) for x,z,r in holes]
        dielectric.append(panel(circle(0,0,b["radius"],y),cuts,-.186))
        for x,z,r in holes:fill.append(cylinder(x,z,r,y-.186,y))
        y-=.186
    for i in range(12):
        theta=i*math.pi/6.
        unit=block(13.666,-.73,2.91,.682,z0,z0+.07)
        feet.append(orient_xz(unit,(0.,0.),theta))
        for j,(u,v) in enumerate(((WINDING_A,-.73),(WINDING_B,.73))):
            x,z=turn((u,v),theta)
            feet.append(cylinder(x,z,.27,z0+(.07 if j==0 else 0),TERMINAL_Y))
    for p in pin:
        feet.append(cylinder(p["x"],p["y"],.37,y-.065,y))
    backing=ring(0,0,20.8,17.59,-4.77,y)
    top=ring(0,0,20.98,17.99,z0,z0+.026)
    ridges=ring(0,0,21.1,14.02,y-.036,y)
    cut=compound(cylinder(p["x"],p["y"],.51,y-.1,y+.1) for p in pin)
    coat=ridges.cut(cut).cut(ring(0,0,20.83,17.56,y-.08,y+.1))
    b.update(dict(stack=[.07,.186,.07,.186,.07,.186,.07],active_layers=used,start_y=z0,end_y=y,phase_posts=pin))
    return {"Layers":("四层串联换向铜箔","CU_ED",compound(layers)),
            "Laminate":("相线环板绝缘芯","PCB_GLASS",compound(dielectric)),
            "Vias":("相线环板填铜孔","CU_ED",compound(fill)),
            "Joints":("三相输入与绕组首尾焊点","SAC305",compound(feet)),
            "Coat":("转接板绝缘环带","SOLDER_GREEN",compound([coat,top])),
            "Adhesive":("定子侧导热绝缘膜","TIM_PAD",backing)},b


def star_install(a,catalog):
    parts,b=star()
    names={"Layers":["Wheel_Star_Joints","Wheel_Star_Laminate"],"Laminate":["Wheel_Star_Adhesive"],
           "Vias":["Wheel_Star_Layers"],"Joints":["Wheel_Hub_Motor_Core","Wheel_Star_Layers","Wheel_Power_U"],
           "Coat":["Wheel_Star_Layers"],"Adhesive":["Wheel_Star_Laminate","Shin_Metal_Link"]}
    for k,(label,mat,p) in parts.items():
        f=p.copy()
        f.translate(SHIFT)
        rewrite(a,"Wheel_Star_"+k,f,label,mat,"shin","定子侧贴装，三相各串四线圈汇入星点",names[k],
                {"winding_factor":b["winding_factor"],"sequence":b["polarity"],"trace_width_mm":b["trace_width_mm"]},
                "adhesive_bonded" if k in ("Adhesive","Laminate") else "soldered_smd")
    name=a.full("Wheel_Star_Laminate")
    catalog.boards[name]=dict(**b,plane="XZ",board_id=name,y_sign=a.sign,role="passive winding termination",
        origin_local_mm=[0,0,DATUM],motion="shin",theme="satin_green",status=LIMIT)


def spine(pts,radius):
    data=[V(*q) for q in pts]
    p=data[0]
    edges=[]
    radii=[]
    for i,(a,b,c) in enumerate(zip(data,data[1:],data[2:])):
        u=(b-a).normalize()
        v=(c-b).normalize()
        delta=u.getAngle(v)
        if delta<1.e-5:continue
        r=radius[i] if isinstance(radius,list) else radius
        t=min(r*math.tan(.5*delta),(b-a).Length*.487,(c-b).Length*.487)
        re=t/math.tan(delta*.5)
        radii.append(re)
        l=b-u*t
        e=b+v*t
        mid=b+(v-u).normalize()*(re*(1./math.cos(.5*delta)-1.))
        edges.extend([Part.makeLine(p,l),Part.Arc(l,mid,e).toShape()])
        p=e
    edges.append(Part.makeLine(p,data[-1]))
    return Part.Wire(edges),radii


def cables(pts,key,radius):
    wire,radii=spine(pts,radius)
    q=V(*pts[0])
    direction=(V(*pts[1])-q).normalize()
    if radii and min(radii)<OUTSIDE[key]+.018:
        raise ValueError(("Tight bend",key,min(radii),pts))
    c=CORE[key]
    r=OUTSIDE[key]
    def wrap(rad,profile):
        prof=Part.Wire(Part.makeCircle(rad,q,direction))
        return wire.makePipeShell([prof],profile,False)
    core=wrap(c,True)
    def tube():
        disk=Part.makeFace([Part.Wire(Part.makeCircle(k,q,direction)) for k in (r,c)],"Part::FaceMakerBullseye")
        return wire.makePipe(disk)
    outer=tube()
    ideal=math.pi*(r*r-c*c)*wire.Length
    if not outer.isValid() or not outer.Solids or abs(outer.Volume/ideal-1.)>1e-3:
        outer=wrap(r,True).cut(core)
    if not core.isValid() or not outer.isValid() or not outer.Solids or abs(outer.Volume/ideal-1.)>.002:
        raise ValueError(("Lead",key,outer.Volume,ideal))
    return core,outer,wire.Length,min(radii) if radii else None


def connect(a,key,leads,motion,terminals,title,turn=2.7):
    models={}
    for role,pts in leads.items():
        core,jacket,length,r=cables(pts,role,turn)
        kind=key+role
        data=dict(net=role,start=pts[0],end=pts[-1],guide=pts,minimum_bend_mm=r,core_mm=CORE[role]*2,
                  insulation_od_mm=OUTSIDE[role]*2,length_mm=length)
        rewrite(a,kind,core,title+role+" 铜芯","CU_ED",motion,"两端定长剥线并浸锡",terminals,data,"wire_crimped")
        rewrite(a,kind+"_Cover",jacket,title+role+" 绝缘皮",PALETTE[role],motion,"端部套管，中段沿槽夹持",[kind],data,"wire_crimped")
        models[role]=(core,jacket)
    return models


def finish_point(points,role,normal_y,base_y,top=False):
    p0,p1=points[:2]
    center=V(*p0)
    radius=CORE[role]
    tangent=(V(*p1)-center).normalize()
    if top:tangent=-tangent
    size=radius*.97
    delta=normal_y*abs(center.y-base_y)
    if abs(tangent.z)>.11:
        w=Part.makeSphere(size+.078,center)
        c=cylinder(center.x,center.z,size+.012,min(base_y,center.y),max(base_y,center.y))
        shape=w.fuse(c).removeSplitter()
        plane=Part.makeCylinder(1.,1.9,center,tangent)
        return shape.cut(plane)
    return cylinder(center.x,center.z,size,min(base_y,center.y),max(base_y,center.y))


def insulation(s):
    shapes=[]
    for p,run in list(phase_runs().items())+list(power_drop().items()):
        shapes.append(finish_point(run,p,-1,STATIONS['Wheel'][1]-.744))
    rewrite(s,"Wheel_Power_Boot",compound(shapes),"轮端电源与信号焊锡","SAC305","shin","接线焊盘上锡，端子浸润",
        ["Wheel_ESC_Interfaces","Shin_Harness_VM","Wheel_Power_V"],dict(terminals=len(shapes)))
    clamp=round_box(-2.52,1.72,-36.,2.52,5.67,-32.,1.74)
    for k,p in power_drop().items():
        w=spine(p,2.08)[0]
        q=V(*p[0])
        tangent=(V(*p[1])-q).normalize()
        tool=w.makePipeShell([Part.Wire(Part.makeCircle(OUTSIDE[k]+.045,q,tangent))],True,False)
        clamp=clamp.cut(tool)
    rewrite(s,"Shin_Harness_Clamp",clamp,"小腿四路压线胶座","GROMMET","shin","穿线前分线定位，合盖限位",["Shin_Metal_Link","Shin_Wire_Lid"],
            {"lanes":4,"radial_mm":.045},"elastomer_seal")


def hip_plate(c):
    x,y,z=STATIONS["Hip"]
    body=round_box(x-3.,y+.36,z-10.,x+10.,y+1.49,z+4.,1.26)
    ramp=span((x+7.51,z-7.67),(33.72,-24.50),2.16,1.92,y+.36,y+1.49)
    foot=round_box(31.94,y+.36,-25.4,35.11,y+1.49,-22.70,.86)
    all_parts=body.fuse(ramp).fuse(foot).removeSplitter().cut(box(15.,y,-28.,37.,y+2.,-25.4))
    rewrite(c,"Hip_ESC_Saddle",all_parts,"髋电调导热托板","ALU_6061","base","定位胶垫承托，底端与滑座热铆定位",
            ["/Central_Hip_Motor_Bracket","Hip_ESC_Bond"],dict(thickness_mm=1.13),"adhesive_bonded")


def knee_vias(a):
    bits=[(x,11.84) for x in (1.98,.20,-1.94)]
    x,y,z=STATIONS["Knee"]
    return bits,compound(cylinder(xx,zz,.327,y-.701,y+.051) for xx,zz in bits)


def upper(a,c):
    hip_plate(c)
    bits,_=knee_vias(a)
    k=STATIONS["Knee"][1]
    ph={}
    for net,(x,z) in zip("UVW",bits):
        ph[net]=[(x,k,z),(x,15.068-HIP_Y,z)]
    connect(a,"Knee_Phase_",ph,"thigh",["Knee_ESC_Interfaces","Hip_Crown_Gland","Knee_Motor_Copper_Stator"],"膝关节三相线")
    lands=compound(cylinder(x,z,.314,k-.701,k) for x,z in bits)
    rewrite(a,"Knee_Phase_Posts",lands,"膝电调穿板焊柱","CU_ED","thigh","焊盘下沿法向贯通，外层压接锡面",
        ["Knee_ESC_L1","Knee_ESC_Substrate","Knee_Phase_U"],{"bore_mm":.654,"land_positions":bits})
    from cable_routes import hip_power
    pegs=compound(finish_point(p,n,-1,STATIONS["Hip"][1]-.744) for n,p in hip_power().items())
    rewrite(c,"Hip_Phase_Solder",pegs,"髋电调出线焊锡","SAC305","base","焊盘上锡，线端浸润",["Hip_ESC_Interfaces","Hip_Phase_U"])
    connect(c,"Hip_Phase_",hip_power(),"base",["Hip_ESC_Interfaces","Hip_Drive_Winding"],"髋关节三相线",1.62)


def valving(doc,reg,side,retained,catalog,a):
    bits,tube=knee_vias(a)
    if side=="Right":tube=tube.mirror(O,Y)
    for k in ("Substrate","Mask"):
        key="Knee_ESC_"+k+"_"+side
        obj=doc.getObject(key)
        if obj is None:raise ValueError(key)
        raw=obj.Shape.copy()
        body=raw.cut(tube)
        loss=raw.Volume-body.Volume
        if not body.isValid() or loss<=0:raise ValueError((key,loss))
        obj.Shape=body
        retained.remove(key)
        row=next(q for q in reg._old if q['id']==key)
        row.update(volume_mm3=round(body.Volume,4),mass_g=round(body.Volume*.001*row['density_g_cm3'],4),
                   solid_count=len(body.Solids),face_count=len(body.Faces))
        row['detail'].update(phase_holes_mm=bits,diameter_mm=.654)
        obj.Mass_g=row['mass_g']
        reg.items.append(row)
    for label in ("Knee","Hip"):
        id=label+"_ESC_Substrate_"+side
        b=catalog.boards[id]
        b["components"]=[dict(p,mounting="DNP" if p["ref"]=="R7" else "populated") for p in b["components"]]
        if label=="Knee":b["plated_feedthrough"]=bits


def loom(a,s,catalog):
    star_install(s,catalog)
    connect(s,"Wheel_Power_",phase_runs(),"shin",["Wheel_ESC_Interfaces","Wheel_Star_Joints"],"轮端相线",1.45)
    connect(s,"Shin_Harness_",power_drop(),"shin",["Wheel_ESC_Interfaces","Shin_Wire_Lid"],"小腿线束",2.08)
    insulation(s)
    c=Assembly(a.reg,a.reg.doc.getObject("Mod_06_Central_Hip_Motor_Module"),a.label,a.sign)
    upper(a,c)
