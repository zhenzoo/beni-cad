from drive_fit import WORK
import assembly_sources as assets
from assembly_sources import AS_BUILT,sha,get,dump,ROOT
import os,sys,argparse
from pathlib import Path
import numpy as np
assets.TAPE=AS_BUILT
from flight_path import Setup,Route,KNEE_LIMITS
from trajectory_check import inspect

def identify(report,require):
    e=report["electrical"]
    m=report["motion"]
    conditions={
        "source":report["source"]==report["mesh"]==sha(AS_BUILT/"pieces.json"),
        "traction":m["minimum_ground_N"]>=0 and m["slip_deficit_N"]<=0,
        "knee":m["knee_rad"][0]>=KNEE_LIMITS[0] and m["knee_rad"][1]<=KNEE_LIMITS[1],
        "torque":min(m["torque_margin"])>0,
        "shaft":min(m["joint_velocity_margin"])>0,
        "roll":m["roll_m_s"]<1.e-6,
        "gravity":m["air_trajectory_error_m"]<1.e-6 and max(m["air_horizontal_vertical_N"])<1.e-6,
        "moment":m["residual_ground_Nm"]<.05 and m["residual_air_Nm"]<.0001,
        "height":m["height_m"]>=require-1.e-5
    }
    if not e["known"]:conditions["electrical"]=False
    else:
        conditions.update(discharge=e["min_A"]>=0.,bus=e["above_15A"]==0 and e["peak_A"]<=15.,trial_cap=e["above_trial"]==0 and e["peak_A"]<=e["design_A"],margin=min(e["margin_V"])>.0,channels=not e["faults"])
    return [k for k,v in conditions.items() if not v]

def air_samples(route,minimum):
    import casadi as ca
    q,v,a,air,peak=route.var
    ix=list(range(route.last+6,route.touch-6))
    n=len(ix)
    dt=ca.repmat(ca.DM(route.during[ix]).T*air*.5,6,1)
    u=a[:,ix]
    mid=(u+a[:,[k+1 for k in ix]])*.5
    point=q[:,ix]+dt*v[:,ix]+dt**2*(u/3.+mid/6.)
    speed=v[:,ix]+dt*.5*(u+mid)
    def trace(acc):
        return route.sim.map(n)(q=point,v=speed,a=acc)
    def translate(acc,z):
        return ca.vertcat(acc[:2,:]-z["wrench"][:2,:]/route.machine["total_kg"],acc[2:,:])
    transl=translate(mid,trace(mid))
    predicted=trace(transl)
    pitch=transl[2,:]-predicted["wrench"][2,:]/predicted["spin_row"][2,:]
    locked=ca.vertcat(transl[:2,:],pitch,transl[3:,:])
    physical=trace(translate(locked,trace(locked)))
    power=route.circuit.map(n)(tau=physical["tau"],rate=physical["rate"])["watts"]
    route.o.subject_to(power>=minimum)
    route.o.subject_to(power<=route.maxpower*peak)

def run(opts):
    seed=opts.seed
    d=get(AS_BUILT/(seed+".json"))
    if d["source"]!=sha(AS_BUILT/"pieces.json"):raise ValueError("rebuild the seed for this assembly")
    if (AS_BUILT/(opts.tag+".npz")).exists():raise FileExistsError(opts.tag)
    p=get(AS_BUILT/(opts.supply+".json"))
    cfg=dict(p["spec"])
    cfg.update(limit=opts.cap)
    for key in ("temp","cell","voltage"):
        if getattr(opts,key) is not None:cfg[key]=getattr(opts,key)
    route=Route(Setup(**cfg),opts.mass,d["tire"],opts.height,opts.speed,1.7)
    route.build(electrical=True,target=not opts.maximize)
    if opts.air_min:air_samples(route,opts.air_min)
    if opts.maximize:
        q,v,a,air,peak=route.var
        r=route.r
        x,c,y=route.last,route.key,route.touch
        route.o.subject_to(q[1,x+1:c]<=q[1,c])
        route.o.subject_to(q[1,c+1:y]<=q[1,c])
    if opts.load:
        route.o.minimize(route.o.f+opts.load*route.var[-1])
    if opts.exact:
        route.o.solver("ipopt",{"print_time":False,"expand":True,"detect_simple_bounds":True},{"linear_solver":"mumps","max_iter":270,"hessian_approximation":"exact","tol":1.e-5,"acceptable_tol":1.e-4,"print_level":5,"mu_strategy":"adaptive","sb":"yes"})
    has=route.solve(opts.tag,seed)
    doc=dict(case=opts.tag,from_pose=sha(AS_BUILT/(seed+".npz")),inputs=[sha(ROOT/"scripts"/f) for f in ("flight_path.py","trajectory_check.py","pitch_model.py","drive_limits.py",Path(__file__).name)],data=vars(opts),status=get(AS_BUILT/(opts.tag+".json"))["status"],converged=has)
    if has:
        inspect(opts.tag,1800)
        file=AS_BUILT/(opts.tag+"_trace.json")
        rpt=get(file)
        doc.update(digest=sha(file),violations=identify(rpt,opts.height),actual=rpt["motion"]["height_m"],peak_A=rpt["electrical"].get("peak_A"))
        for baseline in ["take20","eco05"]:
            r=get(AS_BUILT/(baseline+"_trace.json"))
            errors=identify(r,opts.height)
            print(baseline,r["motion"]["height_m"],r["electrical"]["peak_A"],errors)
            if baseline=="take20" and "bus" not in errors:raise ValueError("current check")
            if baseline=="eco05" and opts.height>.2001 and "height" not in errors:raise ValueError("height check")
    dump(AS_BUILT/(opts.tag+"_review.json"),doc)
    print("result",doc,flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("tag")
    p.add_argument("--seed",default="eco05")
    p.add_argument("--supply",default="eco05",choices=("eco05","take20"))
    p.add_argument("--cap",type=float,default=14.7)
    p.add_argument("--speed",type=float,default=1.3)
    p.add_argument("--height",type=float,default=.25)
    p.add_argument("--mass",type=float)
    p.add_argument("--temp",type=float)
    p.add_argument("--cell",type=float)
    p.add_argument("--voltage",type=float)
    p.add_argument("--load",type=float,default=0.)
    p.add_argument("--maximize",action="store_true")
    p.add_argument("--air-min",type=float)
    p.add_argument("--exact",action="store_true")
    run(p.parse_args())
