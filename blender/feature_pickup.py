from pathlib import Path
import math,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from mathutils import Matrix
from feature_hearing import Stage,BASE,design,View,options,batch,pivot,point,SHOTS,ANCHORS

def render(a):
    shots=batch(a,design)
    stage=Stage(a)
    body=stage.visible_body()|stage.include("Head_Mic1_","Head_Mic2_","Head_Mic3_")
    stack=stage.include("Head_Mic1_","PCB_Mic1_")
    cut=stack&stage.clip("voice")
    stage.free(stack|body)
    stage.floor.hide_render=True
    j=SHOTS["ears"].frames
    yaw=design("ears",j-1,j)["yaw"]
    turn=pivot(stage.anchor("Head_Yaw_Rim"),-yaw)
    port=ANCHORS["ears"][0]
    def draw(row,dt):
        f=row["local"]
        if row["group"]!="pdm" or not 0<=f<=14:raise ValueError("microphone reveal")
        view=View(**row["view"])
        if f<7:
            stage.lighting(-.816)
            stage.box("Fill",(40.,-128.,233.),(24.,0.,180.),27.,135.,75.)
            for bar in stage.bars.values():bar.matrix_world=turn@Matrix.LocRotScale(bar.location,bar.rotation_euler,bar.scale)
            stage.set(body)
        else:
            stage.lighting(-.559)
            stage.box("Rim",(49.,84.,260.),(35.,28.,200.),17.,72.,51.)
            stage.box("Fill",(14.,-23.,189.),(35.,28.,200.),6.,32.,38.)
            stage.set(cut if f<11 else stack,"voice" if f<11 else None)
        position=point(stage.assets[port].matrix_world,stage.fixed[port])
        stage.stamp(row,view,dict(yaw=row["yaw"],section=7<=f<11,inlet=view.project(position),shell=f<7))
    stage.start(shots,[BASE/"capture.json",BASE/"spatial.npz",ROOT/"blender/feature_hearing.py",Path(__file__)],draw)

if __name__=="__main__":render(options())
