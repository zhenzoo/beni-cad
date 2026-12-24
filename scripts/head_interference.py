from yaw_clearance import *
from fold_pose import *
def reject():
    jobs=["cap02","trunk02"]
    keys={"Head_Cowl_Dorsal","Head_Cowl_Ventral","Shin_Metal_Link_Left","Thigh_Return_Shell_Left"}
    coord,v,t,r,h=take(jobs,keys.__contains__)
    if set(v)!=keys:raise KeyError(keys-set(v))
    issues=flood(coord,v,keys)
    if issues:raise ValueError(issues)
    cases=[]
    for name,k,a,t0,deg in [("left","Shin_Metal_Link_Left",PACKED,76/384,30.),("centred","Shin_Metal_Link_Left",PACKED,76/384,2.),("reverse","Thigh_Return_Shell_Left",PARK,147/384,0.)]:
        q=tuple(np.array(a)*(1.-t0)+np.array(HOME)*t0)
        transform=motion_frames(*q)[r[k]["motion"]]
        w=cast(transform,v[k][0])
        ob=manifold(w,v[k][1])
        results={}
        for j in ("Head_Cowl_Dorsal","Head_Cowl_Ventral"):
            obj=coord[j][0].rotate((0.,0.,deg))
            c=ob^obj
            if c.status()!=mf.Error.NoError:raise ArithmeticError(j)
            results[j]=float(c.volume())
        print(name,results,flush=True)
        cases.append(dict(case=name,leg=k,pose=q,yaw=deg,common_mm3=results))
    if not max(cases[0]["common_mm3"].values())>1. or max(cases[1]["common_mm3"].values())>.0001:raise RuntimeError("guard not exercised")
    (SAVE/"rejected.json").write_text(json.dumps(dict(source=h,cases=cases),indent=1),"utf8")
if __name__=="__main__":reject()
