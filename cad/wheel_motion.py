import math
from rig_motion import move,rotate

TIRES=("Wheel_Standard_","Wheel_OffRoad_")
PLATE=("Wheel_Index_Dot","Wheel_Drive_Screws","Wheel_Quick_Plate")
SWING=20.5


def seam(which,part,pinch,offset=0.,roll=0.,side=1):
    if which not in TIRES:
        raise ValueError(which)
    grip=1. if part.startswith(which+"Grip_A_") else -1. if part.startswith(which+"Grip_B_") else 0.
    return move(y=side*offset)@rotate(math.radians(roll-grip*SWING*pinch))


def group(name):
    name=name.removesuffix("_Left").removesuffix("_Right")
    if name.startswith(PLATE):
        return "release"
    if name.startswith("Shin_"):
        return "beam"
    if not name.startswith("Wheel_Hub_"):
        return "other"
    short=name[len("Wheel_Hub_"):]
    if short in ("Stator_Seat","Seat_Screws"):
        return "stator"
    if short in ("Stator_Core","Motor_Core"):
        return "coils"
    if short in ("Cowl","Back_Cap"):
        return "lid"
    if short in ("Rotor_Return","Rotor_Magnets","Adhesive"):
        return "rotor"
    if short in ("Rotor_Cup","Return_Screws"):
        return "cup"
    if short=="Shaft_Clip":
        return "clip"
    if short=="OilSeal":
        return "seal"
    if short.startswith("Front_"):
        return "front"
    if short.startswith("Rear_"):
        return "rear"
    return "shaft"
