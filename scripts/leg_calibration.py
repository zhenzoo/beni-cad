import argparse
import ast
import hashlib
import json
import math
import numpy as np
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"cad"))
import kinematics as K

WORK=ROOT/"deliveries/video1_frames/engineering"
MODEL=ROOT/"reference/repos/Open-Beni/python/beni_rl/actuator.py"


def torque_law():
    tree=ast.parse(MODEL.read_text(encoding="utf8"))
    f,=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="knee_spring_torque"]
    expect=ast.parse("""angle = theta - 1.0
return scale * (0.22 * torch.sin(angle) + 0.15 * torch.sin(2.0 * angle))""")
    if not all(ast.dump(s)==ast.dump(t) for s,t in zip(f.body[-2:],expect.body,strict=True)) or ast.literal_eval(f.args.defaults[0])!=1.:
        raise ValueError("Updated reference actuator")
    return lambda k:.22*np.sin(k-1.)+.15*np.sin(2.*(k-1.))


def legacy(knee):
    tip=K.turn((0.,-14.25),knee+K.ARM_TRIM)
    r=(tip[0]-K.L1+.9,tip[1]+15.20)
    l=math.hypot(*r)
    rate=79000*1.08**4/(8*6.25**3*27)
    return K.cross(tip,r)/l*rate*(81.95+1.3-l)/1000.


def stats(y,expected,knee):
    diff=y-expected
    return dict(max_error_Nm=float(abs(diff).max()),rmse_Nm=float(np.sqrt(np.mean(diff**2))),
        mae_Nm=float(abs(diff).mean()),worst_knee_rad=float(knee[abs(diff).argmax()]))


def measure():
    law=torque_law()
    k=np.sort(np.r_[np.linspace(*K.KNEE_LIMITS,1001),1.,K.STAND_KNEE])
    states=[K.closure(x) for x in k]
    expected=law(k)
    t=np.array([-s.spring_torque for s in states])
    m=np.array([-s.rocker_mm/1000. for s in states])
    l=np.array([s.length for s in states])
    g,r=np.linalg.lstsq(np.array([m,-m*l]).T,expected,rcond=None)[0]
    prev=stats(np.array([legacy(x) for x in k]),expected,k)
    fitted=stats(t,expected,k)
    h=1.e-6
    d=np.array([-(K.closure(x+h).spring_Nmm-K.closure(x-h).spring_Nmm)/(2*h*1000.) for x in k[1:-1]])
    energy_error=float(np.max(abs(d-t[1:-1])))
    if not (energy_error<1.e-7 and abs(K.closure(1.).spring_torque)<1.e-6 and
            fitted["rmse_Nm"]<prev["rmse_Nm"] and fitted["max_error_Nm"]<.025 and
            stats(-t,expected,k)["max_error_Nm"]>.5):
        raise ArithmeticError((energy_error,prev,fitted,stats(-t,expected,k)))
    return dict(reference=MODEL.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),
        scope="Open-Beni passive actuator model at unit scale. Geometry, preload and wire are reconstructed. No production spring rating inferred.",
        domain_rad=K.KNEE_LIMITS,sample_count=len(k),legacy=prev,reconstructed=fitted,
        best_rate_N_per_mm=r,best_virtual_free_pin_span_mm=g/r,
        design_rate_N_per_mm=K.SPRING_RATE,wire_mm=K.SPRING_WIRE,design_preload_mm=K.SPRING_PRELOAD,
        max_virtual_work_error_Nm=energy_error,
        samples=[dict(angle_rad=float(x),model_Nm=law(x),reconstruction_Nm=-K.closure(x).spring_torque) for x in [*K.KNEE_LIMITS,0.,K.STAND_KNEE,1.]])


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("job",nargs="?")
    args=ap.parse_args()
    report=measure()
    if args.job:
        path=WORK/args.job
        report["assembly_sha256"]=hashlib.sha256((path/"assembly.FCStd").read_bytes()).hexdigest()
        (path/"passive_knee.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(report)
