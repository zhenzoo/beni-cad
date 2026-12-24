from drive_fit import WORK,sys
from assembly_sources import *
from kinematics import wheel_center,closure
from collections import Counter


def support(parts,outline,tire,h,b):
    mats=frames(h,b)
    old=frames()
    right={}
    for hand in [-1,1]:
        right[hand]={k:q@np.linalg.inv(old[hand][k]) for k,q in mats[hand].items()}
    selected={}
    bounds=[]
    weighted=np.zeros(3)
    kg=0.
    for k,r in parts.items():
        if not active(k,tire):continue
        t=right[r["side"]].get(r["role"],np.eye(4))
        arm=t[np.ix_([0,2],[0,2])]
        if abs(t[1,3])>.00001:raise ValueError(k)
        p=outline[k]@arm.T+t[[0,2],3]
        y=r["bound"][1]
        y1=r["bound"][4]
        z=p[np.argmin(p[:,1])]
        selected[k]=dict(low=z,lateral=[y,y1])
        bounds.append([p[:,0].min(),y,z[1],p[:,0].max(),y1,p[:,1].max()])
        weighted+=cast(t,np.array(r["mid_mm"]))*r["g"]
        kg+=r["g"]*.001
    matrix=np.array(bounds)
    lo=matrix[:,:3].min(0)
    hi=matrix[:,3:].max(0)
    names=list(selected)
    leaders=[names[i] for i in list(matrix[:,:3].argmin(0))+list(matrix[:,3:].argmax(0))]
    cog=weighted/(1000*kg)
    edge=[k for k in selected if k.startswith("Wheel_"+("Standard" if tire=="standard" else "OffRoad")+"_")]
    touches={k:v["low"] for k,v in selected.items() if v["low"][1]<lo[2]+.12}
    if not touches:raise ValueError("no floor")
    return dict(joints_rad=[h,b],members=len(selected),kg=kg,extents_mm=hi-lo,lo=lo,hi=hi,extremes=leaders,
          center_above_floor_mm=cog-[0.,0.,lo[2]],axle_mm=np.array(wheel_center(h,b))-[0.,lo[2]],contacts=touches,
          wheel_clearance_mm=min(selected[k]["low"][1] for k in edge)-lo[2],cog_x_minus_axle_mm=cog[0]-wheel_center(h,b)[0])
def quality(rows,parts):
    if set(rows)!=set(parts):raise AssertionError("inventory")
    mirror=[]
    points=[]
    flags=[]
    mates=defaultdict(set)
    for k,(j,r) in rows.items():
        if any(p not in rows for p in r["mating_targets"]):raise KeyError(k)
        if r["mass_g"]<=0 and r["volume_mm3"]>0:flags.append(k)
        for p in r["mating_targets"]:
            mates[k].add(p)
            mates[p].add(k)
        if k.endswith("_Left") and k[:-5]+"_Right" in rows:
            other=k[:-5]+"_Right"
            a,b=[parts[z] for z in (k,other)]
            actual=np.array(b["bound"])
            expect=np.array(a["bound"])[[0,4,2,3,1,5]]*[1,-1,1,1,-1,1]
            mirror.append((k,float(np.max(abs(actual-expect))),abs(a["g"]-b["g"])))
        if any(q in k for q in ("Screw","Fastener","Bolt","_M14_","_M16","_M2")) and r["material_key"] in ("NI_STEEL","BLACK_OXIDE","STEEL_BEARING","BRASS"):
            points.append(dict(id=k,count=r["solid_count"],mount=r["mount"],interfaces=r["mating_targets"],job=j))
    islands=[]
    pool=set(rows)
    while pool:
        work=[min(pool)]
        reg=set()
        while work:
            a=work.pop()
            if a not in reg:
                work.extend(mates[a]-reg)
                reg.add(a)
        pool.difference_update(reg)
        islands.append(sorted(reg))
    islands.sort(key=len,reverse=True)
    return dict(graph_sizes=list(map(len,islands)),branches=islands[1:],zero_mass=flags,matched=mirror,fasteners=points,exceptions=[row for row in mirror if row[1]>.027 or row[2]>.015],
       mount_roles=Counter(a["joint_type"] for _,a in rows.values()),material_types=Counter(a["material_key"] for _,a in rows.values()))
def test(root):
    dry=root.name=="dry"
    rows,docs,old=installed(precise=not dry)
    sources=get(root/"pieces.json")
    if sources["inputs"]!={j:d["sha256"] for j,d in docs.items()}:raise ValueError("files")
    exact=sources["parts"]
    poses=get(TAPE/"park_projection.json")["fit"]
    import pitch_model
    pitch_model.TAPE=root
    options={"cad_datum":(STAND_HIP,STAND_KNEE),"storage":poses["storage"]["angles"],"wake_up":poses["initial"]["angles"]}
    result={}
    outlines=dict(np.load(root/"loops.npz"))
    for tire in ["standard","offroad"]:
        m=defaultdict(float)
        for k,(j,a) in rows.items():
            if active(k,tire):m[a["top_module"]]+=exact[k]["g"]
        initial,velocity,state=pitch_model.start(tire,height=.218 if tire=="standard" else .228)
        if abs(state["wrench"][2])>1.e-6 or abs(state["wrench"][0])>.00001:raise ValueError("balance")
        options["upright"]=initial[3:5]
        shots={}
        for name,q in options.items():
            r=support(exact,outlines,tire,*q)
            if abs(sum(m.values())-r["kg"]*1000.)>.00001:raise ValueError("mass")
            shots[name]=r
            print(tire,name,round(r["kg"],6),np.round(r["extents_mm"],2),np.round(r["center_above_floor_mm"],2),list(r["contacts"])[:4],round(r["wheel_clearance_mm"],2),flush=True)
        balanced=shots["upright"]
        expected=218. if tire=="standard" else 228.
        if abs(balanced["extents_mm"][2]-expected)>.011 or balanced["wheel_clearance_mm"]>.00001:raise ValueError("standing envelope")
        result[tire]=dict(module_grams=m,poses=shots,standing_balance=dict(q=initial,v=velocity,required=state["tau"],support=state["wrench"],center=state["cog"]))
    info=quality(rows,exact)
    info["gross_delta_pct"]=100.*(result["standard"]["poses"]["upright"]["kg"]/1.8-1)
    info["shots"]=result
    info["sources"]=sources["inputs"]
    info["notes"]="Analytical material estimates from CAD and density. Storage is a pose solving dimensions. Wake-up is projected from footage. Mates report design relationships, without proof of contact pressure or measured part mass."
    dump(root/"physical.json",info)
    print("graph",info["graph_sizes"][:15],len(info["branches"]),"no mass",info["zero_mass"][:4],"mirror",len(info["matched"]),len(info["exceptions"]),info["exceptions"][:4],"fasteners",len(info["fasteners"]),flush=True)
if __name__=="__main__":test(AS_BUILT/("dry" if "--draft" in sys.argv else "."))
