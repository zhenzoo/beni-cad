import numpy as np

from coupon import require
from spice import Pair, must_reject
from x5_balance import (SENSE, LIMIT_A, MIN_V, MAX_V, POWER, SUPPLY, GUARD,
                        loaded, parts, current, in_window)


def run(pair, label, items, signals, analysis=".op"):
    names = [f"v({k})" for k in signals]
    if analysis.startswith(".tran"):
        names.insert(0,"time")
    body = ["X5Bench "+label, ".options reltol=1e-5 abstol=1p vntol=10n method=gear"]
    body.extend(items)
    body.extend([".save "+" ".join(n for n in names if n!="time"), analysis, ".end"])
    d = pair.run(label, "\n".join(body), names)
    if "time" in names:
        require(len(d["time"])>500 and d["time"][0] < 1.e-8, "transient startup")
    return {k[2:-1] if k.startswith("v(") else k: np.array(v) for k,v in d.items()}


def dc_lines(data, values, contact, source):
    r = loaded(data, SENSE, contact=contact)
    items = [f"Vsrc src 0 {source:.12g}", f"Rg g 0 {r['returns_V']/3:.14g}",
             "Erail rail 0 core g 1"]
    post = np.array(data["traces_ohm"])*.70
    before = np.array(data["positive"])-np.diag(post)
    for j, md in enumerate(POWER):
        n = j+1
        node = "src"
        for k, ohm in enumerate(before[j], 1):
            q = f"z{n}_{k}"
            items.append(f"H{n}_{k} {node} {q} Vp{k} {ohm:.14g}")
            node = q
        items.extend([f"Vp{n} {node} high{n} 0",
                      f"R{n} high{n} tap{n} {values['R'+str(n)]:.12g}",
                      f"Rf{n} tap{n} pad{n} {post[j]+contact:.14g}",
                      f"Vm{n} pad{n} core 0",
                      f"Htap{n} a{md} 0 Vm{n} 1"])
    return items


def check_dc(pair, data, values):
    out = []
    labels = ["rail", "g"]+["a"+str(i) for i in POWER]
    for k, (r, amps) in enumerate([(0.,3.), (.045,1.14), (.045,3.), (.09,3.)]):
        lines = dc_lines(data, values, r, SUPPLY)+[f"Iload core g {amps}"]
        actual = run(pair, "common"+str(k), lines, labels)
        expected = loaded(data, SENSE, amps, contact=r)
        target = [expected["module_V"],expected["returns_V"]]+expected["current_A"]
        errors = [abs(actual[n].item()-val) for n,val in zip(labels, target)]
        require(max(errors)<1e-8, "copper network mismatch")
        out.append(dict(contact_ohm=r, amps=amps, error=max(errors), module_V=actual["rail"].item(),
                        pin_A=[actual[n].item() for n in labels[2:]]))
    return out


def sample(d, stop, spacing, names, count=240):
    t = d["time"]
    require(abs(t[-1]-stop)<1e-11 and np.diff(t).max() <= spacing*1.0001, "incomplete waveform")
    times = np.linspace(t[0], stop, count+1)
    return dict(time_us=(times*1e6).tolist(), **{k:np.interp(times,t,d[k]).tolist() for k in names})


def burst(pair, data, values, label, wire_r, wire_l, fraction, module_u, change,
          bulk_u=0., source=SUPPLY-GUARD, contact=.09, top=3., step=.04):
    items = dc_lines(data,values,contact,source)
    items[0:1] = [f"Vset bench 0 {source}", f"Rw bench cable {wire_r}", f"Lw cable src {wire_l}n"]
    for n in range(1,14):
        cap = values["C"+str(n)]*fraction
        node = "src" if n>11 else "tap"+str(n)
        items.extend([f"Rx{n} {node} cap{n} .024",f"C{n} cap{n} 0 {cap:.12g}"])
    items += ["Rmod core bulk .015", f"Cmod bulk g {module_u}u",
              f"Istep core g PWL(0 1.14 20u 1.14 {20+change}u {top} 80u {top} {80+change}u 1.14 160u 1.14)"]
    if bulk_u:
        items += ["Rfixture src ext .035", f"Cfixture ext 0 {bulk_u}u"]
    names = ["src","rail"]+["a"+str(m) for m in POWER]
    d = run(pair, label, items, names, f".tran {step}u 160u 0 {step}u")
    feed = np.stack([d[n] for n in names[2:]])
    idx = np.unravel_index(abs(feed).argmax(), feed.shape)
    d["peak"] = abs(feed).max(axis=0)
    trace = sample(d,160e-6,step*1e-6,["src","rail","peak"],400)
    t = d["time"]
    v = d["rail"]
    ref = loaded(data,SENSE,1.14,contact=contact)
    require(abs(v[0]-(source-wire_r*1.14-ref["drop_V"])) < 1e-6,"bad starting bias")
    return dict(label=label, wire_ohm=wire_r, wire_nH=wire_l, source_V=source, contact_ohm=contact,
                capacitance_scale=fraction, module_uF=module_u, rise_us=change, external_uF=bulk_u,
                load_A=top, maxstep_us=step, j8_min_V=float(min(d["src"])), j8_max_V=float(max(d["src"])),
                min_V=float(min(v)), max_V=float(max(v)), min_at_us=float(t[v.argmin()]*1e6),
                peak_A=float(d["peak"].max()), peak_at_us=float(t[idx[1]]*1e6), md=POWER[idx[0]],
                min_at_pin_A=float(feed.min()), samples=len(t), plot=trace)


def acceptance(job):
    in_window(job["min_V"])
    in_window(job["max_V"])
    current(job["peak_A"])


def controls(pair, values, case, reset=False, flash=False, wrong=None):
    supply = 0. if wrong=="off" else 1.8
    def r(k, failure):
        return values["R"+str(k)] if wrong != failure else 1.e10
    setup = [f"Vref bus 0 {supply}", "Rboot bus strap 100k", f"R12 strap 0 {r(12,'strap')}",
             "Rpull bus reset 100k", f"R13 reset rst {r(13,'jumper')}",
             f"Rr rst 0 {(.05 if reset else 1.e12)}",
             f"R14 flash rec {values['R14']}", f"R15 bus flash {values['R15']}",
             f"Rb rec 0 {(.05 if flash else 1.e12)}", f"R17 bus id {values['R17']}",
             f"R18 id 0 {values['R18']}", f"R16 bus sel {values['R16']}", "Rin sel 0 100meg",
             f"VV5 p5 0 {5 if supply else 0}", "Ren p5 en 10k","Rscope en 0 10meg"]
    d = run(pair,"ctrl-"+case,setup,["strap","reset","flash","id","sel","en"])
    return {n:y.item() for n,y in d.items()}


def controls_result(record, reset, flash):
    require(record["en"]>=4.75 and record["sel"]>1.26,"no supply")
    require(record["strap"]<=.54,"NAND selected")
    require(record["reset"]<=.54 if reset else record["reset"]>=1.26,"reset level")
    require(record["flash"]<=.54 if flash else record["flash"]>=1.26,"flash strap")
    require(.1<=record["id"]<=1.7,"ADC")


def logic(pair, values):
    result = {}
    for label,r,f in [("normal",False,False),("reset",True,False),("flash",False,True)]:
        item = controls(pair,values,label,r,f)
        controls_result(item,r,f)
        result[label] = item
    for key,why in [("jumper","reset level"),("strap","NAND selected"),("off","no supply")]:
        r = key=="jumper"
        q = controls(pair,values,key,r,False,key)
        reason = must_reject(lambda: controls_result(q,r,False),why)
        result[key] = dict(samples=q, reason=reason)
    return result


def uart(pair, values, label, driver_v=1.8, extra_pf=100., rx=True, exchanged=False):
    bits = [1,1,0]+[(0x96>>i)&1 for i in range(8)]+[1,1]
    ui = 1/921600
    times = [(0,bits[0])]
    for i,(a,b) in enumerate(zip(bits,bits[1:]),1):
        if a!=b:
            times.extend([(i*ui,a),(i*ui+4.e-9,b)])
    times.append((len(bits)*ui,bits[-1]))
    stim = " ".join(f"{t:.15g} {b*driver_v}" for t,b in times)
    r = values["R23" if rx else "R24"]
    a,b = ("port","chip") if rx else ("chip","port")
    items = [f"Vline src 0 PWL({stim})",f"Rdrv src {a} 35", f"Rwire {a} {b} {r}",
             f"Cport port 0 {12+extra_pf}p", "Cchip chip 0 8p", f"Rload {b} 0 1meg"]
    if exchanged:
        items.extend(["Vpush idle 0 1.8","Rpush idle chip 35"])
    stop=len(bits)*ui
    data = run(pair,"uart-"+label,items,["src","port","chip"],f".tran 2n {stop:.15g} 0 2n")
    trace = sample(data,stop,2.e-9,["src",b],390)
    mid = np.interp((np.arange(len(bits))+.5)*ui,data["time"],data[b])
    max_v = float(max(data[b]))
    low = float(max(mid[np.array(bits)==0]))
    high = float(min(mid[np.array(bits)==1]))
    span = np.where(np.array(bits), mid-1.26,.54-mid)
    error = abs(data["src"]-data[a])/35
    return dict(source_V=driver_v, external_pF=extra_pf, receiver=b, midpoint_V=mid.tolist(),
                test_bits=bits, level_margin_V=float(min(span)), min_high_V=high, max_low_V=low,
                peak_V=max_v, source_peak_A=float(max(error)), plot=trace)


def uart_result(record):
    require(record["peak_V"]<=1.9, "wrong voltage domain")
    require(record["level_margin_V"]>0, "bit margin")


def serial(pair, values):
    result = {}
    for tag,opts in [("rx",{}),("tx",dict(rx=False)),("adapter",dict(driver_v=3.3)),
                     ("collision",dict(exchanged=True)),("load",dict(extra_pf=20e3,rx=False))]:
        job = uart(pair,values,tag,**opts)
        if tag in ("rx","tx"):
            uart_result(job)
        else:
            job["reason"] = must_reject(lambda: uart_result(job),
                                         "wrong voltage domain" if tag=="adapter" else "bit margin")
        result[tag] = job
    return result


def switch_reset(pair, values):
    result = {}
    for tag, duration in [("press",1.e-6),("runt",5.e-9)]:
        lines = ["Vsrc ref 0 1.8","Rint ref pin 100k",f"R13 pin j {values['R13']}",
                 "Cpad pin 0 25p","Rbias j 0 1g",
                 f"Vpress p 0 PULSE(0 1.8 1u .1n .1n {duration:.12g} 20u)",
                 "S1 j 0 p 0 KEY", ".model KEY sw(Ron=.05 Roff=1e12 Vt=.9 Vh=.1)"]
        d = run(pair,tag,lines,["p","pin"],".tran 1n 10u 0 1n")
        below = d["time"][d["pin"]<.54]
        require(d["pin"][0]>1.26 and d["pin"][-1]>1.26, "reset did not return high")
        item = dict(pulse_ns=duration*1e9, pad_pF=25, minimum_V=float(d["pin"].min()),
                    final_V=float(d["pin"][-1]), samples=len(d["time"]),
                    plot=sample(d,10e-6,1e-9,["p","pin"],500))
        if tag == "press":
            require(len(below)>900, "insufficient time low")
            item["first_low_us"] = float(below.min()*1e6)
            item["above_high_us"] = float(min(d["time"][(d["time"]>below.max()) & (d["pin"]>1.26)])*1e6)
        else:
            require(len(below)==0 and item["minimum_V"]<1.7, "short contact not exercised")
            item["reason"]="never reached low threshold"
        result[tag] = item
    return result


def dynamic(pair, data, values):
    from itertools import product
    output = {}
    profiles = [("short",.003,20,0.), ("medium",.015,200,0.), ("fixture",.015,200,220.),
                ("long",.05,600,220.)]
    for name,resistance,inductance,bulk in profiles:
        cases = []
        for i,(c,cm,t,(voltage,contact)) in enumerate(product(
                [.25,.85],[1,100],[.5,10],[(SUPPLY-GUARD,.09),(SUPPLY+GUARD,.015)])):
            row = burst(pair,data,values,f"{name}-{i}",resistance,inductance,c,cm,t,bulk,voltage,contact)
            row.pop("plot")
            row["violations"] = [check for check, bad in [
                ("low",row["min_V"]<MIN_V),("high",row["max_V"]>=MAX_V),("pin",row["peak_A"]>LIMIT_A),
                ("terminal",row["j8_max_V"]>=MAX_V)] if bad]
            cases.append(row)
        output[name] = dict(cases=cases, minimum_V=min(x["min_V"] for x in cases),
                            maximum_V=max(x["max_V"] for x in cases),
                            peak_A=max(x["peak_A"] for x in cases),
                            j8_max_V=max(x["j8_max_V"] for x in cases),
                            faults=sum(bool(x["violations"]) for x in cases))
    require(not output["short"]["faults"] and output["medium"]["faults"] and output["long"]["faults"],
            "fixture response")
    for tag,r,l in [("before",.05,600),("after",.003,20)]:
        x = burst(pair,data,values,tag,r,l,.6,22,5)
        repeat = burst(pair,data,values,tag+"-fine",r,l,.6,22,5,step=.02)
        errors = {k: abs(repeat[k]-x[k]) for k in ["min_V","max_V","peak_A"]}
        require(max(errors.values())<.0005, "time step dependence")
        x["step_check"] = errors
        if tag=="before":
            x["reason"] = must_reject(lambda: acceptance(x),"outside limits")
        else:
            acceptance(x)
        output[tag] = x
    return output


def evaluate(xml, copper, job):
    values = parts(xml)
    pair = Pair(job)
    data = copper["fine"]
    result = dict(dc=check_dc(pair,data,values), switches=logic(pair,values),
                  uart=serial(pair,values), reset=switch_reset(pair,values), rail=dynamic(pair,data,values))
    check = controls(pair,values,"restored")
    require(check==result["switches"]["normal"],"solver state leak")
    pair.finish()
    result.update(count=len(pair.attempts), engines=pair.setup,
                  largest_difference=max(max(s["differences"].values()) for s in pair.attempts),
                  release=False, scope=["DC linear copper model at 20 C", "70 percent trace R after local capacitor",
                  "24 mOhm external MLCC ESR", "15 mOhm assumed module ESR", "no package L or active regulator",
                  "UART thresholds 0.3 and 0.7 fractions for screening", "reset RC only"])
    return result
