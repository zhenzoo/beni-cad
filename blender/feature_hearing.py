from pathlib import Path
import math,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import *
from feature_timeline import FIELD

BASE=DATA/"field"
def design(name,f,n):
    p=f/(n-1.)
    hw=0.
    if name=="ears":
        tm=(SHOTS[name].start+f-FIELD)/RATE
        clip=min(tm,6.)
        hw=math.atan2(-.926+.049*clip,13.25064-2.74*clip)
        v=curve(f,(0,(-139.,25.,13.66,0.,182.,155.,72.,1230.,565.)),
            (14,(-125.,67.,13.66,0.,193.,139.,90.,1215.,533.)),
            (36,(-111.,72.,13.66,0.,193.,131.,94.,1193.,523.)),
            (53,(-92.,69.,35.10,27.75,205.0,15.5,104.,1184.,545.)))
    elif name=="pdm":
        v=curve(f,(0,(-92.,69.,35.1,27.75,205.,15.5,104.,1184.,545.)),
            (17,(-96.,12.,35.1,27.75,202.64,10.3,139.,1197.,530.)),
            (27,(-90.,1.,35.1,27.75,202.13,9.6,153.,1197.,522.)),
            (41,(-90.,0.,35.1,27.75,199.95,2.97,118.,1205.,554.)),
            (47,(-90.,0.,35.1,27.75,199.93,2.64,115.,1204.,565.)))
    else:raise ValueError(name)
    return dict(view=v.__dict__,yaw=hw)

def render_scene(a):
    shots=batch(a,design)
    stage=Stage(a)
    body=stage.visible_body()
    stack=stage.include("Head_Mic1_","PCB_Mic1_")
    body|=stage.include("Head_Mic1_","Head_Mic2_","Head_Mic3_")
    cut=stack&stage.clip("voice")
    stage.free(stack|body)
    origin=stage.anchor("Head_Yaw_Rim")
    moving={k for k in body if head_yaw(stage.parts[k]["document"],stage.parts[k])}
    if not set(ANCHORS["ears"])<=moving:raise ValueError("static head")
    stage.floor.hide_render=True
    stage.lighting(-.816)
    stage.box("Fill",(40.,-128.,233.),(24.,0.,180.),27.,135.,75.)
    current=None
    def draw(row,dt):
        nonlocal current
        name,f=row["group"],row["local"]
        v=View(**row["view"])
        if name=="ears":
            stage.set(body)
            t=pivot(origin,row["yaw"])
            for k in moving:stage.assets[k].matrix_world=t@stage.ref[k]
            p=point(t,v.target)
            v=V(v.az+math.degrees(row["yaw"]),v.elevation,*p,v.height_mm,v.lens,v.u,v.v)
        elif name=="pdm":
            if current!=name:
                for k in stack:stage.assets[k].matrix_world=stage.ref[k]
                stage.lighting(-.559)
                stage.box("Rim",(49.,84.,260.),(35.,28.,200.),17.,72.,51.)
                stage.box("Fill",(14.,-23.,189.),(35.,28.,200.),6.,32.,38.)
            stage.set(stack if f<11 else cut,None if f<11 else "voice")
        current=name
        stage.stamp(row,v,dict(yaw=row["yaw"],section=name=="pdm" and f>=11))
    stage.start(shots,[BASE/"capture.json",BASE/"spatial.npz",Path(__file__)],draw)
if __name__=="__main__":render_scene(options())
