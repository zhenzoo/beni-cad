import argparse
from collections import Counter, defaultdict, deque
from copy import deepcopy
from itertools import product
import json
import math
from pathlib import Path
import sys

from beni_stack import ROOT, HEAD, FIELD, SOURCE, digest, need, table
from spice import must_reject

for folder in ["cad","scripts"]:
    sys.path.insert(0,str(ROOT/folder))

import flow_timing
import installed_fv as model
import z3
from head_binding import bridge


def reach(pins,edges):
    graph=defaultdict(list)
    for item,net in pins.items():
        if not net or net.startswith(("OPEN","NC","UNRESOLVED")):
            continue
        alias=item.split(".")[0]+":"+net
        graph[alias].append(item)
        graph[item].append(alias)
    for x,y,n1,n2,key in edges:
        need(pins[x]==n1 and pins[y]==n2,("connector alignment",key,x,y))
        graph[x].append(y)
        graph[y].append(x)
    def trace(a,b):
        need(a in pins and b in pins,("endpoint",a,b))
        seen={a:None}
        queue=deque([a])
        while queue:
            node=queue.popleft()
            if node==b:
                path=[]
                while node:
                    path.append(node)
                    node=seen[node]
                return path[::-1]
            for step in graph[node]:
                if step not in seen:
                    queue.append(step)
                    seen[step]=node
        return []
    return trace


def extensions(pins,edges):
    query=reach(pins,edges)
    found={}
    def add(key,a,b):
        need(key not in found, "duplicate trace")
        p=query(a,b)
        need(bool(p),("route interrupted",key,a,b))
        found[key]=p
    for j,s in enumerate("LR"):
        a="Eye"+s+".U1."
        for pin,b in [(17,182),(18,181),(19,183)]:
            add("LED."+s+"."+str(pin),"CPU.U1.BND"+str(b),a+str(pin))
        for i,label in enumerate("ABCDEFG"):
            add("LED."+s+"."+label,a+str(i+2),"Eye"+s+".D"+str(101+i)+".2")
    for i,ball in enumerate(["A1","A2","A3","A4","A5","B5","C5","E1"]):
        add("amp."+ball,"CPU.U1.BND"+str(93+i),"CPU.U6."+ball)
    for key,ball,dst in [("positive","F3","1"),("negative","F5","2")]:
        add("speaker."+key,"CPU.U6."+ball,"CPU.JSP."+dst)
    for n,b in enumerate((12,13,4,27)):
        add("uwb."+str(b),"CPU.U1.BND"+str(177+n),"UWB.U1."+str(b))
    for n in range(4):
        add("aerial."+str(n),"UWB.U1."+str(39-n*2),"UWB.AN"+str(n)+".1")
    for i,ball in enumerate(["A5","B5","A6","B6","A7","B7","A4"]):
        add("port."+ball,"Charge.J1."+ball,"bc2.U1."+str((37,34,35,35,36,36,48)[i]))
    for i,(n,p) in enumerate([(3,4),(4,5),(5,1),(6,2),(7,3)]):
        add("gauge."+str(n),"gauge_4s.J1."+str(n),"bc2.TPM."+str(p))
    for key,frm,to in [("key","bc2.TPM.12","CPU.R147.1"),("power_good","bc2.U3.26","CPU.U1.BND153"),
                       ("presence","bc2.JB.5","CPU.U1.BND154"),("uart_out","CPU.U1.BND150","bc2.TPM.6"),
                       ("uart_in","CPU.U1.BND151","bc2.TPM.7"),("fan_speed","Fan.UF.3","CPU.U1.BND107"),
                       ("fan_drive","CPU.U1.BND106","Fan.UF.4"),("card","ISP.JS.9","CPU.U1.BND149"),
                       ("sdio_cpu","CPU.U1.BND133","CPU.U5.27"),("microsd","ISP.U1.BND85","ISP.JS.7"),
                       ("camera_select","Sensor.U1.BND3","ISP.U1.BND130")]:
        add(key,frm,to)
    for k in range(8):
        add("mmc."+str(k),"CPU.U1.BND"+str(116+(k-3)%8),"CPU.U3."+["A3","A4","A5","B2","B3","B4","B5","B6"][k])
    for k,tag in enumerate(["CMD","CLK","RESET","DS"]):
        add("mmc."+tag,"CPU.U1.BND"+str(112+k),"CPU.U3."+["M5","M6","K5","H5"][k])
    for prefix,side,j in product(["foc_8323_","foc_knee_","wheel_"],["left","right"],range(3)):
        k=prefix+side
        add(k+".H"+str(j+1),k+".J3."+str(j+2),k+".U2."+str(j+25))
    shared=query("CPU.R145.1","CPU.U8.1")
    need("bc2:PACK" in shared and "Yaw:PACK" in shared and "CPU:VSENSE" in shared and
         "CPU:PACK" in shared,"shared source via distinct paths")
    need(not reach(pins,[])("CPU.R145.1","CPU.U8.1"),"sense shorted on upper board")
    found["sense_common_source"]=shared
    for x,y in [("ISP.JS.7","CPU.U5.27"),("CPU.JSP.2","CPU.U1.BND101"),
                ("Charge.J1.A6","CPU.U1.BND139"),("CPU.R145.2","CPU.U8.1"),
                ("ISP.JS.5","CPU.U3.M6"),("Mic3.U1.1","Mic1.U1.1")]:
        need(not query(x,y),("accidental merge",x,y))
    return found


def polarity(pins):
    addresses={}
    for side in ("L","R"):
        state=[pins["Eye"+side+".U1."+str(k)] for k in (14,15)]
        need(all(n in ["GND","HEAD_5V"] for n in state),"floating LED address")
        addresses[side]=20+sum((n=="HEAD_5V")<<j for j,n in enumerate(state))
        need(pins["Eye"+side+".U1.16"]=="HEAD_5V","LED rail")
    need(len(set(addresses.values()))==2,"duplicate LED address")
    need(addresses==dict(L=20,R=21),"reversed lamp")
    need(pins["CPU.JSP.1"]=="SP_A" and pins["CPU.JSP.2"]=="SP_B","bridge return")
    need(pins["CPU.R145.1"]=="VSENSE" and pins["CPU.R145.2"]=="VS_MON" and
         pins["CPU.R146.1"]=="VS_MON" and pins["CPU.R146.2"]=="GND","sense divider")
    return {k:hex(v) for k,v in addresses.items()}


def resistors(cards):
    values={}
    for ref,expected in {"R133":"4k7","R134":"4k7","R137":"22R","R138":"22R","R139":"22R",
                         "R145":"150k","R146":"15k","C419":"10n"}.items():
        part,=[p for p in cards["CPU"]["parts"] if p["ref"]==ref]
        need(part["label"]==expected,"value "+ref)
        unit=next(q for q in ["k","R","n"] if q in part["label"])
        values[ref]=float(part["label"].replace(unit,"."))*dict(k=1000,R=1,n=1e-9)[unit]
    for k in ["Mic1","Mic2","Mic3"]:
        parts={r["ref"]:r for r in cards[k]["parts"]}
        need(parts["C101"]["label"]=="100n" and parts["U1"]["pkg"]=="T5838","mic candidate")
        sites={r["pin"]:r["net"] for r in cards[k]["pads"] if r["ref"]=="U1"}
        need(sites["4"].startswith("OPEN_") and sites["5"].startswith("OPEN_"),"mic activity pins")
    return values


def topology(cards):
    contacts=[p for p in cards["bc2"]["pads"] if p["ref"]=="JC"]
    extra={str(p["pin"]) for p in contacts if not str(p["pin"]).isdigit()}
    ids=sorted(int(p["pin"]) for p in contacts if str(p["pin"]).isdigit())
    other=[p for p in cards["Charge"]["pads"] if p["ref"]=="JF"]
    need(extra=={"M-1","M1"} and ids==list(range(1,17)) and len(contacts)==18
         and len(other)==len(ids),"anchors counted as conductors")
    lower=[p for p in cards["bc2"]["pads"] if p["ref"]=="U2"]
    need(lower and all(r["net"].startswith("UNRESOLVED") or r["kind"]=="thermal" for r in lower),
         "controller pin assignment")
    return dict(legacy_signals=len(ids),legacy_tabs=sorted(extra),reported_lead=18,measured_lead=None,
                assigned_pins=[],protocol=None,lower_controller_unresolved=sum(r["net"].startswith("UNRESOLVED") for r in lower))


def field_inputs(raw):
    ids = (7, 9, 27, 28)
    need(raw["revision"] == 815 and raw["power"]["limit"] == 16.8 and raw["power"]["volts"] == 14.4, "input report")
    need(len(raw["images"]) >= max(ids) and all(raw["images"][i-1]["id"] == i for i in ids), "photograph identity")
    photos = {str(i): raw["images"][i-1]["sha256"] for i in ids}
    need(all(len(v) == 64 and int(v, 16) for v in photos.values()), "photograph digest")
    return dict(revision=raw["revision"], raw_images=photos, battery=raw["power"],
                legacy=digest(HEAD.parent/"head_packages.json"))


def evidence():
    raw = json.loads(FIELD.read_text("utf8").split("=", 1)[1])
    return field_inputs(raw)


def counterexample(cards,pins,edges):
    result={}
    for label,k,want,reason in [
        ("address","EyeR.U1.14","GND","duplicate LED address"),
        ("open","EyeL.U1.15","NC","floating LED address"),
        ("audio","CPU.JSP.2","GND","bridge return"),
        ("voltage","CPU.R145.1","PACK","sense divider")]:
        wrong=dict(pins)
        need(wrong[k]!=want,"uncorrupted "+k)
        wrong[k]=want
        result[label]=must_reject(lambda:polarity(wrong),reason)
    for label,pair,reason in [
        ("light",{"CPU.JEL.3","EyeL.JE.3"},"LED.L.17"),
        ("radio",{"CPU.JU.2","UWB.JX.7"},"uwb.12"),
        ("power",{"gauge_4s.J1.3","bc2.JB.3"},"gauge.3"),
        ("debug",{"bc2.JX.19","CPU.JB.19"},"uart_out")]:
        alt=[e for e in edges if set(e[:2])!=pair]
        need(len(alt)==len(edges)-1,"missing cut "+label)
        result[label]=must_reject(lambda:extensions(pins,alt),reason)
    alt=deepcopy(cards)
    for i,r in enumerate([p for p in alt["bc2"]["pads"] if p["ref"]=="JC" and str(p["pin"]).startswith("M")]):
        r["pin"]=17+i
    need(alt!=cards,"tab mutation")
    result["eighteen"]=must_reject(lambda:topology(alt),"anchors counted as conductors")
    return result

def microphone(skew=2):
    t=z3.Q(1000000,3072)
    duty,off,on,shift=z3.Reals("duty off on shift")
    s=z3.Solver()
    s.add(duty>=45,duty<=55,off>=5,off<=18,on>=30,on<=70,shift>=-skew,shift<=skew)
    need(s.check()==z3.sat,"no timing stimulus")
    tests={"valid_margin_ns":t*duty/100-on-shift-6,"hold_margin_ns":off+shift-2,
           "tristate_interval_ns":on-off-2*shift}
    status={}
    for k,f in tests.items():
        m=z3.Optimize()
        m.add(*s.assertions())
        m.minimize(f)
        need(m.check()==z3.sat,"timing optimizer")
        lower=m.model().eval(f)
        s.push()
        s.add(f<lower)
        need(s.check()==z3.unsat,"unproved bound")
        s.pop()
        s.push()
        s.add(f<=0)
        test=s.check()
        need(test in [z3.unsat,z3.sat],"timing inconclusive")
        status[k]=dict(minimum=float(lower.numerator_as_long()/lower.denominator_as_long()),
                       counterexample=str(test))
        s.pop()
    return status


def survey():
    from peripheral_bus import limbs
    cards,dig=model.read()
    entries,versions,_,_=model.model()
    raw=model.terminals(cards)
    joins,checked=model.netcheck(raw)
    flex,err=bridge(cards)
    installed=model.get(model.AS_BUILT/"installed_fv.json")
    source=model.get(model.AS_BUILT/"interfaces.json")
    art=model.get(model.AS_BUILT/"copper_audit.json")
    need(not err and source["boards"]==dig and source["links"]==joins and source["checked"]==checked,
         "archive pin maps")
    need(installed["hardware_release"] is False and installed["revision"]=={k:v["sha256"] for k,v in versions.items()}
         and flex==art["links"] and source["installation"]==art["assembly"],"installed revision")
    for file in ("interfaces","copper_audit","flow_timing"):
        need(model.sha(model.AS_BUILT/(file+".json"))==installed["checksums"][file],"input drift "+file)
    pins,edges=model.linked(cards,joins,flex,entries)
    original,lost=model.routes(pins,edges)
    need(not lost and original==installed["paths"],"original paths")
    baseline=model.negative_wiring(pins,edges)
    need(json.loads(json.dumps(baseline))==installed["wire_faults"],"previous faults")
    extra=extensions(pins,edges)
    need(not (original.keys() & extra.keys()),"duplicate path names")
    pinbook=[dict(port_a=a,port_b=b,net_a=n,net_b=m,via=key) for a,b,n,m,key in edges]
    allrows={**original,**extra}
    need(all(len(value)>=3 for value in allrows.values()),"trivial route")
    physical=flow_timing.physical(cards)
    missed,clauses,_=flow_timing.scenario()
    need(not missed and len(clauses)==installed["inputs"]["timing"],"timing mismatch")
    actual,broken=microphone(),microphone(5)
    need(all(q["minimum"]>0 and q["counterexample"]=="unsat" for q in actual.values()) and
         broken["hold_margin_ns"]["minimum"]<0 and broken["hold_margin_ns"]["counterexample"]=="sat",
         "microphone timing example")
    phase=deepcopy(cards)
    next(r for r in phase["Mic2"]["pads"] if r["ref"]=="U1" and r["pin"]=="2")["net"]="GND"
    need(phase!=cards,"missing phase corruption")
    tests=counterexample(cards,pins,edges)
    tests["clash"]=must_reject(lambda:flow_timing.physical(phase),"PDM contention")
    return dict(release=False,hardware_measured=False,scope="First reconstruction, logical paths only",
                dependencies=evidence(),files=dig,installed=installed["inputs"],pairs=pinbook,
                actuation=limbs(pins,edges,entries,cards),
                original=original,expanded=extra,physical_mics=physical["microphone_slots"],
                pdm_clock_hz=3072000,assumptions=dict(load_pF=54,host_setup_ns=6,host_hold_ns=2,
                    skew_ns=2,duty_percent=[45,55],enable_ns=[30,70],release_ns=[5,18]),
                pdm=actual,pdm_skew5ns=broken,addresses=polarity(pins),values=resistors(cards),
                ports=topology(cards),prior_faults=baseline,negative=tests)
