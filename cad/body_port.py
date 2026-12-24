from torso_barrier import *
from body_io import *
from functools import lru_cache
from leg_loom import CORE,OUTSIDE
from pack_shell import blade,plug
import json

TYPEC="Conn_Main_USBC_16P"
USB_CARD="Charging_Edge_Card"
USB_EVIDENCE="Rear photo 05. GCT USB4105 drawing rev C 29 Apr 2021 sheet 1. Package candidate only."
USB_DIS="GCT enclosure and pin assignments. Custom rigid-flex tail, hidden retention and solder geometry inferred."
EDGE_Z=USB_Z-1.73
EDGE_FIRST=USB_FACE+2.36
EDGE_END=PDB_BACK-1.165
BACK_LEAF=USB_FACE+7.35
SKIN=.055
TAIL=.068
TONE="PDB_Soldermask"
HEADER_END=-37.905
CABLE_EDGE=34.926
RETURN_X=-31.05
PORT_STYLE={
    "L-HIP":"左髋","L-KNEE":"左膝","GIM":"云台","R-HIP":"右髋","R-KNEE":"右膝"}
SOCKET_PADS=("A1","A4","B5","A5","B6","A6","A7","B7","A8","B8","B9","B12")
USB_CONTACTS={"A1":"GND","A4":"VBUS","A5":"CC1","A6":"DPC","A7":"DMC","A8":"SBU1","A9":"VBUS","A12":"GND",
    "B12":"GND","B9":"VBUS","B8":"SBU2","B7":"DMC","B6":"DPC","B5":"CC2","B4":"VBUS","B1":"GND"}


def fixed(b,key,shape,title,mat,mount,targets,moving="board",joint="soldered",evidence=BC_SOURCE,scope=BC_SCOPE,
          shift=(-46.,0.,0.),**details):
    return b.put(key,shape,title,mat,mount,targets,motion=moving,kind="electronics",
        group=PDB_GROUP,travel=shift,joint=joint,scope=scope,evidence=evidence,detail=details)


def edge_stakes():
    return [(USB_FACE+x,sign*4.32,span) for sign in (1,-1) for x,span in ((2.6,.8),(6.78,1.1))]


def edge_cut(x,y,span,pad):
    return cuboid(x-span*.5-pad,y-.105-pad,EDGE_Z-1.54,
        x+span*.5+pad,y+.105+pad,EDGE_Z+.19,.066,Z)


def port_card():
    carrier=cuboid(EDGE_FIRST,-6.43,EDGE_Z-.824,EDGE_END,6.43,EDGE_Z-.07,.38,Z)
    masks=compound([cuboid(EDGE_FIRST,-6.43,lo,EDGE_END,6.43,hi,.38,Z)
        for lo,hi in ((EDGE_Z-.839,EDGE_Z-.824),(EDGE_Z-.07,EDGE_Z-.05))])
    slots=compound([edge_cut(*p,.115) for p in edge_stakes()])
    return valid(carrier.cut(slots),"USB FR4"),valid(masks.cut(slots),"USB surface",2)


def edge_fit(new):
    s=new["bridge"]
    tool=box(EDGE_FIRST-.33,-6.534,EDGE_Z-1.652,EDGE_END+.43,6.534,EDGE_Z+.07)
    stop=box(USB_FACE-.025,-5.612,EDGE_Z-.19,USB_FACE+8.51,5.612,EDGE_Z+3.545)
    rails=[]
    for sign in (-1,1):
        center=15.44*sign
        rails.append(cuboid(USB_FACE,center-6.65,36.965,USB_FACE+1.223,center+6.65,40.378,1.055,X))
        rails.append(cuboid(USB_FACE-.093,19.23*sign-2.542,37.05,USB_FACE+.536,19.23*sign+2.542,39.44,.187))
    r=s.multiFuse(rails).cut(tool).cut(stop)
    new["bridge"]=valid(r.removeSplitter(),"card carrier")
    notch=box(-41.222,-6.59,EDGE_Z-1.651,-33.631,6.59,EDGE_Z+3.548)
    new["optics"]=valid(new["optics"].cut(notch),"roof relief")


def socket_detail():
    a=USB_FACE
    b=BACK_LEAF
    z=EDGE_Z
    outer=cuboid(a,-4.466,z,b,4.466,z+3.31,1.568,X)
    bore=cuboid(a-.47,-4.17,z+.375,b+.19,4.17,z+2.935,1.24,X)
    housing=outer.cut(bore)
    clip=[]
    for x,y,h in edge_stakes():
        clip.append(edge_cut(x,y,h,0.).common(box(a,-5.,z-1.418,b+.36,5.,z+.18)))
    for dx in (1.28,4.278):
        for q in (-1,1):
            y=q*1.674
            housing=housing.cut(cuboid(a+dx,y-.324,z+2.871,a+dx+.915,y+.324,z+3.46,.083,Z))
    tabs=[]
    for q in (-1,1):
        tab=box(a+2.11,q*4.32-.135,z-.042,b-.012,q*4.32+.135,z+1.183)
        pad=box(a+2.24,q*3.65-.499,z+.04,b-.012,q*3.65+.499,z+.531)
        tabs+=[tab,pad]
    plugs=valid(housing.multiFuse(tabs+clip).removeSplitter(),"steel shield")
    center=z+1.655
    shelf=cuboid(a+1.372,-3.345,center-.31,b-.26,3.345,center+.31,.18,Z)
    holder=cuboid(b-1.433,-3.284,z+.391,b-.043,3.284,z+2.919,.16,X)
    blades=[]
    middle=cuboid(a+1.365,-3.541,center-.053,b-.28,3.541,center+.053,.176,Z)
    insulator=holder.fuse(shelf).cut(middle)
    pins=[]
    for i,key in enumerate(USB_CONTACTS):
        n=int(key[1:])
        d=1 if key[0]=="A" else -1
        y=d*(6.50-n)*.5
        lengthened=n in [1,12]
        w=.263 if n in [1,4,9,12] else .209
        sz=center+d*.323
        metal=cuboid(a+(1.524 if lengthened else 1.864),y-w*.5,sz-.038,b-.181,y+w*.5,sz+.038,.037,Z)
        blades.append(metal)
        pins.append((key,USB_CONTACTS[key],round(y,4),round(sz,4)))
    windows=[box(b-.182,p["tip"]-.052,p["z"]-.04,b+.026,p["tip"]+.052,p["z"]+.04) for p in pin_table()]
    resin=insulator.cut(compound(blades)).cut(plugs).cut(compound(windows))
    return plugs,resin,middle,compound(blades),pins


def edge_parts(b):
    card,coat=port_card()
    outer,resin,middle,blades,pins=socket_detail()
    def add(k,s,txt,mat,method,mates,**props):
        fixed(b,k,s,txt,mat,method,mates,moving="edge",evidence=USB_EVIDENCE,scope=USB_DIS,shift=(-21.,0.,17.),**props)
    add(TYPEC,outer,"USB-C 金属外壳与四脚","STEEL_BEARING","冲压卷边，四个锚脚穿孔补焊",[USB_CARD,"USB_Carrier"],
        rated_drawing="USB4105-GF-A",width_mm=8.94,length_mm=7.35,height_mm=3.31,bore_mm=[8.34,2.56],stakes=edge_stakes())
    add("USB_Insert",resin,"双排接触舌片","LCP_SOCKET","黑色 LCP 包覆电极",[TYPEC],joint="insert_mould")
    add("USB_Plane",middle,"舌片加固夹层","STEEL_BEARING","中板折弯压接外壳，接地",[TYPEC,"USB_Insert"],joint="insert_mould")
    add("USB_Gold_Fingers",blades,"正反面镀金簧片","ENIG","镍底镀金，双排插入成形",["USB_Insert","USB_Tails"],
        joint="insert_mould",pin_to_solid=pins)
    add(USB_CARD,card,"充电座小板","PCB_GLASS","锚脚通孔定位，柔性带接配电板",["USB_Carrier",TYPEC],
        joint="clamped",edge_x=EDGE_FIRST,origin_z=EDGE_Z)
    add("USB_Mask",coat,"充电座阻焊","SOLDER_GREEN","双面阻焊，孔与焊盘避让",[USB_CARD],joint="coated")


def usb_order():
    return ("A1","A4","A5","A6","A7","A8","A9","A12","B12","B9","B8","B7","B6","B5","B4","B1")


def pin_table():
    t=sorted(USB_CONTACTS,key=lambda key:(abs(int(key[1:])-6.5)*(1 if key[0]=="B" else -1),key))
    drawing=[]
    for key in t:
        n=int(key[1:])
        d=1 if key.startswith("A") else -1
        y=d*(6.5-n)*.5
        drawing.append(dict(name=key,net=USB_CONTACTS[key],tip=y,lane=y+d*.108,
            z=EDGE_Z+1.655+d*.323,interposer="JC."+str(usb_order().index(key)+1)))
    return sorted(drawing,key=lambda r:r["lane"],reverse=True)


def edge_tails():
    terminals=[]
    traces=[]
    solder=[]
    for p in pin_table():
        y=p["lane"]
        s=p["tip"]
        z=p["z"]
        x0=BACK_LEAF-.181
        x=BACK_LEAF+.365
        z0=EDGE_Z+.029
        net=p["net"]
        tab=box(x0,s-.049,z-.036,x+.061,s+.049,z+.036)
        pin=box(x,y-.069,z0,x+.166,y+.069,z+.036)
        bend=box(x-.083,min(s,y)-.051,z-.036,x+.031,max(s,y)+.051,z+.036)
        toe=box(x,y-.073,z0,x+.614,y+.073,z0+.118)
        terminal=tab.multiFuse([pin,bend,toe]).removeSplitter()
        terminals.append(valid(terminal,"USB lead "+p["name"]))
        q=EDGE_END
        trace=box(x-.071,y-.082,EDGE_Z-.05,q,y+.082,EDGE_Z-.015)
        traces.append(trace)
        solder.append(box(x-.036,y-.082,EDGE_Z-.015,x+.676,y+.082,z0))
    return compound(terminals),compound(traces),compound(solder)


def edge_foil(b):
    terminals,traces,solder=edge_tails()
    def add(k,obj,label,mat,proc,targets):
        fixed(b,k,obj,label,mat,proc,targets,moving="edge",shift=(-21.,0.,17.),
            evidence=USB_EVIDENCE,scope=USB_DIS,joint="soldered",pad_order=pin_table())
    add("USB_Tails",terminals,"两排端子引出","TIN_PLATE","铜带冲压，镍底镀锡",["USB_Gold_Fingers","USB_Solder"])
    add("USB_Solder",solder,"充电座焊点","SAC305","印锡回流，外壳脚独立上锡",["USB_Tails","USB_Pattern"])
    add("USB_Pattern",traces,"充电座引线","CU_ED","两排分列到转接区，保持信号成对",["USB_Solder",USB_CARD])


def wire_exit(name,i):
    x,z,k=mount_joint(name)
    return HEADER_END,-x-k*1.88,motor_pad(name,i)[1]


def connector(name):
    u,v,k=mount_joint(name)
    origin=V(PDB_BACK,-u,v)
    def here(depth,dy,dz):
        return origin+V(-depth,-k*dy,dz)
    def piece(xa,ya,za,xb,yb,zb,r=0.,axis=None):
        a=here(xa,ya,za)
        b=here(xb,yb,zb)
        return cuboid(min(a.x,b.x),min(a.y,b.y),min(a.z,b.z),max(a.x,b.x),max(a.y,b.y),max(a.z,b.z),r,axis)
    body=piece(.158,-1.926,-3.06,2.958,1.931,3.06,.162,X)
    void=piece(.637,-1.395,-2.537,3.31,1.591,2.537,.098,X)
    latch=piece(2.199,-2.15,-.862,3.31,-1.32,.862)
    body=body.cut(void).cut(latch)
    plastic=piece(1.148,-1.337,-2.445,4.71,1.499,2.445,.103,X)
    cap=piece(3.142,-1.668,-2.733,4.942,1.879,2.733,.198,Y)
    tab=piece(2.438,-1.824,-.742,4.037,-1.102,.742,.077,Y)
    plastic=plastic.fuse(cap).fuse(tab)
    blades=[]
    crowns=[]
    for i,key in enumerate(ORDER):
        z=PITCH*(i-1.5)
        spring=piece(.072,-1.885,z-.181,.44,.184,z+.181)
        end=piece(.385,-.085,z-.181,2.038,.184,z+.181)
        blade=spring.fuse(end).removeSplitter()
        folded=piece(.993,-.273,z-.351,4.241,.351,z+.351)
        tube=piece(3.532,-.26,z-.359,4.352,1.88,z+.359)
        contact=folded.fuse(tube).cut(blade)
        blades.append(blade)
        crowns.append(contact)
        plastic=plastic.cut(contact).cut(blade)
        bore=axial(OUTSIDE[key]+.057,V(*wire_exit(name,i)),Y,-.66,.66)
        plastic=plastic.cut(bore)
    for sign in [-1,1]:
        z=sign*2.687
        clip=piece(.07,.404,z-.302,.304,1.304,z+.302)
        blades.append(clip)
    pins=compound(blades)
    body=body.cut(pins)
    return tuple([body.removeSplitter(),pins,plastic.removeSplitter(),compound(crowns)])


def battery_bridge():
    tabs=[]
    tongues=[]
    for i,(a,z,net) in enumerate(charge_tabs()):
        y=-a
        x0=REAR+54.08
        tab=cuboid(x0,y-.12,z-1.401,PDB_BACK-.172,y+.12,z+1.401,.135,Y)
        foot=cuboid(PDB_BACK-.327,y-.475,z-1.408,PDB_BACK-.095,y+.475,z+1.408,.099,X)
        tabs.append(tab.fuse(foot).removeSplitter())
        profile=box(x0-.39,y-.165,z-1.522,PDB_BACK-.32,y+.165,z+1.522)
        relief=box(x0-.39,y-.165,z-2.457,x0+.124,y+.165,z+2.457)
        tongues.append(profile.fuse(relief).removeSplitter())
    cage=cuboid(REAR+53.87,-10.96,BCCONTACT-2.741,PDB_BACK-.545,10.96,BCCONTACT+2.686,.376,X)
    strips=[]
    for y in [-10.,10.]:
        strips.append(cuboid(REAR+53.87,y-.586,BCCONTACT-2.189,PDB_BACK,y+.586,BCCONTACT+2.015,.273,X))
    cage=cage.cut(compound(tongues)).multiFuse(strips).removeSplitter()
    return valid(cage,"blade support"),compound(tabs)


def port_relief(rail):
    slots=[]
    for name in SIDES:
        z=PDB_PORTS[name][1]
        k=1 if PDB_PORTS[name][0]>0 else -1
        for x in ((HEADER_END,RETURN_X) if name!="GIM" else (HEADER_END,)):
            slot=cuboid(x-.872,31.*k if k>0 else -33.782,z-2.773,
                x+.872,33.782 if k>0 else -31.,z+2.773,.743,Y)
            slots.append(slot)
    return valid(rail.cut(compound(slots)),"wire passages")


def add_headers(b):
    edge_parts(b)
    edge_foil(b)
    nest,blades=battery_bridge()
    fixed(b,"PDB_Blade_Carrier",nest,"插刀隔离座","LCP_SOCKET","板定位肩贴合，前端与防反插壳扣合",
          [PDB,"PDB_Blade_Housing"],joint="snap_on")
    fixed(b,"PDB_Blade_Tabs",blades,"电池插刀九路板脚","BRASS","端部压接，弯脚回流，外侧四脚并接母线",
          ["Battery_9Pin_Blade_Contacts",PDB],pin_to_solid=BLADE_NAMES)
    for pos in SIDES:
        key="PDB_Port_"+side_name(pos)
        title=PORT_STYLE[pos]
        body,pins,mate_body,crimps=connector(pos)
        fixed(b,key,body,title+"板端胶座","LCP_SOCKET","定位凸缘卡合，端子插入注塑",[PDB,key+"_Leads"],
            joint="insert_mould",topology=pos,measured_at=PORT_PIXELS[pos],pitch_guess=PITCH)
        fixed(b,key+"_Leads",pins,title+"弯脚和接地锚","TIN_PLATE","焊端预镀锡，焊盘回流",[PDB,key],nets=mate(pos)+["GND"]*2)
        fixed(b,key+"_Latch",mate_body,title+"线端锁扣","LCP_SOCKET","插合至防呆卡舌回弹",[key,key+"_Crimp"],
            moving="tail_"+side_name(pos),joint="snap_on")
        fixed(b,key+"_Crimp",crimps,title+"压线簧片","ENIG","冷压线芯，端头入锁扣",[key+"_Latch",key+"_Leads"],
            moving="tail_"+side_name(pos),joint="crimp",nets=mate(pos),pin_exit=[wire_exit(pos,i) for i in range(4)])
