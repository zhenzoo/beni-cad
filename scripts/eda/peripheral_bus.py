from itertools import product

import numpy as np

from beni_stack import need
from peripheral_paths import reach
from spice import must_reject


def limbs(pins,edges,entries,cards):
    query=reach(pins,edges)
    out={}
    for side,station in [("Left","R117"),("Right","R119")]:
        trunk="CPU."+station
        roles={"hip":"foc_8323_","knee":"foc_knee_","end":"wheel_"}
        nodes={r:p+side.lower() for r,p in roles.items()}
        resistor=next(r for r in cards["CPU"]["parts"] if r["ref"]==station)
        need(resistor["label"]=="120R","CPU termination")
        pairs={}
        spans={}
        for role,id in nodes.items():
            board=cards[id.replace("wheel_","foc_8323_")]
            labels={t["ref"]:t["label"] for t in board["parts"]}
            need(labels["U3"]=="THVD1450" and labels["R7"]=="120 Ω","actuator transceiver")
            paths=[]
            for conductor,number in [("A","1"),("B","2")]:
                path=query(trunk+"."+number,id+".R7."+number)
                need(path and path[1]=="CPU:RS_"+side[0]+"_"+conductor and path[-2]==id+":"+conductor,
                     "pair polarity "+id)
                need(not query(trunk+"."+number,id+".R7."+("2" if number=="1" else "1")),"short A/B")
                need(not query(trunk+"."+number,("CPU.R119." if side=="Left" else "CPU.R117.")+number),
                     "crossed legs")
                paths.append(path)
            pairs[role]=paths
        for branch in ("Hip_Drop","Knee_Drop","Knee_Pass","Shin_Tail","Shin_Harness"):
            lengths=[]
            for conductor in "AB":
                label=branch+"_"+conductor+"_"+side
                item=entries[label][1]
                detail=item["detail"]
                need(detail["net"]==conductor and detail["length_mm"]>0 and item["mating_targets"],
                     "wire identity "+label)
                lengths.append(detail["length_mm"])
            spans[branch]=lengths
        out[side]=dict(pair=pairs,length_mm=spans,wired_to=nodes,station=station)
    return out


def load_window(result):
    need(result["ohm"]>=54,"differential load below 54 ohm")
    need(result["positions"]==["cpu","end"],"termination location")


def network(pair,side,limb,parts):
    installed={}
    ref=limb["station"]
    for role,name in dict(cpu="CPU",**limb["wired_to"]).items():
        row,=[r for r in parts if r[1]==name and r[2]==(ref if name=="CPU" else "R7")]
        need(row[3] in ("120R","120 Ω"),"termination value")
        installed[role]=row[5]!="DNP"
    tests={}
    for variant,mounts in [
        ("layout",installed),("extra",dict(installed,hip=True)),
        ("all",dict(installed,hip=True,knee=True)),("wrong_end",dict(installed,end=False,knee=True)),
        ("missing",dict(installed,end=False))]:
        positions=[k for k,v in mounts.items() if v]
        key="bus-"+side.lower()+"-"+variant
        deck="\n".join(["Differential test with ideal current, terminations only",
            "Ical 0 bus DC 1m",*["R"+p+" bus 0 120" for p in positions],
            ".save v(bus)",".tran 1n 20n",".end"])
        trace=pair.run(key,deck,["time","v(bus)"])
        value=1000*float(trace["v(bus)"][-1])
        need(abs(value-120./len(positions))<1.e-6,"DC parallel load")
        row=dict(deck=key,positions=positions,ohm=value,physical_test=False)
        if variant=="layout":
            load_window(row)
        else:
            reason="differential load below" if variant in ("extra","all") else "termination location"
            row["rejected"]=must_reject(lambda:load_window(row),reason)
        tests[variant]=row
    return tests


def echo(pair,key,mm,tr,velocity,step=.002,load=1.e9):
    delay=mm/(velocity*299.792458)
    ramp=tr/.8
    stop=18. if tr<=6 else 330.
    td="%.13g"%delay
    deck="\n".join(["Normalized modal step at the trunk tap. Unitless linear model.",
        ".options reltol=1e-7 abstol=1p vntol=1n method=gear",
        f"Vwave src 0 PULSE(0 2 1n {ramp}n {ramp}n {stop+7}n {stop*4}n)",
        "Rin src tee 120","Rmain tee 0 120",
        f"Tbranch tee 0 tap 0 Z0=120 TD={td}n",f"Rinlet tap 0 {load}",
        ".save v(tee) v(tap)",f".tran {step}n {stop}n 0 {step}n",".end"])
    t=pair.run(key,deck,["time","v(tee)","v(tap)"])
    x=np.array(t["time"])*1.e9
    tee=np.array(t["v(tee)"])
    end=np.array(t["v(tap)"])
    incident=lambda ns:np.clip((x-1.-ns)/ramp,0.,1.)
    rho=(load-120)/(load+120)
    branch=np.zeros_like(x)
    trunk=2./3*incident(0.)
    for j in range(22):
        a=2./3*(-rho/3.)**j
        branch+=(1+rho)*a*incident((2*j+1)*delay)
        trunk+=2./3*rho*a*incident((2*j+2)*delay)
    err=float(max(max(abs(trunk-tee)),max(abs(branch-end))))
    need(err<.004 and abs(x[-1]-stop)<1.e-8 and x[0]<.01,"independent reflection sum")
    need(abs(tee[-1]-(2./3 if load==120 else 1.))<.001,"DC asymptote")
    ref=incident(0.)
    sample=np.linspace(0.,12.,481)
    row=dict(deck=key,length_mm=mm,velocity=velocity,tr_ns=tr,oneway_ns=delay,extra_load_ohm=load,
             equation_mm=.1*tr*velocity*300,echo_margin_ns=.1*tr-2*delay,
             peak_tap=float(max(end)),peak_main=float(max(tee)),worst_main_delta=float(max(abs(tee-ref))),
             analytic_error=err)
    if tr==3 and step==.002:
        row.update(ns=sample.tolist(),tee=np.interp(sample,x,tee).tolist(),end=np.interp(sample,x,end).tolist(),
                   ideal=np.interp(sample,x,ref).tolist())
    return row


def simulation(pair,graph,parts):
    result={}
    for side,arm in graph["actuation"].items():
        loads=network(pair,side,arm,parts)
        branch=sum(arm["length_mm"]["Hip_Drop"])/2.
        k="tap-"+side.lower()
        trials=[echo(pair,k+"-"+str(t),branch,t,.7) for t in (1,3,6)]
        short=echo(pair,k+"-short",10.,3,.7)
        extra=echo(pair,k+"-loaded",branch,3,.7,load=120.)
        slow=echo(pair,k+"-slow",branch,250.,.7,.025)
        need(slow["echo_margin_ns"]>0 and slow["worst_main_delta"]<short["worst_main_delta"],
             "slew alternative")
        refine=echo(pair,k+"-half",branch,1,.7,.001)
        need(abs(refine["peak_main"]-trials[0]["peak_main"])<.003 and
             abs(refine["peak_tap"]-trials[0]["peak_tap"])<.003,"reflection time step")
        need(short["worst_main_delta"]<trials[1]["worst_main_delta"] and
             trials[1]["echo_margin_ns"]<0<short["echo_margin_ns"],"controlled branch length")
        result[side]=dict(population=loads,rise=trials,short_example=short,slow=slow,extra=extra,refined=refine)
    return result
