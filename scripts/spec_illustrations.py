import json, sys, hashlib, argparse
from pathlib import Path
import numpy as np
from PIL import Image
import moderngl as gl
root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root / "cad"))
from engineering_paths import archive
source = archive() / "assembly02"
book = root / "web/assets/models/parts_manifest.json"
cad = root / "cad/beni_assembly.FCStd"
index = source / "studio04/corners.json"
geometry = source / "studio04/corners.bin"
outline = source / "studio02/catalog.json"
output = root / "docs/assets/spec-002"
stage = source / "spec23"
def digest(f):
    with f.open("rb") as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()
def read(f):
    return json.loads(f.read_bytes())
def inventory():
    meta = read(book)
    data = read(index)
    if digest(cad) != meta["sources"]["cad"] or digest(book) != data["manifest"] or digest(geometry) != data["buffer"] or digest(outline) != data["geometry"]:
        raise ValueError("Mismatched FreeCAD scene, surface normals or parts map")
    parts = {p["id"]:p for p in meta["parts"]}
    pose = read(outline)["pose"]
    if not parts.keys() == pose["pegs"].keys() == data["items"].keys():
        raise ValueError("Incomplete assembly")
    return parts,pose,data["items"]
def buffer(tape,r):
    a,off = r["vertices"],r["offset"]
    v = np.ndarray((a,3),"<f4",buffer=tape,offset=off)
    base = off+a*12
    stride = 12 if r["images"] else 4
    n = np.ndarray((a,3),"i1",buffer=tape,offset=base,strides=(stride,1))
    ids = np.ndarray((r["triangles"]*3,),"<u4",buffer=tape,offset=base+a*stride)
    return v,n,ids
def local(v):
    return v[:,[0,2,1]]*np.float32([1,-1,1])

VERTEX = """#version 330
in vec3 position;
in vec3 normal;
in vec2 uv;
uniform mat4 basis;
uniform vec2 scale;
uniform float level;
out vec3 fn;
out vec2 tex;
out float depth;
out vec3 coord;
void main() {
    vec3 eye=(basis*vec4(position,1)).xyz;
    fn=mat3(basis)*normal;
    depth=eye.z;
    tex=uv;
    coord=position;
    gl_Position=vec4(eye.xy*scale,-eye.z/850.+(level>.5?-.48:.48),1.);
}
"""
G_BUFFER = """#version 330
in vec3 fn;
in float depth;
in vec3 coord;
in vec2 tex;
uniform float level;
uniform vec3 rgb;
uniform int kind;
uniform bool textured;
uniform float metal;
uniform sampler2D bitmap;
layout(location=0) out vec4 surface;
layout(location=1) out vec4 finish;
void main() {
    if (level>.5 && kind==3 && coord.x>-41. && coord.x< -10.1 && coord.y>17.2) discard;
    vec3 color=textured?texture(bitmap,tex).rgb:rgb;
    if (kind==1) {
        float rad=length(vec2(abs(coord.y)-29.65,coord.z-77.65))/19.84;
        color=mix(vec3(1.,.993,.957),vec3(.6,.709,.786),smoothstep(.32,1.04,rad));
    }
    if (kind==2) color=vec3(.18,.38,.48);
    if (level>1.5) color=mix(color,vec3(.97,.347,.12),.76);
    vec3 n=normalize(fn);
    surface=vec4(n.z<0.?-n:n,depth+350.);
    finish=vec4(color,(level>.5?.5:0.)+.42*metal);
    if (level>.5 && kind==1) finish.a=1.;
}
"""
SCREEN = """#version 330
void main() {
    vec2 v=vec2((gl_VertexID << 1) & 2,gl_VertexID & 2);
    gl_Position=vec4(2.*v-1.,0.,1.);
}
"""
ILLUSTRATION = """#version 330
uniform sampler2D g;
uniform sampler2D f;
uniform float mm;
uniform float pen;
uniform bool colored;
out vec4 drawing;
vec4 surf(ivec2 p) {return texelFetch(g,clamp(p,ivec2(0),textureSize(g,0)-1),0);}
void main() {
    ivec2 p=ivec2(gl_FragCoord.xy);
    vec4 s=surf(p);
    vec4 c=texelFetch(f,p,0);
    bool activePart=c.a>.49;
    float shadow=0.;
    float ink=0.;
    float trim=0.;
    float boundary=0.;
    vec3 n=s.xyz;
    for (int k=0;k<8;k++) {
        float a=float(k)*.78539816;
        ivec2 pp=p+ivec2(round(vec2(cos(a),sin(a))*pen));
        vec4 t=surf(pp);
        float diff=abs(s.w-t.w);
        bool neighbor=texelFetch(f,clamp(pp,ivec2(0),textureSize(f,0)-1),0).a>.49;
        if ((s.w<1.)!=(t.w<1.)) boundary=1.;
        if (neighbor!=activePart) trim=1.;
        ink=max(ink,max(smoothstep(2.5,9.,diff/mm/pen),smoothstep(.132,.385,1.-dot(n,t.xyz))));
    }
    if (s.w<1.) {
        drawing=vec4(mix(vec3(1.),vec3(.65,.715,.749),boundary*.57),1.);
        return;
    }
    float seed=fract(52.982*fract(dot(vec2(p),vec2(.06711,.005837))));
    for(int k=0;k<24;k++) {
        float a=float(k)*2.399963+6.28319*seed;
        float r=(1.4+pow((float(k)+.38)/24.,1.9)*45.)*pen;
        ivec2 d=ivec2(round(r*vec2(cos(a),sin(a))));
        vec4 t=surf(p+d);
        vec3 v=vec3(vec2(d),(t.w-s.w)/mm);
        float ao=clamp(dot(n,normalize(v))-.045,0.,1.);
        shadow+=ao*(1.-smoothstep(20.*pen,150.*pen,length(v)));
    }
    shadow=clamp(shadow/13.,0.,.86);
    if (!activePart) {
        vec3 col=vec3(.992,.995,1.)-vec3(.042,.032,.025)*(1.-n.z*.63-n.y*.37)-vec3(.09,.07,.04)*shadow;
        col=mix(col,vec3(.40,.49,.56),max(ink*.81,boundary));
        drawing=vec4(col,1.);
        return;
    }
    float m=(c.a-.5)/.42;
    float key=max(0.,dot(n,normalize(vec3(-.53,.8,.73))));
    float fill=max(0.,dot(n,normalize(vec3(.93,.41,.22))));
    float back=max(0.,dot(n,normalize(vec3(.25,.75,-.42))));
    vec3 view=vec3(0.,0.,1.);
    vec3 ray=reflect(-view,n);
    float rim=pow(clamp(1.-n.z,0.,1.),3.);
    float reflection=.36*exp(-pow(abs(ray.y-.56)*5.1,2.))+.33*exp(-pow(abs(ray.x+.73)*5.,2.))+.12*exp(-pow(abs(ray.y+.35)*18.,2.));
    float gloss=pow(max(dot(n,normalize(vec3(-.41,.61,1.56))),0.),55.);
    vec3 albedo=pow(c.rgb,vec3(2.2));
    vec3 diffuse=vec3(.235,.262,.291)+key*vec3(.84,.81,.754)+fill*vec3(.392,.433,.481)+back*.36;
    vec3 col=albedo*mix(diffuse,vec3(.36,.42,.49)+reflection*1.36,m);
    col+=vec3(.91,.956,1.)*(rim*.095+(.035+m*.51)*reflection+(.080+.12*m)*gloss);
    col=pow(max(col,vec3(.0004)),vec3(1./2.2));
    col=min(col,vec3(.984,.978,.971))*(1.-.77*shadow);
    if(c.a>.97)col=c.rgb;
    col=mix(col,vec3(.071,.131,.183),ink*.33);
    if(colored && trim>.5)col=mix(col,vec3(.862,.305,.11),.76);
    drawing=vec4(col,1.);
}
"""

def camera(az,el):
    a,e=np.deg2rad((az,el))
    eye=np.array([np.cos(a)*np.cos(e),np.sin(a)*np.cos(e),np.sin(e)])
    u=np.array([-np.sin(a),np.cos(a),0])
    return np.stack((u,np.cross(eye,u),eye))
def surface_material(r,mapper):
    material = r["material_key"]
    tint = tuple(v/255. for v in bytes.fromhex(r["cmf"]["hex"].strip("#")))
    kind = {"LED_EYE_EMISSIVE":1,"OPTICAL_GLASS":2}.get(material,0)
    if r["id"] in ("Knee_Spring_Suspension_Left","Knee_Slider_Left"):kind=3
    return (tint, r["cmf"]["metalness"], kind, mapper)
def assembly_frame(pose,k):
    return np.asarray(pose["global_mm"][pose["pegs"][k]])
def section(k,p):
    return p["parent_group"].startswith("Head_")
def leg(k,p):
    return p["parent_group"].startswith(("Left_","Right_"))
def battery(k,p):
    return p["parent_group"]=="Mod_02_Battery_Pack"
def deck(k,p):
    return p["parent_group"].startswith("Mod_04")
def belly(k,p):
    return p["parent_group"]=="Mod_05_Front_Perception"
def aerial(k,p):
    return p["motion"] in {"head_radio","card_UWB"} or k.startswith(("PCB_CPU_U5_","Head_UWB"))
def bridge(k,p):
    return p["motion"] in {"card_CPU","card_ISP","card_Sensor","ribbon_Bridge","ribbon_Image"}
def skin(k,p):
    return True
def filter_group(*names):
    return lambda k,p:p['motion'] in names
def mark(*prefix):
    return lambda k,p:k.startswith(prefix)
def split(k,p):
    return p["parent_group"].startswith(("Head_","Mod_01","Mod_03"))
class Press:
    def __init__(self,width,height,ss):
        self.limits=width,height
        self.ss=ss
        ctx=self.ctx=gl.create_standalone_context(require=330)
        self.native,self.pose,self.index=inventory()
        self.tape=np.memmap(geometry,mode="r",dtype="u1")
        self.gpu={}
        self.maps={}
        self.geom=ctx.program(vertex_shader=VERTEX,fragment_shader=G_BUFFER)
        self.frag=ctx.program(vertex_shader=SCREEN,fragment_shader=ILLUSTRATION)
        self.frag["g"]=0
        self.frag["f"]=1
        self.quad=ctx.vertex_array(self.frag,[])
        dims=(width*ss,height*ss)
        self.g=ctx.texture(dims,4,dtype="f4")
        self.f=ctx.texture(dims,4)
        self.depth=ctx.depth_renderbuffer(dims)
        self.fb=ctx.framebuffer([self.g,self.f],self.depth)
        self.paper=ctx.simple_framebuffer(dims)
        self.solid=ctx.texture((1,1),3,b"\xff\xff\xff")
    def assemble(self,k):
        if k in self.gpu:return self.gpu[k]
        ctx=self.ctx
        p=self.native[k]
        r=self.index[k]
        v,n,ids=buffer(self.tape,r)
        data=np.empty((len(v),8),"f4")
        data[:,:3]=local(v)
        data[:,3:6]=local(n)/127.
        tex=None
        images=tuple(r["images"])
        if images:
            data[:,6:]=np.ndarray((len(v),2),"<i4",buffer=self.tape,offset=r['offset']+len(v)*12+4,strides=(12,4))/32767.
            if images not in self.maps:
                layers=[]
                for name in images:
                    with Image.open(root/name) as raw:
                        rgb=raw.convert("RGB")
                        rgb.thumbnail((1280,1280),Image.Resampling.LANCZOS)
                        layers.append(rgb)
                w,h=max(i.width for i in layers),max(i.height for i in layers)
                atlas=b"".join(i.resize((w,h),Image.Resampling.LANCZOS).tobytes() for i in layers)
                tex=ctx.texture((w,h*len(layers)),3,atlas)
                tex.repeat_x=tex.repeat_y=False
                tex.build_mipmaps()
                self.maps[images]=tex
            tex=self.maps[images]
        else:data[:,6:]=0.
        obj=ctx.vertex_array(self.geom,[(ctx.buffer(data),"3f 3f 2f","position","normal","uv")],ctx.buffer(ids))
        self.gpu[k]=obj,surface_material(p,tex)
        return self.gpu[k]
    def project(self,shot,frame=None):
        az,el,center,span,focus,context,accent,mode,extra=shot
        a=camera(az,el)
        view=np.eye(4)
        view[:3,:3]=a
        view[:3,3]=-a@center
        w,h=self.limits
        self.fb.use()
        self.fb.clear(0,0,0,0,depth=1.)
        self.ctx.enable_only(gl.DEPTH_TEST)
        pp=self.geom
        pp["scale"].value=(2./span,2.*w/h/span)
        tags=[]
        focused=[]
        for k,p in self.native.items():
            if p['variant']=="offroad":continue
            active=focus(k,p)
            if active:
                if mode=="shell" and not self.index[k]["display"]:continue
                if mode=="outside" and not self.index[k]["outside"]:continue
            elif not (context(k,p) and (self.index[k]["display"] or mode=="inside")):continue
            m=assembly_frame(self.pose,k) if frame is None else frame(k,p)
            if extra is not None:m=extra(k,p,m)
            obj,(tint,metal,kind,tex)=self.assemble(k)
            pp["basis"].write((view@m).T.astype("f4").tobytes())
            pp["level"].value=float((2 if accent(k,p) else 1) if active else 0)
            pp["rgb"].value=tint
            pp["kind"].value=kind
            pp["textured"].value=tex is not None
            pp["metal"].value=metal
            (tex or self.solid).use(0)
            obj.render(gl.TRIANGLES)
            tags.append(k)
            if active:focused.append(k)
        if not focused:raise ValueError("Empty selection")
        self.paper.use()
        self.ctx.enable_only(0)
        self.g.use(0)
        self.f.use(1)
        self.frag["pen"].value=max(1.,self.ss*.81*w/700.)
        self.frag["mm"].value=span/(w*self.ss)
        self.frag["colored"].value=len(tags)>len(focused)
        self.quad.render(gl.TRIANGLES,vertices=3)
        extent=(w*self.ss,h*self.ss)
        pic=Image.frombytes("RGB",extent,self.paper.read(components=3,alignment=1),"raw","RGB",0,-1)
        pick=np.frombuffer(self.fb.read(attachment=1,components=4,alignment=1),dtype="u1").reshape(extent[1],extent[0],4)[::-1,:,3]>124
        y,x=np.nonzero(pick)
        rect=[int(px//self.ss) for px in (x.min(),y.min(),x.max(),y.max())]
        record=dict(count=len(focused),silhouette=len(tags)-len(focused),bounds=rect,coverage=round(pick.mean(),4),parts=focused)
        return pic.resize((w,h),Image.Resampling.LANCZOS),record
    def release(self):
        self.ctx.release()
def empty(k,p):
    return False
def frame(az,el,center,span,focus,context=skin,accent=empty,mode="detail",extra=None):
    return az,el,center,span,focus,context,accent,mode,extra
def plates():
    left=lambda k,p:leg(k,p) and k.endswith("_Left")
    drive=lambda k,p:k.endswith("_Left") and p["motion"] in {"pulley","belt","driver","driver_cage"}
    linkage=lambda k,p:k.startswith("Knee_") and k.endswith("_Left") and (k=="Knee_Rocker_Left" or (p["motion"] in {"coil","rocker","slider","rod","coupler","crank","planet1","planet2","planet3","planet4","knee_motor"}))
    ears=lambda k,p:p["motion"] in {"card_Mic1","card_Mic2","card_Mic3","mic_stack","ribbon_Mic1","ribbon_Mic2","ribbon_Mic3"}
    lighting=lambda k,p:p["motion"] in {"card_EyeR","card_EyeL","ribbon_LightR","ribbon_LightL"}
    casings=lambda k,p:k.startswith(("Main_Structural_Frame","Central_Hip_Motor_Bracket","Battery_Bay_Housing"))
    cells=lambda k,p:k.startswith(("Cell_","Pack_Bridge","Pack_Tap","Pack_Cradle"))
    leftfront=lambda k,p:k.endswith("_Left") and k.startswith(("Hip_ESC_","Knee_ESC_","Wheel_ESC_"))
    wheel=lambda k,p:p["motion"] in {"wheel","hub"} and k.endswith("_Left")
    frontbox=lambda k,p:k.startswith("Hip_ESC_") and k.endswith("_Left")
    torso=lambda k,p:p["parent_group"].startswith(("Mod_01","Mod_03","Mod_04"))
    body=lambda k,p:torso(k,p) or leg(k,p)
    traction=lambda k,p:leg(k,p) and k.endswith("_Left") and k.startswith(("Wheel_Hub_","Wheel_Star_")) and not any(i in k for i in ("Cup","Cowl","Cap","Return","Lip"))
    return {
        "standing":frame(30,13,(3,0,108),327,skin,empty,mode="shell"),
        "legs":frame(61,8,(7,0,104),354,left,skin,mode="shell"),
        "pack":frame(143,16,(-6,0,108),330,battery,skin,mode="shell"),
        "cells":frame(-38,31,(-53,0,106),137,cells,battery),
        "bms":frame(159,23,(-62,0,107),133,mark("BMS_"),battery,mark("BMS_U1","BMS_U2")),
        "cpu":frame(-48,70,(10,0,191),158,filter_group("card_CPU"),section,mark("PCB_CPU_U1_Case")),
        "isp":frame(34,63,(10,0,181),165,filter_group("card_ISP"),section,mark("PCB_ISP_U1_Case")),
        "stack":frame(45,14,(19,0,187),153,bridge,section),
        "cooling":frame(153,30,(18,0,184),162,filter_group("head_rotor","head_blower","head_sink","isp_sink"),section),
        "stereo":frame(16,-13,(27,0,108),194,lambda k,p:belly(k,p) and p["motion"]!="tail_Inertial" and not k.startswith(("Inertial","PCB_IMU")),torso),
        "inertia":frame(-19,-44,(10,0,84),136,mark("Inertial_","PDB_JF2_","PCB_IMU"),torso,mark("Inertial_Mezzanine_IMU")),
        "optics":frame(23,15,(21,0,184),146,lambda k,p:p['parent_group']=="Head_Imager" or p['motion']=='card_Sensor',section),
        "radio":frame(-16,49,(15,0,186),157,aerial,section,mark("PCB_UWB_U1_Case","PCB_CPU_U5_Case")),
        "uwb":frame(11,65,(40,0,188),85,filter_group("card_UWB"),section,mark("PCB_UWB_U1_Case")),
        "audio":frame(20,51,(18,0,188),164,ears,section),
        "sound":frame(-25,-38,(25,0,176),141,filter_group("speaker"),section),
        "lights":frame(20,12,(22,0,188),139,lighting,section),
        "board":frame(163,15,(2,0,110),176,filter_group("board"),torso,mark("PDB_U1","PDB_U2")),
        "distribution":frame(-156,-19,(2,0,113),179,deck,torso,mark("PDB_U1","PDB_U2")),
        "wheels":frame(115,11,(-8,0,63),248,wheel,body,mode="shell"),
        "belt":frame(78,13,(19,30,108),145,drive,body,mark("Hip_Pinion")),
        "knee":frame(87,6,(-26,60,105),137,linkage,left,mark("Knee_Coil","Knee_Rocker_Pin","Knee_Drive_Crank")),
        "drive":frame(-66,17,(2,32,77),222,leftfront,left,lambda k,p:"_U1" in k or "_U2" in k),
        "esc":frame(-80,16,(34,4,99),54,frontbox,mark("Hip_Drive_Motor_Left","Central_Hip_Motor_Bracket","Hip_Pinion_Left","Hip_Stator_Laminations_Left"),mark("Hip_ESC_U1","Hip_ESC_U2"),mode="inside"),
        "rotor":frame(-66,19,(0,70,40),76,traction,left,mark("Wheel_Hub_Stator_Core_")),
        "yaw":frame(-38,13,(13,0,158),118,lambda k,p:p["parent_group"].startswith(("Head_Yaw","Head_Electronics_Yaw","Head_Electronics_Encoder")),split),
        "frame":frame(38,20,(8,0,105),343,casings,skin),
        "cross":frame(-122,15,(7,0,108),315,lambda k,p:deck(k,p) or p["motion"].startswith(("tail_","loom_","yaw_pigtail","yaw_spiral","card_Yaw")) or k.startswith(("BMS_","Battery_9Pin_","Battery_Link_","Conn_Battery_","Inertial_","Vision_Ribbon","PCB_IMU_","Head_Power_","Head_Flex_","PCB_CPU_")),skin),
    }
def engine(q,root_mm):
    from rig_motion import move,rotate,motion_frames
    base=move(root_mm[0],0,root_mm[1])@rotate(q[2])
    arms={s:motion_frames(q[3],q[4],spin=q[5]-q[2],side=s,base=base) for s in (-1,1)}
    def link(k,p):
        return arms[-1 if k.endswith("_Right") else 1].get(p["motion"],base)
    return link

def unfold(dest,sample):
    landing=source/"contact03u.npz"
    expected=read(book.parent/"checks/trajectories.json")["files"]["contact03u"]
    if digest(landing)!=expected:raise ValueError("Contact trajectory does not match release")
    dest.mkdir(parents=True,exist_ok=True)
    pkg=Press(560,440,2)
    sampledir=stage/(dest.name+"-frames")
    sampledir.mkdir(parents=True,exist_ok=True)
    shot=plates()["legs"]
    ref=pkg.pose["attitude"]
    placement=engine([0.,0.,0.,*ref["joints_rad"],0.],[-ref["axle_mm"][0],-ref["lo"][2]])
    for k,p in pkg.native.items():
        if p["display_default"] and pkg.index[k]["display"] and not np.allclose(placement(k,p),assembly_frame(pkg.pose,k),rtol=0.,atol=1e-6):
            raise ValueError(k+" initial position")
    with np.load(landing) as batch:
        t=batch["t"]
        frames=np.unique(np.around(np.linspace(0,len(t)-1,8 if sample else 44)).astype(int))
        checkpoints=[]
        for j,i in enumerate(frames[::-1]):
            q=batch["q"][:,i]
            root_mm=batch["root"][:,i]*1000.
            pose=engine(q,root_mm)
            for side in ("Left","Right"):
                k="Wheel_Standard_Tread_"+side
                error=np.linalg.norm(pose(k,pkg.native[k])[[0,2],3]-q[:2]*1000.)
                if error>1.e-5:raise ValueError(("Unbound wheel",i,error))
            image,rec=pkg.project(shot,pose)
            if sample or j in [0,15,28,43]:image.save(sampledir/(str(j)+".png"))
            x,y,X,Y=rec['bounds']
            if min(x,y,image.width-X,image.height-Y)<6:raise ValueError(("Legs off paper",j,rec['bounds']))
            checks=np.array(image)
            if np.min(np.concatenate((checks[:3].ravel(),checks[-3:].ravel(),checks[:,:3].ravel(),checks[:,-3:].ravel())))<215:
                raise ValueError(("Framing",int(i)))
            checkpoints.append(dict(frame=j,source=int(i),timestamp=float(t[i]),angle=q[3:5].tolist(),bounds=rec["bounds"]))
            if j==0:first=image
            if not sample:
                image.save(sampledir/f"leg-{j:03}.png")
            if j%5==0 or sample:print(j,int(i),rec['bounds'],flush=True)
    pkg.release()
    if not sample:
        import subprocess
        file=dest/"unfold.gif"
        stream="[0:v]split=2[fold][copy];[copy]trim=start_frame=1:end_frame=43,reverse,setpts=PTS-STARTPTS[r];[fold]setpts=PTS-STARTPTS[f];[f][r]concat=n=2:v=1:a=0,split[video][shade];[shade]palettegen=max_colors=256:reserve_transparent=0[table];[video][table]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle[final]"
        subprocess.run(["ffmpeg","-loglevel","error","-y","-framerate","20","-i",str(sampledir/"leg-%03d.png"),"-filter_complex",stream,"-map","[final]","-fps_mode","passthrough","-loop","0","-final_delay","65",str(file)],check=True)
        pages=Image.open(file)
        if pages.n_frames!=2*len(frames)-2:raise ValueError(("Playback duration changed",pages.n_frames))
        first.save(dest/"unfold.png",optimize=True)
        report=dict(sha=digest(file),cycle=pages.n_frames,source=expected,selection=checkpoints)
        (stage/(dest.name+"-unfold.json")).write_text(json.dumps(report,indent=1),encoding="utf8")
        print(file,pages.n_frames,digest(file),flush=True)

def stills(dest,names,dim,ss):
    dest.mkdir(parents=True,exist_ok=True)
    pkg=Press(*dim,ss)
    shots=plates()
    summary=dict(assembly=digest(cad),manifest=digest(book),sheets={})
    for key in names or [item for item in shots if item!='legs']:
        img,meta=pkg.project(shots[key])
        x,y,X,Y=meta["bounds"]
        if min(x,y,img.width-X,img.height-Y)<5:
            raise ValueError(("Subject clipped",key,meta["bounds"]))
        name=dest/(key+".png")
        img.save(name,optimize=True)
        summary["sheets"][key]=dict(sha=digest(name),**meta)
        print(key,meta["bounds"],meta["coverage"],meta["count"],meta["silhouette"],flush=True)
    (stage/(dest.name+"-plates.json")).write_text(json.dumps(summary,indent=1),encoding="utf8")
    pkg.release()
if __name__=="__main__":
    arg=argparse.ArgumentParser()
    arg.add_argument("--preview")
    arg.add_argument("--motion",action="store_true")
    arg.add_argument("--only",nargs="*")
    args=arg.parse_args()
    if args.preview and (not args.preview.isalnum() or not args.preview.isascii()):
        arg.error("Use letters or digits as preview name")
    if not args.preview and args.only:
        arg.error("--only works with --preview")
    dest=stage/args.preview if args.preview else output
    if args.motion:unfold(dest,bool(args.preview))
    else:stills(dest,args.only,(620,488) if args.preview else (900,708),2)
