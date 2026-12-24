from drive_fit import *
from hashlib import sha256
def mount_checks(raw,sets,bank):
    import copy
    circuits=json.loads((WORK/"head01"/"binding.json").read_text("utf8"))["links"]
    cables=json.loads((WORK/sets[-1]/"paths.json").read_text("utf8"))
    seen={}
    signals={}
    target=[]
    invalid=[]
    for k,r in raw.items():
        for m in r["mating_targets"]:
            if m not in raw:target.append([k,m])
        if r["volume_mm3"]<=0:invalid.append(k)
    if target or invalid:raise ValueError((target,invalid))
    for k in ("CPU","ISP","Sensor","EyeL","EyeR","Mic1","Mic2","Mic3","UWB"):
        source=ROOT/"cad/mfg_parts/head"/(k+".json")
        b=json.loads(source.read_text("utf8"))
        parts={p["ref"] for p in b["parts"] if p["install"] not in ("DNP","no solder")}
        mounted=set()
        total=0
        for r in raw.values():
            if r.get("card")!=k:continue
            d=r["detail"]
            if "ref" in d:mounted.add(d["ref"])
            if r.get("device"):mounted.add(r["device"])
            mounted.update(d.get("devices",[]))
            total+=r["solid_count"]
        if mounted!=parts:raise ValueError((k,parts-mounted,mounted-parts))
        seen[k]=dict(components=len(parts),bodies=total,model_sha=sha256(source.read_bytes()).hexdigest(),vias=len(b["vias"]))
    def check(path):
        n=path["name"]
        refs=path["endpoints"]
        links=[s for s in circuits if all(l.startswith(k+".") for k,l in zip(refs,s["terminals"][0]))]
        if len(links)!=1:return "no reference"
        if len(links[0]["terminals"])!=path["circuit_count"]:return "conductors"
        r=raw["Head_Flex_"+n+"_Lanes"]
        if path["circuit_count"]!=r["solid_count"]:return "copper"
        if path["edge_progress"]<=0:return "reverse fold"
        return None
    for p in cables:
        if check(p) is not None:raise ValueError(p)
        signals[p["name"]]=dict(terminals=p["circuit_count"],length=p["length_mm"],edge_progress=p["edge_progress"])
    if len(cables)!=len(circuits)-2:raise ValueError(len(cables))
    sample=copy.deepcopy(next(x for x in cables if x["name"]=="Image"))
    sample["circuit_count"]=28
    if check(sample)!="conductors":raise ValueError("pin count negative")
    cap="Head_WifiCap";ind="PCB_CPU_L106_Case"
    g,l,h=bank[cap]
    delta=np.array([.827,0.,0.])
    test={ind:bank[ind],cap:(g.translate(delta),l+delta,h+delta)}
    mutation=overlap_test(test,[cap],[ind],.00005,False)
    if len(mutation["hits"])!=1 or mutation["hits"][0][2]<.3:raise ValueError(mutation)
    return dict(cards=seen,flex=signals,contact_test="Image 28 pins detected as mismatch",cap_offset_hit=mutation["hits"],
            scope="Head cooling, shields, cables, supports against nine populated PCBs, and mutual fixture clearance. Static nominal meshes. Excludes cases, yaw, interface impedance, assembly yield and individual components inside each board.")


def space(sets):
    bank={}
    raw={}
    bundles={}
    for tag in sets:
        info=json.loads((WORK/tag/"assembly.json").read_text("utf8"))
        if sha256((WORK/tag/"assembly.FCStd").read_bytes()).hexdigest()!=info["sha256"]:raise ValueError(tag)
        bundles[tag]=info["sha256"]
        for meta,p,f,_ in read(tag):
            k=meta["id"]
            if k in raw:raise ValueError(k)
            raw[k]=meta
            shape=None
            if k.startswith("Head_"):
                shape=manifold(p,f)
                if shape.status()!=mf.Error.NoError or shape.volume()<=0:
                    print("shape",k,shape.status(),flush=True)
                    shape=None
            bank[k]=shape,p.min(axis=0),p.max(axis=0)
    keys=[k for k in raw if k.startswith('Head_')]
    plates=[k for k in raw if k.startswith('PCB_')]
    scan={"PCB_CPU_L106_Case"} if "PCB_CPU_L106_Case" in raw else set()
    for name in keys:
        g,lo,hi=bank[name]
        for o in plates:
            _,l,h=bank[o]
            if (np.minimum(hi,h)-np.maximum(lo,l)>.0001).all():scan.add(o)
    for tag in sets:
        package=np.load(WORK/tag/"assembly.npz")
        for line in json.loads((WORK/tag/"assembly.json").read_text("utf8"))["parts"]:
            o=line["id"]
            if o not in scan:continue
            pref=line["prefix"]
            g=manifold(package[pref+"v"],package[pref+"i"])
            if g.status()!=mf.Error.NoError or g.volume()<=0:
                print("shape",o,g.status(),flush=True)
                continue
            bank[o]=g,*bank[o][1:]
    failed=[k for k in keys+sorted(scan) if bank[k][0] is None]
    report=overlap_test(bank,keys,keys+sorted(scan),.00005,False)
    report.update(files=bundles,cad_shapes=len(raw),fixture=keys,invalid=failed,threshold_mm3=.00005)
    if not failed and "PCB_CPU_L106_Case" in raw:report.update(mount_checks(raw,sets,bank))
    for a,b,c,bb in sorted(report['hits'],key=lambda q:-q[2])[:38]:print(a,b,c,bb)
    print({k:len(report[k]) if isinstance(report[k],list) else report[k] for k in ("pairs","boolean_pairs","hits","unknown","invalid")})
    (WORK/sets[-1]/"mount.json").write_text(json.dumps(report,indent=1,ensure_ascii=False),"utf8")
    return report
if __name__=="__main__":
    a=space(sys.argv[1:])
    if a["unknown"] or a["invalid"] or a["hits"]:sys.exit(1)
