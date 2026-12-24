from pathlib import Path
import sys,math,argparse
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from assembly_views import *
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc
from functools import lru_cache

CUT=AS_BUILT/"cutaway"
PLATES={
    "body":("mid",(-86.6,5.5,(1.,1.,114.),263.,123.)),
    "face":("mid",(-88.8,2.3,(20.,0.,179.),74.,142.)),
    "spine":("mid",(-96.4,7.3,(-24.,0.,109.),104.,117.)),
    "cam":("stereo",(-88.6,2.6,(6.,-29.,124.),196.,106.)),
    "driveway":("hub",(-94.8,6.8,(3.,-75.8,75.),161.,132.)),
    "shaft":("joint",(-90.,1.,(22.,-14.,106.),91.,130.)),
    "cross":("mid",(-92.8,5.,(0.,0.,112.),257.,121.)),
    "upper":("mid",(-93.5,4.2,(4.,0.,176.),87.,114.)),
    "transmission":("stereo",(-87.5,5.7,(20.,-30.,107.),89.,119.)),
    "planet":("solar",(-92.2,3.,(.3,-38.,107.),72.,105.)),
    "center":("mid",(-91.4,2.8,(-7.,0.,106.),108.,110.)),
    "sensor":("stereo",(-84.3,6.3,(32.,-30.,93.),78.,98.)),
    "train":("thigh",(-95.8,6.5,(12.,-61.,76.),165.,103.)),
    "whole":("thigh",(-86.,5.5,(1.,-32.,114.),282.,107.)),
    "hub":("hub",(-88.8,2.6,(0.,-76.,40.),83.,99.)),
    "rim":("drive",(-89.9,1.,(0.,-87.,40.),93.,105.)),
    "drive":("hub",(-90.,2.,(5.,-74.,70.),148.,128.)),
    "hip":("joint",(-88.1,3.5,(0.,-16.,108.),84.,100.)),
    "knee":("planet",(-90.,4.2,(-2.,-52.,92.),121.,112.)),
    "gear":("solar",(-90.,2.,(4.,-38.,101.),91.,116.)),
    "eye":("joint",(-87.,3.1,(6.,-15.,140.),185.,123.)),
    "belt":("stereo",(-92.,5.5,(8.,-30.,99.),102.,105.))
}
def alloy(k):
    if k in {"OPTICAL_GLASS","IR_CUT","COVER_GLASS","LED_CAP","CFA","LED_EYE_EMISSIVE","SILICON_DIE"}:return "Flint",(.077,.438,.563),.17
    if k in {"PCB_GLASS","PREPREG","SOLDER_GREEN","SOLDER_BLACK"}:return "Epoxy",(.046,.328,.228),.08
    if k.startswith(("BUSH","BRASS","CONTACT_AU","ENIG")):return "Bronze",(.72,.394,.11),.42
    if k.startswith(("CU_","WINDING","FPC","COAX","COPPER","JACKET_RED")):return "Copper",(.84,.237,.071),.37
    if k.startswith(("ALU","BLACK_ALU","MICA","AL_DOME")):return "Aluminium",(.577,.656,.742),.33
    if k.startswith(("STEEL","GEAR","STAMP","GROUND","NI_","NICKEL","SAC","SILICON_STEEL","MAGNET","BLACK_OXIDE","SPRING","BALL","STAINLESS","MIC_CAN","FLUX_","TIN_","POLISHED")):return "Steel",(.251,.321,.396),.47
    if k in ("PC_ABS_WHITE","PA6_NATURAL","CONN_IVORY","INSULATION_CLOTH","JACKET_PEARL"):return "Ivory",(.744,.702,.625),.038
    if k.startswith(("RUBBER","TIMING_BELT","GROMMET","MICRO_PU")):return "Elastomer",(.070,.075,.080),.02
    return "Composite",(.187,.198,.208),.053

@lru_cache(None)
def cut_material(label,base,weight,offset):
    m=bpy.data.materials.new("Cross section   /   "+label+"   "+str(offset))
    m.use_nodes=True
    t=m.node_tree
    p=t.nodes["Principled BSDF"]
    p.inputs["Metallic"].default_value=weight
    p.inputs["Roughness"].default_value=.424
    p.inputs["Specular IOR Level"].default_value=.32
    m.diffuse_color=(*base,1.)
    def node(kind,x,y,op=None):
        n=t.nodes.new("ShaderNode"+kind)
        n.location=(x,y)
        if op:n.operation=op
        return n
    v=node("NewGeometry",-1190,395)
    q=node("VectorMath",-962,395,"DOT_PRODUCT")
    rate=.70710678/(U*(.842 if not offset else .982))
    q.inputs[1].default_value=(rate,0.,rate if offset else -rate)
    t.links.new(v.outputs["Position"],q.inputs[0])
    a=node("Math",-748,395,"FRACT")
    t.links.new(q.outputs["Value"],a.inputs[0])
    b=node("Math",-542,395,"LESS_THAN")
    b.inputs[1].default_value=.16
    t.links.new(a.outputs[0],b.inputs[0])
    tint=node("MixRGB",-315,395)
    t.links.new(b.outputs[0],tint.inputs[0])
    tint.inputs[1].default_value=(*base,1.)
    tint.inputs[2].default_value=(*(x*.54 for x in base),1.)
    t.links.new(tint.outputs[0],p.inputs["Base Color"])
    if "Emission Color" in p.inputs:
        t.links.new(tint.outputs[0],p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value=.04
    return m

def field(data,prop,dtype,dim=1):
    a=np.empty(len(data)*dim,dtype)
    data.foreach_get(prop,a)
    return a.reshape(-1,dim) if dim!=1 else a

def vertex_uv(old,m,v,f,mask,k,info):
    if not old.uv_layers and len(old.materials)==1:return None
    if k=="PDB_Soldermask":
        x,y,z=v.T
        coords=np.column_stack((np.where(x<-33.34,-y,y)/68.+.5,z/68.+.5))
        for a in old.uv_layers:
            layer=m.uv_layers.new(name=a.name)
            layer.data.foreach_set("uv",coords[f.ravel()].ravel().astype("f4"))
        info[k]=dict(mapping="BC2")
        return (x[f[:,0]]>=-33.34).astype("i4")
    verts=field(old.vertices,"co","f4",3).astype("f8")/U
    i=field(old.loops,"vertex_index","i4").reshape(-1,3)
    for z in old.uv_layers:
        coords=field(z.data,"uv","f4",2).astype("f8")
        a=np.column_stack((verts,np.ones(len(verts))))[i.ravel()]
        p,res,rank,w=np.linalg.lstsq(a,coords,rcond=None)
        worst=np.max(np.abs(a@p-coords))
        if worst<.00005:
            forward=np.column_stack((v,np.ones(len(v))))@p
            uv=forward[f.ravel()]
        else:
            tree=BVHTree.FromPolygons(verts.tolist(),i.tolist(),all_triangles=True)
            u=np.empty((len(v),2),"f4")
            for ix,pt in enumerate(v):
                hit,n,face,d=tree.find_nearest(Vector(pt))
                if d>.003:raise ValueError((k,"coordinates",float(d)))
                bc=poly_3d_calc([Vector(o) for o in verts[i[face]]],hit)
                u[ix]=np.array(bc)@coords[3*face:3*face+3]
            uv=u[f.ravel()]
        if not np.isfinite(uv).all():raise ValueError(k)
        tex=m.uv_layers.new(name=z.name)
        tex.data.foreach_set("uv",uv.astype("f4").ravel())
        info[k]=dict(mapping="affine" if worst<.00005 else "surface",residual=float(worst))
    if len(old.materials)==1:return None
    if k=="Head_MicroSD_Cover":return (np.max(np.abs(v[f,0]+44.949),axis=1)<.002).astype("i4")
    if k.startswith("Head_Fin") and k.endswith("_Grip"):return (np.max(np.abs(np.abs(v[f,1])-49.66),axis=1)<.002).astype("i4")
    atlas=get(PRINT/"print_map.json")["plates"]
    if k not in atlas or len(atlas[k]["faces"])!=2:raise ValueError((k,"unrecognized material pair"))
    direction=atlas[k]["faces"][0]["normal"]
    hist=verts[:,1]*direction
    point=.5*(hist.min()+hist.max())
    return (v[f,1].mean(1)*direction<point).astype("i4")

def leading(old,src,k,r,info):
    with np.load(src) as bank:v,f,mask=bank["v"],bank["i"],bank["mask"]
    m=bpy.data.meshes.new(k+" section")
    m.vertices.add(len(v))
    m.vertices.foreach_set("co",(v*U).ravel().astype(np.float32))
    m.loops.add(f.size)
    m.loops.foreach_set("vertex_index",f.ravel().astype(np.int32))
    m.polygons.add(len(f))
    m.polygons.foreach_set("loop_start",np.arange(0,f.size,3,dtype=np.int32))
    m.update(calc_edges=True)
    smooth=np.mean(field(old.polygons,"use_smooth",np.bool_))>.5
    if smooth:
        m.polygons.foreach_set("use_smooth",np.logical_not(mask))
        m.set_sharp_from_angle(angle=math.radians(32.))
    for mat in old.materials:m.materials.append(mat)
    table=vertex_uv(old,m,v,f,mask,k,info)
    if table is None:table=np.zeros(len(f),np.int32)
    if mask.any():
        table[mask]=len(m.materials)
        m.materials.append(cut_material(*alloy(r["material_key"]),sum(ord(a) for a in k)%2))
    m.polygons.foreach_set("material_index",table.astype("i4"))
    m.update()
    return m

class Slicer:
    def __init__(self,sc,assets,parts):
        self.assets=assets
        self.parts=parts
        self.scene=sc
        self.full={k:o.data for k,o in assets.items()}
        self.slices={}
        self.evidence={}
        self.active="unknown"
        self.revision=sha(DOC)
        self.feed=sha(SCENE/"catalog.json")
    def load(self,name):
        if name in self.slices:return self.slices[name]
        root=CUT/name
        text=root/"section.json"
        d=get(text)
        proof=get(root/"verified.json")
        if proof["sha"]!=sha(text) or d["manifest"]!=self.revision or self.feed!=d["scene"] or d["failed"]:raise ValueError((name,"source mismatch"))
        if set(d["sets"])!={k for k in self.parts if active(k,"standard")}:raise ValueError(name)
        pool={}
        uv={}
        for k,r in d["layers"].items():
            src=root/r["file"]
            if sha(src)!=r["sha"] or self.parts[k]["drawing"]["sha"]!=r["source"]:raise ValueError(k)
            pool[k]=leading(self.full[k],src,k,self.parts[k],uv)
        self.evidence[name]=dict(hash=proof["sha"],totals=proof["counts"],UV=uv,cap_area_mm2=sum(x["section_mm2"] for x in d["layers"].values()))
        print("Section",name,len(pool),len(uv),self.evidence[name]["totals"],flush=True)
        self.slices[name]=(d["sets"],pool)
        return self.slices[name]
    def show(self,name,only=None):
        if name in ("solid","shell"):
            mode={k:"whole" for k,r in self.parts.items() if active(k,"standard") and (name=="solid" or composed(k,r))}
            pool={}
        else:mode,pool=self.load(name)
        for k,o in self.assets.items():
            vis=mode.get(k,"hide")!="hide" and (only is None or only(k,self.parts[k]))
            if vis:
                o.data=pool.get(k,self.full[k])
            o.hide_render=not vis
            for mod in o.modifiers:
                if mod.name=="Package edge":mod.show_render=k not in pool
        self.active=name
        bpy.context.view_layer.update()

def cut_light(sc):
    bpy.data.objects["Studio • floor"].hide_render=True
    key=next(o for o in sc.objects if o.name.startswith("Key"))
    position(key,(1.67,-3.76,3.43),(0.,0.,1.1))
    sc.view_settings.exposure=-.76

def plates(a):
    sc,assets,parts,rig,pose=read()
    folder=AS_BUILT/a.job
    folder.mkdir(exist_ok=True,parents=True)
    tune(sc,a.samples,a.mode,a.width)
    cut_light(sc)
    overlays=Slicer(sc,assets,parts)
    for name in a.review:
        tag,view=PLATES[name]
        if overlays.active!=tag:overlays.show(tag)
        poseview(sc,view)
        render(sc,folder/(name+".png"))
        dump(folder/"planes.json",overlays.evidence)
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",default="fast")
    parser.add_argument("--width",type=int,default=1184)
    parser.add_argument("--samples",type=int,default=8)
    parser.add_argument("--job",default="cutreview")
    parser.add_argument("--review",nargs="+",default=["body","cam","train","hub","hip"])
    plates(parser.parse_args(sys.argv[sys.argv.index("--")+1:]))
