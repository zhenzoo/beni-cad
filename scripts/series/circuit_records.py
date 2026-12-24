from __future__ import annotations
import math
import numpy as np

from circuit_geometry import ROOT, JF, SUB, IFACE, ASSETS, ART, SOURCE, X, js, rev, read, ensure, digest, verify_source


def coupon_checks():
    cases=js(JF/"data.js","window.jf27")["cases"]
    ref,swap=cases["reference"],cases["swap"]
    def ports(section):
        return {(r[2],r[3]):r[4] for r in section["pads"]}
    ref_table,wrong=map(ports,(ref,swap))
    checks=read(JF/"diagnostics.json")
    ensure(len(ref_table)==len(wrong)==54 and ref["lines"]==swap["lines"],"same copper")
    errors=[[k,n,v,wrong[k,n]] for (k,n),v in sorted(ref_table.items()) if wrong[k,n]!=v]
    ensure(errors==[["J2",14,"T14","T13"],["J2",15,"T13","T14"]],"independent map")
    ensure(set(checks)=={"kicad","librepcb"},"native pair")
    for tool,diag in checks.items():
        ensure(diag["swap"]==dict(independent=errors,native=dict(erc=[],drc=[])),tool+" swap")
        ensure(len(diag["open"]["drc"])==1 and len(diag["erc"]["erc"])==2,tool+" open")
    return dict(fault=errors,tracks=len(ref["lines"]),tools=sorted(checks),signal="T14")


def bus():
    paths=read(SUB/"peripherals/graph.json")
    sim=read(SUB/"peripherals/simulation.json")
    display=js(ASSETS/"compute/links.js","window.beniRecovery")
    keys=[min(tuple(v),tuple(reversed(v))) for n in ["original","expanded"] for v in paths[n].values()]
    size=display["counts"]
    ensure(not paths["hardware_measured"] and not paths["release"] and
           size["legacy"]==len(paths["original"]) and size["unique"]==len(set(keys)) and
           size["unique"]-size["legacy"]==size["new"] and size["boards"]==paths["installed"]["boards"],"scope")
    link=paths["expanded"]["LED.L.17"]
    ensure(link==display["scenes"][8]["traces"]["LED.L.17"] and link[2]=="CPU.JEL.3","eye path")
    ensure(display["ports"]==paths["ports"] and paths["ports"]["reported_lead"]==18 and
           not paths["ports"]["assigned_pins"] and paths["ports"]["protocol"] is None,"no pin assignment")
    pick=max(s["nominal"] for s in sim["sweep"] if not s["failures"])
    levels=[sim["baseline"],sim["proposed"]]
    ensure(pick==levels[1]["nominal"] and levels==[display["previous"],display["candidate"]],"selection")
    series=[]
    for s in levels:
        r,=[t for t in sim["simulation"] if t["ohm"]==s["nominal"] and t["pf"]==200 and
            t["voltage"]==1.8 and t["leak_uA"]==0]
        same,=[q for q in display["signals"] if r["ohm"]==q["ohm"] and r["pf"]==q["pf"]]
        ensure(all(r[k]==v for k,v in same.items()),"LED deck")
        t,y=np.array(r["time_ns"]),np.array(r["voltage_V"])
        rise=np.diff(np.interp([.54,1.26],y,t))[0]
        rc=math.log(7/3)*r["ohm"]*r["pf"]*.001
        ensure(np.all(np.diff(t)>0) and np.all(np.diff(y)>0) and abs(rise-rc)<.05 and
               abs(rc-r["spice_rise_ns"])<.01 and s["trials"]==40,"independent RC result")
        series.append(r)
    ensure(series[0]["spice_rise_ns"]>300>series[1]["spice_rise_ns"] and
           levels[0]["failures"]==24 and levels[1]["failures"]==0,"bus rejection")
    return dict(counts=size,led=link,resistors=[q["nominal"] for q in levels],
                ns=[r["spice_rise_ns"] for r in series],fail=[q["failures"] for q in levels],
                trials=levels[0]["trials"],stock=len(sim["sweep"])),series


def port(boards):
    probe=boards["Map18"]
    path=[]
    for i in range(1,19):
        net=f"M{i:02d}"
        a,b=sorted([p for p in probe["pads"] if p["net"]==net],key=lambda q:q["ref"])
        lines=[r for face,n,r in probe["tracks"] if n==net and face=="F.Cu"]
        pts=[(a["x"],a["y"])]
        while lines:
            q,=[v for v in lines if pts[-1] in (tuple(v[:2]),tuple(v[2:4]))]
            lines.remove(q)
            pts.append(tuple(q[:2]) if pts[-1]==tuple(q[2:4]) else tuple(q[2:4]))
        ensure(len(pts)>1 and pts[-1]==(b["x"],b["y"]) and a["ref"]=="J1" and b["ref"]=="TP1","mapping")
        path.append(pts)
    usb=read(IFACE/"SenseC/simulation/simulation.json")
    ramp=usb["ramp"]
    ensure(len(ramp)==2 and {q["pin"] for q in usb["nominal"]}=={"cc1","cc2"},"both directions")
    for run in ramp:
        p=np.array(run["trace"])
        ensure(run["voltage"]==5 and run["load"]==1000 and run["cap_uF"]==2.2 and
               abs(p[:,2].max()-run["peak_ma"])<.001 and abs(p[-1,2]-run["load_ma"])<.005 and
               run["peak_error_v"]<5.e-5 and np.all(np.diff(p[:,0])>0),"bench load")
    return dict(channels=len(path),counts=usb["jobs"],us=[round(q["us"]) for q in ramp],
                peak=[q["peak_ma"] for q in ramp]),path,ramp


def power(art):
    raw=read(X/"verification/power.json")
    cu=read(X/"verification/copper.json")
    old=raw["reference"]
    chosen,=[c for c in raw["choices"] if c["order"]==raw["ranking"]["order"] and c["geometry"]=="wide"]
    new,=[item for item in chosen["samples"] if item["temp_C"]==old["temp_C"] and item["width_fraction"]==0]
    ensure(old["amps"]==new["amps"]==3 and old["count"]==new["count"]==2**len(cu["md"]) and
           old["contact_ohm"]==new["contact_ohm"] and old["temp_C"]==70 and
           old["peak_A"]>.3>chosen["peak_A"]>=new["peak_A"] and not raw["release"],"same supply test")
    back,=[r for r in raw["ground_sweep"] if r["temp_C"]==20 and r["contact_ohm"]==[.01,.09] and r["metal_scale"]==1]
    ground=cu["gnd"]
    n=ground.index(back["low_pin"])
    contact=np.full(len(ground),.09)
    contact[n]=.01
    matrix=np.array(cu["fine"]["negative"])+np.diag(contact)
    normalized=np.linalg.solve(matrix,np.ones(len(contact)))
    amps=3*normalized/normalized.sum()
    ensure(ground[np.argmax(amps)]==back["md"]==back["low_pin"]==260 and
           abs(amps.max()-back["peak_A"])<1.e-8 and amps.max()>.3 and
           abs(amps.sum()-3.)<1.e-10 and np.ptp(matrix@amps)<1.e-10,"ground limit")
    loc={}
    for pin in cu["md"]+ground:
        ref="J"+str((pin-1)//100+1)
        pin_name=str((pin-1)%100+1)
        q,=[p for p in art["pads"] if p["ref"]==ref and p["pin"]==pin_name]
        ensure(q["net"]==("GND" if pin in ground else "P"+str(pin)),"rail pad")
        loc[pin]=(q["x"],q["y"])
    ensure(all(abs(max(r[-1] for _,k,r in art[mode] if k=="P253" and r[0]<78 and r[2]<83 and r[1]==r[3])-v)<1.e-6
               for mode,v in [("before",.18),("tracks",.24)]),"feed width")
    return dict(rail=cu["md"],ground=ground,hot=[old["peak_A"]*1000,new["peak_A"]*1000],
                scale=[old["ohm"],new["ohm"]],bound=chosen["peak_A"]*1000,
                overload=back["md"],return_ma=amps[n]*1000,trigger=back["contact_ohm"]),loc,[old,new],amps


def records():
    assets=read(ART)
    verify_source(assets)
    boards=assets["boards"]
    link,lines=bus()
    port_report,mapping,usb=port(boards)
    current,loc,feed,amps=power(boards["X5Bench"])
    review=read(SOURCE/"handoff/review.json")
    page=rev.script("handoff-data.js","window.BeniHandoff")["status"]
    ensure(not review["release"] and not review["tested_hardware"] and not any(page["authorization"].values()),
           "inspection only")
    ensure(page["port_jobs"]==port_report["counts"] and page["review"]==link["counts"],"same engineering issue")
    summary=dict(coupon=coupon_checks(),bus=link,probe=port_report,power=current,
                 boards={k:dict(tracks=len(q["tracks"]),pads=len(q["pads"]),turns=len(review["boards"][k]["corrected"]))
                         for k,q in boards.items()},pending=page["pending"],release=page["authorization"])
    return summary,(lines,mapping,usb,loc,feed,amps)
