from pathlib import Path
import sys,time,argparse,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from product_studio import *
from assembly_sources import AS_BUILT
def ramp(y):return np.clip(y,0.,1.)
class TrackFloor:
    def __init__(self,obj,tire):
        self.obj=obj
        self.r=40. if tire=="standard" else 50.
        self.half=96.6 if tire=="standard" else 99.
        title="Standard" if tire=="standard" else "OffRoad"
        a=np.r_[-1000.,np.arange(-760.,-190.,9.),np.arange(-190.,-36.,3.),np.arange(-36.,41.,1.5),np.arange(41.,365.,8.),1000.]
        b=np.r_[-1000.,-450.,np.arange(-300.,-150.,27.),np.arange(-150.,-55.,6.),-27.,0.,27.,np.arange(55.,151.,6.),np.arange(152.,301.,27.),450.,1000.]
        points=np.array([[i*U,j*U,0.] for i in a for j in b])
        m=len(b)
        faces=[(i,i+m,i+m+1,i+1) for i in range(len(points)-m) if i%m!=m-1]
        me=obj.data
        me.clear_geometry()
        me.from_pydata(points.tolist(),[],faces)
        me.update()
        self.xy=points[:,:2]/U
        self.idx=np.array(faces,dtype=np.int32).ravel()
        tree=obj.active_material.node_tree
        node=tree.nodes.new
        link=tree.links.new
        p=tree.nodes["Principled BSDF"]
        noise=next(n for n in tree.nodes if n.type=="TEX_NOISE")
        noise.inputs["Scale"].default_value=143.
        noise.inputs["Detail"].default_value=2.7
        coord=next(n for n in tree.nodes if n.type=="TEX_COORD")
        shift=node("ShaderNodeVectorMath")
        shift.operation="ADD"
        link(coord.outputs["Object"],shift.inputs[0])
        self.move=shift.inputs[1]
        link(shift.outputs[0],noise.inputs["Vector"])
        softness=node("ShaderNodeTexNoise")
        softness.inputs["Scale"].default_value=4.5
        softness.inputs["Roughness"].default_value=.7
        softness.inputs["Detail"].default_value=5.
        link(shift.outputs[0],softness.inputs["Vector"])
        def op(act,a,b):
            u=node("ShaderNodeMath")
            u.operation=act
            for j,v in enumerate([a,b]):
                if type(v) in (int,float):u.inputs[j].default_value=float(v)
                else:link(v,u.inputs[j])
            return u.outputs[0]
        def uv(k):
            obj.data.uv_layers.new(name=k)
            a=node("ShaderNodeUVMap")
            a.uv_map=k
            x=node("ShaderNodeSeparateXYZ")
            link(a.outputs[0],x.inputs[0])
            return a.outputs[0],x.outputs[0],x.outputs[1]
        tile=bpy.data.images.load(str(AS_BUILT/"web_tool"/("imprint_"+title+".png")))
        tile.colorspace_settings.name="Non-Color"
        _,L,R=uv("Grip")
        _,d,b=uv("Occlusion")
        patches=[]
        for k,mask in [("Track1",L),("Track-1",R)]:
            u,_,v=uv(k)
            tex=node("ShaderNodeTexImage")
            tex.image=tile
            tex.interpolation="Linear"
            link(u,tex.inputs[0])
            inside=op("MULTIPLY",op("GREATER_THAN",v,.5 if k=="Track1" else 0.),op("LESS_THAN",v,1. if k=="Track1" else .5))
            paint=op("ADD",.122,op("MULTIPLY",tex.outputs[0],.896))
            patches.append(op("MULTIPLY",op("MULTIPLY",paint,inside),mask))
        grip=op("MAXIMUM",*patches)
        ground=op("ADD",op("MULTIPLY",softness.outputs["Fac"],.37),op("ADD",.56,op("MULTIPLY",noise.outputs["Fac"],.43)))
        track=op("MULTIPLY",op("SUBTRACT",1.,op("MULTIPLY",grip,.72)),ground)
        self.pitch=p.inputs["Base Color"]
        mult=node("ShaderNodeVectorMath")
        mult.operation="SCALE"
        mult.inputs[0].default_value=(.032,.041,.054)
        link(op("MULTIPLY",track,op("MULTIPLY",d,b)),mult.inputs["Scale"])
        link(mult.outputs[0],self.pitch)
        link(op("ADD",.482,op("MULTIPLY",grip,.195)),p.inputs["Roughness"])
        link(op("MULTIPLY",.209,d),p.inputs["Specular IOR Level"])
        link(op("MULTIPLY",.028,d),p.inputs["Coat Weight"])
        p.inputs["Metallic"].default_value=.008
    def pair(self,name,a,b):
        arr=np.column_stack((a,b)).astype("f4")[self.idx].ravel()
        self.obj.data.uv_layers[name].data.foreach_set("uv",arr)
    def trace(self,row):
        x,y=self.xy.T
        X,Y=row["xy"]
        x0,y0,z=row["wheel"]
        gx=x+X-x0
        self.move.default_value=((X-x0)*U,0.,0.)
        shadows=[]
        forward=x-x0
        for sign,angle,dist in zip((1,-1),row["spin"],row["bottom"]):
            side=y-y0-sign*self.half
            spin=angle-forward/self.r
            weight=ramp(-forward*.25+.5)*ramp(gx/11.)
            if "gap" in row:
                a,b,delta=row["gap"]
                before=ramp((a-gx)*.30)
                after=ramp((gx-b)*.30)
                weight*=before+after
                spin=-gx/self.r+before*row["phase"]+after*delta
            if row["group"] in ("stand","recover"):weight*=0.
            self.pair("Track"+str(sign),-spin/math.tau,(.75 if sign==1 else .25)+side/64.)
            deep=math.exp(-max(0.,dist)/3.)
            shadows.append(deep*np.exp(-((forward/19.)**2+(side/12.)**2)))
        self.pair("Grip",weight,weight)
        shadow=np.maximum(*shadows)
        center=row["base"]
        dark=.36*math.exp(-max(0.,np.min(row["contact"]) if "contact" in row else min(row["bottom"]))/125.)
        base=1.-dark*np.exp(-(((x-center[0]-8.)/121.)**2+(y/100.)**2)*1.44)
        self.pair("Occlusion",1.-.86*shadow,base)
        self.obj.data.update()
