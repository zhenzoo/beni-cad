from pathlib import Path
import math
from pack_profile import CONTACT,CONTACT_PITCH
from kinematics import DRIVE,BELT_ORIGIN,BELT_WIDTH

ROOT=Path(__file__).resolve().parents[1]
REAR=-93.35
TIP=166.+REAR
BAT_Z=-2.05
BAY_WALL=REAR+53.04
FRONT=70.95
BASE=-40.05
ROOF=43.72
COLLAR_RADIUS=29.65
SHOULDER=41.4
USB_Z=38.93
REAR_REFERENCE="reference/xhs_notes/06_luoboyi_real_teardown/05.jpg"
SIDE_IMAGE="reference/user_images_20261212/user_img_06.jpg"
SIDE_REFERENCE=f"{SIDE_IMAGE}, image 2250×3000, crop x600:1662 y1206:2376, width 1360"
BOTTOM_REFERENCE="kpopRC Ds3sKpndzTA 358.3 s, crop (782,275,1276,790), width 874"
FRONT_REFERENCE="reference/xhs_notes/06_luoboyi_real_teardown/08.jpg"
RIB_REFERENCE="底壳_1112.stp / 上盖_1112.stp, DFM comparison only"
SERVICE="Beni ZH V1.1 §3.2 / rear photo 05 / kpopRC 354.71, 358.30, 410–422, 528.528 s"
PROJECTION="Side & rear measured in photographs, scaled by pack and baseline, inferred cross sections"
LEFT=1
RIGHT=-1
FRONT_LENS=(70.,30.035,-16.)
PACK_SIZE=(51.,63.,75.)
PAD_POINTS=[(x,y) for x,y1 in ((22.,20.),(-43.,20.5)) for y in (-y1,y1)]
DOCK_POINTS=[(-15.61,y) for y in (-17.,17.)]
UNDERSIDE_STUDS=[(x,s*y) for x,y in ((56.2,15.8),(39.35,34.),(-17.88,32.62),(-22.15,17.)) for s in (1,-1)]
FLANK_STUDS=[(30.84,-18.67),(-30.16,13.2)]
BELT_R=DRIVE.N*DRIVE.pitch/math.tau+.785
PROFILE_KEYS=[
    ("nose",73,584,29),
    ("pack_top",1287,150,20),
    ("pack_base",1287,702,20),
    ("front_fastener",375,549,39),
    ("under_fastener",290,631,35),
    ("cover",970,90,19),
    ("shoulder",609,92,10),
    ("flap",1166,103,23),
    ("guide",1203,277,30)]
BOTTOM_KEYS=[
    ("contact",318,556,561,565),
    ("skid_front",304,287,593,296),
    ("skid_rear",283,750,579,765),
    ("camera_screws",345,76,575,82),
    ("outside_front",203,206,708,224),
    ("outside_rear",208,566,673,586),
    ("under_dock",316,604,560,615)]
SERVICE_EVIDENCE=[
    ("bottom cover",8,4,"observed pairs of fastener heads and skid pads"),
    ("front stereo bar",2,0,"lower black apertures, flex tails, transverse PCB in opened chassis"),
    ("side panels",4,0,"forward seam near hip and rear upper seam on respective side, opposite side inferred where obscured"),
    ("distribution",3,5,"two upper bolts, lower bolt and 5 cable headers"),
    ("structural cradle",None,None,"cross section and captive hardware inferred")]


def shift():
    from params import BAT_X_CENTER,BAT_Z_CENTER,BAT_L
    return REAR-BAT_X_CENTER+BAT_L*.5,0.,BAT_Z-BAT_Z_CENTER
