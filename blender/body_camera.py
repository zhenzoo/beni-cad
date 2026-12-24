import math,sys
from pathlib import Path
from types import SimpleNamespace
from dataclasses import replace
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from pack_profile import LATCH_TRAVEL
from shot_design import View,ease,camera_path,cut
from rig_motion import move,motion_frames,STAND_HIP,STAND_KNEE
from torso_reference import shift
FPS=24
N=360
TEST=[0,26,44,57,66,77,93,107,124,133,153,173,182,208,225,238,250,262,279,293,307,322,334,350]
STILL=[
    View(0.,0.,(68.,0.,-1.),103.,960.,533.,621.),
    View(180.,0.,(-33.9,0.,-1.),85.,960.,535.,543.),
    View(220.,18.,(-9.,0.,2.),159.,960.,540.,77.),
    View(6.,11.,(-33.,0.,3.),61.,960.,499.,84.),
    View(187.,-82.,(3.,0.,-33.),157.,960.,537.,144.),
    View(168.,7.,(-34.,4.,3.),48.,960.,530.,108.),
    View(23.,4.,(66.,26.,-16.),33.,960.,540.,108.)]
K=[
    (0,View(37.,12.,(5.,0.,-1.),142.,1200.,530.,63.)),
    (26,View(20.,8.,(28.,0.,-3.),120.,1230.,523.,69.)),
    (42,View(5.,3.,(62.,0.,-9.),79.,1220.,515.,75.)),
    (50,View(5.,3.,(62.,0.,-9.),79.,1220.,515.,75.)),
    (51,View(226.,14.,(-29.,0.,0.),142.,1156.,512.,72.)),
    (58,View(226.,14.,(-29.,0.,0.),142.,1156.,512.,72.)),
    (83,View(233.,20.,(-56.,0.,-7.),171.,1087.,496.,79.)),
    (99,View(217.,9.,(-47.,0.,-3.),168.,1079.,457.,79.)),
    (112,View(206.,1.,(-40.,0.,-1.),152.,1053.,470.,82.)),
    (128,View(188.,3.,(-36.,0.,0.),94.,1177.,528.,90.)),
    (135,View(188.,3.,(-36.,0.,0.),94.,1177.,528.,90.)),
    (152,View(174.,4.,(-34.,8.,2.),50.,1164.,508.,99.)),
    (174,View(174.,4.,(-34.,8.,2.),50.,1164.,508.,99.)),
    (191,View(174.,4.,(-34.,8.,2.),50.,1164.,508.,99.)),
    (205,View(168.,7.,(-34.,6.,2.),56.,1142.,511.,94.)),
    (206,View(13.,11.,(-32.,0.,5.),39.,1174.,480.,108.)),
    (233,View(-8.,3.,(-32.,0.,4.),38.,1174.,493.,104.)),
    (240,View(-8.,3.,(-32.,0.,4.),38.,1174.,493.,104.)),
    (241,View(171.,-44.,(-19.,0.,-22.),92.,1118.,540.,88.)),
    (265,View(182.,-76.,(13.,0.,-30.),112.,1162.,511.,104.)),
    (280,View(184.,-76.,(28.,0.,-25.),108.,1176.,524.,91.)),
    (287,View(184.,-76.,(28.,0.,-25.),108.,1176.,524.,91.)),
    (288,View(208.,-6.,(-32.,0.,-9.),153.,1133.,524.,78.)),
    (314,View(224.,12.,(-46.,0.,-9.),151.,1108.,525.,77.)),
    (342,View(218.,17.,(-20.,0.,1.),143.,1142.,535.,72.)),
    (359,View(218.,17.,(-20.,0.,1.),143.,1142.,535.,72.))]


def at(i):
    f=i if i<1000 else [0,130,359,220,265,152,45][i-1000]
    v=camera_path(f,K) if i<1000 else STILL[i-1000]
    p=f if f<288 else 128.-(f-288)*1.086
    stroke=LATCH_TRAVEL*(ease(p,55.,64.)-ease(p,74.,81.))
    out=cut(p,[(0,0.),(62,0.),(83,72.),(96,187.),(104,292.)])[0]
    dock=ease(p,89.,103.)
    tray=ease(p,91.,118.)
    bay=ease(p,103.,128.)
    screw=ease(p,81.,98.)
    xray=ease(f,173.,191.)
    sub=("board" if 206<=f<=240 else "base")
    return SimpleNamespace(view=v,i=i,f=f,t=i/FPS,stroke=stroke,out=out,dock=dock,tray=tray,bay=bay,
        screw=screw,copper=173<f<206,open=xray,sub=sub,underside=241<=f<288)


def fixture(row,q):
    p=row["id"]
    k=row.get("motion","base")
    if row.get("optional"):return False
    if q.sub=="board":
        return k=="board"
    if q.copper and q.open>.05 and k in ("tail_L_HIP","tail_L_KNEE","tail_R_HIP","tail_R_KNEE","tail_GIM","tinned","laminate"):return False
    if q.copper and q.open>.63:
        if k=="board" and p not in ("PDB_L1","PDB_Joints","PDB_External_Pads","PDB_Leads","PDB_Attachment","PDB_Carrier_Board","PDB_Blind_Vias"):return False
        if k.startswith("loom") or k.startswith("tail_") or k=="board_screw":return False
    if k in ("pack","button") or k.startswith(("return_","tab_")):return q.out<195.
    if k=="dock_screw":return q.dock<.99
    if k=="pan_screw":return q.screw<.99
    if k=="bay":return q.bay<.987
    if k=="belly":return q.tray<.975
    return True


def placement(row,q):
    name=row["id"]
    tag=row.get("motion","base")
    if tag in ("pack","button") or tag.startswith(("return_","tab_")):
        m=move(-q.out,0.,0.)
        side=1. if name.endswith("Left") or "_Left_" in name else -1.
        if tag.startswith("tab_"):m[1,3]=-side*q.stroke
        if tag.startswith("return_"):
            m[1,1]=1.-q.stroke/7.19
            m[1,3]=side*22.96*q.stroke/7.19
        return m
    if tag in ("pan_screw","dock_screw"):
        v=q.dock if tag=="dock_screw" else q.screw
        seat=np.asarray(row["detail"]["seat"])
        axis=np.asarray(row["detail"]["axis"])
        d=row["detail"]["length"]
        lift=min(1.,v*2.31)*d+v*v*(154. if tag=="dock_screw" else 86.)
        a=math.tau*min(d,lift)/row["detail"]["thread_pitch"]
        x,y,z=axis
        s=np.array([[0.,-z,y],[z,0.,-x],[-y,x,0.]])
        m=move()
        m[:3,:3]+=math.sin(a)*s+(1.-math.cos(a))*(s@s)
        return move(*(seat+axis*lift))@m@move(*(-seat))
    if tag=="belly":return move(0.,0.,-138.*q.tray)
    if tag=="bay":return move(-161.*q.bay,-123.*ease(q.bay,.32,1.),-39.*q.bay)
    if tag.startswith("tail_") and tag not in ("tail_Vision","tail_Inertial"):return move(-14.*q.open if q.copper else 0.,0.,0.)
    return move()
