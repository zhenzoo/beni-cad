from distribution_solver import *
from copy import deepcopy
import numpy as np


def logical(b,m):
    mistakes=make_graph(m,b)
    if mistakes:raise ValueError(mistakes[:4])
    pins={}
    for pad in b["pads"]:pins[(pad["ref"],str(pad["pin"]))]=pad["net"]
    def seq(ref,expected):
        return [ref+"."+str(i) for i,s in enumerate(expected,1) if pins[ref,str(i)]!=s]
    wrong=seq("JB",BLADE_NAMES)+seq("JF1",SENSE01)+seq("JF2",SENSE02)
    for role in SIDES:wrong+=seq("J"+side_name(role),mate(role))
    if wrong:raise ValueError(wrong)
    pins["JR_KNEE","2"],pins["JR_KNEE","1"]=pins["JR_KNEE","1"],pins["JR_KNEE","2"]
    reversed_AB=seq("JR_KNEE",mate("R-KNEE"))
    if reversed_AB!=["JR_KNEE.1","JR_KNEE.2"]:raise ValueError(reversed_AB)
    unplug=deepcopy(b)
    files=[(i,v) for i,v in enumerate(b["vias"]) if v["net"]=="RS_L_A"]
    for i,v in files:
        unplug["vias"]=b["vias"][:i]+b["vias"][i+1:]
        failures=[q for q in make_graph(m,unplug) if q[:2]==("open","RS_L_A")]
        if failures:break
    if not failures:raise RuntimeError("missing via escaped detection")
    count=Counter(q["net"] for q in b["pads"])
    return dict(multipoint=sum(k>1 for k in count.values()),physical_lands=len(pins),copper=len(b["copper"]),
        one_land=[k for k,v in count.items() if v==1],no_CMS_mapping=True,nonconducting_case=dict(omitted=v,findings=failures),swapped_AB=reversed_AB,SMBus=timing())


def thermal():
    temp,amps,eff,theta=z3.Reals("ambient_C load_amps efficiency C_per_W")
    def test(peak,rise):
        s=z3.Solver()
        s.add(amps>=0,amps<=peak,temp>=0,temp<=40,eff>=.90,eff<=.97,theta>=29.1,theta<=rise,
            (125-temp)*eff<5*amps*(1-eff)*theta)
        k=s.check()
        return dict(limit_A=peak,thermal_K_W=rise,over_125=str(k),example=str(s.model()) if k==z3.sat else None)
    cases=[test(1.2,50),test(3,50),test(3,64)]
    if [c["over_125"] for c in cases]!=["unsat","unsat","sat"]:raise ArithmeticError(cases)
    return dict(inputs="TI TPSM63603V5 SLVSFS5A §6.4. Ambient 0–40 C, assumed efficiency 90–97%. 29.1 K/W evaluation board, 50 and 64 K/W scenarios. No measured enclosure thermal resistance.",samples=cases)


def power(p,h,w):
    tab=json.loads((p/f"dc_{h:.3f}.json").read_text("utf8"))
    if (p/f"charge_{h:.3f}.json").exists():tab.update(json.loads((p/f"charge_{h:.3f}.json").read_text("utf8")))
    def res(*keys):
        return sum(tab[k]["milliohm"] for k in keys)*.001*(1+.00393*(70.-20.))
    legs={}
    for role in SIDES:
        if role=="GIM":continue
        lead=sum(w["ns"][role+"_"+n]["length"] for n in ("VM","GND"))
        total=res(role,"return "+role)+lead*1.724e-5*1.1965/(math.pi*.326**2)
        legs[role]=dict(mm=lead,drop_2A_V=2*total,heat_2A_W=4*total,excluding="Crimps and connector. Separate branch excitations, not simultaneous load.")
    contact=.020
    bus=res("V5","ret5")
    flex=2*71.*1.724e-5*1.1965/(5*.26*.035)
    scenarios=[dict(amps=a,board_drop_V=bus*a,connector_and_tail_drop_V=a*(flex+contact),min_load_V=4.94-a*(bus+contact+flex),loss_W=a*a*(bus+flex+contact)) for a in (1.2,1.5,3.)]
    safe=(4.94-4.75)/(bus+flex+contact)
    if scenarios[0]["min_load_V"]<4.75 or scenarios[-1]["min_load_V"]>=4.75:raise ArithmeticError(safe)
    return dict(motor=legs,grid_mm=h,source_loss="20 °C copper to 70 °C. Filled microvias. Assumes equipotential parallel pads. Contacts 20 mOhm total and 71 mm x 5 lanes per direction, 0.26 mm × 35 um design, not measured.",
        supply="Assumed 4.94 V minimum at TPSM63603V5, target 4.75 V floor at remote load. 3 A nameplate, not delivered rating.",
        max_A=safe,design_allocation_A=1.2,load=scenarios,charger=dict(input_V=15.,input_A=3.,nominal_W=45.,
            in_board_V=3.*res("USB","isolation","switching","retusb"),
            out_board_V=3.*res("chg+","chg-","retchg"),
            boundary="Illustrative currents, independent excitations, Q1, R2, IP2369, R4 and connector drops excluded. No PD negotiation assumed proven."),
        worst_KCL=max(q["max_kcl_error"] for q in tab.values()))


def report(folder,wire,meshes):
    b,m,d=read(folder)
    final=dict(sha256=d,logic=logical(b,m),thermal=thermal(),source="Layout reconstructed. 45 W PD setting per IP2369 rev 1.10 p16. No original netlist, no production claim.")
    data=json.loads((wire/"sample.json").read_text("utf8"))
    if data["errors"] or len(data["ns"])!=16:raise ValueError(wire)
    old=json.loads((wire.parent/"wire02"/"sample.json").read_text("utf8"))
    if not any(isinstance(q,dict) and q["pair"]==["L-HIP_VM","Plate_Profile"] and q["mm3"]>.1 for q in old["errors"]):
        raise ValueError("old plate did not pinch left harness")
    final["routing"]=dict(source=wire.name,min_radius_mm=min(x["curvature_min"] for x in data["ns"].values()),former_clashes=old["errors"],open_result=data["errors"])
    final["dc"]=r=[power(folder,h,data) for h in meshes]
    (folder/"distribution_readback.json").write_text(json.dumps(final,indent=1,ensure_ascii=False),"utf8")
    print(final["logic"]["multipoint"],final["logic"]["nonconducting_case"],final["routing"]["min_radius_mm"])
    for q in r:print(q["max_A"],q["load"],q["charger"],max(z["drop_2A_V"] for z in q["motor"].values()))


if __name__=="__main__":
    p=Path(sys.argv[1])
    report(p,p.parent/sys.argv[2],[float(h) for h in sys.argv[3:]])
