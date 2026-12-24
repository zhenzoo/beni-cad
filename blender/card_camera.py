import math,sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from shot_design import View,ease,camera_path
from rig_motion import move

FPS=24
N=480
TEST=[0,15,36,48,67,83,95,96,107,131,149,165,178,206,214,242,258,265,276,299,321,337,354,377,399,417,426,435,459,479]
POST=[
 View(-27.,21.,(3.,0.,76.),103.,960.,545.,98.),
 View(0.,90.,(-8.,0.,81.),62.,960.,540.,598.),
 View(180.,-90.,(-8.,0.,81.),62.,960.,540.,598.),
 View(0.,90.,(-11.8,0.,65.45),67.,960.,540.,598.),
 View(180.,-90.,(-11.8,0.,65.45),67.,960.,540.,598.),
 View(0.,0.,(39.9,0.,68.75),26.,960.,540.,603.),
 View(180.,0.,(39.9,0.,68.75),26.,960.,540.,603.),
 View(-67.,27.,(-8.63,-16.4,82.47),12.1,960.,540.,96.),
 View(170.,9.,(-30.,5.,73.5),31.,960.,540.,95.),
 View(0.,78.,(-9.,.8,81.8),33.,960.,540.,128.),
 View(-10.,27.,(-8.,0.,81.),63.,960.,540.,112.),
 View(-9.,57.,(-11.5,-.4,66.4),27.5,1172.,529.,97.)]
K=[
 (0,View(-33.,22.,(6.,0.,75.),105.,1102.,539.,89.)),
 (11,View(-33.,22.,(6.,0.,75.),105.,1102.,539.,89.)),
 (38,View(-8.,4.,(40.,0.,69.),46.,1161.,540.,84.)),
 (45,View(0.,0.,(40.,0.,68.75),32.,1160.,538.,103.)),
 (72,View(0.,0.,(40.,0.,68.75),32.,1160.,538.,103.)),
 (94,View(180.,0.,(39.88,0.,68.75),31.,1160.,538.,103.)),
 (110,View(180.,0.,(39.88,0.,68.75),31.,1160.,538.,103.)),
 (111,View(8.,44.,(-3.5,0.,65.7),60.,1185.,527.,79.)),
 (135,View(0.,85.,(-11.5,0.,65.7),68.,1185.,530.,117.)),
 (146,View(0.,85.,(-11.5,0.,65.7),68.,1185.,530.,117.)),
 (163,View(-9.,57.,(-11.5,-.4,66.4),27.5,1172.,529.,97.)),
 (198,View(-9.,57.,(-11.5,-.4,66.4),27.5,1172.,529.,97.)),
 (199,View(184.,-12.,(-28.,4.1,69.),21.,1126.,540.,90.)),
 (229,View(166.,5.,(-30.,4.56,73.),30.,1123.,540.,99.)),
 (246,View(166.,5.,(-30.,4.56,73.),30.,1123.,540.,99.)),
 (262,View(173.,-5.,(-31.,5.47,79.9),16.,1120.,542.,88.)),
 (263,View(22.,-47.,(-21.,5.,80.),42.,1201.,541.,81.)),
 (278,View(0.,-83.,(-8.,0.,81.),64.,1200.,536.,131.)),
 (300,View(0.,-83.,(-8.,0.,81.),64.,1200.,536.,131.)),
 (325,View(0.,-5.,(-8.,0.,81.),54.,1200.,542.,127.)),
 (347,View(0.,86.,(-8.,0.,81.),64.,1200.,537.,128.)),
 (356,View(0.,86.,(-8.,0.,81.),64.,1200.,537.,128.)),
 (357,View(-18.,63.,(-8.2,1.4,81.9),32.,1144.,514.,99.)),
 (391,View(-7.,76.,(-8.2,.74,81.9),27.,1144.,514.,109.)),
 (402,View(-7.,76.,(-8.2,.74,81.9),27.,1144.,514.,109.)),
 (403,View(-58.,41.,(-8.7,-16.5,82.45),17.,1165.,526.,92.)),
 (429,View(-72.,24.,(-9.,-16.5,82.6),11.8,1153.,523.,117.)),
 (451,View(-72.,24.,(-9.,-16.5,82.6),11.8,1153.,523.,117.)),
 (452,View(-33.,27.,(-7.,0.,77.),72.,1030.,540.,96.)),
 (479,View(-19.,18.,(4.,0.,77.),102.,1001.,538.,89.))]
def at(i):
    index=i-N
    if index>=0:
        sub=["stack","cpu","cpu","isp","isp","sensor","sensor","bga","bridge","cpu","cpu","foil"][index]
        view=POST[index]
        return SimpleNamespace(view=view,t=i/FPS,f=i,sub=sub,spread=1. if index==7 else 0.,sink=0.,post=index)
    sub="stack" if i<42 or i>=452 else "sensor" if i<=110 else "isp" if i<=198 else "bridge" if i<=262 else "cpu" if i<=402 else "bga"
    view=camera_path(i,K)
    return SimpleNamespace(view=view,t=i/FPS,f=i,sub=sub,spread=ease(i,405,430),sink=1.-ease(i,452,476) if i>=452 else 0.,post=-1)

def where(row,q):
    n=row["id"]
    tag=row["motion"]
    ident=n.split("_",2)
    board=ident[1] if ident[0]=="PCB" else None
    if q.sub in ("stack","bridge"):
        if q.sub=="bridge" and (board not in (None,"CPU","ISP") or n.startswith("Head_RF") or tag.startswith("ribbon_") and tag!="ribbon_Bridge"):return
        if q.sub=="stack" and q.f>=452 and tag=="head_sink" and n!="Head_WifiCap":
            return move(0.,0.,24.*q.sink)
        return move()
    if q.sub=="foil" and n in ("PCB_ISP_Core","PCB_ISP_Lands_F","PCB_ISP_Copper_01"):return move()
    if q.sub=="sensor" and board=="Sensor":return move()
    if q.sub=="isp" and board=="ISP":return move()
    if q.sub in ("cpu","bga") and board=="CPU":
        if q.sub=="bga" and (n.startswith("PCB_CPU_U2_") or "_F_U2_CapLand_" in n):
            return move(0.,0.,q.spread*3.01)
        return move()
    return None
