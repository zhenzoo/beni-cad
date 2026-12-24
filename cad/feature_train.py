import math
import numpy as np
from functools import lru_cache
from dataclasses import replace
import module_transmission as m
import module_wheel_leg as w
import assembly_service as service
from feature_direction import ANCHORS,SHOTS
from rig_motion import move,rotate
from shot_design import ease
from assembly_sources import AS_BUILT,get,sha

FIRST=SHOTS["switch"].start
COUNT=SHOTS["attach"].end-FIRST
LAYERS=[(8,21,"motor"),(40,61,"drive"),(98,114,"covered"),(115,126,"gears"),
        (144,166,"crank"),(171,182,"coil"),(199,219,"loom"),(219,229,"board"),
        (247,261,"rotor"),(265,275,"shell"),(276,290,"machine")]
KEYS=[
(0,-27.,18.,17.,-49.,105.,129.,94.,1198.,543.),
(8,-8.,13.,14.,-67.,106.,119.,99.,1209.,542.),
(15,23.,12.,26.,-37.,106.,100.,102.,1211.,541.),
(25,96.,10.,36.,-3.,104.,51.,109.,1210.,543.),
(32,108.,6.,33.,-2.,102.,38.,107.,1205.,542.),
(38,97.,8.,36.,-5.,102.,43.,103.,1190.,533.),
(49,35.,15.,43.,-18.,108.,80.,98.,1190.,530.),
(60,-39.,14.,41.,-22.,111.,89.,100.,1193.,538.),
(72,-79.,4.,31.,-24.,110.,83.,116.,1193.,532.),
(80,-87.,3.,30.,-24.,110.,81.,119.,1194.,533.),
(91,-96.,6.,44.,-28.,118.,55.,117.,1194.,531.),
(98,-97.,4.,43.,-28.,117.,53.,111.,1194.,531.),
(113,-93.,4.,13.66,-32.,108.,64.,115.,1194.,531.),
(127,-97.,9.,13.66,-38.,107.9,43.,111.,1196.,541.),
(142,-87.,4.,13.66,-38.,107.9,36.,130.,1196.,541.),
(152,-82.,7.,12.,-40.,105.,46.,127.,1196.,541.),
(166,-87.,5.,-12.,-65.,103.,94.,122.,1188.,519.),
(182,-90.,1.,-15.,-65.,99.,87.,121.,1194.,511.),
(193,-93.,1.,-19.,-65.,96.,79.,120.,1185.,531.),
(201,-114.,8.,-34.,-68.,85.,103.,108.,1193.,524.),
(212,-179.,10.,-32.,-71.,65.,112.,100.,1196.,534.),
(224,-248.,11.,-4.,-65.,47.,74.,103.,1186.,540.),
(233,-268.,5.,0.,-64.,40.,53.,108.,1191.,539.),
(240,-272.,4.,.5,-64.,40.,49.,114.,1191.,539.),
(251,-344.,14.,0.,-71.,42.,94.,101.,1188.,537.),
(262,-428.,5.,0.,-76.,40.,65.,107.,1195.,537.),
(266,-440.,3.,0.,-76.,40.,59.,108.,1195.,539.),
(274,-419.,8.,-1.,-72.,51.,100.,103.,1190.,524.),
(281,-388.,12.,9.,-45.,77.,124.,106.,1188.,517.),
(293,-395.,15.,16.,-55.,95.,127.,103.,1167.,517.),
(309,-412.,9.,13.,-54.,89.,131.,103.,1191.,532.),
(318,-420.,6.,9.,-29.,67.,148.,95.,1190.,534.),
(332,-434.,6.,7.,0.,56.,173.46320193706129,76.,1188.,534.)]

@lru_cache(1)
def book():
    d=get(m.LAB/"drive.json")
    if any(sha(m.ROOT/p)!=h for p,h in d["sources"].items()):raise ValueError("dynamics changed")
    rows=[r for key in ("switch","belt","gear","spring","hub") for r in d["sequence"][key]]
    if len(rows)!=SHOTS["attach"].start-FIRST:raise ValueError("length")
    reg=get(AS_BUILT/"assembly_film/layout.json")
    parts,pose=m.rack()[0],get(m.release.SEATS)["pose"]
    tracks=m.release.tags(parts,pose,tuple(reg["spacing"]))[1]
    return rows,tracks

def phase(i):
    if i<=14:return .392+.174*i/14.
    if i<281:return .566+.005*ease(i,15.,280.)
    f=i-281
    return .571-.176*min(f/30.,1.)-.395*max((f-30.)/21.,0.)

def profile(i):
    if not 0<=i<COUNT:raise IndexError(i)
    rows,tracks=book()
    name=next(k for k,v in SHOTS.items() if v.start<=FIRST+i<v.end)
    local=FIRST+i-SHOTS[name].start
    raw=rows[min(i,len(rows)-1)]
    if i<len(rows) and (raw["group"],raw["local"])!=(name,local):raise ValueError("timing")
    q=np.array(raw["q"])
    home=np.array(m.rack()[4])
    start=ease(i,17.,37.)
    stop=ease(i,256.,272.)
    relative=q[5]-q[2]
    q=home+(q-home)*start
    q[5]=q[2]+relative
    target=home.copy()
    target[5]=round((rows[-1]["q"][5]-rows[-1]["q"][2])/math.tau)*math.tau
    q=q*(1.-stop)+target*stop
    lock=ease(i,108.,150.)
    phase0=phase(i)
    offset=float(-m.release.shift(service.tracks()[w.CROWN],phase0)[1])*ease(i,253.,269.)
    view=m.glide(i,KEYS)
    if i>=293:
        end=1.-ease(i,293.,309.)
        offset_camera=offset*end
    else:offset_camera=offset
    camera=replace(view,target=tuple(np.array(view.target)-[0.,offset_camera,0.]))
    a,b,alpha=m.layer(i,LAYERS,"machine")
    return dict(name=name,local=local,primary=a,overlay=b,alpha=alpha,camera=camera,q=q,release=(0.,0.,0.),lock=lock,shift=offset,
        steady=ease(i,197.,226.),phase=phase0,clock=raw["time"],trace=raw["source"],light=m.gate(i,(8.,25.),(270.,292.)),
        lid=m.gate(i,(201.,222.),(246.,266.)),cap=m.gate(i,(211.,232.),(250.,266.)),
        old=(0.,0.,0.),new=(0.,0.,w.STAGING))

def solve(s):
    matrices,tr,run,rev,err=m.solution(s)
    shin=matrices["shin"]
    k=s["steady"]
    origin=m.rack()[1][m.AXLE]
    theta=math.atan2(origin[2,0],origin[0,0])-math.atan2(shin[2,0],shin[0,0])
    translation=(1.-k)*shin[:3,3]+k*origin[:3,3]-[0.,s["shift"],0.]
    x=move(*translation)@rotate(theta*k)@move(*(-shin[:3,3]))
    world={key:x@v for key,v in matrices.items()}
    return world,tr,run,rev,m.errors(s["q"],world)

def locate(s,pose,k):
    return m.xyz(w.mounted(k,s,pose),m.rack()[2][k])

def verify():
    rows=[profile(i) for i in range(COUNT)]
    angles=[]
    step=[]
    checks=[]
    worst=0.
    spans={}
    for i,state in enumerate(rows):
        v=state["camera"]
        pose=solve(state)
        if max(pose[-1])>1.e-6:raise ValueError(("drive",i))
        name,j=state["name"],state["local"]
        if i>=226:
            target=locate(state,pose,m.AXLE)
            home=m.xyz(m.rack()[1][m.AXLE],m.rack()[2][m.AXLE])
            worst=max(worst,float(np.linalg.norm(target-home+[0.,state["shift"],0.])))
        checks.append(pose[-1])
        angles.append([v.az,v.elevation,math.log(v.height_mm)])
        if i:step.append(np.subtract(v.target,rows[i-1]["camera"].target))
        for key in ANCHORS[name]:
            spot=v.project(locate(state,pose,key))
            spans.setdefault(key,[]).append((j,*spot))
        if state["overlay"] and not 0.<state["alpha"]<1.:raise ValueError(("exposure",i))
    if worst>.001:raise ValueError(("hub follow",worst))
    actual=np.max(abs(np.diff(angles,axis=0)),axis=0)
    print("shots",COUNT,"second",sum(bool(s["overlay"]) for s in rows),"joint",np.max(checks,axis=0),"hub",worst,"angles",actual,"target_mm",np.max(np.abs(step),axis=0))
    for k,values in spans.items():
        free=[j for j,x,y in values if 462.<x<1900. and 30.<y<1050.]
        print(k,(min(free),max(free),len(free)) if free else "absent")
    return rows

if __name__=="__main__":verify()
