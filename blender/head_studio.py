from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"blender"),str(ROOT/"cad")]
from card_studio import *
from mathutils import Euler

def eyes(m):
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    gen=n.new("ShaderNodeTexCoord")
    loc=n.new("ShaderNodeVectorMath")
    loc.operation="SUBTRACT"
    loc.inputs[1].default_value=(.5,.5,.518)
    link(gen.outputs["Generated"],loc.inputs[0])
    scale=n.new("ShaderNodeVectorMath")
    scale.operation="MULTIPLY"
    scale.inputs[1].default_value=(.001,1.94,1.97)
    link(loc.outputs[0],scale.inputs[0])
    norm=n.new("ShaderNodeVectorMath")
    norm.operation="LENGTH"
    link(scale.outputs[0],norm.inputs[0])
    fade=n.new("ShaderNodeValToRGB")
    ramp=fade.color_ramp
    ramp.interpolation="B_SPLINE"
    ramp.elements[0].color=(4.21,4.59,5.87,1.)
    ramp.elements[1].color=(.11,.157,.21,1.)
    for f,rgb in [(.28,(2.77,3.17,4.96)),(.483,(.577,.965,2.592)),(.715,(.437,.563,.954)),(.813,(.538,.524,.703)),(.895,(.683,.608,.721)),(.962,(.247,.269,.378))]:
        ramp.elements.new(f).color=(*rgb,1.)
    link(norm.outputs[1],fade.inputs[0])
    p=n["Principled BSDF"]
    link(fade.outputs[0],p.inputs["Emission Color"])
    link(fade.outputs[0],p.inputs["Base Color"])
    p.inputs["Emission Strength"].default_value=2.71
    dots=n.new("ShaderNodeTexVoronoi")
    dots.voronoi_dimensions="3D"
    dots.inputs["Scale"].default_value=73.
    dots.inputs["Randomness"].default_value=.05
    link(gen.outputs["Generated"],dots.inputs[0])
    rim=n.new("ShaderNodeMapRange")
    rim.inputs["From Min"].default_value=.61
    rim.inputs["From Max"].default_value=.89
    rim.inputs["To Min"].default_value=.08
    rim.inputs["To Max"].default_value=.36
    link(norm.outputs[1],rim.inputs[0])
    bump=n.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value=.00041
    link(dots.outputs["Distance"],bump.inputs["Height"])
    link(rim.outputs["Result"],bump.inputs["Strength"])
    link(bump.outputs["Normal"],p.inputs["Normal"])

from mathutils import Vector
from math import radians,sin,cos,pi
JOBS=["cap02","visor01","lens02","roof03","seat01","swivel01","swind01","nest02"]
def personalise(o):
    m=o.active_material.copy()
    o.data.materials[0]=m
    return m,m.node_tree.nodes["Principled BSDF"]

def lenses(o):
    m,p=personalise(o)
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    layer=n.new("ShaderNodeLayerWeight")
    fade=n.new("ShaderNodeValToRGB")
    ramp=fade.color_ramp
    ramp.interpolation="EASE"
    ramp.elements[0].color=(.002,.003,.006,1.)
    ramp.elements[1].color=(.032,.046,.073,1.)
    for f,rgb in [(.006,(.002,.007,.008)),(.011,(.017,.023,.032)),(.016,(.005,.009,.013)),(.022,(.009,.013,.017)),(.029,(.001,.002,.006)),(.040,(.018,.035,.039)),(.046,(.003,.004,.011)),(.056,(.002,.003,.009)),(.066,(.024,.022,.045)),(.069,(.009,.019,.026)),(.077,(.004,.005,.009)),(.078,(.013,.021,.036)),(.132,(.009,.006,.015)),(.156,(.021,.026,.033)),(.163,(.002,.003,.005)),(.194,(.024,.017,.029))]:
        ramp.elements.new(f).color=(*rgb,1.)
    layer.inputs["Blend"].default_value=.5
    link(layer.outputs["Facing"],fade.inputs[0])
    link(fade.outputs[0],p.inputs["Base Color"])
    p.inputs["Coat Weight"].default_value=.082
    p.inputs["Metallic"].default_value=.073
    p.inputs["Specular IOR Level"].default_value=.093
    p.inputs["Roughness"].default_value=.061

def tint(o,color,rough=.33,metal=.08):
    m,p=personalise(o)
    for edge in list(p.inputs["Base Color"].links):m.node_tree.links.remove(edge)
    p.inputs["Base Color"].default_value=(*color,1.)
    p.inputs["Roughness"].default_value=rough
    p.inputs["Metallic"].default_value=metal
    return m,p

def recess(o,color,test):
    verts=np.empty(len(o.data.vertices)*3,dtype=np.float32)
    o.data.vertices.foreach_get("co",verts)
    pos=np.empty(len(o.data.loops),dtype=np.int32)
    o.data.loops.foreach_get("vertex_index",pos)
    tri=verts.reshape(-1,3)[pos].reshape(-1,3,3)/U
    mask=test(tri)
    if mask.sum()==0:raise ValueError(o.name)
    m=o.active_material.copy()
    p=m.node_tree.nodes["Principled BSDF"]
    for edge in list(p.inputs["Base Color"].links):m.node_tree.links.remove(edge)
    p.inputs["Base Color"].default_value=(*color,1.)
    p.inputs["Roughness"].default_value=.63
    p.inputs["Specular IOR Level"].default_value=.078
    p.inputs["Coat Weight"].default_value=.002
    o.data.materials.append(m)
    o.data.polygons.foreach_set("material_index",mask.astype(np.int32))

def configure(o,r,v,cards):
    k=r["id"]
    if k.startswith("Head_Prime_Glass") or k=="Head_Prime_IR":lenses(o)
    if k.startswith("Head_Diffuser"):eyes(personalise(o)[0])
    if k=="Head_Prime_Window":tint(o,(.044,.044,.051),.312,.57)
    if k=="Head_Prime_Escutcheon":
        m,p=tint(o,(.0018,.0021,.0038),.243,.11)
        p.inputs["Specular IOR Level"].default_value=.095
        p.inputs["Coat Weight"].default_value=.038
    if k=="Head_Prime_Seal":tint(o,(.009,.01,.013),.574,.015)
    if k.endswith("_Grip") and k.startswith("Head_Fin"):
        recess(o,(.103,.0093,.0028),lambda tri:np.max(np.abs(np.abs(tri[:,:,1])-49.66),axis=1)<.002)
    if k=="Head_MicroSD_Cover":
        recess(o,(.156,.167,.173),lambda tri:np.max(np.abs(tri[:,:,0]+44.949),axis=1)<.002)
    if k=="Head_MicroSD_Card":tint(o,(.016,.018,.022),.505,.037)
    if k=="Head_MicroSD_Liner":tint(o,(.011,.011,.013),.59)
    if k.startswith("PCB_") and k.split("_")[1] in cards:
        ink(o,r,v-np.asarray(r.get("installed_offset_mm",[0.,0.,0.])),cards)

def load_heads(sc,jobs,folder,keep=lambda k,r:True):
    buckets={}
    objs=[]
    refs={}
    def collect(k):
        if k not in buckets:
            c=bpy.data.collections.new(k)
            buckets[k]=c
            sc.collection.children.link(c)
        return buckets[k]
    CMF.update(LED_EYE_EMISSIVE=Finish("dce3e4",.394,.01,.057,.005,.12,.13))
    cards=read_cards()
    cutdat=folder/"section.json" if folder else None
    section=json.loads(cutdat.read_text("utf8")) if folder and cutdat.is_file() else dict(status={},sha={})
    if section["sha"]:extra=np.load(folder/"section.npz")
    for j in jobs:
        doc=signcheck(WORK/j)
        if j in section["sha"] and section["sha"][j]!=doc["sha256"]:raise ValueError(j)
        sc["CAD "+j]=doc["sha256"]
        with np.load(WORK/j/("studio.npz" if j=="swind01" else "assembly.npz")) as bank:
            for r in doc["parts"]:
                k=r["id"]
                if not keep(k,r):continue
                rp=r["prefix"]
                v,i=bank[rp+"v"],bank[rp+"i"]
                o=body(v,i,r)
                collect(r["parent_group"]).objects.link(o)
                configure(o,r,v,cards)
                refs[k]=o
                cut=section["status"].get(k)
                objs.append((o,r,j,cut,False))
                if isinstance(cut,int):
                    item=dict(r,id=k+"_Half")
                    alt=body(extra[k+"v"],extra[k+"i"],item)
                    collect("Section   /   A").objects.link(alt)
                    m=o.active_material.copy()
                    p=m.node_tree.nodes["Principled BSDF"]
                    key=r["material_key"]
                    finishes={"BLACK_ALU":(.19,.209,.233),"STEEL_BEARING":(.501,.565,.621),"BLACK_OXIDE":(.155,.163,.181),"PA6_GF30":(.427,.489,.507),"SILICON_STEEL":(.183,.217,.286),"ALU_6061":(.786,.768,.707),"WINDING":(.761,.283,.073),"ND_MAGNET":(.372,.407,.442),"PC_ABS_WHITE":(.791,.813,.826)}
                    xx=finishes.get(key,(.063,.072,.081) if key in ("GROMMET","SILICONE_SEAL") else (.411,.385,.345))
                    if "Balls" in k:xx=(.767,.758,.686)
                    if "Cage" in k:xx=(.229,.192,.153)
                    for link in list(p.inputs["Base Color"].links):m.node_tree.links.remove(link)
                    p.inputs["Base Color"].default_value=(*xx,1.)
                    p.inputs["Metallic"].default_value=.41
                    p.inputs["Roughness"].default_value=.42
                    alt.data.materials.append(m)
                    alt.data.polygons.foreach_set("material_index",extra[k+"t"].astype(np.int32))
                    objs.append((alt,r,j,cut,True))
            print(j,len(objs),flush=True)
    return objs

def setup_head(width=1920,samples=20):
    sc=make_scene(SimpleNamespace(device="CUDA",denoise="OPTIX",width=width,samples=samples,studio=True))
    sc.render.engine="BLENDER_EEVEE" if bpy.app.version>=(5,0,0) else "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples=samples
    sc.eevee.use_raytracing=False
    rig(sc,center=(-.069,0.,.743),radius=.954,az=132.,watts=1.07)
    sc.render.image_settings.compression=12
    sc.render.image_settings.color_mode="RGB"
    sc.render.fps=24
    return sc

def new(az,el,x,y,z,h,lens=128.,u=960.,v=540.):
    return View(az,el,(x,y,z),h,u,v,lens)

POST_HEAD=[
    new(-31.,14.,5.,0.,76.6,99.,111.),
    new(0.,0.,0.,0.,78.,77.5,626.),
    new(90.,0.,3.,0.,78.,77.5,626.),
    new(180.,-1.6,0.,0.,78.,77.5,626.),
    new(141.,-29.,-50.1,3.,70.9,39.,122.),
    new(141.,-29.,-50.1,3.,70.9,39.,122.),
    new(-77.,6.7,0.,0.,52.7,44.,133.),
    new(0.,-89.99,0.,0.,43.5,62.,258.),
    new(-36.,30.,0.,0.,55.9,38.,108.),
    new(-6.,1.7,54.,0.,68.75,19.63,92.),
    new(208.,14.,-12.,0.,77.,86.,98.),
    new(141.,-29.,-50.1,3.,70.9,39.,122.),
    new(190.,-17.,-35.,0.,72.,21.,96.),
    new(-38.,24.,2.,0.,75.,91.,101.),
    new(0.,90.,0.,0.,79.,121.,414.)]
def shift_sd(k,r,f):
    t=np.eye(4)
    if f in (4,5,11,12):
        if r["motion"]=="sd_card":
            t[0,3]=-([0.,8.1,16.2,2.7][(4,5,11,12).index(f)])
            if f==11:
                w=radians(16.)
                d=np.array([-36.7,0.,72.28])
                t[:3,:3]=[[cos(w),0.,-sin(w)],[0.,1.,0.],[sin(w),0.,cos(w)]]
                t[:3,3]+=d-t[:3,:3]@d+np.array([-5.2,-.3,.09])
        if r["motion"]=="sd_cap":
            if f in (4,5,11):t[:3,3]=[-11.2,18.7,-19.38]
            else:return None
    return t

def pose(sc,objs,f):
    view=POST_HEAD[f]
    expose(sc,[],SimpleNamespace(f=f,view=view,sub="stack"))
    for o,r,j,cut,alt in objs:
        k=r["id"]
        m=shift_sd(k,r,f)
        show=m is not None
        if f==6:show=j in ("swivel01","swind01","seat01") and (cut=="whole" or alt)
        elif f==7:show=j in ("swivel01","swind01","seat01") and k!="Front_Torso_Shell" and not alt
        elif f==8:show=(j=="swind01" or j=="swivel01" and (r["motion"]=="yaw_stator" or ("Bearing" in k))) and not alt
        elif f==13:
            show=(j in ("swivel01","swind01","nest02","lens02") or k.startswith("Head_Bed") or
                  (j=="roof03" and "Lap" not in k) or r["motion"].startswith(("eye_bolt","eye_carrier"))) and not alt
        else:show=show and not alt and j!="seat01"
        o.hide_render=o.hide_viewport=not show
        if show:o.matrix_world=matrix(m)
    light=next(o for o in sc.objects if o.name.startswith("Fill"))
    if view.az>=128.:
        position(light,(-1.292,-.61,1.45),(-.12,0.,.74))
        light.data.energy=63.
    elif f==6:
        position(light,(.45,-1.51,.99),(0.,0.,.49))
        light.data.energy=75.
    if f in (0,1,9):
        position(light,(1.61,.86,.978),(.52,.0,.69))
        light.data.energy=42.
        light.data.size=.32
        light.data.size_y=.57
    elif f==2:
        position(light,(-1.25,.75,.94),(-.13,0.,.74))
        light.data.energy=39.
    if f not in (0,1,9):
        light.data.size=.56
        light.data.size_y=1.72
    sc.view_settings.exposure=-.975 if f in (0,1,9,14) else -.59 if f in (6,7,8) else -1.02
    return view

def render(a):
    sc=setup_head(a.width,a.samples)
    src=WORK/a.job
    dest=src/a.folder
    dest.mkdir(parents=True,exist_ok=True)
    start=time.time()
    objs=load_heads(sc,JOBS,src,lambda k,r:"_Copper_" not in k and not k.endswith("_Vias"))
    for f in a.keys or range(len(POST_HEAD)):
        view=pose(sc,objs,f)
        sc.render.filepath=str(dest/f"{f:04}.png")
        bpy.ops.render.render(write_still=True)
        print("done",f,round(time.time()-start,2),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--job",default="headshot01")
    p.add_argument("--folder",default="stills")
    p.add_argument("--keys",type=int,nargs="+")
    p.add_argument("--width",type=int,default=1920)
    p.add_argument("--samples",type=int,default=16)
    render(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
