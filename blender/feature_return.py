from pathlib import Path
import math,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import *
from feature_supply import setup
import closing_focus as focus
import feature_service as service
from functools import lru_cache

PLAN=DATA/"return.json"
BLOCK=ROOT/"scripts/feature_reassembly.py"

@lru_cache(1)
def timeline():
    t=get(PLAN)
    if t["release"]!=sha(focus.svc.CERT) or t["script"]!=sha(BLOCK) or t["inputs"]!=sha(AS_BUILT/"assembly_film/layout.json"):raise ValueError("camera")
    return t["frames"]

def design(name,f,n):
    rows=timeline()
    if name=="inventory":
        return dict(phase=1.,view=focus.focus(f).__dict__)
    if name=="whole":
        v=focus.wide(View(**rows[f]["view"]),f)
        return dict(phase=rows[f]["phase"],view=v.__dict__)
    if name!="out":raise ValueError(name)
    first=View(**rows[-1]["view"])
    last=V(-13.,6.,6.,0.,108.,271.,64.,1188.,537.)
    v=first.blend(last,.29*f/(n-1)+.71*ease(f,0.,51.))
    return dict(phase=0.,view=v.__dict__)

class Finish(Stage):
    def feedback(self,row):
        bpy.context.view_layer.update()
        record=super().feedback(row)
        if "centers" in record:
            offset=[]
            for k,p in record["centers"].items():
                if k not in self.visible or self.assets[k].hide_render:raise ValueError(("shell hidden",k))
                v=point(self.assets[k].matrix_world,self.fixed[k])
                offset.append(math.dist(p,self.camera.project(v)))
            if max(offset)>.04:raise ValueError(("reframe",row,offset))
            record["anchor_error"]=max(offset)
        return record

def render_scene(a,solo=False):
    shots=batch(a,design)
    stage=Finish(a)
    controller=setup(stage)
    update=service.mount(stage,controller)
    panel=set(focus.sheet()[0])
    if solo:stage.free(panel)
    full=set(controller.tracks)
    skin=stage.visible_body()
    stage.lighting()
    out=stage.floor.active_material.node_tree
    opacity=out.nodes["Principled BSDF"].inputs["Alpha"]
    fade=opacity.links[0].from_node
    def draw(row,dt):
        f=row["local"]
        t=row["phase"]
        closing=row["group"]=="out"
        error=update(t)
        stage.set(panel if solo else (skin if closing else full))
        visible={"inventory":0.,"whole":ease(f,45.,66.),"out":1.}[row["group"]]
        if fade.type=="MAP_RANGE":
            fade.inputs["To Min"].default_value=visible
        elif visible>0. and visible<1.:raise ValueError(("ground",fade.name))
        stage.floor.hide_render=visible<.002
        v=View(**row["view"])
        record=dict(time=t,ground=visible,mesh_error=error)
        name=row["group"]
        if name=="inventory" and (not solo or not focus.IN[0]<f<=focus.LAST):raise ValueError(("layout source",f))
        if not closing:
            shift=focus.shift(f) if name=="inventory" else focus.svc.events.shift(controller.tracks[focus.PART],t)
            if solo:
                if f>=focus.OUT[1] and name=="whole":raise ValueError("extra cover")
                for k in panel:stage.assets[k].matrix_world=translate(*shift)@stage.ref[k]
            record.update(centers=focus.proof(v,shift),solo=solo,amount=focus.mix(name,f))
        stage.stamp(row,v,record)
    stage.start(shots,[Path(__file__),PLAN,BLOCK,ROOT/"blender/feature_supply.py",Path(focus.__file__),DATA/"knoll.json"]+service.inputs(),draw)

if __name__=="__main__":
    alone="--solo" in sys.argv
    if alone:sys.argv.remove("--solo")
    render_scene(options(),alone)
