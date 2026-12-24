from drive_fit import WORK,ROOT
from head_laminate import native
import head_route as route
import head_copper as board
from head_process import footprint
from body_io import SENSE01,SENSE02
from assembly_sources import dump,get,sha
from shapely.geometry import box,Polygon,Point
import shapely as sh
import math,json,sys,numpy as np
from collections import Counter,defaultdict

SOURCE=WORK/"distribution01"
DRAW=ROOT/"cad"/"mfg_parts"/"interfaces"
SCOPE="Engineering reconstruction. Contact order on internal flexes, package choices, buried stacks, routes and solder volumes are proposed. Not an OEM netlist."
BASE=get(WORK/"trunk02"/"assembly.json")
BC=BASE["pcbs"]["boards"]["PDB_Carrier_Board"]
PRIM={p["id"]:p for p in BASE["parts"]}
G="GND"
A="AVDD"
D="DVDD"
V="DOVDD"
PINOUT="https://www.scribd.com/document/1046372723/SmartSens-SC035HGS-V0-8-2022-5"
IMU="https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmi270-ds000.pdf"
LDO="https://www.ti.com/lit/ds/symlink/tlv755p.pdf"
FRONT="Mod_05_Front_Perception"
IO="Mod_04_Torso_Power_Electronics"
FAN="Head_Interconnects"
ORD=("A1","A4","A5","A6","A7","A8","A9","A12","B12","B9","B8","B7","B6","B5","B4","B1")
def pcb(k,core,zh,where,size,rounded,levels,ref,motion="senses",scope=FRONT,orient="Z",disk=False):
    u,v,t=size
    if disk:profile=Point(0.,0.).buffer(u*.5,quad_segs=42)
    else:profile=box(-u/2+rounded,-v/2+rounded,u/2-rounded,v/2-rounded).buffer(rounded,quad_segs=13)
    mask=.017
    metal=([.035]+[.018]*(levels-2)+[.035]) if k=="Charge" else ([.024]+[.014]*(levels-2)+[.024])
    count=levels-1
    pitches=[.066 if levels>=8 else .087]*(levels-1)
    pitches[count//2]=round(t-sum(metal)-2*mask-sum(pitches)+pitches[count//2],7)
    if min(pitches)<.048:raise ValueError((k,pitches))
    z=t*.5-mask
    foils=[]
    for i,val in enumerate(metal):
        foils.append(round(z-val*.5,7))
        z-=val+(pitches[i] if i<count else 0.)
    if abs(z+t*.5-mask)>1.e-5:raise ValueError(k)
    grounds=[1,levels-2]
    return dict(id=k,board_id=core,title=zh,loc=where,orient=orient,width=u,height=v,thickness=t,stitch_clear=.37,
            outline=[list(p) for p in profile.exterior.coords[:-1]],planes=grounds,channels=[i for i in range(levels) if i not in grounds],
            foil_z=foils,stack_daylight=pitches,layers=metal,pads=[],holes=[],parts=[],evidence=ref,
            motion=motion,group=scope,theme="dark",rationale=SCOPE,reference="EDA placement below in local millimetres. +Z: local u=Y, v=-X. +X: u=Y, v=Z.",
            process=dict(solder="SAC305",mask=mask,nickel=.004,gold=.00008,glass="FR4",scope="Nominal copper and drill geometry, no etch factors or fab tolerances."))
def land(c,ref,index,net,u,v,w,h,face=0,shape="land",**kw):
    if any(x["ref"]==ref and x["pin"]==index for x in c["pads"]):raise ValueError((ref,index))
    p=dict(ref=ref,pin=index,net=net,x=round(u,6),y=round(v,6),w=w,h=h,layer=(len(c["layers"])-1 if face else 0),kind=shape,mask_open=True,**kw)
    c["pads"].append(p)
    return p
def die(c,ref,name,x,y,span,face,pkg,method="SAC305",**kw):
    w,h,z=span
    c["parts"].append(dict(ref=ref,label=name,u=x,v=y,du=w,dv=h,height=z,angle=0,pkg=pkg,layer=len(c["layers"])-1 if face else 0,mount=method,**kw))
def pair(c,ref,x,y,p,n=G,face=1,axis=0,label="",span=.795):
    u,v=([1,0],[0,1])[axis]
    if not label:label="bypass, value unknown"
    die(c,ref,label,x,y,(1.044 if not axis else .49,.49 if not axis else 1.044,.419),face,"0402",phase=axis)
    for i,net in enumerate([p,n]):
        d=span*(i-.5)
        land(c,ref,i+1,net,x+u*d,y+v*d,.32 if not axis else .52,.52 if not axis else .32,face)
def port(c,tag,name,x,y,span):
    order=sorted([(p["pin"],p["net"]) for p in BC["pads"] if p["ref"]==tag and isinstance(p["pin"],int)])
    if tuple(p[0] for p in order)!=tuple(range(1,len(span)+1)) or tuple(p[1] for p in order)!=span:raise ValueError(tag)
    x0,y0,_=c["loc"]
    for i,net in order:land(c,name,i,net,y-y0-(i-(len(span)+1)/2)*.5,x0-x,.272,.292,1,mate=tag+"."+str(i))
def charge():
    c=pcb("Charge","Charging_Edge_Card","充电与通信",[-40.9525,0.,36.7555],(12.86,11.655,.789),.38,4,
        "USB4105 drawing C + BC2 JC; 16 direct leads in this model. SBU pairs reserved, negotiated charge rate not inferred.","edge",IO)
    c["theme"]="green"
    c["holes"]=[]
    for s in [-1,1]:
        for x,w in [(-46.54,.8),(-42.36,1.1)]:
            for a in np.linspace(-w*.5,w*.5,6):
                c["holes"].append([s*4.32,c["loc"][0]-x+a,.232])
    c["stitch_x"]=[-5.02,5.02]
    c["stitch_y"]=[-2.75,2.93]
    pins=[q for q in BC["pads"] if q["ref"]=="JC" and isinstance(q["pin"],int)]
    legs={}
    for p in pins:
        n=p["pin"]
        pin=ORD[n-1]
        net=p["net"]
        a=1. if pin[0]=="A" else -1.
        y=a*((6.5-int(pin[1:]))*.5+.108)
        legs[pin]=(net,y,n)
        land(c,"J1",pin,net,y,.1525,.134,.723,terminal="USB_Tails",mate="JC."+str(n))
        land(c,"JF",n,net,-p["x"],-5.165,.259,.677,terminal="USB_Flex_Copper",mate="JC."+str(n))
    if {p for p in legs}!=set(ORD):raise ValueError("charge contacts")
    c["front_order"]=["DPC","DMC","CC1","CC2","SBU1","SBU2"]
    return c

def inertial():
    c=pcb("IMU","Inertial_Mezzanine","惯性测量",[22.585,-9.595,-33.292],(12.33,20.27,.758),.996,4,IMU+" §7.2.2. Candidate four-wire SPI. FSYNC on pad only.")
    port(c,"JF2","FI",15.5415,-10.38,SENSE02)
    x,y=-1.155,.471
    die(c,"U1","BMI270",x,y,(2.5,3.,.984),1,"LGA14",choice="package and SPI interface hypothesis")
    nets=["IMU_MISO","OPEN_ASDX","OPEN_ASCX","IMU_IRQ","3V3",G,G,"3V3","OPEN_INT2","OPEN_OSCB","OPEN_OSDO","IMU_SS","IMU_CLK","IMU_MOSI"]
    for i,n in enumerate(nets):
        if i<4:a,b=1.,.75-i*.5
        elif i<7:a,b=.5-(i-4)*.5,-1.21
        elif i<11:a,b=-1.,-.75+(i-7)*.5
        else:a,b=-.5+(i-11)*.5,1.21
        w,h=(.47,.262) if i<4 or 7<=i<11 else (.262,.47)
        land(c,"U1",i+1,n,x+a,y+b,w,h,1)
    pair(c,"C1",x+.47,y-2.007,"3V3",label="100 nF")
    pair(c,"C2",x-1.841,y-.78,"3V3",axis=1,label="100 nF")
    c["front_order"]=["IMU_CLK","IMU_MISO","IMU_MOSI"]
    return c
def interface(side):
    t=side[0]
    return (G,t+"C+",t+"C-",G,t+"D+",t+"D-",G,"XCLK","VSYNC","RESET","I2C_D","I2C_C",V,D,A,G)
def finger(c,side,u,v,lead,face):
    order=interface(side)
    for i,n in enumerate(order):
        s=(i-7.5)*.17
        p=.206*(1 if i%2 else -1)
        land(c,lead,i+1,n,u+s,v+p,.133,.212,face,terminal=side)
def vision(side):
    sign=1 if side=="Left" else -1
    tag="Stereo_Sensor_PCB_"+side
    o="左" if sign>0 else "右"
    c=pcb("EyeCam"+side[0],tag,o+"感知摄像头",[57.6885,30.035*sign,-16.],(9.75,9.75,.817),1.08,8,
        PINOUT+" §1.2 MIPI balls; SC035HGS design guide 2-2; one lane selected.","eye_"+side,FRONT,"X")
    die(c,"S1","SC035HGS",-.03898,.172655,(3.7038,3.072,.76),0,"CSP32")
    mapping=dict(MD0P=side[0]+"D+",MD0N=side[0]+"D-",MCP=side[0]+"C+",MCN=side[0]+"C-",AGND=G,DOGND=G,SID0=(G if sign==1 else V),SID1=G,SCL="I2C_C",SDA="I2C_D",TRIG="VSYNC",XSHUTDN="RESET",EXTCLK="XCLK",MD1N="OPEN_LANE1N",MD1P="OPEN_LANE1P",LEDSTROBE="OPEN_STROBE")
    for p in BASE["pcbs"]["boards"][tag]["pads"]:
        n=p["net"]
        land(c,"S1",p["pin"],mapping.get(n,n),p["x"],p["y"],.237,.237,0,"round",role=n)
    finger(c,side,-sign*3.323,0.,"FT",1)
    rails=[V,D,D,A,A,D,"VREFN","VREFH","VREFN1","VREF1","VREFGS","RSTM",V,D,A,A,D,V,D]
    for group in range(4):
        for i in range(5):
            p=(i-2)*1.399
            q=3.872
            u,v=[(p,q),(q,p),(p,-q),(-q,p)][group]
            if abs(u+sign*3.323)<2. and abs(v)<.94:continue
            n=rails.pop()
            pair(c,"C"+str(len(rails)+1),u,v,n,axis=group%2)
    if rails:raise AssertionError(rails)
    pair(c,"R1",.318,1.733,"OTPPGM",label="4.7 kΩ")
    c.update(front_order=[side[0]+t for t in ("D+","D-","C+","C-")],stitch_x=[-.68,.715],stitch_y=[-2.51,2.59])
    return c

def converter(c,ref,x,y,n):
    die(c,ref,"TLV755"+{D:"15",A:"28",V:"18"}[n]+"PDQN",x,y,(1.,1.,.4),1,"DQN0004A",url=LDO)
    for i,(u,v,net) in enumerate([(1,1,n),(1,-1,G),(-1,-1,"EN"),(-1,1,"3V3")]):
        land(c,ref,i+1,net,x+u*.43,y+v*.325,.36,.21,1,corner_clip=[u,v])
    land(c,ref,5,G,x,y,.48,.48,1,"thermal",diamond=True)
def bridge():
    c=pcb("Pair","Stereo_Bridge","双目汇接",[42.545,0.,-33.074],(57.02,10.09,.764),1.17,8,
        LDO+" pin functions and DQN0004A. Assumed local sensor supplies and CSI fanout. Two black tails visible 04/08.")
    c["holes"]=[[y,round(42.545-x,5),.911] for x,y in [(40.42,-18.92),(40.42,18.92),(45.59,-2.562)]]
    for hand,side in [(1,"Left"),(-1,"Right")]:finger(c,side,26.712*hand,-1.92,"J"+side[0],0)
    port(c,"JF1","FV",40.2915,8.54,SENSE01)
    for i,(w,net) in enumerate([(-14.875,A),(-.11,V),(17.4,D)]):
        u=-.61
        converter(c,"U"+str(i+1),w,u,net)
        pair(c,"C"+str(i*2+1),w-1.17,u,"3V3",axis=1,label="2.2 µF")
        pair(c,"C"+str(i*2+2),w+1.17,u,net,axis=1,label="2.2 µF")
    pair(c,"R1",1.13,-2.26,"I2C_D",V,label="4.7 kΩ")
    pair(c,"R2",1.13,-3.31,"I2C_C",V,label="4.7 kΩ")
    for i,(y,x,n) in enumerate([(a,b,n) for a in (-24.,-21.,-11.,-8.,-5.,12.,14.,22.,24.) for b,n in [(3.46,A),(-.61,V),(-3.511,D)]]):
        if 2.15<y<14.94 and x>2.:continue
        pair(c,"C"+str(i+8),y,x,n,label="100 nF")
    c["front_order"]=["LC+","LC-","LD+","LD-","RC+","RC-","RD+","RD-"]
    return c

def impeller():
    c=pcb("Fan","Head_FanPcb","风机换相",[-10.97,-17.396,75.351],(6.88,6.88,.638),0.,4,
        "Four leads from CPU JFAN, 5V, GND, TACH and PWM. Unidentified sensorless fan controller and coil topology.","head_blower",FAN,disk=True)
    c["holes"]=[[0.,0.,.82]]
    die(c,"UF","Motor IC",0.,-2.,(1.677,1.381,.554),0,"DFN8",choice="unknown part, proposed footprint")
    for i,net in enumerate(["5V",G,"TACH","PWM","COIL_B",G,"COIL_A","5V"]):
        land(c,"UF",i+1,net,(-1 if i<4 else 1)*.691,-2.+(.195*(3-2*(i%4))*(1 if i<4 else -1)),.321,.205)
    for i,net in enumerate(["5V",G,"TACH","PWM"]):
        land(c,"W1",i+1,net,-1.85+(1.5-i)*.53,1.457,.293,.321,1)
    land(c,"T1",1,"COIL_A",1.596,-.719,.353,.353,0,"round")
    land(c,"T1",2,"COIL_B",1.844,-.15,.353,.353,0,"round")
    pair(c,"C1",.547,2.405,"5V",face=0,label="1 µF")
    return c

def realize(c):
    c["baseline"]=BASE["sha256"]
    k=c["id"]
    route.OUT=SOURCE/"copper"
    route.OUT.mkdir(exist_ok=True,parents=True)
    route.CLEAR=.071
    route.VIA=.147 if k!="Charge" else .141
    route.HOLE=.074
    route.WIDTH=.075
    front=c.get("front_order",[])
    attempted=set()
    while True:
        issues=route.copper_paths(c,front)
        if not issues:break
        head=list(dict.fromkeys(r["net"] for r in issues))
        front=list(dict.fromkeys(head+front))
        if tuple(front) in attempted or len(attempted)>5:raise RuntimeError((k,"routing",front))
        attempted.add(tuple(front))
    drill,gap=board.drill_shapes(c)
    gap=round(min(math.dist((a["x"],a["y"]),(b["x"],b["y"]))-.5*(a["drill"]+b["drill"]) for i,a in enumerate(c["vias"]) for b in c["vias"][:i] if min(a["hi"],b["hi"])>max(a["lo"],b["lo"])),6)
    if drill:raise ValueError((k,"drill",drill[:8]))
    board.CAP.update({"AVDD":.207,"DVDD":.2,"DOVDD":.187,"VBUS":.48,"5V":.158})
    board.tuning(c)
    graph=board.group(c)
    board.planes(c,graph)
    errors,stat=board.topology(c,graph)
    if errors:raise ValueError((k,"design",errors[:6]))
    board.widen(c,graph)
    c["copper"]=board.pack(graph)
    restored=board.recover(c["copper"])
    errors,stat=board.topology(c,restored)
    if errors:raise ValueError((k,"plot",errors[:6]))
    stat.update(min_drill_gap_mm=gap,layers=len(c["layers"]),fanned=len(c["vias"]))
    c["copper_report"]=stat
    for p in c["pads"]:
        other=[q for q in c["pads"] if p!=q and p["layer"]==q["layer"]]
        if any(footprint(p).intersects(footprint(q)) for q in other):raise ValueError(("mask",k,p))
    print(k,stat,flush=True)
    data,mesh=native(c)
    DRAW.mkdir(exist_ok=True,parents=True)
    dest=DRAW/(k+".json")
    dest.write_text(json.dumps(c,ensure_ascii=False,separators=(",",":")),"utf-8")
    np.savez(SOURCE/(k+".npz"),**mesh)
    dump(SOURCE/(k+".json"),dict(items=data,source_sha256=sha(dest),bank_sha256=sha(SOURCE/(k+".npz"))))
    print("meshes",k,len(data),len(c["pads"]),len(c["routes"]),flush=True)
def batch():
    modes={"Charge":charge,"IMU":inertial,"Pair":bridge,"EyeCamL":lambda:vision("Left"),"EyeCamR":lambda:vision("Right"),"Fan":impeller}
    errors=[]
    for tag in sys.argv[1:] or list(modes):
        try:realize(modes[tag]())
        except Exception as exc:
            import traceback
            traceback.print_exc()
            errors.append(tag)
    if errors:raise RuntimeError(errors)
if __name__=="__main__":batch()
