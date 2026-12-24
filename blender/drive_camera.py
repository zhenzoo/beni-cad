import math
import sys
from pathlib import Path
from dataclasses import dataclass
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"cad"))
from shot_design import Caption, Pointer, View, camera_path, ease, envelope, mix, vec, cut
from kinematics import DRIVE, REST, STAND_HIP, STAND_KNEE, SEAT, PIN_Y, L1, closure
from rig_motion import xyz, motion_frames, move

DURATION=20.
HIP_TRACK=[
    (0.,.23,.5,.7),(1.36,.3,.5,.7),
    (4.42,.85,.5,.75),(7.00,.06,.5,.65),
    (8.09,.24,.52,.75),(9.48,.24,-.47,1.55),(10.72,.26,-.41,1.38),
    (12.5,.28,.50,.7),(13.38,.3,.5,.7),
    (14.53,.3,-.06375747278632336,.1),(15.04,.3,-.06375747278632336,.1),
    (15.55,.3,-.3727272962550831,4.2),(15.89,.3,-.3727272962550831,4.2),
    (17.32,.29,.52,.4),(18.08,.30,.46,1.2),
    (19.25,.3,.5,.7),(20.,.3,.5,.7)]
KEYS=[
    (0.,View(-135,29,(-8,33,-3),119.,951,515,84)),
    (1.92,View(-100,8,(12,29,0),91,1060,483,115)),
    (4.53,View(-92,4,(12,29,1),88,1045,488,121)),
    (5.13,View(-67,16,(48,28,8.5),21.8,1108,465,107)),
    (6.97,View(-78,7,(47,29,8.8),20.2,1098,473,109)),
    (7.61,View(-118,18,(0,27,0),82,1075,483)),
    (9.92,View(-129,16,(0,23,0),82,1070,485)),
    (11.57,View(-269,7,(-33,61,-15),96,1059,472,115)),
    (13.33,View(-273,4,(-33,61,-15),93,1066,466,115)),
    (13.98,View(-260,18,(-35,61,-22),71,1080,449,110)),
    (16.53,View(-268,10,(-35,61,-22),70,1080,449,110)),
    (17.28,View(-275,4,(-33,60,-14),92,1060,445,115)),
    (18.0,View(-275,4,(-33,60,-14),92,1060,445,115)),
    (19.79,View(-234,23,(-11,40,-6),136,1030,504,85)),
    (20.,View(-234,23,(-11,40,-6),136,1030,504,85))]
TITLES=(
    Caption(.87,4.47,"Drive the *hip.*","髋关节带传动",(("2 mm","节距"),("16","主动轮齿数"))),
    Caption(5.06,7.00,"Tooth by *tooth.*","同步带啮合",x=1325,y=780),
    Caption(7.71,10.05,"Two drives, *one axis.*","双驱动同轴布置"),
    Caption(11.35,13.6,"Bend the *knee.*","膝关节连杆"),
    Caption(13.95,17.85,"Load & *release.*","弹簧蓄能与回弹"),
    Caption(18.88,19.97,"Back in *motion.*","轮腿传动总成"))
POINTERS=(
    Pointer(1.77,4.36,"Timing belt","齿形同步带","2M–210",(428,233),"belt",-1),
    Pointer(2.33,4.4,"Pinion","主动带轮","16 T",(1600,144),"drive"),
    Pointer(5.23,6.93,"Pitch","相邻齿距","2 mm",(1653,118),"mesh"),
    Pointer(7.83,9.72,"Rotor","膝驱动转子","同轴输出",(476,176),"bell",-1),
    Pointer(8.21,9.79,"Stator","电机定子","铜绕组",(1546,483),"stator"),
    Pointer(11.5,13.29,"Crank","驱动曲柄","髋端输入",(317,298),"pin",-1),
    Pointer(11.95,13.39,"Rocker","小腿摇臂","膝端输出",(1588,719),"link"),
    Pointer(14.09,16.77,"Spring","压缩弹簧","轴向储能",(301,350),"spring",-1),
    Pointer(14.31,16.84,"Piston","活塞推杆","伸缩导向",(1550,854),"piston"))
POSE_SAMPLES=(12.9,14.76,15.73)


@dataclass
class DriveFrame:
    view: View
    frames: dict
    state: object
    hip: float
    anchors: dict
    shell: float
    input_fade: float
    cutaway: float
    bearing: float
    crown: float
    linkage: float
    carrier: float

    def visible(self,key,tag):
        if key.startswith("Hip_Drive_Shaft") and key.endswith(".inside"):
            return self.cutaway
        if key.startswith(("Knee_Spring_Suspension","Knee_Guide_Collar","Knee_Guide_Seal")):
            return self.linkage*(1. if key.endswith(".inside") else self.shell)
        if key.startswith("Thigh_Carrier"):
            return self.carrier
        if key.startswith(("Knee_Drive_Crank","Knee_Crank","Knee_Rocker","Knee_Hinge","Knee_Bearing","Knee_Inner","Knee_Cage","Knee_Shields","Knee_Spacers","Knee_Circlip")) or tag in ("coupler","slider","coil","rod","knee_balls","rocker","shin"):
            return self.linkage
        if key.startswith(("Hip_Motor_Bracket","Central_Hip_Motor","Hip_Belt_Tensioner","Hip_Drive_","Hip_Phase","Hip_Stator","Hip_Rotor","Hip_Input_","Hip_Front_")):
            return self.input_fade
        if key.startswith(("Hip_Pinion","Hip_Timing","Hip_Belt")):
            return self.cutaway
        if key.startswith(("Hip_Driven","Hip_Crown","Hip_Cage","Hip_Drum","Hip_Spider")):
            return self.crown
        if key.startswith(("Hip_Main","Hip_Pulley_Shear","Hip_Bearing","Hip_Flange","Hip_Journal")):
            return self.bearing
        return 1.


def frame_at(t):
    hip,knee,_=cut(t,HIP_TRACK)
    state=closure(knee)
    frames=motion_frames(hip,knee)
    view=camera_path(t,KEYS)
    along=(math.cos(REST.angle),math.sin(REST.angle))
    def point(d):
        return (REST.proximal[0]+along[0]*d,PIN_Y,REST.proximal[1]+along[1]*d)
    x,z,_,_=DRIVE.point(DRIVE.pinion_end-1.50)
    bx,bz,_,_=DRIVE.point(DRIVE.big_arc*.38,.5)
    anchors={
        "drive":(DRIVE.axis[0],25.,DRIVE.axis[1]),
        "mesh":(x,25.6,z),
        "belt":(bx,25.7,bz),
        "pin":xyz(frames["crank"],(REST.input_pin[0],PIN_Y,REST.input_pin[1])),
        "link":xyz(frames["slider"],point(REST.length)),
        "spring":xyz(frames["rod"],point(SEAT+state.spring_length*.32)),
        "piston":xyz(frames["slider"],point(REST.length-16)),
        "seat":xyz(frames["rod"],point(SEAT)),
        "plate":xyz(frames["slider"],point(SEAT+REST.spring_length)),
        "stator":xyz(frames["thigh"],(12.5,-26.,7.)),
        "bell":xyz(frames["thigh"],(-19.,-22.,1.))}
    amt=1-envelope(t,12.88,18.6,.83,.6)
    return DriveFrame(view,frames,state,hip,{k:view.project(v) for k,v in anchors.items()},amt,
        1-envelope(t,.66,19.51,.75,.6),
        1-envelope(t,7.06,19.36,.64,.61),
        1-envelope(t,9.86,18.88,.5,.51),
        1-envelope(t,7.37,19.14,.62,.54),
        1-envelope(t,.14,10.92,.6,.8),
        1-envelope(t,.08,19.05,.57,.84))


def compose(t,im,frame,strict=False):
    from shot_type import Lettering
    text=Lettering(im,strict)
    for title in TITLES:
        text.title(title,t)
    for p in POINTERS:
        text.pointer(p,t,frame.anchors[p.anchor])
    p=envelope(t,13.96,17.04,.20,.26)
    if p>.002:
        from shot_type import line, AA
        a,b=[np.array(frame.anchors[k]) for k in ("seat","plate")]
        delta=b-a
        axis=delta/np.linalg.norm(delta)
        v=np.array([-axis[1],axis[0]])
        shift=173.*71./frame.view.height_mm
        for point in (a,b):
            text.hairline((point+.665*v*shift,point+v*(shift+12.)),p,1.25)
            text.hairline((point+v*(shift-6.)-axis*6.,point+v*(shift+6.)+axis*6.),p,1.75)
        text.hairline([a+v*shift,b+v*shift],p,1.5)
        middle=(a+b)*.5+v*(shift+53)
        tag=line(f"{frame.state.spring_length:04.1f} mm","mono",37)
        pos=middle-np.array(tag.size)/AA*.5
        text.mark(tag,pos,p,role="弹簧长度")
    return text


def layout_sample():
    from shot_type import paper
    ranges={}
    frames=0
    for t in np.arange(0,DURATION,1/30):
        f=frame_at(t)
        for p in POINTERS:
            if p.start<t<p.end:
                ranges.setdefault(p.anchor,[]).append(f.anchors[p.anchor])
        if frames%6==0:
            compose(t,paper(480),f,True)
        frames+=1
    for key,p in ranges.items():
        print(key,np.round(np.min(p,axis=0)),np.round(np.max(p,axis=0)))
    print(frames)


if __name__=="__main__":
    layout_sample()
