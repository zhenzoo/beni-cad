from __future__ import annotations
from pathlib import Path
from dataclasses import replace
import io,json,sys,tempfile
import numpy as np
from archive_jump import ROOT,DATA,E,OPEN,TRIALS,PACK,sha,read

sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"cad")]
sys.path.append(str(E/"deps"))


def restored(target,z,meta):
    for name,item in meta["open_beni"].items():
        assert sha(OPEN/name)==item,name
    for label,data in (("pieces.json",z["pieces"]),*((k+".npz",z[k]) for k in TRIALS)):
        path=target/label
        path.write_bytes(data.tobytes())
        assert sha(path)==(meta["model"] if label=="pieces.json" else meta[label[:-4]]["nodes"])
    for key in TRIALS:
        (target/(key+".json")).write_text(json.dumps(meta[key]["spec"]),"utf8")
    import assembly_sources as src
    src.TAPE=src.AS_BUILT=target
    import pitch_model as pm
    import trajectory_check as tc
    import feature_load_path as audit
    assert pm.TAPE==tc.TAPE==audit.AS_BUILT==target
    return pm,tc,audit


def recorded(meta):
    from drive_limits import RecordedDrive
    path=DATA/"drive.json"
    assert sha(path)==meta["hardware"]
    return RecordedDrive(read(path))


def search(tc,spec,archive,stage,store,name):
    setup=replace(tc.Setup(**spec["spec"]),modelled=stage)
    prediction=tc.Route(setup,None,spec["tire"],spec["goal"],spec["initial"],1.7)
    prediction.build(electrical=True,target=True)
    with np.load(io.BytesIO(archive["seed_"+name].tobytes())) as prev:
        assert prev["valid"] and int(prev["landing"])==prediction.touch and int(prev["liftoff"])==prediction.last
        air=float(prev["air"])
        t=prediction.clock(air)
        fit=tc.CubicHermiteSpline(prev["t"],prev["q"],prev["v"],axis=1)
        for variable,v in zip(prediction.var,[fit(t),fit(t,1),fit(t,2),air,prev["peak"]],strict=True):
            prediction.o.set_initial(variable,v)
    sol=prediction.o.solve()
    stats=sol.stats()
    assert stats["success"] and stats["return_status"]=="Solve_Succeeded"
    y=[sol.value(v) for v in prediction.var]
    q,v,a,dt,peak=y
    step=stats["iterations"]
    cost=np.c_[step["inf_pr"],step["inf_du"],step["obj"]]
    history=np.load(io.BytesIO(archive[name].tobytes()))
    assert q.shape==history["q"].shape and len(cost)==stats["iter_count"]+1
    err=float(np.max(abs(q-history["q"])))
    store[name+"_residual"]=cost
    shift=float(abs(q[1,prediction.key]-prediction.r-spec["goal"]))
    assert shift<.00001 and cost[-1,0]<1e-4 and cost[0,0]>cost[-1,0]
    alias="refit_"+name
    np.savez(tc.TAPE/(alias+".npz"),q=q,v=v,a=a,t=prediction.clock(dt),air=dt,peak=peak,liftoff=prediction.last,landing=prediction.touch)
    (tc.TAPE/(alias+".json")).write_text(json.dumps(spec),"utf8")
    print(name,"fresh",stats["iter_count"],"residual",cost[0,0],cost[-1,0],"max node delta",err,flush=True)
    return dict(nodes=len(t),iterations=stats["iter_count"],primal=cost[[0,-1],0].tolist(),max_node_delta=err,
                flight_s=float(dt),height_error_m=shift,peak_fraction=float(peak))


def measure(tc,name,hw,store,stamp,original=True):
    q,v,a,t,sl,correction,setup,sim,r,system=tc.sample(name)
    active=np.zeros(len(t),bool)
    active[sl]=True
    air=np.flatnonzero(active)
    out=tc.batch(sim,q,v,a)
    ft=out["wrench"]
    signals=[]
    warnings=set()
    for rate,tau in zip(out["rate"].T,out["tau"].T,strict=True):
        x=tc.operating(hw,dict(zip(tc.MOTOR_NAMES,zip(rate.tolist(),tau.tolist()),strict=True)),**tc.Setup(**setup["spec"]).options())
        assert x["channels"] and x["iterations"]<99
        warnings.update(x["faults"])
        signals.append(x["pack_A"])
    track=np.asarray(signals)
    m=stamp["motion"]
    peak=track.max()
    cg=out["cog"][1,air]
    vals=np.array([peak,(q[1]-r).max(),cg.max()-cg[0],t[air[-1]]-t[air[0]]])
    reference=np.array([stamp["electrical"]["peak_A"],m["height_m"],m["com_gain_m"],stamp["time_s"]["flight"]])
    if original:
        assert np.max(abs(vals-reference))<1.e-8,(name,vals,reference)
        assert max(np.max(abs(ft[:2,air])),np.max(abs(out["contact_v"][:,~active])))<1.e-7
        assert set(stamp["electrical"]["faults"])==warnings
        if name=="retime01":
            store["rejected"]=np.c_[t,q[1]-r,track,ft[1],abs(ft[0])-setup["spec"]["mu"]*ft[1],ft[2]]
            for key,signal in (("q",q),("v",v),("cog",out["cog"]),("wrench",ft),("air",active)):
                store["retime01_"+key]=signal
        else:
            with np.load(DATA/(name+".npz")) as z:
                for key,value in dict(t=t,q=q,v=v,a=a,I=track,air=active,**out).items():
                    assert np.allclose(value,z[key],atol=1.e-9,rtol=1.e-9),(key,np.max(abs(value-z[key])))
    print(name,"peak/height/com/flight",vals,"deviation",vals-reference,flush=True)
    if not original:
        assert np.all(abs(vals-reference)<[.08,1.e-4,1.e-3,.001]),name
        assert (peak>15.)==(reference[0]>15.)
    return dict(peak_A=peak,wheel_m=vals[1],rise_m=vals[2],flight_s=vals[3],samples=len(t),faults=sorted(warnings),
                accel_adjust_m_s2=float(correction["adjust"][2][1]),traction_miss_N=float((abs(ft[0])-setup["spec"]["mu"]*ft[1])[~active].max()),
                moment_Nm=float(np.max(abs(ft[2,~active]))),peak_target_error_A=abs(peak-reference[0]))

def collect(target,name):
    with np.load(PACK) as z:
        meta=json.loads(str(z["meta"]))
        pm,tc,audit=restored(target,z,meta)
        hw=recorded(meta)
        result={"archive":sha(PACK),"casadi":tc.ca.__version__,"mass":pm.reduce_parts()["total_kg"]}
        store={}
        for tag in TRIALS:
            info=meta[tag]
            miss=audit.identify(info["track"],info["spec"]["goal"])
            assert info["spec"]["kg"]==result["mass"]
            if tag=="retime01":
                assert set(miss)>=set(meta["review"]["violations"]),"dropped evaluator"
            else:
                assert sha(DATA/(tag+".npz"))==info["trace"]
                assert set(miss)==({"bus","channels"} if tag=="take20" else set()),miss
            result[tag]=dict(replay=measure(tc,tag,hw,store,info["track"]),faults=miss)
        for tag in TRIALS[:2]:
            info=meta[tag]
            fitted=search(tc,info["spec"],z,hw,store,tag)
            fitted["recheck"]=measure(tc,"refit_"+tag,hw,store,info["track"],False)
            result[tag]["search"]=fitted
        print("comparison",result,flush=True)
        store["meta"]=np.array(json.dumps(result,allow_nan=False))
        with name.open("xb") as fp:
            np.savez_compressed(fp,**store)


if __name__=="__main__":
    dst=Path(sys.argv[1]).resolve()
    if dst.exists():
        raise FileExistsError(dst)
    with tempfile.TemporaryDirectory(dir=dst.parent) as directory:
        collect(Path(directory),dst)
