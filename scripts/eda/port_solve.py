import argparse
from collections import Counter
import csv
from itertools import product
import math
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from coupon import dump, require, sha
from spice import Pair, must_reject

TI_47 = "3da71be14e4a1c596ee45f2723e794d3541e9a2eaf8c914f8d2cd5c7c1529ecf"
OFFERS = {
    "USB": (56e3, 36e3, .20, 80e-6, .20, .277, .612),
    "1A5": (22e3, 12e3, .05, 180e-6, .08, .746, 1.164),
    "3A": (10e3, 4.7e3, .05, 330e-6, .08, 1.369, 2.042)
}
EXPECTED = {"R1": ("cc1", 5100.), "R2": ("cc2", 5100.), "R3": ("vbus", 1000.), "C1": ("vbus", 2.2e-6)}


def inventory(xml):
    tree = ET.parse(xml)
    components = {}
    for c in tree.findall("./components/comp"):
        ref = c.get("ref")
        require(ref and ref not in components, "duplicate designator")
        fields = c.findall('fields/field[@name="MPN"]')
        require(len(fields) == 1 and fields[0].text, ("missing part", ref))
        components[ref] = dict(value=c.findtext("value"), order=fields[0].text,
                               footprint=c.findtext("footprint").split(":")[-1])
    pins = {}
    for n in tree.findall("./nets/net"):
        for it in n.findall("node"):
            key = it.get("ref")+"."+it.get("pin")
            require(key not in pins, "shared endpoint "+key)
            pins[key] = n.get("name").removeprefix("/")
    return components, pins


def scalar(value):
    m = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)([kmunp]?)", value.lower())
    require(m and float(m[1])>0, "unrecognized SI value "+value)
    return float(m[1])*{"k":1000., "m":.001, "u":1e-6, "n":1e-9, "p":1e-12, "":1.}[m[2]]


def decode(source, xml):
    parts, pins = inventory(xml)
    rows = source.read_text("utf-8-sig").splitlines()
    require(rows[0].startswith(".title ") and rows[-1].strip()==".end", "incomplete spice export")
    seen = set()
    elements = {}
    stubs = set()
    for row in rows[1:-1]:
        fields = row.split()
        ref = fields[0]
        require(ref in parts and ref not in seen, "duplicate or unknown device "+ref)
        seen.add(ref)
        if fields[1:]==["__"+ref]:
            stubs.add(ref)
            continue
        require(ref in EXPECTED and len(fields)==4, "unexpected device "+ref)
        a, b = [item.lstrip("/").lower() for item in fields[1:3]]
        require(a==pins[ref+".1"].lower() and b==pins[ref+".2"].lower() and b=="gnd",
                "wrong exported terminal "+ref)
        elements[ref] = a, scalar(fields[3])
    require(seen==set(parts) and stubs=={"J1","TP1","TP2","TP3","TP4","D1","D2","D3"},
            "unhandled KiCad placeholder")
    require(set(elements)==set(EXPECTED), "missing passives")
    for i, node in enumerate(("CC1","CC2","VBUS"),1):
        d = f"D{i}"
        require(parts[d]["order"]=="TPD1E10B06DYAR" and pins[d+".1"]==node and pins[d+".2"]=="GND",
                "TVS connection "+d)
        require(pins[f"TP{i}.1"]==node, "test point mismatch")
    require(pins["TP4.1"]=="GND" and pins["J1.A5"]=="CC1" and pins["J1.B5"]=="CC2",
            "port orientation")
    require(all(pins["J1."+k]=="VBUS" for k in ("A4","A9","B4","B9")), "bus contact assignment")
    require(all(pins["J1."+k]=="GND" for k in ("A1","A12","B1","B12","SH")), "return contact assignment")
    for k in ("A6","A7","A8","B6","B7","B8"):
        other = pins["J1."+k]
        require(other.startswith("unconnected-") and list(pins.values()).count(other)==1,
                "unexpected data lane")
    return elements


def limits(values):
    for k, (node, nominal) in EXPECTED.items():
        other, actual = values[k]
        require(node == other and math.isclose(actual,nominal,rel_tol=1e-10), "wrong passive "+k)


def model(archive):
    require(sha(archive)==TI_47, "different reference model")
    with ZipFile(archive) as src:
        value = src.read("TPD1E10B06/TPD1E10B06.lib").decode("ascii")
    block = value[value.index(".SUBCKT"):].strip()
    require(block.startswith(".SUBCKT TPD1E10B06 IO1 GND"), "TVS terminals")
    for s in block.splitlines():
        token = s.strip().lower()
        if token and token.startswith("."):
            require(token.split()[0] in {".subckt",".model",".ends"}, "unsupported model syntax")
    return block


def devices(values, rd_factor=1, c_factor=1, r_factor=1):
    out = []
    for name, (node, nominal) in sorted(values.items()):
        multiplier = rd_factor if name in {"R1","R2"} else c_factor if name=="C1" else r_factor
        out.append(f"{name} {node} 0 {nominal*multiplier:.12g}")
    return out


def body(lines):
    return "\n".join(["SenseC bench"] + lines + [".end"])


def solve_cc(pair, values):
    rows = []
    connected = ("cc1","cc2")
    for pin, offer, source in product(connected, OFFERS, ("5V","3V3","I")):
        rp5, rp3, tol, amps, slope, lower, upper = OFFERS[offer]
        rd_key = "R1" if pin == "cc1" else "R2"
        other = "cc2" if pin == "cc1" else "cc1"
        r_base = values[rd_key][1]
        opts = [(a,b,c,d) for a,b,c,d in product((-1,1), (-1,1), (0.,.25), (0.,100e-9))]
        if source == "I":
            opts = [r for r in opts if r[2]==0]
        for direction, (supply, resistor, drop, leak) in product((-1,1), opts):
            rd = r_base*(1+direction*.01)
            lines = devices(values,rd_factor=1+direction*.01)
            lines.extend(["V1 vbus 0 5", f"Ileak {pin} 0 {leak:.12g}"])
            if source=="I":
                if resistor != 1:
                    continue
                ip = amps*(1+supply*slope)
                lines.append(f"Icc 0 {pin} {ip:.12g}")
                expected = (ip-leak)*rd
                src, rp = None, None
            else:
                src = (4.75 if supply<0 else 5.5) if source=="5V" else 3.3*(1+supply*.05)
                rp = (rp5 if source=="5V" else rp3)*(1+resistor*tol)
                ip = None
                lines.extend([f"Vcc src 0 {src-drop:.12g}", f"Rp src {pin} {rp:.12g}"])
                expected = (src-drop-rp*leak)*rd/(rp+rd)
            lines.append(".op")
            label = f"{pin}-{offer}-{source}-{len(rows):04d}"
            d = pair.run(label,body(lines),["v(cc1)","v(cc2)","v(vbus)"])
            measured = d[f"v({pin})"][0]
            error = abs(measured-expected)
            require(error<=1e-8, "divider verification")
            require(abs(d[f"v({other})"][0])<1e-8, "unused CC moved")
            require(lower<=measured<=upper, "outside CC example range")
            rows.append(dict(test=label,pin=pin,advert=offer,kind=source,v_src=src,drop=drop,rp=rp,
                             rd=rd,leak=leak,i_src=ip,estimate=expected,volts=measured,error=error,
                             margin=min(measured-lower,upper-measured)))
    groups = []
    for pin, offer in product(connected, OFFERS):
        data = [r for r in rows if r["pin"]==pin and r["advert"]==offer]
        require(Counter(r["kind"] for r in data)=={"5V":32,"3V3":32,"I":8}, "missing CC combinations")
        groups.append(dict(pin=pin,offer=offer,limits=OFFERS[offer][-2:], count=len(data),
                           low=min(r["volts"] for r in data),high=max(r["volts"] for r in data),
                           margin=min(r["margin"] for r in data),error=max(r["error"] for r in data)))
    for a,b in zip(groups[:3],groups[3:]):
        require(all(abs(a[k]-b[k]) < 1e-8 for k in ("low","high","margin")), "asymmetric connector")
    return rows, groups


def dc_probe(pair, values, library):
    out = []
    for pin, rp in product(("cc1","cc2"), (56000, 22000, 10000)):
        src = ["V1 vbus 0 5", "V2 src 0 5", f"Rp src {pin} {rp}"]
        d = {}
        for mode in ("ideal", "DPY"):
            lines = devices(values) + src
            if mode=="DPY":
                lines += ["XD1 cc1 0 TPD1E10B06","XD2 cc2 0 TPD1E10B06","XD3 vbus 0 TPD1E10B06",library]
            d[mode] = pair.run(f"nominal-{pin}-{rp}-{mode}",body(lines+[".op"]),
                               ["v(cc1)","v(cc2)","v(vbus)"])
        v0, v1 = (r[f"v({pin})"][0] for r in d.values())
        require(abs(v0 - 5*5100/(5100+rp))<1e-9, "nominal divider")
        leak = (5-v1)/rp-v1/5100
        require(1e-14<abs(leak)<100e-9, "model effect or leakage screen missing")
        out.append(dict(pin=pin,rp=rp,ideal=v0,dpy=v1,delta=v1-v0,leak=leak))
    return out

def ramp(pair, values, label, rise, c_factor=1., r_factor=1., voltage=5.):
    dc_load = values["R3"][1]*r_factor
    cap = values["C1"][1]*c_factor
    series = .25
    tau = series*dc_load/(series+dc_load)*cap
    final = dc_load/(dc_load+series)*voltage
    stop = rise+25*tau
    lines = devices(values,c_factor=c_factor,r_factor=r_factor)
    lines.extend([f"VIN src 0 PWL(0 0 {rise:.12g} {voltage:.12g} {stop:.12g} {voltage:.12g})",
                  f"Rbench src vbus {series}",".options reltol=1e-7 vntol=1e-9",
                  f".tran {tau/8:.12g} {stop:.12g} 0 {tau/8:.12g}"])
    data = pair.run(label,body(lines),["time","v(src)","v(vbus)"])
    t, samples, src = data["time"], data["v(vbus)"], data["v(src)"]
    require(t[0]<tau and abs(t[-1]-stop)<1e-11, "incomplete transient")
    expected, load_ma = [], []
    for when, terminal, supply in zip(t,samples,src):
        part = min(when,rise)
        tail = max(0.,when-rise)
        target = final/rise*(part + tau*math.expm1(-part/tau)*math.exp(-tail/tau))
        expected.append(target)
        load_ma.append(1000*(supply-terminal)/series)
    err = max(abs(a-b) for a,b in zip(expected,samples))
    require(err<5e-5, ("ramp deviation", err))
    require(abs(samples[-1]-final)<1e-6, "no charge plateau")
    require(abs(load_ma[-1] - voltage*1000/(dc_load+series))<.005, "load did not settle")
    loss = samples[-1]**2/dc_load
    require(loss<.25 and voltage<=5.5 and cap<=10e-6, "nominal component limits")
    indices = sorted(set([0, len(t)-1, load_ma.index(max(load_ma))]+
                         list(range(0, len(t), max(1,len(t)//155)))))
    return dict(test=label,voltage=voltage,us=rise*1e6,load=dc_load,cap_uF=cap*1e6,
                tau_us=tau*1e6, final_v=samples[-1], peak_ma=max(load_ma), load_ma=load_ma[-1],
                load_mw=loss*1000, peak_error_v=err, points=len(t),
                trace=[[t[i]*1e6, samples[i], load_ma[i]] for i in indices])


def exercise(pair, values):
    invalid = dict(values)
    invalid["R2"] = ("cc2",510.)
    faults = {"value":must_reject(lambda:limits(invalid),"wrong passive R2")}
    states = []
    for case in ("open", "low", "restored"):
        lines = devices(invalid if case=="low" else values)
        if case=="open":
            lines = [s for s in lines if not s.startswith("R2 ")]
        lines.extend(["V1 vbus 0 5","V2 src 0 5","Rp src cc2 56000",".op"])
        v = pair.run("negative-"+case,body(lines),["v(cc2)"])["v(cc2)"][0]
        ok = OFFERS["USB"][-2]<=v<=OFFERS["USB"][-1]
        require(ok==(case=="restored"), "fault classification")
        require((case!="open" or v>4.99) and (case!="low" or v<.05), "wrong cause")
        states.append(dict(case=case,voltage=v,inside_example=ok))
    return dict(negatives=states,rejected=faults)


def solve(folder, archive, dest):
    source = folder/"net.spice"
    xml = folder/"wiring.xml"
    values = decode(source,xml)
    limits(values)
    lib = model(archive)
    pair = Pair(dest)
    result = exercise(pair,values)
    result["nominal"] = dc_probe(pair,values,lib)
    nominal = [ramp(pair,values,"slew-"+str(us),us*1e-6) for us in (100, 1000)]
    cases = [ramp(pair,values,f"ramp-{i}",.001,c,load,v) for i,(c,load,v)
             in enumerate(product((.9,1.1),(.99,1.01),(4.75,5.5)))]
    require(nominal[0]["peak_ma"]>nominal[1]["peak_ma"] and
            abs(nominal[0]["load_ma"]-nominal[1]["load_ma"])<.001, "edge sensitivity")
    result["ramp"] = nominal
    result["bounds"] = [{k:v for k,v in row.items() if k!="trace"} for row in cases]
    rows, result["groups"] = solve_cc(pair,values)
    pair.finish()
    require(len(set(r["test"] for r in pair.attempts))==len(pair.attempts), "repeated job")
    result["sources"] = dict(model=TI_47, net=sha(source), schematic=sha(xml),
                             harness=sha(Path(__file__)),engines=pair.setup)
    result["jobs"] = len(pair.attempts)
    dump(dest/"simulation.json",result)
    with (dest/"corners.csv").open("w",encoding="utf-8",newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("corners",len(rows),"runs",len(pair.attempts),"volts",
          [(g["offer"],round(g["low"],5),round(g["high"],5)) for g in result["groups"][:3]])
    print("peak mA",[(r["us"],r["peak_ma"],r["peak_error_v"]) for r in nominal])


if __name__=="__main__":
    par = argparse.ArgumentParser()
    par.add_argument("folder",type=Path)
    par.add_argument("model",type=Path)
    par.add_argument("dest",type=Path)
    a = par.parse_args()
    solve(a.folder.resolve(),a.model.resolve(),a.dest.resolve())
