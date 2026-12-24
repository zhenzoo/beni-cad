import sys
from layout_pack import FILE,PINS,NETS
from board_router import *
from copy import deepcopy
from hashlib import sha256
import z3


def board_logic(b):
    pins={p['ref']+'.'+str(p['pin']):p['net'] for p in b['pads']}
    out=[]
    def need(ref,*names):
        for i,net in enumerate(names):
            if pins.get(f"{ref}.{i+1}")!=net:out.append((ref,i+1,net))
    need("J1",*NETS)
    need("W","B0","B1","B2","B3","B4","KT")
    need("Q1","FUSED","FUSED","FUSED","CG","DD","DD","DD","DD","DD")
    need("Q2","PLUS","PLUS","PLUS","DG","DD","DD","DD","DD","DD")
    need("F1","B4","FUSED","HEATER")
    need("Q3","FET","B0","HEATER")
    need("R1","B0","MINUS")
    need("R4","CG","CHG")
    need("R5","DG","DSG")
    need("R6","PACK","PLUS")
    need("D1","KT","BAT")
    need("C4","PBI","B0")
    need("C6","SRN","SRP")
    need("R10","KM","SRN")
    need("R11","KG","SRP")
    need("R13","B0","KG")
    need("R14","MINUS","KM")
    need("U1",*PINS)
    need("U2","AUX","OV4","OV3","OV2","OV1","B0","REG","OVP","B0")
    need("R8","FUSE","FET")
    need("R9","OVP","FET")
    for i in range(4):
        n=4-i
        cell="KT" if n==4 else f"B{n}"
        for a,p in ((20,"VC"),(30,"OV")):
            need(f"R{a+i}",cell,p+str(n))
            need(f"C{10+(4 if a==30 else 0)+i}",p+str(n),p+str(n-1) if n!=1 else "B0")
        need(f"T{i+1}",f"TS{i+1}","B0")
        signal=NETS[2+i]
        need(f"R{40+i}",["MC","MD","PR","INT"][i],signal+"Z")
        need(f"R{44+i}",signal+"Z",signal)
    need("T5","BAT","PTC")
    for n,pair in enumerate(["AB","BA","BC","CB"]):need(f"L{n+1}",*["L"+s for s in pair])
    need("S1","DISP","B0")
    return out


def constraints():
    a,b,c,d=z3.Reals("a b c d")
    ctx=z3.Solver()
    ctx.add(*[z3.And(v>=3,v<=4.2) for v in [a,b,c,d]])
    nodes=[0,a,a+b,a+b+c,a+b+c+d]
    def test(model):
        ctx.push()
        ctx.add(z3.Or(*[z3.Or(p<=q,p-q>4.2) for q,p in zip(model,model[1:])],model[4]>16.8))
        res=ctx.check()
        ctx.pop()
        return str(res)
    ok=test(nodes)
    bad=test([0,a,a+b+c,a+b,a+b+c+d])
    assert (ok,bad)==("unsat","sat")
    return dict(cells_V=[3.,4.2],non_monotonic=ok,swap_taps=bad)


def run(job):
    b=json.loads(FILE.read_text("utf8"))
    path=WORK/job/"assembly.json"
    meta=json.loads(path.read_text("utf8"))
    installed=meta["pcbs"]["boards"]["BMS_Substrate"]
    names=dict(layers="stack_copper",stack_daylight="dielectric",parts="components",thickness="thickness_mm")
    for k in ["pads","routes","vias","copper","pin_order",*names]:
        if b[k]!=installed[names.get(k,k)]:raise ValueError((job,k,"assembly drift"))
    m=recover(b["copper"])
    check(b)
    assert not make_graph(m,b)
    assert not board_logic(b)
    short=dict(m)
    short[0,"MINUS"]=short[0,"MINUS"].union(LineString([(-8.2,27.15),(8.2,27.15)]).buffer(.1))
    pairs=[x for x in make_graph(short,b) if x[0]=="clearance" and set((x[1][1],x[2][1]))=={"MINUS","PLUS"}]
    assert pairs
    unplug=deepcopy(b)
    unplug["vias"]=[v for v in b["vias"] if v["net"]!="MC"]
    assert len(unplug["vias"])<len(b["vias"])
    opens=[x for x in make_graph(m,unplug) if x[:2]==("open","MC")]
    assert opens
    faults={}
    for ref,pin,alt in [("J1",1,"MINUS"),("T1",2,"TS1"),("R9",2,"NC"),("Q1",4,"DD"),("R11",1,"KM"),("C11",2,"B0")]:
        update=deepcopy(b)
        next(p for p in update["pads"] if p["ref"]==ref and p["pin"]==pin)["net"]=alt
        out=board_logic(update)
        assert out and out[0][:2]==(ref,pin)
        faults[ref]=out
    data=dict(layout_sha256=sha256(FILE.read_bytes()).hexdigest(),scope=b['status'],parts=len(b["parts"]),nets=len(set(p["net"] for p in b["pads"])),foil_layers=len(b['layers']),
        lands=len(b["pads"]),vias=len(b["vias"]),short_test=pairs,missing_plating=opens,pin_faults=faults,pack_limits=constraints(),
        note="Net continuity and stack arithmetic only. No overload timing, cell chemistry, fuse trip or short circuit test on the commercial product.")
    print(json.dumps(data,ensure_ascii=False))
    data["assembly_sha256"]=meta["sha256"]
    persist(data,WORK/job/"schematic.json")


if __name__=="__main__":
    run(sys.argv[1])
