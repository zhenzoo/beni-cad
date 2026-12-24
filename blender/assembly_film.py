from pathlib import Path
import sys,time,argparse,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from assembly_sections import *
import assembly_take as events
from collections import defaultdict

DIR=AS_BUILT/"assembly_film"
class Release:
    def __init__(self,sc,assets,parts,rig,pose,spacing):
        self.group=new_collection(sc.collection,"08   /   Separation")
        self.anchors=[]
        self.usable=assets
        self.live=parts
        self.local={}
        self.wires=defaultdict(list)
        self.positions,self.tracks=events.tags(parts,pose,tuple(spacing))
        for n,(rule,ks) in enumerate(self.positions.items()):
            node=bpy.data.objects.new("F"+str(n+1).zfill(3)+"   /   "+ks[0],None)
            self.group.objects.link(node)
            node.parent=rig[rule.peg]
            ref=np.array(pose["global_mm"][rule.peg])
            self.anchors.append((node,rule,ref))
            node.empty_display_type="PLAIN_AXES"
            node.empty_display_size=U*1.7
            for k in ks:
                o=assets[k]
                o.parent=node
                self.local[k]=node
                o.hide_render=False
                if rule.shape:
                    base=o.shape_key_add(name="Fitted")
                    key=o.shape_key_add(name="Release")
                    raw=field(o.data.vertices,"co","f4",3)
                    x=raw+events.offset(rule,raw/U,events.key_time(rule))*U
                    key.data.foreach_set("co",x.ravel().astype("f4"))
                    self.wires[rule].append(key)
                    self.wires[rule][-1].value=0.
        for k,o in assets.items():
            if k not in self.tracks:o.hide_render=True
        self.last=None
    def pose(self,t):
        if self.last==t:return
        for node,rule,ref in self.anchors:
            node.matrix_basis=matrix(events.local(rule,t,ref))
            if rule.shape:
                ratio=float(np.linalg.norm(events.target(rule,t))/np.linalg.norm(events.target(rule,events.key_time(rule))))
                for z in self.wires[rule]:z.value=ratio
        self.last=t

def step_light(sc):
    top=next(o for o in sc.objects if o.name.startswith("Top"))
    top.data.size*=1.08
    rim=next(o for o in sc.objects if o.name.startswith("Rim"))
    rim.data.specular_factor=.116
    rim.data.energy*=.976
    floor=bpy.data.objects["Studio • floor"]
    p=floor.active_material.node_tree.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value=.454
    p.inputs["Coat Weight"].default_value=.045
    return floor

def proof(a):
    out=AS_BUILT/a.job
    out.mkdir(parents=True,exist_ok=True)
    doc=get(DIR/"layout.json")
    if doc["source"]!=sha(DOC):raise ValueError("wrong assembly")
    sc,assets,parts,rig,pose=read()
    tune(sc,a.samples,a.mode,a.width)
    lift=Release(sc,assets,parts,rig,pose,doc["spacing"])
    floor=step_light(sc)
    sc.view_settings.exposure=-.62
    book={}
    rows=doc["rows"]
    for name in a.review:
        row=rows[name]
        t=row["progress"]
        lift.pose(t)
        v=View(**row["view"])
        lens(sc,v)
        floor.hide_render=t>.07
        bpy.context.view_layer.update()
        start=time.monotonic()
        render(sc,out/(name+".png"))
        book[name]=dict(source=doc["source"],position=row,hash=sha(out/(name+".png")),elapsed=time.monotonic()-start,
            samples=a.samples,engine=a.mode,schedule=sha(DIR/"layout.json"),take=sha(Path(events.__file__)))
        dump(out/"stills.json",book)
    if not a.bench:return
    sc.render.filepath=str(out/"F####")
    sc.frame_start=1
    sc.frame_end=a.bench
    sc.render.use_overwrite=True
    start=time.monotonic()
    def apply(scene,deps=None):
        t=(scene.frame_current_final-1)/(a.bench-1.)
        v=View(**rows["oblique"]["view"]).blend(View(**rows["front"]["view"]),t)
        lift.pose(.7+t*.26)
        lens(sc,v)
    def save(scene,deps=None):print("frame",scene.frame_current,round(time.monotonic()-start,2),flush=True)
    bpy.app.handlers.frame_change_pre.append(apply)
    bpy.app.handlers.render_write.append(save)
    bpy.ops.render.render(animation=True)

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--width",type=int,default=1536)
    a.add_argument("--samples",type=int,default=8)
    a.add_argument("--job",default="assembly_views")
    a.add_argument("--mode",default="fast")
    a.add_argument("--bench",type=int,default=0)
    a.add_argument("--review",nargs="+",default=["front","oblique","rear","detail"])
    proof(a.parse_args(sys.argv[sys.argv.index("--")+1:]))
