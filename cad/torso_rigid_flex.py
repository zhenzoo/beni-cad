from torso_vision import *
import numpy as np
from body_io import SENSE01,SENSE02

BAR_X=(37.50,47.59)
FLOOR=-33.456
BSPACE=.764
CASE="Luoboyi 04, KpopRC 410–422 s. Two black ribbons, SC035HGS pair and transverse board visible. Hidden faces, width, pitch and assignment inferred."


def landed(b,k,obj,title,mat,targets,**data):
    b.put(k,obj,title,mat,data.pop("process","局部贴装"),targets,kind="perception",group=GROUP,motion=data.pop("move","senses"),
        joint=data.pop("joint","soldered"),travel=(0.,0.,-19.),detail=data,evidence=CASE,scope=INFER)


def sheet(path,w,t,r,offset=0.):
    points=[V(*p) for p in path]
    start=points[0]
    n=(points[1]-start).normalize()
    across=Y
    if abs(across.dot(n))>.00001:raise ValueError(path)
    depth=n.cross(across)
    p=[start+across*(w*.5*u)+depth*(offset+t*.5*v) for u,v in ((1,1),(1,-1),(-1,-1),(-1,1),(1,1))]
    wire,rad=spine(path,r)
    s=wire.makePipeShell([Part.makePolygon(p)],True,False)
    if not s.isValid():raise ValueError(("ribbon",path))
    return s


def bridge(b):
    key="Stereo_Bridge"
    mount=[(40.42,-18.92),(40.42,18.92),(45.59,-2.562)]
    def drill(c):
        for x,y in mount:c=c.cut(axial(.911,V(x,y,0.),Z,-35.,-31.))
        return c
    pcb=drill(cuboid(*[BAR_X[0],-26.41,FLOOR+.018,BAR_X[1],26.41,FLOOR+BSPACE-.018],1.17,Z))
    landed(b,key,pcb,"双目同步横板","PCB_GLASS",[BACKBONE],joint="fastener_bolted",process="沿框架底部基准安装",holes=mount)
    outer=drill(compound(cuboid(BAR_X[0],-26.41,h,BAR_X[1],26.41,h+.018,1.17,Z)
        for h in (FLOOR,FLOOR+BSPACE-.018)))
    landed(b,key+"_Mask",outer,"双目横板阻焊","SOLDER_BLACK",[key],joint="laminated")
    washers=[];bolts=[]
    for x,y in mount:
        loc=V(x,y,0.)
        a=axial(1.525,loc,Z,FLOOR+BSPACE,-32.03).cut(axial(.962,loc,Z,-33.,-31.))
        washers.append(a)
        screw=axial(1.419,loc,Z,FLOOR-.606,FLOOR)
        screw=round_edges(screw,.153)
        star=turn_key(1.48,-.711,-.29)
        star.rotate(O,X,90.)
        star.translate(V(x,y,FLOOR))
        screw=screw.cut(star)
        bolts.extend([screw,axial(.795,loc,Z,FLOOR,-32.03)])
    landed(b,key+"_Seats",compound(washers),"横板绝缘垫","PA6_NATURAL",[key,BACKBONE],joint="fastener_bolted")
    landed(b,key+"_Screws",compound(bolts),"横板 M1.6 阶梯压紧","STEEL_BEARING",[key,BACKBONE],joint="fastener_bolted",process="拆后底板后旋出",threaded_hole="pending insert drawing")
    b.catalog.boards[key]=dict(board_id=key,plane="XY",origin_local_mm=[42.545,0.,FLOOR],motion="senses",mount=BACKBONE,theme="dark",sources=CASE,status=INFER)
    for hand,side in [(1,"Left"),(-1,"Right")]:
        cy=26.712*hand
        path=[(43.398,cy,-32.568),(47.106,cy,-32.568),(47.106,cy,-16.),(B0,cy,-16.)]
        sk="Stereo_Flex_"+side
        target="Stereo_Sensor_PCB_"+side
        landed(b,sk,sheet(path,2.87,.111,1.42),"镜组软排线 "+side,"PI_ROLL_FILM",[key,target],
            process="弯折、热压搭接",joint="laminated",trace_pitch_mm=.157,guide=path)
        edge=26.41*hand
        foot=box(43.39,min(cy-1.445,edge,cy-hand*1.41),-32.692,46.27,max(cy+1.445,edge,cy+hand*1.41),-32.6235)
        landed(b,"Stereo_Pad_"+side,foot,"转接补强 "+side,"ENIG",[key,sk])
        y=FRONT_LENS[1]*hand
        pads=[];mlcc=[];tips=[]
        for n in range(4):
            for i in range(5):
                u=(i-2)*1.399
                h=3.872
                yc,zc=(u,h) if not n else (h,u) if n==1 else (u,-h) if n==2 else (-h,u)
                yc+=y
                zc+=FRONT_LENS[2]
                if abs(yc-cy)<2. and abs(zc-FRONT_LENS[2])<.94:continue
                def cap(x0,x1,a,d):
                    r,s=(a,d) if n%2==0 else (d,a)
                    return box(x0,yc+r[0],zc+s[0],x1,yc+r[1],zc+s[1])
                mlcc.append(cap(B0-.36,B0-.025,(-.289,.289),(-.183,.183)))
                for a in [(-.47,-.289),(.289,.47)]:tips.append(cap(B0-.371,B0, a,(-.19,.19)))
        landed(b,target+"_Decoupling",compound(mlcc),"感知板无源件 "+side,"SMD_MLCC",[target])
        landed(b,target+"_Ends",compound(tips),"感知板端帽 "+side,"TIN_PLATE",[target])
    loc="Inertial_Mezzanine"
    board=cuboid(12.45,-15.76,-33.671,32.72,-3.43,-32.913,.996,Z)
    landed(b,loc,board,"惯导转接板","SOLDER_BLACK",[BACKBONE],joint="adhesive_bonded",process="薄胶层隔离定位")
    pad=cuboid(12.68,-15.55,-32.913,32.49,-3.65,-32.62,.816,Z)
    landed(b,loc+"_Pad",pad,"惯导减振层","BOND_FILM",[loc,BACKBONE],joint="adhesive_bonded")
    imu=cuboid(20.614,-12.,-34.691,23.614,-9.50,-33.707,.162,Z)
    landed(b,loc+"_IMU",imu,"惯性传感器外形候选","IC_PACKAGE",[loc],variant="2.5 x 3 LGA, exact part unknown")
    b.catalog.boards[loc]=dict(board_id=loc,plane="XY",origin_local_mm=[22.585,-9.595,-33.671],motion="senses",mount=BACKBONE,theme="dark",sources=CASE,status=INFER)
    bodies=[];ends=[]
    for x0,x1,y0,y1,z in [(39.,46.1,-24.12,24.12,FLOOR),(13.75,31.55,-14.55,-4.11,-33.671)]:
        for x in [x0,x0+1.862,x1-1.86,x1]:
            for y in np.arange(y0,y1,.917):
                if x0>30 and (x>43.2 and abs(y+2.562)<2.25 or x<42.4 and abs(abs(y)-18.92)<2.41 or x<42.61 and abs(y-8.539)<6.1):continue
                if x0<30 and x<16.91: continue
                if (int(x*3)+int(y*8))%5 in (2,3):continue
                bodies.append(box(x-.306,y-.231,z-.409,x+.306,y+.231,z-.049))
                for a,d in [(-.522,-.306),(.306,.522)]:ends.append(box(x+a,y-.245,z-.419,x+d,y+.245,z))
    landed(b,key+"_Passives",compound(bodies),"底部滤波与旁路件","SMD_MLCC",[key,loc])
    landed(b,key+"_Terminations",compound(ends),"底部端帽","TIN_PLATE",[key,loc])


def ribbons(b):
    for ref,key,part,n,dx,dy,z,face in [
        ("JF1","Vision","Stereo_Bridge",SENSE01,40.5,8.54,-34.613,FLOOR),
        ("JF2","Inertial","Inertial_Mezzanine",SENSE02,15.75,-10.38,-34.73,-33.671)]:
        y=10.8 if ref=="JF1" else -11.11
        x=-34.943
        w=(len(n)-1)*.5+.527
        h=.129
        a=(x,y,-16.73)
        base=-31.134
        path=[a,(x,y,z),(base,y,z)]
        tail=sheet(path,w,h,1.881)
        def sec(x0,y0,dz,th):
            p=[V(x0,y0+s*w*.5,z+dz+t*th*.5) for s,t in ((1,1),(1,-1),(-1,-1),(-1,1),(1,1))]
            return Part.makePolygon(p)
        mid=-25.852
        toe=box(mid,dy-w*.5,z-h*.5,dx,dy+w*.5,z+h*.5)
        end=Part.makeLoft([sec(base,y,0,h),sec(mid,dy,0,h)],True,True)
        complete=tail.multiFuse([toe,end]).removeSplitter()
        tag=key+"_Ribbon"
        landed(b,tag,complete,key+" 软排线","FPC_POLYIMIDE",["PDB_"+ref,key+"_ZIF"],process="热压补强，黑膜包覆",move="tail_"+key,joint="wire_crimped",
            net_order=n,pitch_mm=.5,length_mm=spine(path,1.881)[0].Length+math.hypot(mid-base,y-dy)+dx-mid)
        pins=[]
        for i in range(len(n)):
            py=dy+.5*(i-(len(n)-1)*.5)
            pins.append(box(dx-.314,py-.136,z+.0645,dx-.103,py+.136,face))
        landed(b,key+"_Fingers",compound(pins),key+" 排针","ENIG",[part,tag])
        body=cuboid(dx-2.18,dy-w*.5-.67,z-.26,dx+.275,dy+w*.5+.67,face,.16,Y)
        aperture=box(dx-2.409,dy-w*.5-.086,z-.083,dx+.019,dy+w*.5+.086,z+.083)
        recess=box(dx-.317,dy-w*.5,z+.064,dx-.093,dy+w*.5,face+.124)
        body=body.cut(aperture).cut(recess)
        landed(b,key+"_ZIF",body,key+" 翻盖排线座","LCP_SOCKET",[part,tag],pins=len(n))
        grip=cuboid(dx-2.06,dy-w*.5-.211,z-.385,dx-.97,dy+w*.5+.211,z-.26,.042,Y)
        landed(b,key+"_Clamp",grip,key+" 压条","BLACK_ALU",[key+"_ZIF"],joint="snap_on")


def cameras(b):
    bridge(b)
    ribbons(b)
