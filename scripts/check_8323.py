from layout_8323 import *
from pack_solver import estimate
from check_esc import signals
from shapely.geometry import Point
import hashlib,math
from copy import deepcopy

def targets(i):
    phase="UVW"[i]
    high="Q"+str(i*2+1)
    low="Q"+str(i*2+2)
    res="R"+str(20+i)
    def pins(k,nums):return [k+"."+str(v) for v in nums]
    return {phase:(["J2."+str(i+1)],pins(high,[1,2,3])+pins(low,[5,6,7,8,9])),
       "VM":(["J1.4"],pins(high,[5,6,7,8,9])),
       "GND":(["J1.1"],[res+".1"]),"R"+phase:([res+".2"],pins(low,[1,2,3]))}

def pin_check(b):
    idx={(q["ref"],q["pin"]):q["net"] for q in b["pads"]}
    bad=[]
    def pin(ref,j,n):
        if idx.get((ref,j))!=n:bad.append((ref,j,n,idx.get((ref,j))))
    for i,w in enumerate("UVW"):
        for j,k in enumerate([w,w,w,"G"+w,"VM","VM","VM","VM","VM"]):pin("Q"+str(2*i+1),j+1,k)
        for j,k in enumerate(["R"+w]*3+["L"+w]+[w]*5):pin("Q"+str(2*i+2),j+1,k)
        pin("R"+str(20+i),1,"GND")
        pin("R"+str(20+i),2,"R"+w)
        pin("J2",i+1,w)
        pin("U1",37+2*i,"H"+"ABC"[i])
        pin("U1",38+2*i,"EN")
        pin("U1",25-i,"I"+"ABC"[i])
        pin("U2",5+i,"I"+"ABC"[i])
        pin("U2",25+i,"H"+str(i+1))
    for j,w in enumerate(("FB GND CPL CPH CP VM VM GU U LU RU GND GND RV LV V GV GW W LW RW GND IC IB IA V33 GND FAULT SO DI CK CS ENABLE GND GND AVDD HA EN HB EN HC EN GND CB SW NC46 VM HOLD GND").split(),1):pin("U1",j,w)
    for ref,t in {"J1":"GND B A VM","J3":"V33 H1 H2 H3 GND","U3":"RX DIR DIR TX GND A B V33 GND","L1":"V33 SW","D1":"GND SW","R4":"FB V33","R5":"GND FB","C3":"CPL CPH","C4":"CP VM","C20":"CB SW","U2":"V33 NC2 NC3 NRST IA IB IC VS CS CK SO DI EN GND V33 GND V33 HA HB HC ENABLE DIR SWDIO SWCLK H1 H2 H3 NC28 TX RX FAULT GND GND"}.items():
        for i,w in enumerate(t.split(),1):pin(ref,i,w)
    return bad

def audit(side):
    name=OUTPUT/("foc_8323_"+side.lower()+".json")
    b=json.loads(name.read_text("utf8"))
    check(b)
    pins=pin_check(b)
    if pins:raise ValueError(pins)
    mapping=signals(b)
    datasheet=json.loads((ROOT/"reference/official/stm32g431kb.json").read_text())
    table={int(p["position"]):p["signals"][0] for p in next(k["pins"] for k in datasheet["packages"] if k["package"]=="UFQFPN32")}
    for j,port in enumerate(["PA15","PB3","PB4"]):
        if table[25+j]!=port:raise ValueError(port)
        mapping["H"+str(j+1)]=[25+j,port,"GPIO EXTI"+port[2:]]
    if len({mapping[n][-1] for n in ["H1","H2","H3"]})!=3:raise ValueError("interrupt")
    b.update(width=2*b["radius"],height=2*b["radius"])
    m=recover(b["copper"])
    if make_graph(m,b,True):raise ValueError("continuity")
    drill=min((Point(x,11.84).distance(g)-.327,l,n,x) for (l,n),g in m.items() for x,s in zip((1.98,.20,-1.94),"UVW") if l!=0 or n!=s)
    if drill[0]<.1:raise ValueError(("through post",drill))
    fault={}
    for ref,n,value in [("Q2",4,"LV"),("J1",3,"B"),("C3",1,"CPH"),("U2",26,"H3"),("U1",33,"GND")]:
        c=deepcopy(b)
        p=next(q for q in c["pads"] if q["ref"]==ref and q["pin"]==n)
        assert p["net"]!=value
        p["net"]=value
        failed=pin_check(c)
        if not failed or failed[0][:2]!=(ref,n):raise ValueError("fault "+ref)
        fault[ref]=failed[0]
    record=dict(side=side,sha256=hashlib.sha256(name.read_bytes()).hexdigest(),pins=len(b["pads"]),traces=len(b["routes"]),nets=len(set(p["net"] for p in b["pads"])),vias=len(b["vias"]),clearance_knee=drill,sensor=mapping,
         negative=fault,assumption="3-channel PWM with common INL; GPIO edge capture with distinct EXTI lines. Sequence invalid, stopped and no valid magnetic angle inhibit torque. No actual Hall component or firmware proven. Analog gain and delay not measured.",resistance={})
    for h in (.1,.075):
        vals={}
        for i,n in enumerate("UVW"):
            r={}
            for net,ends in targets(i).items():
                r[net]=estimate(b,m,net,h,ends)
            total=r[n]["milliohm"]+.5*sum(r[k]["milliohm"] for k in ["R"+n,"GND","VM"])
            print(side,h,n,round(total,2),flush=True)
            vals[n]=dict(branches=r,equivalent_mohm=total)
        record["resistance"][str(h)]=vals
    (WORK/"drive_check01"/("copper_"+side+".json")).write_text(json.dumps(record,indent=1),"utf8")
if __name__=="__main__":
    for s in sys.argv[1:] or ["Left","Right"]:audit(s)
