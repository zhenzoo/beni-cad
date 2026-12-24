from pathlib import Path
import math,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
import track_actor as actor
from track_gait import channels
from feature_stage import *
from feature_timeline import SHOTS,FIELD,RATE
from shot_design import camera_path
CURVE=actor.OUT/"stride.json"
CAPTURE=DATA/"field/run.json"

SURFACE=DATA/"gait_surface.npz"

def jersey(body,rig):
    d=np.load(SURFACE)
    if str(d["source"])!=rig["hash"] or str(d["script"])!=sha(ROOT/"scripts/feature_wardrobe.py"):raise ValueError("cloth version")
    mesh=body.data
    uv=field(mesh.uv_layers.active.data,"uv","f4",2)
    face=field(mesh.loops,"vertex_index","i4").ravel()
    err=np.max(np.abs(uv-d["uv"][face]))
    if err>.0001:raise ValueError(("cloth UV",err))
    layer=mesh.attributes.new("Jersey",type="FLOAT",domain="POINT")
    layer.data.foreach_set("value",d["cloth"])
    tree=body.active_material.node_tree
    bsdf=next(n for n in tree.nodes if n.type=="BSDF_PRINCIPLED")
    color=bsdf.inputs["Base Color"]
    source=color.links[0].from_socket
    mask=tree.nodes.new("ShaderNodeAttribute")
    mask.attribute_name=layer.name
    coat=tree.nodes.new("ShaderNodeMixRGB")
    coat.blend_type="MULTIPLY"
    coat.inputs[2].default_value=(3.24,.197,.241,1.)
    tree.links.new(mask.outputs["Fac"],coat.inputs[0])
    tree.links.new(source,coat.inputs[1])
    tree.links.new(coat.outputs[0],color)
    fill=tree.nodes.new("ShaderNodeMixRGB")
    fill.blend_type="MULTIPLY"
    fill.inputs[0].default_value=1.
    fill.inputs[2].default_value=(1.51,1.57,1.66,1.)
    tree.links.new(coat.outputs[0],fill.inputs[1])
    tree.links.new(fill.outputs[0],color)
    print("cloth",float(err),int(np.sum(d["cloth"])),flush=True)

class Shadows:
    def __init__(self,floor):
        tree=floor.active_material.node_tree
        node=tree.nodes.new
        link=tree.links.new
        p=tree.nodes["Principled BSDF"]
        p.inputs["Metallic"].default_value=.015
        p.inputs["Roughness"].default_value=.615
        p.inputs["Coat Weight"].default_value=.002
        p.inputs["Specular IOR Level"].default_value=.061
        coord=next(n for n in tree.nodes if n.type=="TEX_COORD").outputs["Object"]
        darkness=None
        self.slots={}
        for name in ("soleL","soleR","stride","wheelL","wheelR","chassis"):
            d=node("ShaderNodeVectorMath")
            d.operation="SUBTRACT"
            link(coord,d.inputs[0])
            uv=node("ShaderNodeVectorMath")
            uv.operation="MULTIPLY"
            link(d.outputs[0],uv.inputs[0])
            mag=node("ShaderNodeVectorMath")
            mag.operation="DOT_PRODUCT"
            for j in (0,1):link(uv.outputs[0],mag.inputs[j])
            attenuation=node("ShaderNodeMath")
            attenuation.operation="MULTIPLY"
            link(mag.outputs["Value"],attenuation.inputs[0])
            attenuation.inputs[1].default_value=-1.
            shape=node("ShaderNodeMath")
            shape.operation="EXPONENT"
            link(attenuation.outputs[0],shape.inputs[0])
            strength=node("ShaderNodeMath")
            strength.operation="MULTIPLY"
            link(shape.outputs[0],strength.inputs[0])
            self.slots[name]=(d.inputs[1],uv.inputs[1],strength.inputs[1])
            if darkness is None:darkness=strength.outputs[0]
            else:
                blend=node("ShaderNodeMath")
                blend.operation="MAXIMUM"
                link(darkness,blend.inputs[0])
                link(strength.outputs[0],blend.inputs[1])
                darkness=blend.outputs[0]
        inv=node("ShaderNodeMath")
        inv.operation="SUBTRACT"
        inv.inputs[0].default_value=1.
        link(darkness,inv.inputs[1])
        mul=node("ShaderNodeVectorMath")
        mul.operation="SCALE"
        mul.inputs[0].default_value=(.037,.046,.058)
        link(inv.outputs[0],mul.inputs["Scale"])
        link(mul.outputs[0],p.inputs["Base Color"])
        self.set("chassis",.018,0.,.103,.089,.45)
        for side,k in [(1,"wheelL"),(-1,"wheelR")]:
            self.set(k,0.,side*.0966,.017,.012,.94)
    def set(self,name,x,y,rx,ry,strength):
        ref,uv,s=self.slots[name]
        ref.default_value=(x*1000.*U,y*1000.*U,0.)
        uv.default_value=(1./(rx*1000.*U),1./(ry*1000.*U),0.)
        s.default_value=strength
    def position(self,s):
        for name,(x,y,z) in s.items():
            self.set("sole"+name,x,y,.149+z*.31,.056+z*.37,.89*math.exp(-max(z,0.)/.132))
        x,y,_=np.mean(list(s.values()),axis=0)
        self.set("stride",x,y,.56,.206,.31)

def soles(rig,points):
    result={}
    for name in ("Left","Right"):
        a,b=[np.array(rig.matrix_world@rig.pose.bones[name+n].head)/(1000.*U) for n in ("Foot","ToeBase")]
        center=(a+b)*.5
        sole=points[np.max(np.abs(points-center),axis=1)<.182]
        z=float(sole[:,2].min())
        tip=sole[sole[:,2]<z+.022].mean(0)
        x,y=.54*tip[:2]+.46*center[:2]
        result[name[0]]=[float(x),float(y),max(0.,z)]
    return result

class Performer:
    def __init__(self,sc):
        self.sc=sc
        self.gait=get(CURVE)
        self.timing=get(CAPTURE)["acoustics"]
        unit=sc.unit_settings.scale_length
        sc.unit_settings.scale_length=1.
        prior=set(bpy.data.objects)
        self.rig,self.body=actor.read(sc)
        for o in bpy.data.objects:
            if o not in prior and o.type=="MESH" and o!=self.body:o.hide_render=True
        jersey(self.body,self.rig)
        self.cels=channels(sc,self.rig)
        self.axes=list(self.rig.pose.bones)
        sc.unit_settings.scale_length=unit
        if self.rig["hash"]!=self.gait["mesh"] or len(self.cels)!=16:raise ValueError("skeleton")
        if max(abs(s-t) for s,t in zip(self.gait["contacts"],self.timing["emitted_s"]))>.0002:raise ValueError("retime feet")
        self.anchor=bpy.data.objects.new("Runner   /   Metres",None)
        sc.collection.objects.link(self.anchor)
        if self.rig.parent:raise ValueError("extra rig root")
        self.rig.parent=self.anchor
        self.anchor.scale=[U*1000.]*3
        self.anchor.rotation_euler.z=-math.pi*.5
        self.pattern=self.gait["motion"]
        self.keys=np.array([r["t"] for r in self.pattern])
        self.loop=self.keys[-1]-self.keys[0]
        self.rate=self.timing["velocity_m_s"]
        self.ground=0.
        self.last=None
        self.counters={}
    def tick(self,t):
        n=math.floor((t-self.keys[0])/self.loop)
        local=t-n*self.loop
        j=min(len(self.keys)-2,max(0,int(np.searchsorted(self.keys,local))-1))
        a=(local-self.keys[j])/(self.keys[j+1]-self.keys[j])
        p,q=self.pattern[j:j+2]
        x,y,z=(1.-a)*np.array(p["position"])+a*np.array(q["position"])
        ang=p["phase"]+a*math.remainder(q["phase"]-p["phase"],len(self.cels))
        phase=math.floor(ang)
        for joint,c,d in zip(self.axes,self.cels[phase%len(self.cels)],self.cels[(phase+1)%len(self.cels)]):
            joint.matrix_basis=c.lerp(d,ang-phase)
        self.rig.location=(x,y-self.rate*n*self.loop,z)
        self.anchor.location=Vector((13.25064,-.926+.049*t,0.))*U*1000.
        self.last=[t,float(x),float(y-self.rate*n*self.loop),float(z),float(ang)]
        return (1.-a)*p["lift"]+a*q["lift"]
    def controls(self,rows):
        for row in rows:
            base=self.tick(row["moment"])
            bpy.context.view_layer.update()
            pts=actor.surface(self.body)/(U*1000.)
            adjust=base-float(pts[:,2].min())
            self.rig.location.z+=adjust
            bpy.context.view_layer.update()
            pts=actor.surface(self.body)/(U*1000.)
            if abs(pts[:,2].min()-base)>.00015:raise ValueError("contact")
            edge=pts[pts[:,2]<base+.002]
            state=dict(soles=soles(self.rig,pts),shift=float(adjust),ground=float(pts[:,2].min()),top=float(pts[:,2].max()),foot=list(edge.mean(0)),anchor=self.last)
            if abs(state["top"]-1.78)>.25 or abs(np.median(pts[:,0])-13.25064+self.rate*row["moment"])>.5:raise ValueError(("scale",state))
            self.counters[row["group"],row["local"]]=state
        print("runner",len(rows),min(d["ground"] for d in self.counters.values()),max(abs(d["shift"]) for d in self.counters.values()),flush=True)
    def apply(self,row):
        state=self.counters[row["group"],row["local"]]
        self.tick(row["moment"])
        self.rig.location.z+=state["shift"]
        return state

def V(a,b,h,u,v,t,lens):
    return View(a,b,t,h,u,v,lens)
def direction(name,f):
    p=f/(SHOTS[name].frames-1)
    if name=="scale":
        t=4.285+p*.47
        lens0=V(93.,1.6,2030.,1365.,516.,(0.,0.,884.),44.)
        lens1=V(84.,2.,1950.,1370.,519.,(0.,0.,820.),48.)
        lens2=V(57.,7.,427.,1272.,538.,(0.,0.,146.),44.)
        v=camera_path(f,[(0,lens0),(23,lens1),(41,lens2)])
        height=(.414-.095*ease(f,22.,41.))*v.height_mm
        v=View(v.az,v.elevation,(0.,0.,height),v.height_mm,v.u,v.v,v.lens)
        angle=-.105175636-ease(p,.05,.95)*.45
    else:
        t=(f+SHOTS[name].start-FIELD)/RATE
        v=camera_path(f,[
            (0,V(146.,1.4,508.,1435.,680.,(0.,0.,125.),30.)),
            (20,V(139.,2.,497.,1399.,656.,(0.,0.,125.),32.)),
            (35,V(119.,3.,510.,1301.,635.,(0.,0.,125.),33.)),
            (41,V(91.,5.,405.,1260.,581.,(0.,0.,122.),39.))])
        angle=math.atan2(-.926+.049*t,13.25064-2.74*t)
    return dict(moment=t,group=name,local=f,head=angle,view=v.__dict__)

def lights(sc,floor):
    for v in floor.data.vertices:v.co*=8.
    for n in floor.active_material.node_tree.nodes:
        if n.type=="MAP_RANGE" and n.inputs["From Max"].default_value>2.:
            n.inputs["From Min"].default_value=29.
            n.inputs["From Max"].default_value=75.
    sc.camera.data.clip_end=350.
    for light in sc.objects:
        if light.type!="LIGHT":continue
        key=light.name.split()[0]
        z={"Rim":5.9,"Top":6.3,"Key":1.1,"Fill":1.23}[key]
        light.location=Vector((0.,0.,1.14))+(light.location-Vector((0.,0.,1.14)))*z
        if key in ("Rim","Top"):
            light.location+=Vector((7.,-6.,7.))
            light.rotation_euler=(Vector((7.,-6.,8.))-light.location).to_track_quat("-Z","Y").to_euler()
        light.data.energy*=z*z*(.73 if key=="Top" else .89)
        if key in ("Key","Fill"):light.data.specular_factor*=.63
        light.data.size*=z
        light.data.size_y*=z
        if key=="Fill":
            light.data.size_y*=.76
            light.location.z=max(light.location.z,light.data.size_y*.59+.33)
            light.rotation_euler=(Vector((0.,0.,1.13))-light.location).to_track_quat("-Z","Y").to_euler()

def render_people(a):
    data=get(DATA/"road.json")
    bench=data["shots"]["dash"]["sequence"][0]
    with_actor={k:[direction(k,j) for j in range(SHOTS[k].frames)] for k in ("scale","step")}
    shots=selections(a,with_actor)
    sc,assets,parts,rig,pose=read()
    ground=prepare(sc,a)
    lights(sc,ground)
    pilot=Walker(sc,assets,parts,"standard")
    pilot.pose(bench)
    shadow=Shadows(ground)
    player=Performer(sc)
    player.controls(shots)
    def take(row,dt):
        lens(sc,View(**row["view"]))
        pilot.pose(dict(bench,head=row["head"]))
        state=player.apply(row)
        shadow.position(state['soles'])
    def feedback(row):
        track=player.counters[(row["group"],row["local"])]
        return dict(**pilot.readback(bench),**track,view=row["view"],time=row["moment"],head=row["head"])
    publish(sc,a,shots,[DATA/"road.json",CURVE,CAPTURE,SURFACE,Path(__file__),Path(actor.__file__),ROOT/"blender/track_gait.py",ROOT/"cad/feature_timeline.py"],take,feedback)
if __name__=="__main__":render_people(options())
