import math

M=.35
ZS=20
ZP=30
ZR=ZS+2*ZP
N=4
CENTER=(ZS+ZP)*M*.5
RATIO=1.+ZR/ZS
ALPHA=math.radians(20)
B=.039
INSET=.036
GEAR0=34.51
GEAR1=41.41
FACE=GEAR1-GEAR0
PIN=1.38
BEARING=1.788
BORE=2.44
SUN_R=ZS*M*.5-1.25*M
PRELOAD=0.
ROLES={"Knee_Coaxial_Motor_Rotor":"knee_motor","Knee_Rotor_Magnets":"knee_motor","Knee_Pilot_Inner_Race":"knee_motor",
    "Knee_Pilot_Balls":"knee_motor_cage","Knee_Pilot_Cage":"knee_motor_cage"}

def planet_angles(i):
    a=i*math.tau/N
    return a,a+math.pi+(ZS*a-math.pi)/ZP

def pin_pos(i):
    a=i*math.tau/N
    return CENTER*math.cos(a),CENTER*math.sin(a)

def xy(angle,r):
    return r*math.cos(angle),r*math.sin(angle)

def parameters(n,internal,clear=B):
    pitch=n*M*.5
    base=pitch*math.cos(ALPHA)
    lo=pitch-M*(1. if internal else 1.25)
    hi=pitch+M*(1.25 if internal else 1.)
    inv=math.tan(ALPHA)-ALPHA
    def angle(r):
        a=math.acos(min(1.,base/r))
        return math.pi*.5/n+inv-(math.tan(a)-a)+clear*(1. if internal else -1.)/(4*pitch)
    return pitch,base,lo,hi,angle

def profile(n,internal=False,steps=12,phase=0.,clear=B):
    r,b,lo,hi,ang=parameters(n,internal,clear)
    a0=ang(lo)
    a1=ang(hi)
    if not 0.<a1<a0<math.pi/n:raise ValueError((n,a0,a1))
    arc=math.tau/n
    begin=max(lo,b)
    rr=[begin+(hi-begin)*(i/steps)**1.5 for i in range(steps+1)]
    for k in range(n):
        t=phase+k*arc
        def flank(direction):
            return [xy(t+direction*ang(a),a) for a in rr]
        left=flank(-1)
        right=flank(1)
        if lo<b:yield "line",[xy(t-a0,lo),left[0]]
        yield "involute",left
        yield "arc",[left[-1],xy(t,hi),right[-1]]
        yield "involute",right[::-1]
        if lo<b:yield "line",[right[0],xy(t+a0,lo)]
        yield "arc",[xy(t+a0,lo),xy(t+arc*.5,lo),xy(t+arc-a0,lo)]

def outline(n,internal=False,phase=0.,steps=15):
    return [p for kind,ps in profile(n,internal,steps,phase) for p in ps[:-1]]

def register(knee):
    return dict(knee_motor=knee*RATIO,planet_carrier=knee,planet_own=knee*(1.-ZR/ZP))

def gear_data():
    return dict(module_mm=M,pressure_deg=math.degrees(ALPHA),sun_teeth=ZS,planet_teeth=ZP,annulus_teeth=ZR,count=N,ratio=RATIO,
        center_distance_mm=CENTER,face_mm=FACE,backlash_mm=B,shaft_bore_mm=BORE*2,
        source="Envelope inside reconstructed journal. Reduction design to be tested against current limits. Internal tooth counts and gear type unobserved.")
