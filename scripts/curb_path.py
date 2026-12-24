from pathlib import Path
from dataclasses import asdict
import sys,math
import numpy as np
from drive_fit import WORK
import assembly_sources as src
src.TAPE = src.AS_BUILT
from assembly_sources import AS_BUILT as A, ROOT, sha, get, dump
from feature_load_path import identify, air_samples
from flight_path import Setup, Route
from trajectory_check import inspect
from scipy.interpolate import CubicHermiteSpline

HEIGHT = .080


def curb(name,seed="eco05",apex=.175,speed=1.86,exact=True):
    if not name.isalnum() or not seed.isalnum():
        raise ValueError("trial")
    target = A/"rev12"/name
    target.mkdir(exist_ok=False)
    path = target/"curb"
    proof = get(A/(seed+".json"))
    if proof["source"]!=sha(A/"pieces.json") or proof["tire"]!="standard":
        raise ValueError("assembly")
    basis = np.load(A/(seed+".npz"))
    rig = Setup(**proof["spec"])
    route = Route(rig,None,"offroad",apex,speed,1.7)
    route.build(electrical=True,target=True,landing_m=HEIGHT)
    air_samples(route,11.)
    if exact:
        route.o.solver("ipopt",{"print_time":False,"expand":False,"detect_simple_bounds":True},
                      {"linear_solver":"mumps","max_iter":340,"hessian_approximation":"exact",
                       "tol":1.e-6,"acceptable_tol":1.e-5,"print_level":3,"mu_strategy":"adaptive","sb":"yes",
                       "output_file":str(target/"solver.log"),"file_print_level":5})
    t = route.clock(float(basis["air"]))
    interp = CubicHermiteSpline(basis["t"],basis["q"],basis["v"],axis=1)
    q,v,a = [interp(t,k) for k in range(3)]
    delta = speed-proof["initial"]
    shift = np.clip((t-t[route.last])/(t[route.touch]-t[route.last]),0.,1.)
    q[0] += delta*t
    q[1] += route.r-float(basis["r"])+HEIGHT*shift*shift*(3.-2.*shift)
    q[5] *= speed/proof["initial"]*float(basis["r"])/route.r
    v[0] += delta
    v[5] *= speed/proof["initial"]*float(basis["r"])/route.r
    for key,values in zip(route.var,(q,v,a,float(basis["air"]),float(basis["peak"]))):
        route.o.set_initial(key,values)
    tag = path.relative_to(A).as_posix()
    if not route.solve(tag):
        raise ArithmeticError("solver")
    audit = inspect(tag,1800)
    failures = identify(audit,apex)
    states = np.load(path.with_name("curb_trace.npz"))
    edge = np.flatnonzero(states["air"])
    first,last = int(edge[0]-1),int(edge[-1]+1)
    elevation = states["q"][1]-route.r
    x = states["q"][0]
    step = float(x[np.argmax(elevation)])
    if abs(elevation[first])>1.e-7 or abs(elevation[last]-HEIGHT)>1.e-7:
        failures.append("land")
    if np.min(elevation[abs(x-step)<.090]) < HEIGHT+.018:
        failures.append("edge")
    sources = [Path(__file__), A/(seed+".npz"),A/(seed+".json"),A/"pieces.json",
               *[ROOT/"scripts"/s for s in ("pitch_model.py","trajectory_check.py","flight_path.py","drive_limits.py","feature_load_path.py")]]
    receipt = dict(sources={p.relative_to(ROOT).as_posix():sha(p) for p in sources},tire="offroad",step_m=HEIGHT,
                   trace=sha(target/"curb_trace.npz"),report=sha(target/"curb_trace.json"),contact_x_m=step,
                   apex_m=float(elevation.max()),entry_speed_mps=speed,mass=route.machine["total_kg"],failures=failures)
    dump(target/"route.json",receipt)
    print("curb geometry",receipt,flush=True)
    if failures:
        raise ArithmeticError(failures)


if __name__=="__main__":
    curb(sys.argv[1],apex=float(sys.argv[2]),speed=float(sys.argv[3]))
