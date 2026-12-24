from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from head_studio import *
import clock_roll as film
import axis_bus as bus
import math

RING=["seat01","swivel02","swind01","clock01","pigtail01","yawpcb03","hall02","yw03"]
POST=[
   new(-78.,12.,-4.,0.,50.75,56.,131.),
   new(-122.,16.,-4.,0.,51.2,67.,142.),
   new(-15.,60.,-5.,-1.,32.7,39.,105.),
   new(170.,-38.,-8.,-1.,31.21,37.,108.),
   new(17.,48.,-3.5,-8.03,32.4,17.5,93.),
   new(195.,-44.,-10.,.7,30.6,18.,95.),
   new(-70.,21.,-.2,0.,55.25,26.4,107.),
   new(-31.,48.,0.,0.,53.2,37.,121.),
   new(-36.,35.,-1.,0.,51.4,43.,118.),
   new(13.,66.,0.,0.,49.45,40.,121.),
   new(-100.,21.,-4.,0.,51.,76.,152.),
   new(92.,-48.,0.,0.,57.29,21.5,147.),
   new(92.,-48.,0.,0.,57.29,21.5,147.),
   new(92.,-48.,0.,0.,57.29,21.5,147.),
   new(23.,-27.,0.,-4.,48.5,27.,114.),
   new(-81.,8.,-4.,0.,48.9,46.,170.)]

def place_dynamic(o,r,theta,cache):
    k=r["id"]
    cue=r["motion"]
    if cue=="yaw_spiral":
        tail=k.rsplit("_",1)[-1]
        if "spiral" not in cache:
            a=math.radians(theta)
            d=film.twist(a)
            normal=film.guide("Roll",d)
            normal[-1]=-film.circle(1.,film.EXIT-film.BEND/film.INNER+a,0.)
            cache["spiral"]={"Lanes":film.web(d,normal,-.006,.006,True)[0]}
            for j,lo,hi in [("Base",-.025,-.006),("Seal",.006,.025)]:
                cache["spiral"][j]=film.web(d[:,[0,-1]],normal[:,[0,-1]],lo,hi,False)[0]
        pts=cache["spiral"][tail]
    elif cue=="yaw_pigtail":
        guide=bus.guides(int("Return" in k),"Swing",math.radians(theta))
        inner,outer=(bus.RC,bus.R) if "Skin" in k else (0.,bus.RC)
        pts=bus.tube(guide,inner,outer)[0]
    else:raise ValueError(cue)
    if len(pts)!=len(o.data.vertices):raise ValueError((k,len(pts),len(o.data.vertices)))
    o.data.vertices.foreach_set("co",(pts*U).ravel().astype(np.float32))
    o.data.update()

def polyimide(o,r):
    m,p=tint(o,(.243,.065,.017),.34,.32)
    m.name="Adhesiveless PI   /   "+o.name
    p.inputs["Coat Weight"].default_value=.147
    p.inputs["Coat Roughness"].default_value=.28
    tag=r["detail"]["span"]
    if tag=="Roll":col=film.cols(tag)[[0,-1]]
    else:col=film.cols(tag)
    idx=np.empty(len(o.data.loops),np.int32)
    o.data.loops.foreach_get("vertex_index",idx)
    u=col[(idx//2)%len(col)]/film.P
    xy=np.column_stack([u,np.zeros_like(u,dtype=float)]).astype("float32")
    uv=o.data.uv_layers.new(name="Flex trace")
    uv.data.foreach_set("uv",xy.ravel())
    nodes=m.node_tree.nodes
    wire=m.node_tree.links.new
    coord=nodes.new("ShaderNodeTexCoord")
    split=nodes.new("ShaderNodeSeparateXYZ")
    wire(coord.outputs["UV"],split.inputs[0])
    def fn(op,s,t):
        x=nodes.new("ShaderNodeMath")
        x.operation=op
        wire(s,x.inputs[0])
        x.inputs[1].default_value=t
        return x.outputs[0]
    wave=fn("COSINE",fn("MULTIPLY",split.outputs[0],math.tau),0.)
    scale=nodes.new("ShaderNodeMapRange")
    scale.inputs["From Min"].default_value=.181
    scale.inputs["From Max"].default_value=.317
    wire(wave,scale.inputs[0])
    pattern=nodes.new("ShaderNodeMixRGB")
    pattern.inputs[1].default_value=(.29,.091,.021,1.)
    pattern.inputs[2].default_value=(.106,.029,.0048,1.)
    wire(scale.outputs[0],pattern.inputs[0])
    wire(pattern.outputs[0],p.inputs["Base Color"])
    depth=nodes.new("ShaderNodeBump")
    depth.invert=True
    depth.inputs["Strength"].default_value=.263
    depth.inputs["Distance"].default_value=.000025
    wire(scale.outputs[0],depth.inputs["Height"])
    wire(depth.outputs[0],p.inputs["Normal"])

def grade_chip(o,r):
    m,p=personalise(o)
    value=p.inputs["Base Color"]
    if not value.links:return
    tree=m.node_tree
    tone=tree.nodes.new("ShaderNodeHueSaturation")
    tone.inputs["Saturation"].default_value=.811
    tone.inputs["Value"].default_value=.54 if "_Mask_" in r["id"] else .634
    tree.links.new(value.links[0].from_socket,tone.inputs["Color"])
    tree.links.new(tone.outputs["Color"],value)
    p.inputs["Roughness"].default_value=.292 if "_Mask_" in r["id"] else .482

def deck(sc,folder):
    objs=load_heads(sc,RING,folder,lambda k,r:k!="Front_Torso_Shell" and not k.startswith("PDB_JX") and "_Copper_" not in k and not k.endswith("_Vias"))
    for o,r,job,cut,alt in objs:
        name=r["id"]
        if "Roller" in name and not alt and "_Lanes" not in name:
            polyimide(o,r)
        if name.startswith("PCB_") and not alt and ("_Mask_" in name or name.endswith("_Case")):grade_chip(o,r)
        if alt and ("Roller" in name or r["material_key"] in ("WINDING","CU_ED","MAGNET_N52","SILICON_STEEL","PCB_GLASS","PI_ROLL_FILM")):
            p=o.data.materials[-1].node_tree.nodes["Principled BSDF"]
            copper=r["material_key"] in ("WINDING","CU_ED")
            color=(.71,.268,.065) if copper else (.145,.299,.126) if r["material_key"]=="PCB_GLASS" else (.285,.131,.032) if "Roller" in name else (.197,.216,.232)
            p.inputs["Base Color"].default_value=(*color,1.)
            p.inputs["Metallic"].default_value=.819 if copper else .331
    return objs

def portrait(sc,objs,f):
    view=POST[f]
    expose(sc,[],SimpleNamespace(view=view,sub="stack",f=f))
    fill=next(o for o in sc.objects if o.name.startswith("Fill"))
    if view.elevation>0:
        position(fill,(.57,-1.28,1.04),(-.063,0.,.499))
        fill.data.energy=61.
    elif f in (3,5,14):
        position(fill,(-.87,.025,-.482),(-.093,0.,.32))
        fill.data.energy=51.
    sc.view_settings.exposure=-.788 if f not in (3,5) else -.619
    cache={}
    for o,r,job,cut,alt in objs:
        k=r["id"]
        t=r["motion"]
        show=not alt
        if f in (0,6,15):show=cut=="whole" or alt
        if f in (2,3,4,5):show=show and job=="yawpcb03"
        if f==7:show=show and (job in ("swind01","hall02","yw03","clock01","pigtail01") or job=="swivel02" and t=="yaw_stator" and k!="Head_Yaw_Shaft")
        if f==8:show=show and job in ("swind01","swivel02","hall02")
        if f==9:show=show and job=="hall02"
        if f in (10,11,12,13):show=show and job in ("clock01","pigtail01")
        if f==14:show=show and job in ("hall02","swind01","yw03","swivel02") and k not in ("Head_Yaw_Shaft","Head_Yaw_Bond","Head_Yaw_Clamp","Head_Crown")
        o.hide_render=o.hide_viewport=not show
        if not show:continue
        theta=(f-12)*270. if f in (11,12,13) else 0.
        o.matrix_world=Matrix.Rotation(math.radians(theta),4,"Z") if t=="yaw_rotor" else Matrix.Identity(4)
        if not alt and t in ("yaw_spiral","yaw_pigtail") and f in (10,11,12,13):place_dynamic(o,r,theta,cache)
    return view

def render(a):
    sc=setup_head(a.width,a.samples)
    if a.cycles:
        sc.render.engine="CYCLES"
        sc.cycles.denoiser="OPENIMAGEDENOISE"
        sc.cycles.use_denoising=True
        sc.cycles.denoising_use_gpu=False
    src=WORK/a.job
    dest=src/a.folder
    dest.mkdir(parents=True,exist_ok=True)
    start=time.time()
    objs=deck(sc,src)
    for f in (a.keys or range(len(POST))):
        portrait(sc,objs,f)
        sc.render.filepath=str(dest/f"{f:04}.png")
        bpy.ops.render.render(write_still=True)
        print("done",f,round(time.time()-start,2),flush=True)

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--job",default="neckcut01")
    p.add_argument("--folder",default="proof")
    p.add_argument("--trace",dest="cycles",action="store_true")
    p.add_argument("--keys",type=int,nargs="*")
    p.add_argument("--width",type=int,default=1536)
    p.add_argument("--samples",type=int,default=14)
    render(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
