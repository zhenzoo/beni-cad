import assembly_service as service
from assembly_release_check import Plan,cable,scheduled,screws,z3
from assembly_layout import *
from assembly_take import PORTS,PANEL,shift
from dataclasses import replace

def check_intervals(t):
    x=z3.Real("disassembly_time")
    test=z3.Solver()
    test.add(x>=0,x<=1,z3.Or(*[z3.And(x>=b,x<a) for a,b in t.values()]))
    return str(test.check())

def run():
    doc=get(STAGE/"layout.json")
    base=Plan(tuple(doc["spacing"]))
    p=service.adapt(Plan(tuple(doc["spacing"])))
    if p.ids!=service.tracks():raise ValueError("assembly identity")
    s=p.apply(0.)
    assembly={k:transformed(p.corners[k],p.ref[r.peg]) for k,r in p.ids.items()}
    delta=max(float(abs(assembly[k]-s[k]).max()) for k in s)
    if delta>1e-7 or len(s)!=get(PANEL)["variants"]["standard"]["members"]:raise ValueError("home pose")
    tests={}
    for side in ["Left","Right"]:
        for role in ["A","B","GND","VM"]:
            for a in ["Hip","Knee"]:
                k=a+"_Drop_"+role+"_"+side
                tests[k]=cable(p,p.ids,k,a+"_Drop_Solder_"+side,"PDB_Port_"+side[0]+"_"+a.upper()+"_Crimp")
    for role in ["A","B","GND","VM"]:
        k="Gimbal_In_"+role
        next_k="Head_Yaw_Wire_In_"+role
        a=p.parts[k]["detail"]["guide"][-1]
        b=p.parts[next_k]["detail"]["guide"][0]
        if np.linalg.norm(np.subtract(a,b))>1e-5:raise ValueError(("detached feed",a,b))
        tests[k]=cable(p,p.ids,k,next_k,"PDB_Port_GIM_Crimp")
    changed=dict(p.ids)
    k="Gimbal_In_A"
    changed[k]=replace(changed[k],steps=((.459,.691,0.,0.,88.),(.714,.901,0.,0.,-9.)))
    changed["PDB_Port_GIM_Crimp"]=replace(changed["PDB_Port_GIM_Crimp"],steps=changed[k].steps+changed["PDB_Port_GIM_Crimp"].steps[-1:])
    before=cable(p,changed,k,"Head_Yaw_Wire_In_A","PDB_Port_GIM_Crimp")
    if before["solder_drift_mm"]<15:raise ValueError("lost negative")
    worst=max(max(t["plug_drift_mm"],t["solder_drift_mm"]) for t in tests.values())
    strain=max(t["guide_length_delta_mm"] for t in tests.values())
    print("Wires",len(tests),"anchor delta",worst,"guide delta",strain,"old error",before,flush=True)
    if worst>.001 or strain>.03:raise ValueError({k:t for k,t in tests.items() if max(t["plug_drift_mm"],t["solder_drift_mm"])>.001 or t["guide_length_delta_mm"]>.03})
    bolts=screws(p)
    prior=get(service.origin.PROOF)
    history=scheduled(base,screws(base))
    if history!=prior["intervals"]:raise ValueError("timing baseline")
    if set(bolts)!=set(prior["fasteners"]):raise ValueError("missing fastener")
    for k,item in bolts.items():
        if abs(item["finish"]-prior["fasteners"][k]["finish"])>1e-7:raise ValueError(k)
    limits={k:r for k,r in history.items() if not k.startswith("Fastener_Motor_Deck_") and k not in ("wire before hip","wire before leg")}
    margins={}
    for d,side in ((1.,"Left"),(-1.,"Right")):
        joint="Hip_Flange_"+side
        shoulder=service.CLIP+side
        body="Hip_Dust_Cowl_"+side
        shaft="Hip_Journal_"+side
        bolts_k=service.BOLTS+side
        pins="Hip_Pulley_Shear_Dowels_"+side
        race="Hip_Bearing_Inner_Race_"+side
        if p.ids[shaft].steps or p.ids["Hip_Drive_Motor_"+side].steps:raise ValueError("drive shifted")
        flange=p.ids[joint]
        shell=p.ids[body]
        bolts_t=p.ids[bolts_k]
        if bolts_t.steps[1:]!=flange.steps or p.ids[pins].steps!=flange.steps:raise ValueError("flange mount")
        if p.ids[shoulder].steps!=shell.steps or p.ids[race].steps!=shell.steps:raise ValueError("stack")
        if any(d*y<0 or x or z for t in (flange,shell,bolts_t) for a,b,x,y,z in t.steps):raise ValueError("axial motion")
        limits["unplug "+side]=[.398,bolts_t.steps[0][0]]
        limits["bolts "+side]=[bolts_t.steps[0][1],flange.steps[0][0]]
        limits["retaining ring "+side]=[.456,shell.steps[0][0]]
        limits["cover "+side]=[shell.steps[0][1],min(p.ids[k].steps[0][0] for k in ("Rear_Service_Cover","Front_Torso_Shell"))]
        def span(k):
            values=d*assembly[k][:,1]
            return values.min(),values.max()
        def stroke(t,q):return d*shift(t,q)[1]
        def radius(k,opened=False):
            rec=p.parts[k]
            with np.load(service.origin.WORK/rec["document"]/"assembly.npz") as mesh:
                v=mesh[rec["prefix"]+"v"].astype("f8")
            if opened:v=service.deformed(k,v,.457)
            rad=np.hypot(v[:,0],v[:,2])
            return rad.min(),rad.max()
        start=shell.steps[0][0]
        grid=np.linspace(start,1.,2049)
        lower=min(stroke(flange,a)-stroke(shell,b) for a,b in zip(grid,grid[1:]))
        clear=span(shaft)[1]
        ring=radius(shoulder,True)
        h={"bolt_mm":span(bolts_k)[0]+stroke(bolts_t,flange.steps[0][0])-clear,
           "dowel_mm":span(pins)[0]+stroke(flange,start)-clear,
           "clip_inner_mm":ring[0]-19.997,
           "clip_outer_mm":radius(body)[0]-ring[1],
           "inner_race_mm":radius(race)[0]-19.997,
           "flange_mm":lower+span(joint)[0]-span(body)[1],
           "end_mm":span(race)[0]+stroke(shell,1.)-clear}
        if min(h.values())<=0. or radius(shoulder)[0]>=19.997:raise ValueError(("clearance",h))
        if span(bolts_k)[0]>=clear or span(pins)[0]>=clear:raise ValueError("weak control")
        margins[side]=h
    if check_intervals(limits)!="unsat" or check_intervals(dict(limits,**{"bolts Left":[service.SEPARATE,service.CUT]}))!="sat":raise ValueError("temporal proof")
    clearances={}
    for line in PORTS:
        k="PDB_Port_"+line
        opened=p.apply(.399,lambda a:a in [k,k+"_Latch",k+"_Crimp"])
        margin=opened[k][:,0].min()-max(opened[a][:,0].max() for a in [k+"_Latch",k+"_Crimp"])
        if margin<=0:raise ValueError((k,margin))
        clearances[k]=float(margin)
    out=service.CERT.with_name("closure.json")
    dump(out,dict(assembly=sha(service.origin.PROOF),geometry=sha(service.CERT),sources={str(f.relative_to(service.ROOT)):sha(f) for f in [Path(__file__),service.ROOT/"scripts/assembly_release_check.py",service.ROOT/"cad/hip_output.py",service.ROOT/"cad/assembly_service.py"]},intervals=limits,axial=margins,flex=tests,return_mm=delta,bolts=bolts,ports=clearances,old_drift=before,scope="Nominal motion. No production tolerances, spring stresses, thread cut, wire retermination or factory repair sequence."))
    print(len(limits),len(bolts),len(tests),delta,margins,clearances)

if __name__=="__main__":run()
