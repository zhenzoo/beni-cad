from body_port import *
from leg_feed import distribution
from leg_loom import cables,spine,PALETTE
from kinematics import STAND_HIP
from functools import lru_cache


def road(name,role):
    i=ORDER.index(role)
    side=-1 if name.startswith("R") else 1
    motor="Hip" if "HIP" in name else "Knee"
    wear=distribution(motor)[role]
    x,y,z=wire_exit(name,i)
    x1,sy,sz=wear[1]
    lift={"L-HIP":6.752,"R-HIP":-6.117,"L-KNEE":-6.24,"R-KNEE":-12.703}
    top=lift[name]+i*1.268
    track=RETURN_X+.695
    y0=12.596
    if motor=="Knee":
        pre=[(-30.477,7.91,sz),(-30.804,sy,sz)]
    else:
        pre=[(-29.31,5.806,sz),(-29.285,sy,sz)]
    if side<0:
        cap=-7.116 if motor=="Hip" else -13.62
        top=cap+(1.609 if motor=="Hip" else 1.45)*i
        if motor=="Hip":pre=[(-28.68,4.48+.204*i,sz),(-28.752,sy,sz)]
        else:pre=[(-30.628,sy,sz)]
        y0=15.01 if motor=="Hip" else 16.35
    pts=[(x,abs(y),z),(x,CABLE_EDGE,z),(RETURN_X,CABLE_EDGE,z),(RETURN_X,29.71,z),
        (track,21.55,top),(-29.494 if side<0 else -29.90,y0,top),*pre,*wear[2:]]
    return [(x,side*y,z) for x,y,z in pts]


def channel(plate):
    tool=cuboid(-34.62,33.268,2.981,-30.196,35.694,8.951,.571,X)
    return valid(plate.cut(tool),"harness relief")


def harness():
    return {(k,q):road(k,q) for k in SIDES if k!="GIM" for q in ORDER}


def install_roads(b):
    for (name,role),pts in harness().items():
        side="Left" if name[0]=="L" else "Right"
        kind="Hip" if "HIP" in name else "Knee"
        txt=PORT_STYLE[name]+"输入 "+role
        wire=kind+"_Drop_"+role+"_"
        terminal="PDB_Port_"+side_name(name)+"_Crimp"
        core,coat,length,r=cables(pts,role,2.53)
        data=dict(net=role,start=pts[0],end=pts[-1],guide=pts,minimum_bend_mm=r,core_mm=CORE[role]*2,
            insulation_od_mm=OUTSIDE[role]*2,length_mm=length,pcb_net=mate(name)[ORDER.index(role)],
            terminal=terminal,port=side_name(name),mate=kind+"_Drop_Solder_"+side)
        fixed(b,wire+side,core,txt+" 铜芯","CU_ED","板端压接，轨道双孔回穿，背束端搪锡",
            [terminal,kind+"_Drop_Solder_"+side],moving="loom_"+side_name(name),joint="wire_crimped",**data)
        fixed(b,wire+"Cover_"+side,coat,txt+" 绝缘层",PALETTE[role],"穿槽压紧，中段留弯",
            [wire+side],moving="loom_"+side_name(name),joint="wire_crimped",**data)
