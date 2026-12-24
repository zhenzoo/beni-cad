from rig_pair import *
from build_module import group
from wheel_hub import round_wire,WINDING_A,WINDING_B,repeat
from hip_input import CX,CZ
from shin import DATUM
from shop import Assembly
from params import HIP_Y
import argparse
from functools import lru_cache

WINDINGS={
"Hip":dict(radius=.205,layers=2,step=.461,bend=.306,base=6.872,turns=6,pitch=.501,stack=9.1,tooth=2.59,offset=12.2,stop_y=5.768,gap0=.303,tail=.456),
"Knee":dict(radius=.28,layers=2,step=.618,bend=.446,base=11.537,turns=8,pitch=.612,stack=9.9,tooth=3.2,offset=20.75,stop_y=13.617,gap0=.419,tail=.555),
"Wheel":dict(radius=.216,layers=3,step=.452,turns=8,pitch=(WINDING_B-WINDING_A)/8)}
COPPER=dict(Hip=.373,Knee=.518,Wheel=.399)
SLOTS=dict(Hip=9,Knee=12,Wheel=12)
AXES=dict(Hip=(CX,0.,CZ),Knee=(0.,-HIP_Y,0.),Wheel=(0.,0.,DATUM))
ROLE=dict(Hip=("Hip_Drive_Winding","髋电机双层绕组","base",["Hip_Stator_Laminations","Hip_Drive_Motor"]),
 Knee=("Knee_Motor_Copper_Stator","膝电机双层绕组","thigh",["Knee_Stator_Core","Knee_Stator_Seat"]),
 Wheel=("Wheel_Hub_Motor_Core","轮毂三层绕组","shin",["Wheel_Hub_Stator_Core","Wheel_Hub_Stator_Seat","Wheel_Star_Joints"]))

@lru_cache(None)
def spool(key):
    q=WINDINGS[key]
    winding,length=round_wire(**q)
    p=repeat(winding,SLOTS[key])
    p.translate(V(*AXES[key]))
    spec=dict(design=key,turns=q["turns"]*q["layers"],layers=q["layers"],pitch_mm=q["pitch"],turns_per_layer=q["turns"],wire_d_mm=q["radius"]*2,
       conductor_d_mm=COPPER[key],single_length_mm=length,coils=SLOTS[key],centerline=q)
    return p,spec

def build(job,keys):
    t=time.monotonic()
    d=App.newDocument("Beni_Drive_Windings")
    base=group(d,"Beni_Assembly")
    hip=group(d,"Mod_06_Central_Hip_Motor_Module",base)
    reg=PartRegistry(d)
    for s,sign in (("Left",1),("Right",-1)):
        gr=dict(Hip=hip,Knee=group(d,s+"_Thigh_"+s[0]+"1",base),Wheel=group(d,s+"_Shin_"+s[0]+"2",base))
        for k in keys:
            a=Assembly(reg,gr[k],s,sign)
            key,title,mot,mates=ROLE[k]
            shape,spec=spool(k)
            a.add(key,shape.copy(),title,"WINDING",mot,"绕线夹具逐槽嵌入，层间换向，端部焊接",mates,
                  source="reconstructed envelope and phase routing",confidence="Winding geometry and conductor model, not a factory winding specification",joint="wound_insert",detail=spec)
            print(s,k,len(shape.Solids),spec["single_length_mm"],time.monotonic()-t,flush=True)
    finish(d,reg.items,dict(boards={},board_count=0),job,{},set(),t)

if __name__=="__main__":build(sys.argv[1],sys.argv[2:] or list(WINDINGS))
