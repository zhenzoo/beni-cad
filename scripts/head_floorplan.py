from pathlib import Path
import json
import math
import re
from collections import Counter,defaultdict
from copy import deepcopy
from itertools import combinations
from shapely.geometry import Point,LineString,box,Polygon
from shapely import STRtree
from board_router import border
from layout_distribution import TOP,WORK,OUTPUT
from head_packages import SOURCE,DEST

CIRCUITS=json.loads(DEST.read_text('utf8'))
G="GND"
V="HEAD_5V"
V3="HEAD_3V3"
IO="IO_1V8"
DATA=["GND","XUSB+","XUSB-","GND","X_TX","X_RX","A3_NRST","A3_BOOT","GND","A3_FSYNC","GND",V3,V3,"GND",V,V,V,V,G,G,G,G,"A3_EN","ISP_OK",G,"XCLK_OUT","GND","CARD_DET"]
RAW=[G,"CLK+","CLK-",G,"D0+","D0-",G,"D1+","D1-",G,"D2+","D2-",G,"D3+","D3-",G,"MCLK",G,"CAM_SCL","CAM_SDA","RST_N","STROBE",G,"DV_1V2","AV_2V8","CAM_1V8",G]
RANGING=[G,"UWB_TX","UWB_RX","UWB_NRST","UWB_RDY",G,V3,V3]
EYES=[V,"LED_SCL","LED_SDA","LED_EN",G]
SOUND=[[G,IO,"PDM_CLK","PDM"+str(j//2),G] for j in range(3)]
WIDTHS={'0201':(.6,.3,.31,.256,.27,.288),'0402':(1.,.5,.48,.50,.45,.52),'0603':(1.6,.8,.77,.78,.76,.86),'0805':(2.,1.25,1.21,.924,.90,1.32),
        '1206':(3.2,1.60,1.47,1.38,1.06,1.7),'L2518':(2.5,2.,1.12,1.02,.82,1.81),'L3225':(3.2,2.5,1.35,1.31,1.11,2.3),
        'L1612':(1.6,1.2,.93,.58,.55,1.11),'3030':(3.,3.,.76,1.05,1.,2.53)}

def arr(a,b,n):
    for i in range(n):yield a+i*b

def axis(x,y,angle,face):
    c,s=[(1,0),(0,1),(-1,0),(0,-1)][angle%360//90]
    if face:x=-x
    return c*x-s*y,s*x+c*y

def quad(n,m,dx,dy,p,long,short):
    w=[]
    for (i,j),k in zip(((-1,0),(0,-1),(1,0),(0,1)),(n,m,n,m)):
        for b in arr(-(k-1)*p/2,p,k):
            w.append((i*dx-j*b,j*dy+i*b,long if i else short,short if i else long))
    return w

def lands(k):
    c=CIRCUITS[k]
    if "grid" in c:
        r,n=c["grid"]
        dx,dy=c["pitch"]
        d={"EMMC":.259,"LP4":.333,"LP5":.475,"ACT88760":.215,"AW88166":.245}[k]
        for t in c["pins"]:
            row,col=re.fullmatch("([A-Z]+)([0-9]+)",t).groups()
            yield (t,dx*(int(col)-(n+1)/2),dy*((len(r)-1)*.5-list(r).index(row)),d,d,'round')
        return
    if k=="TPSM":
        a=[(-2,2.15,1.4,.5),*[(-2.35,t,.7,.35) for t in arr(1.175,-.65,5)],(-2,-2.15,1.4,.5)]
        a=a+[(-x,y,w,h) for x,y,w,h in a[::-1]]
    elif k=="T5838":a=c["lands"]
    elif k in ["ICM42670","BMI270"]:a=quad(4,3,1.267,1.025,.5,.515,.245)
    elif k=="W25N":a=quad(4,0,3.8,0,1.27,.78,.475)
    elif k=="MK8000":a=quad(10,10,2.3,2.3,.4,.446,.2)
    elif k=="AIC":
        a=quad(15,15,2.848,2.848,.35,.513,.158)
        for i in [0,14,15,29,30,44,45,59]:
            x,y,w,h=a[i]
            if w>h:a[i]=(math.copysign(2.9,x),y,.408,h)
            else:a[i]=(x,math.copysign(2.9,y),w,.408)
    elif k=="LP5009":a=quad(5,5,1.4,1.4,.4,.6,.2)
    elif k=="HPU3501":a=quad(12,12,2.91,2.91,.4,.584,.21)
    else:raise KeyError(k)
    for i,q in enumerate(a,1):
        yield (str(i),*q,"acoustic" if k=="T5838" and i==3 else "land")
    if k in ["W25N","HPU3501","AIC","MK8000","LP5009"]:yield (str(len(a)+1),0.,0.,*c["ep"],"thermal")
    if k=="TPSM":yield ('15',0.,0.,2.5,2.5,"cross")

def flex(labels):
    return " ".join(labels)

def top_tps(out,p):
    return ["PACK","PACK",None,None,None,"PG_"+p,out,out,"FB_"+p,None,None,G,"V5V_"+p,"PACK",G]

class Card:
    def __init__(self,name,loc,dim,thick,fillet,holes=(),orient="Z"):
        w,h=dim
        o=box(-w*.5+fillet,-h*.5+fillet,w*.5-fillet,h*.5-fillet).buffer(fillet,quad_segs=10)
        self.b=dict(id=name,loc=loc,width=w,height=h,corner=fillet,thickness=thick,orient=orient,
                    outline=[list(q) for q in list(o.exterior.coords)[:-1]],holes=list(holes),parts=[],pads=[],interfaces={},
                    rationale="Head outer envelope estimated from perspective views. Interconnect and floorplan are a design study. No OEM board photos, netlist or X-ray.")
        self.seq=Counter()
        self.items={}
        self.terminal=set()
    def add(self,ref,pkg,x,y,z,angle=0,l=0,mark="",**k):
        if ref in self.items:raise ValueError(ref)
        if type(z) is str:z=CIRCUITS[z]["xyz"]
        w,h,t=z
        if angle%180:w,h=h,w
        p=dict(ref=ref,pkg=pkg,label=mark,u=round(x,5),v=round(y,5),du=w,dv=h,height=t,angle=angle,layer=l,**k)
        self.items[ref]=p
        self.b["parts"].append(p)
        return p
    def pad(self,p,t,n,x,y,w,h,kind="land",func="",**kw):
        dx,dy=axis(x,y,p["angle"],p["layer"])
        if p["angle"]%180:w,h=h,w
        ref=p["ref"]
        if not n:n="OPEN_"+ref+"_"+str(t)
        if (ref,str(t)) in self.terminal:raise KeyError(ref,t)
        self.terminal.add((ref,str(t)))
        self.b['pads'].append(dict(ref=ref,pin=str(t),net=n,x=round(p["u"]+dx,5),y=round(p["v"]+dy,5),
                                    w=w,h=h,kind=kind,layer=p["layer"],function=func,**kw))
    def chip(self,ref,k,x,y,nets,ang=0,l=0):
        c=CIRCUITS[k]
        p=self.add(ref,k,x,y,k,ang,l,c["render_mark"] or "",provenance=k,mounted_face="upper" if not l else "lower")
        for t,a,b,w,h,typ in lands(k):
            fn=c["pins"].get(t,"exposed paddle")
            if t not in c["pins"]:n=None
            elif callable(nets):n=nets(t,fn)
            elif isinstance(nets,list):n=nets[int(t)-1]
            else:n=nets[fn]
            self.pad(p,t,n,a,b,w,h,typ,fn)
        return p
    def pair(self,kind,val,x,y,n,m=G,pkg="0402",ang=0,l=0,ref=None):
        self.seq[kind]+=1
        ref=ref or kind+str(100+self.seq[kind])
        w,h,t,u,a,b=WIDTHS[pkg]
        p=self.add(ref,pkg,x,y,(w,h,min(t,.38) if kind=="R" else t),ang,l,val,device=kind)
        self.pad(p,1,n,-u,0,a,b)
        self.pad(p,2,m,u,0,a,b)
        return p
    def col(self,x,y,groups,dx=0,dy=.85,ang=0,l=0,pkg='0402'):
        for i,g in enumerate(groups):
            a,b,*c=g
            self.pair('C',a,x+dx*i,y+dy*i,b,*c,pkg=pkg,l=l,ang=ang)
    def line(self,ref,x,y,nets,ang=0,l=0,typ="ZIF",pitch=.4):
        N=len(nets)
        d,w,t,h,off={"ZIF":(3.85,.219,1.15,.97,-1.776),"FT":(2.5,.25,.15,1.5,0),"WIRE":(2.,.91,.15,1.42,0),
            "TAIL":(2.7,.24,.12,1.314,-.39),"POST":(3.45,.46,2.12,1.,-1.667)}[typ]
        extra=2.9 if typ in ["ZIF","POST"] else .38
        p=self.add(ref,typ,x,y,(N*pitch+extra,d,t),ang,l,str(N)+"P",pins=N,pitch=pitch)
        for j,n in enumerate(nets):
            self.pad(p,j+1,n,(j-(N-1)/2)*pitch,off,w,h,func="contact")
        if typ in ["ZIF","POST"]:
            for j in [-1,1]:self.pad(p,"A" if j==-1 else "B",G,(N*pitch/2+.82)*j,.69,.95,1.84,func="anchor")
        return p
    def xtal(self,ref,x,y,a,b,mark,ang=0,l=0):
        p=self.add(ref,"XTAL",x,y,(2.52,2.,.77),ang,l,mark)
        for i,(u,v) in enumerate([(-1,-1),(1,-1),(1,1),(-1,1)]):self.pad(p,i+1,[a,G,b,G][i],u*.887,v*.665,.89,.76)
    def ports(self,ref,k,x,y,signals,l=0):
        p=self.add(ref,k,x,y,k,0,l,CIRCUITS[k]["render_mark"] or k,provenance=k)
        limits=[]
        self.b['interfaces'][ref]=dict(evidence="Logical boundaries under package. No die bond or BGA pin assigned.",edges={})
        for face,(nx,ny) in zip(signals,((-1,0),(1,0),(0,1),(0,-1))):
            depth=0
            values=face[:]
            while values:
                inset=.435+depth*.475
                m=(p["dv"] if nx else p["du"])-2*inset-(0 if nx else .856)
                if m<=0:raise ValueError((ref,m,len(values)))
                cols=min(len(values),1+int(m/.417))
                step=min(.543,m/max(1,cols-1))
                for i,n in enumerate(values[:cols]):
                    r=(i-(cols-1)/2)*step
                    u=nx*(p["du"]*.5-inset) if nx else r
                    v=ny*(p["dv"]*.5-inset) if ny else r
                    limits.append((u,v,n))
                depth+=1
                del values[:cols]
        for i,(u,v,n) in enumerate(limits):
            self.pad(p,"BND"+str(i+1),n,u,v,.187,.187,"limit","logical interface")
        self.b["interfaces"][ref]["edges"]=signals
    def tp(self,ref,x,y,n,l=0,d=.77):
        p=self.add(ref,"TP",x,y,(d,d,.012),0,l,n)
        self.pad(p,1,n,0,0,d,d,'test')
    def socket(self,ref,x,y,n,l=0):
        p=self.add(ref,"IPEX",x,y,(2.55,2.55,1.3),0,l,"RF")
        for j,a in enumerate([-1,1]):self.pad(p,j+1,G,a*1.178,0,.86,2.11)
        self.pad(p,3,n,0,-1.23,.68,.997)

def unused(fn):
    return fn in ("NC","DNU","RFU","RESV","DNC") or fn.startswith("NC_")

def mem(c,key,x,y,n,prefix,supply,side=0):
    table={}
    for fn in CIRCUITS[key]['pins'].values():
        if unused(fn):table[fn]=None
        elif fn in supply:table[fn]=supply[fn]
        elif fn=="VSS":table[fn]=G
        else:table[fn]=prefix+"_"+fn
    c.chip(n,key,x,y,table,ang=180 if key=="LP4" else 0,l=side)
    connections=[q for q in c.b["pads"] if q['ref']==n and q['net'] and q['net'].startswith(prefix+"_") and q['function']!="VDDI" and not q["function"].startswith("ZQ")]
    return [q['net'] for q in sorted(connections,key=lambda q:(q['y'],q['x']))]

def tps(c,x,y,rail,ref,l=5):
    p="RF" if rail==V3 else "H"
    c.chip(ref,"TPSM",x,y,top_tps(rail,p),l=l)
    d=-1 if l else 1
    c.col(x-1.55,y+4.37,[('10u','PACK'),('10u','PACK'),('100n','PACK')],dx=1.55,dy=0,pkg="0805",ang=90,l=l)
    c.col(x-1.55,y-4.37,[('22u',rail)]*3,dx=1.55,dy=0,pkg="0805",ang=90,l=l)
    c.col(x+4.27*d,y+1.42,[('1u','V5V_'+p)],l=l)
    for i,(val,a,b) in enumerate([("10k",rail,"FB_"+p),("4k32" if rail==V3 else "2k49","FB_"+p,G),("100k","PG_"+p,rail)]):
        c.pair("R",val,x+4.2*d,y+.49-i*.88,a,b,l=l)
    c.tp("TP"+ref,x-4.2*d,y,"PG_"+p,l)

def hpu(c,x,y):
    rails=["SOC_0V8","BPU_0V8","CORE_0V8","DDR_1V1",IO]
    assign={"VLDO1":"PLL_0V8","VLDO2":"USB_3V3","VLDO3":"ANA_1V8","VL1":"FB1V","VL23":"FB23V",
        "CLKO":None,"X1":"RTC_IN","X2":"RTC_OUT","VRTC":"RTC_B","OTPSEL":G,"VSEL":"HPU_VSEL","RSTN_N":"NRST_H","SCL":"I2C2_SCL",
        "SDA":"I2C2_SDA","ALARM_N":"WAKE_RTC","VDDIO":"AON","POR":"HPU_POR","32KHz":"32K","EN":"SYS_EN","PWRKEY":"KEY_H","AVIN":V}
    def f(t,n):
        if unused(n):return None
        if "GND" in n:return G
        if n.startswith('PVIN'):return V
        if n.startswith("SW"):return "LX"+n[2]
        if n.startswith("VOUT"):return rails[int(n[-1])-1]
        return assign[n]
    c.chip("U4","HPU3501",x,y,f)
    for i,(dx,dy,angle) in enumerate([(-5.46,-1.68,180),(-1.62,-5.38,270),(1.62,-5.38,270),(5.46,-.55,0),(-5.46,1.68,180)]):
        n=rails[i]
        c.pair("L","1uH",x+dx,y+dy,"LX"+str(i+1),n,"L3225",angle)
        if i in (0,3,4):
            c.col(x+math.copysign(8.98,dx),y+dy-.758,[("47u",n)]*2,dy=1.523,pkg="0805")
        else:c.col(x+dx-.78,y-8.94,[("47u",n)]*2,dx=1.56,dy=0,ang=90,pkg="0805")
        c.col(x-6.2+3.1*i,y-1.24,[("47u",n)]*3,dy=1.49,l=5,pkg="0805")
        c.col(x-6.2+3.1*i,y-4.44,[("22u",n),("100n",n)],dy=1.18,l=5,pkg="0603")
    c.col(x-6.25,y+3.79,[("22u",V)]*6,dx=2.496,dy=0,l=5,pkg="0603")
    c.col(x-5.5,y+5.024,[("100n",V)]*6,dx=2.218,dy=0,l=5)
    c.xtal("Y4",x+2.11,y+5.07,"RTC_IN","RTC_OUT","32K")
    c.col(x+4.7,y+4.74,[("12p","RTC_IN"),("12p","RTC_OUT")])
    for i,k in enumerate(["FB1V","FB23V"]):
        c.pair("FB","120R",x+5.4+i*2.58,y+2.11,V,k,"0603")
        c.col(x+7.9,y+3.28+i*.85,[("4u7",k)])
    for i,n in enumerate(["PLL_0V8","USB_3V3","ANA_1V8","RTC_B",IO]):
        c.col(x-5.5+i*2.,y+6.05,[("4u7",n),("100n",n)],l=5)
    c.pair("R","10k",x-.82,y+4.2,"HPU_VSEL","AON")
    c.pair("R","10k",x-3.,y+4.2,"AON","HPU_POR")
    return rails+[assign[k] for k in ["VLDO1","VLDO2","VLDO3","RSTN_N","SCL","SDA","ALARM_N","POR","32KHz","EN","PWRKEY"]]

def radio(c,x,y):
    byid={3:"H_WAKE_W",6:"BT_RX",7:"BT_TX",10:"BT_CTS",11:"BT_RTS",23:"SD_D2",24:"SD_D3",25:"SD_CMD",26:"SD_CLK",27:"SD_D0",28:"SD_D1",32:"H_WAKE_B",33:"BT_WAKE",34:"WF_WAKE"}
    def f(t,n):
        if int(t) in byid:return byid[int(t)]
        if n.startswith(("VDD33","VBAT")):return V3
        if n in ["AVSS","PVSS","EPAD"]:return G
        if n.startswith("GPIO"):return None
        if n in ["WF0_5G","WF1_5G","WF0_2G4","WF1_2G4","SW_RF","SW_CORE","BT_RF","V_CORE"]:return n
        return {"AVDD":"AVDD13","V_RF":"AVDD13","VIO":IO,"AVDD18":"AVDD18","XTAL1":"RF_X1","XTAL2":G,"PWRKEY":"RF_REQ","USB_DP":"W_TEST+","USB_DM":"W_TEST-"}[n]
    c.chip("U5","AIC",x,y,f)
    c.xtal("Y5",x+5.71,y-1.7,"RF_X1",G,"40M")
    c.pair("R","4k7",x+5.57,y+.4,"RF_REQ",V3)
    c.col(x+5.54,y+1.32,[("1u","AVDD13"),("1u","AVDD18")])
    for i,n in enumerate(["AVDD13","V_CORE"]):
        c.pair("L","2u2",x-2.4+i*3.,y-4.87,["SW_RF","SW_CORE"][i],n,"L2518")
        c.col(x-2.4+i*3.,y-6.88,[("10u",n)],pkg="0603")
        c.col(x-2.4+i*3.,y-8.08,[("4u7",V3)],pkg="0603")
    for i in range(2):
        a=x-2.62+i*5.14
        n="ANT"+str(1-i)
        p=c.add("FL"+str(i+1),"DIPLEX",a,y+6.13,(1.82,1.25,.74),0,0,"")
        for j,(u,v,w,h) in enumerate(quad(3,0,.74,0,.45,.49,.24)):
            c.pad(p,j+1,[n+"H",G,n+"L",G,n,G][j],u,v,w,h)
        for j,k in enumerate(["2G4","5G"]):
            c.pair("C","2p",a-.8+1.55*j,y+4.28,"WF"+str(1-i)+"_"+k,n+("L" if j==0 else "H"),"0201",90)
        c.socket("JRF"+str(i),a,y+8.93,n)
    for i in range(5):c.col(x-2.7+1.36*i,y+2.41,[("1u",V3),("100n",V3)],dy=.625,pkg="0201",l=5)
    c.col(x-5.55,y+.51,[("1u","AVDD13")]*3)
    c.col(x-5.55,y-1.15,[("4u7","V_CORE"),("4u7","V_CORE")])
    c.pair("L","3n",x-4.55,y+3.65,"BT_RF","BT_MATCH")
    c.pair("C","10p",x-6.43,y+3.65,"BT_MATCH","BT_FEED")
    c.tp("TPB1",x-5.9,y-2.44,"W_TEST+")
    c.tp("TPB2",x-4.85,y-2.44,"W_TEST-")
    return list(byid.values())+["RF_REQ"]

def audio(c,x,y):
    nets=["PA_CLK","PA_D","BCK","WCK","PA_DO","PA_DI","PA_NRST","PA_INT"]
    pin=["SCL","SDA","BCK","WCK","DATAO","DATAI","RSTN","INTN"]
    table=dict(zip(pin,nets),DVLDO="PA_L",DVDD=IO,AD=IO,VBAT=V,SW="PA_LX",VBST="PA_B",PVDD="PA_B",GND=G,PGND=G,BGND=G,VOP="SP_A",VON="SP_B")
    c.chip("U6","AW88166",x,y,table)
    c.pair("L","1uH",x-.28,y-3.28,V,"PA_LX","L3225")
    c.col(x+3.05,y-3.41,[("10u","PA_B")]*2,dy=1.26,pkg="0603")
    c.col(x+2.52,y-.73,[("1u",V),("100n",V),("1u",IO)])
    c.col(x-2.61,y-.73,[("1u","PA_L"),("10u",V)],dy=1.15)
    for i,n in enumerate(["PA_CLK","PA_D"]):c.pair("R","2k2",x-1.18+2.14*i,y+2.11,IO,n)
    c.line("JSP",x+6.22,y-2.2,["SP_A","SP_B"],90,0,"WIRE",1.56)
    return nets

def rs485(c,x,y,port):
    nets=["RX"+port,"DIR"+port,"TX"+port]
    row=[nets[0],nets[1],nets[1],nets[2],G,"RS_"+port+"_A","RS_"+port+"_B",V3,G]
    a=c.add("U7"+port,"VSON",x,y,(3.,3.,.91),0,0,"1450")
    for i,s in enumerate(quad(4,0,1.4,0,.65,.6,.3)+[(0,0,1.6,2.4)]):
        c.pad(a,i+1,row[i],*s,kind="thermal" if i==8 else "land",func=["R","REn","DE","D",G,"A","B","VCC","EP"][i])
    c.col(x,y+2.25,[('100n',V3)])
    c.pair("R","120R",x+2.52,y,row[5],row[6],"0402",90)
    c.pair("R","10k",x-2.52,y,row[1],G,"0402",90)
    return nets

def survey():
    ref=SOURCE/"reference_backside.json"
    if not ref.exists():
        from evb_survey import export
        return export()
    return json.loads(ref.read_text("utf8"))

def bypass(c,x,y,ref,rails):
    module=ref["module"]
    candidates=[]
    for q in module["rows"]:
        u,v=q["x"],q["y"]
        if q["side"]==5 and q["pkg"].startswith('C') and -22<u<8 and abs(v)<8:candidates.append(q)
    data=dict(reference=module["file"],frame="180 degree rotation of board X5 local axes",input=len(candidates),omit=[],design="C positions from STEP. Value and net assignment designed here.")
    def idx(n):return c.b["parts"][-1]["ref"]==n
    keep=[envelope(p).buffer(.106) for p in c.b['parts'] if p['layer']==5]
    for q in candidates:
        u,v=q["x"],q["y"]
        if q["angle"]%90!=0:
            data["omit"].append([u,v,"oblique resistor or capacitor"])
            continue
        pkg=q["pkg"][1:]
        t="1u" if pkg=="0402" else "100n"
        if u<-8.:
            rail=IO if abs(v)>.92 and abs(v)<2.3 else "DDR_1V1"
        else:
            if max(abs(u),abs(v))>6.63:rail=IO if v>0 else "DDR_1V1"
            elif abs(v)<1.01 and u<-2.:rail="ANA_1V8"
            else:rail=rails[0 if v<-2.41 else 1 if u>1.36 else 2]
        part=c.pair("C",t,x+u,y+v,rail,G,pkg,q["angle"],5)
        part.update(location_basis="X5 V1P2 STEP",offset=[u,v])
        test=box(part["u"]-part["du"]*.5,part["v"]-part["dv"]*.5,part["u"]+part["du"]*.5,part["v"]+part["dv"]*.5)
        if part["du"]>part["dv"]:test=box(test.bounds[0]-.126,test.bounds[1]-.026,test.bounds[2]+.126,test.bounds[3]+.026)
        else:test=box(test.bounds[0]-.026,test.bounds[1]-.126,test.bounds[2]+.026,test.bounds[3]+.126)
        if any(test.distance(g)<.128 for g in keep):
            data["omit"].append([u,v,"clearance"])
            if not idx(part['ref']):raise ValueError()
            del c.items[part['ref']]
            c.b["parts"].pop()
            for _ in range(2):c.b["pads"].pop()
            continue
        keep.append(test)
    data["used"]=len(candidates)-len(data["omit"])
    c.b["bypass"]=data

def dd5(c,x,y):
    cells=[q for q in c.b['pads'] if q["ref"]=="U2"]
    gnd=[q for q in cells if q["net"]==G]
    unused=set(q['pin'] for q in gnd)
    fitted=[]
    power=[p for p in cells if p["net"].startswith("LP5")]
    power.sort(key=lambda p:p["net"]=="LP5H")
    for p in power:
        def distance(q):return math.hypot(p['x']-q['x'],p['y']-q['y'])
        for q in sorted(gnd,key=distance):
            if distance(q)>1.16:break
            if q['pin'] not in unused:continue
            dx=q["x"]-p["x"];dy=q["y"]-p["y"]
            if abs(dx*dy)>.02:continue
            a,b=(p["x"]+q["x"])*.5,(p["y"]+q["y"])*.5
            angle=0 if dx<-.1 else 180 if dx>.1 else 90 if dy>0 else 270
            l,w=(.445,.191) if dx else (.191,.445)
            g=box(a-l,b-w,a+l,b+w)
            if any(g.distance(g2)<.2 for g2 in fitted):continue
            fitted.append(g)
            unused.remove(q["pin"])
            device=c.pair("C","100n",a,b,p["net"],G,"0201",angle,5)
            device.update(ball_pair=[p["pin"],q["pin"]])
            break
    return len(fitted)

def cpu():
    c=Card("CPU",[-8.0,0.,81.],(67.,55.),1.1,3.1,[(k*30.,t*24.,1.11) for k in (-1,1) for t in (-1,1)])
    ref=survey()
    rails=hpu(c,20.,1.)
    ram=mem(c,"LP4",1.31+ref["module"]["ram"]["x"],ref["module"]["ram"]["y"],"U2","D4",{"VDD2":"DDR_1V1","VDDQ":"DDR_1V1","VDD1":IO})
    c.pair("R","240R",-14.4,-8.46,"D4_ZQ0","DDR_1V1","0402",0)
    flash=mem(c,"EMMC",3.54,17.7,"U3","MMC",{"VCC":V3,"VCCQ":IO})
    c.col(-.92,25.52,[("100n",V3),("1u","MMC_VDDI"),("4u7",IO),("4u7",V3),("100n",IO)],2.1,0)
    for i,n in enumerate(["MMC_CMD","MMC_DAT0","MMC_DAT1","MMC_DAT2","MMC_DAT3","MMC_DAT4","MMC_DAT5","MMC_DAT6","MMC_DAT7","MMC_RSTN"]):
        c.pair("R","47k",10.62,12.07+i*1.281,IO,n)
    trx=radio(c,-24.52,11.66)
    c.b["keepout"]=[dict(bounds=[-17.1,21.42,-2.46,26.86],purpose="IFA",net="BT_FEED")]
    antenna=c.add("ANTB","IFA",-9.84,24.14,(14.4,5.21,.035),0,0,"")
    c.pad(antenna,1,"BT_FEED",-.768,-2.26,.435,.62,"launch")
    c.pad(antenna,2,G,-5.16,-2.26,.46,.62,"launch")
    c.xtal("Y1",-8.52,8.28,"REF1","REF2","24M")
    c.col(-11.13,8.26,[("12p","REF1"),("12p","REF2")])
    an=audio(c,17.,19.9)
    c.line("JFAN",24.3,24.88,[V,G,"TACH","PWM"],0,0,"WIRE",1.23)
    leg=[]
    for i,k in enumerate("LRH"):
        leg+=rs485(c,-13.5+7.5*i,-15.1,k)
    tps(c,21.,-16.23,V,"U8",0)
    tps(c,21.,-16.23,V3,"U9")
    c.line("JB",0.,-24.12,["VSENSE" if n=="PACK" else n for n in TOP],180,5,pitch=.416)
    c.line("JI",5.47,22.57,DATA[::-1],0,5)
    c.line("JU",0.,-24.12,RANGING,180)
    for j in (0,1,2):c.line("JM"+str(j),[-30.8,30.8,-30.8][j],[-14.,-14.,1.9][j],SOUND[j],90 if j%2==0 else 270,5)
    for j in [-1,1]:c.line("JEL" if j>0 else "JER",21.*j,-25.05,EYES,180,0)
    c.line("JA",23.14,23.77,[G,"ACC_RX","ACC_TX",V,G],0,5,"TAIL",.84)
    c.line("JHV",21.88,-24.45,["PACK",G],180,5,"WIRE",2.47)
    c.col(-25.46,-13.76,[("1u","V5"),("22u","PACK"),("100n",V)],dy=1.41,pkg="0603")
    for j,n in enumerate(["PACK","V5","3V3",IO,V3,V,G,"V5_OK","PG_H","PG_RF","PA_DI","PA_CLK","PDM0","PDM1"]):
        c.tp("TP"+str(j+1),-18.67+j*2.37,16.1,n,5)
    bypass(c,1.31,0.,ref,rails)
    for j in range(6):c.col(-2.15+j*1.781,10.63,[("1u",IO),("1u",V3),("100n",V3),("100n",IO)],l=5)
    for j,n in enumerate(["I2C2_SCL","I2C2_SDA","I2C_C","I2C_D","LED_SCL","LED_SDA","SYS_EN","PA_NRST"]):
        c.pair("R","4k7",5.58,-11.88-j*1.04,"AON" if n in ["SYS_EN","I2C2_SCL","I2C2_SDA"] else IO,n)
    for j,n in enumerate(["PDM_CLK","PDM0","PDM1"]):
        c.pair("R","22R",-21.75,-13.14-j*1.17,n,"X_"+n)
    for i,n in enumerate(["SD_D0","SD_D1","SD_D2","SD_D3","SD_CMD"]):
        c.pair("R","10k",-27.83,-1.3-1.21*i,IO,n)
    c.tp("TPX",-23.,-5.2,"V5")
    p=c.add("U11","DBV",-24.33,-17.31,(1.6,2.92,1.22),0,0,"18",source="TI TLV755P p3 DBV TLV75518P")
    for i,g in enumerate([(-1.154,.95),(-1.154,0.),(-1.154,-.95),(1.154,-.95),(1.154,.95)]):
        c.pad(p,i+1,["V5",G,"V5",None,"AON"][i],*g,1.095,.545,func=["IN","GND","EN","NC","OUT"][i])
    c.col(-27.98,-17.26,[("1u","V5")])
    c.col(-20.55,-17.26,[("1u","AON")])
    for i,(net,f) in enumerate([("VSENSE","VS_MON"),("PWR_KEY","PWR_MON")]):
        c.pair("R","150k",-25.+i*3.,-20.28,net,f)
        c.pair("R","15k",-25.+i*3.,-21.27,f,G)
        c.col(-25.+i*3.,-22.37,[("10n",f)])
    c.pair("C","4u7",-21.74,-6.75,V3)
    c.pair("C","22u",-24.48,-7.3,"PACK",pkg="0805")
    c.pair("C","4u7",-21.74,-7.77,"3V3")
    c.pair("R","10k",12.1,11.07,"AON","KEY_H")
    for j,n in enumerate(["A3_EN","ISP_OK","A3_NRST","A3_BOOT","CARD_DET"]):c.pair("R","10k",16.1+j*2.07,11.07,V3,n)
    for j,n in enumerate(["EN","RESET","VSYNC","FSYNC"]):c.pair("R","100k",10.32,-13.18-j*1.12,n,G)
    cmd=["PWR_MON" if n=="PWR_KEY" else n for n in dict.fromkeys(n for n in TOP[18:] if n not in [G,"PACK","3V3","V5"])]+["VS_MON","AON"]
    board=[n for n in DATA if n not in [G,V3,V]]
    c.ports("U1","X5",1.31,0.,[ram,rails+leg+an+[G,G,"REF1","REF2",V3,"PWM","TACH","ACC_RX","ACC_TX","PG_RF","PG_H"],
        flash+trx+board,cmd+RANGING[1:5]+EYES[1:4]+["X_PDM_CLK","X_PDM0","X_PDM1"]])
    return c.b

def act(c,x,y):
    names=["A3_CORE","A3_DSP","LP5H","LP5Q","LP5L","DV_1V2","A3_AUX"]
    ld=["AV_2V8","CAM_1V8","ISP_IO","A3_PLL","LP5A","A3_ADC"]
    d={"SCL":"A_SCL","SDA":"A_SDA","AVIN":V,"AGND":G,"VIO":V3,"GPIO1":"A3_EN","GPIO2":"ISP_OK","REFBYP":"REF"}
    def fn(t,n):
        if n.startswith("VIN"):return V
        if n.startswith("PGND"):return G
        if n.startswith("SW_B"):return "SW"+n[-1]
        if n.startswith("FB_B"):return names[int(n[-1])-1]
        if n.startswith("LDO"):return ld[int(n[-1])-1]
        return d.get(n)
    c.chip("U4","ACT88760",x,y,fn)
    for i,(u,v,angle) in enumerate([(-4.1,1.39,180),(-4.1,-1.35,180),(4.1,1.39,0),(4.1,-1.35,0),(-2.583,-4.65,270),(2.583,-4.65,270),(0,-4.65,270)]):
        c.pair("L","1uH",x+u,y+v,"SW"+str(i+1),names[i],"L2518",angle)
        if i<4:
            c.col(x+math.copysign(7.,u),y+v-.63,[("22u",names[i]),("100n",names[i])],dy=1.235,pkg="0603")
        else:c.col(x+u,y-8.48,[("22u",names[i]),("100n",names[i])],dy=1.281,pkg="0603")
    for i,n in enumerate(ld):c.col(x-5.19+i*2.07,y+3.12,[("4u7",n),("100n",n)])
    c.col(x+7.,y+3.12,[("100n","REF"),("1u",V3)])
    for i in range(7):c.col(x-6.+i*2.,y-2.35,[("4u7",V),("100n",V),("10u",V),("100n",V)],dy=1.,l=5)
    return names+ld+["A_SCL","A_SDA"]

def isp():
    c=Card("ISP",[-11.8,0.,65.45],(67.,60.6),1.0,3.1,[(k*30.,t*24.-3.8,1.11) for k in (-1,1) for t in (-1,1)])
    rails=act(c,17.,.5)
    ram=mem(c,"LP5",-13.69,-1.95,"U2","D5",{"VDD1":"LP5A","VDD2H":"LP5H","VDD2L":"LP5L","VDDQ":"LP5Q"})
    c.pair("R","240R",-21.56,2.39,"D5_ZQ_A","LP5Q")
    spi=["FCS","IO1","IO2",G,"IO0","FCLK","IO3",V3]
    c.chip("U3","W25N",16.,15.,spi)
    c.col(22.14,16.97,[("100n",V3),("1u",V3)])
    for j,n in enumerate(["FCS","IO2","IO3"]):c.pair("R","10k",13.3+j*2.48,10.94,V3,n)
    c.line("JF",0.,-27.37,RAW,180,0)
    c.line("JX",3.71,12.38,DATA,0,0)
    c.chip("U5","ICM42670",16.,-18.67,["IM_MISO",None,None,"IM_INT","ISP_IO",G,"A3_FSYNC","ISP_IO","IM_INT2",None,None,"IM_CS","IM_SCK","IM_MOSI"])
    c.col(19.1,-19.1,[("100n","ISP_IO"),("2u2","ISP_IO")])
    c.col(12.82,-19.1,[("100n","ISP_IO"),("100n","ISP_IO")])
    c.pair("R","10k",16.,-21.47,"ISP_IO","IM_CS")
    c.xtal("Y1",7.62,-9.9,"A_XI","A_XO","24M")
    c.col(10.25,-10.38,[("12p","A_XI"),("12p","A_XO")])
    c.col(-1.18,-11.44,[("100n","DV_1V2"),("100n","CAM_1V8"),("100n","AV_2V8")],dx=2.246,dy=0)
    for j,k in enumerate(["A_SCL","A_SDA","CAM_SCL","CAM_SDA"]):c.pair("R","2k2",6.75,-15.52-j*1.11,V3 if j<2 else "CAM_1V8",k)
    sd=["SD_D2","SD_D3","SD_CMD",V3,"SD_CLK",G,"SD_D0","SD_D1"]
    a=c.add("JS","SD",0.,22.95,(14.6,13.7,1.89),0,0,"microSD")
    for j,n in enumerate(sd):c.pad(a,j+1,n,(3.5-j)*1.1,-6.515,.71,1.43)
    for d in [-1,1]:
        for j in range(2):c.pad(a,("R" if d<0 else "L")+str(j),G,d*7.08,-4.87+j*9.07,1.46,2.14)
    c.pad(a,9,"CARD_DET",-5.32,-6.46,.64,1.53)
    for i,n in enumerate(sd):
        if n in [G,V3]:continue
        c.pair("R","33R" if n=="SD_CLK" else "47k",9.02,18.2+i*1.216,"A_CLK" if n=="SD_CLK" else V3,n)
    c.col(11.24,23.11,[("100n",V3),("10u",V3)])
    for j,n in enumerate(["DV_1V2","AV_2V8","CAM_1V8","ISP_IO",V,V3,G,"A3_EN","ISP_OK","IM_INT","A3_FSYNC","FCLK","CARD_DET","X_TX","X_RX","A3_NRST"]):
        c.tp("TP"+str(j+1),-20.25+j*2.5,12.62,n,5)
    c.b["paired"]=dd5(c,-13.69,-1.95)
    for k,(x,y,a,n,dx,dy) in enumerate([(-4.77,-4.5,0,14,0.,.631),(-3.43,-5.1,0,9,0.,.63),(-2.17,-4.42,90,10,.67,0.),
        (-2.17,-3.01,90,10,.67,0.),(-2.17,4.14,90,10,.67,0.),(-2.17,2.81,90,10,.67,0.),(4.11,-1.65,0,7,0.,.605),
        (2.65,-1.65,0,6,0.,.605),(-1.09,-1.57,90,4,.91,0.),(-1.09,.02,90,4,.91,0.),(-1.09,1.58,90,4,.91,0.)]):
        c.col(x,y,[("100n",rails[[0,0,1,1,4,2,5,6,1,2,3][k]])]*n,dx=dx,dy=dy,ang=a,l=5,pkg="0201")
    for j in range(6):c.col(-20.6+j*2.516,8.27,[("4u7",z) for z in ["LP5H","LP5Q","LP5L"]],dy=1.23,pkg="0603")
    for j in range(4):c.col(-25.23+j*2.87,-16.81,[("10u",z) for z in ["DV_1V2","AV_2V8","CAM_1V8","ISP_IO"]],dy=1.62,pkg="0805")
    for j in range(4):c.pair("R","22R",-7.9,-15.51-j*1.51,["MCLK","RST_N","STROBE","XCLK_OUT"][j],"AS"+str(j))
    c.ports("U1","A350",0.,-.3,[ram[:42],rails+[n for n in spi if n not in [G,V3]]+["IM_MISO","IM_MOSI","IM_CS","IM_SCK","IM_INT","IM_INT2","A_XI","A_XO",G],
        [n for n in DATA if n not in [G,V,V3,"A3_EN","ISP_OK","XCLK_OUT"]]+["A_CLK" if n=="SD_CLK" else n for n in sd if n not in [G,V3]]+ram[42:61],
        ram[61:]+[n for n in RAW if n not in [G,"MCLK","RST_N","STROBE"]]+["AS0","AS1","AS2","AS3"]])
    return c.b

def sensor():
    c=Card("Sensor",[39.88,0.,68.75],(22.8,22.6),.78,1.54,[(i*9.3,j*9.3,.83) for i in [-1,1] for j in [-1,1]],"X")
    c.ports("U1","OV50H",0.,0.,[RAW[16:21],RAW[24:],RAW[21:24],RAW[:16][::-1]])
    c.line("JF",0.,1.27,RAW[::-1],180,5,"ZIF")
    for j in range(3):
        c.col(-5.84,-8.72+1.02*j,[("100n" if j==1 else "1u",n) for n in ["AV_2V8","DV_1V2","CAM_1V8","AV_2V8","DV_1V2","CAM_1V8","AV_2V8"]],dx=1.94,dy=0)
        c.col(-5.69,5.49+j*1.099,[("100n",n) for n in ["AV_2V8","DV_1V2","CAM_1V8","AV_2V8","DV_1V2","CAM_1V8","AV_2V8"]],dx=1.927,dy=0,l=5)
    for k in (-1,1):
        c.col(8.88*k,-5.46,[("100n",n) for n in ["AV_2V8","DV_1V2","CAM_1V8"]*4],dy=1.,l=5)
    for i,n in enumerate(["CAM_1V8","DV_1V2","AV_2V8","STROBE","RST_N","MCLK",G,"CAM_SCL","CAM_SDA"]):c.tp("TP"+str(i),-6.35+i*1.58,-7.21,n,5)
    return c.b

def light(k):
    c=Card("Eye"+("L" if k>0 else "R"),[50.3,k*33.6,74.35],(32.,32.),.83,1.61,[(0.,i*13.96,.92) for i in [-1,1]],"X")
    c.b["outline"]=[(16.*math.cos(a*math.pi/72.),16.*math.sin(a*math.pi/72.)) for a in range(144)]
    c.line("JE",0.,-9.9,EYES[::-1],180,5,"TAIL")
    c.chip("U1","LP5009",0.,0.,["VCAP",*["LED_"+i for i in "ABCDEFG"],None,None,None,None,None,G if k>0 else V,G,V,"LED_SDA","LED_SCL","LED_EN","IREF",G],l=5)
    c.pair("R","6k34",3.53,.57,"IREF",G,l=5)
    c.pair("C","1u",3.53,-.61,"VCAP",l=5)
    c.pair("C","1u",-3.62,.53,V,l=5)
    for j,(x,y) in enumerate([(0.,0.)]+[(9.3*math.cos(a*math.pi/3.),9.3*math.sin(a*math.pi/3.)) for a in range(6)]):
        c.pair("D","ICE",x,y,V,"LED_"+"ABCDEFG"[j],"3030")
    c.col(-4.,3.81,[("4u7",V),("1u",V),("100n",V)],l=5)
    c.tp("TP1",3.6,-4.72,V,5)
    c.tp("TP2",5.1,-4.72,G,5)
    return c.b

def microphone(j):
    c=Card("Mic"+str(j+1),[[22.31,27.75,92.44],[22.31,-27.75,92.44],[-31.,0.,92.44]][j],(8.9,7.4),.48,.84,orient="Z")
    c.chip("U1","T5838",-.71,.87,[SOUND[j][3],IO if j==1 else G,G,None,None,"PDM_CLK",IO],l=5)
    c.b["acoustic"]=[(0.,.87,.35)]
    c.line("JP",0.,-2.14,SOUND[j],180,5,"FT",.6)
    c.pair("C","100n",-3.37,.95,IO,G,"0402",90,5)
    c.tp("TP1",2.42,1.32,G,5)
    return c.b

def range_card():
    c=Card("UWB",[30.2,0.,82.53],(38.6,19.42),.78,1.4,[(j*17.1,-7.04,.96) for j in [-1,1]])
    table={4:"UWB_NRST",12:"UWB_TX",13:"UWB_RX",27:"UWB_RDY",1:"X32_I",2:"X32_O",3:"U1V2",7:"CORE",16:V3,17:"LX",18:G,
           28:"U1V2",29:"X38_I",30:"X38_O",31:"RX_B",32:V3,40:"TX_B"}
    def conn(t,n):
        if n.startswith("RF_") or n==G:return n
        return table.get(int(t))
    c.chip("U1","MK8000",0.,-.18,conn)
    c.xtal("Y1",-5.26,1.1,"X32_I","X32_O","32K")
    c.xtal("Y2",5.32,1.1,"X38_I","X38_O","38M4")
    c.pair("L","2u2",0.,-4.77,"LX","U1V2","L2518")
    c.col(3.51,-4.71,[("10u","U1V2"),("1u","CORE"),("100n","RX_B"),("100n","TX_B")])
    c.col(-3.51,-4.71,[("10u",V3),("1u","U1V2"),("100n","U1V2"),("100n",V3)])
    c.line("JX",0.,7.82,RANGING[::-1],0,0,"TAIL")
    c.pair("R","10k",7.31,-3.16,V3,"UWB_NRST")
    c.b["rf_geometry"]="Two by two phase centers. Hypothesis only. 16.54 x 14.54 mm, fixture calibration required."
    for i in range(4):
        x,y=[(-8.27,7.27),(-8.27,-7.27),(8.27,-7.27),(8.27,7.27)][i]
        n="RF_P"+str(3-i)
        p=c.add("AN"+str(i),"UWB",x,y,"UWB",0,0,"",provenance="UWB")
        c.pad(p,1,n,0.,0.,2.68,2.68,'round')
        c.b.setdefault("radio_holes",[]).append((x,y,.551))
        c.pair("C","DNP",x,math.copysign(4.6,y),n,G)
    return c.b

def plan():
    return {c['id']:c for c in [cpu(),isp(),sensor(),range_card(),light(1),light(-1),*[microphone(i) for i in range(3)]]}

def envelope(p,body=True):
    if body:x,y,a,b=p["u"],p["v"],p["du"]*.5,p["dv"]*.5
    else:x,y,a,b=p["x"],p["y"],p["w"]*.5,p["h"]*.5
    if not body and p["kind"] in ['acoustic','round','test']:return Point(x,y).buffer(a,quad_segs=12)
    return box(x-a,y-b,x+a,y+b)

def fit(c):
    defects=[]
    edge=border(c,.174)
    ref=lambda p:p["ref"]+("."+str(p["pin"]) if "pin" in p else "")
    for side in sorted({p["layer"] for p in c["parts"]+c["pads"]}):
        rows=[q for q in c["parts"]+c["pads"] if q["layer"]==side]
        polys=[envelope(p,'pin' not in p) for p in rows]
        tree=STRtree(polys)
        for j,q in enumerate(polys):
            p=rows[j]
            if not edge.contains(q):defects.append(('edge',ref(p)))
            for x,y,r in c["holes"]:
                if q.distance(Point(x,y))<r+.83:defects.append(("washer",ref(p),x,y))
            for a in c.get('keepout',[]):
                if p["ref"]!="ANTB" and box(*a["bounds"]).intersects(q):defects.append(("keep",ref(p)))
            for k in tree.query(q,predicate="dwithin",distance=.18):
                if k<=j:continue
                t=rows[k]
                b="pin" in p
                d="pin" in t
                if p["ref"]==t["ref"] and not (b and d):continue
                gap=.116 if d and b else (.105 if b or d else .16)
                dist=q.distance(polys[k])
                if dist<gap:defects.append((["body","mount","land"][int(b)+int(d)],ref(p),ref(t),round(dist,5)))
    return defects

def singles(c):
    count=Counter(p["net"] for p in c["pads"])
    return ['%s.%s %s'%(p["ref"],p["pin"],p["net"]) for p in c["pads"] if not p["net"].startswith("OPEN_") and count[p["net"]]==1]

def run():
    report={}
    d=plan()
    for k,c in d.items():
        issues=fit(c)
        nets=singles(c)
        print(k,len(c['parts']),len(c['pads']),len(issues),issues[:27],nets[:20])
        report[k]=dict(bodies=len(c["parts"]),lands=len(c["pads"]),defects=issues,no_peer=nets)
    (SOURCE/"placement_review.json").write_text(json.dumps(report,indent=1),encoding="utf8")
    if any(item["defects"] or item["no_peer"] for item in report.values()):raise ValueError("placement / unwired")
    (SOURCE/"head_floorplan.json").write_text(json.dumps(d,separators=(",",":")),encoding="utf8")
    return d


if __name__=="__main__":
    run()
