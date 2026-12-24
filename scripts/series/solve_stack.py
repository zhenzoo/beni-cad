from pathlib import Path
import json
import sys
from copy import deepcopy
import numpy as np
from archive_stack import ROOT,HISTORY,BOARDS,SHEETS,NAMES,read,sha

sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"cad")]
import z3
import head_copper as hc
import head_binding as hb
import head_process as hp
import board_proof as bp
import flow_timing as ft


def perturb(cards,terms):
    sample=deepcopy(cards["CPU"])
    pins=sorted([p for p in sample["pads"] if p["ref"]=="JI" and p["net"] in ("XUSB+","XUSB-")],key=lambda p:int(p["pin"]))
    assert [int(p["pin"]) for p in pins]==[26,27]
    assert [p["net"] for p in pins]==["XUSB-","XUSB+"]
    pins[0]["net"],pins[1]["net"]=pins[1]["net"],pins[0]["net"]
    _,err=hb.bridge(dict(cards,CPU=sample))
    assert len(err)==2 and {q[1] for q in err}=={"CPU.JI.26","CPU.JI.27"}
    q=cards["Sensor"]
    copper=hc.recover(q["copper"])
    lost={k:p for k,p in copper.items() if k[0]!=3}
    assert len(lost)<len(copper)
    faults,state=hc.topology(q,lost)
    assert any(f[0]=="via" and f[1]==3 for f in faults)
    result=bp.controls(cards)
    assert terms[1]["reversal"] and terms[2]["reversal"]
    result["pair_flip"]=err
    result["absent_foil"]=dict(foil=4,segments=len(copper)-len(lost),
        unmatched=sum(v[0]=="via" and v[1]==3 for v in faults),faults=len(faults),sample=faults[:3],remaining=state)
    return result


def sizes(cards):
    sensor=cards["Sensor"]
    pads=sorted([p for p in sensor["pads"] if p["ref"]=="JF" and str(p["pin"]).isdigit()],key=lambda p:int(p["pin"]))
    assert len(pads)==27 and np.allclose(np.diff([m["x"] for m in pads]),.4)
    assert abs(pads[26]["x"]-pads[0]["x"]-10.4)<1.e-6
    release=[]
    b=cards["ISP"]
    u=next(u for u in b["parts"] if u["ref"]=="U4")
    pad=next(p for p in b["pads"] if p["ref"]=="U4" and p["pin"]=="A1")
    w=hp.stencil(pad,"reflow")[0]
    for t in np.arange(.080,.069,-.001):
        release.append([round(float(t)*1000),float(w.area/(t*w.length))])
    assert release[0][1]<.66<release[-1][1]
    assert abs(round(release[-1][1],4)-pad["release_area_ratio"])<1.e-7
    return dict(pitch=pads[1]["x"]-pads[0]["x"],span=pads[-1]["x"]-pads[0]["x"],count=len(pads),
        paste=release,pin=[pad["x"],pad["y"]],area=w.area,perimeter=w.length,chip=u["label"])


def timing(cards):
    claims=read(SHEETS/"flow_timing.json")
    wires=ft.physical(cards)
    assert wires["matched_pins"]==150 and len(wires["contacts"])==121
    bad,rules,facts=ft.scenario()
    assert not bad and set(rules)==set(claims["claims"])
    assert z3.Solver().check(*facts)==z3.sat
    check=z3.Solver()
    check.add(*facts,z3.Not(z3.And(*rules.values())))
    assert check.check()==z3.unsat
    fail={}
    for scenario,rule in [("raw_on_usb","media_path"),("lane","raw_lane"),("sd_setup","sdio_drive"),("drop","deadline_2")]:
        found,_,_=ft.scenario(scenario)
        assert rule in found
        fail[scenario]=found
    out=3840*2160*60*10/1.e6
    need=out*1.2
    coded=120+.256+24.
    limit=480*.60
    assert 4000<need<8000 and coded<limit<out
    margin=[[x,20-10.5-x-.45-6.] for x in np.linspace(.3,4.6,87)]
    assert min(q[1] for q in margin if q[0]<=2.6)>0.>margin[-1][1]
    return dict(domain="sat",violation=str(check.check()),claims=sorted(rules),negatives=fail,matched=wires["matched_pins"],
        endpoints=len(wires["contacts"]),raw=out,need=need,coded=coded,limit=limit,margin=margin,z3=z3.get_version_string())


def run(dest):
    info=json.loads(str(np.load(HISTORY)["meta"]))
    cards,hashes=ft.read_cards()
    assert hashes==read(SHEETS/"flow_timing.json")["input_hashes"]
    out=dict(history=sha(HISTORY),designs=hashes,stats={})
    pairs=[]
    for k in NAMES:
        b=cards[k]
        target=info["cards"][k]
        assert hashes[k]==target["digest"]
        assert len(b["parts"])==target["components"]
        assert not hb.audit(b)
        assert not hp.fit(b)
        faults,s=hc.topology(hc.dc_net(b),hc.recover(b["copper"]))
        assert not faults and s["islands"]==s["reachable"] and len(b["copper"])==s["islands"]
        assert s["contacts"]==target["solder"]+target["logical"]
        s.update(vias=len(b["vias"]),layers=len(b["layers"]),components=len(b["parts"]))
        out["stats"][k]=s
        for net,vals in b["matched"].items():
            mate=vals["with_net"]
            distances=[hc.length(b,u) for u in (net,mate)]
            delta=abs(distances[0]-distances[1])
            assert np.allclose(distances,vals["mm"],rtol=0.,atol=.000006)
            assert abs(delta-vals["after"])<=.000006
            pairs.append(dict(board=k,net=net,mate=mate,delta=delta,length=distances,initial=vals["before"]))
        print(k,s,flush=True)
    out["pairs"]=sorted(pairs,key=lambda q:-q["delta"])
    assert len(pairs)==32
    best=min(info["tune"],key=lambda t:t[1])
    assert abs(best[1]-out["pairs"][0]["delta"])<.0000051
    out["design_positions"]=sum(s["components"] for s in out["stats"].values())
    out["testpads"]=sum(q["pkg"]=="TP" for k in NAMES for q in cards[k]["parts"])
    out["antenna"]=sum(q["pkg"]=="IFA" for k in NAMES for q in cards[k]["parts"])
    out["dnp"]=sum(q["install"]=="DNP" for k in NAMES for q in cards[k]["parts"])
    out["parts"]=sum(q["install"] not in ("DNP","no solder") for k in NAMES for q in cards[k]["parts"])
    assert out["parts"]+out["testpads"]+out["antenna"]+out["dnp"]==out["design_positions"]
    out["pins"]=sum(s["solder"] for s in info["cards"].values())
    out["limits"]=sum(s["logical"] for s in info["cards"].values())
    assert [out["parts"],out["pins"],out["limits"]]==[827,2995,351]
    wires,err=hb.bridge(cards)
    assert not err
    out["mating"]=wires
    out["negative"]=json.loads(json.dumps(perturb(cards,wires)))
    for k,v in info["controls"].items():
        assert v==out["negative"][k],(k,v,out["negative"][k])
    out["land"]=sizes(cards)
    out["timing"]=timing(cards)
    assert out["land"]["count"]==len(wires[2]["terminals"]) and len(wires[1]["terminals"])==28
    out["ram"]={}
    for k,ref in info["ref"].items():
        q=next(v for v in ref["rows"] if v["pkg"].startswith("BGA200"))
        out["ram"][k]=[q["x"],q["y"]]
        u,v=[next(v for v in cards["CPU"]["parts"] if v["ref"]==z) for z in ("U1","U2")]
        assert np.allclose([v["u"]-u["u"],v["v"]-u["v"]],out["ram"][k])
    out["bypass"]=sum(q.get("location_basis")=="X5 V1P2 STEP" for q in cards["CPU"]["parts"])
    assert out["bypass"]==166
    print(out["negative"],out["pairs"][0],out["land"],flush=True)
    with dest.open("x",encoding="utf8") as f:
        json.dump(out,f,ensure_ascii=False,indent=1)
    print(dest.name,dest.stat().st_size,flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]))
