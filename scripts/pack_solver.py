import sys,json,math
import numpy as np
import shapely as sh
from scipy.sparse import coo_matrix,diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve
from pack_circuit import board_logic
from layout_pack import FILE,WORK,make_graph,recover,pad
from hashlib import sha256
import z3

PADS={
    "PLUS":(("Q2.1","Q2.2","Q2.3"),("J1.1","J1.2")),
    "MINUS":(("J1.8","J1.9"),("R1.2",)),
    "B4":(("W.5",),("F1.1",)),
    "B0":(("R1.1",),("W.1",)),
    "FUSED":(("F1.2",),("Q1.1","Q1.2","Q1.3")),
    "DD":(("Q1.9",),("Q2.9",))
}
CU=1.724e-5


def estimate(b,m,net,h,ports=None):
    u=max(20.,math.ceil(b["width"]*.5)+1.)
    w=max(31.,math.ceil(b["height"]*.5)+1.)
    ids=np.full((6,math.ceil(w*2/h),math.ceil(u*2/h)),-1,dtype=np.int32)
    sy,sx=ids.shape[1:]
    xgrid=np.arange(sx)*h-u
    ygrid=np.arange(sy)*h-w
    nodes=0
    yy,xx=np.ogrid[:sy,:sx]
    for i in range(6):
        if (i,net) not in m:continue
        shape=m[i,net]
        sh.prepare(shape)
        inside=sh.contains_xy(shape,xgrid[xx],ygrid[yy])
        c=int(inside.sum())
        ids[i][inside]=np.arange(nodes,nodes+c)
        nodes+=c
    start=[];end=[];cond=[]
    def edges(a,b,w):
        ok=(a>=0)&(b>=0)
        start.extend(a[ok].tolist());end.extend(b[ok].tolist());cond.extend([w]*int(ok.sum()))
    for i,s in enumerate(ids):
        g=b["layers"][i]/CU
        edges(s[:,1:],s[:,:-1],g)
        edges(s[1:,:],s[:-1,:],g)
    for via in b["vias"]:
        if via["net"]!=net:continue
        col=int(round((via["x"]+u)/h))
        row=int(round((via["y"]+w)/h))
        vs=ids[:,row,col]
        lo,hi=via.get("lo",0),via.get("hi",5)
        if min(vs[lo:hi+1])<0:raise ValueError((net,h,via,"missing via material"))
        for i in range(lo,hi):
            depth=b["stack_daylight"][i]+(b["layers"][i]+b["layers"][i+1])*.5
            start.append(vs[i]);end.append(vs[i+1]);cond.append(math.pi*(via["drill"]*.5)**2/(CU*depth))
    def terminal(names):
        js=[]
        for key in names:
            p=next(p for p in b["pads"] if p['ref']+"."+str(p["pin"])==key)
            assert p["net"]==net
            window=sh.contains_xy(pad(p).buffer(-.06),xgrid[xx],ygrid[yy])
            js.extend(ids[p.get("layer",0)][window].tolist())
        if not js or min(js)<0:raise ValueError(("terminal",names,net))
        return np.array(js)
    a,c=(terminal(k) for k in (PADS[net] if ports is None else ports))
    g=coo_matrix((cond,(start,end)),shape=(nodes,nodes)).tocsr()
    conductance=g+g.T
    _,cc=connected_components(conductance,directed=False)
    if len(set(cc[a].tolist()+cc[c].tolist()))!=1:raise ValueError(("disconnected",net,h))
    k=diags(np.asarray(conductance.sum(axis=0)).ravel())-conductance
    live=cc==cc[a[0]]
    live[a]=False
    live[c]=False
    v=np.zeros(nodes)
    v[a]=1.
    v[live]=spsolve(k[live,:][:,live],-(k@v)[live])
    i=k@v
    if not np.isfinite(v).all() or np.max(np.abs(i[live]))>1e-6 or abs(i[a].sum()+i[c].sum())>1e-6:raise ArithmeticError(net)
    amps=float(i[a].sum())
    if amps<=0:raise ArithmeticError(net)
    return dict(milliohm=1000./amps,nodes=nodes,dangling_pct=100.*float(np.count_nonzero(cc!=cc[a[0]]))/nodes,
                max_kcl_error=float(np.max(np.abs(i[live]))))


def timing():
    clk,C,R,Rs=z3.Reals("clock_khz C_pf pullup_ohm series_ohm")
    ts,th=z3.Reals("start_stop_free_ns hold_ns")
    tr=2.198*C*(R+Rs)/1000
    tf=2.198*C*(Rs+100)/1000
    low=500000./clk-tf
    high=500000./clk-tr
    signal=z3.Or(clk<10,clk>100,tr>1000,tf>300,low<4700,high<4000,high>50000,low-th-tr<250,th<300,ts<4700)
    def test(cpf,sample):
        z=z3.Solver()
        z.add(ts>=6000,th>=600,th<=620,clk>=sample*.99,clk<=sample*1.01,C>=45,C<=cpf,R>=2090,R<=2310,Rs>=285,Rs<=315,signal)
        status=z.check()
        return dict(prohibited=str(status),example=str(z.model()) if status==z3.sat else None)
    r=dict(inputs="Host-side pull-up 2.2 kΩ ±5%, 300 Ω series ±5%, 50% duty, ±1% clock, 600–620 ns hold, 100 Ω sink; design bounds only",
        scope="SLUSCS4C §7.33 normal mode. Host start/stop/free time 6 µs minimum. Excludes arbitration, analog threshold, firmware and transient fault behavior.",
        chosen_kHz=80,bus_pF=[45,140],normal=test(140,80),counter_clock=test(140,100),counter_cap=test(250,80))
    if r["normal"]["prohibited"]!="unsat" or any(r[k]["prohibited"]!="sat" for k in ("counter_clock","counter_cap")):raise ValueError(r)
    return r


def estimate_power(parts,pcb):
    def strip(name):
        p=parts[name]
        return 1000.*CU*p["volume_mm3"]/p["detail"]["csa"]**2
    terminal={}
    for key,ends in {"PLUS":(1,2),"MINUS":(8,9)}.items():
        rs=[strip(f"Battery_Link_{end:02d}") for end in ends]
        terminal[key]=1/sum(1/r for r in rs)
    bus=sum(terminal.values())
    taps=sum(strip("Pack_Tap_B"+n) for n in ("0","4"))
    nickel=1000.*6.99e-5*(2*(34.49-15.62)/4.66+2*9.65/4.7)/.15
    total=pcb+bus+taps+nickel
    resistances={"PCB":pcb,"connector_leads":bus,"end_taps":taps,"nickel_centres":nickel,"shunt":1.01,"FET_pair":4.6,"fuse":3.}
    guard=sum(resistances.values())
    cases=[]
    for i in [2.21/1.5,3.,8.,15.]:
        w=i*i*guard*.001
        cases.append({"load_A":i,"drop_mV":i*guard,"heat_W":w,"shunt_W":.00101*i*i,"max_K_per_W_for_20K_rise":20./w,
                      "missing_parallel_tab_extra_W":.001*terminal["PLUS"]*i*i})
    return dict(milliohm=resistances,conductors_only_mohm=total,modeled_sum_mohm=guard,cases=cases,
        inputs="Cu 17.24 nΩ m, Ni 69.9 nΩ m at room temperature. Uniform strips, ideal welds. SLPS489A 25 °C at 10 V gate, 25 A drain. ITV4030 L1415 max column. Shunt nominal +1%.",
        limitations="Design scenarios only. 2.21/1.5 A is a runtime equivalent, not measured. Excludes weld, blade, cell, board interface, temperature dependence and local heat spreading. No fuse trip, thermal or abuse rating.")


def run(job):
    b=json.loads(FILE.read_text("utf8"))
    root=WORK/job
    meta=json.loads((root/"assembly.json").read_text("utf8"))
    schematic=json.loads((root/"schematic.json").read_text("utf8"))
    if meta["sha256"]!=schematic["assembly_sha256"] or sha256(FILE.read_bytes()).hexdigest()!=schematic["layout_sha256"]:raise ValueError(job)
    m=recover(b["copper"])
    if make_graph(m,b) or board_logic(b):raise ValueError("Circuit")
    grids=[]
    for h in (.124,.094):
        nets={k:estimate(b,m,k,h) for k in PADS}
        grids.append(dict(pitch_mm=h,domains=nets,series_mohm=sum(n['milliohm'] for n in nets.values())))
    r=grids[-1]["series_mohm"]
    error=abs(grids[0]["series_mohm"]/r-1.)
    if error>.03:raise ValueError(error)
    results=dict(assembly_sha256=meta["sha256"],calculation="Finite volume on exported copper, equipotential pad windows, filled vias as axial cylinders. Isolated raster fringe samples excluded.",
        grids=grids,series_relative_change=error,timing=timing(),power=estimate_power({p["id"]:p for p in meta["parts"]},r))
    (root/"dc_timing.json").write_text(json.dumps(results,indent=1,ensure_ascii=False),encoding="utf8")
    print(r,error,results["power"],results["timing"],flush=True)


if __name__=="__main__":
    run(sys.argv[1])
