from drive_fit import WORK
from pose_catalog import *
from rig_motion import punched_centers,cast
from kinematics import closure
import math
def proof():
    entries,docs,old=installed()
    p=get(AS_BUILT/"pieces.json")
    ident={j:a["sha256"] for j,a in docs.items()}
    links=get(AS_BUILT/"interfaces.json")
    shot=get(AS_BUILT/"physical.json")
    board=get(AS_BUILT/"board_register.json")
    wire=get(AS_BUILT/"copper_audit.json")
    profile=get(AS_BUILT/"fit02"/"summary.json")
    native=get(AS_BUILT/"brep02"/"native.json")
    posed,chain,_,stand=model()
    packed=layout(posed,stand)
    if not all(q==ident for q in (p["inputs"],links["installation"],shot["sources"],wire["assembly"],profile["model"],native["source"])):raise ValueError("configuration")
    if len(p["parts"])!=len(entries) or set(entries)!=set(posed):raise ValueError("membership")
    if len(shot["graph_sizes"])!=1 or shot["zero_mass"] or shot["branches"]:raise ValueError("tree")
    if set(board["boards"])!=set(wire["boards"]) or board["artwork"]!=board["count"]:raise ValueError("boards")
    total=0
    unique=set()
    f=AS_BUILT/"fit02"/"checks.jsonl"
    if profile["log_sha"]!=sha(f) or profile["source"]!=sha(AS_BUILT/"pieces.json"):raise ValueError("scan")
    for line in f.read_text("utf8").splitlines():
        test=json.loads(line)
        if test["source"]!=profile["source"]:raise ValueError("different member file")
        for peer in test["compared"]:
            pair=frozenset([peer,test["key"]])
            if not pair.issubset(entries):raise ValueError("pair identity")
            unique.add(pair)
            total+=1
    if total!=profile["queries"] or len(unique)!=total:raise ValueError("comparisons")
    if native["scan"]!=sha(AS_BUILT/"fit02"/"summary.json"):raise ValueError("contact)")
    requested={tuple(x[:2]) for x in profile["contacts"]+profile["unknown"]}
    detected=[]
    candidates=set()
    method=defaultdict(int)
    for row in native["results"]:
        key=tuple(row["nodes"])
        if "issue" in row or row["ids"]!=[ident[entries[n][0]] for n in key]:raise ArithmeticError(key)
        if row["mm3"]>.00001:detected.append([*key,row["mm3"]])
        candidates.add(key)
        method[row.get("method","solid intersection")]+=1
    if not requested==candidates or detected or len(candidates)!=len(native["results"]):raise ValueError((detected,requested^candidates))
    wet=get(AS_BUILT/"potting01"/"display.json")
    if wet["assembly"]!=ident or set(wet["errors"])!={k for row in profile["unknown"] for k in row[:2] if k!="PDB_HV_Bond"} or wet["mesh_interference"]:raise ValueError("potting")
    before=get(AS_BUILT/"before_after.json")
    if not all(r["initial_mm3"]>.00001 and r["mm3"]<=.00001 for r in before):raise ValueError("counterexample")
    changed={r["id"] for r in (v for j,v in posed.values()) if r.get("pose_origin")}
    h,b=stand["joints_rad"]
    frameset=frames(h,b)
    tests={}
    for side_name in MIRROR:
        hand=1 if side_name=="Left" else -1
        ax=frameset[hand]
        clipped=get(AS_BUILT/("routed01_"+side_name+"_obstacles.json"))
        if clipped["corridor"]!=sha(AS_BUILT/"corridor.npz") or clipped["hash"]!=sha(AS_BUILT/("routed01_"+side_name+".npz")):raise ValueError("sweep")
        n,e,r,g,d,u,f=clipped["summary"]
        if n<400 or max(e,d,u)>1.e-5 or min(g,f)<.025 or r<1.5:raise ArithmeticError(side_name)
        gap=min(v[1] for v in clipped["closest"].values())
        pins=punched_centers(ax,hand)
        mismatches={key:float(np.linalg.norm(pins[key]-pins[other])) for key,other in [("crank","connector"),("output","output_seat"),("anchor","socket"),("tip","lug"),("hinge","knuckle")]}
        solder="Knee_Drop_Solder_"+side_name
        feed=packed["pegs"][solder]
        rotation=np.linalg.inv(packed["global_mm"]["Beni_Root"])@packed["global_mm"][feed]
        for net in ("A","B","GND","VM"):
            k="Knee_Drop_"+net+"_"+side_name
            a=entries[k][1]["detail"]
            q=posed[k][1]["detail"]
            mismatches[k]=float(np.linalg.norm(cast(rotation,a["end"])-np.array(q["end"])))
            if abs(q["length_mm"]-a["design_length_mm"])>.002:raise ValueError(k)
            if k not in posed[solder][1]["mating_targets"]:raise KeyError(k)
        if min(gap,g,f)<=.015 or max(mismatches.values())>.00002:raise ValueError((side_name,gap,mismatches))
        tests[side_name]=dict(seated_mm=mismatches,poses=n,centerline_bend_mm=r,sleeve_to_part_mm=gap,leads_mm=g,maximum_stretch_mm=e,wire_version=clipped["hash"])
    mass=sum(r["mass_g"] for k,(job,r) in posed.items() if active(k,"standard"))
    if abs(mass*.001-stand["kg"])>1.e-8:raise ValueError(mass)
    swing=get(AS_BUILT/"swing.json")
    if swing["assembly"]!=ident or swing["sweep"]["minimum_mm"]<0.:raise ValueError("yaw")
    audit=dict(model=ident,assembled_geometry={k:v["sha256"] for k,v in chain.items()},source=sha(AS_BUILT/"pieces.json"),records=len(entries),moldelements=sum(r["solid_count"] for _,r in entries.values() if r.get("solid_count")),group_count=len(packed["global_mm"]),tire_variants={family:sum(active(k,family) for k in entries) for family in ["standard","offroad"]},attached_groups=shot["graph_sizes"],fastener_entries=len(shot["fasteners"]),materials=len(set(r["material_key"] for j,r in entries.values())),checks=total,threshold_mm3=profile["detectable_mm3"],native_resolved=method,previous=before,manifold_ambiguities_retested=len(profile["unknown"]),pose_shapes=sorted(changed),upright=stand,axis=tests,board_physical=board["count"],signals=len(links["links"]),terminal_count=len(links["checked"]),scope="Nominal neutral CAD. BRep pairs and opposed cylindrical surfaces for flagged mesh pairs only. Flexible spans sampled between -2.55 and 1.25 rad. Four solder contacts per side constrained normal to board. No measured tolerances or flex life.")
    dump(AS_BUILT/"assembly_check.json",audit)
    print(len(entries),total,method,stand["kg"],tests["Left"]["sleeve_to_part_mm"],tests["Right"]["sleeve_to_part_mm"],len(changed))
if __name__=="__main__":proof()
