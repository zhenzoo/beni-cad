import sys
import json
from pathlib import Path
from head_floorplan import Card,quad,G,fit,singles
import head_route as rt
import head_copper as cu
import head_process as proc
import head_laminate as lam
import card_art as art

V="YAW_3V3"
B="PACK"
RAW=rt.SOURCE/"yaw_floorplan.json"
MOUNT=[(u,v,.9) for u in [-12.76,12.76] for v in [-16.86,3.86]]
PARTS={"PW20":"MSP430G2353IPW20 PW0020A","RHH36":"DRV8313RHHR RHH0036A","RDN11":"TPSM365R6V3RDNR RDN0011A","VSON":"THVD1450DRBR DRB0008F"}
ART={"U1":["TI","G2353"],"U2":["TI","DRV8313"],"U3":["TI","1450"],"U4":["TI","365R6"]}
def chip(c,r,t,u,v,size,ang,l,lands,pins,nets,thermal=()):
    names=pins.split()
    p=c.add(r,t,u,v,size,ang,l,ART[r][-1],source=PARTS[t])
    for i,(name,net,geom) in enumerate(zip(names,nets,lands,strict=True),1):
        c.pad(p,i,net,*geom,kind="thermal" if i in thermal else "land",func=name)
    return p

def controller(c):
    x,y=.13,3.45
    fn="DVCC P1.0/A0 P1.1/UCA0RXD P1.2/UCA0TXD P1.3/A3 P1.4 P1.5 P2.0 P2.1/TA1.1 P2.2/TA1.1 P2.3 P2.4/TA1.2 P2.5 P1.6 P1.7 RST TEST P2.7 P2.6 DVSS"
    signals=[V,"COMP","RXH","TXH","ADC_I","TRIP_N","HALL_C","EN1","IN1","IN2","EN2","IN3","EN3","DIRH","AWAKE","RESET_N","TEST","HALL_B","HALL_A",G]
    chip(c,"U1","PW20",x,y,(4.4,6.5,1.2),0,5,quad(10,0,2.9,0,.65,1.5,.45),fn,signals)
    c.pair("C","100n",2.83,7.55,V,l=5)
    c.pair("C","4u7",.53,7.64,V,pkg="0603",l=5)
    for j,(n,net) in enumerate([("47k","RESET_N"),("10k","TRIP_N"),("100k",B)]):
        c.pair("R",n,-4.92 if j==0 else 5.04,4.3 if j==0 else 2.87+j*1.11,net,"ADC_VM" if j==2 else V,ang=0,l=5)
    c.pair("R","10k",5.04,6.18,"ADC_VM",G,l=5)
    c.pair("C","100n",5.04,7.26,"ADC_VM",l=5)
    c.tp("TP7",7.18,7.04,"ADC_VM",l=5)
    c.pair("R","10k",7.18,5.59,"COMP",V,l=5)
    c.pair("R","100R",5.04,1.77,"SHUNT","ADC_I",l=5)
    c.pair("C","4n7",5.04,.67,"ADC_I",l=5)
    c.pair("C","1n",-4.92,5.43,"RESET_N",l=5)
    c.pair("R","47k",-4.92,3.17,"AWAKE",G,l=5)
    for i,n in enumerate(["TEST","RESET_N",G,V,"TRIP_N"]):
        c.tp("TP"+str(i+1),-7.43+i*1.7,9.33,n,l=5,d=1.02)

def bridge(c):
    x,y=-10.37,-2.86
    fn="EN1 IN1 GND NC CPL CPH VCP NC VM OUT1 PGND1 PGND2 OUT2 NC OUT3 PGND3 GND RSVD VM GND COMPP COMPN GND GND V3P3 nRESET nSLEEP nFAULT nCOMPO GND GND GND EN3 IN3 EN2 IN2 EP"
    nets=["EN1","IN1",G,None,"CPL","CPH","VCP",None,B,"PH_A","SHUNT","SHUNT","PH_B",None,"PH_C","SHUNT",G,None,B,G,"SHUNT","VREF",G,G,"V3P3","AWAKE","AWAKE","TRIP_N","COMP",G,G,G,"EN3","IN3","EN2","IN2",G]
    chip(c,"U2","RHH36",x,y,(6.,6.,1.),0,0,quad(9,9,2.825,2.825,.5,.75,.24)+[(0,0,4.4,4.4)],fn,nets,(37,))
    c.pair("C","10n/50V",-14.47,-3.13,"CPL","CPH","0402",270)
    c.pair("C","100n/16V",-14.47,-5.12,"VCP",B,"0402",270)
    c.pair("C","100n/50V",-13.51,-6.87,B,G,"0603")
    c.pair("C","100n/50V",-5.86,-5.48,B,G,"0603")
    c.pair("C","470n/10V",-6.02,-.99,"V3P3")
    c.pair("R","200k",-4.93,-3.01,"VREF",V)
    c.pair("R","10k",-4.93,-3.98,"VREF")
    c.pair("R","0R10 0.5W",-10.04,-7.46,"SHUNT",G,"1206",0,0,"R15")
    for i in range(3):c.pair("C","22u/35V",-13.77,-8.63-1.76*i,B,G,"0805")
    c.pair("C","10u/35V",-9.73,-10.43,B,G,"1206")
    c.pair("C","100n/50V",-6.26,-6.9,B,G,"0603")

def communication(c):
    x,y=-6.27,13.12
    chip(c,"U3","VSON",x,y,(3.,3.,.91),0,5,quad(4,0,1.4,0,.65,.60,.30)+[(0,0,1.6,2.4)],"R nRE DE D GND A B VCC EP",
         ["RXH","DIRH","DIRH","TXH",G,"RS_H_A","RS_H_B",V,G],(9,))
    c.pair("R","120R",-9.05,12.83,"RS_H_A","RS_H_B","0402",90,5)
    c.pair("R","10k",-3.75,13.12,"DIRH",G,"0402",90,5)
    c.pair("C","100n",-6.56,15.36,V,G,l=5)
    c.line("JG",-10.913,14.6665,["RS_H_A","RS_H_B",G,B],270,5,"WIRE",1.563)
    c.line("JP",-3.47,-12.45,["PH_A","PH_B","PH_C"],0,0,"WIRE",1.28)
    c.line("JH",-3.47,-9.65,["HALL_A","HALL_B","HALL_C",V,G],0,0,"WIRE",1.12)
    c.line("JV",3.47,-11.14,[B,G],0,0,"WIRE",1.72)

def regulator(c):
    x,y=9.2,12.
    lands=[(-1.375,1.963,1.125,.375),(-1.4,1.15,1.1,.25),(-1.4,.65,1.1,.25),(-1.2,-1.,1.5,2.05),(1.2,-1.,1.5,2.05),(1.4,.65,1.1,.25),(1.4,1.15,1.1,.25),(1.375,1.963,1.125,.375),(.5,2.05,.25,.80),(0,1.675,.3,1.55),(-.5,2.05,.25,.8)]
    chip(c,"U4","RDN11",x,y,(3.5,4.5,2.1),0,0,lands,"PGOOD EN VIN VOUT SW SW BOOT VCC BIAS GND MODE/SYNC",["PG3",B,B,V,None,None,None,"AUX",V,G,G],(4,5))
    for a,p in zip([-1,1],c.b["pads"][-8:-6]):
        ends=sorted([x+2.05*a,x+1.55*a])
        p["notches"]=[[ends[0],y-w-.125,ends[1],y-w+.125] for w in [.05,.55,1.05,1.55,2.05]]
    c.pair("R","10k",5.48,14.26,"PG3",V)
    c.tp("TP6",3.78,14.26,"PG3")
    c.pair("C","2u2/50V",5.29,11.48,B,G,"0805")
    c.pair("C","100n/50V",5.68,12.97,B,G,"0603")
    for i in [-1,1]:c.pair("C","22u/10V",7.52+i*1.05,8.06,V,G,"0805",270)
    c.pair("C","1u",10.97,15.55,"AUX",G,"0603")

def floorplan():
    c=Card("Yaw",(-6.5,0.,31.35),(32.,38.8),1.,1.65,MOUNT)
    c.b.update(rationale="Design candidate in measured neck cavity. TI TIDA-00827 principle, not Beni netlist. No proof of PCB supplier, BOM or stack.")
    for f in [controller,bridge,communication,regulator]:f(c)
    return c.b

def publish(b,artwork):
    summary=proc.extract(b)
    summary["open_control"]=proc.trial(b)
    print(summary,flush=True)
    k=b["id"]
    if summary["aperture_review"]:raise ValueError(summary["aperture_review"])
    (proc.ASSEMBLY/(k+".json")).write_text(json.dumps(b,ensure_ascii=False,separators=(",",":")),"utf8")
    lam.build(k)
    art.mask(b,0)
    art.mask(b,len(b["layers"])-1)
    for p in b["parts"]:
        if p["ref"] in artwork:art.device(k,p,artwork[p["ref"]])
    (rt.OUT/(k+".build.json")).write_text(json.dumps(summary,ensure_ascii=False,indent=2),"utf8")

def main():
    b=floorplan()
    err=fit(b)+singles(b)
    if err:raise ValueError(err)
    print(len(b["parts"]),"parts",len(b["pads"]),"connections",flush=True)
    proc.RECORDS.update(PARTS)
    rt.RAW=proc.RAW=RAW
    rt.CAP.update(SHUNT=1.23,PH_A=.94,PH_B=.94,PH_C=.94,YAW_3V3=.52)
    RAW.write_text(json.dumps({"Yaw":b},ensure_ascii=False,indent=1),"utf8")
    b=rt.run("Yaw","--refresh" in sys.argv)
    from yaw_return import reinforce,pour
    reinforce(b)
    if cu.review(b) is None:raise ValueError("copper")
    pour(b)
    publish(b,ART)

if __name__=="__main__":main()
