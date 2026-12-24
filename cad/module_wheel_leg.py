from pathlib import Path
from functools import lru_cache
from dataclasses import replace
import math
import numpy as np
import module_transmission as m
from assembly_sources import AS_BUILT,WORK,ROOT,get,sha
from wheel_motion import TIRES,seam,SWING
from rig_motion import move,xyz,cast
from shot_design import ease,ramp
from opening_balance import adjust,LEG

SAMPLES=812
LID="Shin_Wire_Lid_Right"
CAP="Wheel_Hub_Back_Cap_Right"
WIRE="Shin_Harness_VM_Cover_Right"
PIN="Knee_Terminal_B_Right"
PAD="Wheel_ESC_Substrate_Right"
SWITCH="Wheel_ESC_Q3_Right"
CROWN="Thigh_Hip_Cup_Right"
CLAMP="Wheel_Quick_Plate_Right"
SEAT="Wheel_Hub_Rear_Outer_Race_Right"
TABS=[TIRES[0]+"Grip_"+s+"_Right" for s in "AB"]
LEGS=[TIRES[j]+"Tread_Right" for j in range(2)]
EXTENT=104.
STAGING=254.
SHIFT=78.
INPUTS=[AS_BUILT/(k+".json") for k in ("release_Left","release_Right","interfaces","board_register","hub_contacts","copper_audit")]
KEYS=[
 (0,-49.,15.,0.,0.,116.,265.,73.,1213.,499.),
 (19,-42.,13.,0.,0.,114.,262.,70.,1213.,497.),
 (40,-28.,12.,-1.,-17.,98.,231.,75.,1203.,503.),
 (58,-46.,9.,-3.,-61.,89.,168.,83.,1190.,522.),
 (78,-63.,12.,12.,-78.,119.,79.,99.,1197.,549.),
 (98,-57.,14.,13.,-82.,122.,70.,104.,1203.,532.),
 (117,-46.,13.,8.,-55.,111.,128.,93.,1184.,533.),
 (144,-74.,7.,28.,-27.,111.,89.,102.,1190.,534.),
 (162,-88.,3.,29.,-27.,110.,78.,108.,1188.,526.),
 (180,-71.,8.,13.,-53.,108.,100.,96.,1194.,534.),
 (203,-56.,9.,-2.,-70.,111.,122.,97.,1195.,517.),
 (224,-63.,10.,-17.,-72.,106.,125.,97.,1190.,530.),
 (247,-90.,6.,-46.,-71.,96.,69.,109.,1191.,525.),
 (265,-102.,6.,-38.,-65.,96.,82.,108.,1189.,538.),
 (288,-92.,3.,-30.,-66.,96.,79.,108.,1194.,534.),
 (310,-98.,6.,-35.,-70.,94.,84.,106.,1197.,521.),
 (332,-130.,8.,-39.,-73.,81.,110.,98.,1202.,508.),
 (348,-178.,10.,-29.,-75.,66.,127.,93.,1190.,525.),
 (365,-231.,12.,-18.,-72.,58.,103.,91.,1188.,532.),
 (388,-252.,9.,-4.,-65.,46.,71.,98.,1190.,522.),
 (411,-270.,3.,0.,-63.,40.,40.,106.,1197.,530.),
 (428,-278.,5.,2.1,-62.,37.,23.,117.,1188.,523.),
 (453,-263.,11.,-3.,-63.,45.,24.,110.,1190.,525.),
 (467,-253.,10.,-2.,-63.,42.,49.,101.,1193.,537.),
 (484,-271.,8.,-3.,-66.,43.,85.,93.,1194.,540.),
 (507,-328.,14.,-1.,-74.,42.,93.,97.,1192.,539.),
 (530,-391.,10.,0.,-76.,40.,78.,109.,1195.,538.),
 (551,-429.,3.,0.,-76.,40.,56.,113.,1190.,537.),
 (574,-457.,4.,0.,-76.,40.,58.,109.,1190.,528.),
 (599,-467.,9.,0.,-87.,40.,117.,97.,1196.,528.),
 (621,-451.,3.,0.,-97.,40.,91.,111.,1197.,528.),
 (641,-447.,3.,0.,-98.,40.,89.,112.,1196.,526.),
 (663,-408.,11.,0.,-129.,42.,139.,100.,1197.,531.),
 (684,-425.,13.,0.,-143.,44.,182.,98.,1190.,525.),
 (704,-484.,9.,0.,-142.,43.,159.,108.,1196.,531.),
 (727,-457.,5.,0.,-104.,41.,129.,116.,1188.,526.),
 (743,-446.,4.,0.,-99.,41.,120.,115.,1192.,524.),
 (759,-412.,10.,-11.,-77.,67.,174.,93.,1199.,519.),
 (780,-391.,12.,-4.,-39.,99.,234.,76.,1214.,502.),
 (798,-404.,11.,-1.,0.,115.,268.,70.,1211.,492.),
 (811,-408.,10.,-1.,0.,115.,269.,70.,1211.,492.)]
LAYERS=[(100,117,"opened"),(120,140,"drive"),(161,180,"opened"),(181,201,"shell"),
        (240,260,"knee"),(264,279,"coil"),(309,326,"knee"),(327,342,"shell"),
        (354,373,"loom"),(384,404,"board"),(463,479,"loom"),(482,500,"shell"),
        (500,518,"hub"),(518,536,"rotor"),(572,584,"hub"),(584,604,"shell")]

@lru_cache(None)
def vertices(key):
    rec=m.rack()[0][key]
    with np.load(WORK/rec["document"]/"assembly.npz") as data:return data[rec["prefix"]+"v"].astype(float)

@lru_cache(None)
def landmarks():
    refs=m.rack()[1]
    low=[]
    tips={}
    for tag in TIRES:
        base=tag+"Tread_"
        a=[float(cast(refs[base+s],vertices(base+s))[:,2].min()) for s in ("Left","Right")]
        if abs(a[0]-a[1])>.05:raise ValueError((tag,a))
        low.append(-min(a))
    for j,key in enumerate(TABS):
        v=vertices(key)
        dst=np.array([4.6*(-1)**j,-26.9,20.3])
        spot=v[np.argmin(np.linalg.norm(v-dst,axis=1))]
        if np.linalg.norm(spot-dst)>3.6:raise ValueError(("handle",spot))
        tips[key]=spot
    return low[1],tips

def tyre(i):
    u=ease(i,665.,704.)
    road=ramp(i,680.,704.)-ramp(i,729.,745.)
    old=ramp(i,616.,639.)-ramp(i,665.,685.)
    left=(old,SHIFT*ease(i,640.,664.),-STAGING*u)
    right=(road,SHIFT*(1.-ease(i,705.,728.)),STAGING*(1.-u))
    seating(left,right)
    return left,right,u

def seating(*states):
    for pinch,pull,lateral in states:
        if not 0.<=pinch<=1. or pull<-.00001 or pull>SHIFT+.00001:raise ValueError("limits")
        if .00001<pull<6. and pinch<.99999:raise ValueError("locked")
        if abs(lateral)>.00001 and pull<SHIFT-.00001:raise ValueError("axial")
    if abs(states[1][2]-states[0][2])<110.:raise ValueError("staging")

def profile(i):
    if not 0<=i<SAMPLES:raise IndexError(i)
    home=np.asarray(m.rack()[4])
    zoom=adjust(m.glide(i,KEYS),i,LEG)
    shift=EXTENT*m.gate(i,(21.,58.),(756.,795.))
    standard,trail,u=tyre(i)
    lift=landmarks()[0]*u
    goal=np.array(zoom.target)+[0.,-shift,lift]
    camera=replace(zoom,target=tuple(goal))
    trace="launch14" if i<239 else "take20_trace"
    if trace=="launch14":
        t=float(m.monotone(i,[(0,0.),(108,0.),(142,.23),(158,.43),(185,.741),(211,1.05)])[0])
        blend=1.-ease(i,187.,221.)
    else:
        t=float(m.monotone(i,[(239,.0),(259,.202),(275,.331),(291,.392),(304,.426),(320,.471),(340,.508)])[0])
        blend=m.gate(i,(240.,267.),(306.,337.))
    q=(1.-blend)*home+blend*m.sample(trace,t)
    rotor=-math.tau*ease(i,519.,576.)
    q[5]=q[2]+rotor
    screw=ramp(i,61.,94.)-ramp(i,195.,225.)
    cover=m.gate(i,(83.,107.),(181.,203.))
    shell=m.gate(i,(103.,133.),(162.,189.))
    a,b,alpha=m.layer(i,LAYERS,"shell")
    if i<55:a,b,alpha="shell","wide",.40*(1.-ease(i,22.,55.))
    if i>=754:a,b,alpha="shell","wide",ease(i,754.,797.)
    if alpha<.00001:b=None;alpha=0.
    if alpha>.99999:a,b,alpha=b,None,0.
    return dict(camera=camera,primary=a,overlay=b,alpha=alpha,q=q,release=(screw,cover,shell),
        clock=t,trace=trace,lock=m.gate(i,(218.,240.),(339.,359.)),shift=shift,lift=lift,
        light=m.gate(i,(29.,90.),(741.,795.)),floor=1.-m.gate(i,(11.,36.),(779.,799.)),
        lid=m.gate(i,(345.,373.),(479.,500.)),cap=m.gate(i,(372.,407.),(460.,485.)),
        old=standard,new=trail,rotor=rotor)

def solution(row):
    frames,tr,run,rev,err=m.solution(row)
    xyz0=move(y=-row["shift"],z=row["lift"])
    world={code:xyz0@mat for code,mat in frames.items()}
    return world,tr,run,rev,m.errors(row["q"],world)

def mounted(k,row,pose):
    mat=m.mounted(k,row,pose)
    for tag,r in zip(TIRES,("old","new")):
        if k.startswith(tag):
            pinch,dist,dx=row[r]
            return move(x=dx)@mat@seam(tag,k,pinch,dist,side=-1)
    if k==LID:
        u=row["lid"]
        return move(x=-17.*ease(u,.4,1.),y=24.*u,z=6.*u)@mat
    if k==CAP:
        u=row["cap"]
        return move(x=46.*ease(u,.38,1.),y=26.*u,z=-7.*u)@mat
    return mat

def sightline(row,pose):
    data=m.sightline(row,pose)
    v=row["camera"]
    center=m.rack()[2]
    def locate(k,local=None):
        pos=xyz(mounted(k,row,pose),center[k] if local is None else local)
        data["pixels"][k]=v.project(pos)
    for k in (LID,CAP,WIRE,PIN,PAD,SWITCH,CROWN,CLAMP,SEAT,m.WHEEL,*LEGS):locate(k)
    for k,pt in landmarks()[1].items():locate(k,pt)
    data["pixels"]["poles"]=v.project(xyz(pose[0]["shin"],(13.,-.85,-90.9)))
    for key in ("old","new","lift","cap","lid","shift","rotor"):data[key]=row[key]
    return data

def layer_clock(i):
    row=profile(i)
    return sightline(row,solution(row))

def inspect():
    entries=[layer_clock(i) for i in range(SAMPLES)]
    poses=[profile(i) for i in range(SAMPLES)]
    motion=np.array([v["q"] for v in poses])
    if not np.allclose(motion[[0,-1],3:5],m.rack()[4][3:5],atol=1.e-6):raise ValueError("home")
    if max(max(v["err"]) for v in entries)>1.e-6:raise ValueError("phase")
    for v,w in zip(entries,entries[1:]):
        if v["solid"]!=w["solid"] and (v["second"]!=w["solid"] or v["mix"]<.94):raise ValueError(("transition",v["solid"],w["solid"]))
        if v["trace"]==w["trace"] and v["clock"]>w["clock"]:raise ValueError("trace time")
    for code,bad in (("locked",(.2,1.,0.)),("axial",(1.,6.,3.)),("limits",(1.,-2.,0.)),("staging",(1.,SHIFT,STAGING-32.))):
        try:seating(bad,(1.,SHIFT,STAGING))
        except ValueError as e:
            if str(e)!=code:raise
        else:raise AssertionError(code)
    print("frames",SAMPLES,"pairs",sum(bool(z["second"]) for z in entries),"home",landmarks(),"increments",np.abs(np.diff(motion[:,3:5],axis=0)).max(0))
    for name,start,end in [(CROWN,24,48),(m.FAST,66,91),(m.PANEL,93,112),("belt",126,167),(m.HINGE,226,271),(m.ELASTIC,270,308),(WIRE,361,392),(m.VIEWER,404,434),(SWITCH,438,459),("poles",532,574),*[(k,613,641) for k in TABS],(CLAMP,664,708)]:
        pts=np.array([d["pixels"][name] for d in entries[start:end]])
        print(name,np.rint(np.r_[pts.min(0),pts.max(0)]).astype(int))
    return entries

if __name__=="__main__":inspect()
