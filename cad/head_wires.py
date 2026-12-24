from head_yaw import *
from head_card import BOARD
from leg_loom import PALETTE,CORE,OUTSIDE,spine
import json

FRAME="Neck_Backing_Ring"
MOTOR="PCB_Yaw_Core"
RING="PCB_Encoder_Core"
WINDOW="Neck_Wire_Grommet"
ENDPLATE="Head_Yaw_Stay"
PADS="Head_Yaw_Standoff"

def mounts(b,card):
    feet=[]
    fast=[]
    glue=[]
    for u,v,r in card["holes"]:
        x,y=-6.5-v,u
        feet.append(rim(x,y,1.614,.811,31.85,36.42))
        fast.append(cam_bolt(x,y,30.85,1.6,5.,-Z,1.491,1.023,1.253))
        glue.append(rim(x,y,1.61,.836,36.42,36.51))
    b.put(PADS,feet,"驱动板螺纹柱","NI_STEEL","内牙 M1.6，镀镍，贴合背环定厚定位",[FRAME,MOTOR],F,"adhesive_bonded",load=True,
        dimension=dict(OuterDiameter=3.228,Length=4.57))
    b.put("Head_Yaw_PillarTape",glue,"螺柱贴膜","BOND_FILM","环形结构胶膜，避开内孔",[FRAME,PADS],F,"adhesive_bonded")
    b.put("Head_Yaw_PCB_Bolts",fast,"板底六角螺钉","BLACK_OXIDE","M1.6 × 5 板底向上紧固，牙形用配合径简化",[MOTOR,PADS],F,"fastener_bolted",load=True,
        count=4,engagement_mm=4.)
    risers=[]
    covers=[]
    for a in [60.,178.,298.]:
        x,y=polar(15.44,math.radians(a))
        risers.append(disk(x,y,.793,47.8,48.82))
        covers.extend([disk(x,y,.788,z,z+.09) for z in [47.71,48.82]])
    b.put(ENDPLATE,risers,"换相板绝缘垫","PA6_GF30","三点隔离支撑，避开取样器件和出线槽",[RING,STEM],F,"adhesive_bonded",load=True)
    b.put("Head_Yaw_Dots",covers,"检测环固定膜","BOND_FILM","冲切胶垫，两面贴合",[RING,ENDPLATE,STEM],F,"adhesive_bonded")
    b.put(CIRCUIT,ring_bond(),"检测环边缘定位胶","POTTING_GEL","边缘点胶，避开两路窗口和绕组端子",[RING,STEM],F,"adhesive_bonded")
def ring_bond():
    polygon=[polar(10.934,math.pi*i/32.) for i in range(64)]
    bore=profile(polygon,48.94,.49)
    return compound([polar_section(10.861,11.114,t,t+34.,48.941,49.424).common(bore) for t in [26.,108.,196.]])

def land(c,key):
    q=next(p for p in c["pads"] if p["ref"]+"."+p["pin"]==key)
    x,y,z=c["loc"]
    return (x-q["y"],y+q["x"],round(z+(c["thickness"]*.5+.059)*(-1 if q["layer"] else 1),6)),q["net"]

def loom(b,tag,title,pts,material,r,core,peers,nets,ports,turn,ends=True):
    if ends:
        xx,yy,zz=pts[-1]
        sweep_pts=pts[:-1]+[(xx,yy,zz+.831)]
        long_rail,radii=spine(sweep_pts,[turn]*(len(pts)-3)+[.563 if r>.2 else .427])
        edge=long_rail.Edges[-1]
        start=edge.valueAt(edge.FirstParameter)
        if not 0.<zz-start.z<.411:raise ValueError((tag,start.z,zz))
        rail=Part.Wire(long_rail.Edges[:-1]+[Part.makeLine(start,V(*pts[-1]))])
    else:
        rail,radii=spine(pts,turn)
    if min(radii,default=1.)<=r+.004:raise ValueError((tag,r,radii))
    q=V(*pts[0]);n=(V(*pts[1])-q).normalize()
    edge=lambda s:Part.Wire(Part.makeCircle(s,q,n))
    metal=rail.makePipeShell([edge(core)],True,False)
    poly=rail.makePipe(Part.makeFace([edge(r),edge(core)],"Part::FaceMakerBullseye"))
    scale=math.pi*rail.Length
    if abs(metal.Volume/(scale*core**2)-1.)>.002 or abs(poly.Volume/(scale*(r*r-core*core))-1.)>.002:raise ValueError(tag+" section")
    if ends:
        poly=poly.cut(disk(pts[0][0],pts[0][1],1.18,31.,pts[0][2]+.437))
        x,y,z=pts[-1]
        poly=poly.cut(disk(x,y,1.221,z-1.6,z+.1))
    else:
        x,y,z=pts[-1]
        poly=poly.cut(disk(x,y,1.,z-.48,z+.2))
    key="Head_Yaw_Wire_"+tag
    b.put(key,metal,title+"铜芯","CU_ED","剥尾浸锡，压焊上板",peers,F,"soldered",net=nets,guide=pts,wire_length_mm=rail.Length,conductor_radius_mm=core,
          conductor_model="equal-area Cu envelope, strand and solder wetting not resolved",
          minimum_bend_mm=min(radii,default=None),ends=ports)
    b.put("Head_Yaw_Sleeve_"+tag,poly,title+"绝缘层",material,"预制线束，选配薄壁绝缘层",[key,WINDOW] if ends else [key],F,"overmolded",
        insulation_radius_mm=r)
    b.checks[tag]=dict(length_mm=rail.Length,turns=radii,guide=pts,wire_d_mm=r*2.,core_d_mm=core*2.,net=nets,ends=ports)

def drive(b,driver,hall):
    for j,role in enumerate(["U","V","W","H1","H2","H3","HB","HG"]):
        phase=j<3
        key=("JP." if phase else "JH.")+str(j+1 if phase else j-2)
        tag="J"+str(j+1)+".1"
        (x,y,z),net=land(driver,key)
        (u,v,w),out=land(hall,tag)
        if net!=out:raise RuntimeError((j,key,tag))
        i=j-1 if phase else j-5
        sx=4.64+(.925 if phase else .618)*i
        sy=-4.482 if phase else -2.741+.175*i
        rr=math.hypot(u,v)
        a=math.atan2(v,u)
        midx,midy=polar(7.43,a)
        height=48.246 if phase else 48.24+.048*i
        pts=[(x,y,z),(x,y,z+1.04),(sx,sy,37.84),(sx,sy,45.79),(midx,midy,height),(u,v,height),(u,v,w)]
        r=.288 if phase else .166
        core=.183 if phase else .086
        color=PALETTE[role] if phase else PALETTE[["A","B","U","VM","GND"][j-3]]
        loom(b,role,("相线" if phase else "霍尔线")+role,pts,color,r,core,[MOTOR,RING],net,["Yaw."+key,"Encoder."+tag],1.422 if phase else .978)
def power(b,driver):
    for j,role in enumerate(["A","B","GND","VM"]):
        key="JG."+str(j+1)
        (x,y,z),net=land(driver,key)
        start=26.872
        pts=[(x,y,start),(x,y+.842*1.447/(13.245-1.561*j),start+.842),(x,y,z-.887),(x,y,z)]
        loom(b,"In_"+role,"驱动进线 "+role,pts,PALETTE[role],OUTSIDE[role],CORE[role],["Gimbal_In_"+role,MOTOR],net,["Gimbal_In_"+role,"Yaw."+key],2.61,False)
def build(b):
    anchor(b)
    b.scope="Head_Yaw_Control"
    b.trace="TI DRV8313, DRV5013 and THVD1450, candidate card coordinates from Yaw.json and Encoder.json."
    b.assumption="Engineering reconstruction. Slot, lead dress, termination, support spacing and wire gauges require physical verification."
    driver,hall=[json.loads((BOARD/(k+".json")).read_text("utf8")) for k in ("Yaw","Encoder")]
    mounts(b,driver)
    power(b,driver)
    drive(b,driver,hall)
