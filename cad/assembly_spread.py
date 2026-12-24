from math import pi,cos,sin,tau
import numpy as np

def ease(t,a,b):
    w=min(1.,max(0.,(t-a)/(b-a)))
    return w*w*w*(10.+w*(6.*w-15.))

def split_motion(r):
    k=r["id"]
    g=r["motion"]
    mod=int(r["top_module"].split("_")[1])
    hand=-1 if k.endswith("_Right") else 1
    shift=[]
    def add(a,b,x=0.,y=0.,z=0.):shift.append([a,b,x,y,z])
    det=r.get("detail") or {}
    attrs={}
    if mod==2:
        add(.065,.41,x=-129.)
        add(.41,.69,x=-77.)
        if g.startswith(("tab_","return_")):attrs["latch"]=dict(sign=1 if g.endswith("Left") else -1,spring=g.startswith("return_"))
    elif mod in (7,8):
        s=1 if mod==7 else -1
        add(.22,.59,y=s*117.)
        add(.42,.851,y=s*137.)
        if r["variant"]!="common":
            add(.08,.28,y=s*62.)
            attrs["release"]=(20.5 if "Grip_A" in k else -20.5 if "Grip_B" in k else 0.)
        if k.startswith(("Thigh_Service_Screw","Thigh_Service_Hatch")):
            add(.65,.83,y=s*(36. if "Screw" in k else 19.))
        if k.startswith(("Thigh_Hip_Cup","Thigh_Hip_Inlay","Thigh_Outer_Shell","Thigh_Hip_Dust_Seal","Thigh_Hip_Shoulder","Thigh_Service_")):
            add(.72,.995,y=s*28.)
    elif mod==6:
        if k.startswith("Knee_Drop_Solder"):
            add(.22,.59,y=hand*117.)
            add(.42,.851,y=hand*137.)
        elif k!="Central_Hip_Motor_Bracket":add(.56,.8,y=hand*59.)
    elif mod==5:
        add(.435,.746,z=92.)
        if g.startswith("yaw_") or g in ("card_Yaw","card_Encoder"):
            add(.68,.975,z=-48.)
        elif g in ("cowl_upper","sd_cap","roof_contact","roof_lead","mic_stack"):
            add(.705,.936,z=57.)
        elif g in ("head_sink","head_blower","head_rotor","card_CPU","card_UWB","head_radio"):
            add(.795,1.,z=22.)
        elif g.startswith(("fin","side_")):
            add(.637,.925,y=(1. if g.endswith("L") else -1.)*(59. if g.startswith("fin_screw") else 36.))
        elif g.startswith(("eye_","card_Eye")):
            add(.664,.872,x=44.)
            if g.startswith(("eye_lid","eye_seal")):add(.791,1.,x=32.)
        elif g.startswith("prime_") or g=="card_Sensor":
            add(.682,.935,x=24.)
        elif g=="cowl_screw":
            add(.596,.719,*r["explode"])
        if g=="sd_cap":add(.567,.72,x=-13.)
    elif g=="bay":
        add(.395,.733,x=-126.)
    elif g=="belly":
        add(.553,.816,z=-77.)
    elif g=="guard":
        add(.618,.871,x=189.,z=-39.)
    elif g in ("body_upper","flap","edge"):
        add(.542,.782,x=161.,z=26.)
        if g=="flap":add(.725,.938,z=32.)
        if g=="edge":add(.759,.971,x=-23.)
    elif g in ("senses","tail_Vision","tail_Inertial","eye_Left","eye_Right"):
        add(.636,.881,x=81.,z=-18.)
        if g.startswith("eye_"):add(.79,.997,x=17.)
    elif g=="board" or g in ("laminate","tinned") or g.startswith(("tail_","loom_")):
        add(.672,.863,x=-64.)
        if g.startswith("tail_"):add(.603,.69,x=-9.)
        if g.startswith("loom_"):add(.603,.69,x=-9.)
    elif k.startswith(("Hip_Dust_Cowl","Hip_Bearing_Clamp","Hip_Race_Shim","Hip_Entry_Wiper")):
        add(.5,.761,y=hand*123.)
    elif g in ("pan_screw","dock_screw","board_screw") or k.startswith("Fastener_Yaw"):
        a,b,dist=(.09,.445,142.) if g=="dock_screw" else (.415,.661,88.) if g=="board_screw" else (.301,.503,101.) if g=="pan_screw" else (.297,.43,46.)
        axis=det.get("axis",[-1.,0.,0.])
        add(a,b,*[v*dist for v in axis])
        if "thread_pitch" in det:
            attrs["thread"]=dict(axis=axis,seat=det["seat"],a=a,b=b,d=dist,pitch=det["thread_pitch"],depth=det["length"])
    return dict(offset=shift,**attrs)

def turn(axis,theta):
    x,y,z=axis
    m=np.array([[0.,-z,y],[z,0.,-x],[-y,x,0.]])
    return np.eye(3)+sin(theta)*m+(1.-cos(theta))*(m@m)

def sample(track,t):
    out=np.eye(4)
    for a,b,x,y,z in track["offset"]:out[:3,3]+=np.asarray([x,y,z])*ease(t,a,b)
    if "latch" in track:
        l=track["latch"]
        stroke=1.72*(ease(t,.002,.069)-ease(t,.194,.249))
        if l["spring"]:
            out[1,1]=1.-stroke/7.19
            out[1,3]=l["sign"]*22.96*stroke/7.19
        else:out[1,3]=-l["sign"]*stroke
    elif "release" in track:
        pinch=ease(t,.014,.077)-ease(t,.223,.296)
        out[:3,:3]=turn((0.,1.,0.),track["release"]*pinch*pi/180.)
    elif "thread" in track:
        q=track["thread"]
        advance=q["d"]*ease(t,q["a"],q["b"])
        rotation=turn(q["axis"],tau*min(q["depth"],advance)/q["pitch"])
        out[:3,:3]=rotation
        anchor=np.asarray(q["seat"],float)
        out[:3,3]+=anchor-rotation@anchor
    return out

def paths(parts,pose):
    names={}
    tags={}
    values={}
    for k,r in parts.items():
        g=pose["pegs"][k]
        action=split_motion(r)
        token=str((g,action))
        if not action["offset"]:continue
        if token not in names:
            label="E"+str(len(names)+1).zfill(3)
            names[token]=label
            values[label]=dict(group=g,**action)
        tags[k]=names[token]
    return dict(objects=tags,paths=values)

def local_move(pose,action,t):
    frame=np.array(pose["global_mm"][action["group"]])
    frame[:3,3]=0.
    return np.linalg.inv(frame)@sample(action,t)@frame
