import sys,itertools,math,json
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/"cad")]
from body_io import *
from board_router import *
from collections import defaultdict

IP="VIO_P VIO_P GND GND GND LX1 LX1 GND GND LX2 LX2 BST2 BAT_P BAT_P BAT_P PCON CSN2 CSP2 BAT_P LX2 BAT AGND VCC5V VCCIO LED3 BAT_NUM I2C_SCL PSET I2C_SDA I2C_INT VSET NTC EN CC2 DPC DMC CC1 DPA1 DMA1 TEST1 TEST2 TEST3 LED1 LED2 TEST4 VIN VING VBUS VBUSG VBUS_I VIO CSP1 CSN1 AGND PCIN LX1 VIO_P NC NC BST1 VIO_P LX1 LX2 BAT_P GND".split()
IP_ALIAS={"BAT":"PACK","CSP2":"PACK","CSP1":"VIO","PCIN":"VIO_P","PCON":"BAT_P","VBUS_I":"VIO","AGND":"GND"}
BTABS={
    "HVM1":(-26.97,-9.28,"GND"),"HVM2":(-26.97,-15.07,"PACK"),
    "HVM3":(27.63,-17.77,"GND"),"HVM4":(27.63,-22.13,"PACK"),
    "DOCK0":(-22.91,-24.86,"DOCK-"),"DOCK1":(24.14,-28.37,"DOCK+")}
CHARGE=["GND","VBUS","CC1","DPC","DMC","SBU1","VBUS","GND","GND","VBUS","SBU2","DMC","DPC","CC2","VBUS","GND"]
TOP=["GND","V5","V5","GND","V5","V5","GND","V5","GND","RS_L_A","RS_L_B","GND","RS_R_A","RS_R_B","GND","RS_H_A","RS_H_B","GND","UART_TX","UART_RX","PWR_KEY","V5_OK","PRES","GND",*SENSE01,*SENSE02,"GND","PACK","PACK","GND"]


class Panel(Components):
    def __init__(self,b):
        super().__init__(b)
        self.layer=0

    def land(self,*args,**kwargs):
        super().land(*args,**kwargs)
        self.b["pads"][-1].update(layer=self.layer)

    def body(self,*args,**kwargs):
        super().body(*args,**kwargs)
        self.b["parts"][-1].update(layer=self.layer)

    def two(self,name,label,x,y,u,v,w,h,t,r,land,zw):
        self.body(name,label,"power",x,y,w,h,t)
        for i,net in enumerate([u,v]):
            self.land(name,i+1,net,x+(2*i-1)*r,y,land,zw)

    def netline(self,ref,label,pkg,x,y,pitch,pins,h=2.54,t=1.72):
        width=len(pins)*pitch+1.82
        self.body(ref,label,pkg,x,y,width,h,t)
        for i,net in enumerate(pins):
            self.land(ref,i+1,net,x+pitch*(i-(len(pins)-1)*.5),y+h*.5-.169,.26,.967)
        for i in [-1,1]:
            self.land(ref,"M"+str(i),"GND",x+i*(width*.5-.398),y-.40,.725,1.26)


def interfaces(c):
    for j,(x,z,net) in enumerate(charge_tabs()):c.land("JB",j+1,net,x,z,1.322,3.26,"terminal")
    c.body("JB","9-pin battery header","blade",0.,BCCONTACT,20.04,4.12,5.45,overhang=True)
    for n in SIDES:
        x,z,k=mount_joint(n)
        label="J"+side_name(n)
        c.body(label,n,"snap4",x,z,PORT_WIDTH,PORT_HEIGHT,2.74,sign=k,overhang=True)
        for i,net in enumerate(mate(n)):
            c.land(label,i+1,net,x-1.626*k,motor_pad(n,i)[1],1.076,.641)
        for i in [-1,1]:c.land(label,"M"+str(i),"GND",x+.866*k,z+i*2.687,1.216,.695)
    for n,(x,z,q) in BTABS.items():c.land(n,1,q,x,z,2.66,2.47,"terminal")
    for j,(role,(x,z,pins,pitch)) in enumerate(FOILS.items()):
        c.netline("JF"+str(j+1),role,"zif",x,z,pitch,[SENSE01,SENSE02][j],3.52,1.72)
    c.layer=5
    c.netline("JC","USB board interconnect","fpc",0.,28.62,.55,CHARGE)
    c.netline("JX","head interconnect","fpc",0.,20.51,.416,TOP)
    c.layer=0


def boost(c):
    c.layer=5
    x,y=0.,6.98
    pins=[IP_ALIAS.get(k,k if k!="NC" else "NC"+str(i+1)) for i,k in enumerate(IP)]
    assert len(pins)==65
    c.quad("U1","IP2369","QFNWB-60",x,y,7.,7.,.75,15,15,3.385,3.385,.596,.206,.4,pins[:60])
    for i,(u,v,w,h) in enumerate([(-2.15,2.30,1.30,1.),(-1.965,.7875,1.672,1.125),
                                  (-1.965,-.7875,1.672,1.125),(-2.15,-2.30,1.30,1.),(1.061,0,3.478,5.6)]):
        c.land("U1",i+61,pins[60+i],x+u,y+v,w,h,"thermal")
    c.b["parts"][-1].update(pin_names=IP,origin="Injoinic IP2369 V1.10 Table 6.1 / Fig. 13, view rotated for motor side",diemark=1)
    c.two("T1","4R7",0.,-1.97,"LX1","LX2",7.,6.72,3.78,2.483,2.32,4.31)
    c.pair("R2","R005",-7.28,8.68,"VIO","VIO_P","1206")
    c.pair("R4","R005",7.28,8.68,"BAT_P","PACK","1206")
    c.pair("R1","51",-7.43,6.665,"CSN1","VIO_P")
    c.pair("R3","10",7.43,6.665,"BAT_P","CSN2")
    c.pair("C2","1u",7.43,5.224,"PACK","CSN2")
    c.pair("C1","470n",-7.43,5.224,"CSN1","VIO")
    c.pair("C16","100n",-4.784,1.624,"LX1","BST1","0603",True)
    c.pair("C17","100n",4.784,1.624,"LX2","BST2","0603",True)
    for i,(ref,net) in enumerate([("C12","VIO"),("C13","PACK"),("C25","VCC5V"),("C26","VCCIO")]):
        x=[-11.043,11.043,7.43,7.43][i]
        c.pair(ref,"2u2",x,[8.68,8.68,3.824,2.431][i],net,"GND")
    for n,x,z,net in [(4,-11.11,4.37,"VIO_P"),(5,-11.11,1.34,"VIO_P"),(10,11.11,-.24,"BAT_P"),(20,11.11,-3.29,"BAT_P")]:
        c.two("C"+str(n),"22u",x,z,net,"GND",3.2,2.5,2.02,1.42,1.,2.56)
    for k,x,z,p in [(7,-17.41,2.09,"VIO_P"),(8,16.84,2.09,"BAT_P")]:
        c.two("C"+str(k),"100u",x,z,p,"GND",6.8,7.20,7.91,3.083,1.53,1.69)
    for x,n,label,net in [(-5.25,"R6","510k","I2C_INT"),(-2.59,"R36","9k1","BAT_NUM"),
                (-.01,"R37","18k","PSET"),(2.61,"R38","9k1","VSET"),(5.28,"R39","10k","NTC")]:
        c.pair(n,label,x,11.86,net,"GND")
    c.pair("R32","2k2",-5.25,13.19,"VCCIO","I2C_SCL")
    c.pair("R33","2k2",-2.59,13.19,"VCCIO","I2C_SDA")
    c.pair("C22","100n",5.28,13.19,"NTC","GND")
    c.pair("R34","43k",7.99,13.19,"PWR_KEY","EN")
    c.pair("R35","10k",7.99,11.86,"EN","GND")
    c.pair("R10","10k",-7.99,11.86,"VBUS","GND")
    c.pair("C3","100n",-7.99,13.19,"VBUS","GND")
    c.body("Q1","PD isolation","DFN8",-12.21,12.11,3.3,3.3,.89)
    for i,net in enumerate(("VIO","VIO","VIO","VBUSG","VBUS","VBUS","VBUS","VBUS")):
        c.land("Q1",i+1,net,-12.21+(i-1.5 if i<4 else 5.5-i)*.65,12.11+(-1 if i<4 else 1)*1.402,.392,.799)
    for j,net in enumerate(("SCL","SDA")):
        c.pair("R"+str(40+j),"2k2",4.63+j*3,15.69,"3V3","BAT_"+net)
    c.layer=0


def regulator(c):
    x,y=10.78,5.45
    c.body("U3","TPSM63603V5","QFN-RDH30",x,y,4.,6.,1.90)
    nets="RT PACK PACK PACK GND GND V5 V5 V5 V5 SW V5 V5 V5 V5 GND GND PACK PACK CBOOT RBOOT V5 VCC GND V5 V5_OK GND GND GND V5".split()
    def term(i,u,v,w,h):
        c.land("U3",i,nets[i-1],x+u,y+v,w,h,"thermal" if i>26 else "land")
    for j,v in enumerate([2.425,1.775,.975,.325,-.475,-1.125,-1.775,-2.425]):
        term(j+1,-1.775,v,.85,.25)
        term(21-j,1.775,v,.85,.25)
    for i in range(5):
        term(9+i,(i-2)*.50,-2.85,.25,.7)
        term(26-i,(i-2)*.50,2.85,.25,.7)
    term(27,0,1.925,1.25,.74)
    term(28,0,.60,1.60,1.)
    term(29,0,-.60,1.60,1.)
    term(30,0,-1.925,1.25,.74)
    c.pair("R50","13k",6.9,9.51,"RT","GND")
    c.pair("C50","1u",10.65,9.51,"GND","VCC")
    for i,dx in enumerate([-4.45,4.45]):
        c.two("C"+str(51+i),"4u7",x+dx,5.9,"PACK","GND",3.2,2.5,1.94,1.41,1.,2.60)
        c.two("C"+str(53+i),"47u",x+dx,2.87,"V5","GND",3.2,2.5,1.94,1.41,1.,2.60)
    c.pair("R51","47k",14.76,9.49,"3V3","V5_OK")
    c.pair("C56","100n",14.76,10.92,"V5","GND")
    x,y=-12.28,-3.11
    c.body("U4","TLV75533P","SOT23-5",x,y,2.90,1.63,1.09)
    for i,(net,dx,dy) in enumerate([("V5",-1,-1),("GND",0,-1),("V5",1,-1),("NC4",1,1),("3V3",-1,1)]):
        c.land("U4",i+1,net,x+dx*.95,y+dy*1.296,.60,1.12)
    c.pair("C57","1u",-15.09,-2.21,"3V3","GND","0603",True)
    c.pair("C58","1u",-9.74,-3.81,"V5","GND","0603",True)


def control(c):
    x,y=-10.82,6.97
    c.quad("U2","CMS32C030","QFN32",x,y,4.,4.,.90,8,8,1.919,1.919,.476,.205,.4,
        ["UNRESOLVED_"+str(i+1) for i in range(32)]+["UNRESOLVED_EP"],(2.515,2.515))
    ports=["PRES","ALERT","ID","BAT_SCL","BAT_SDA","UART_TX","UART_RX","V5_OK","I2C_SDA","I2C_SCL","I2C_INT","PWR_KEY","3V3","GND"]
    for i,net in enumerate(ports):
        side=1 if i>=7 else -1
        c.land("TPM",i+1,net,x+3.42*side,y+.871*((i%7)-3),.60,.56,"test")
    for i in range(5):
        c.pair(f"C{60+i}","100n",x+(i-2)*1.34,y+(4.162 if i%2 else -4.18),"GND","3V3","0402",True)
    c.pair("C65","1u",-16.78,7.12,"GND","3V3")
    for i,q in enumerate(("PRES","ALERT","ID","PWR_KEY")):
        c.pair(f"R{66+i}","10k",-16.8,5.671-i*1.27,"3V3",q)
    c.pair("R70","100k",-19.61,5.671,"PACK","PWR_KEY")
    c.pair("R71","22k",-19.61,4.401,"PWR_KEY","GND")
    for i,k in enumerate(["VCCIO","3V3","PACK","GND"]):
        c.land("TPB",i+1,k,-20.6+i*1.3,10.61,1.01,1.01,"test")
    for name in SIDES:
        x,y,s=mount_joint(name)
        for i,net in enumerate(mate(name)[:2]):
            c.pair("C_"+name+"_"+str(i),"DNP",x-3.561*s,y-1.43+i*1.982,net,"GND","0402",True)
            c.b["parts"][-1]["dnp"]=True
    for i,net in enumerate(("V5","GND","3V3","GND","V5","GND","3V3","GND")):
        c.land("TPV",i+1,net,-3.91+2.226*(i%2),-3.01+(i//2)*2.481,1.762,1.744,"test")
    for j,x in enumerate([-19.,-14.,-9.,-4.,5.,10.,15.,20.]):
        for i in range(6):
            if (j==2 and i>=2) or (j>=6 and 1<=i<=4):continue
            c.land("TE"+str(j),i+1,"GND",x,-20.61-i*1.339,4.22 if j not in (3,4) else 1.09,.56,"test")
    for i,(x,y) in enumerate([(-19.64,-6.49),(-11.33,14.89),(2.40,11.35),(-9.,-24.62),(18.46,-23.65)]):
        c.land("PATCH",i+1,"GND",x,y,4.93,4.41,"test")
    for i,net in enumerate(["GND","PACK","DOCK-","DOCK+"]):
        c.land("JDC",i+1,net,16.54+i*1.38,-11.39,.82,1.55,"test")


def distribution():
    b=blank(65.,66.,.45,PDB_T)
    b.update(outline=[(-y,z) for y,z in PDB_CONTOUR],holes=[(-y,z,1.2) for y,z in PDB_MOUNTS],
        evidence=PORTIONS,chipset=CHIPSET,stack_assumed=True,fanout=["U1","U3","JX","JF1","JF2","JC"],internal_view="motor side, extrapolated")
    c=Panel(b)
    interfaces(c)
    boost(c)
    regulator(c)
    control(c)
    for p in b["pads"]:
        if p["ref"]=="U1":p["y"]=round(13.96-p["y"],6)
    b["parts"]=[p for p in b["parts"] if not p.get("dnp")]
    return b


def metal(b,m):
    reinforce(b,m,{"GND":.61,"PACK":.84,"V5":.55,"VBUS":.62,"BAT_P":.84,"VIO":.78,"LX1":1.17,"LX2":1.17})
    for l,net in [(1,"GND"),(4,"PACK")]:
        other=unary_union([q for (j,n),q in m.items() if j==l and n!=net])
        shape=border(b,.32).difference(other.buffer(.155,quad_segs=3))
        full=m[l,net]
        for p in shapes(shape.buffer(-.16,quad_segs=3).buffer(.16,quad_segs=3)):
            if full.intersects(p):full=full.union(p)
        m[l,net]=full


def make(dest,full=True):
    b=distribution()
    check(b)
    dest=Path(dest)
    dest.parent.mkdir(exist_ok=True,parents=True)
    print("footprints",len(b["pads"]),len(b["parts"]),flush=True)
    if full:
        first=["DPC","DMC","CC1","CC2","LX1","LX2","VIO","VIO_P","BAT_P","VBUS","CSN1","CSN2"]
        pairs=[line for p in ("LC","RC","LD","RD") for line in (p+"+",p+"-")]
        tracks={"BAT_P":.404,"LX1":.304,"LX2":.304,"VIO_P":.374,"VIO":.36,"VBUS":.329,"PACK":.234,"GND":.174,"V5":.221}
        connect(b,tracks,first+pairs,metal,"io_hdi.exe",dest.with_suffix(".bin"))
    persist(b,dest)


if __name__=="__main__":make(sys.argv[1],len(sys.argv)==2)
