from pathlib import Path
import sys,importlib,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
import bpy
from feature_macro import *

def track(self,shots,refs,draw):
    folder=DATA/self.a.job
    folder.mkdir(exist_ok=True)
    seq={}
    for row in shots:
        name=row["group"]
        draw(row,0.)
        bpy.context.view_layer.update()
        keys=self.feedback(row)
        cam=self.sc.camera
        p=Vector(self.camera.camera()[0])*U
        if (p-cam.matrix_world.translation).length>.00005:raise ValueError(name)
        count=sum(not o.hide_render for o in self.assets.values())
        if count!=keys["active"] or not count:raise ValueError(("display",name,count,keys["active"]))
        seq[name+"_"+str(row["local"])]=keys
        if row["local"]%12==0:print(name,row["local"],count,[(k,[round(v) for v in state["pixel"]]) for k,state in keys["anchors"].items() if state["visible"]],flush=True)
    print("views",len(seq),len(shots),flush=True)
    dump(folder/"readback.json",dict(model=sha(DOC),sources={r.name:sha(r) for r in refs+self.data},samples=seq))
if __name__=="__main__":
    Stage.start=track
    module=sys.argv.pop(sys.argv.index("--")+1)
    if not module.startswith("feature_") or not module.isidentifier():raise ValueError(module)
    film=importlib.import_module(module)
    film.render_scene(options())
