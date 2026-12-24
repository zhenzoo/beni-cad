from head_skin import *
from wheel_hub import round_wire
from rotary import repeat

SLOTS,POLES=12,14
RATE=5.
SWEEP=270.
HARD=271.
TOOTH=1.821
STACK=5.27
BACK=12.03
SHOES=16.26
OD=17.352
GAP=.368
MAGNET=1.432
IRON=OD+GAP+MAGNET
CUP=20.359
CZ=53.862
TAIL=.336
BOTTOM=49.51
BASE_R=12.318
WIND=dict(radius=.122,layers=2,step=.274,bend=.22,base=BASE_R,turns=13,pitch=.269,stack=STACK,
              tooth=TOOTH,offset=CZ,stop_y=BOTTOM,gap0=.224,tail=TAIL)
COPPER=.218
YOKE="Head_Yaw_Stator"
BELL="Head_Yaw_Cup"
STEM="Head_Yaw_Shaft"
WINDING="Head_Yaw_Winding"
YB="Head_Yaw_Bridge"
BASE_PLATE="Neck_Yaw_Seat"
CROWN="Head_Crown"
RACE="Head_Yaw_Bearing"
SLIDER="Head_Yaw_Limiter"
CIRCUIT="Head_Yaw_Sensing"
F="yaw_stator"
R="yaw_rotor"

def anchor(b):
    b.scope="Head_Yaw_Machine"
    b.trace="Mondo Beni ZH V1.1 E.1, KpopRC 540.3 s and 553.4 s, Open-Beni yaw joint. 6704ZZ drawing by SMB Bearings."
    b.assumption="Design exercise. 12N14P direct drive, fibre and gear geometry, materials, phase order, wire turns, hard stop and bearing internals inferred. OEM motor code not known."

def phase_stations():
    return [(i,j,*turned_xy(BASE_R,j*TAIL,i*30.)) for i in range(SLOTS) for j in (-1,1)]

def turned_xy(x,y,deg):
    a=math.radians(deg)
    return x*math.cos(a)-y*math.sin(a),x*math.sin(a)+y*math.cos(a)

def wind(b):
    anchor(b)
    piece,length=round_wire(**WIND)
    piece=bop(piece,X,90.)
    for i in range(SLOTS):
        key=WINDING+"_"+("%02d"%(i+1))
        phase="AacCBbaACcbB"[i]
        b.put(key,turned(piece,30.*i),"偏航定子线圈 "+str(i+1),"WINDING","绕线架分两层反向排线，过槽绝缘，端部剥漆浸锡",
              [YOKE,CIRCUIT],F,"winding",kind="motor",phasing=phase,turns=26,conductor_d_mm=COPPER,
              wire_d_mm=2*WIND["radius"],pitch_mm=WIND["pitch"],length_mm=length,layer_count=2)
    b.checks["motor"]=dict(stations=phase_stations(),wire=WIND,length_mm=length,copper_mm=COPPER,slot_count=SLOTS,poles=POLES)
    print("wire",length,flush=True)
