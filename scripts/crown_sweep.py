from solid_contact import *
from shop import cylinder
def check(variant):
    before,ctx,_=catalog()
    j=WORK/variant
    d=get(j/"assembly.json")
    if sha(j/"assembly.FCStd")!=d["sha256"]:raise ValueError(variant)
    keys=get(j/"replacement.json")
    after=dict(before,**{q["id"]:(variant,q) for q in d["parts"]})
    if set(keys)!={x for x in before if x.startswith("Gimbal_In_")}:raise ValueError("wire set")
    lib=Library(before,ctx)
    new=Library(after,dict(ctx,**{variant:d}))
    inside=cylinder(0.,0.,26.118,-24.49,-8.96)
    edge=cylinder(0.,0.,28.41,-25.01,-24.02)
    clearance={}
    negatives={}
    for k in keys:
        if "Sheath_" not in k:
            path=before[k][1]["detail"]["guide"]
            route=after[k][1]["detail"]["guide"]
            if path[0]!=route[0] or path[-1]!=route[-1]:raise ValueError(k)
            a,b=[np.diff(np.array(x)[-2:],axis=0)[0] for x in (path,route)]
            if np.dot(a,b)/(np.linalg.norm(a)*np.linalg.norm(b))<.99999999:raise ValueError(k)
        if k.endswith(("_A","_B")):
            count=intersection(lib,"Hip_Crown_Right",k)
            if count["mm3"]<.001:raise ValueError("lost negative "+k)
            negatives[k]=count
        shape=new.extract(k)
        a,b=shape.distToShape(inside)[0],shape.distToShape(edge)[0]
        clearance[k]=dict(ribs_mm=a,rim_mm=b)
        print(k,round(a,4),round(b,4),flush=True)
        if min(a,b)<.25:raise ValueError("insufficient clearance "+k)
    dump(j/"sweep.json",dict(hash=d["sha256"],against=ctx["trunk02"]["sha256"],sweep_radius_y=[[26.118,-24.49,-8.96],[28.41,-25.01,-24.02]],clearance=clearance,prior_conflict=negatives))
if __name__=="__main__":check(sys.argv[1])
