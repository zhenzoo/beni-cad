from functools import lru_cache
from pathlib import Path
from dataclasses import replace
import numpy as np
import math
import module_transmission as m
import assembly_take as events
from assembly_sources import ROOT,WORK,AS_BUILT,get,sha,active
from shot_design import ease,View
from opening_balance import adjust

SAMPLES=930
MARK=(396,762.87366071645,10,51)
STAGE=AS_BUILT/"assembly_film"
PROOF=AS_BUILT/"continuity/assemblyRig01/readback.json"
CUT=AS_BUILT/"cutaway"
KEYS=[
 (0,-31.,9.7,-1.,0.,113.,267.,63.,1215.,500.),
 (18,-34.,10.,-1.,0.,113.,267.,64.,1214.,500.),
 (46,-87.,9.5,-2.,0.,112.,286.,72.,1192.,507.),
 (78,-151.,10.,-4.,0.,111.,273.,77.,1176.,510.),
 (96,-150.,10.,-9.,0.,110.,271.,79.,1171.,507.),
 (132,-129.,13.5,-62.,0.,110.,297.,79.,1183.,506.),
 (152,-136.,12.,-44.,0.,108.,163.,102.,1213.,514.),
 (163,-143.,10.,-35.,6.,108.,114.,106.,1200.,519.),
 (186,-152.,7.,-23.1,26.,109.5,39.,99.,1186.,536.),
 (213,-142.,4.,-25.1,26.1,109.5,34.,98.,1189.,536.),
 (226,-139.,5.,-29.,23.,109.5,61.,98.,1189.,536.),
 (243,-134.,10.,-67.,6.,108.,188.,92.,1147.,529.),
 (259,-134.,12.,-106.,0.,108.,319.,88.,1049.,533.),
 (281,-132.,14.,-71.,19.,104.,436.,92.,997.,538.),
 (307,-78.,17.,-65.,-12.,109.,511.,103.,964.,537.),
 (323,-53.,14.,-41.,-12.,143.,469.,102.,979.,542.),
 (349,-38.,10.,12.,0.,253.,199.,92.,1215.,532.),
 (377,-28.,11.,35.,0.,286.,183.,90.,1214.,537.),
 (395,-26.,13.,42.,0.,302.,201.,91.,1210.,541.),
 (419,-36.,15.,-37.,-15.,158.,551.,101.,999.,532.),
 (440,-42.,16.,-47.,-15.,136.,641.,101.,958.,540.),
 (478,-37.,14.,-45.,-15.,137.,625.,99.,962.,541.),
 (501,-48.,15.,-44.,-12.,123.,654.,99.,962.,540.),
 (521,-62.,15.,-32.,-6.,99.,594.,96.,962.,532.),
 (539,-72.,12.,-75.,-10.,105.,497.,94.,957.,530.),
 (559,-83.,10.,-117.,-9.,99.,355.,105.,971.,532.),
 (568,-87.,8.,-125.,-1.,101.,317.,111.,994.,531.),
 (581,-91.,6.,-64.,4.,103.,291.,115.,1083.,528.),
 (595,-93.,5.,-25.,4.,106.,280.,119.,1179.,523.),
 (608,-92.8,5.,0.,0.,111.,276.,121.,1229.,515.),
 (634,-88.,4.,0.,0.,110.,269.,125.,1226.,510.),
 (664,-92.,4.,5.,0.,176.,112.,126.,1190.,543.),
 (677,-90.,4.,5.,0.,175.,108.,126.,1191.,537.),
 (705,-92.,5.,-8.,0.,109.,158.,107.,1166.,535.),
 (721,-91.,5.,-5.,0.,108.,156.,109.,1169.,534.),
 (747,-90.9,5.,15.,-35.,107.,110.,124.,1186.,533.),
 (762,-89.,4.,14.,-35.,107.,101.,124.,1186.,533.),
 (785,-87.9,5.,6.,-35.,107.,86.,124.,1186.,533.),
 (799,-88.8,5.,4.,-36.,106.,91.,122.,1187.,535.),
 (819,-94.,4.,-7.,-70.,61.,114.,102.,1207.,534.),
 (838,-91.,3.6,0.,-76.,42.,88.,98.,1210.,536.),
 (849,-89.,3.9,0.,-76.,43.,93.,98.,1209.,532.),
 (871,-85.,5.,-1.,-14.,99.,241.,102.,1214.,519.),
 (888,-69.,7.,1.,0.,110.,277.,79.,1170.,511.),
 (918,-35.,9.,1.,0.,112.,270.,65.,1076.,505.),
 (929,-32.,8.,1.,0.,112.,271.,64.,1069.,506.)]
RELEASE=[(0,0.),(74,0.),(94,.063),(113,.144),(133,.214),(146,.24),(159,.273),
    (178,.292),(207,.369),(220,.398),(232,.403),(254,.48),(282,.579),(309,.68),
    (348,.735),(386,.86),(405,.912),(443,.993),(454,1.),(481,1.),(501,.956),
    (521,.83),(539,.69),(559,.5),(568,.42),(581,.278),(595,.155),(608,0.),(SAMPLES-1,0.)]
LAYERS=[(155,176,"ports"),(238,257,"body"),(608,626,"mid"),(720,737,"stereo"),
        (761,779,"solar"),(804,822,"hub"),(862,884,"body")]
SECTIONS={"mid","stereo","solar","hub"}
LATCH="Battery_Grip_Texture_Right"
BAY="Fastener_Dock_3"
PLUGS=("PDB_Port_L_HIP_Latch","PDB_Port_L_KNEE_Latch")
LIGHT="Head_DiffuserR"
RIM="Head_Yaw_Rim"
OPTIC="Head_Prime_Glass_4"
CELL="Cell_1_Wrap"
GEAR="Knee_Planet3_Right"
TARGETS=[(62,145,LATCH,None,(-63.,-31.5,105.7)),(142,166,BAY,None,(-32.,26.,81.)),
    (176,238,PLUGS[0],None,(-25.,25.5,113.6)),(176,238,PLUGS[1],None,(-25.,25.5,106.)),
    (343,401,LIGHT,None,(69.,-42.,186.)),(625,651,RIM,"mid",(-8.,0.,165.6)),
    (649,683,OPTIC,"mid",(62.,0.,176.6)),(691,725,CELL,None,(-64.,.34,106.)),
    (737,765,m.DRIVEN_KEY,"stereo",(-15.,-29.,116.)),(779,803,GEAR,"solar",(2.,-38.,107.)),
    (822,855,m.AXLE,"hub",(-14.,-76.,44.))]

def layers(i):
    primary="body"
    for a,b,k in LAYERS:
        if i<=a:break
        if i<b:return primary,k,ease(i,a,b)
        primary=k
    return primary,None,0.

SCALE=[(z[0],math.log(z[6])) for z in KEYS]

def profile(i):
    if not 0<=i<SAMPLES:raise IndexError(i)
    a,b,t=layers(i)
    camera=adjust(replace(m.glide(i,KEYS),height_mm=math.exp(m.monotone(i,SCALE)[0])),i,MARK)
    q=float(m.monotone(i,RELEASE)[0])
    ground=1.-ease(i,135,157)+ease(i,869,895)
    return dict(clock=i,q=q,primary=a,overlay=b,mix=t,camera=camera,floor=ground)

@lru_cache(None)
def hardware():
    layout=get(STAGE/"layout.json")
    report=get(PROOF)
    if report!=get(STAGE/"release_audit.json") or sha(events.PANEL)!=layout["source"] or report["take"]!=sha(Path(events.__file__)) or report["schedule"]!=sha(STAGE/"layout.json"):raise ValueError("rig revision")
    table,ids=events.tags(m.rack()[0],get(events.SEATS)["pose"],layout["spacing"])
    if len(table)!=report["groups"] or len(ids)!=report["members"]:raise ValueError("track set")
    return ids

@lru_cache(None)
def tips():
    result={}
    for a,b,k,cut,goal in TARGETS:
        rec,ref=m.rack()[0][k],m.rack()[1][k]
        if cut:
            folder=CUT/cut
            info=get(folder/"section.json")
            plane=info["plane"]
            layer=info["layers"][k]
            p=folder/layer["file"]
            if sha(p)!=layer["sha"] or not layer["section_mm2"]>0:raise ValueError(k)
            with np.load(p) as d:
                tri=d["v"][d["i"][d["mask"].astype(bool)]].astype(float)
            if not len(tri):raise ValueError("cap missing")
        else:
            with np.load(WORK/rec["document"]/"assembly.npz") as d:
                tri=d[rec["prefix"]+"v"][d[rec["prefix"]+"i"]].astype(float)
        pos=tri.mean(axis=1)
        world=pos@ref[:3,:3].T+ref[:3,3]
        if cut and np.max(np.abs(world[:,1]-plane))>.001:raise ValueError((k,plane,world[:,1].min(),world[:,1].max()))
        result[k]=pos[np.argmin(np.linalg.norm(world-goal,axis=1))]
    return result

def points(i):
    return [key for a,b,key,plane,goal in TARGETS if a<=i<=b]

def measure(state):
    i=state["clock"]
    q=state["q"]
    view=state["camera"]
    refs=m.rack()[1]
    ids=hardware()
    def locate(k,anchor):
        ref=refs[k]
        rule=ids[k]
        if rule.shape:raise ValueError(("flexible",k))
        pos=ref@events.local(rule,q,ref)
        return tuple(m.xyz(pos,anchor))
    tips_now={k:view.project(locate(k,tips()[k])) for k in points(i)}
    tags=list(dict.fromkeys([*points(i),RIM,m.TREAD]))
    return dict(solid=state["primary"],second=state["overlay"],mix=state["mix"],clock=i,q=q,
                floor=state["floor"],pixels=tips_now,locations={k:locate(k,tips()[k] if k in tips_now else m.rack()[2][k]) for k in tags})
