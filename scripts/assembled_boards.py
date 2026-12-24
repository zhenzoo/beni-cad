from drive_fit import WORK
from assembly_sources import *
from board_proof import base,controls,hb,hp
import head_copper as hc
from copy import deepcopy
from pathlib import Path
import time
def boards(documents):
    table={}
    for d in documents.values():table.update(d["pcbs"]["boards"])
    return table
def audit():
    members,docs,_=installed()
    r={k:a for k,(j,a) in members.items()}
    pcbs=boards(docs)
    legacy=base(pcbs,r,"esc03L","esc02R")
    head={}
    aux={}
    measurements={}
    for k,entry in pcbs.items():
        if "package_source" not in entry:continue
        src=ROOT/entry["package_source"]
        if sha(src)!=entry["digest"]:raise ValueError(k)
        card=get(src)
        code=card["id"]
        if src.parent.name=="head":head[code]=card
        elif src.parent.name=="interfaces":aux[code]=card
        else:raise ValueError(src)
        copper=hc.recover(card["copper"])
        issues,stats=hc.topology(hc.dc_net(card),copper)
        if issues or stats["islands"]!=stats["reachable"]:raise ValueError((code,issues[:3]))
        if code in head:
            faults=hb.audit(card)
            if faults:raise ValueError((k,faults[:2]))
            errs=hp.fit(card)
            if errs:raise ValueError((k,errs[:3]))
        source,part=members[k]
        prefix="PCB_"+code+"_"
        layers=[r[prefix+"Copper_"+str(i+1).zfill(2)] for i in range(len(card["layers"]))]
        members_here=[m for m in r.values() if m.get("card")==code]
        wrapped=[m["id"] for m in members_here if m["material_key"]=="SAC305"]
        if not wrapped and card["parts"]:raise KeyError(k)
        copper_layers=[]
        for i,layer in enumerate(layers):
            if layer["material_key"]!="CU_ED":raise ValueError(layer["id"])
            copper_layers.append(dict(layer=i+1,id=layer["id"],volume_mm3=layer["volume_mm3"],thickness_mm=card["layers"][i],traces=sum(t["layer"]==i for t in card["routes"])))
        if any(not x["valid"] for x in members_here):raise ValueError(k)
        measurements[code]=dict(stats,boards=[k],thickness_mm=card["thickness"],solder=wrapped,source=entry["package_source"],sha=entry["digest"],layers=copper_layers)
        print(k,stats["contacts"],len(wrapped),len(copper_layers),flush=True)
    links,defects=hb.bridge(head)
    if defects:raise ValueError(defects)
    tests=controls(head)
    pins=sorted([*sum((x["boards"] for x in legacy.values()),[]),*sum((x["boards"] for x in measurements.values()),[])])
    if pins!=sorted(pcbs):raise ValueError((len(pins),set(pins)^pcbs.keys()))
    dump(AS_BUILT/"copper_audit.json",dict(assembly={j:q["sha256"] for j,q in docs.items()},chassis=legacy,systems=measurements,links=links,negative=tests,boards=pins))
    print("geometry",len(pins),len(links),list(tests))
if __name__=="__main__":audit()
