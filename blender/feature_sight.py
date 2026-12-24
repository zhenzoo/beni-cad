from pathlib import Path
import math,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from feature_macro import *
import prime_studio
SOURCE=DATA/"plate"
EVIDENCE=SOURCE/"plates.json"
HEAD="Head_Prime_Glass_7"
CARD="PCB_Sensor_U1_Pixel"
def design(name,f,n):
    p=f/(n-1.)
    aperture=0.
    beam=0.
    angle=0.
    section=False
    if name=="follow":
        v=curve(f,(0,(-138.,7.,18.,0.,151.,405.,51.,766.,490.)),
                    (26,(-139.,7.,18.,0.,151.,394.,52.,760.,490.)),
                    (47,(-142.,7.,14.,0.,148.,375.,54.,763.,488.)))
        angle=-.459+.317*ease(f,0.,41.)
    elif name=="window":
        v=curve(f,(0,(-21.,7.,54.,-7.,178.,94.,83.,1211.)),
                    (23,(-9.,1.,68.,.1,176.65,23.,116.,1188.)),
                    (33,(-6.,0.,69.,0.,176.65,18.,113.,1180.)))
        angle=-.142*(1.-ease(f,0.,20.))
    elif name=="glass":
        v=curve(f,(0,(-17.,8.,62.,0.,176.65,22.,128.,1177.)),
                    (17,(-62.,13.,72.,0.,176.65,37.,107.,1209.)),
                    (26,(-68.,9.,73.,0.,176.65,37.,107.,1209.)),
                    (37,(-90.,0.,62.3,0.,176.65,17.9,205.,1190.)),
                    (51,(-90.,0.,62.,0.,176.65,16.9,209.,1186.)))
        aperture=ease(f,1.,19.)-ease(f,24.,36.)
        section=f>=36
        beam=ease(f,36.,50.)
    elif name=="silicon":
        v=curve(f,(0,(-90.,0.,62.,0.,176.65,16.9,209.,1186.)),
                    (9,(-90.,0.,60.9,0.,176.65,16.27,203.,1181.)),
                    (10,(-32.,11.,54.12,0.,176.65,20.6,101.,1196.)),
                    (29,(-5.,3.,54.12,0.,176.65,11.9,80.,1226.)),
                    (39,(-1.,1.,54.12,0.,176.65,11.26,87.,1229.)))
        beam=1.-ease(f,6.,10.)
        section=f<10
    elif name=="depth":
        v=curve(f,(0,(-10.,7.,71.,0.,92.,83.,87.,1210.)),
                    (15,(-3.,0.,70.,0.,92.,75.,91.,1210.)),
                    (25,(6.,-4.,66.,0.,87.,69.,98.,1201.)),
                    (47,(44.,-29.,62.,0.,86.,71.5,102.,1187.,576.)))
    else:raise ValueError(name)
    return dict(view=v.__dict__,spread=aperture,beam=beam,head=angle,section=section)

class Film:
    def __init__(self,seq,shots):
        d=get(EVIDENCE)
        if d["draw"]!=sha(ROOT/"scripts/feature_optics.py") or d["timeline"]!=sha(ROOT/"cad/feature_timeline.py"):raise ValueError("image chain")
        self.cache={}
        self.table={r["frame"]:r for r in d["plates"]}
        for r in shots:
            if r["group"] in ("follow","window","silicon"):self.get(r)
        self.objects={}
        self.seq=seq
        self.control={}
        self.groups={x["group"] for x in shots}
        self.eyes={}
        if "follow" in self.groups:self.panel("follow",355.,199.6875,8.,-.98)
        if "silicon" in self.groups:
            self.panel("silicon",9.806,5.5159,.009,1.)
            self.objects["silicon"].location=(self.seq.anchor(CARD)+Vector((.014,0.,0.)))*U
        if "window" in self.groups:self.bounce()
        self.beams=[]
        if self.groups&{"glass","silicon"}:self.light(d)
    def get(self,row):
        frame=SHOTS[row["group"]].start+row["local"]-SHOTS["follow"].start
        if frame not in self.cache:
            meta=self.table[frame]
            p=SOURCE/meta["file"]
            if sha(p)!=meta["sha"] or bool(meta["sensor"])!=(row["group"]=="silicon"):raise ValueError("media source")
            self.cache[frame]=bpy.data.images.load(str(p),check_existing=True)
        return self.cache[frame]
    def panel(self,name,w,h,r,sign):
        m=bpy.data.meshes.new("Image • "+name)
        verts=[]
        coord=[]
        for q in range(4):
            u0=w*.5-r if q in (0,3) else -w*.5+r
            v0=h*.5-r if q in (0,1) else -h*.5+r
            for i in range(7):
                theta=(q+i/6.)*math.pi*.5
                a=u0+r*math.cos(theta)
                b=v0+r*math.sin(theta)
                verts.append([0.,a*U*(1. if sign>0 else -1.),b*U])
                coord.append([a/w+.5,b/h+.5])
        m.from_pydata(verts,[],[list(range(len(verts)))])
        m.update()
        uv=m.uv_layers.new(name="Picture")
        for loop in m.loops:uv.data[loop.index].uv=coord[loop.vertex_index]
        o=bpy.data.objects.new(m.name,m)
        self.seq.sc.collection.objects.link(o)
        mat=bpy.data.materials.new(m.name)
        mat.use_nodes=True
        tree=mat.node_tree
        light=tree.nodes.new("ShaderNodeEmission")
        light.inputs["Strength"].default_value=1.29 if name=="follow" else 1.46
        media=tree.nodes.new("ShaderNodeTexImage")
        media.extension="EXTEND"
        tree.links.new(media.outputs["Color"],light.inputs["Color"])
        tree.links.new(light.outputs[0],tree.nodes["Material Output"].inputs["Surface"])
        m.materials.append(mat)
        self.objects[name]=o
        self.control[name]=media
        o.hide_render=True
        if hasattr(o,"visible_shadow"):o.visible_shadow=False
    def bounce(self):
        o=self.seq.assets[HEAD]
        m=o.data.materials[0].copy()
        o.data.materials[0]=m
        tree=m.node_tree
        node=tree.nodes.new
        link=tree.links.new
        heat=node("ShaderNodeEmission")
        heat.inputs["Strength"].default_value=.755
        normal=node("ShaderNodeTexCoord")
        xyz=node("ShaderNodeSeparateXYZ")
        link(normal.outputs["Generated"],xyz.inputs[0])
        uv=node("ShaderNodeCombineXYZ")
        for i,s in enumerate((1,2)):
            op=node("ShaderNodeMath")
            op.operation="MULTIPLY_ADD"
            link(xyz.outputs[s],op.inputs[0])
            op.inputs[1].default_value=-.94 if not i else 1.64
            op.inputs[2].default_value=.97 if not i else -.32
            link(op.outputs[0],uv.inputs[i])
        pic=node("ShaderNodeTexImage")
        pic.extension="CLIP"
        link(uv.outputs[0],pic.inputs[0])
        link(pic.outputs["Color"],heat.inputs["Color"])
        out=tree.nodes["Material Output"].inputs["Surface"]
        add=node("ShaderNodeAddShader")
        link(out.links[0].from_socket,add.inputs[0])
        link(heat.outputs[0],add.inputs[1])
        link(add.outputs[0],out)
        self.control["window"]=pic
        self.reflect=heat
    def light(self,proof):
        if proof["form"]!=sha(actor_lens()):raise ValueError("optical audit")
        tint={}
        for r in proof["rays"]:
            owner=r["field"]==0.
            if owner not in tint:
                mat=bpy.data.materials.new("Lens • "+("axial" if owner else "field"))
                mat.use_nodes=True
                tree=mat.node_tree
                glow=tree.nodes.new("ShaderNodeEmission")
                glow.inputs["Strength"].default_value=4.61 if owner else 2.34
                glow.inputs["Color"].default_value=(.76,.91,1.,1.) if owner else (1.,.873,.701,1.)
                tree.links.new(glow.outputs[0],tree.nodes["Material Output"].inputs["Surface"])
                tint[owner]=mat
            pts=np.array(r["coordinates"])
            off=self.seq.anchor(CARD)-Vector((pts[-1,0],0.,0.))
            off.y=-.038
            curve=bpy.data.curves.new("Principal ray","CURVE")
            curve.dimensions="3D"
            curve.bevel_depth=(.0145 if r["pupil"]==0. else .0105)*U
            curve.bevel_resolution=2
            curve.resolution_u=1
            spline=curve.splines.new("POLY")
            spline.points.add(len(pts)-1)
            for i,pt in enumerate(pts):spline.points[i].co=(*(U*(Vector(pt)+off)),1.)
            q=bpy.data.objects.new("Image ray",curve)
            if abs(r["side"])!=1.:raise ValueError("ray orientation")
            curve.materials.append(tint[owner])
            self.seq.sc.collection.objects.link(q)
            q.hide_render=True
            self.beams.append(q)
    def show(self,row):
        k=row["group"]
        for name,o in self.objects.items():o.hide_render=k!=name or row["section"]
        if k in self.control:self.control[k].image=self.get(row)
        if k=="follow":
            screen=self.objects[k]
            radial=-.365+.218*ease(row["local"],1,36)
            screen.location=Vector((14.+371.*math.cos(radial),371.*math.sin(radial),180.))*U
            screen.rotation_euler.z=radial
        if "window" in self.groups:
            self.reflect.inputs["Strength"].default_value=(.23+.26*ease(row["local"],6.,25.)) if k=="window" else 0.
        for o in self.beams:
            o.hide_render=row["beam"]<.0001
            o.data.bevel_factor_end=row["beam"]
def actor_lens():
    from engineering_paths import archive
    return archive()/"lens05/rays.npz"

def render_scene(a):
    shots=batch(a,design)
    stage=Stage(a)
    film=Film(stage,shots)
    body=stage.visible_body()
    covered=stage.include("Head_Prime_","PCB_Sensor_")-stage.include("Head_Prime_M14_")
    sensor=stage.include("PCB_Sensor_")
    glass={k for k in covered if k.startswith("PCB_Sensor") or prime_studio.lens_offset(k,stage.parts[k])>0.}
    depth=stage.include("Stereo_","PCB_EyeCam","PCB_Pair_")
    stereo={k for k in depth if "Bridge_Screw" not in k}
    if film.groups&{"glass","silicon"}:
        mid=stage.clip("mid")
        covered&=mid
    stage.free(covered|body|glass|stereo)
    eye={k:head_yaw(stage.parts[k]["document"],stage.parts[k]) for k in body}
    ref=stage.ref
    center=tuple(stage.anchor(CARD)[i] if i in (1,2) else stage.anchor("Head_Yaw_Rim")[0] for i in range(3))
    current=""
    def draw(row,dt):
        nonlocal current
        name=row["group"]
        idx=row["local"]
        if current!=name:
            stage.floor.hide_render=name!="follow"
            stage.lighting()
            if name in ("glass","silicon"):
                stage.box("Fill",(-6.,-102.,235.),(60.,0.,176.65),29.,98.,38.)
                stage.box("Rim",(163.,102.,229.),(63.,0.,176.65),57.,152.,38.)
                stage.sc.view_settings.exposure=-.542
            if name=="depth":
                stage.box("Fill",(98.,-132.,151.),(60.,0.,87.),34.,126.,54.)
            current=name
        if name in ("follow","window"):
            stage.set(body)
            rot={}
            for k,amount in eye.items():
                if amount:
                    if amount not in rot:rot[amount]=pivot(center,row["head"]*amount)
                    stage.assets[k].matrix_world=rot[amount]@ref[k]
        elif name in ("glass","silicon"):
            if row["section"]:stage.set(covered,"mid")
            else:stage.set(glass if name=="glass" else sensor)
            for k in stage.visible:
                t=prime_studio.lens_offset(k,stage.parts[k]) if k in glass else 0.
                stage.assets[k].matrix_world=translate(row["spread"]*t*.8,0.,0.)@ref[k]
        elif name=="depth":
            if idx>=19:
                stage.box("Rim",(116.,64.,117.),(63.,0.,88.),18.,64.,11.)
                stage.box("Key",(157.,-39.,73.),(64.,0.,86.),31.,93.,35.)
                stage.box("Top",(40.,5.,12.),(60.,0.,83.),13.,86.,49.)
                for bar in stage.bars.values():bar.data.specular_factor=.213
                stage.sc.view_settings.exposure=-.433
            stage.set(body if idx<19 else stereo)
            for k in stage.visible:stage.assets[k].matrix_world=ref[k]
        else:raise ValueError(name)
        film.show(row)
        extra=dict(angle=row["head"],ray=row["beam"],section=row["section"],spread=row["spread"])
        if name in film.control:extra["plate"]=film.get(row).name
        stage.stamp(row,View(**row["view"]),extra)
    stage.start(shots,[EVIDENCE,Path(__file__),Path(prime_studio.__file__)],draw)

if __name__=="__main__":render_scene(options())
