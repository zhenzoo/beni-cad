from pathlib import Path
import sys,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_stage import *
from feature_timeline import SHOTS,RATE
from feature_direction import ANCHORS
from shot_design import camera_path,envelope
from product_studio import position
from mathutils import Matrix,Vector,Euler

def translate(x,y,z):
    return Matrix.Translation(Vector((x,y,z))*U)
def pivot(center,angle,axis="Z"):
    p=Vector(center)*U
    return Matrix.Translation(p)@Matrix.Rotation(angle,4,axis)@Matrix.Translation(-p)
def point(m,p):
    return (m@(Vector(p)*U))/U
def V(a,b,x,y,z,h,lens=92.,u=1178.,v=540.):
    return View(a,b,(x,y,z),h,u,v,lens)
def curve(f,*items):return camera_path(f,[(n,V(*vals)) for n,vals in items])
def batch(a,design):
    rows={k:[dict(group=k,local=i,**design(k,i,SHOTS[k].frames)) for i in range(SHOTS[k].frames)] for k in {spec.split(":")[0] for spec in a.shots}}
    return selections(a,rows)

class Stage:
    def __init__(self,a):
        self.a=a
        self.sc,self.assets,self.parts,self.rig,self.pose=read()
        self.floor=prepare(self.sc,a)
        self.sc.camera.data.clip_start=.001
        self.sc.camera.data.clip_end=220.
        self.boxes=get(AS_BUILT/"studio04/local_bounds.json")["bounds"]
        self.ref={k:matrix(self.pose["global_mm"][peg]) for k,peg in self.pose["pegs"].items()}
        self.fixed={k:tuple(np.array(pair).mean(0)) for k,pair in self.boxes.items()}
        self.xyz={k:point(self.ref[k],c) for k,c in self.fixed.items()}
        self.full={k:o.data for k,o in self.assets.items()}
        self.slicer=Slicer(self.sc,self.assets,self.parts)
        self.items=set(self.assets)
        self.bars={o.name.split()[0]:o for o in self.sc.objects if o.type=="LIGHT"}
        self.initial={k:(o.matrix_world.copy(),o.data.energy,o.data.size,o.data.size_y,o.data.specular_factor) for k,o in self.bars.items()}
        self.mode=None
        self.last=None
        self.data=[]
        self.extra={}
        self.phase={}
        self.release={}
        for obj in self.assets.values():
            obj.hide_render=True
        self.visible=set()
        for c in bpy.data.collections:
            if c.get("tyre"):c.hide_render=c.hide_viewport=False
    def include(self,*starts,tire="standard"):
        return {k for k in self.assets if k.startswith(starts) and active(k,tire)}
    def visible_body(self,tire="standard"):
        return {k for k,r in self.parts.items() if active(k,tire) and choose(k,r)}
    def anchor(self,key):
        return self.xyz[key].copy()
    def clip(self,plane):
        modes,pool=self.slicer.load(plane)
        p=CUT/plane
        self.data.extend([p/"section.json",p/"verified.json"])
        return {k for k,v in modes.items() if v!="hide"}
    def free(self,keys):
        for k in keys:
            o=self.assets[k]
            o.parent=None
            o.matrix_world=self.ref[k]
    def set(self,selection,cut=None):
        selection=frozenset(selection)
        token=(selection,cut)
        if token==self.mode:return
        pool={} if not cut else self.slicer.slices[cut][1]
        for k in self.visible-selection:
            self.assets[k].hide_render=True
        for k in selection:
            obj=self.assets[k]
            target=pool.get(k,self.full[k])
            if obj.data!=target:
                obj.data=target
                for m in obj.modifiers:
                    if m.name=="Package edge":m.show_render=k not in pool
            obj.hide_render=False
        self.mode=token
        self.visible=selection
    def lighting(self,exposure=-.718):
        for k,o in self.bars.items():
            m,power,w,h,shine=self.initial[k]
            o.matrix_world=m
            o.data.energy=power
            o.data.size=w
            o.data.size_y=h
            o.data.specular_factor=shine
        self.sc.view_settings.exposure=exposure
    def box(self,name,pos,focus,power,w,h):
        o=self.bars[name]
        position(o,Vector(pos)*U,Vector(focus)*U)
        o.data.energy=power
        o.data.size=w*U
        o.data.size_y=h*U
    def stamp(self,row,view,proof=None):
        self.extra=proof or {}
        lens(self.sc,view)
        self.camera=view
        self.last=(row["group"],row["local"])
    def feedback(self,row):
        name,i=row["group"],row["local"]
        if self.last!=(name,i):raise ValueError("timeline drift")
        marked={}
        for k in ANCHORS.get(name,()):
            o=self.assets[k]
            base=self.ref[k]@self.release[k].matrix_basis if k in self.release else o.matrix_world
            pt=point(base,self.fixed[k])
            xy=self.camera.project(pt)
            if not np.isfinite(xy).all():raise ValueError((name,k,"projection"))
            marked[k]=dict(world=list(pt),pixel=list(xy),visible=k in self.visible and not o.hide_render)
        return dict(view=self.camera.__dict__,anchors=marked,active=len(self.visible),**self.extra)
    def start(self,shots,sources,draw):
        p=[ROOT/"cad/feature_timeline.py",ROOT/"cad/feature_direction.py",ROOT/"blender/assembly_sections.py",AS_BUILT/"studio02/catalog.json",AS_BUILT/"studio04/local_bounds.json",Path(__file__)]
        publish(self.sc,self.a,shots,list(dict.fromkeys(p+self.data+sources)),draw,self.feedback)
