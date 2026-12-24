import json,hashlib,sys,math
from pathlib import Path
from copy import deepcopy
import numpy as np
import shapely as sh
from shapely.geometry import LineString,Point,Polygon
import board_router,laminate,head_process as hp,head_binding as hb
from pack_circuit import board_logic
from layout_esc import OUTPUT,ROOT,WORK,check
from check_8323 import pin_check
from board_register import inventory

def load(p):
    return json.loads(p.read_text("utf8"))
def solid_cards(right,left):
    jobs=["trunk02","die04","die05","carrier05"]+[n for n in [right,left] if n]
    listing=inventory(jobs)
    src={}
    rows={}
    for job in jobs:
        z=load(WORK/job/"assembly.json")
        src.update(z["pcbs"]["boards"])
        rows.update({q["id"]:q for q in z["parts"]})
    return listing,src,rows

def metric(b,m):
    groups={}
    for (layer,name),p in m.items():
        groups.setdefault(layer,[]).append((name,p))
    gaps=[]
    for layer,q in groups.items():
        for i,(n,g) in enumerate(q):
            for other,h in q[i+1:]:gaps.append((g.distance(h),layer,n,other))
    u=min(gaps)
    if u[0]<.091:raise AssertionError(u)
    return u

def layers(k,d,r,b):
    item=d[k]
    for s in ["copper","vias","pads"]:
        if item.get(s)!=b.get(s):raise ValueError(("installation",k,s))
    if "_ESC_" not in k:return
    a,side=k.split("Substrate")
    def get(tag):return r[a+tag+side]
    for i,cu in enumerate(b["layers"]):
        row=get("L"+str(i+1))
        islands=[p for p in b["copper"] if p["layer"]==i]
        volume=sum(Polygon(p["boundary"],p["cutouts"]).area*cu for p in islands)
        if abs(volume-row["volume_mm3"])>.001 or row["solid_count"]!=len(islands):raise ValueError(("stack",i,k))
        if [p["net"] for p in islands]!=row["detail"]["net_to_solid"]:raise ValueError(("region",i,k))
    for v in b["parts"]:
        if v["ref"]=="R7" and not k.startswith("Wheel"):continue
        part=get("Coil_L1" if v["ref"]=="L1" else v["ref"])
        if part["detail"]!=v or not part["valid"]:raise ValueError(("instance",k,v["ref"]))
        if abs(part["dims_mm"][1]-v["height"])>.17:raise ValueError(("z",k,v["ref"]))
    for tag,num in [("Posts",5*len(b["vias"])),("Joints",sum(p["kind"] in ("land","thermal") for p in b["pads"])),
         ("IC_Pins",sum(p["ref"].startswith(("U","Q")) for p in b["pads"])),("Mask",2),("Substrate",5)]:
        if get(tag)["solid_count"]!=num:raise ValueError(("stack",k,tag,num,get(tag)["solid_count"]))

def base(d,r,left,right):
    cases={"gauge_4s":["BMS_Substrate"],"bc2":["PDB_Carrier_Board"],"phase_star":["Wheel_Star_Laminate_"+s for s in ["Left","Right"]]}
    for s,g in (("Left",left),("Right",right)):
        name="Knee_ESC_Substrate_"+s
        revised=g and d[name].get("artwork_file")=="cad/mfg_parts/foc_knee_"+s.lower()+".json"
        types=["Hip","Wheel"] if revised else ["Hip","Knee","Wheel"]
        cases["foc_8323_"+s.lower()]=[a+"_ESC_Substrate_"+s for a in types] if g else []
        if revised:
            if d[name]["artwork_sha"]!=hashlib.sha256((ROOT/d[name]["artwork_file"]).read_bytes()).hexdigest():raise ValueError(name)
            cases["foc_knee_"+s.lower()]=[name]
    evidence={}
    for case,items in cases.items():
        b=load(OUTPUT/(case+".json"))
        if case=="gauge_4s" and board_logic(b):raise ValueError("BMS terminals")
        if case.startswith("foc"):
            check(b)
            if pin_check(b):raise ValueError("ESC terminals")
        elif case!="phase_star":board_router.check(b)
        m=laminate.recover(b["copper"])
        faults=laminate.make_graph(m,b,True)
        if faults:raise ValueError(faults)
        for k in items:layers(k,d,r,b)
        gap=metric(b,m)
        evidence[case]=dict(copper_regions=len(b["copper"]),minimum_gap_mm=gap,boards=items,
              vias=len(b["vias"]),terminals=len(b["pads"]))
        print(case,gap,flush=True)
    return evidence

def controls(cards):
    k="Sensor"
    b=cards[k]
    fails={}
    s=deepcopy(b)
    back=next(p for p in s['parts'] if p["ref"]=="JF")
    x,y,r=s["holes"][0]
    back.update(u=x,v=y)
    faults=hp.fit(s)
    bad=next(q for q in faults if q[:2]==("washer","JF"))
    fails["screw"]=bad
    s=deepcopy(b)
    pads=sorted([q for q in s['pads'] if q["ref"]=="JF" and q["pin"].isdigit()],key=lambda q:int(q["pin"]))
    before=[p["net"] for p in pads]
    for p,n in zip(pads,before[::-1]):p["net"]=n
    if before==before[::-1]:raise ValueError("injection")
    fault=hb.bridge(dict(cards,Sensor=s))[1]
    if not fault or not all(q[0]=="crossover" and q[2].startswith("Sensor.JF.") for q in fault):raise ValueError(fault)
    fails["reversed_FPC"]=dict(errors=len(fault),example=fault[0])
    copper=hp.recover(b["copper"])
    p,q=next((p,q) for p,q in zip(pads,pads[1:]) if p["net"]!=q["net"])
    x,y=next((i,j) for i,j in zip([p for p in b['pads'] if p["ref"]=="JF"],[p for p in b['pads'] if p["ref"]=="JF"][1:]) if i["net"]!=j["net"])
    layer=x["layer"]
    route=LineString([(p["x"],p["y"]) for p in (x,y)]).buffer(.081)
    key=layer,x["net"]
    new=copper[key].union(route)
    if new.area<=copper[key].area:raise ArithmeticError("bridge not added")
    copper[key]=new
    faults,s=hp.topology(b,copper)
    fails["bridge"]=next(q for q in faults if q[0]=="gap" and set(q[2:4])=={x["net"],y["net"]} and q[-1]==0.)
    fails["missing_via"]=hp.trial(b)
    if not fails["missing_via"]:raise ValueError("via did not break net")
    return fails

def audit(left="",right=""):
    listing,d,r=solid_cards(right,left)
    cases=base(d,r,left,right)
    note={}
    cards={p.stem:load(p) for p in (OUTPUT/"head").glob("*.json")}
    proof=load(WORK/"head01"/"process_report.json")
    for k,b in cards.items():
        if hb.audit(b) or hp.fit(b):raise ValueError((k,hb.audit(b),hp.fit(b)[:3]))
        defects,stats=hp.topology(hp.dc_net(b),hp.recover(b["copper"]))
        if defects or stats["islands"]!=stats["reachable"]:raise ValueError((k,defects[:3]))
        attr=proof[k]
        if attr["aperture_review"] or attr["sha256"]!=hashlib.sha256((OUTPUT/"head"/(k+".json")).read_bytes()).hexdigest():raise ValueError(k)
        item="PCB_"+k+"_Core"
        if d[item]["components"]!=len(b["parts"]):raise ValueError((k,d[item]["components"],len(b["parts"])))
        note[k]=dict(stats,contacts_from_design=attr["contacts"],interfaces=attr["interface_count"],height_mm=d[item]["size_mm"],solder_opening_ratio=attr["aperture_min_ratio"],solder_mask_web=attr["mask_min_web_mm"])
        print(k,stats["groups"],flush=True)
    links,defects=hb.bridge(cards)
    if defects:raise ValueError(defects)
    off=controls(cards)
    usb=r["USB_Gold_Fingers"]["detail"]["pin_to_solid"]
    terms=r["USB_Pattern"]["detail"]["pad_order"]
    pins={(p[0],p[1]) for p in usb}
    if pins!={(p["name"],p["net"]) for p in terms} or len(pins)!=16:raise ValueError("usb")
    for k in ("USB_Gold_Fingers","USB_Tails","USB_Solder","USB_Pattern","USB_Flex_Copper"):
        if r[k]["solid_count"]!=len(pins):raise ValueError((k,len(pins),r[k]["solid_count"]))
    partial={"USB":dict(contacts=terms,scope="rigid edge card and flex, no vendor netlist or impedance")}
    for s in ("Left","Right"):
        ref=d["Stereo_Sensor_PCB_"+s]
        pads=ref["pads"]
        if r["Stereo_BGA_"+s]["solid_count"]!=len(pads) or len(set(q["pin"] for q in pads))!=32:raise ValueError(s)
        partial["Stereo"+s]=dict(ball_map=pads,die_size=r["Stereo_Sensor_"+s]["dims_mm"],scope="package contact count and position. Board routing needs sensor-side artwork.")
    for bus,ref in (("Vision","JF1"),("Inertial","JF2")):
        npins=r[bus+"_Ribbon"]["detail"]["net_order"]
        bc=load(OUTPUT/"bc2.json")
        pattern=[p["net"] for p in sorted([p for p in bc["pads"] if p["ref"]==ref and str(p["pin"]).isdigit()],key=lambda p:p["pin"])]
        if pattern!=npins or len(npins)!=r[bus+"_Fingers"]["solid_count"]:raise ValueError((bus,npins,pattern))
        partial[bus]=dict(ribbon=npins,scope="FPC interface, IC-side nets unconfirmed")
    partial["Fan"]=dict(contact_map=[r["Head_FanLead"+str(i)]["detail"] for i in range(4)],scope="flying leads, commutation circuit unknown")
    mount=load(WORK/"carrier05"/"mount.json")
    if any(mount[k] for k in ("invalid","unknown","hits")):raise ValueError("spreaders")
    out=dict(board_instances=listing["count"],head=note,main=cases,partial=partial,controls=off,connectors=links,
           spreaders={k:mount[k] for k in ("invalid","unknown","hits","pairs","boolean_pairs","files","scope")},
           scope="Nominal fit, copper and package review. Does not cover PCB thermal resistance to ambient, adhesive strength, OEM connectivity or material wear.")
    (WORK/"head01"/("proof_"+(left or "trial")+".json")).write_text(json.dumps(out,indent=1,ensure_ascii=False),"utf8")
    print(off)
    if left and right:(WORK/"head01"/"board_register.json").write_text(json.dumps(listing,indent=1,ensure_ascii=False),"utf8")
if __name__=="__main__":audit(*sys.argv[1:])
