from math import cos,sin,pi
from dataclasses import dataclass

LENGTH=51.
HEIGHT=75.
GRIP_WIDTH=63.
COVER=52.6
TUB=44.8
BACK_R=6.
LED_Z=19.85
LED_PITCH=10.
LED_Y=tuple((n-1.5)*LED_PITCH for n in range(4))
BUTTON_Z=-18.05
BUTTON_R=6.04
TAB_HEIGHT=32.
LATCH_TRAVEL=1.72
JOIN=17.2
CONTACT=30.88
CONTACT_PITCH=2.05
CONTACT_Y=tuple((n-4)*CONTACT_PITCH for n in range(9))
FAR_X=43.7
WALL=1.65
SPLIT=.19
CAMERA_REF="Mondo I0982A • Beni ZH V1.1 pp.6,68,87 / EP2 25.72,52.55,118.28 s"
FACE_REF="user_img_01..03 / luoboyi 01 & 05"
CANDIDATE="Internal construction reconstructed, no teardown of the sealed pack"
DIRECTION="X positive into chassis, Y left, Z up"


@dataclass(frozen=True)
class Gauge:
    source:str
    bounds:tuple
    pads:tuple
    lens:tuple
    button:tuple
    cap:tuple

    def geometry(self):
        x0,y0,x1,y1=self.bounds
        u0,v0,u1,v1=self.pads
        a,b=self.button
        y=.5*(y0+y1)
        scale=(y1-y0)/HEIGHT
        rows=[c[1] for c in self.lens]
        return dict(body_mm=(x1-x0)/scale,grip_mm=(u1-u0)/scale,tab_mm=(v1-v0)/scale,
                    led_z_mm=(y-sum(rows)/4)/scale,led_pitch_mm=(self.lens[3][0]-self.lens[0][0])/3/scale,
                    button_z_mm=(y-b)/scale,button_outer_mm=2*self.cap[0]/scale,pixels_mm=scale)


VIEWS=[
    Gauge("JD 01, crop (636,1300)",(152,67,816,1016),(86,339,885,738),
          ((299.2,290.9),(425.6,290.),(551.5,290.4),(677.7,290.8)),(488.5,768.5),(78.7,)),
    Gauge("Mondo EP2 25.72 s, analysis crop 599 x 714",(110,134,494,676),(81,285,532,519),
          ((192.1,257.8),(266.,258.5),(340.1,259.),(414.2,259.4)),(301.,541.),(45.2,)),
    Gauge("User rear installed, crop 825 x 609",(236,90,550,540),(213,215,574,407),
          ((299,202),(362,202),(421,202),(482,202)),(392,435),(37.8,))
]


def compare():
    test=dict(body_mm=COVER,grip_mm=GRIP_WIDTH,tab_mm=TAB_HEIGHT,led_z_mm=LED_Z,led_pitch_mm=LED_PITCH,button_z_mm=BUTTON_Z,button_outer_mm=12.52)
    return [{"source":v.source,"apparent":v.geometry(),"model_minus_projection":{key:round(val-v.geometry()[key],3) for key,val in test.items()}} for v in VIEWS]


def samples(x0,length,depth,w,h,fillet,shrink,taper=0.):
    p=(0.,0.,0.,.385,.698,1.)
    z=tuple(1.-v for v in reversed(p))
    result=[]
    for x,r in zip(p,z):
        u=depth*x
        loss=shrink*(1-r)+(length-u)*taper
        result.append((x0+u,w*.5-loss,h*.5-loss,fillet-shrink*(1-r)))
    result.append((x0+length,w*.5,h*.5,fillet))
    return result


def outline(x,a,b,r):
    d=.305
    e=.61
    c=[(0.,0.),(d,0.),(e,0.),(1.,1.-e),(1.,1.-d),(1.,1.)]
    q=[(a-r+r*i,b-r*j) for i,j in c]
    def corners(s,t):
        return [(x,s*y,t*z) for y,z in q]
    turns=[corners(1,1),corners(1,-1)[::-1],corners(-1,-1),corners(-1,1)[::-1]]
    curves=[]
    for i in range(4):
        curves.extend([[turns[i-1][-1],turns[i][0]],turns[i]])
    return curves


def blank():
    return samples(0.,JOIN-SPLIT*.5,5.48,COVER,HEIGHT,BACK_R,4.48,.0192)
