from math import radians,degrees,pi,isfinite
from kinematics import STAND_HIP,STAND_KNEE,closure,KNEE_LIMITS
import numpy as np

RETRACT=(-2.53,KNEE_LIMITS[1])
UPRIGHT=(STAND_HIP,STAND_KNEE)
RELEASE=radians(.18)
LIMIT=radians(270.)
SPEED=5.
MAX_RESIDUAL=radians(.24)
TRAVEL=1.356

def motion(x):
    s=min(max(x,0.),1.)
    return s*s*s*(10.+s*(6.*s-15.))

def recenter(a):
    if not isfinite(a) or abs(a)>LIMIT:raise ValueError("yaw travel")
    return 1.875*abs(a)/SPEED+.174

def authorize(angle,rate,supported):
    if not supported:return False
    if not isfinite(angle) or not isfinite(rate):return False
    return abs(angle)<=RELEASE and abs(rate)<=MAX_RESIDUAL

def folded_pose(pct):
    if not 0.<=pct<=1.:raise ValueError("progress")
    hip=UPRIGHT[0]+pct*(RETRACT[0]-UPRIGHT[0])
    knee=UPRIGHT[1]+(RETRACT[1]-UPRIGHT[1])*motion(pct/.295)
    q=hip,knee
    closure(q[1])
    return q

def setpoint(t,angle,opening,measured=None,rate=None,supported=True):
    wait=recenter(angle)
    u=motion(t/wait)
    cmd=(1.-u)*angle
    if t<wait:
        return (*folded_pose(1. if opening else 0.),cmd,"home")
    if not authorize(measured if measured is not None else cmd,rate if rate is not None else 0.,supported):
        raise ValueError("hold joints")
    a=motion((t-wait)/TRAVEL)
    return (*folded_pose(1.-a if opening else a),cmd,"transfer" if a<1. else "seat")
