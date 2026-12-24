from drive_fit import WORK
from assembly_sources import *
from assembled_boards import boards
from flow_timing import read_cards
from pin_routing import validate
from shapely.geometry import Polygon,Point
from copy import deepcopy
from itertools import combinations
import math,sys

LANDS=[
    ("EyeCamL","FT","Pair","JL",16,{}),
    ("EyeCamR","FT","Pair","JR",16,{}),
    ("Pair","FV","bc2","JF1",20,{}),
    ("IMU","FI","bc2","JF2",12,{}),
    ("Charge","JF","bc2","JC",16,{}),
    ("CPU","JFAN","Fan","W1",4,{"HEAD_5V":"5V"}),
    ("gauge_4s","J1","bc2","JB",9,{"PLUS":"PACK","MINUS":"GND","SCL":"BAT_SCL","SDA":"BAT_SDA"}),
    ("bc2","JGIM","Yaw","JG",4,{})]
def read():
    cards,hashes=read_cards()
    folder=ROOT/"cad/mfg_parts"
    for f in [*sorted((folder/"interfaces").glob("*.json")),folder/"gauge_4s.json",folder/"foc_knee_left.json",folder/"foc_knee_right.json"]:
        code=f.stem
        cards[code]=get(f)
        hashes[code]=sha(f)
    return cards,hashes
def terminals(c):
    index={}
    for name,d in c.items():
        for p in d["pads"]:
            key=name+"."+p["ref"]+"."+str(p["pin"])
            if key in index:raise ValueError(("duplicate",key))
            index[key]=p["net"]
    return index
def netcheck(q):
    links={}
    checks={}
    def require(net,*nodes):
        for k in nodes:
            if k not in q:raise KeyError(k)
            if q[k]!=net:raise ValueError((k,q[k],net))
            checks[k]=net
    def match(a,b,aliases):
        if not a in q or not b in q:raise KeyError(a if a not in q else b)
        if aliases.get(q[a],q[a])!=q[b]:raise ValueError((a,q[a],b,q[b]))
        links[a+" > "+b]=[q[a],q[b]]
    def cross(male,female,n,aliases):
        ids={str(t) for t in range(1,n+1)}
        for k in (male,female):
            found={a[len(k)+1:] for a in q if a.startswith(k+".") and a[len(k)+1:].isdigit()}
            if found!=ids:raise KeyError(k+" "+str(found^ids))
        for i in range(1,n+1):match(male+"."+str(i),female+"."+str(i),aliases)
    for a,b,c,d,n,m in LANDS:cross(a+"."+b,c+"."+d,n,m)
    for i,k in enumerate("A1 A4 A5 A6 A7 A8 A9 A12 B12 B9 B8 B7 B6 B5 B4 B1".split()):
        match("Charge.J1."+k,"Charge.JF."+str(i+1),{})
    for name,pin,net in [("U1",1,"IMU_MISO"),("U1",4,"IMU_IRQ"),("U1",12,"IMU_SS"),("U1",13,"IMU_CLK"),("U1",14,"IMU_MOSI")]:
        require(net,"IMU."+name+"."+str(pin))
    for i,net in enumerate(["5V","GND","TACH","PWM"]):require(net,"Fan.W1."+str(i+1),"Fan.UF."+str(i+1))
    require("COIL_A","Fan.T1.1","Fan.UF.7")
    require("COIL_B","Fan.T1.2","Fan.UF.5")
    for n,voltage in enumerate(["AVDD","DOVDD","DVDD"],1):
        reg="Pair.U"+str(n)+"."
        for j,net in enumerate([voltage,"GND","EN","3V3","GND"],1):require(net,reg+str(j))
    for side in ("L","R"):
        name="EyeCam"+side+".S1."
        for k,n in [("C6","GND" if side=="L" else "DOVDD"),("G4",side+"C+"),("H3",side+"C-"),("F3",side+"D+"),("G2",side+"D-"),("D1","XCLK"),("B3","VSYNC"),("B7","RESET"),("C2","I2C_D"),("D3","I2C_C")]:require(n,name+k)
        label="left" if side=="L" else "right"
        for port in ("HIP","KNEE"):
            sub=("foc_8323_" if port=="HIP" else "foc_knee_")+label
            for a,b,n in [(1,3,"A"),(2,2,"B"),(3,1,"GND"),(4,4,"VM")]:
                wire="RS_"+side+"_"+n if n in ("A","B") else "PACK" if n=="VM" else n
                left="bc2.J"+side+"_"+port+"."+str(a)
                right=sub+".J1."+str(b)
                require(wire,left)
                require(n,right)
                match(left,right,{wire:n})
                if port=="KNEE":match(right,"foc_8323_"+label+".J1."+str(b),{})
            for p,n in enumerate("UVW"):
                require(n,sub+".J2."+str(p+1))
            for p,n in [(6,"A"),(7,"B")]:require(n,sub+".U3."+str(p))
    for net in ["XCLK","VSYNC","RESET","EN","I2C_D","I2C_C","IMU_CLK","IMU_MISO","IMU_MOSI","IMU_IRQ","IMU_SS"]+[k+h+t for k in "LR" for h in "DC" for t in "+-"]:
        for prefix in ["bc2.JX.","CPU.JB.","CPU.U1.","bc2.JF2." if net.startswith("IMU") else "bc2.JF1."]:
            p=[k for k,v in q.items() if k.startswith(prefix) and v==net]
            if not p:raise ValueError(("missing chain",prefix,net))
            require(net,*p)
    return links,checks

def trial(cards):
    pins=terminals(cards)
    links,checked=netcheck(pins)
    faults={}
    for case,a,b in [("reversed_csi","Pair.JR.5","Pair.JR.6"),("shorted_address","EyeCamR.S1.C6","EyeCamL.S1.C6"),("missing_miso","IMU.U1.1",None),("cc_pair","Charge.J1.A5","Charge.J1.B5"),("swapped_fan","Fan.W1.1","Fan.W1.2"),("battery_polarity","gauge_4s.J1.1","gauge_4s.J1.9"),("knee_polarity","foc_knee_left.J1.2","foc_knee_left.J1.3")]:
        p=pins.copy()
        if b:p[a]=p[b]
        else:del p[a]
        if p==pins:raise ValueError("no change")
        try:netcheck(p)
        except (ValueError,KeyError) as e:
            if a not in str(e):raise
            faults[case]=str(e)
        else:raise ValueError("missed "+case)
    print("links",len(links),"terminals",len(checked),"rejected",len(faults),flush=True)
    return dict(links=links,checked=checked,negative=faults)

def drives(index,table):
    result={}
    for side in ("Left","Right"):
        k="Knee_ESC_Substrate_"+side
        b=table[k]
        issues,edge=validate(dict(parts=[t for _,t in index.values()],pcbs=dict(boards=table)),side)
        if issues or len(edge)!=21:raise ValueError((side,issues))
        ph={}
        post=index["Knee_Phase_Posts_"+side][1]
        bore=post["detail"]["bore_mm"]*.5
        for n,xy in zip("UVW",b["plated_feedthrough"]):
            q=Point(*xy)
            copper=[Polygon(g["boundary"],g["cutouts"]) for g in b["copper"] if g["layer"]==0 and g["net"]==n]
            land,=[g for g in copper if g.contains(q)]
            limit=land.boundary.distance(q)-bore
            clearance=min(Polygon(g["boundary"],g["cutouts"]).distance(q)-bore for g in b["copper"] if g["net"]!=n)
            if min(limit,clearance)<.09:raise ValueError((k,n,limit,clearance))
            ph[n]=dict(bore_diameter=2*bore,annular_min=limit,other_net=clearance,projected=dict(edge)["Knee_Phase_"+n])
        apertures=index["Knee_ESC_Mask_"+side][1]["detail"]["spindle_feed_windows_mm"]
        plated=index["Knee_Transfer_Vias_"+side][1]["detail"]["taps"]
        if b["spindle_feed"]!=plated:raise ValueError("via record")
        for n,p in plated.items():
            if apertures[n]!=p["via"]:raise ValueError((n,"aperture"))
        neg=deepcopy(b)
        neg["spindle_feed"]["A"]["via"]=[-8.2,9.3]
        miss,_=validate(dict(parts=[t for _,t in index.values()],pcbs=dict(boards=dict(table,**{k:neg}))),side)
        if "L6 tap A" not in miss or "swapped via A" not in miss:raise ValueError(miss)
        result[side]=dict(termination_clearance_mm=edge,phase_feedthrough_mm=ph,former_tap=miss)
    return result
def audit():
    cards,hashes=read()
    result=trial(cards)
    index,d,_=installed()
    info=boards(d)
    copper=get(AS_BUILT/"copper_audit.json")
    if copper["assembly"]!={k:t["sha256"] for k,t in d.items()}:raise ValueError("not current")
    result.update(boards=hashes,installation=copper["assembly"],drive=drives(index,info),limits=["Terminal order of the designed harness. Pin numbering and hidden joints not evidenced by factory schematics.","BMI270 FSYNC reserved at harness landing only. Sensor sync signal VSYNC belongs to the two optical modules.","Power and signal integrity, contact pressure, part tolerances, electromagnetic compatibility and OEM firmware are unmeasured."])
    dump(AS_BUILT/"interfaces.json",result)
if __name__=="__main__":
    if "--logical" in sys.argv:trial(read()[0])
    else:audit()
