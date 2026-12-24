from pathlib import Path
import sys,time,math,argparse,json
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from assembly_film import *
from product_studio import transforms,head_yaw
from feature_ground import TrackFloor
from mathutils import Matrix,Vector
from shot_design import View,ease,ramp,mix
import assembly_sources as src

DATA=AS_BUILT/"feature"
def studio_lights(sc):
    lights={o.name.split()[0]:o for o in sc.objects if o.type=="LIGHT"}
    if len(lights)!=4:raise ValueError("boxes")
    rim=lights["Rim"]
    rim.data.specular_factor=.295
    rim.data.energy*=1.024
    rim.data.size_y*=1.17
    rim.data.size*=1.05
    lights["Fill"].data.energy*=.82
    lights["Top"].data.size_y*=1.06
    sc.view_settings.exposure=-.718
    ground=bpy.data.objects["Studio • floor"]
    p=ground.active_material.node_tree.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value=.407
    p.inputs["Coat Weight"].default_value=.094
    return ground

def choose(k,r):
    if r["is_outer_shell"]:return True
    if k.startswith(("Head_Diffuser","Head_SideLap","Head_Crown","Head_Rear","Head_Rim","Head_MicroSD","Shin_Metal","Shin_Wire_Lid","Wheel_Hub_Rotor_Return","Wheel_Hub_Return_Screws","Wheel_Power_Boot","Fastener_Yaw_","Head_Prime","Knee_Hinge","Knee_Gasket","Thigh_","Neck_","Head_Eye","Hip_Entry","Head_Acoustic","Battery_")):return True
    return exterior(k,r["document"],r)

def prepare(sc,a):
    tune(sc,a.samples,a.mode,a.width)
    sc.render.image_settings.file_format="PNG"
    sc.render.image_settings.color_mode="RGB"
    sc.render.image_settings.compression=11
    sc.render.fps=24
    sc.render.fps_base=1.
    sc.camera.data.dof.use_dof=False
    sc.render.use_overwrite=True
    sc.render.use_persistent_data=True
    sc.render.use_motion_blur=False
    return studio_lights(sc)

def publish(sc,a,records,source,draw,checks=None):
    out=DATA/a.job
    out.mkdir(exist_ok=True,parents=True)
    if (out/"shots.json").exists():raise ValueError("new take required")
    sc.render.filepath=str(out/"F####")
    sc.frame_start=1
    sc.frame_end=len(records)
    info=dict(model=sha(DOC),drawing=sc["freecad_sha256"],sources={str(p.relative_to(ROOT)):sha(p) for p in source+[Path(__file__)]},
        samples=a.samples,mode=a.mode,size=[sc.render.resolution_x,sc.render.resolution_y],frames={})
    start=time.monotonic()
    def apply(scene,deps=None):
        if not sc==scene:return
        stamp=scene.frame_current_final-1
        k=min(len(records)-1,max(0,round(stamp)))
        frame=records[k]
        draw(frame,stamp-k)
    def save(scene,deps=None):
        m=scene.frame_current
        frame=records[m-1]
        path=out/f"F{m:04d}.png"
        key=frame["group"]+"_"+str(frame["local"]).zfill(4)
        if key in info["frames"]:raise ValueError("duplicate frame")
        info["frames"][key]=dict(file=path.name,sha=sha(path),elapsed=round(time.monotonic()-start,3),readback=checks(frame) if checks else None)
        if m==1 or m%4==0 or m==len(records):dump(out/"shots.json",info)
        print("output",key,m,info["frames"][key]["elapsed"],flush=True)
    bpy.app.handlers.frame_change_pre.append(apply)
    bpy.app.handlers.render_write.append(save)
    sc.frame_set(1)
    bpy.ops.render.render(animation=True)
    if len(info["frames"])!=len(records):raise ValueError("frame count")

def selections(a,rows):
    entries=[]
    for code in a.shots:
        tag,*selection=code.split(":")
        target=rows[tag]
        take=[]
        if not selection:take=list(range(len(target)))
        else:
            for item in selection[0].split(","):
                digits=[int(n) for n in item.split("-")]
                take+=list(range(digits[0],digits[-1]+1))
        entries+=[target[i] for i in take]
    return entries

class Walker:
    def __init__(self,sc,assets,parts,tire):
        self.tire=tire
        self.members=[]
        self.steps=[]
        self.frame=sc
        self.base={}
        self.groups=defaultdict(list)
        self.wheel={}
        for col in bpy.data.collections:
            if col.get("tyre"):col.hide_render=col.hide_viewport=col.get("tyre")!=tire
        sub="Wheel_Standard_" if tire=="standard" else "Wheel_OffRoad_"
        for k,o in assets.items():
            r=parts[k]
            keep=active(k,tire) and choose(k,r)
            o.hide_viewport=o.hide_render=not keep
            if not keep:continue
            o.parent=None
            self.members.append(o)
            if k.startswith(sub+"Tread_"):
                self.steps.append(o)
                self.wheel[k]=field(o.data.vertices,"co","f4",3)
            m=r["motion"]
            self.groups[(src.side(k),m,head_yaw(r["document"],r))].append(o)
        if len(self.steps)!=2:raise ValueError("tires")
        print("draw",len(self.members),len(self.groups),sum(len(o.data.polygons) for o in self.members),flush=True)
        self.lights=[(o,o.location.copy()) for o in sc.objects if o.type=="LIGHT"]
    def pose(self,row):
        base,pairs=transforms(row)
        self.base=base
        angle=float(row["head"])
        for (sign,m,f),items in self.groups.items():
            world=pairs[sign].get(m,base)
            if f and angle:world=world@Matrix.Rotation(angle*f,4,"Z")
            for o in items:o.matrix_world=world
        z=max(0.,min(row["contact"]))
        for o,p in self.lights:
            o.location=p+Vector((0.,0.,z*U*.51))
    def readback(self,row):
        bottom=[]
        for o in self.steps:
            m=np.asarray(o.matrix_world)
            p=self.wheel[o.name]
            i=int(np.argmin(p@m[2,:3]))
            hit=(p[i]@m[:3,:3].T+m[:3,3])/U
            bottom.append(hit.tolist())
        gap=min(x[-1] for x in bottom)-min(row["bottom"])
        if abs(gap)>.065:raise ValueError(("tire vertices",row["group"],row["local"],gap))
        return dict(bottom=bottom,residual=gap,root_mm=[float(x/U) for x in self.base.translation])

def interpolate(seq,row,dt,shutter):
    if abs(dt)<1.e-6:return row
    j=row["local"]+(1 if dt>0. else -1)
    if j<0 or j>=len(seq):return row
    b=seq[j]
    span=abs(row["spin"][0]-b["spin"][0])
    u=abs(dt)*min(1.,.55/max(span*shutter,1.e-6))
    data=dict(row)
    for k in ("q","wheel","base","spin","bottom","head","xy","contact"):
        data[k]=((1.-u)*np.asarray(row[k])+u*np.asarray(b[k])).tolist()
    data["view"]=View(**row["view"]).blend(View(**b["view"]),u).__dict__
    return data

def road(a):
    doc=get(DATA/"road.json")
    if sha(DOC)!=doc["manifest"] or doc["program"]!=sha(ROOT/"scripts/feature_road.py"):raise ValueError("road plan changed")
    if any(sha(AS_BUILT/(k+".npz"))!=v for k,v in doc["sources"].items()):raise ValueError("road survey")
    rows={k:x["sequence"] for k,x in doc["shots"].items()}
    shots=selections(a,rows)
    tire,={r["tire"] for r in shots}
    sc,assets,parts,rig,pose=read()
    floor=prepare(sc,a)
    pilot=Walker(sc,assets,parts,tire)
    track=TrackFloor(floor,tire)
    if a.shutter>0.:
        sc.render.use_motion_blur=True
        sc.render.motion_blur_shutter=a.shutter
        if hasattr(sc.eevee,"motion_blur_steps"):sc.eevee.motion_blur_steps=1
    def apply(row,delta):
        data=interpolate(rows[row["group"]],row,delta,a.shutter) if a.shutter else row
        lens(sc,View(**data["view"]))
        pilot.pose(data)
        track.trace(data)
    def check(row):
        if a.shutter:pilot.pose(row)
        return pilot.readback(row)
    publish(sc,a,shots,[DATA/"road.json",ROOT/"blender/feature_ground.py",ROOT/"blender/product_studio.py"],apply,check)
def options():
    p=argparse.ArgumentParser()
    p.add_argument("--width",type=int,default=1920)
    p.add_argument("--samples",type=int,default=10)
    p.add_argument("--job",required=True)
    p.add_argument("--mode",default="fast")
    p.add_argument("--shots",nargs="+",required=True)
    p.add_argument("--shutter",type=float,default=0.)
    return p.parse_args(sys.argv[sys.argv.index("--")+1:])

if __name__=="__main__":road(options())
