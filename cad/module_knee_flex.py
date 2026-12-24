from dataclasses import replace
from functools import lru_cache
import math,numpy as np
from rig_motion import move,xyz
from module_wheel_leg import vertices
import module_transmission as m
from opening_balance import adjust
from roll_motion import Ribbon
from roll_path import section_at,BASE,RI,RO,LOW,HIGH,CENTERS,TRACKS,LENGTH,THICKNESS,solve
from kinematics import L1
from shot_design import ease,ramp

MARK=(394,782.07592328,9,42)
SAMPLES=343
NAMES=("Inner","Outer",*(p[0] for p in TRACKS))
STRIPS=["Knee_Spool_"+name+"_Right" for name in NAMES]
KEYS=[
 (0,-63.,11.,-3.,0.,114.,269.,65.,1214.,489.),
 (17,-65.,11.,-3.,0.,114.,264.,68.,1214.,489.),
 (44,-79.,11.,-21.,-63.,101.,150.,85.,1188.,522.),
 (62,-82.,9.,-26.,-66.,95.,108.,96.,1190.,537.),
 (98,-107.,11.,-22.,-70.,101.,86.,98.,1201.,532.),
 (122,-155.,27.,-44.,-70.,93.,86.,99.,1198.,536.),
 (165,-233.,19.,-52.,-58.,91.,55.,93.,1203.,531.),
 (189,-251.,18.,-54.,-57.,91.,44.,98.,1209.,530.),
 (207,-254.,17.,-54.,-57.,91.,41.,102.,1209.,530.),
 (236,-252.,17.,-54.,-57.,91.,41.,112.,1218.,534.),
 (259,-244.,20.,-54.,-57.,91.,41.,112.,1218.,534.),
 (287,-295.,25.,-54.,-57.,89.,40.,104.,1198.,537.),
 (301,-298.,26.,-54.,-57.,89.,40.,104.,1198.,537.),
 (332,-258.,22.,-54.,-57.,91.,45.,96.,1210.,531.),
 (342,-254.,19.,-54.,-57.,91.,45.,96.,1210.,531.)]

@lru_cache(None)
def ribbons():
    strips={}
    q=m.rack()[4][4]
    for key in STRIPS:
        p=m.rack()[0][key]
        d=p["detail"]
        if p["document"]!="fixture03" or abs(d["knee_rad"]-q)>1.e-7:raise ValueError("initial pose")
        if d["neutral_length_mm"]!=LENGTH or d["r_inner_mm"]!=RI or d["r_outer_mm"]!=RO:raise ValueError("coil geometry")
        material=Ribbon(vertices(key),q)
        if abs(material.normal).max()>THICKNESS*.5+.0001:raise ValueError("stack")
        strips[key]=material
    return strips

def profile(i):
    if not 0<=i<SAMPLES:raise IndexError(i)
    home=np.asarray(m.rack()[4],float)
    q=home.copy()
    q[4]=m.monotone(i,[(0,home[4]),(71,home[4]),(89,-.419),(108,home[4]),(195,home[4]),
        (221,-math.pi/4),(239,-math.pi/4),(267,math.radians(65.)),(305,math.radians(65.)),(331,home[4])])[0]
    v=adjust(m.glide(i,KEYS),i,MARK)
    first,second,alpha=m.layer(i,[(42,61,"cutaway"),(61,76,"spring"),(97,121,"bare"),(141,175,"inner")],"shell")
    if i<=41:first,second,alpha="shell","wide",.40*(1.-ease(i,12.,41.))
    if alpha<.00001:second=None;alpha=0.
    if alpha>.99999:first,second,alpha=second,None,0.
    return dict(camera=v,primary=first,overlay=second,alpha=alpha,q=q,release=(0.,0.,0.),lock=0.,clock=i/24.,trace="winding",
                light=ease(i,35.,83.),floor=1.-ease(i,18.,38.))

def mating(k,world):
    tr=np.linalg.inv(world["thigh"])@world["shin"]
    coil=section_at(np.array([0.,1.]),k)[0]
    errors=[]
    for y in [LOW,HIGH,*CENTERS.values()]:
        start=np.array([RO-L1,-y,0.])
        finish=xyz(tr,(RI*math.cos(BASE),24.-y,RI*math.sin(BASE)))
        for point,p in zip(coil,[start,finish]):
            errors.append(np.linalg.norm(p-[point[0]-L1,-y,point[1]]))
    return float(max(errors))

def sight(row,sol):
    events=m.sightline(row,sol)
    view=row["camera"]
    k=row["q"][4]
    world=sol[0]
    def plate(phi,y):
        x,z=section_at(np.array([phi/(BASE+k)]),k)[0][0]
        return view.project(xyz(world["thigh"],(x-L1,-y,z)))
    events["pixels"]["fold"]=plate(3.78,CENTERS["GND"])
    events["pixels"]["rail"]=plate(1.98,CENTERS["VM"])
    for p in ("Knee_Terminal_A_Pad_Right","Knee_Terminal_B_Pad_Right","Shin_Harness_Clamp_Right"):
        events["pixels"][p]=view.project(xyz(world[m.rack()[0][p]["motion"]],m.rack()[2][p]))
    events["terminals_mm"]=mating(k,world)
    return events

def clock(i):
    row=profile(i)
    return sight(row,m.solution(row))

@lru_cache(None)
def measure(k):
    winding=solve(k,1701)
    if not abs(winding["length"]-LENGTH)<.0001 or winding["self_gap_lower_bound"]<=0.:raise ValueError("coil clearance or length")
    return dict(length=winding["length"],radius=winding["radius"]-THICKNESS*.5,gap=winding["self_gap_lower_bound"])

def check():
    rows=[clock(i) for i in range(SAMPLES)]
    view=[profile(i)["camera"] for i in range(SAMPLES)]
    states=np.array([s["q"] for s in rows])
    for a,b in zip(rows,rows[1:]):
        if a["solid"]!=b["solid"] and (a["second"]!=b["solid"] or a["mix"]<.947):raise ValueError("layer mismatch")
    if np.abs(states[[0,-1],:]-m.rack()[4]).max()>1.e-7:raise ValueError("home failed")
    sweep=sorted(set(states[:,4])|set(np.deg2rad(np.arange(-45,66))))
    reports=[measure(k) for k in sweep]
    pin=np.max([q["terminals_mm"] for q in rows])
    if pin>1.e-6:raise ValueError("cable end")
    base=profile(220)
    world=m.solution(base)[0].copy()
    world["shin"]=move(x=.5)@world["shin"]
    misfit=mating(base["q"][4],world)
    if abs(misfit-.5)>1.e-6:raise ValueError("cable fault injection")
    results=dict(frames=len(rows),second=sum(bool(q["second"]) for q in rows),samples=len(sweep),angle_deg=np.rad2deg([min(sweep),max(sweep)]),
        closure=pin,negative=misfit,rotation_step=float(abs(np.diff([v.az for v in view])).max()),
        height_step=float(abs(np.diff(np.log([v.height_mm for v in view]))).max()),
        stroke_mm=[float(fn(q["stroke_mm"] for q in rows)) for fn in (min,max)],
        clearance=min(r["gap"] for r in reports),radius=min(r["radius"] for r in reports),
        length_error=max(abs(r["length"]-LENGTH) for r in reports))
    return rows,results

if __name__=="__main__":
    _,assessment=check()
    print(assessment)
    for key,track in ribbons().items():print(key,len(track.s),track.s.min(),track.s.max())
