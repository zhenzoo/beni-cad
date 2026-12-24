from pathlib import Path
import json
import sys
import os
import argparse
import hashlib
import time
import numpy as np
import cv2
from PIL import Image
import moderngl as gl

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"cad"))
from belt_motion import RollingBelt
from rig_motion import carrier_offset
from kinematics import REST
from surface_finishes import finish_for
from drive_camera import frame_at,compose

WORK=ROOT/"deliveries/video1_frames/engineering"
SHADERS=Path(__file__).parent/"optic"
cv2.setNumThreads(4)


def shader(name):
    return (SHADERS/name).read_text("utf8")


def normalized(v):
    return v/np.maximum(1.e-20,np.sqrt((v*v).sum(axis=-1,keepdims=True)))


def smooth_corners(points,i):
    i=i.astype(np.int32)
    xyz=points[i]
    a,b,c=xyz.transpose((1,0,2))
    n=normalized(np.cross(b-a,c-a))
    wedge=normalized(np.roll(xyz,-1,axis=1)-xyz)
    angles=np.arccos(np.clip(-(wedge*np.roll(wedge,1,axis=1)).sum(axis=2),-1.,1.)).reshape(-1)
    corners=i.ravel()
    normals=n.repeat(3,axis=0)
    weighted=normals*angles[:,None]
    final=np.empty_like(normals)
    remain=np.arange(len(corners),dtype=np.int32)
    maxdot=np.cos(np.deg2rad(31.))
    for k in range(5):
        if not len(remain):
            break
        start=np.empty(len(points),dtype=np.int32)
        start[corners[remain]]=remain
        dot=(normals[remain]*normals[start[corners[remain]]]).sum(axis=1)
        take=(dot>=maxdot)|(start[corners[remain]]==remain)
        active=remain[take]
        if len(active):
            out=np.stack([np.bincount(corners[active],weights=weighted[active,h],minlength=len(points)) for h in range(3)],axis=1)
            final[active]=normalized(out)[corners[active]]
        remain=remain[~take]
    final[remain]=normals[remain]
    zero=(final*final).sum(axis=1)<.04
    final[zero]=normals[zero]
    return final


def read_geometry(path,selector=None,sections=True):
    j=json.loads((path/"assembly.json").read_text("utf8"))
    source=hashlib.sha256((path/"assembly.FCStd").read_bytes()).hexdigest()
    if source!=j["sha256"]:
        raise ValueError("Mesh does not match current assembly")
    bank=np.load(path/"assembly.npz")
    cut={}
    if sections and (path/"section.npz").exists():
        if json.loads((path/"section.json").read_text("utf8"))["sha256"]!=source:
            raise RuntimeError("Outdated section")
        cut=np.load(path/"section.npz")
    for part in j["parts"]:
        name=part["id"]
        if selector and not selector(part):
            continue
        k=part["prefix"]
        if name+"insidev" in cut:
            for label in ("inside","screen"):
                yield dict(part,id=name+"."+label),cut[name+label+"v"],cut[name+label+"i"],None
        else:
            yield part,bank[k+"v"],bank[k+"i"],bank[k+"b"] if k+"b" in bank else None


class Body:
    def __init__(self,context,p,item,v,i,breaks):
        self.item=item
        self.name=item["id"]
        self.material=finish_for(item)
        self.group=item.get("motion","base")
        self.belt=RollingBelt(v,breaks) if breaks is not None else None
        self.aabb=(v.min(axis=0),v.max(axis=0))
        self.v=v
        self.i=i.ravel()
        self.normals=smooth_corners(v,i)
        self.stream=np.column_stack([v[self.i],self.normals]).astype("f4")
        if self.belt is not None:
            self.orig=self.belt.reference[self.i].astype("f4")
        if self.group=="coil":
            from dataclasses import replace
            self.delta=carrier_offset(v,replace(REST,spring_length=REST.spring_length+1.))[self.i]
        self.buffer=context.buffer(self.stream)
        self.vao=context.vertex_array(p,[(self.buffer,"3f 3f","point","face")])
        self.ntri=len(i)

    def morph(self,f):
        if self.belt is not None:
            from belt_motion import belt_uv
            from kinematics import DRIVE
            base,n,t,k=belt_uv(self.belt.arc+DRIVE.travel(f.hip))
            q=self.v.copy()
            q[:,[0,2]]=base+n*self.belt.inside[:,None]
            self.stream[:,:3]=q[self.i]
            current=n[self.i].astype("f4")
            c=(self.orig*current).sum(axis=1)
            s=self.orig[:,0]*current[:,1]-self.orig[:,1]*current[:,0]
            self.stream[:,3]=self.normals[:,0]*c-self.normals[:,2]*s
            self.stream[:,5]=self.normals[:,2]*c+self.normals[:,0]*s
            self.buffer.write(self.stream)
        elif self.group=="coil":
            self.stream[:,:3]=self.v[self.i]+self.delta*(f.state.spring_length-REST.spring_length)
            self.buffer.write(self.stream)

    def draw(self,p,m,f):
        paint=self.material
        if hasattr(f,"finish"):
            paint=f.finish(self,paint)
        p["model"].write(m.T.astype("f4").tobytes())
        p["color"].value=paint.linear()
        p["mat"].value=(paint.rough,paint.metal,paint.size,min(.34,paint.depth*paint.bump*3.5/max(.005,paint.size)))
        p["details"].value=(paint.coat,min(.25,paint.bump*.31),paint.brush,0.)
        p["surface"].value=2.2 if self.item["material_key"]=="LED_EYE_EMISSIVE" else 0.
        p["finish"].value=1 if self.name.startswith(("Hip_Pinion_","Hip_Drive_Shaft_")) else 2 if self.name.startswith("Hip_Timing_Belt_") and not "Teeth" in self.name else 0
        self.vao.render(gl.TRIANGLES)


class Camera:
    def __init__(self,width=1920,scale=1.,quality=1,contrast=1.07):
        self.width=width
        self.height=round(width*9/16)
        self.size=(round(self.width*scale),round(self.height*scale))
        ctx=gl.create_standalone_context(require=330)
        self.ctx=ctx
        print(ctx.info["GL_RENDERER"],self.size,flush=True)
        p=ctx.program(vertex_shader=shader("body.vert"),fragment_shader=shader("studio.frag"))
        self.p=p
        self.sh=ctx.program(vertex_shader=shader("shadow.vert"),fragment_shader=shader("shadow.frag"))
        self.depth=ctx.depth_texture((2048,2048))
        self.depth.compare_func=""
        self.depth.filter=(gl.NEAREST,gl.NEAREST)
        self.occluders=ctx.framebuffer(depth_attachment=self.depth)
        self.flat=ctx.program(vertex_shader=shader("screen.vert"),fragment_shader=shader("contact.frag"))
        a,b=[ctx.texture(self.size,4,dtype="f2") for _ in range(2)]
        for tex in (a,b):
            tex.filter=(gl.NEAREST,gl.NEAREST)
            tex.repeat_x=tex.repeat_y=False
        self.layer,self.positions=a,b
        self.stage=ctx.framebuffer([a,b],depth_attachment=ctx.depth_renderbuffer(self.size))
        self.finished=ctx.framebuffer([ctx.renderbuffer(self.size,4)])
        self.screen=ctx.vertex_array(self.flat,[])
        self.flat["quality"].value=quality
        self.flat["size"].value=self.size
        self.flat["lightColor"].value=0
        self.flat["surfacePos"].value=1
        self.flat["contrast"].value=contrast
        self.flat["mask"].value=2
        from kinematics import DRIVE as d,BELT_WIDTH,BELT_ORIGIN
        from shot_type import line
        label=line("2M-210","bold",80,tracking=1.).getchannel("A")
        ribbon=Image.new("L",(768,270))
        stamp=label.resize((590,106),Image.Resampling.LANCZOS)
        ribbon.paste(stamp,(89,82))
        self.ink=ctx.texture(ribbon.size,1,ribbon.tobytes())
        self.ink.repeat_x=self.ink.repeat_y=False
        self.ink.build_mipmaps()
        p["beltInk"].value=3
        p["radius"].value=(d.large,d.small,BELT_ORIGIN+BELT_WIDTH*.5,BELT_WIDTH)
        p["ringInfo"].value=(d.entry,d.exit,d.big_arc,d.loop)
        p["pinInfo"].value=(*d.axis,d.short_arc,d.pinion_start)
        self.objects=[]

    def add(self,items):
        for item,v,i,b in items:
            obj=Body(self.ctx,self.p,item,v,i,b)
            obj.shadow=self.ctx.vertex_array(self.sh,[(obj.buffer,"3f 12x","point")])
            self.objects.append(obj)
        print("CAD",len(self.objects),sum(obj.ntri for obj in self.objects),flush=True)

    def aim(self,view):
        d=view.height_mm*view.lens/20.25
        near=max(.5,.07*d)
        far=max(650.,4*d)
        lens=(d,2*d/view.height_mm,view.u/960.-1.,1.-view.v/540.)
        v=np.eye(4)
        v[:3,:3]=view.basis()
        v[:3,3]=-v[:3,:3]@view.target
        self.p["eye"].write(v.T.astype("f4").tobytes())
        w=max(64.,view.height_mm*2.18)
        h=max(335.,view.height_mm*3.5)
        key=normalized(np.asarray([-.65,.87,.63]))
        right=normalized(np.cross([0,1,0],key))
        up=np.cross(key,right)
        projector=np.asarray([2*right/w,2*up/w,-2*key/h])
        self.flat["projector"].write(projector.T.astype("f4").tobytes())
        self.flat["shadowRange"].value=(w,h)
        projection=np.eye(4)
        projection[:3,:3]=projector
        self.cast=projection@v
        self.p["lens"].value=lens
        self.flat["lens"].value=lens
        self.p["clipD"].value=((far+near)/(far-near),2*far*near/(far-near))

    def expose(self,scene,parts):
        self.occluders.use()
        self.occluders.clear(depth=1.)
        self.ctx.enable_only(gl.DEPTH_TEST|gl.CULL_FACE)
        for obj in parts:
            m=scene.frames[obj.group]
            if hasattr(scene,"transform"):
                m=scene.transform(obj,m)
            self.sh["shadowM"].write((self.cast@m).T.astype("f4").tobytes())
            obj.shadow.render(gl.TRIANGLES)
        self.stage.use()
        from kinematics import DRIVE,STAND_HIP
        self.p["travel"].value=DRIVE.travel(getattr(scene,"hip",STAND_HIP))
        self.ink.use(3)
        self.ctx.enable_only(gl.DEPTH_TEST|gl.CULL_FACE)
        self.ctx.depth_func="<="
        self.ctx.front_face="ccw"
        self.stage.clear(0.,0.,0.,0.,depth=1.)
        for obj in parts:
            transform=scene.frames[obj.group]
            if hasattr(scene,"transform"):
                transform=scene.transform(obj,transform)
            obj.draw(self.p,transform,scene)
        self.finished.use()
        self.ctx.enable_only(gl.NOTHING)
        self.layer.use(0)
        self.positions.use(1)
        self.depth.use(2)
        self.screen.render(gl.TRIANGLES,vertices=3)
        raw=self.finished.read(components=4,alignment=1)
        pixels=np.frombuffer(raw,np.uint8).reshape(self.size[1],self.size[0],4)
        if self.size[0]!=self.width:
            pixels=cv2.resize(pixels,(self.width,self.height),interpolation=cv2.INTER_AREA)
        return cv2.cvtColor(pixels,cv2.COLOR_RGBA2RGB)

    def snapshot(self,scene):
        self.aim(scene.view)
        groups={}
        for obj in self.objects:
            a=scene.visible(obj.name,obj.group)
            if a<.005:
                continue
            obj.morph(scene)
            groups.setdefault(min(1.,round(float(a),3)),[]).append(obj)
        last=1.
        visible=[]
        out=None
        total=0.
        for x in sorted(set(groups)|{0.},reverse=True):
            if x<last-.0001:
                flat=self.expose(scene,visible)
                if out is None:
                    out=flat
                else:
                    out=cv2.addWeighted(out,total/(1.-x),flat,(last-x)/(1.-x),0.)
                total+=last-x
            visible.extend(groups.get(x,[]))
            last=x
        return Image.fromarray(cv2.flip(out,0))

    def picture(self,t,make=frame_at,layout=compose,strict=False):
        scene=make(t)
        im=self.snapshot(scene)
        if layout is None:
            return im,[]
        letter=layout(t,im,scene,strict)
        return letter.image,letter.diagnostics


def load_drive(job,width,scale,quality):
    a=Camera(width,scale,quality)
    a.add(read_geometry(WORK/job,lambda x:not x["id"].endswith("_Right")))
    return a


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("job")
    parser.add_argument("--times",type=float,nargs="+",default=[0,2.65,5.78,8.78,12.42,15.58,19.88])
    parser.add_argument("--width",type=int,default=1152)
    parser.add_argument("--scale",type=float,default=1.5)
    parser.add_argument("--quality",type=int,default=1)
    parser.add_argument("--key",default="gl")
    parser.add_argument("--raw",action="store_true")
    args=parser.parse_args()
    start=time.perf_counter()
    a=load_drive(args.job,args.width,args.scale,args.quality)
    print("Loaded",time.perf_counter()-start,flush=True)
    for t in args.times:
        begin=time.perf_counter()
        im,issues=a.picture(t,layout=None if args.raw else compose)
        elapsed=time.perf_counter()-begin
        im.save(WORK.parent.parent/"video1_preview"/(args.key+str(round(t*100))+".jpg"),quality=97,subsampling=0)
        print(t,round(elapsed,3),issues,flush=True)


if __name__=="__main__":
    main()
