from pathlib import Path
import sys,time,hashlib,shutil,subprocess,json,math
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from field_sound import Text,CHALK,SILVER,heading,AA,blank,still
from shot_design import ease,ramp,envelope
from assembly_layout import STAGE,Plan,PANEL,AS_BUILT,get,sha,dump,transformed,local,offset,np,cv2
from assembly_director import DURATION,FPS,SETS,START,view
from slate_finish import finish
from functools import lru_cache
from dataclasses import asdict

W,H=1920,1080
FRAMES=STAGE/"edit"
JOBS=["loom08b","spread08c","planes08c","studio08c","loom08f","spread08f"]
SAMPLER=[0,26,58,81,106,130,155,180,204,225,251,275,303,345,374,401,435,462,485,508,546,583,617,640,664,690]
CUTS=[0,50,115,145,190,245,295,365,417,450,495,531,567,606,669,DURATION]

@lru_cache(16)
def gradient(width,level):
    x=np.clip((width-np.arange(width))/(width*.65),0.,1.)
    x=x*x*(3.-2.*x)*level
    scale=np.broadcast_to((1.-x)[None,:,None],(H,width,3))
    add=x[None,:,None]*np.array([28.,22.,17.])
    return np.ascontiguousarray(scale,"f4"),np.ascontiguousarray(np.broadcast_to(np.round(add),(H,width,3)),"u1")

def flag(img,width=720,strength=.91):
    scale,shift=gradient(width,strength)
    region=img[:,:width]
    cv2.multiply(region,scale,dst=region,dtype=cv2.CV_8U)
    cv2.add(region,shift,dst=region)

class Shot:
    def __init__(self):
        design=get(STAGE/"layout.json")
        self.p=Plan(tuple(design["spacing"]))
        d=get(PANEL)
        self.doc=d
        self.hash=sha(PANEL)
        self.take=sha(ROOT/"cad/assembly_take.py")
        if get(STAGE/"release_audit.json")["take"]!=self.take:raise ValueError("motion changed")
        self.ps=self.p.parts
        self.boards=len(d["boards"])
        if d["board_count"]!=self.boards:raise ValueError("PCB mismatch")
        self.count=len(self.ps)
        self.groups=len(d["top_modules"])
        self.cells=[r["detail"]["size"] for k,r in self.ps.items() if k.startswith("Cell_") and k.endswith("_Wrap")]
        self.lenses=sum(k.startswith("Head_Prime_Glass_") for k in self.ps)
        self.pinion=self.ps["Hip_Pinion_Right"]["detail"]["count"]
        self.driven=self.ps["Hip_Driven_Pulley_Right"]["detail"]["count"]
        self.planet=[r["detail"]["teeth"] for k,r in self.ps.items() if k.startswith("Knee_Planet") and k.endswith("_Right") and r.get("detail",{}).get("teeth")]
        self.coils=self.ps["Wheel_Hub_Motor_Core_Right"]["detail"]["coils"]
        self.magnets=self.ps["Wheel_Hub_Rotor_Magnets_Right"]["detail"]["count"]
        self.mass=d["official_mass_g"]*.001
        self.height=round(d["variants"]["standard"]["extents_mm"][2])
        self.atlas={}
        FRAMES.mkdir(exist_ok=True)
    def load(self,names=JOBS,test=False):
        out={}
        for name in names:
            direct=AS_BUILT/name
            path=direct/"shots.json"
            if not path.exists():continue
            data=get(path)
            if data["source"]!=self.hash:raise RuntimeError("stale model "+name)
            keep=None
            if not test and name=="planes08c":
                if data["engine"]!=sha(ROOT/"blender/assembly_cinema.py") or data["script"]!=sha(ROOT/"cad/assembly_director.py"):raise ValueError("section source revision")
                if any(view(int(q)).plane=="release" or row["progress"]!=0. for q,row in data["shots"].items()):raise ValueError("release in section")
            elif not test and self.take!=data["take"]:
                reuse=get(STAGE/"retakes.json")
                if (name not in ("loom08b","spread08c") or reuse["source"]!=self.hash or self.take!=reuse["take"] or reuse["previous"]!=data["take"]
                    or reuse["proof"]!=sha(ROOT/"scripts/assembly_pickups.py") or reuse["plan"]!=sha(STAGE/"layout.json")):raise RuntimeError("stale take "+name)
                keep=set(reuse["identical"])
            for k,row in data["shots"].items():
                f=int(k)
                if keep is not None and f not in keep:continue
                if f in out and not test:raise ValueError(("duplicate frame",name,f))
                if not test:
                    design=asdict(view(f))
                    stored=json.loads(json.dumps(design))
                    if any(row[t]!=v for t,v in stored.items()):raise ValueError((f,name,stored,row))
                out[f]=(direct/row["file"],row["sha"])
        self.atlas.update(out)
    def pos(self,k,shift=(0.,0.,0.)):
        r=self.p.ids[k]
        base=self.p.ref[r.peg]
        v=self.p.corners[k].mean(0)
        if r.shape:v+=offset(r,v[None],self.f.progress)[0]
        return transformed(v,base@local(r,self.f.progress,base))+shift
    def tip(self,k,shift=(0.,0.,0.)):
        return self.f.view.project(self.pos(k,shift))
    def label(self,img,i):
        f=self.f=view(i)
        name=f.name
        if name=="dock":flag(img,740,.72)
        elif name=="loom":flag(img,821,.956)
        elif name=="eyes":flag(img,764,.866)
        elif name in ("head","torso"):flag(img,644,.93)
        elif name in ("tooth","gears","motor"):flag(img,824,.931)
        elif name in ("section","surface","body","pack","home"):flag(img,736,.550)
        h=Text(i,img)
        x=78
        a=envelope(i,i-f.local-1,i-f.local+f.duration,5,5)
        if name=="body":
            a=1.-ease(i,44,50)
            h.top("Inside *Beni*","整机拆解",a,x,104,101,76)
            h.t("ASSEMBLY    /    08",x+3,350,"bold",35,a)
            h.block("Standing height","标准轮站姿",f"{self.height} mm",x+1,750,ease(i,4,12)*a,scale=1.16)
        if name=="pack":
            h.top("Release the *pack*","电池解锁",a,x,101,85,66)
            h.block("Battery pack","电池模组",f"{len(self.cells)} × {self.cells[0]}",x,739,a*ease(i,59,71),self.tip("Battery_Grip_Texture_Right"),scale=1.17)
        if name in ("dock","loom"):
            a=envelope(i,114,190,5,6)
            h.top("Power *board*","背部配电板",a,x,101,85,66)
            if i>=145:
                h.block("Leg harness","轮腿线束","供电  /  差分信号",x,651,envelope(i,144,190,6,6),self.tip("PDB_Port_L_HIP_Latch"),self.tip("PDB_Port_L_KNEE_Latch"),1.19)
        if name=="drive":
            h.top("Wheel *legs*","轮腿分离",a,71,68,82,62)
        if name=="eyes":
            h.top("Open the *head*","头部云台模组拆解",a,x,106,83,62)
            h.block("Eye lights","眼灯模组","灯板  /  扩散罩",x,629,a*ease(i,248,255),self.tip("Head_DiffuserR"),scale=1.15)
        if name=="spread":
            h.top("Exploded *view*","整机爆炸图",a,69,71,81,63)
            a*=ease(i,301,316)
            h.t(f"{self.groups} MODULES",1841,832,"bold",39,a,CHALK,True)
            h.t(f"{self.count:,} 个建模对象",1841,897,"cn",42,a,CHALK,True)
            h.t(f"{self.boards} 块电路板",1841,958,"cn",40,a,SILVER,True)
        if name in ("surface","section"):
            a=envelope(i,364,417,5,4)
            h.top("Cross *section*","整机纵剖",a,x,104,88,69)
            if name=="section":
                h.block("Pan axis","云台偏航","±270°",x,430,a*ease(i,377,383),self.tip("Head_Yaw_Rim"),scale=1.2)
        if name in ("head","torso"):
            h.top("Inside the *body*","内部堆叠",envelope(i,416,495,4,4),x,101,82,65)
            if name=="head":
                h.block("Lens stack","主摄镜组",f"{self.lenses} 片镜片",x,537,a,self.tip("Head_Prime_Glass_4"),scale=1.16)
            else:
                h.block("Cells","电池组",f"{len(self.cells)} × {self.cells[0]}",x,694,a,self.tip("Cell_1_Wrap"),scale=1.15)
        if name in ("tooth","gears","motor"):
            h.top("Wheel *drive*","轮腿剖视",envelope(i,494,606,5,5),x,101,84,66)
            if name=="tooth":
                h.block("Belt drive","髋部同步带",f"{self.pinion} 齿  /  {self.driven} 齿",x,701,a,self.tip("Hip_Driven_Pulley_Right",(-21.,0.,7.)),scale=1.17)
            elif name=="gears":
                h.block("Planet gears","膝部行星轮",f"{len(self.planet)} 颗  ·  单轮 {self.planet[0]} 齿",x,701,a,self.tip("Knee_Planet3_Right"),scale=1.17)
            else:
                h.block("Hub motor","轮毂电机",f"{self.coils} 槽  /  {self.magnets} 极",x,701,a,self.tip("Wheel_Hub_Motor_Core_Right",(-14.,0.,4.)),scale=1.17)
        if name=="home":
            a=ease(i,668,674)
            h.write(heading("Beni",117),x,108,a,key="Beni")
            h.t("ASSEMBLY    /    08",x,249,"bold",32,a)
            h.t("内部结构为工程推演",x,939,"cn",37,a)
        result,proof=h.result()
        return result,proof
    @lru_cache(maxsize=4)
    def base(self,i):
        path,expect=self.atlas[i]
        if sha(path)!=expect:raise IOError(path)
        rgb=still(path)
        if rgb.shape!=(H,W,3):rgb=cv2.resize(rgb,(W,H),interpolation=cv2.INTER_LANCZOS4)
        return finish(rgb)
    def frame(self,i):
        rgb=self.base(i).copy()
        if 369<=i<383:
            left=self.base(365)
            right=self.base(376)
            cut=int(696+1098*ramp(i,368,383))
            mask=np.clip((cut-np.arange(W)+4.)/8.,0.,1.)[None,:,None].astype("f4")
            rgb=np.rint(left*(1.-mask)+right*mask).astype("u1")
        return self.label(rgb,i)
    def sample(self,frames,raw=False):
        output=FRAMES/("pre" if raw else "final")
        output.mkdir(exist_ok=True)
        slides=[]
        for i in frames:
            if i not in self.atlas:continue
            rgb,info=self.frame(i)
            cv2.imwrite(str(output/f"edit{i:04}.jpg"),rgb,[1,97])
            slides.append(cv2.resize(rgb,(528,297),interpolation=cv2.INTER_AREA))
            print(i,len(info["boxes"]),end=" ",flush=True)
        if not slides:raise ValueError("no frames")
        if len(slides)%2:slides.append(np.zeros_like(slides[-1]))
        rgb=np.vstack([np.hstack(slides[i:i+2]) for i in range(0,len(slides),2)])
        cv2.imwrite(str(ROOT/"deliveries/video1_preview/edit08.jpg"),rgb,[1,97])

if __name__=="__main__":
    cv2.setNumThreads(2)
    job=Shot()
    if sys.argv[1]=="test":
        job.load(["test08b","test08c"],True)
        job.load()
        job.sample([int(i) for i in sys.argv[2:]],True)
    elif sys.argv[1]=="sample":
        job.load()
        job.sample([int(i) for i in sys.argv[2:]] or SAMPLER)
    elif sys.argv[1]=="layout":
        book=[job.label(blank(),i)[1] for i in range(DURATION)]
        dump(FRAMES/"labels.json",book)
        print("labels",len(book),"leader frames",sum(bool(r["points"]) for r in book))
