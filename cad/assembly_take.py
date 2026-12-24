from dataclasses import dataclass
from math import pi,tau
import math
import numpy as np
from assembly_spread import ease,turn
from assembly_sources import AS_BUILT,ROOT,get,sha,active
from functools import lru_cache

PANEL=ROOT/"web/assets/models/parts_manifest.json"
SEATS=AS_BUILT/"studio02/catalog.json"
BBOX=AS_BUILT/"studio04/local_bounds.json"
END=(372.,204.,148.,248.,178.)
PORTS=("L_HIP","L_KNEE","GIM","R_KNEE","R_HIP")
UNPLUG=3.55
@dataclass(frozen=True)
class Track:
    name:str
    peg:str
    steps:tuple
    fastener:tuple
    moving:str
    shape:str

def tags(parts,pose,spacing=END):
    span,nose,head,pack,bay=spacing
    book={}
    ids={}
    src=get(BBOX)["bounds"]
    for k,r in parts.items():
        if not active(k,"standard"):continue
        m=r["motion"]
        mod=int(r["top_module"].split("_")[1])
        peg=pose["pegs"][k]
        d=r.get("detail") or {}
        track=[]
        fast=()
        shape=""
        special=""
        def move(a,b,x=0.,y=0.,z=0.):
            if x or y or z:track.append((a,b,x,y,z))
        def screw(a,b,dist,ax=None,center=None,pitch=None,length=None):
            axis=ax or d.get("axis")
            if axis is None:raise ValueError(("axis",k))
            nonlocal fast
            if center is None:center=d["seat"]
            fast=(a,b,dist,tuple(axis),tuple(center),pitch or d["thread_pitch"],length or d["length"])
        def side_action(s):
            move(.403,.648,y=s*127.)
            move(.641,.947,y=s*(span-127.))
        def motor(s):
            move(.674,.801,y=s*57.)
        def tilt():
            move(.458,.695,z=88.)
            move(.717,.939,z=head-88.)
        def carriage():
            move(.553,.693,z=-11.)
            move(.64,.807,x=82.)
        def service():
            move(.272,.398,x=-UNPLUG)
        def pack_seat():
            move(.241,.43,x=-98.)
            move(.489,.803,x=98.-bay)
        def belly():
            move(.499,.648,z=-68.)
            move(.704,.875,z=-19.)
        def board():
            move(.634,.828,x=-72.)
            move(.798,.945,x=-16.)
        def hub_shell(s):
            move(.809,.99,y=s*29.)
        if mod==2:
            move(.066,.214,x=-128.)
            move(.273,.483,x=128.-pack)
            if m.startswith(("tab_","return_")):special=m
        elif mod in (7,8):
            s=1 if mod==7 else -1
            side_action(s)
            if r["variant"]!="common":
                move(.464,.586,y=s*62.)
                if "_Grip_" in k:special="leverA" if "_A_" in k else "leverB"
            if k.startswith(("Thigh_Hip_Cup","Thigh_Hip_Inlay","Thigh_Outer_Shell","Thigh_Hip_Dust_Seal","Thigh_Hip_Shoulder","Thigh_Service_")) and "Insert" not in k:hub_shell(s)
            if k.startswith("Thigh_Service_Screw"):
                lo,hi=map(np.array,src[k])
                screw(.694,.778,25.,[0.,s,0.],.5*(lo+hi),.4,5.)
            if k.startswith("Thigh_Service_Hatch"):move(.77,.89,y=s*13.)
        elif mod==6:
            s=1 if k.endswith("_Left") else -1
            if k.startswith("Knee_Drop_Solder"):side_action(s)
            elif k!="Central_Hip_Motor_Bracket":motor(s)
        elif mod==5:
            tilt()
            if m.startswith("yaw_") or m in ("card_Yaw","card_Encoder"):
                move(.704,.907,z=-69.)
            if m in ("cowl_upper","mic_stack","roof_contact","roof_lead","sd_cap") or m.startswith(("card_Mic","fin_base")):
                move(.83,.999,z=62.)
            if m=="cowl_screw":
                v=np.array(r["explode"],float)
                axis=v/np.linalg.norm(v)
                anchor=np.array([-38.18,math.copysign(31.911,np.mean(np.array(src[k])[:,1])),62.91])+4.762*axis
                screw(.682,.813,23.,axis.tolist(),anchor,.4,7.)
            if m.startswith("fin") and not m.startswith("fin_base"):
                s=1. if m.endswith("L") else -1.
                if m.startswith("fin_screw"):
                    anchor=.5*np.array(src["Head_Fin"+m[-1]+"_Spindle"]).sum(0)
                    screw(.585,.714,29.,[0.,s,0.],anchor,.7,4.29)
                move(.692,.867,y=s*42.)
            if m.startswith("side_lock"):
                s=1. if m.endswith("L") else -1.
                anchor=.5*np.array(src[k]).sum(0)
                screw(.626,.749,27.,[0.,s,0.],anchor,.4,6.)
            if m=="sd_cap":move(.581,.704,x=-27.)
            if m=="sd_card":move(.708,.802,x=-17.)
            if m.startswith(("eye_","card_Eye")):
                move(.739,.904,x=41.)
                if m.startswith(("eye_lid","eye_seal")):move(.603,.726,x=35.)
                if m.startswith("eye_bolt"):
                    anchor=.5*np.array(src[k]).sum(0)
                    screw(.687,.763,18.,[1.,0.,0.],anchor,.35,3.)
            elif m.startswith("prime_") or m=="card_Sensor":
                move(.787,.964,x=24.)
                if m=="prime_window":move(.925,1.,x=24.)
            elif m.startswith("ribbon_"):
                if m in ("ribbon_LightL","ribbon_LightR","ribbon_Image"):shape="front_flex"
                if m.startswith("ribbon_Mic"):shape="roof_flex"
        elif m in ("loom_L_HIP","loom_R_HIP","loom_L_KNEE","loom_R_KNEE","loom_GIM") or m.startswith("tail_") and m[5:] in PORTS:
            port=m[5:]
            if port=="GIM":
                tilt()
                move(.704,.907,z=-69.)
            elif "KNEE" in port:side_action(1 if "_L_" in m else -1)
            elif "HIP" in port:motor(1 if "_L_" in m else -1)
            if m.startswith("tail_"):service()
            else:shape="lead"
        elif m=="bay":pack_seat()
        elif m=="belly":belly()
        elif m=="guard":
            shape="rim_bend"
            move(.404,.614,x=118.)
            move(.523,.658,z=-35.)
            move(.667,.962,x=nose-80.,z=-32.)
        elif m in ("body_upper","flap","edge"):
            move(.578,.693,z=61.)
            move(.633,.799,x=122.)
            move(.76,.936,z=-28.,x=nose-122.)
            if m=="flap":move(.749,.935,z=32.)
            if m=="edge":move(.761,.956,x=-19.)
        elif m in ("senses","eye_Left","eye_Right","tail_Inertial","tail_Vision"):
            carriage()
            if m.startswith("tail_"):shape="flat"
            if m.startswith("eye_"):move(.488,.558,x=23.)
        elif m in ("board","tinned","laminate"):
            board()
        elif m=="dock_screw":
            screw(.177,.273,28.)
            pack_seat()
        elif m=="pan_screw":
            screw(.226,.372,32.)
            belly()
        elif m=="board_screw":
            if "Retainer" in k:move(.565,.63,x=-9.)
            else:screw(.484,.628,22.)
            board()
        elif k.startswith("Fastener_Yaw"):screw(.319,.452,26.)
        elif k.startswith(("Hip_Dust_Cowl","Hip_Bearing_Clamp","Hip_Race_Shim","Hip_Entry_Wiper")):
            move(.557,.828,y=139. if k.endswith("_Left") else -139.)
        elif k.startswith("Fastener_Motor_Deck"):screw(.398,.525,19.)
        name=f"{mod:02d}"
        rule=Track(name,peg,tuple(track),fast,special,shape)
        if rule not in book:book[rule]=[]
        book[rule].append(k)
        ids[k]=rule
    return book,ids

def shift(rule,u):
    x=y=z=0.
    for a,b,dx,dy,dz in rule.steps:
        t=ease(u,a,b)
        x+=t*dx
        y+=t*dy
        z+=t*dz
    return np.array([x,y,z])

def pull(t):
    return 1.72*(ease(t,.004,.062)-ease(t,.145,.189))

def local(rule,u,base):
    frame=np.eye(4)
    shift_mm=base[:3,:3].T@shift(rule,u)
    m=rule.moving
    if m:
        sign=1 if m.endswith("Left") else -1
        if m.startswith("return_"):
            frame[1,1]=1.-pull(u)/7.19
            shift_mm[1]+=sign*(22.96/7.19)*pull(u)
        elif m.startswith("tab_"):
            shift_mm[1]-=sign*pull(u)
        elif m.startswith("lever"):
            stroke=ease(u,.41,.46)-ease(u,.588,.647)
            frame[:3,:3]=turn((0.,1.,0.),stroke*pi/180.*(20.5 if m=="leverA" else -20.5))
    if rule.fastener:
        a,b,length,axis,p,pitch,thread=rule.fastener
        section=a+(b-a)*.58
        stroke=thread*ease(u,a,section)+(length-thread)*ease(u,section,b)
        spin=tau*min(thread,stroke)/pitch
        frame[:3,:3]=turn(axis,spin)
        shift_mm+=np.array(axis)*stroke+np.array(p)-frame[:3,:3]@np.array(p)
    frame[:3,3]=shift_mm
    return frame

def key_time(rule):
    return .48 if rule.shape=="rim_bend" else 1.

def target(rule,t):
    if rule.shape=="rim_bend":return np.array([0.,0.,-1.*(ease(t,.375,.41)-ease(t,.5,.569))])
    if rule.shape=="lead":return np.array([-UNPLUG*ease(t,.272,.398),0.,0.])
    if rule.shape=="flat":return np.array([0.,0.,-4.8*ease(t,.298,.402)])
    if rule.shape=="roof_flex":return np.array([2.8*ease(t,.719,.798),0.,0.])
    if rule.shape=="front_flex":return np.array([0.,0.,-2.1*ease(t,.64,.73)])
    return np.zeros(3)

def weights(rule,v):
    if rule.shape=="lead":
        q=np.clip((-v[:,0]-31.10)/6.68,0.,1.)
    elif rule.shape=="flat":q=np.clip((-v[:,0]-14.)/20.,0.,1.)
    elif rule.shape=="roof_flex":q=np.clip((v[:,2]-88.59)/3.15,0.,1.)
    elif rule.shape=="front_flex":q=np.clip((v[:,0]-22.)/16.,0.,1.)
    else:raise KeyError(rule.shape)
    return q*q*(3.-2.*q)

@lru_cache(1)
def control():
    path=ROOT/"cad/mfg_parts/chest_bend.json"
    if sha(path)!="a72bd8b19e260a31c3f3d0ca460382b35d5b403f4e94222087a0fa08a33e1a5c":raise ValueError("chest path bytes")
    return get(path)

@lru_cache(6)
def shell_offsets(data):
    v=np.frombuffer(data,dtype="<f4").astype("f8").reshape(-1,3)
    def basis(n,u):
        return np.array([math.comb(n,i)*(u**i)*(1.-u)**(n-i) for i in range(n+1)]).T
    x=(v[:,0]-11.5)/62.
    y=v[:,1]/43.1
    z=(v[:,2]+41.73)/54.
    d=control()
    n=d["k"]
    h=np.clip(1.-z,0.,1.)**2
    coeff=(h[:,None,None,None]*basis(n,x)[:,:,None,None]*basis(n,y*y)[:,None,:,None]*basis(n-1,z)[:,None,None,:]).reshape(len(v),-1)
    u=coeff@np.asarray(d["control"]).T
    u[:,1]*=y
    return u

def offset(rule,v,t):
    a=target(rule,t)
    if rule.shape=="rim_bend":return shell_offsets(np.asarray(v,dtype="<f4").tobytes())*(-a[2])
    move=weights(rule,v)[:,None]*a
    if rule.shape=="lead":
        ramp=np.clip((np.abs(v[:,1])-30.27)/(34.913-30.27),0.,1.)
        move[:,1]=.5*np.sign(v[:,1])*a[0]*ramp
    return move
