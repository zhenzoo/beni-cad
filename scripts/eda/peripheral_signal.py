from itertools import product
import math

import numpy as np

from coupon import require
from spice import Pair, must_reject


STOCK=[1000,1100,1200,1300,1500,1600,1800,2000,2200,2400,2700,3000,3300,3600,3900,4300,4700]
CAPACITANCES=(20,50,100,150,200)
DELTA=(.99,1.01)
SUPPLY=(1.71,1.89)
LEAK=(-2.,2.)


def bounds(ohm, pf, supply, leak):
    high=supply-ohm*leak*1.e-6
    cap=pf*.001
    def at(v):
        return -math.log1p(-v/high)*ohm*cap
    t=at(.7*supply)-at(.3*supply)
    low_min=20+.1*pf
    hold=1500-at(1.4)
    sink=(supply-.4)/ohm*1000+abs(leak)/1000
    violations=[k for k,b in {"slow":t>300,"fast":t<low_min,"high":high<1.4,
                              "window":hold<600,"sink":sink>5,"load":not 10<=pf<=200}.items() if b]
    return dict(ohm=ohm,pf=pf,voltage=supply,leak_uA=leak,rise_ns=t,minimum_ns=low_min,high_V=high,
                high_time_ns=hold,sink_at_04_mA=sink,failures=violations)


def sweep(ohm):
    results=[bounds(ohm*d,c,v,i) for d,c,v,i in product(DELTA,CAPACITANCES,SUPPLY,LEAK)]
    return dict(nominal=ohm,trials=len(results),failures=sum(bool(r["failures"]) for r in results),
                issues=sorted({k for r in results for k in r["failures"]}),
                max_rise_ns=max(r["rise_ns"] for r in results), min_fast_margin_ns=min(r["rise_ns"]-r["minimum_ns"] for r in results),
                high_min_ns=min(r["high_time_ns"] for r in results),sink_max_mA=max(r["sink_at_04_mA"] for r in results))


def spot(pair,key,v,step=.4):
    r,c,h,leak=[v[k] for k in ["ohm","pf","voltage","leak_uA"]]
    deck="\n".join(["Beni LED passive rise "+key,".options reltol=1e-6 vntol=1n abstol=1p method=gear",
                    f"Vref rail 0 {h}",f"Rpu rail sig {r:.12g}",f"Iload sig 0 {leak:.12g}u",
                    f"Cl sig 0 {c}p ic=0",".save v(sig)",f".tran {step}n 3u 0 {step}n uic",".end"])
    result=pair.run(key,deck,["time","v(sig)"])
    x=np.array(result["time"])*1e9
    y=np.array(result["v(sig)"])
    require(abs(x[-1]-3000)<.01 and x[0]<1. and np.all(np.diff(x)>0) and
            np.all(np.diff(y)>-1.e-8) and y[-1]>.7*h,"rise trajectory")
    at=lambda q:float(np.interp(q,y,x))
    rising=at(.7*h)-at(.3*h)
    window=1500-at(1.4)
    err=abs(rising-v["rise_ns"])
    require(err<.02 and abs(window-v["high_time_ns"])<.02,"RC mismatch")
    result=dict(**v,deck=key,points=len(x),spice_rise_ns=rising,spice_high_time_ns=window,delta_ns=err)
    if leak==0:
        t=np.linspace(0.,1400.,281)
        result["time_ns"]=t.tolist()
        result["voltage_V"]=np.interp(t,np.r_[0,x],np.r_[0,y]).tolist()
    return result


def voltmeter(pair,parts):
    top,base,c=[parts[k] for k in ["R145","R146","C419"]]
    require((top,base)==(150000.,15000.) and math.isclose(c,10.e-9),"sense network changed")
    records=[]
    for i,(level,frac) in enumerate(product([14.4,16.8],[-.01,0.,.01])):
        rt,rb=top*(1+frac),base*(1-frac)
        tau=rt*rb/(rt+rb)*c
        out=level*rb/(rt+rb)
        deck="\n".join(["Voltage monitor only",f"Vs v 0 {level}",f"R145 v monitor {rt}",f"R146 monitor 0 {rb}",
                        f"C419 monitor 0 {c} ic=0",".save v(monitor)",".tran 500n 2m 0 500n uic",".end"])
        key="sense-"+str(i)
        values=pair.run(key,deck,["time","v(monitor)"])
        t,y=np.array(values["time"]),np.array(values["v(monitor)"])
        err=max(abs(y-out*(1-np.exp(-t/tau))))
        require(err<.0001 and abs(y[-1]-out)<.00001 and abs(t[-1]-.002)<1.e-10,"sense transient")
        records.append(dict(deck=key,volts=level,top_ohm=rt,base_ohm=rb,simulated_V=y[-1],
                            equivalent_V=out,within_one_percent_us=-1e6*tau*math.log(.01),
                            max_error_V=float(err)))
    return records


def screen(result):
    require(not result["failures"], "LED timing outside envelope")


def solve_network(work,graph,parts):
    from peripheral_bus import simulation
    old=graph["values"]["R133"]
    require(old==graph["values"]["R134"]==4700 and graph["addresses"]==dict(L="0x14",R="0x15"),
            "control plane mismatch")
    allrows=[sweep(r) for r in STOCK]
    feasible=[item for item in allrows if not item["failures"]]
    require(len(feasible)>=2,"insufficient resistor range")
    pick=max(feasible,key=lambda r:r["nominal"])
    candidate=pick["nominal"]
    screen(pick)
    before=next(r for r in allrows if r["nominal"]==old)
    negative={"too_slow":must_reject(lambda:screen(before),"LED timing outside envelope"),
              "too_fast":must_reject(lambda:screen(allrows[0]),"LED timing outside envelope")}
    require("fast" in allrows[0]["issues"] and "slow" in before["issues"],"bad control")
    pair=Pair(work)
    curves=[]
    for idx,r in enumerate((int(old),candidate)):
        for pf in CAPACITANCES:
            curves.append(spot(pair,f"nom-{r}-{pf}",bounds(r,pf,1.8,0.)))
        for j,(d,pf,v,i) in enumerate(product(DELTA,[20,200],SUPPLY,LEAK)):
            curves.append(spot(pair,f"end-{r}-{j}",bounds(r*d,pf,v,i)))
    low_cap=spot(pair,"small-load",bounds(candidate,10,1.8,0))
    verify=spot(pair,"refined",bounds(candidate*1.01,200,1.71,2.),step=.2)
    require(low_cap["failures"]==["fast"] and not verify["failures"],"counterexample load")
    duplicate,=[t for t in curves if t["ohm"]==verify["ohm"] and t["pf"]==200 and
                 t["voltage"]==1.71 and t["leak_uA"]==2.]
    require(abs(verify["spice_rise_ns"]-duplicate["spice_rise_ns"])<.01,"time resolution")
    sense=voltmeter(pair,graph["values"])
    bus=simulation(pair,graph,parts)
    pair.finish()
    return dict(bus=bus,sweep=allrows,baseline=before,proposed=pick,supply_V=SUPPLY,capacitors_pF=CAPACITANCES,
                tolerance=DELTA,leakage_uA=LEAK,unverified=["actual capacitance","sensor reading",
                "master limits","fall time","receiver load","power-up","production compatibility"],
                low_cap=low_cap,refined=verify,simulation=curves,divider=sense,counterexamples=negative,
                engine=pair.setup,trials=pair.attempts,release=False)
