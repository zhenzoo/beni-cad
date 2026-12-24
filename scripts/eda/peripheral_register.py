from beni_stack import need
from peripheral_paths import model


def variants():
    names={"PDB_Carrier_Board":"bc2","BMS_Substrate":"gauge_4s","Stereo_Bridge":"Pair",
           "Inertial_Mezzanine":"IMU","Charging_Edge_Card":"Charge","Head_FanPcb":"Fan"}
    for code in "CPU ISP Sensor UWB Yaw Encoder Mic1 Mic2 Mic3 EyeL EyeR".split():
        names["PCB_"+code+"_Core"]=code
    for side in ("Left","Right"):
        names["Stereo_Sensor_PCB_"+side]="EyeCam"+side[0]
        names["Wheel_Star_Laminate_"+side]=None
        for motor,name in [("Hip","foc_8323"),("Knee","foc_knee"),("Wheel","wheel")]:
            names[motor+"_ESC_Substrate_"+side]=name+"_"+side.lower()
    return names


def check_physical(row):
    copper=row["copper_mm"]
    gaps=row["dielectric_mm"]
    n=row["layers"]
    need(n==len(copper)==len(gaps)+1 and all(q>0 for q in copper+gaps),"active layers")
    need(len(row["active"])==n and len(set(row["active"]))==n,"active order")
    need(abs(2*row["mask_mm"]+sum(copper)+sum(gaps)-row["finished_mm"])<1.e-6,"stack sum")
    need(abs(sum(copper[1:-1])+sum(gaps)-row["core_mm"])<1.e-6,"core sum")
    need(abs(row["recorded_core_mm"]-row["core_mm"])<=row["rounding_mm"],"CAD core mismatch")
    need(row["release"] is False,"production hold")
    if "_ESC_Substrate_" in row["instance"]:
        need(row["skip"]==([] if row["instance"].startswith("Wheel") else ["R7"]),"termination population")


def register(graph):
    inventory=model.get(model.AS_BUILT/"board_register.json")
    data=inventory["boards"]
    copper=model.get(model.AS_BUILT/"copper_audit.json")
    reference=model.get(model.AS_BUILT/"installed_fv.json")
    need(model.sha(model.AS_BUILT/"board_register.json")==reference["checksums"]["board_register"],
         "changed board register")
    cards,hashes=model.read()
    need(hashes==graph["files"],"model version")
    entries,versions,_,_=model.model()
    bindings=variants()
    need(set(bindings)==set(data)==set(copper["boards"]) and
         len(bindings)==inventory["count"]==graph["installed"]["boards"],"PCB instance mismatch")
    sources={v.replace("wheel_","foc_8323_") for v in bindings.values() if v}
    need(sources==set(cards)==set(hashes),"PCB variant mismatch")
    parts=[]
    lands=[]
    stack=[]
    for name,network in bindings.items():
        reg=data[name]
        item=entries[name][1]
        need(item["dims_mm"]==reg["size"] and reg["art"] and reg["mates"]==item["mating_targets"],
             "CAD ancestry "+name)
        job=reg["job"]
        need(job==entries[name][0],"instance job "+name)
        recorded=reg["size"][{"XY":2,"YZ":0,"XZ":1}[reg["frame"]]]
        row=dict(instance=name,net_id=network,frame=reg["frame"],assembly=job,
                 roles=reg["roles"],mount=reg["mount"],mates=reg["mates"],
                 recorded_core_mm=recorded,assembled_box_mm=reg["size"],
                 layers=reg["layers"],pads=reg["lands"],installed=reg["components"],
                 vias=reg["vias"],nets=reg["nets"],skip=reg.get("DNP",[]),
                 release=False,archive=versions[job]["sha256"])
        if network:
            base=network.replace("wheel_","foc_8323_")
            card=cards[base]
            cu=card["layers"]
            gaps=card["stack_daylight"]
            w,h=card["width"],card["height"]
            thickness=card["thickness"]
            mask=card["process"]["mask"] if "process" in card else .024
            need(len(card["pads"])==reg["lands"] and len(card["vias"])==reg["vias"] and
                 len(card["parts"])-len(row["skip"])==reg["components"],"CAD assembly counts "+name)
            refs=[p["ref"] for p in card["parts"]]
            need(len(set(refs))==len(refs) and set(refs)==set(reg["refs"]) and
                 set(row["skip"])<=set(refs),"reference coverage "+name)
            for part in card["parts"]:
                parts.append([name,network,part["ref"],part["label"],part.get("pkg"),
                              "DNP" if part["ref"] in row["skip"] else "candidate",
                              *[part.get(k) for k in ("layer","u","v","angle","du","dv","height","install")]])
            for p in card["pads"]:
                lands.append([network+"."+p["ref"]+"."+str(p["pin"]),p["net"],p["x"],p["y"],p.get("layer"),
                              p.get("w"),p.get("h"),p.get("kind"),name])
            row.update(artwork=base,source=hashes[base],board_uv_mm=[w,h],finished_mm=thickness,mask_mm=mask,
                       outline=card.get("outline"),holes=card.get("holes"),radius=card.get("radius"),corner=card.get("corner"),
                       active=list(range(len(cu))),rounding_mm=.00501 if "process" not in card else .00002)
        else:
            raw=versions[job]["pcbs"]["boards"][name]
            cu=reg["copper_thickness_mm"]
            gaps=reg["dielectric_thickness_mm"]
            need(cu==raw["stack"][::2] and gaps==raw["stack"][1::2] and
                 reg["layout_planes"]==raw["active_layers"] and len(raw["pads"])==reg["lands"],
                 "passive laminate "+name)
            row.update(artwork=None,source=reg["sha"],board_uv_mm=None,mask_mm=0,
                       finished_mm=abs(raw["end_y"]-raw["start_y"]),active=reg["layout_planes"],rounding_mm=.00501,
                       outline=None,holes=None,radius=raw["radius"],bore=raw["hole"])
        row.update(copper_mm=cu,dielectric_mm=gaps,core_mm=round(sum(cu[1:-1])+sum(gaps),7))
        check_physical(row)
        stack.append(row)
    need(len(lands)==len({p[0] for p in lands})==graph["installed"]["pads"],"pad count")
    pins={k:v for k,v,*_ in lands}
    for row in graph["pairs"]:
        for s in ("a","b"):
            need(pins[row["port_"+s]]==row["net_"+s],"unmatched terminal")
    allnets={k.split(".")[0]+":"+n for k,n in pins.items() if n}
    for path in [*graph["original"].values(),*graph["expanded"].values()]:
        for a,b in zip(path,path[1:]):
            need(all(n in pins or n in allnets for n in (a,b)),"unresolved link")
            if ":" in a or ":" in b:
                node,point=(a,b) if ":" in a else (b,a)
                need(point.split(".")[0]+":"+pins[point]==node,"local net")
            else:
                need(any({e["port_a"],e["port_b"]}=={a,b} for e in graph["pairs"]),"physical join")
    return stack,parts,lands
