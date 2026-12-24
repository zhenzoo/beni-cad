from dataclasses import dataclass
from math import cos, sin, pi, radians, dist, log, exp

W = 1920
H = 1080
BG = (243,241,237)
PAPER = (254,253,251)
INK = (32,31,29)
MID = (76,74,70)
HAIR = (55,53,49)
MICRODUCK_TIMING = {
    "open": (3.53,4.10,5.40,5.73),
    "turn": (7.53,7.70,8.13,8.57),
    "handoff": (12.07,12.47,12.67,13.33),
    "board": (19.87,20.13,20.23,21.37),
    "inventory": (30.47,31.27,31.47,32.70),
}


def ease(x,start=0.,end=1.):
    f = min(1.,max(0.,(x-start)/(end-start)))
    return f**3*(10.+f*(6.*f-15.))


def ramp(x,a,b):
    f = min(1.,max(0.,(x-a)/(b-a)))
    return f*f*(3.-2.*f)


def envelope(t,start,end,attack=.24,release=.21):
    return min(ramp(t,start,start+attack),1.-ramp(t,end-release,end))


def mix(a,b,k):
    return a+(b-a)*k


def vec(a,b,k):
    return tuple(mix(i,j,k) for i,j in zip(a,b))


def cut(t,track):
    if t<=track[0][0]:
        return track[0][1:]
    for a,b in zip(track,track[1:]):
        if t<=b[0]:
            return vec(a[1:],b[1:],ease(t,a[0],b[0]))
    return track[-1][1:]


@dataclass(frozen=True)
class View:
    az: float
    elevation: float
    target: tuple
    height_mm: float
    u: float=1110.
    v: float=505.
    lens: float=95.

    def basis(self):
        a,e=radians(self.az),radians(self.elevation)
        return ((-sin(a),cos(a),0.),(-cos(a)*sin(e),-sin(a)*sin(e),cos(e)),(cos(a)*cos(e),sin(a)*cos(e),sin(e)))

    def blend(self,other,r):
        return View(mix(self.az,other.az,r),mix(self.elevation,other.elevation,r),
            vec(self.target,other.target,r),exp(mix(log(self.height_mm),log(other.height_mm),r)),
            mix(self.u,other.u,r),mix(self.v,other.v,r),mix(self.lens,other.lens,r))

    def project(self,xyz):
        rel = tuple(float(p)-float(q) for p,q in zip(xyz,self.target))
        x,y,z = (sum(a*b for a,b in zip(axis,rel)) for axis in self.basis())
        scale = H/(self.height_mm-z*20.25/self.lens)
        return self.u+scale*x,self.v-scale*y

    def camera(self):
        focal_dist=self.height_mm*self.lens/20.25
        pos=tuple(a+focal_dist*b for a,b in zip(self.target,self.basis()[2]))
        return pos,(W/2-self.u)/W,(self.v-H/2)/W


def camera_path(t,keys):
    if t<=keys[0][0]:
        return keys[0][1]
    for (a,first),(b,second) in zip(keys,keys[1:]):
        if t<=b:
            return first.blend(second,ease(t,a,b))
    return keys[-1][1]


@dataclass(frozen=True)
class Caption:
    start: float
    end: float
    en: str
    cn: str
    figures: tuple=()
    x: float=154.
    y: float=746.


@dataclass(frozen=True)
class Pointer:
    start: float
    end: float
    en: str
    cn: str
    spec: str
    at: tuple
    anchor: str
    facing: int=1


@dataclass(frozen=True)
class Light:
    rgb: tuple
    roughness: float
    metal: float
    size: float=0.
    bump: float=0.
    coat: float=0.


SURFACES={
    "PC_ABS_WHITE":Light((228,227,220),.52,.012,.27,.16,.035),
    "PC_ABS_CHARCOAL":Light((50,50,53),.57,.025,.23,.14),
    "PA6_GF30":Light((222,221,212),.56,.01,.27,.12),
    "PC_ABS_ORANGE":Light((240,83,41),.45,.02,.19,.09,.13),
    "RUBBER_TIRE":Light((103,104,102),.73,0,.245,.2),
    "SILICONE_SEAL":Light((38,37,37),.69,0,.12,.08),
    "TIMING_BELT":Light((31,30,32),.70,0,.16,.15),
    "SILICON_STEEL":Light((75,76,77),.31,.72,.08,.05),
    "BLACK_ALU":Light((44,45,47),.34,.64,.12,.05),
    "ALU_6061":Light((191,190,186),.3,.83,.092,.07),
    "STEEL_BEARING":Light((192,194,194),.205,.94,.045,.04),
    "SPRING_WIRE":Light((101,102,105),.2,.9,.055,.045),
    "COPPER_COIL":Light((187,100,52),.21,.84,.035,.03,.3),
    "BRASS":Light((202,160,99),.265,.78,.09,.05),
    "MAGNET_N52":Light((113,116,119),.24,.89,.052,.04),
    "PCB_FR4":Light((36,70,58),.48,.08,.085,.055,.15),
    "IC_PACKAGE":Light((35,37,39),.51,0,.16,.09),
    "NICKEL_STRIP":Light((170,171,167),.31,.83,.04,.035),
    "SILICONE_WIRE":Light((35,35,36),.55,.01,.10,.06,.12),
    "FPC_POLYIMIDE":Light((136,79,29),.43,.24,.074,.061,.31),
    "CONN_IVORY":Light((231,224,199),.52,0,.105,.071),
    "OPTICAL_GLASS":Light((28,42,61),.126,.44,0,0,.64),
    "INSULATOR_GREEN":Light((40,91,79),.6,.01,.16,.11),
    "LED_EYE_EMISSIVE":Light((192,207,249),.23,.02,.042,.05,.5),
    "CONN_YELLOW":Light((245,171,52),.53,0,.12,.08),
    "LIION_CELL":Light((66,110,159),.39,.04,.067,.045,.21),
}
