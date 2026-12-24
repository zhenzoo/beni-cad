from head_copper import *
from head_binding import audit,bridge,pack as reference_box
from collections import Counter
from shapely import affinity
from shapely.geometry import MultiPolygon
from PIL import Image,ImageDraw,ImageFont

ASSEMBLY=OUTPUT/"head"
RECORDS={
    "VSON":"TI THVD1450 DRB0008F candidate",
    "DIPLEX":"AIC8800D40X2 Fig 10, pin assignment per FLT18D254959D-3206B. Footprint approximation.",
    "DBV":"TI TLV755P p3 pin order, DBV mechanical estimate.",
    "SD":"microSD contact role order, generic 8+detect, candidate reverse-side holder",
    "IFA":"fcc/ant_gain_1.pdf p2 trace dimensions. Feed direction and radiating stub adjusted to board.",
    "WIRE":"Hand-soldered and strain relief. Landing area only.",
    "FT":"Flex tab, solder-bonded. No detachable connector.",
    "TAIL":"Bonded polyimide tail and ACF.",
    "ZIF":"Inferred contacts, pitch and locking bar. No vendor pattern.",
    "XTAL":"Reference oscillator or crystal, supplier open",
    "IPEX":"RF socket, mating envelope approximated. RF coax specification per FCC.",
    "TP":"ENIG test pad",
    "0402":"1005 metric, 0402 imperial",
    "0201":"0603 metric, 0201 imperial"
}
BLOCK={"X5","A350","OV50H"}
def footprint(p):
    land=land_shape(p)
    if p["kind"]=="acoustic":
        xy=Point(p["x"],p["y"])
        return xy.buffer(.8345,quad_segs=20).difference(xy.buffer(.48,quad_segs=20))
    return land.buffer(.028,quad_segs=4,join_style='mitre')

def method(q):
    tag=q["pkg"]
    if q["label"]=="DNP":return "DNP"
    if tag in BLOCK:return "die attach" if tag=="OV50H" else "BGA envelope"
    if tag in ("WIRE","UWB"):return "hand solder"
    if tag in ("TP","IFA"):return "no solder"
    if tag=="TAIL":return "ACF"
    if tag=="FT":return "hot bar"
    return "reflow"

def stencil(p,process):
    if process!="reflow":return []
    g=land_shape(p)
    if p["kind"] in ("cross","thermal"):
        x,y=p["x"],p["y"]
        dx,dy=(p["w"],4.6 if p["kind"]=="cross" else p["h"])
        n,m=math.ceil(dx/1.19),math.ceil(dy/1.19)
        out=[]
        clip=g.buffer(-.034)
        for i in range(n):
            for j in range(m):
                a=x+(i-(n-1)*.5)*dx/n
                b=y+(j-(m-1)*.5)*dy/m
                pane=box(a-dx/n*.399,b-dy/m*.399,a+dx/n*.399,b+dy/m*.399)
                out.extend(z for z in shapes(clip.intersection(pane)) if z.area>.024)
        return out
    if p["kind"]=="acoustic":return [g.buffer(-.015)]
    return [affinity.scale(g,.936,.936)]

def evidence(q):
    name=q["pkg"]
    if name in CIRCUITS:
        if name in BLOCK:return "boundary only"
        return "datasheet candidate"
    if q.get("location_basis"):return "reference STEP position, layout adapted"
    return "reconstruction"

def land_rules(b):
    byref={q["ref"]:q for q in b['parts']}
    for q in b["parts"]:
        q["install"]=method(q)
        q["orientation"]=dict(turn_deg=q["angle"],mirrored_x=q["layer"]>0)
        q["footprint_source"]=q["pkg"] if q["pkg"] in CIRCUITS else RECORDS.get(q["pkg"],"nominal component envelope")
    lowgap=20.
    lowratio=200.
    worst=[]
    groups=defaultdict(list)
    summaries={}
    for p in b['pads']:
        q=byref[p["ref"]]
        project=q["install"]
        fn=evidence(q)
        p["basis"]=fn
        p["mask_open"]=p["kind"] not in ("limit","launch")
        if p["mask_open"]:
            groups[p["layer"]].append((nt(p),footprint(p)))
        windows=stencil(p,project)
        p["paste_apertures"]=len(windows)
        if not windows:continue
        vol=sum(g.area for g in windows)*b["process"]["stencil"]
        ratio=min(g.area/(b["process"]["stencil"]*g.length) for g in windows)
        lowratio=min(ratio,lowratio)
        p.update(paste_mm3=round(vol,7),release_area_ratio=round(ratio,4))
        if ratio<.66:worst.append((nt(p),round(ratio,4)))
        if not all(footprint(p).covers(g) for g in windows):raise ValueError((nt(p),"paste"))
        if p["kind"] in ("cross","thermal"):
            r=sum(g.area for g in windows)/land_shape(p).area
            summaries[nt(p)]=dict(apertures=len(windows),coverage=round(r,4))
            if not .44<r<.76:raise ValueError(("window",p["ref"],r))
    for l,entries in groups.items():
        a=[p for name,p in entries]
        for x,y in STRtree(a).query(a,predicate="dwithin",distance=1.2).T:
            if x>=y:continue
            dist=a[x].distance(a[y])
            if dist<.045:raise ValueError((entries[x][0],entries[y][0],"mask dam",dist))
            lowgap=min(lowgap,dist)
    if lowgap==20.:lowgap=None
    return dict(mask_min_web_mm=None if lowgap is None else round(lowgap,5),
            aperture_min_ratio=None if lowratio==200. else round(lowratio,4),aperture_review=worst,
            windows=summaries,soldered=sum(nt(p)!="" and p["paste_apertures"]>0 for p in b["pads"]),
            test_points=sum(p["pkg"]=="TP" for p in b["parts"]),install=Counter(p["install"] for p in b["parts"]),
            maximum_buildup_mm=[round(max([p["height"] for p in b["parts"] if p["layer"]==l]+[0]),5) for l in [0,len(b["layers"])-1]])
def circuits(b):
    nets=defaultdict(lambda:dict(endpoints=[],traces=[],vias=[],layers=set(),limit=[],basis=set()))
    for q in b['pads']:
        t=nets[q["net"]]
        t["endpoints"].append(nt(q))
        if q["kind"]=="limit":t["limit"].append(nt(q).split(".")[0])
        t["basis"].add(q["basis"])
        t["layers"].add(q["layer"]+1)
    for i,q in enumerate(b["routes"]):
        t=nets[q["net"]]
        t["traces"].append(i)
        t["layers"].add(q["layer"]+1)
    for i,v in enumerate(b["vias"]):
        t=nets[v["net"]]
        t["vias"].append(i)
        t["layers"].update(range(v['lo']+1,v['hi']+2))
    for name,p in nets.items():
        p.update(layers=sorted(p["layers"]),basis=sorted(p["basis"]),limit=sorted(set(p["limit"])),
                 route_source="unloaded" if name.startswith("OPEN_") else "engineering design")
    return dict(nets)
def extract(b):
    tag=hashlib.sha256(json.dumps(json.loads(RAW.read_text("utf8"))[b["id"]],sort_keys=True,separators=(",",":")).encode()).hexdigest()
    if tag!=b["sha"]:raise ValueError("Stale geometry "+b["id"])
    if audit(b):raise ValueError(audit(b))
    b["process"]["stencil"]=.070 if b["id"]=="ISP" else .080
    b["process"]["criterion"]="area ratio >= 0.66, TI SPRAAV2A Solder Paste Stencil Design. No factory process window."
    summary=land_rules(b)
    b["nets"]=circuits(b)
    b["process"].update(mask_expansion=.028,paste_shrink=.936,thermal_window_ratio=.798,
                        plating="ENIG on open areas, Cu filled microvia and plated stitch",
                        signal="Mechanical path estimate to known pins and logical boundaries. No SI/PI signoff.",
                        mechanical_datum="board center plane, u/v in mm. Z: u=+Y, v=-X. X: u=+Y, v=+Z")
    summary.update(interface_count=sum(p["kind"]=="limit" for p in b["pads"]),
       contacts=sum(p["kind"]!="limit" for p in b['pads']),circuits=len(b["nets"]),layers=len(b["layers"]),
       stack_mm=round(sum(b["layers"])+sum(b["stack_daylight"])+2*b["process"]["mask"],6),
       reference=b["id"],parts=len(b["parts"]),vias=len(b["vias"]),provenance=Counter(evidence(q) for q in b["parts"]))
    if abs(summary["stack_mm"]-b["thickness"])>1.e-6:raise ValueError((b["id"],summary["stack_mm"]))
    placed={(p["ref"],p["pin"]) for p in b["pads"] if p["kind"]=="limit"}
    defined={(r,"BND"+str(i+1)) for r,v in b["interfaces"].items() for i in range(sum(map(len,v["edges"])))}
    if placed!=defined:raise ValueError("boundary counts")
    return summary

def trial(b):
    d=dc_net(b)
    g=recover(b["copper"])
    f,stats=topology(d,g)
    if f or stats["islands"]!=b["copper_report"]["islands"]:raise ValueError((f[:3],stats))
    parts=b["parts"]
    weakest=sorted((v["hi"]-v["lo"],j) for j,v in enumerate(b["vias"]) if v["role"]=="fanout")
    fail={}
    if weakest:
        for _,index in reversed(weakest[-16:]):
            rec=dict(d,vias=d["vias"][:index]+d["vias"][index+1:])
            errors,inf=topology(rec,g,False)
            opens=[t for t in errors if t[0]=="open"]
            if opens and opens[0][1]==d["vias"][index]["net"]:
                fail=dict(removed=index,net=opens[0][1],missing=opens[0][3][:4])
                break
        if not fail:raise ValueError(("negative control via",b["id"]))
    return fail

def publish(save=True,test=True):
    base=json.loads(RAW.read_text("utf8"))
    deployed={}
    report={}
    for k in base:
        q=json.loads((OUT/(k+".json")).read_text("utf8"))
        check=extract(q)
        if test:check['open_control']=trial(q)
        deployed[k]=q
        report[k]=check
        print(k,check["mask_min_web_mm"],check["aperture_min_ratio"],len(check["aperture_review"]),check["aperture_review"][:2],
              check["contacts"],check["interface_count"],check["install"],flush=True)
    if bridge(deployed)[1]:raise AssertionError("interconnect")
    path=SOURCE/"process_report.json"
    path.write_text(json.dumps(report,indent=1),encoding="utf8")
    if save:
        if any(v["aperture_review"] for v in report.values()):raise ValueError("aperture review")
        ASSEMBLY.mkdir(exist_ok=True,parents=True)
        for k,q in deployed.items():
            data=ASSEMBLY/(k+".json")
            data.write_text(json.dumps(q,separators=(",",":"),ensure_ascii=False),encoding="utf8",newline="\n")
            if json.loads(data.read_text('utf8'))!=q:raise ValueError("readback "+k)
            report[k]["sha256"]=hashlib.sha256(data.read_bytes()).hexdigest()
        path.write_text(json.dumps(report,indent=1),encoding="utf8")
    return report

if __name__=="__main__":publish("--save" in sys.argv,"--trial" in sys.argv)
