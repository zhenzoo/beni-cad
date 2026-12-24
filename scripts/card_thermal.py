from board_proof import *
def bank(job):
    p=WORK/job
    mesh=np.load(p/"assembly.npz")
    return {r["id"]:(mesh[r["prefix"]+"v"],r) for r in load(p/"assembly.json")["parts"]}
def run():
    case=load(WORK/"carrier05"/"mount.json")
    if any(case[t] for t in ("hits","invalid","unknown")):raise ValueError(case.keys())
    stack=bank("carrier05")|bank("die05")|bank("die04")|bank("socket01")
    out={}
    for name,chip,plate,fins in (("Head_X5Pad","PCB_CPU_U1_Case","Head_X5Plate","Head_X5Fins"),("Head_ISPpad","PCB_ISP_U1_Case","Head_ISPplate","Head_ISPfins")):
        v,r=stack[name]
        x=stack[chip][0]
        y=stack[plate][0]
        e=stack[fins][0]
        depth=float(np.ptp(v[:,2]))
        errors=[float(a[:,2].min()-b[:,2].max()) for a,b in ((v,x),(y,v),(e,y))]
        if max(map(abs,errors))>.002:raise ValueError((name,errors))
        area=r["volume_mm3"]/depth
        if any(v[:,i].min()<x[:,i].min() or v[:,i].max()>x[:,i].max() for i in [0,1]):raise ValueError(("contact area",name))
        out[chip]=dict(contacts=[name,plate,fins],gap_mm=errors,thickness=depth,area_mm2=area,interface_K_per_W=[dict(assumed_W_mK=k,resistance=1000*depth/(k*area)) for k in [1.,3.,6.]])
    data=load(WORK/"socket01"/"terminal.json")
    for k,s in data.items():
        assert stack[k+"Fingers"][1]["solid_count"]==s["contacts"] and all(abs(n)<.000001 for n in s["pair_overlap"])
    f=load(WORK/"drive_check01"/"layout_fit.json")
    if f["hits"] or f["unknown"]:raise ValueError("esc")
    report=dict(thermal=out,sockets=data,actuator_heights={k:f[k] for k in ["parts","boolean_pairs","hits","unknown"]},
         source=case["files"],scope="Pad slab conduction and contact planes. No measured thermal conductivity, heatsink-to-air resistance or junction temperature. Nominal insertion, solder and plug envelopes only. No tolerance survey or cycle testing.")
    (WORK/"head01"/"interfaces.json").write_text(json.dumps(report,indent=1),"utf8")
    print(out,len(data),sum(row["contacts"] for row in data.values()))
if __name__=="__main__":run()
