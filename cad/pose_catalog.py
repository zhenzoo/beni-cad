from assembly_sources import *
from rig_motion import move
from kinematics import wheel_center

FRAME_ROOT="Beni_Root"
LEG_SUBS={"_Thigh_":"thigh","_Shin_":"shin","_Wheel_":"wheel"}
def model(package=None):
    entries,docs,history=installed()
    if package is None:package=get(AS_BUILT/"display.json")
    physical=get(AS_BUILT/"physical.json")
    if physical["sources"]!={k:d["sha256"] for k,d in docs.items()}:raise ValueError("inputs")
    record=physical["shots"]["standard"]["poses"]["upright"]
    h,b=record["joints_rad"]
    different=set()
    for job in package.get("jobs",[]):
        target=WORK/job
        q=get(target/"pose.json")
        if not np.allclose([h,b],[q["hip"],q["knee"]],rtol=0.,atol=1.e-7):raise ValueError("pose changed")
        item=get(target/"assembly.json")
        if sha(target/"assembly.FCStd")!=item["sha256"]:raise ValueError("pose digest")
        if q["overrides"]!=[a["id"] for a in item["parts"]]:raise ValueError("missing pose part")
        docs[job]=item
        for r in item["parts"]:
            k=r["id"]
            if k in different:raise ValueError(k)
            different.add(k)
            prior,a=entries[k]
            for n in ("material_key","motion","parent_group","mating_targets"):
                if r[n]!=a[n]:raise ValueError((k,n,r[n],a[n]))
            new=dict(a,pose_origin=prior,pose_mass_g=r["mass_g"],pose_volume_mm3=r["volume_mm3"])
            new.update({n:r[n] for n in ("prefix","polygons","detail","face_count","solid_count","dims_mm")})
            entries[k]=(job,new)
    required={k for k in entries if k.startswith(("Knee_Spool_","Knee_Coil_","Hip_Timing_Belt_Teeth_","Knee_Drop_")) and not k.startswith("Knee_Drop_Solder_")}
    if required!=different and not package.get("check_structure_only"):raise ValueError(("pose",required^different))
    return entries,docs,history,record

def layout(entries,record):
    h,b=record["joints_rad"]
    shift=move(-wheel_center(h,b)[0],0.,-record["lo"][2])
    frameset=frames(h,b)
    parents={}
    pose={FRAME_ROOT:shift}
    for k,(job,r) in entries.items():
        name=r["top_module"]
        parents[name]=FRAME_ROOT
        pose[name]=shift
    if len(parents)!=8:raise ValueError(("original modules",sorted(parents)))
    for i,hand in enumerate(MIRROR):
        prev="Mod_0"+str(i+7)+"_"+hand+"_Leg_Assembly"
        for (mark,m),suffix in zip(LEG_SUBS.items(),("1","2","W")):
            g=hand+mark+hand[0]+suffix
            parents[g]=prev
            pose[g]=shift@frameset[1-2*i][m]
            prev=g
    peg={}
    for k,(j,r) in entries.items():
        g=r["parent_group"]
        if g not in parents:
            parents[g]=r["top_module"]
            pose[g]=shift
        m=r["motion"]
        X=shift@frameset[side(k)].get(m,np.eye(4))
        if not np.allclose(X,pose[g],atol=1.e-10,rtol=0.):
            stem=("Mechanism_" if g.startswith("Mod_") else g+"_")+m
            if stem in pose and not np.allclose(pose[stem],X,atol=1.e-10,rtol=0.):stem+="_R" if side(k)<0 else "_L"
            if stem in parents and parents[stem]!=g:raise ValueError((stem,g))
            parents[stem]=g
            pose[stem]=X
            g=stem
        peg[k]=g
    rel={k:np.linalg.inv(pose[v])@pose[k] for k,v in parents.items()}
    rel[FRAME_ROOT]=shift
    if set(parents.values())-set(pose) or set(peg.values())-set(pose):raise KeyError("unknown anchor")
    return dict(groups=parents,matrices=rel,global_mm=pose,pegs=peg,attitude=record)
