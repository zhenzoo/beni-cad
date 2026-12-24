from functools import lru_cache
from pathlib import Path
from scipy.interpolate import CubicHermiteSpline, PchipInterpolator
import numpy as np
import math
from trail_contact import A, REV, ROOT, ROAD, RADIUS, START, END, LEVEL, STEP, gate, ease, support, rolling, inverse
from trail_contact import get, sha, dump, wheel_center, center, contacts, verify_mass, pose, View, route, lawn, ramp, boundary

N = 240
FPS = 24


def shot(a,e,z,h,lens,u=1168.,v=530.,x=0.):
    return View(float(a),float(e),(float(x),0.,float(z)),float(h),float(u),float(v),float(lens))


def track(x,speed):
    start,end = 32.,24.
    steady = (FPS*LEVEL-end*.5*speed*1000.)/(N-.5*(start+end))
    def smooth(t):
        return t*t*t*(1.-t*.5)
    u = min(1.,x/start)
    v = max(0.,1.-(N-x)/end)
    dx = steady*(start*smooth(u)+max(0.,x-start))+(speed*1000.-steady)*end*smooth(v)
    velocity = (steady*gate(u,0.,1.)+(speed*1000.-steady)*gate(v,0.,1.))/1000.
    return float(dx/FPS),float(velocity)


def vehicle(q,v,group,j,ground=0.,air=False,offroad=True):
    tire = "offroad" if offroad else "standard"
    r = RADIUS if offroad else 40.
    pads,front,rear = contacts(q,tire)
    lifts = [float(p-ground) for p in pads]
    row = dict(group=group,local=j,tire=tire,q=np.array(q).tolist(),speed=float(v),
               wheel=[0.,0.,float(q[1]*1000.)],spin=[float(q[5])]*2,head=0.,yaw=0.,
               air=bool(air),xy=[float(q[0]*1000.),0.],radius=r,contact=lifts,
               bottom=[lifts[3]]*2,outer=[rear,front],ground=float(ground))
    root = pose(row)[0][:3,3]
    row["base"] = root.tolist()
    row["cog"] = center(row).tolist()
    return row


@lru_cache(None)
def road_sample():
    return get(ROAD)["shots"]


def road_curve(j):
    first = road_sample()["trail"]["sequence"][0]
    return route(j,[
        (0,View(**first["view"])),
        (22,shot(-62.,8.,97.,310.,74.,1152.)),
        (51,shot(-75.,6.,74.,265.,86.,1132.)),
        (76,shot(-101.,9.,102.,315.,80.,1146.)),
        (100,shot(-113.,19.,99.,340.,78.,1150.)),
        (120,shot(-83.,12.,72.,287.,87.,1185.)),
        (143,shot(-90.,4.,86.,378.,114.,1291.,581.)),
        (191,shot(-90.,4.,86.,378.,114.,1291.,581.)),
        (214,shot(-83.,7.,95.,319.,87.,1163.)),
        (N,shot(-93.,6.,94.,361.,84.,1032.))])


def uneven(speed=1.86):
    first = road_sample()["trail"]["sequence"][0]
    samples = [track(j,speed) for j in range(N+1)]
    grid = np.array([x for x,v in samples])
    phases = rolling(grid,first["q"][-1])
    root_x,root_z = wheel_center(*first["q"][3:5])
    out = []
    for j,((x,v),phase) in enumerate(zip(samples,phases)):
        pads = support(x,[phase,phase])
        z = max(pads[:,0])
        grade = float((lawn(x+12.)-lawn(x-12.))/24.)
        theta = .048*grade-.046*ease(j,N-24,N-12)*(1.-ease(j,N-12,N))
        h,b = inverse((root_x+1.1*grade,root_z+.81*(z-RADIUS)))
        q = [x*.001,z*.001,theta,h,b,phase]
        row = vehicle(q,v,"field",j,float(lawn(x)))
        row.update(view=vars(road_curve(j)),hits=pads[:,1].tolist(),bottom=(z-pads[:,0]).tolist())
        row["contact"][3] = min(row["bottom"])
        row["rigid"] = center({**row,"q":[*q[:3],*first["q"][3:5],phase]}).tolist()
        out.append(row)
    return out


def audit(rows):
    moving = [r for r in rows if START<r["xy"][0]<END]
    if len(moving)<52:
        raise ValueError("short lawn")
    z = np.array([r["cog"][2] for r in moving])
    rigid = np.array([r["rigid"][2] for r in moving])
    axle = np.array([r["wheel"][2] for r in moving])
    ground = np.array([r["ground"] for r in moving])
    gaps = np.array([r["bottom"] for r in rows])
    joints = np.array([r["q"][3:5] for r in rows])
    rate = np.max(abs(np.diff(joints,axis=0))*FPS,axis=0)
    errors = np.array([center(r)-r["cog"] for r in moving])
    if np.max(abs(errors))>.0001 or np.ptp(z)<.25:
        raise ArithmeticError("invalid mass trace")
    if np.max(abs(gaps))>.065 or np.min([min(r["contact"][:3]) for r in rows])<8.:
        raise ArithmeticError("ground")
    if np.ptp(ground)<16. or np.ptp(z)>=.62*min(np.ptp(axle),np.ptp(rigid)):
        raise ArithmeticError(("terrain response",np.ptp(z),np.ptp(axle)))
    if max(rate)>8.:
        raise ArithmeticError("hip motion")
    return dict(first=moving[0]["local"],last=moving[-1]["local"],road_mm=float(np.ptp(ground)),
                center_mm=float(np.ptp(z)),axle_mm=float(np.ptp(axle)),locked_mm=float(np.ptp(rigid)),
                z0=float(z.mean()),axle0=float(axle.mean()),tire_gap_mm=float(np.max(abs(gaps))),
                min_joint=joints.min(0),max_joint=joints.max(0),max_rate=rate)


if __name__=="__main__":
    print(verify_mass())
    rows = uneven()
    print(audit(rows),rows[-1]["q"],flush=True)
