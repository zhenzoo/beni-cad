from __future__ import annotations
from dataclasses import dataclass
import math
import os
import time

os.environ.setdefault("SHIM_MCCOMPAT","0x800000001")
import moderngl as gl
from stage_mesh import WORK, WIDTH, HEIGHT, Meshes, ensure, np, cv2
from studio_gl import MODEL_VERT, MODEL_FRAG, QUAD, MERGE, RESOLVE


def norm(q):
    return np.asarray(q)/np.linalg.norm(q)


def tr(x=0.,y=0.,z=0.):
    m=np.eye(4)
    m[:3,3]=(x,y,z)
    return m


def axis_angle(axis,rad,about=(0.,0.,0.)):
    v=norm(np.asarray(axis))
    a=np.array([[0.,-v[2],v[1]],[v[2],0.,-v[0]],[-v[1],v[0],0.]])
    m=np.eye(4)
    m[:3,:3]+=np.sin(rad)*a+(1.-np.cos(rad))*(a@a)
    return tr(*about)@m@tr(*(-np.array(about)))


@dataclass
class Cam:
    aim: tuple=(8.,0.,108.)
    span: float=482.
    az: float=34.
    el: float=12.
    cx: float=.63
    cy: float=.5
    lens: float=61.
    roll: float=0.

    def calculate(self):
        a,b,c=np.radians((self.az,self.el,self.roll))
        z=np.array([np.cos(a)*np.cos(b),np.sin(a)*np.cos(b),np.sin(b)])
        side=np.array([-np.sin(a),np.cos(a),0.])
        up=np.cross(z,side)
        x=side*np.cos(c)+up*np.sin(c)
        y=np.cross(z,x)
        self.axes=np.array((x,y,z))
        self.f=self.lens/36.
        self.eye=np.array(self.aim)+z*self.f*self.span
        self.axis=(self.cx,1.-self.cy)
        self.view=np.eye(4)
        self.view[:3,:3]=self.axes
        self.view[:3,3]=-self.axes@self.eye
        near=max(.18,min(8.,self.span*.025))
        far=max(2200.,self.span*self.f+700.)
        w=WIDTH/HEIGHT
        persp=np.array([[self.f*2,0.,1.-self.cx*2,0.],[0.,self.f*w*2,2*self.cy-1.,0.],
                       [0.,0.,-(far+near)/(far-near),-2*near*far/(far-near)],[0.,0.,-1.,0.]])
        self.matrix=persp@self.view
        return self

    def project(self,xyz):
        p=np.asarray(xyz)@self.matrix[:,:3].T+self.matrix[:,3]
        return (p[...,:2]/p[...,3:4]*[.5,-.5]+.5)*[WIDTH,HEIGHT]


class Stage:
    def __init__(self,mesh):
        self.g=g=mesh
        self.n=g.n
        self.transform=np.tile(np.eye(4),(g.n,1,1))
        self.color=g.base.copy()
        self.opacity=np.zeros(g.n,np.float32)
        self.layer=np.zeros(g.n,np.int32)
        self.tint=np.zeros((g.n,4),np.float32)
        self.props=np.zeros((g.n,4),np.float32)
        self.props[:,0]=np.array([.36 if r["material_key"] in ("SOC_LIGHT","LED_EYE_EMISSIVE") else 0 for r in g.rows])
        self.props[:,1]=1.
        self.rough=g.coats.copy()
        self.cam=Cam()
        self.ground=1.
        self.level=0.
        self.bg=(.042,.068,.079)
        self.right=(0.,-88.,0.)
        self.left=(0.,88.,0.)
        self.density=1.
        self.exposure=1.
        self.streams={}
        self.metrics={}
        self.key="home"
        self.haze=(.31,.37)
        self.pivot=(10.,0.)

    def show(self,sel,alpha=1.,layer=0,muted=0.):
        self.opacity[sel]=np.clip(alpha,0.,1.)
        self.props[sel,3]=muted
        self.layer[sel]=layer
        return self

    def mark(self,sel,mix=.6,rgb=(1.,.522,.208)):
        self.tint[sel,:3]=rgb
        self.tint[sel,3]=mix
        return self

    def shift(self,sel,delta):
        self.transform[sel,:3,3]+=delta
        return self

    def warp(self,sel,matrix):
        self.transform[sel]=matrix@self.transform[sel]
        return self

    def positions(self,keys):
        points=self.g.centers[keys]
        mat=self.transform[keys]
        return np.einsum("...ij,...j->...i",mat[...,:3,:3],points)+mat[...,:3,3]

    def attributes(self):
        data=np.empty((self.n,8,4),np.float32)
        data[:,:4]=self.transform.transpose(0,2,1)
        data[:,4,:3]=self.color
        data[:,4,3]=self.opacity
        data[:,5]=self.rough
        data[:,6]=self.tint
        data[:,7]=self.props
        return data


class Studio:
    def __init__(self,g,scale=1.3,width=1920):
        self.g=g
        self.ctx=c=gl.create_standalone_context(require=430)
        self.renderer=c.info["GL_RENDERER"]
        print("Renderer",self.renderer,flush=True)
        self.out=(width,round(width*9/16))
        self.size=tuple(round(s*scale) for s in self.out)
        self.scale=scale
        self.model=c.program(vertex_shader=MODEL_VERT,fragment_shader=getattr(g,"surface_shader",MODEL_FRAG))
        self.merger=c.program(vertex_shader=QUAD,fragment_shader=MERGE)
        self.resolve=c.program(vertex_shader=QUAD,fragment_shader=RESOLVE)
        self.buf=c.buffer(g.v)
        self.ib=c.buffer(g.index)
        self.dynamic=set()
        self.va=c.vertex_array(self.model,[(self.buf,"3f 3f 2f 1f","in_pos","in_normal","in_uv","in_id")],index_buffer=self.ib)
        self.state=c.texture((8,g.n),4,dtype="f4")
        self.state.filter=gl.NEAREST,gl.NEAREST
        self.batches=[c.buffer(reserve=g.commands.nbytes,dynamic=True) for _ in range(3)]
        self.tex=c.texture(g.atlas.shape[1::-1],3,g.atlas)
        self.tex.build_mipmaps(max_level=5)
        self.tex.filter=gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR
        self.tex.anisotropy=4
        self.quad=c.vertex_array(self.merger,[])
        self.full=c.vertex_array(self.resolve,[])
        self.layers=[]
        self.nbuf=[]
        self.colors=[]
        self.cleared=[False]*3
        for i in range(3):
            color=c.texture(self.size,4)
            color.filter=gl.NEAREST,gl.NEAREST
            meta=c.texture(self.size,4,dtype="f4")
            meta.filter=gl.NEAREST,gl.NEAREST
            meta.repeat_x=meta.repeat_y=False
            self.layers.append(c.framebuffer([color,meta],c.depth_renderbuffer(self.size)))
            self.nbuf.append(meta)
            self.colors.append(color)
            self.merger["art"+str(i)].value=i
            self.merger["z"+str(i)].value=3+i
        self.mixtex=c.texture(self.size,4)
        self.mixtex.repeat_x=self.mixtex.repeat_y=False
        self.mix=c.framebuffer([self.mixtex])
        self.dst=c.framebuffer([c.texture(self.out,4)])
        self.model["parts"].value=6
        self.model["art"].value=7
        self.resolve["picture"].value=0
        for p in self.merger,self.resolve:
            p["px"].value=tuple(1/s for s in self.size)
        self.resolve["aa"].value=.29 if scale>=1.4 else .16
        self.last_count=0
        ensure(c.error=="GL_NO_ERROR","graphics setup")

    def render(self,s,read=True,canvas=False):
        c=self.ctx
        cam=s.cam.calculate()
        for key in self.dynamic|set(s.streams):
            u,v=self.g.vertex_span[key]
            data=s.streams.get(key,self.g.v[u:v])
            ensure(data.shape==(v-u,9) and data.dtype==np.float32 and np.isfinite(data).all(),"deformation stream")
            self.buf.write(np.ascontiguousarray(data),offset=u*self.g.v.strides[0])
        self.dynamic=set(s.streams)
        self.state.write(s.attributes())
        self.state.use(6)
        self.tex.use(7)
        for p in self.model,self.merger:
            p["eye"].value=tuple(cam.eye)
            for name,axis in zip(("L","U","F"),cam.axes):
                if name in p:
                    p[name].value=tuple(axis)
        self.model["projection"].write(cam.matrix.T.astype(np.float32).tobytes())
        self.model["lamp"].value=tuple(norm(-.68*cam.axes[0]+.64*cam.axes[2]+np.array([.21,-.13,.88])))
        c.enable_only(gl.DEPTH_TEST)
        selected=s.opacity>=.002
        self.last_count=int(self.g.commands[selected,0].sum()//3)
        for i,buf in enumerate(self.layers):
            live=selected&(s.layer==i)
            if not np.any(live) and self.cleared[i]:
                continue
            buf.use()
            buf.clear(0.,0.,0.,0.,depth=1.)
            self.cleared[i]=not np.any(live)
            if self.cleared[i]:
                continue
            cmd=self.g.commands[live]
            self.batches[i].write(cmd)
            self.va.render_indirect(self.batches[i],mode=gl.TRIANGLES,count=len(cmd))
        c.disable(gl.DEPTH_TEST)
        self.mix.use()
        for i in range(3):
            self.colors[i].use(i)
            self.nbuf[i].use(i+3)
        merger=self.merger
        merger["f"].value=cam.f
        merger["axis"].value=cam.axis
        merger["fall"].value=.35
        merger["exposure"].value=s.exposure
        merger["fog"].value=s.bg
        merger["leftWheel"].value=s.left
        merger["rightWheel"].value=s.right
        merger["luma"].value=s.haze
        merger["shadows"].value=(*s.pivot,s.density)
        merger["floorMask"].value=(s.level,s.ground,getattr(s,"veil",0.),getattr(s,"limit",.4))
        self.quad.render(mode=gl.TRIANGLES,vertices=3)
        self.dst.use()
        self.mixtex.use(0)
        self.full.render(mode=gl.TRIANGLES,vertices=3)
        if not read:
            return
        if canvas:
            data=np.empty((*self.out[::-1],4),dtype=np.uint8)
            self.dst.read_into(data,components=4,alignment=1)
            ensure(c.error=="GL_NO_ERROR","draw canvas")
            return data
        data=self.dst.read(components=3,alignment=1)
        ensure(c.error=="GL_NO_ERROR","draw error")
        return np.frombuffer(data,dtype=np.uint8).reshape(*self.out[::-1],3)


def example(g,mode,index=0.):
    s=Stage(g)
    s.cam.az=mode*33.+31.+index
    s.cam.el=11.+mode
    if mode==0:
        s.show(g.std&g.body)
    if mode==1:
        s.show(g.std&g.body,.42,1,.25)
        s.show((g.modules==7)&g.std&g.body)
    if mode==2:
        s.show(g.std&g.body,.28,1,.68)
        s.show(g.modules==6,1.,0).mark(g.modules==6,.28)
    if mode==3:
        s.cam=Cam((15.,0.,180.),203.,35.+index,19.,.653,.505)
        s.show((g.modules==5)&g.body)
        s.ground=0.
    if mode==4:
        s.show(g.std&g.body)
        s.show((g.modules==5)&g.body,1.,0).mark((g.modules==5)&g.body,.33)
    return s


if __name__=="__main__":
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument("--width",default=1920,type=int)
    cli.add_argument("--scale",default=1.35,type=float)
    cli.add_argument("--count",default=11,type=int)
    cli.add_argument("--dest",default="look")
    args=cli.parse_args()
    t=time.perf_counter()
    g=Meshes()
    studio=Studio(g,args.scale,args.width)
    print("scene",time.perf_counter()-t,flush=True)
    path=WORK/args.dest
    path.mkdir(exist_ok=True,parents=True)
    for i in range(5):
        s=example(g,i)
        first=studio.render(s)
        cv2.imwrite(str(path/f"trial{i}.png"),cv2.cvtColor(first,cv2.COLOR_RGB2BGR))
        t=time.perf_counter()
        for j in range(args.count):
            still=studio.render(example(g,i,(j+1)*.6))
        print(i,"triangles",studio.last_count,"ms",round(1000*(time.perf_counter()-t)/args.count,1),flush=True)
