from pathlib import Path
import math,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import *
import closing_focus as focus
from functools import lru_cache

REGISTER=DATA/"knoll.json"
GEOMETRY=DATA/"screws.npz"
SOURCE=ROOT/"scripts/feature_knoll.py"
@lru_cache(1)
def register():
    doc=get(REGISTER)
    if sha(SOURCE)!=doc["source"] or doc["catalog"]!=sha(AS_BUILT/"studio02/catalog.json") or sha(GEOMETRY)!=doc["bolts"]["geometry"]:raise ValueError("new layout required")
    return doc

def design(name,f,n):
    fixed=register()["grid"]["fixings"]
    x,y=fixed[:2]
    if name=="screws":
        v=curve(f,(0,(-72.,23.,x-15.,y-27.,2.,14.,96.,1214.,531.)),
            (13,(-84.,36.,x-7.,y-24.,2.,18.,104.,1190.,532.)),
            (34,(-92.,54.,x,y-13.,2.,42.,112.,1193.,516.)),
            (57,(-90.,72.,x,y,1.5,74.,137.,1189.,531.)),
            (72,(-90.,77.,x,y,1.5,76.,143.,1187.,532.)))
    elif name=="inventory":
        if f>=focus.BEGIN:return dict(view=focus.focus(f).__dict__)
        a=ease(f,-1.,53.)
        center=ease(f,9.,50.)
        drift=ease(f,48.,96.)
        width=76.*math.exp(math.log(696./76.)*a)*(1.-.031*drift)
        v=V(-90.,77.+12.7*a,x*(1.-center),y*(1.-center),1.5+14.*a,width,143.+189.*a,1187.-33.*a,532.+8.*a)
    else:raise ValueError(name)
    return dict(view=v.__dict__)

def hardware(stage,record):
    out=bpy.data.collections.new("Fasteners    /    Survey")
    stage.sc.collection.children.link(out)
    bolts=record["bolts"]
    with np.load(GEOMETRY) as geo:
        for row in bolts["hardware"]:
            k,tag=row["key"],row["id"]
            o=stage.assets[k].copy()
            o.name=tag+"   /   "+k
            mesh=bpy.data.meshes.new(o.name+"  •  CAD")
            mesh.from_pydata((geo[tag+"v"]*U).tolist(),[],geo[tag+"i"].tolist())
            for m in stage.assets[k].data.materials:mesh.materials.append(m)
            mesh.update()
            mesh.polygons.foreach_set("use_smooth",np.ones(len(mesh.polygons),dtype=bool))
            mesh.set_sharp_from_angle(angle=math.radians(32.))
            o.data=mesh
            o.parent=None
            out.objects.link(o)
            o.matrix_world=translate(*record["grid"]["fixings"])@translate(*row["at"])
            o.hide_render=False
    return {r["key"] for r in bolts["hardware"]},len(out.objects)

class Survey(Stage):
    def feedback(self,row):
        bpy.context.view_layer.update()
        record=super().feedback(row)
        if "centers" in record:
            offset=[]
            for k,p in record["centers"].items():
                if k not in self.visible or self.assets[k].hide_render:raise ValueError(("shelf hidden",k))
                v=point(self.assets[k].matrix_world,self.fixed[k])
                offset.append(math.dist(p,self.camera.project(v)))
            if max(offset)>.04:raise ValueError(("shelf registration",row,max(offset)))
            record["anchor_error"]=max(offset)
        return record

def render_scene(a):
    shots=batch(a,design)
    stage=Survey(a)
    reg=register()
    used,total=hardware(stage,reg)
    domain={k for k,v in stage.parts.items() if active(k,"standard")}
    sets={}
    for name,r in reg["groups"].items():
        pivot=translate(*reg["grid"][name])
        orientation=Matrix(r["basis"]).to_4x4()
        m=pivot@translate(*(-np.asarray(r["center"])))@orientation
        if abs(m.determinant()-1.)>1.e-6:raise ValueError(("rigid",name))
        for k in r["keys"]:
            if k in used:raise ValueError(k)
            used.add(k)
            sets[k]=m@stage.ref[k]
    if used!=domain:raise ValueError(used^domain)
    stage.free(sets)
    for k,m in sets.items():stage.assets[k].matrix_world=m
    stage.floor.scale*=2.47
    stage.floor.active_material.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value=.536
    stage.lighting(-.724)
    stage.box("Key",(-409.,-202.,869.),(0.,0.,0.),1280.,810.,535.)
    stage.box("Rim",(431.,610.,532.),(0.,0.,0.),1190.,870.,221.)
    stage.box("Fill",(503.,-502.,246.),(0.,0.,0.),438.,261.,675.)
    stage.box("Top",(-627.,342.,756.),(0.,0.,0.),563.,536.,223.)
    stage.bars["Rim"].data.specular_factor=.48
    stage.bars["Top"].data.specular_factor=.39
    neighborhood={k for name in ("port","R.bearing","R.shin","R.tire","R.wheel","dock","base","usb","carrier") for k in reg["groups"][name]["keys"]}
    def draw(row,dt):
        f=row["local"]
        name=row["group"]
        v=View(**row["view"])
        keys=neighborhood if name=="screws" else sets
        stage.set(keys)
        record=dict(pieces=total,count=len(domain),time=f/RATE,panels=len(reg["grid"]))
        if name=="inventory" and f>=focus.BEGIN:
            panel=focus.shift(f)
            record.update(centers=focus.proof(v,panel),solo=False,amount=focus.mix(name,f))
            for k in focus.sheet()[0]:
                stage.assets[k].matrix_world=translate(*panel)@stage.ref[k]
        stage.stamp(row,v,record)
    stage.start(shots,[Path(__file__),SOURCE,REGISTER,GEOMETRY,Path(focus.__file__),Path(focus.svc.__file__),focus.svc.CERT],draw)

if __name__=="__main__":render_scene(options())
