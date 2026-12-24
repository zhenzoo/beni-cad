from pathlib import Path
import sys,time,argparse,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from product_studio import *
def ramp(y):return np.clip(y,0.,1.)
class Surface:
    def __init__(self,obj,book):
        self.obj=obj
        self.r=book["radius"]
        self.half=book["half"]
        self.tracks=book["tracks"]
        self.turn={int(k):np.array(v).T for k,v in book["curve"].items()}
        a=np.r_[-1000.,np.arange(-760.,-190.,9.),np.arange(-190.,-36.,3.),np.arange(-36.,41.,1.5),np.arange(41.,365.,8.),1000.]
        b=np.r_[-1000.,-450.,np.arange(-300.,301.,25.),450.,1000.]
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
        tile=bpy.data.images.load(str(TAPE/"contact.png"))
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
            inside=op("MULTIPLY",op("GREATER_THAN",v,0.),op("LESS_THAN",v,1.))
            paint=op("ADD",.122,op("MULTIPLY",tex.outputs[0],.896))
            patches.append(op("MULTIPLY",op("MULTIPLY",paint,inside),mask))
        grip=op("MAXIMUM",*patches)
        ground=op("ADD",op("MULTIPLY",softness.outputs["Fac"],.37),op("ADD",.56,op("MULTIPLY",noise.outputs["Fac"],.43)))
        track=op("MULTIPLY",op("SUBTRACT",1.,op("MULTIPLY",grip,.60)),ground)
        self.pitch=p.inputs["Base Color"]
        mult=node("ShaderNodeVectorMath")
        mult.operation="SCALE"
        mult.inputs[0].default_value=(.031,.039,.052)
        link(op("MULTIPLY",track,op("MULTIPLY",d,b)),mult.inputs["Scale"])
        link(mult.outputs[0],self.pitch)
        link(op("ADD",.48,op("MULTIPLY",grip,.244)),p.inputs["Roughness"])
        link(op("MULTIPLY",.127,d),p.inputs["Specular IOR Level"])
        link(op("MULTIPLY",.053,d),p.inputs["Coat Weight"])
        p.inputs["Metallic"].default_value=.018
    def pair(self,name,a,b):
        arr=np.column_stack((a,b)).astype("f4")[self.idx].ravel()
        self.obj.data.uv_layers[name].data.foreach_set("uv",arr)
    def trace(self,row):
        group=row["group"]
        x,y=self.xy.T
        X,Y=row["xy"]
        x0,y0,z=row["wheel"]
        az=row["yaw"]
        gx=x+X-x0
        gy=y+Y-y0
        self.move.default_value=((X-x0)*U,(Y-y0)*U,0.)
        imprint=[]
        shadows=[]
        for sign,angle,dist in zip((1,-1),row["spin"],row["bottom"]):
            d=self.half*sign
            c,s=math.cos(az),math.sin(az)
            side=-s*(x-x0)+c*(y-y0)-d
            fw=(x-x0)*c+(y-y0)*s
            cross=(y-y0)-d
            if group=="bend":
                xx,yy,aa,pp=self.turn[sign]
                e=gx-np.clip(gx,xx[0],xx[-1])
                h=np.interp(gx,xx,pp)
                cross=(gy-(np.interp(gx,xx,yy)+np.tan(h)*e))*np.cos(h)
                roll=np.interp(gx,xx,aa)-e/(self.r*np.cos(h))
                weight=ramp((roll-angle)*self.r/3.+.52)
            else:
                roll=angle-(x-x0)/self.r
                weight=ramp((x0-x)/4.+.5)
                if group in self.tracks:
                    a,b,delta=self.tracks[group]
                    before=ramp((a-gx)*.28)
                    after=ramp((gx-b)*.28)
                    weight*=before+after
                    roll=-gx/self.r+after*delta
                elif group=="roll":weight*=ramp(gx/13.)
                elif group in ("start","recover"):weight*=0.
            roll/=(-math.tau)
            self.pair("Track"+str(sign),roll,.5+cross*sign/26.)
            imprint.append(weight)
            deep=math.exp(-max(0.,dist)/3.)
            shadows.append(deep*np.exp(-((fw/19.)**2+(side/12.)**2)))
        self.pair("Grip",*imprint)
        shadow=np.maximum(*shadows)
        occlusion=1.-.89*shadow
        base=1.-.36*math.exp(-max(0.,min(row["bottom"]))/138.)*np.exp(-(((x-x0-7.)/124.)**2+((y-y0)/107.)**2)*1.36)
        self.pair("Occlusion",occlusion,base)
        self.obj.data.update()
def on_camera(k,j,r):
    if r.get("is_outer_shell"):return True
    if k.startswith(("Stereo_L","Stereo_Sensor","Stereo_Cover","Stereo_Filter","Stereo_Stop","Stereo_Die","Stereo_Bond","Stereo_Seats","Head_Prime_Glass","Head_Prime_IR","Head_Prime_Holder","Head_Prime_Filter","Head_Prime_Barrel","Head_Mic_Flex","Head_Acoustic_Flex","Head_X5Fins","Head_ISPfins","Head_FanInlet","Head_FanDuct")):return False
    return exterior(k,j,r)
def moving(a):
    book=src.get(TAPE/"timeline.json")
    seq=book["rows"]
    sc,floor=setup(a.width,a.samples,a.az)
    sc.render.fps=book["fps"]
    sc.render.resolution_y=a.width*9//16
    directory=TAPE/a.out
    directory.mkdir(exist_ok=True,parents=True)
    group=build(sc,filter=on_camera,compact=True)
    surface=Surface(floor,book)
    if a.shutter>0.:
        sc.render.use_motion_blur=True
        sc.render.motion_blur_shutter=a.shutter
        if hasattr(sc.eevee,"motion_blur_steps"):sc.eevee.motion_blur_steps=1
    print("parts",len(group),sum(len(o.data.polygons) for o,r,j in group),flush=True)
    start=time.perf_counter()
    energy={obj:obj.location.copy() for obj in sc.objects if obj.type=="LIGHT"}
    def show(scene,deps=None):
        timecode=scene.frame_current_final
        if a.examine:print("sample",timecode,flush=True)
        f=max(0,min(len(seq)-1,round(timecode)))
        row=seq[f]
        delta=timecode-f
        if a.shutter and abs(delta)>1.e-6:
            j=f+int(math.copysign(1.,delta))
            if (0<=j<len(seq) and seq[j]["group"]==row["group"]
                and j not in (441,442) and f not in (441,442)):
                sweep=max(abs(x-y) for x,y in zip(row["spin"],seq[j]["spin"]))
                blend=abs(delta)*min(1.,.38/max(sweep*a.shutter,1.e-7))
                def lerp(k):return ((1.-blend)*np.asarray(row[k])+blend*np.asarray(seq[j][k])).tolist()
                row=dict(row,**{k:lerp(k) for k in ["q","spin","wheel","bottom","head","yaw","xy"]},view=View(**row["view"]).blend(View(**seq[j]["view"]),blend).__dict__)
        pose(scene,group,row)
        surface.trace(row)
        for o,p in energy.items():
            o.location=p+Vector((0.,0.,max(0.,min(row["bottom"]))*U*.63))
    def save(scene,deps=None):
        f=max(0,min(len(seq)-1,round(scene.frame_current_final)))
        src.dump(directory/f"{f:04}.json",seq[f])
        print("frame",f,round(time.perf_counter()-start,3),flush=True)
    bpy.app.handlers.frame_change_pre.append(show)
    bpy.app.handlers.render_write.append(save)
    sc.render.filepath=str(directory/"####")
    sc.render.use_overwrite=not a.resume
    sc.render.image_settings.compression=16
    if a.keys:
        for f in a.keys:
            if a.resume and (directory/f"{f:04}.png").exists():continue
            sc.frame_set(f)
            sc.render.filepath=str(directory/f"{f:04}.png")
            bpy.ops.render.render(write_still=True)
    else:
        for i,j in zip(a.span[::2],a.span[1::2]):
            sc.frame_end=j-1
            sc.frame_start=i
            bpy.ops.render.render(animation=True)
    sel=a.keys or [k for i,j in zip(a.span[::2],a.span[1::2]) for k in range(i,j)]
    for k in sel:
        if not (directory/f"{k:04}.png").exists() or src.get(directory/f"{k:04}.json")!=seq[k]:raise ValueError(k)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--width",type=int,default=1696)
    p.add_argument("--samples",type=int,default=12)
    p.add_argument("--az",type=float,default=-9.)
    p.add_argument("--span",type=int,nargs="+",default=[0,480])
    p.add_argument("--keys",type=int,nargs="+")
    p.add_argument("--out",default="motion")
    p.add_argument("--shutter",type=float,default=0.)
    p.add_argument("--resume",action="store_true")
    p.add_argument("--examine",action="store_true")
    moving(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
