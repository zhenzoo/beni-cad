from pathlib import Path
import math,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import *
from feature_supply import setup,take

def design(name,f,n):
    if name=="switch":
        q=.392+.174*min(f/14.,1.)
        v=curve(f,(0,(-27.,18.,17.,-49.,105.,129.,94.,1198.,543.)),
              (8,(-8.,13.,14.,-67.,106.,119.,99.,1209.,542.)),
              (14,(4.,11.,23.,-72.,105.,111.,105.,1213.,539.)))
    elif name=="attach":
        q=.571-.176*min(f/30.,1.)-.395*max((f-30.)/21.,0.)
        v=curve(f,(0,(-23.,12.,9.,-145.,77.,124.,106.,1188.,517.)),
             (12,(-35.,15.,16.,-95.,95.,127.,103.,1167.,517.)),
             (28,(-52.,9.,13.,-54.,89.,131.,103.,1191.,532.)),
             (37,(-60.,6.,9.,-29.,67.,148.,95.,1190.,534.)),
             (51,(-74.,6.,7.,0.,56.,173.46320193706129,76.,1188.,534.)))
    else:raise ValueError(name)
    return dict(view=v.__dict__,phase=q)

def render_scene(a):
    shots=batch(a,design)
    stage=Stage(a)
    controller=setup(stage)
    installed=set(controller.tracks)
    normal=stage.visible_body()
    core={k for k in installed if stage.parts[k]["top_module"].startswith(("Mod_06","Mod_08","Mod_07"))}
    socket=stage.include("Fastener_Motor","Hip_Entry","Knee_","Chest_Seal","Chest_Housing","Axle_","Body_","Hip_","Rib_","Deck_","Track_","PDB_")
    stage.lighting()
    fasten=stage.include("Fastener_")
    power={k for k in installed if stage.parts[k]["top_module"].startswith("Mod_02")}
    support=stage.include("Guide_Liner","Dock_","Battery_Bay")
    gate=stage.floor.active_material.node_tree.nodes.get("Principled BSDF").inputs["Alpha"]
    fade=gate.links[0].from_node
    def draw(row,dt):
        f=row["local"]
        name=row["group"]
        q=row["phase"]
        controller.pose(q)
        floor=ease(f,18.,37.) if name=="attach" else 0.
        stage.floor.hide_render=floor<=.001
        fade.inputs["To Min"].default_value=floor
        selection=normal.copy() if q<.25 else normal|socket|core
        if q>.066:selection-=power
        if q>.31:selection-=support
        for k in fasten:
            fastener=controller.tracks[k].fastener
            if fastener and q>fastener[0]:selection.discard(k)
        stage.set(selection)
        stage.stamp(row,View(**row["view"]),dict(time=q,separation=-take.shift(controller.tracks["Thigh_Hip_Cup_Right"],q)[1]))
    stage.start(shots,[Path(__file__),ROOT/"blender/feature_supply.py"],draw)

if __name__=="__main__":render_scene(options())
