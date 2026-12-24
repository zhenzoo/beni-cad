from layout_esc import ROOT,WORK,OUTPUT,check,board as base,generate
from laminate import network,make_graph,serialize,recover,shapes,Point
from shapely.ops import unary_union
import json,sys
from shapely.geometry import box,LineString

SIDE="Left"
POWER=["U","V","W","VM","RU","RV","RW","GND"]
PHASES=["U","V","W"]
def artwork(hand):
    b=base()
    b["parts"]=[]
    b["pads"]=[p for p in b["pads"] if p["ref"] in ("J1","J2")]
    b["sources"]=["TI SLVSDJ3D 6.8 and RGZ0048A","TI SLPS489A 7.2","ST DS12589 UFQFPN32","TI SLLSEY3E","Open-INEB serial interface and addresses"]
    b["layout"]="DRV8323RS + 6 x CSD17575Q3. One-sided 6-layer alternative to the 8316R. DC and phase currents differ. Not factory artwork."
    b["side"]=hand
    sign=1 if hand=="Left" else -1
    def body(ref,label,pkg,x,y,w,h,t,a=0):
        b["parts"].append(dict(ref=ref,label=label,pkg=pkg,u=x,v=y,du=w,dv=h,height=t,angle=a))
    def put(ref,i,net,x,y,w,h,kind="land"):
        b["pads"].append(dict(ref=ref,pin=i,net=net,x=round(x,5),y=round(y,5),w=w,h=h,kind=kind))
    def quad(ref,label,pkg,x,y,w,h,t,v,hz,ep,loc,z,pins):
        body(ref,label,pkg,x,y,w,h,t,0 if z>0 else 180)
        i=0
        for (u,d),n in zip([(-1,0),(0,-1),(1,0),(0,1)],[v,hz,v,hz]):
            for j in range(n):
                r=(j-(n-1)*.5)*loc[-1]
                put(ref,i+1,pins[i],x+sign*z*(u*loc[0]-d*r),y+z*(d*loc[1]+u*r),*((loc[2],loc[3]) if u else (loc[3],loc[2])))
                i+=1
        if len(pins)!=i:raise ValueError(ref)
        put(ref,i+1,"GND",x,y,*ep,"thermal")
    quad("U1","DRV8323RS","RGZ0048A",0.,-4.057,7.,7.,1.,12,12,(5.15,5.15),(3.4,3.4,.60,.24,.50),-1,
        "FB GND CPL CPH CP VM VM GU U LU RU GND GND RV LV V GV GW W LW RW GND IC IB IA V33 GND FAULT SO DI CK CS ENABLE GND GND AVDD HA EN HB EN HC EN GND CB SW NC46 VM HOLD".split())
    quad("U2","STM32G431KBU","UFQFPN32",-7.889,-3.525,5,5,.55,8,8,(3.45,3.45),(2.4,2.4,.78,.26,.5),1,
        "V33 NC2 NC3 NRST IA IB IC VS CS CK SO DI EN GND V33 GND V33 HA HB HC ENABLE DIR SWDIO SWCLK H1 H2 H3 NC28 TX RX FAULT GND".split())
    quad("U3","THVD1450","DRB0008F",-5.646,-10.083,3.,3.,.91,4,0,(1.6,2.4),(1.40,0,.6,.3,.65),1,"RX DIR DIR TX GND A B V33".split())
    def mos(ref,x,y,source,gate,drain):
        body(ref,"CSD17575Q3","SON 3.3",x,y,3.3,3.3,1.07)
        for i in range(4):
            xx=x+sign*(i-1.5)*.65
            put(ref,i+1,source if i<3 else gate,xx,y-1.435,.5,.63)
            put(ref,8-i,drain,xx,y+1.546,.5,.408)
        put(ref,9,drain,x,y+.277,2.45,1.88,"thermal")
    dims={"0402":(1.,.5,.48,.5,.53,.54),"0603":(1.6,.8,.77,.775,.80,.88),
       "0805":(2.,1.25,.99,.925,.9,1.34),"1206":(3.2,1.6,1.29,1.465,1.,1.63),
       "L30":(3.,3.,1.43,1.21,1.,2.62),"1206S":(3.2,1.6,.59,1.299,1.06,1.68),
       "SOD323":(1.85,1.2,.98,1.11,.743,.961)}
    def smd(ref,label,pkg,x,y,n,p,rot=False):
        a,h,t,r,w,d=dims[pkg]
        body(ref,label,pkg,x,y,h if rot else a,a if rot else h,t,90 if rot else 0)
        for j,net in enumerate([n,p]):
            xx=(2*j-1)*r
            put(ref,j+1,net,x+(0 if rot else xx),y+(xx if rot else 0),d if rot else w,w if rot else d)
    for i,k in enumerate(PHASES):
        x=(1-i)*4.12
        mos("Q"+str(2*i+1),x,7.656,k,"G"+k,"VM")
        mos("Q"+str(2*i+2),x,3.855,"R"+k,"L"+k,k)
        smd("R"+str(20+i),"2 mΩ","1206S",x,1.02,"GND","R"+k)
    smd("L1","22 µH","L30",5.994,-8.13,"V33","SW")
    smd("D1","40 V 1 A","SOD323",5.872,-5.531,"GND","SW")
    smd("C1","22 µF 10 V","1206",4.931,-11.15,"GND","V33")
    smd("C3","47 nF 50 V","0603",4.66,-1.693,"CPL","CPH",True)
    smd("C4","1 µF 16 V","0603",6.174,-2.801,"CP","VM",True)
    smd("C2","1 µF 10 V","0402",-4.65,-3.883,"GND","AVDD",True)
    smd("C11","10 µF 35 V","1206",9.572,2.555,"VM","GND",True)
    smd("C19","10 µF 35 V","1206",-9.532,2.563,"VM","GND",True)
    smd("C20","100 nF 16 V","0402",3.366,-8.47,"CB","SW",True)
    smd("C12","1 µF 35 V","0603",2.254,-9.259,"GND","VM",True)
    smd("R4","33.2 kΩ","0402",4.596,-4.383,"FB","V33")
    smd("R5","10 kΩ","0402",4.665,-3.435,"GND","FB")
    for j in range(6):
        smd("C"+str(j+5),"100 nF 50 V","0603",(1 if j<3 else -1)*(6.854+1.127*(j%3)),7.715,"VM","GND",True)
    smd("C21","1 µF 35 V","0603",7.495,-2.631,"VM","GND",True)
    smd("C13","100 nF","0402",-11.713,.282,"GND","V33")
    smd("C14","100 nF","0402",-8.959,-6.978,"GND","V33")
    smd("C15","1 µF","0402",-6.992,-6.972,"GND","V33")
    smd("C16","4.7 µF","0603",-11.49,-1.937,"V33","GND",True)
    smd("C17","100 nF","0402",-5.615,-7.00,"GND","V33",True)
    smd("C18","100 nF","0402",-11.49,-4.284,"NRST","GND",True)
    smd("R1","5.1 kΩ","0402",-4.626,-2.021,"FAULT","V33",True)
    smd("R2","5.1 kΩ","0402",-5.37,-.273,"SO","V33")
    smd("R3","10 kΩ","0402",-7.182,.156,"ENABLE","GND")
    smd("R6","10 kΩ","0402",-8.132,-9.213,"DIR","GND",True)
    smd("R7","120 Ω","0603",-2.53,-10.78,"A","B",True)
    smd("R8","10 kΩ","0402",-1.404,-8.68,"EN","GND")
    smd("R9","5.1 kΩ","0402",-12.76,-2.958,"CS","V33",True)
    smd("R10","10 kΩ","0402",-8.092,3.111,"VM","VS",True)
    smd("R11","1.8 kΩ","0402",-7.052,3.111,"GND","VS",True)
    smd("C22","10 nF","0402",-6.303,3.111,"VS","GND",True)
    smd("C23","100 nF","0402",-4.615,-5.563,"V33","GND",True)
    for j,net in enumerate(("V33","H1","H2","H3","GND")):
        put("J3",j+1,net,10.498+j*.779,-.482,.544,1.36,"sensor")
    for j,net in enumerate(("V33","SWCLK","GND","SWDIO","NRST")):
        put("TP",j+1,net,8.48+j*.898,-5.321,.66,.95,"test")
    return b

def copper(b):
    m=network(b)
    margin=Point(0,0).buffer(b["radius"]-.239,quad_segs=64)
    for net in POWER+["SW","V33"]:
        for layer in sorted(set(k[0] for k in m if k[1]==net)):
            landing=m[layer,net]
            clearance=unary_union([p for (l,n),p in m.items() if l==layer and n!=net]).buffer(.143,quad_segs=3)
            extent=margin.difference(clearance)
            if layer:
                extent=extent.difference(unary_union([Point(x,11.84).buffer(.479) for x in (1.98,.20,-1.94)]))
            hull=landing.buffer(1.421 if net in POWER else .219,quad_segs=3).intersection(extent)
            for fill in shapes(hull):
                if landing.intersects(fill):landing=landing.union(fill)
            m[layer,net]=landing
    b["copper"]=serialize(m)
    fault=make_graph(recover(b['copper']),b)
    if fault:raise ValueError(fault[:8])
    return b
def run(side):
    b=artwork(side)
    check(b)
    priority="U V W RU RV RW VM GND GU GV GW LU LV LW SW CPL CPH CP V33 AVDD A B SWDIO SWCLK".split()
    attempts=[]
    for trial in range(21):
        try:generate(b,priority)
        except ArithmeticError as e:
            missed=list(dict.fromkeys(e.args[1]))
            attempts.append(missed)
            prior=[k for k in priority if k not in missed]
            at=(1,0,4,7,9,13,15)[trial%7]
            priority=prior[:at]+missed+prior[at:]
        else:break
    else:raise ValueError(attempts)
    b["retry"]=attempts
    copper(b)
    from esc_return import spread
    spread(b)
    dest=OUTPUT/("foc_8323_"+side.lower()+".json")
    dest.write_text(json.dumps(b,separators=(",",":"),ensure_ascii=False),"utf8")
    print(dest,len(b["copper"]))
if __name__=="__main__":
    for side in sys.argv[1:] or ["Left","Right"]:run(side)
