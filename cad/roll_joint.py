import math
from kinematics import STAND_KNEE,L1,turn
from leg_feed import axle_pass,STATES
from cable_routes import power_drop
from roll_path import LOW,HIGH,ENTRIES,CENTERS,TAPS,BASE,COPPER,COVER,RI,RO
from leg_loom import CORE
from functools import lru_cache
import numpy as np
from shop import V,Part,box,cylinder,compound,Y,O,Assembly
from leg_loom import rewrite,connect
from leg_feed import distribution
from roll_path import section_at,WIDTH,THICKNESS,HEAD,TAIL,TRACKS,LENGTH


def supply():
    out={}
    orig=axle_pass()
    for name,p in orig.items():
        h=CENTERS[name]
        v=ENTRIES[name]
        xx={"A":-49.63,"B":-47.55,"GND":-51.97,"VM":-45.36}[name]
        edge={"A":-51.46,"B":-49.52,"GND":-53.71,"VM":-47.27}[name]
        yaxis={"A":21.7,"B":23.55,"GND":24.86,"VM":26.54}[name]
        level={"A":4.73,"B":5.69,"GND":5.56,"VM":4.39}[name]
        q=p[:4]+[(xx+2.52,yaxis,level),(xx,yaxis,level),(xx,11.55,level)]
        if name=='VM':q=p[:4]+[(xx+3.1,yaxis,1.93),(xx,yaxis,1.93),(xx,21.63,1.93),(xx,19.43,4.59),(xx,11.55,4.59)]
        out[name]=q+[(edge,h,v),(-L1+RO+.506,h,v)]
    return out


def exit_points():
    out={}
    for name,p in power_drop().items():
        s=TAPS[name][0]
        x,z=turn((RI,0.),BASE+s/RI)
        ex,ey,ez=p[-1]
        ys=15.07 if name in ("GND","VM") else 16.67
        out[name]=[(x,12.345-24.,z),(x,ys-24.,z),(ex,ys-24.,ez),(ex,ey,ez)]
    return out


DRIVE_BASIS="https://pcdandf.com/pcdesign/index.php/current-issue/243-flexperts/18222-clock-spring-flex-designs"
GUIDE="https://blog.epectec.com/challenges-in-dynamic-flexible-circuit-board-design"
SCOPE="Candidate single-layer cable carrier, calculated routing. Not observed OEM construction or tested life."
HALF=COPPER/2
SKIN=THICKNESS/2


@lru_cache(maxsize=32)
def offset_points(offset,k):
    q,n,_,_=section_at(np.linspace(0,1,236),k)
    return q+n*offset


def ribbon_face(k,u,v):
    def edge(r,reverse):
        track=offset_points(r,k)
        if reverse:track=track[::-1]
        curve=Part.BSplineCurve()
        points=[V(x-L1,0.,z) for x,z in track]
        curve.interpolate(Points=points,Tolerance=1.e-8)
        return points[0],points[-1],curve.toShape()
    x,y,a=edge(u,False)
    u,v,b=edge(v,True)
    return Part.Face(Part.Wire([a,Part.makeLine(y,u),b,Part.makeLine(v,x)]))


def active_body(k):
    leaves={}
    for field,a,b,title in [("Spool_Inner",-SKIN,-HALF,"内侧聚酰亚胺基膜"),("Spool_Outer",HALF,SKIN,"外侧聚酰亚胺覆盖膜")]:
        plate=ribbon_face(k,a,b).extrude(V(0,WIDTH,0))
        plate.translate(V(0,LOW,0))
        leaves[field]=(plate,title,"PI_ROLL_FILM",dict(layer=[a,b],bands=[[LOW,HIGH]]))
    core=ribbon_face(k,-HALF,HALF)
    for tag,w in TRACKS:
        c=CENTERS[tag]-w*.5
        trace=core.extrude(V(0,w,0))
        trace.translate(V(0,c,0))
        leaves["Spool_"+tag]=(trace,"动态柔板压延铜 "+tag,"CU_ED",dict(layer=[-HALF,HALF],bands=[[c,c+w]],net=tag))
    return leaves


def arc(inside,outside,s0,s1,h0,h1):
    q=[V(r,y-24.,0) for r,y in ((inside,h0),(outside,h0),(outside,h1),(inside,h1))]
    part=Part.Face(Part.makePolygon(q+q[:1])).revolve(O,-Y,math.degrees((s1-s0)/RI))
    part.rotate(O,-Y,math.degrees(BASE+s0/RI))
    return part


def terminals():
    base=-L1+RO
    head=[]
    plug=[]
    seals=[]
    tip=[]
    aperture=box(base+HALF,LOW,-HEAD,base+SKIN,HIGH,0.)
    for n,width in TRACKS:
        y=CENTERS[n]
        s,w=TAPS[n]
        z=ENTRIES[n]
        head.append(box(base-HALF,y-width/2,-HEAD,base+HALF,y+width/2,0.))
        clad=arc(RI-HALF,RI+HALF,0.,s+w*.5,y-width/2,y+width/2)
        finger=arc(RI-HALF,RI+HALF,s-w*.5,s+w*.5,y-width/2,11.86)
        plug.append(clad.fuse(finger).removeSplitter())
        a=min(width*.449,CORE[n]*.942)
        seal=box(base+HALF,y-a,z-a,base+.506,y+a,z+a)
        aperture=aperture.cut(seal)
        seals.append(seal)
        x,t=turn((RI,0.),BASE+s/RI)
        tip.append(cylinder(x,t,CORE[n]*.932,11.86-24.,12.345-24.))
    fixed=box(base-SKIN-.157,6.82,-HEAD,base-SKIN,HIGH,0.)
    seat=box(base-SKIN-.157,6.74,-HEAD,base-SKIN+.59,6.82,0.)
    shoulder=box(base-SKIN-.09,6.82,-HEAD,base+.512,LOW,0.)
    fixed=fixed.fuse(shoulder).removeSplitter()
    foot=arc(RI-.96,RI-SKIN,0,TAIL,LOW,11.86)
    prop=arc(RI-1.22,RI-.97,0,TAIL,12.11,23.90)
    prop=prop.fuse(arc(RI-1.90,RI-.97,0,TAIL,12.45,23.90)).removeSplitter()
    root=arc(RI-1.90,RI-.98,0,TAIL,23.90,23.98)
    elbow=arc(RI-1.22,RI-.56,0,TAIL,HIGH,12.11)
    foot=foot.fuse(elbow).fuse(prop).removeSplitter()
    return dict(
        Terminal_A=(compound(head),"固定端接触铜排","CU_ED"),
        Terminal_A_Mask=(aperture,"固定端开窗覆膜","PI_ROLL_FILM"),
        Terminal_A_Film=(box(base-SKIN,LOW,-HEAD,base-HALF,HIGH,0.),"固定端内绝缘膜","PI_ROLL_FILM"),
        Terminal_A_Pad=(compound(seals),"固定端焊锡","SAC305"),
        Terminal_A_Support=(fixed,"内耳胶合补强座","PA6_NATURAL"),
        Terminal_A_Bond=(seat,"补强座胶层","TIM_PAD"),
        Terminal_B=(compound(plug),"转动端扇出铜排","CU_ED"),
        Terminal_B_Mask=(arc(RI+HALF,RI+SKIN,0,TAIL,LOW,11.86),"转动端外绝缘膜","PI_ROLL_FILM"),
        Terminal_B_Film=(arc(RI-SKIN,RI-HALF,0,TAIL,LOW,11.86),"转动端内绝缘膜","PI_ROLL_FILM"),
        Terminal_B_Pad=(compound(tip),"转动端焊锡","SAC305"),
        Terminal_B_Support=(foot,"摇臂随动绝缘座","PA6_NATURAL"),
        Terminal_B_Bond=(root,"摇臂随动座胶层","TIM_PAD"))


def winding(a,s,catalog):
    for key,(shape,title,mat,detail) in active_body(STAND_KNEE).items():
        net=detail.get("net")
        spec=dict(knee_rad=STAND_KNEE,neutral_length_mm=LENGTH,r_inner_mm=RI,r_outer_mm=RO,stack_mm=[COVER,COPPER,COVER],**detail)
        if not shape.isValid() or len(shape.Solids)!=1:raise ValueError(key)
        h0,h1=detail["bands"][0]
        if net and abs(shape.Volume-COPPER*(h1-h0)*LENGTH)>.001:
            raise ValueError((key,shape.Volume,COPPER*(h1-h0)*LENGTH))
        a.add("Knee_"+key,shape,title,mat,"thigh","单面压延铜，长向排铜，弯曲段无孔、无焊点",
            ["Knee_Terminal_A","Knee_Terminal_B"],joint="dynamic_flex",kind="electronics",case=False,load=False,
            spec="compute_elec",source=DRIVE_BASIS,confidence=SCOPE,detail=spec)
    anchors=terminals()
    for key,(shape,title,mat) in anchors.items():
        fixed=key.startswith("Terminal_A")
        obj,motion,lead=(a,"thigh","Knee_Pass_") if fixed else (s,"shin","Shin_Tail_")
        stem=key[:10]
        support="Thigh_Carrier" if fixed else "Knee_Rocker"
        if key==stem:mates=["Knee_"+stem+"_Film","Knee_"+stem+"_Pad"]+["Knee_Spool_"+n for n,_ in TRACKS]
        elif key.endswith("_Bond"):mates=[support,"Knee_"+stem+"_Support"]
        elif key.endswith("_Support"):mates=["Knee_"+stem+"_Film","Knee_"+stem+"_Bond"]
        elif key.endswith("_Pad"):mates=["Knee_"+stem]+[lead+n for n,_ in TRACKS]
        else:mates=["Knee_"+stem]
        if not shape.isValid():raise ValueError(key)
        data=dict(end="fixed" if fixed else "rotating",construction="insulated tail with stiffener")
        if mat in ("CU_ED","SAC305"):data["net_to_solid"]=[q[0] for q in TRACKS]
        obj.add("Knee_"+key,shape,title,mat,motion,"端部补强，焊接扇出，随安装面定位",
            mates,kind="electronics",load=False,joint="soldered" if mat=="SAC305" else "adhesive_bonded",
            spec="compute_elec",source=GUIDE,confidence=SCOPE,detail=data)
    sp=catalog.boards["Knee_ESC_Substrate_"+a.label]
    sp["winding_interconnect"]=dict(width=WIDTH,span=LENGTH,tracks=TRACKS,thickness=THICKNESS,
        fixed_end=ENTRIES,rotating_end=TAPS,stationary="thigh",moving="shin",sources=[DRIVE_BASIS,GUIDE],status=SCOPE)


def replace_transfer(a,s,retained,catalog):
    doc=a.reg.doc
    names=["Knee_Pass_"+n+t for n in STATES for t in ("","_Cover")]
    names.extend(["Hip_Drop_Solder","Knee_Drop_Solder"])
    for raw in names:
        name=a.full(raw)
        doc.removeObject(name)
        retained.remove(name)
    doc.recompute()
    c=Assembly(a.reg,doc.getObject("Mod_06_Central_Hip_Motor_Module"),a.label,a.sign)
    for role,cn in [("Knee","膝"),("Hip","髋")]:
        drops=distribution(role)
        prefix=role+"_Drop_"
        joints=[]
        for k,p in drops.items():
            u,py,v=p[-1]
            raw=cylinder(u,v,CORE[k]*.954,py,py+.556)
            if a.sign<0:raw=raw.mirror(O,Y)
            for tail in ("","_Cover"):
                raw=raw.cut(doc.getObject(a.full(prefix+k+tail)).Shape)
            if a.sign<0:raw=raw.mirror(O,Y)
            joints.append(raw)
        rewrite(c,prefix+"Solder",compound(joints),cn+"输入端焊锡","SAC305","base","焊料搭接剥线端部",
            [role+"_ESC_Interfaces",prefix+"VM"],dict(net_to_solid=list(drops)))
    connect(a,"Knee_Pass_",supply(),"thigh",["Knee_Transfer_Joints","Knee_Terminal_A_Pad"],"髋轴引出线束",2.15)
    connect(s,"Shin_Tail_",exit_points(),"shin",["Knee_Terminal_B_Pad","Shin_Harness_Clamp"],"膝部随动线束",2.15)
    winding(a,s,catalog)
