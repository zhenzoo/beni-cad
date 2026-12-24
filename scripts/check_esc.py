import sys
from pathlib import Path
import json
import math
from copy import deepcopy
from layout_esc import DATA,WORK,ROOT,check
from laminate import recover,make_graph
import z3 as z


def pin_check(pads):
    d={(p["ref"],p["pin"]):p["net"] for p in pads}
    errors=[]
    def eq(net,**refs):
        for k,s in refs.items():
            for pin in (s if isinstance(s,tuple) else (s,)):
                if d.get((k,pin))!=net:errors.append((k,pin,net,d.get((k,pin))))
    eq("GND",U1=(2,4,12,15,18,26,41),U2=(14,16,32,33),U3=(5,9),J1=1,C1=1,C2=1,R5=1,R6=2,R8=2)
    eq("VM",U1=(9,10,11),J1=4,C4=2,C11=1,C19=1,R4=2,R10=1)
    eq("SW",U1=5,L1=1)
    eq("CPH",U1=7,C3=2)
    eq("CPL",U1=6,C3=1)
    eq("CP",U1=8,C4=1)
    eq("V33",U1=3,U2=(1,15,17),U3=8,L1=2,C1=2,C13=1,C14=2,C15=2,C16=1,C17=2,R2=2,R9=2)
    eq("AVDD",U1=(25,37),C2=2,C12=2,R1=2,R3=2)
    eq("WAKE",U1=23,R4=1,R5=2)
    eq("VS",U2=8,R10=2,R11=2,C22=2)
    eq("FAULT",U1=22,U2=31,R1=1)
    eq("DIS",U1=21,U2=21,R3=1)
    eq("EN",U1=(28,30,32),U2=13,R8=1)
    eq("CS",U1=36,U2=9,R9=1)
    eq("CK",U1=35,U2=10)
    eq("DI",U1=34,U2=12)
    eq("SO",U1=33,U2=11,R2=1)
    eq("A",U3=6,J1=3,R7=1)
    eq("B",U3=7,J1=2,R7=2)
    eq("DIR",U3=(2,3),U2=22,R6=1)
    eq("RX",U3=1,U2=30)
    eq("TX",U3=4,U2=29)
    for i,net in enumerate("UVW"):
        eq(net,U1=(13+i*3,14+i*3),J2=i+1)
        eq("H"+"ABC"[i],U1=27+i*2,U2=18+i)
        eq("I"+"ABC"[i],U1=40-i,U2=5+i)
    for k in range(5,11):
        eq("VM",**{"C"+str(k):1})
        eq("GND",**{"C"+str(k):2})
    return errors


def signals(b):
    chip=json.loads((ROOT/"reference/official/stm32g431kb.json").read_text())
    pins=next(t["pins"] for t in chip["packages"] if t["package"]=="UFQFPN32")
    padmap={int(q["position"]):q["signals"][0] for q in pins}
    fw=["ADC1.IN1","ADC1.IN2","ADC1.IN3","ADC1.IN4","SPI1.NSS","SPI1.SCK","SPI1.MISO","SPI1.MOSI",
        "TIM1.CH1","TIM1.CH2","TIM1.CH3","USART1.DE","USART1.TX","USART1.RX","TIM1.BKIN"]
    per={p["name"]:{(k["pin"],k["signal"]) for k in p.get("pins",[])} for p in chip["cores"][0]["peripherals"]}
    out={}
    for pin,signal in zip((5,6,7,8,9,10,11,12,18,19,20,22,29,30,31),fw,strict=True):
        proto,s=signal.split(".")
        if (padmap[pin],s) not in per[proto]:raise ValueError(("timer pin",pin,signal))
        q=next(i for i in b["pads"] if i["ref"]=="U2" and i["pin"]==pin)
        out[q["net"]]=[pin,padmap[pin],signal]
    return out


def spi(addr,value,rd=0):
    word=(rd<<15)|(addr<<9)|value
    return word|((word.bit_count()&1)<<8)


def query(boot=1300000,half=250,mode=2,guard=22000,bad_parity=False,reset=True):
    ns,dh,skew,dl,tx,vbus,ip,up,low=z.Reals("wake clock skew sdo tx bus leak up low")
    status=z.Solver()
    status.add(ns>=0,ns<=1000000,dh>=half-4,dh<=half+4,skew>=-8,skew<=8,dl>=0,dl<=25,tx>=0,tx<=14000)
    status.add(vbus>=11.2,vbus<=16.8,ip>=0,ip<=.030,up>=11.88,up<=12.12,low>=4.653,low<=4.747)
    on=(vbus-ip*up)*low/(low+up)
    words=[spi(3,3),spi(4,0x60|(mode<<1)),spi(4,0,1),spi(3,6)]
    if bad_parity:words[1]^=256
    readback=0x64
    edges=32*dh
    end=boot+4*(edges+500+120+120)
    pwm=z.Real("pwm")
    status.add(pwm>=1350000,pwm<=1370000)
    timeline=z.And(on>=1.6,on<=5.5,boot>=ns,boot>=1000000,dh>=50,2*dh>=100,dh-skew>=25,
        dh+skew>=25,dh-skew-dl>=25,120-skew>=25,500+skew>=300,guard>tx,pwm>end,
        reset,all(w.bit_count()%2==0 for w in words),((words[1]&255)==readback),((words[0]&7)==3),
        ((words[3]&7)==6))
    status.add(z.Not(timeline))
    verdict=status.check()
    return dict(violation_query=str(verdict),example=str(status.model()) if verdict==z.sat else None,
          frames=[f"{word:04x}" for word in words],release_after_ns=boot,half_ns=half,turnaround_ns=guard)


def control(b):
    check(b)
    errors=pin_check(b["pads"])
    m=recover(b["copper"])
    neterr=make_graph(m,b)
    if errors or neterr:raise ValueError((errors,neterr))
    negatives={}
    for name,ref,pin,new in (("bridge","U1",14,"GND"),("tx_rx","U2",29,"RX"),("pump","C3",1,"CPH"),
            ("bus","J1",1,"VM"),("wrong_phase","J2",3,"V"),("missing_bypass","C5",1,None)):
        x=deepcopy(b['pads'])
        row=next(t for t in x if t["ref"]==ref and t["pin"]==pin)
        if new is None:x.remove(row)
        else:row["net"]=new
        proof=pin_check(x)
        if not proof or proof[0][:2]!=(ref,pin):raise ValueError(proof)
        negatives[name]=proof[0]
    from shapely.geometry import box
    c=m.copy()
    c[0,"V"]=c[0,"V"].difference(box(-6,8.31,5,8.71))
    cuts=make_graph(c,b)
    if not any(i[0:2]==("open","V") and "J2.2" in i[2] for i in cuts):raise ValueError(cuts)
    negatives["cutV"]=cuts
    c=m.copy()
    c[0,"GND"]=c[0,"GND"].union(box(-.7,10.6,1.3,12.1))
    cross=make_graph(c,b)
    if not any(i[0]=="clearance" and (0,"V") in i[1:3] for i in cross):raise ValueError(cross)
    negatives["cup_short"]=cross
    t=query()
    nt=[query(**d) for d in [dict(boot=500000),dict(half=47),dict(mode=0),dict(guard=600),dict(bad_parity=True),dict(reset=False)]]
    if t["violation_query"]!="unsat" or not all(k["violation_query"]=="sat" for k in nt):raise ValueError((t,nt))
    return dict(evidence="SLVSF16B SPI Mode 1 2 MHz, V33 nominal, 11.2–16.8 V, 3 Mbps UART, hypothetical PHY and firmware",
        rails=["VM","AVDD","V33"],st_pins=signals(b),pads=len(b['pads']),vias=len(b['vias']),nets=len(set(q['net'] for q in b["pads"])),
        routed_layers=sorted(set(q["layer"]+1 for q in b["copper"])),timing=t,other_timings=nt,controls=negatives,
        limits=["dc bias and startup measured on hardware unavailable","PWM inhibited until validated command, rail good, nFAULT high and register readback",
                "No measurement of original firmware jitter, electromagnetic coupling, motor flux, PCB thermal rise or data parity on a factory unit"])


if __name__=="__main__":
    b=json.loads(DATA.read_text(encoding="utf8"))
    out=control(b)
    if len(sys.argv)>1:
        path=WORK/sys.argv[1]
        obj=json.loads((path/"assembly.json").read_text(encoding="utf8"))
        out["cad"]=obj["sha256"]
        hw={q['id']:q for q in obj["parts"]}
        boards={}
        for k,t in obj["pcbs"]["boards"].items():
            if "_ESC_" not in k:continue
            if k.startswith("Knee") and t.get("plated_feedthrough"):
                import shapely as geom
                polygons=recover(b["copper"])
                for phase,point in zip("UVW",t["plated_feedthrough"],strict=True):
                    stop=geom.Point(*point)
                    if not polygons[0,phase].covers(stop):raise ValueError(phase)
                    if any(g.distance(stop)<.426 for (l,n),g in polygons.items() if n!=phase):raise ValueError(("Phase post short",phase))
            if t["pads"]!=b["pads"] or t["copper"]!=b["copper"] or t["vias"]!=b["vias"]:raise ValueError(k)
            stem,side=k.split("Substrate")
            counts={h:hw[stem+h+side]["solid_count"] for h in ("Substrate","Joints","Posts","Mask","IC_Pins","U1","U2","U3","L1","L2","L3","L4","L5","L6")}
            if counts["Posts"]!=out["vias"]*5 or counts["IC_Pins"]!=83:raise ValueError(counts)
            if counts['Joints']!=sum(q['kind'] in ('land','thermal') for q in t['pads']):raise ValueError(k)
            if hw.get(stem+"Coil_L1"+side,{}).get("material_key")!="FERRITE_MN":raise ValueError("Missing choke on "+k)
            layer_data=[]
            from shapely.geometry import Polygon
            for n,d in enumerate(t["stack_copper"]):
                name="L"+str(n+1)
                row=hw[stem+name+side]
                islands=[c for c in b["copper"] if c["layer"]==n]
                v=sum(Polygon(q['boundary'],q['cutouts']).area*d for q in islands)
                if row["material_key"]!="CU_ED" or counts[name]!=len(islands) or abs(row['volume_mm3']-v)>.051:
                    raise ValueError(("Layer drift",k,name,v,row['volume_mm3'],counts[name],len(islands)))
                if row['detail']['net_to_solid']!=[c["net"] for c in islands]:raise ValueError(("Missing copper net",k,name))
                layer_data.append(dict(id=n+1,copper_mm3=v,regions=counts[name]))
            boards[k]=dict(layers=layer_data,address=t["controller_address"],counts=counts,geometry=hw[k]["dims_mm"],mount=hw[k]["mating_targets"])
        if len(boards)<3:raise ValueError(boards)
        out["electronics"]=boards
        (path/"electrical.json").write_text(json.dumps(out,indent=2,ensure_ascii=False),encoding="utf8")
    print(out['nets'],out['timing'],sorted(out.get("electronics",{})))
