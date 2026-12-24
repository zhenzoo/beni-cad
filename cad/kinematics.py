import math
from dataclasses import dataclass

TAU = math.tau
PITCH = 2.0
BELT_LENGTH = 210.0
BELT_WIDTH = 6.0
BELT_ORIGIN = 25.5
DRIVEN = 88
DRIVER = 16
L1 = 70.0
L2 = 75.0
STAND_HIP = 0.3
STAND_KNEE = 0.5
KNEE_LIMITS = (-math.pi / 4, math.radians(65))
CRANK_R = 16.8
ARM_R = 13.70
SPRING_PIVOT = (0.,-15.20)
ARM_TRIM = -math.radians(10)
LOWER_TRIM = math.pi/2+math.atan2(SPRING_PIVOT[1],L1+SPRING_PIVOT[0])-1.
PIN_Y = 17.4
EAR_LIFT = 3.95
PIN_SPAN = 81.95
THROW = 25.45
SEAT = 8.0
PISTON_OFFSET = 8.7
PLUNGER = 39.6
COIL_D = 6.25
SPRING_WIRE = .92
SPRING_TOTAL = 28
SPRING_ACTIVE = 27
SPRING_G = 79000.0
SPRING_PRELOAD = 6.47
SPRING_LENGTH = PIN_SPAN - SEAT - PISTON_OFFSET
SPRING_RATE = SPRING_G * SPRING_WIRE ** 4 / (8 * COIL_D ** 3 * SPRING_ACTIVE)


def turn(p, angle):
    c, s = math.cos(angle), math.sin(angle)
    return c*p[0]-s*p[1], s*p[0]+c*p[1]


def normal(angle):
    return math.cos(angle), math.sin(angle)


def add(a, b, s=1.0):
    return a[0] + s * b[0], a[1] + s * b[1]


def cross(a, b):
    return a[0]*b[1] - a[1]*b[0]


def tangent_length(center, big, small):
    return math.sqrt(center**2 - (big - small)**2)


def pitch_perimeter(center, big, small):
    return (2 * tangent_length(center, big, small) + math.pi*(big + small)
            + 2*(big - small)*math.asin((big - small) / center))


class TimingDrive:
    def __init__(self, teeth=DRIVEN, motor=DRIVER, pitch=PITCH, length=BELT_LENGTH, axis_z=8.5):
        self.N = teeth
        self.n = motor
        self.pitch = pitch
        self.large = teeth*pitch/TAU
        self.small = motor*pitch/TAU
        self.loop = length
        self.teeth = int(round(length/pitch))
        self.ratio = teeth/motor
        if min(pitch, motor, teeth) <= 0 or not math.isclose(self.teeth*pitch, length, abs_tol=1e-9):
            raise ValueError("Non-integral belt")
        r, v = self.large, self.small
        lo, hi = r+v+0.5, length/2
        if pitch_perimeter(lo, r, v) >= length:
            raise ValueError("Belt too short for nonintersecting pulleys")
        for _ in range(60):
            mid = (hi+lo)/2
            if pitch_perimeter(mid, r, v) < length:
                lo = mid
            else:
                hi = mid
        self.center = (hi+lo)/2
        self.axis = math.sqrt(self.center**2 - axis_z**2), axis_z
        d = math.atan2(axis_z,self.axis[0])
        beta = math.acos((r-v)/self.center)
        self.entry = d+beta
        self.exit = d+TAU-beta
        self.big_arc = r*(TAU-2*beta)
        self.straight = tangent_length(self.center,r,v)
        self.short_arc = 2*beta*v
        self.pinion_start = self.big_arc+self.straight
        self.pinion_end = self.pinion_start+self.short_arc
        self.pinion_phase = self.exit-self.pinion_start/v
        self.front = normal(self.entry)
        self.back = normal(self.exit)

    def point(self, arc, offset=0.0):
        d = arc % self.loop
        if d < self.big_arc:
            a = self.entry + d/self.large
            p = add((0,0),normal(a),self.large+offset)
            zone = 0
        elif d < self.pinion_start:
            a = self.exit
            n = self.back
            p = add(add((0,0),n,self.large+offset),(-n[1],n[0]),d-self.big_arc)
            zone = 1
        elif d < self.pinion_end:
            a = self.exit + (d-self.pinion_start)/self.small
            p = add(self.axis,normal(a),self.small+offset)
            zone = 2
        else:
            a = self.entry
            n = self.front
            p = add(add(self.axis,n,self.small+offset),(-n[1],n[0]),d-self.pinion_end)
            zone = 3
        return p[0],p[1],a,zone

    def travel(self, hip):
        return (hip-STAND_HIP)*self.large

    def mesh_error(self, arc, hip):
        x,z,angle,zone = self.point(arc)
        if zone == 0:
            dist = (math.atan2(z,x)-self.entry-hip+STAND_HIP)*self.large
        elif zone == 2:
            angle = math.atan2(z-self.axis[1],x-self.axis[0])
            dist = (angle-self.pinion_phase-(hip-STAND_HIP)*self.ratio)*self.small
        else:
            return None
        return math.remainder(dist,self.pitch)


@dataclass(frozen=True)
class RodState:
    knee: float
    compression: float
    proximal: tuple
    distal: tuple
    theta: float
    angle: float
    length: float
    spring_length: float
    crank_mm: float
    rocker_mm: float
    force: float
    spring_Nmm: float
    input_pin: tuple
    output_pin: tuple

    @property
    def spring_torque(self):
        return self.force*self.rocker_mm/1000

    def tie_newtons(self, required_extensor_Nm):
        return (required_extensor_Nm-self.spring_torque)*1000/self.crank_mm


def closure(knee=STAND_KNEE, compression=None):
    if not KNEE_LIMITS[0]-1e-7 <= knee <= KNEE_LIMITS[1]+1e-7:
        raise ValueError("Knee outside URDF travel")
    angle=knee+ARM_TRIM
    theta=math.pi/2+angle
    input_pin=turn((0.,CRANK_R),angle)
    output_pin=add((-L1,0.),input_pin)
    r=turn((0.,-ARM_R),knee+LOWER_TRIM)
    d=add((-L1,0.),r)
    p=SPRING_PIVOT
    length=math.dist(d,p)
    travel=PIN_SPAN-length
    if compression is not None and abs(travel-compression)>1.e-6:
        raise ValueError("Independent travel overconstrains the knee")
    if not 0.<=travel<=THROW:
        raise ValueError("Stroke outside stop")
    along=(d[0]-p[0])/length,(d[1]-p[1])/length
    direction=math.atan2(along[1],along[0]) % TAU
    f=SPRING_RATE*(travel+SPRING_PRELOAD)
    spring_length=length-SEAT-PISTON_OFFSET
    if spring_length<=SPRING_WIRE*(SPRING_TOTAL+1):
        raise ValueError("Coil bind")
    if input_pin[1]<=0.:
        raise ValueError("Link at toggle")
    return RodState(knee,travel,p,d,theta,direction,length,spring_length,
        input_pin[1],-cross(r,along),f,f*.5*(travel+SPRING_PRELOAD),input_pin,output_pin)


def wheel_center(hip,knee):
    return add(turn((-L1,0.),hip),turn((0.,-L2),hip+knee))


DRIVE = TimingDrive()
REST = closure()
SAG = REST.compression
ARM = turn((0.,-ARM_R), LOWER_TRIM)
UPPER = turn((0.,CRANK_R), ARM_TRIM)
