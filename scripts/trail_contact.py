from pathlib import Path
from functools import lru_cache
import math
from collections import defaultdict
import numpy as np
from drive_fit import WORK
import assembly_sources as src
src.TAPE = src.AS_BUILT
from assembly_sources import AS_BUILT as A, sha, get, dump, active, frames, ROOT
from contact_hulls import reach, heights
from kinematics import L1,L2,wheel_center,KNEE_LIMITS
from rig_motion import motion_frames, rotate, cast, move
from camera_relay import ease, route, View

REV = A/"rev12"
ROAD = A/"feature/road.json"
SCALE = 1000.
STEP = 80.
RADIUS = 50.
START, END = 2800.,5140.
LEVEL = 6650.


def gate(t,lo,hi):
    a = np.clip((t-lo)/(hi-lo),0.,1.)
    return a*a*(3.-2.*a)


def ramp(x,a,b,u):
    return gate(x,a,a+u)*(1.-gate(x,b-u,b))


def lawn(x):
    v = np.asarray(x,dtype=float)
    n = v-START
    def s(q,w=0.):
        return np.sin((n+w)*math.tau/q)
    turf = (2.5*s(360.)+1.3*s(236.,17.))*ramp(v,440.,1750.,160.)
    dirt = (4.*s(420.)+1.6*s(278.,8.)+.6*s(146.))*ramp(v,1650.,2820.,180.)
    off = (8.7*s(499.)+3.6*s(301.,104.)+1.05*s(173.,70.))*ramp(v,START,END,210.)
    return turf+dirt+off


@lru_cache(None)
def pieces():
    ledger = get(A/"pieces.json")
    if ledger["estimated_mesh"] or ledger["inputs"]!=get(A/"physical.json")["sources"]:
        raise ValueError("mass or geometry unavailable")
    return ledger["parts"]


@lru_cache(None)
def boundary(tire):
    with np.load(A/"loops.npz") as file:
        rows = []
        series = "OffRoad" if tire=="offroad" else "Standard"
        for tag in ("Left","Right"):
            k = "Wheel_"+series+"_Tread_"+tag
            v = file[k]-np.array(wheel_center(.30,.50))
            if abs(np.linalg.norm(v,axis=1).max()-(50. if tire=="offroad" else 40.))>.09:
                raise ValueError(("wheel",k))
            rows.append(v)
    return rows


def support(x,spins,profile=lawn,tire="offroad"):
    out = []
    for w,part in zip(spins,boundary(tire)):
        c,s = math.cos(w),math.sin(w)
        u,v = part.T
        local = x+c*u-s*v
        heights = profile(local)-s*u-c*v
        index = int(np.argmax(heights))
        out.append([float(heights[index]),float(local[index])])
    return np.asarray(out)


def rolling(x,w0):
    xx = np.arange(0.,math.ceil(max(x))+2.,.5)
    h = lawn(xx)
    rate = np.arctan(np.gradient(h,xx))
    length = np.r_[0.,np.cumsum(np.hypot(np.diff(xx),np.diff(h)))]
    axle = xx-RADIUS*np.sin(rate)
    phase = w0-length/RADIUS+rate
    if np.min(np.diff(axle))<=0.:
        raise ValueError("tire too large for terrain radius")
    return np.interp(x,axle,phase)


def inverse(target):
    x,z = target
    r = (L1*L1+L2*L2-x*x-z*z)/(2.*L1*L2)
    if abs(r)>1.:
        raise ValueError("leg reach")
    b = math.asin(r)
    h = math.atan2(z,x)-math.atan2(-L2*math.cos(b),-L1+L2*math.sin(b))
    if not KNEE_LIMITS[0]<=b<=KNEE_LIMITS[1] or math.dist(wheel_center(h,b),target)>.00001:
        raise ValueError(("joint",h,b))
    return h,b


@lru_cache(None)
def groups(tire):
    ref = frames()
    grouped = defaultdict(lambda:np.zeros(4))
    for k,row in pieces().items():
        if not active(k,tire):
            continue
        n,r = row["side"],row["role"]
        refm = ref[n].get(r,np.eye(4))
        grouped[n,r] += row["g"]*(np.linalg.inv(refm)@np.r_[row["mid_mm"],1.])
    mass = float(sum(v[3] for v in grouped.values()))
    kg = get(A/"physical.json")["shots"][tire]["poses"]["upright"]["kg"]
    if abs(mass-1000.*kg)>1.e-6:
        raise ArithmeticError("membership")
    return grouped,mass


def pose(row):
    q = row["q"]
    a,h,b = q[2:5]
    x,z = wheel_center(h,b)
    off = cast(rotate(a),np.array([x,0.,z]))
    yaw = float(row["yaw"])
    base = move(*row["wheel"])
    base[:2,:2] = [[math.cos(yaw),-math.sin(yaw)],[math.sin(yaw),math.cos(yaw)]]
    base = base@move(*(-off))@rotate(a)
    pairs = {n:motion_frames(h,b,spin=w-a,side=n) for n,w in zip((1,-1),row["spin"])}
    return base,pairs


def center(row):
    if abs(row["head"])>1.e-9:
        raise ValueError("center calculated for straight tracking")
    ref,pairs = pose(row)
    weights,mass = groups(row["tire"])
    eye = np.eye(4)
    xyz = sum(pairs[s].get(k,eye)@v for (s,k),v in weights.items())/mass
    if abs(xyz[-1]-1.)>1.e-8:
        raise ValueError("homogeneous coordinates")
    return (ref@xyz)[:3]


def contacts(q,tire):
    tree = reach(np.array(q,dtype=float).reshape(6,1),tire)
    pads = heights(tree).ravel()
    front = max(float(batch[0,4]) for batch in tree.values())
    rear = min(float(batch[0,3]) for batch in tree.values())
    return pads,front,rear


def verify_mass():
    poses = get(A/"physical.json")["shots"]
    checks = {}
    for tire in ("standard","offroad"):
        body = poses[tire]["poses"]["upright"]
        h,b = body["joints_rad"]
        z = body["axle_mm"]
        x,below = wheel_center(h,b)
        r = 40. if tire=="standard" else 50.
        row = dict(q=[0,r/1000.,0.,h,b,0.],wheel=[x,0.,z[1]],tire=tire,head=0.,spin=[0.,0.],yaw=0.)
        c = center(row)
        ref = body["center_above_floor_mm"]
        checks[tire] = dict(centroid=c,reference=ref,mass_kg=groups(tire)[1]/1000.,members=sum(1 for k in pieces() if active(k,tire)))
        if abs(c[0]-ref[0])>.08 or abs(c[2]-ref[2])>.08 or abs(c[1]-ref[1])>.08:
            raise ArithmeticError((tire,c,ref,z))
    return checks


if __name__=="__main__":
    print(verify_mass())
    print(inverse(wheel_center(.2348385,.577079)),support(360.,[0.,0.]))
