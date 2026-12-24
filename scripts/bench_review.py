import json,sys,math,os
from pathlib import Path
import numpy as np
import cv2
import moderngl as gl
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad")]
from rig_motion import motion_frames,cast
from kinematics import STAND_HIP,STAND_KNEE
from torso_reference import shift
WORK=ROOT/"deliveries/video1_frames/engineering"

VERT="""#version 330
in vec3 vertex;
in vec3 normal;
in vec3 base;
uniform mat4 vp;
uniform mat3 camera;
out vec3 surface;
out vec3 n;
out float depth;
void main(){
    gl_Position=vp*vec4(vertex,1.);
    depth=gl_Position.z;
    n=normalize(camera*normal);
    surface=base;
}"""

FRAG="""#version 330
in vec3 surface;
in vec3 n;
in float depth;
out vec4 final;
void main(){
    vec3 a=normalize(n);
    if(a.z<0.)a=-a;
    vec3 k=normalize(vec3(-0.52,0.7,.53));
    vec3 side=normalize(vec3(.61,.33,-.67));
    vec3 r=reflect(vec3(0.,0.,-1.),a);
    vec3 m=surface*(.23+.67*max(dot(k,a),0.)+.35*max(dot(side,a),0.)+.19*a.z);
    m+=.17*pow(max(dot(k,r),0.),15.);
    m+=vec3(.18,.23,.28)*pow(max(dot(side,r),0.),27.);
    m+=.055*vec3(.83,.86,1.)*pow(1.-a.z,2.);
    final=vec4(m,1.);
}"""


def norm(q):
    return q/(np.linalg.norm(q,axis=-1,keepdims=True)+1.e-12)


def matrix(center,target,up,span,w,h):
    z=norm(np.array(target,'f'))
    x=norm(np.cross(up,z))
    y=np.cross(z,x)
    rotation=np.array([x,y,z])
    mat=np.eye(4)
    mat[:3,:3]=np.diag([2./span,2.*w/(span*h),-1/310])@rotation
    mat[:3,3]=-mat[:3,:3]@center
    return mat,rotation


def normals(v,i):
    f=v[i]
    area=np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0])
    e1=norm(np.roll(f,1,axis=1)-f)
    e2=norm(np.roll(f,-1,axis=1)-f)
    angles=np.arccos(np.clip((e1*e2).sum(axis=2),-1.,1.))
    t=(angles[:,:,None]*norm(area)[:,None,:]).reshape(-1,3)
    return norm(np.stack([np.bincount(i.ravel(),weights=q,minlength=len(v)) for q in t.T],axis=1))


def groups(path,keep=lambda p:True):
    src=WORK/path
    meta=json.loads((src/"assembly.json").read_text("utf-8"))
    packs=np.load(src/"assembly.npz")
    for p in meta["parts"]:
        if not keep(p):continue
        k=p["prefix"]
        v,i=packs[k+"v"],packs[k+"i"]
        yield p,v,i


def bare(job,legs=False,rear=True):
    cache=np.load(WORK/job/"diagnosis.npz")
    for pair in cache:
        if not pair.endswith("_v"):continue
        key=pair[:-2]
        if key=="guard":continue
        mat=dict(BodyBadge="#f04c20",Letter="#ffffff",screw="#313336",DockContact="#d6ab56",toe="#8a8e91",sponge="#16171a",tray="#d9d7cd",aft="#dad9d5",Plate="#434b55",Rib="#b8b7be",Seal="#15171c",gold="#d0ab55")
        paint=next((v for k,v in mat.items() if k.lower() in key.lower()),"#eeeee9")
        yield key,cache[pair],cache[key+"_f"],paint
    if rear:
        for p,v,i in groups("pack09",lambda r:r["id"].startswith(("Battery_Pack","Battery_Power","Battery_SOC","Battery_Quick","Battery_Grip","Battery_Bay","Battery_Indicator","Battery_Key","Battery_Data"))):
            if "guide_v" in cache and p["id"]=="Battery_Bay_Housing":continue
            yield p["id"],v+shift(),i,p["cmf"]["hex"]
    if legs:
        motion=motion_frames(.29547,.55213,side=1)
        for p,v,i in groups("flex02",lambda r:r["id"].endswith("Left") and r["is_outer_shell"] and "Standard" not in r["id"]):
            m=motion[p["motion"]]
            shape=cast(m,v)
            yield p["id"],shape,i,p["cmf"]["hex"]
            yield p["id"],shape*np.array([1,-1,1]),i[:,::-1],p["cmf"]["hex"]


class Bench:
    def __init__(self,w=900,h=600,aa=2):
        self.ctx=gl.create_standalone_context(require=330)
        self.program=self.ctx.program(vertex_shader=VERT,fragment_shader=FRAG)
        self.w=w;self.h=h;self.aa=aa
        self.frame=self.ctx.framebuffer(self.ctx.texture((w*aa,h*aa),3),self.ctx.depth_texture((w*aa,h*aa)))
        self.ctx.enable(gl.DEPTH_TEST)
        self.parts=[]

    def add(self,items):
        for key,v,i,mat in items:
            c=np.array(list(bytes.fromhex(mat.lstrip("#")[:6])),"f")/255.
            vn=normals(v,i)
            if len(i)<120000 and (key.startswith(("Battery_Pack","Rear_Service","Front_Torso","USB_")) or key in ("tray","optics","guide","flap","RibBlock","BodyBadge")):
                triangles=v[i]
                fn=norm(np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]))
                smooth=vn[i]
                split=((smooth*fn[:,None,:]).sum(2)<math.cos(math.radians(22.)))
                smooth[split]=np.broadcast_to(fn[:,None],smooth.shape)[split]
                vn=smooth.reshape((-1,3))
                v=triangles.reshape((-1,3))
                i=np.arange(len(v),dtype=np.int32).reshape((-1,3))
            buf=np.hstack([v,vn,np.broadcast_to(c,v.shape)]).astype("f")
            vbo=self.ctx.buffer(buf.tobytes())
            ibo=self.ctx.buffer(np.asarray(i,"i").tobytes())
            ob=self.ctx.vertex_array(self.program,[(vbo,"3f 3f 3f","vertex","normal","base")],ibo)
            self.parts.append((key,ob,vbo,ibo))

    def picture(self,direction,span=200.,center=(-10,0,0),up=(0.,0.,1.),use=lambda k:True):
        m,rot=matrix(center,direction,up,span,self.w,self.h)
        self.program["vp"].write(m.T.astype("f").tobytes())
        self.program["camera"].write(rot.T.astype("f").tobytes())
        self.frame.use()
        self.frame.clear(.117,.145,.167,depth=1.)
        for k,o,_,_ in self.parts:
            if use(k):o.render()
        h,w=self.h*self.aa,self.w*self.aa
        raw=np.frombuffer(self.frame.read(components=3,alignment=1),np.uint8).reshape(h,w,3)
        z=np.frombuffer(self.frame.depth_attachment.read(),np.float32).reshape(h,w)
        d=z*620.
        occ=np.zeros((h,w),np.float32)
        for i in (1,3,9,19):
            q=max(1,round(i*w/650))
            for a,b in ((q,0),(-q,0),(0,q),(0,-q)):
                dd=d-np.roll(d,(a,b),axis=(0,1))
                occ+=np.clip(dd*2/q,0.,1.)*np.exp(-np.abs(dd)*.043)
        col=np.clip(raw.astype(float)*(1.-.04*occ[:,:,None]),0,255).astype("u1")
        return cv2.resize(col[::-1,:,::-1],(self.w,self.h),interpolation=cv2.INTER_AREA)

    def release(self):
        for _,obj,a,b in self.parts:
            obj.release();a.release();b.release()
        self.parts.clear()


def show(job,label,legs=False):
    b=Bench(635,418)
    b.add(bare(job,legs))
    u=b.picture
    images=[u((1,-.99,.33)),u((-1.,.79,.37)),u((0.,1.,0.)),u((0.,0.,-1.),up=(0.,1.,0.)),u((1,0,0),134.,(5.,0.,0.)),u((-1.,.47,.11),169.,use=lambda k:not k.startswith("Battery"))]
    proof=np.vstack([np.hstack(images[i:i+2]) for i in range(0,6,2)])
    cv2.imwrite(str(ROOT/"deliveries/video1_preview"/(label+".jpg")),proof,[cv2.IMWRITE_JPEG_QUALITY,94])


if __name__=="__main__":show(sys.argv[1],sys.argv[2],len(sys.argv)>3)
