from torso_vision import *
from torso_rigid_flex import sheet
from body_port import PORT_STYLE
from engineering_paths import archive as archive_root
from body_io import *
BTABS={
    "HVM1":(-26.97,-9.28,"GND"),"HVM2":(-26.97,-15.07,"PACK"),
    "HVM3":(27.63,-17.77,"GND"),"HVM4":(27.63,-22.13,"PACK"),
    "DOCK0":(-22.91,-24.86,"DOCK-"),"DOCK1":(24.14,-28.37,"DOCK+")}
CHARGE=["GND","VBUS","CC1","DPC","DMC","SBU1","VBUS","GND","GND","VBUS","SBU2","DMC","DPC","CC2","VBUS","GND"]
from shop import Part,Y,Z,O,X
import math


def surface(b,name,item,text,material,peers,group="laminate",**details):
    fixed(b,name,item,text,material,"焊接、覆膜和局部固定",peers,moving=group,**details)


def braid(path,r,inner):
    rail,_=spine(path,2.30)
    start=V(*path[0])
    normal=V(*path[1])-start
    def edge(radius):return Part.Wire(Part.makeCircle(radius,start,normal))
    copper=rail.makePipeShell([edge(inner)],True,False)
    jacket=rail.makePipe(Part.makeFace([edge(r),edge(inner)],"Part::FaceMakerBullseye"))
    return copper,jacket,rail.Length


def wrap_board(items,cutters):
    out=[]
    for item in items:
        for name in cutters:
            path=archive_root()/"plate01"/(name+".brep")
            tool=Part.read(str(path))
            trim=[v for v in tool.Solids if v.BoundBox.intersect(item.BoundBox)]
            if trim:item=item.cut(compound(trim))
        out+=list(item.Solids)
    return compound(out)


def camera_dress(b):
    patches=[];locks=[];epoxy=[];dies=[]
    for y,z,w in [(10.80,-14.97,11.82),(-11.11,-14.96,7.82)]:
        for s in [-1,1]:
            y0=y+s*(w*.5+.03)
            a=cuboid(-35.99,y0-.67,z-1.69,-33.967,y0+.67,z+2.78,.601,X)
            bead=round_edges(a,.447,lambda e:e.BoundBox.XMax<-35.98)
            patches.append(bead)
        locks.append(cuboid(-35.967,y-w*.5+1.22,z-1.37,-35.87,y+w*.5-1.22,z+.68,.048,X))
    surface(b,"PDB_Restraints",wrap_board(patches,["Joints","Leads","JF1","JF2","JF1_Clamp","JF2_Clamp"]),"排线插口两侧固定胶","POTTING_GEL",["PDB_JF1","PDB_JF2"])
    surface(b,"PDB_ZIF_Tape",wrap_board(locks,["JF1_Clamp","JF2_Clamp"]),"插座防松贴","METAL_FILM",["PDB_JF1","PDB_JF2"])
    pad=cuboid(-34.247,-3.513,-8.11,-33.96,3.513,8.11,.418,X)
    pad.rotate(O,X,-29.)
    pad.translate(V(0.,-.33,-10.055))
    surface(b,"PDB_Fabric",pad.cut(compound(patches)),"交斜绝缘布","FPC_POLYIMIDE",[PDB])
    for k,origin,th in [("U2",(10.84,6.97),.98),("U3",(-10.78,5.45),1.986)]:
        y,z=origin
        for i in range(2):
            y0=y+(-1 if i==0 else 1)*2.981
            top=z+(i-.7)*.82
            q=cuboid(-34.734,y0-.55,top-1.169,-33.966,y0+.66,top+1.421,.49,X)
            epoxy.append(round_edges(q,.28,lambda e:e.BoundBox.XMax<-34.727))
    surface(b,"PDB_Epoxy",wrap_board(epoxy,["Joints","C51","C52","C54","Terminations"]),"器件侧面局部点胶","POTTING_GEL",["PDB_U2","PDB_U3"],method_scope="shape of adhesive inferred from specular areas in rear teardown")


def revised_rail():
    home=archive_root()/"body11"
    rail=Part.read(str(home/"Rail.brep"))
    z=PDB_PORTS["GIM"][1]
    slot=cuboid(-32.012,-33.798,z-2.816,-30.168,-30.906,z+2.816,.724,Y)
    side=channel(Part.read(str(home/"Plate_Profile.brep")))
    notch=cuboid(-34.62,-35.694,1.773,-30.196,-33.268,7.328,.581,X)
    return {RECEIVER:valid(rail.cut(slot),"additional passage"),BACKBONE:valid(side.cut(notch),"gimbal relief")}


def power(b):
    camera_dress(b)
    gel=[];posts=[]
    for i,(xyz,info) in enumerate(BTABS.items()):
        u,z,net=info
        s=1 if u<0 else -1
        y=-u
        lead="PDB_"+xyz+"_"
        if xyz.startswith("HVM"):
            center=30.062 if net=="GND" else 28.416
            if net=="GND":
                path=[(-34.294,y,z),(-37.22,y,z),(-37.22,s*center,z-1.785),
                      (-35.106,s*center,z-4.494),(-35.106,s*center,-30.774)]
            else:
                path=[(-34.294,y,z),(-35.106,y,z),(-35.106,s*center,z-1.618),(-35.106,s*center,-30.774)]
            t=.694
            radius=.411
            socket="Feed_Clamp_"+str(s).replace("-","R")
        else:
            path=[(-34.294,y,z),(-35.738,y,z),(-35.738,21.571*s,z-1.589),(-35.738,20.871*s,-33.998),
                (-32.24,20.871*s,-34.101),(-18.739,20.837*s,-34.221),(-18.739,17.*s,-34.827),(-18.061,17.*s,-34.827)]
            radius=.173
            t=.276
            socket="Dock_Plunger_"+("Left" if s>0 else "Right")
        core,cover,length=braid(path,t,radius)
        surface(b,lead+"Strand",core,"板边焊线 "+net,"CU_ED",[PDB,socket],"tinned",net=net,guide=path,length=length,endpoint="crimp station inferred; remote circuit unverified")
        surface(b,lead+"Sleeve",cover,"板边线皮 "+net,"JACKET_RED" if net in ("PACK","DOCK+") else "JACKET_INK",[lead+"Strand"],"tinned")
        posts.append(axial(t+.211,V(0.,y,z),X,-34.294,-34.055))
        gel.append(cuboid(-34.56,y-.91,z-1.209,-34.295,y+.91,z+1.209,.501,X).cut(axial(t,V(0.,y,z),X,-35.7,-33.2)))
    surface(b,"PDB_HV_Joints",compound(posts),"板端焊锡","SAC305",[PDB],"tinned")
    surface(b,"PDB_HV_Bond",compound(gel),"板端点胶","POTTING_GEL",["PDB_HV_Joints"])
    for s in [-1,1]:
        seat=cuboid(-35.982,min(30.972*s,27.616*s),-32.033,-34.002,max(30.972*s,27.616*s),-30.774,.266,Z)
        surface(b,"Feed_Clamp_"+str(s).replace("-","R"),seat,"线尾压扣","LCP_SOCKET",[PDB],"tinned",joint="snap_on")
    for j,role in enumerate(ORDER):
        x,y,z=wire_exit("GIM",j)
        r=34.916
        px=-31.091
        height=8.413+j*1.561
        ax=-30.104
        pts=[(x,y,z),(x,-r,z),(px,-r,z),(px,-28.737-.503*j,z),(ax,-21.954,height),
            (ax,-13.471,height),(-23.476-j*1.529,-13.471,height+.312),
            (-18.822-j*1.563,-12.36,height+5.214),(-18.822-j*1.563,-10.913,26.872)]
        core,cover,l=braid(pts,OUTSIDE[role],CORE[role])
        surface(b,"Gimbal_In_"+role,core,"云台进线 "+role,"CU_ED",["PDB_Port_GIM_Crimp"],"loom_GIM",net=role,guide=pts)
        surface(b,"Gimbal_In_Sheath_"+role,cover,"云台进线护套 "+role,PALETTE[role],["Gimbal_In_"+role],"loom_GIM")
    a=[(EDGE_END,0.,EDGE_Z-.05),(-31.742,0.,EDGE_Z-.05),(-31.742,0.,29.89)]
    film=sheet(a,9.23,.114,2.424)
    surface(b,"USB_Flex",film,"充电口刚柔板尾带","PI_ROLL_FILM",["PDB_JC","USB_Pattern"],"edge",port=CHARGE,guide=a)
    traces=[]
    for j,key in enumerate(CHARGE):
        y=(7.5-j)*.55
        traces.append(sheet([(x,y,z) for x,_,z in a],.196,.028,2.424,.071))
    surface(b,"USB_Flex_Copper",compound(traces),"充电口铜指","CU_ED",["PDB_JC","USB_Flex"],"edge",pin_order=CHARGE)
