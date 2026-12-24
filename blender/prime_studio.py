from pathlib import Path
import sys,json,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from neck_studio import *

BUNDLE=[
    new(-14.,13.,13.,0.,78.5,94.,122.),
    new(-12.,3.5,54.,0.,68.75,20.61,132.),
    new(-90.,0.,49.02,0.,68.75,18.63,221.),
    new(-55.,12.,60.31,0.,68.75,35.14,122.),
    new(-15.,17.5,39.8,0.,68.75,25.51,125.),
    new(-9.,54.,-11.5,.32,71.2,18.75,127.),
    new(15.,46.,-7.24,1.38,87.47,28.54,112.),
    new(-90.,0.,49.51,0.,68.75,16.16,226.),
    new(0.,0.,40.461,0.,68.75,12.11,123.),
    new(-89.,1.5,49.78,0.,68.75,15.37,134.),
    new(-58.,39.,2.4,-1.1,73.,81.8,118.),
    new(10.,59.,-14.,-2.,69.8,70.,116.),
    new(8.,61.,-.4,1.54,86.,65.11,119.),
    new(-22.,9.,54.,0.,68.75,34.64,127.),
    new(-64.,12.,66.1,0.,68.75,37.4,124.)]
def coat(o,r,alt):
    if alt:
        m=o.data.materials[-1]
        p=m.node_tree.nodes["Principled BSDF"]
        c=(.051,.248,.217) if r["id"].endswith("_IR") else (.034,.102,.195) if r["detail"]["index"]%2 else (.016,.061,.127)
        p.inputs["Base Color"].default_value=(*c,1.)
        p.inputs["Metallic"].default_value=.377
        p.inputs["Roughness"].default_value=.21
        p.inputs["Emission Color"].default_value=(*c,1.)
        p.inputs["Emission Strength"].default_value=.301
        p.inputs["Specular IOR Level"].default_value=.096
        p.inputs["Coat Weight"].default_value=.042
    else:
        m,p=personalise(o)
        p.inputs["IOR"].default_value=float(r["detail"].get("ior",1.5168))
        p.inputs["Roughness"].default_value=.041
        p.inputs["Specular IOR Level"].default_value=.191
        p.inputs["Coat IOR"].default_value=1.36
        p.inputs["Coat Roughness"].default_value=.048
        p.inputs["Coat Tint"].default_value=(.32,.514,.77,1.)
        p.inputs["Metallic"].default_value=.042
        if "Thin Film Thickness" in p.inputs:
            p.inputs["Thin Film Thickness"].default_value=108.
            p.inputs["Thin Film IOR"].default_value=1.31
        m.name="AR / "+r["id"]
        p.inputs["Transmission Weight"].default_value=.918
        p.inputs["Coat Weight"].default_value=.067
        flat=p.inputs["Base Color"]
        for edge in list(flat.links):m.node_tree.links.remove(edge)
        flat.default_value=(.902,.952,.989,1.) if not r["id"].endswith("_IR") else (.346,.66,.814,1.)
        if "Glass" in r["id"]:
            nvert=len(o.data.vertices)
            v=np.empty(nvert*3,dtype=np.float32)
            o.data.vertices.foreach_get("co",v)
            radius=np.linalg.norm(v.reshape(-1,3)[:,1:]/U-[0.,68.75],axis=1)
            indices=np.empty(len(o.data.loops),dtype=np.int32)
            o.data.loops.foreach_get("vertex_index",indices)
            bore=r["detail"]["dimension"]
            mask=np.min(radius[indices.reshape(-1,3)],axis=1)>max(bore["ClearRadius"],bore.get("OuterClearRadius",0.))-.0003
            ring=m.copy()
            black=ring.node_tree.nodes["Principled BSDF"]
            black.inputs["Transmission Weight"].default_value=.0
            black.inputs["Roughness"].default_value=.316
            black.inputs["Base Color"].default_value=(.003,.005,.008,1.)
            black.inputs["Metallic"].default_value=.173
            o.data.materials.append(ring)
            o.data.polygons.foreach_set("material_index",mask.astype(np.int32))
def cmos(o):
    m,p=tint(o,(.031,.069,.082),.181,.342)
    p.inputs["Coat Weight"].default_value=.33
    p.inputs["Coat IOR"].default_value=1.457
    p.inputs["Coat Tint"].default_value=(.373,.623,.728,1.)
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    tex=n.new("ShaderNodeTexImage")
    tex.image=bpy.data.images.load(str(WORK/"glass01"/"field32799.png"),check_existing=True)
    tex.extension="CLIP"
    sp=n.new("ShaderNodeSeparateXYZ")
    g=n.new("ShaderNodeTexCoord")
    link(g.outputs["Generated"],sp.inputs[0])
    a=n.new("ShaderNodeCombineXYZ")
    for i,z in enumerate((1.,4./3.)):
        t=n.new("ShaderNodeMath")
        t.operation="MULTIPLY_ADD"
        link(sp.outputs[i+1],t.inputs[0])
        t.inputs[1].default_value=-z
        t.inputs[2].default_value=.5+.5*z
        link(t.outputs[0],a.inputs[i])
    link(a.outputs[0],tex.inputs[0])
    link(tex.outputs["Color"],p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value=0.
    return p

def trace_points(source):
    data=np.load(source/"rays.npz")
    count=data["t"].size
    index=[]
    for t in [0.,.181818,.363636,.545455]:
        for p in [0.,.579,-.579]:
            d=(data["t"]-t)**2+(data["p"]-p)**2+data["q"]**2
            i=int(np.argmin(d))
            if not data["admit"][i] or d[i]>.00001:raise ValueError((t,p,i))
            for flip in ([1.] if t==0. else [1.,-1.]):
                points=data["path"][i].copy()
                points[:,2]=68.75+points[:,1]*flip
                points[:,1]=-.024
                step=points[-1]-points[-2]
                points[-1]+=1.5*step
                index.append((t,p,points))
    return index

def make_light(sc,source):
    entries=trace_points(source)
    rays=[]
    for field,cole,points in entries:
        data=bpy.data.curves.new("Image ray","CURVE")
        data.dimensions="3D"
        data.bevel_depth=(.0169 if cole==0. else .0091)*U
        data.bevel_resolution=2
        data.resolution_u=1
        line=data.splines.new("POLY")
        line.points.add(len(points)-1)
        for x,q in zip(line.points,points[::-1]):
            x.co=(*[v*U for v in q],1.)
        ob=bpy.data.objects.new(f"F {field:0.3f} / {cole:+.3f}",data)
        col=bpy.data.materials.new("D / clear")
        col.use_nodes=True
        e=col.node_tree.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value=(1.,.826,.54,1.) if field else (.641,.861,1.,1.)
        e.inputs["Strength"].default_value=5.35 if cole==0. else 3.41
        col.node_tree.links.new(e.outputs[0],col.node_tree.nodes["Material Output"].inputs["Surface"])
        data.materials.append(col)
        sc.collection.objects.link(ob)
        rays.append((ob,field,cole))
    return rays

def include(k,r):
    if k.startswith(("PCB_Eye","PCB_UWB","PCB_Mic","Head_Flex_Light","Head_Flex_Ranging","Head_Flex_Mic")):return False
    return "_Copper_" not in k and not k.endswith("_Vias")

def gallery(sc,job):
    folder=WORK/job
    groups=[job,"nest02","cap02","visor01"]
    records=load_heads(sc,groups,folder,include)
    sensor=None
    for o,r,name,cut,alt in records:
        k=r["id"]
        if k.startswith("Head_Prime_Glass_") or k=="Head_Prime_IR":coat(o,r,alt)
        if k=="PCB_Sensor_U1_Pixel" and not alt:sensor=cmos(o)
        if k.startswith("PCB_") and not alt and ("_Mask_" in k or k.endswith("_Case")):grade_chip(o,r)
        if alt and k.startswith("PCB_Sensor_U1_"):
            p=o.data.materials[-1].node_tree.nodes["Principled BSDF"]
            p.inputs["Base Color"].default_value=(.312,.331,.365,1.)
    return records,sensor,make_light(sc,folder)

def lens_offset(k,r):
    if k.startswith("Head_Prime_Glass_"):return (r["detail"]["index"]+1)*4.06+1.11
    if k=="Head_Prime_IR":return 1.58
    if k=="Head_Prime_Iris":return 23.74
    return 0.

def product(sc,group,job,f):
    objs,sensor,lights=group
    view=BUNDLE[f]
    expose(sc,[],SimpleNamespace(f=f,view=view,sub="stack"))
    fill=next(o for o in sc.objects if o.name.startswith("Fill"))
    position(fill,(.553,-1.37,1.24),(.472,0.,.69))
    fill.data.size=.606
    fill.data.size_y=1.41
    fill.data.energy=54.
    sc.view_settings.exposure=-.686
    if f in [0,1,4,8,13]:
        position(fill,(1.621,.73,.855),(.549,0.,.684))
        fill.data.size=.197
        fill.data.size_y=.46
        fill.data.energy=28.
        sc.view_settings.exposure=-.896
    if f in [5,6,10,11,12]:
        position(fill,(.28,1.04,1.36),(-.124,0.,.783))
        fill.data.energy=54.
        sc.view_settings.exposure=-.856
    if f in [2,7,9]:
        position(fill,(1.78,-.94,1.426),(.48,0.,.689))
        fill.data.energy=14.
        sc.view_settings.exposure=-1.186
    if f in (3,14):
        position(fill,(-.04,.91,.815),(.611,0.,.582))
        fill.data.energy=76.
        fill.data.size=.316
        sc.view_settings.exposure=-.442
    sensor.inputs["Emission Strength"].default_value=2.19 if f==8 else .0
    for o,t,p in lights:
        o.hide_render=o.hide_viewport=not (f==7 and t<.4 or f==9 and (t>.44 or t==0.))
    for o,r,name,cut,alt in objs:
        k=r["id"]
        state=not alt
        translate=0.
        if f in [0,1,13]:state=state and name in (job,"cap02","visor01")
        if f in [2,7,9]:state=(cut=="whole" or alt) and (name==job or k.startswith("PCB_Sensor"))
        if f in [3,14]:
            translate=lens_offset(k,r)
            state=state and ((k.startswith("PCB_Sensor") and f==3) or translate>0.)
        if f in [4,8]:state=state and k.startswith("PCB_Sensor")
        if f in [5,11]:state=state and k.startswith("PCB_ISP")
        if f in [6,12]:state=state and k.startswith("PCB_CPU")
        if f==10:state=state and (name==job or k.startswith(("PCB_ISP","PCB_Sensor","PCB_CPU","Head_Flex_Image","Head_Flex_Bridge")))
        o.hide_render=o.hide_viewport=not state
        if state:o.matrix_world=Matrix.Translation((U*translate,0.,0.))
    return view

def render(a):
    sc=setup_head(a.width,a.samples)
    if a.trace:
        sc.render.engine="CYCLES"
        sc.cycles.denoiser="OPENIMAGEDENOISE"
        sc.cycles.use_denoising=True
        sc.cycles.denoising_use_gpu=False
        sc.cycles.max_bounces=18
        sc.cycles.transmission_bounces=17
        sc.cycles.caustics_refractive=False
        sc.cycles.caustics_reflective=False
    sc.name="Beni / imaging"
    objects=gallery(sc,a.job)
    path=WORK/a.job/a.folder
    path.mkdir(exist_ok=True)
    t=time.perf_counter()
    for f in a.keys or range(len(BUNDLE)):
        product(sc,objects,a.job,f)
        sc.render.filepath=str(path/f"{f:04}.png")
        bpy.ops.render.render(write_still=True)
        print("done",f,round(time.perf_counter()-t,1),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--job",default="lens05")
    p.add_argument("--folder",default="views")
    p.add_argument("--width",type=int,default=1520)
    p.add_argument("--samples",type=int,default=13)
    p.add_argument("--trace",action="store_true")
    p.add_argument("--keys",type=int,nargs="*")
    render(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
