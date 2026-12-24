from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_supply import design,setup,take
from feature_macro import Stage,View,batch,options

def render(a):
    shots=batch(a,design)
    stage=Stage(a)
    controller=setup(stage)
    installed=set(controller.tracks)
    def by(*groups):
        return {k for k in installed if stage.parts[k]["motion"] in groups}
    pack={k for k in installed if stage.parts[k]["top_module"].startswith("Mod_02")}
    board=by("board","tinned","laminate")
    support=by("bay","dock_screw","board_screw")
    harness=by(*["loom_"+k for k in take.PORTS],*["tail_"+k for k in take.PORTS])
    outer=(stage.visible_body()-pack)|support|board|stage.include("PDB_Cradle")|harness
    bare=board|harness
    if not bare<outer:raise ValueError("masked parts")
    stage.floor.hide_render=True
    stage.lighting(-.813)
    stage.box("Fill",(-160.,80.,167.),(-22.,0.,115.),31.,69.,176.)
    stage.box("Key",(-153.,127.,204.),(-21.,3.,108.),54.,89.,109.)
    stage.box("Rim",(63.,7.,189.),(-22.,0.,111.),25.,152.,38.)
    stage.box("Top",(14.,34.,61.),(-26.,15.,109.),6.,78.,20.)
    stage.bars["Rim"].data.specular_factor=.35
    def draw(row,dt):
        f,q=row["local"],row["phase"]
        if row["group"]!="supply" or not 11<=f<=22:raise ValueError("outside cover")
        controller.pose(q)
        stage.set(bare if f<17 else outer)
        view=View(**row["view"])
        stage.stamp(row,view,dict(time=q,stroke=take.pull(q),connector=take.UNPLUG*take.ease(q,.272,.398)))
    stage.start(shots,[Path(__file__),ROOT/"blender/feature_supply.py"],draw)
if __name__=="__main__":render(options())
