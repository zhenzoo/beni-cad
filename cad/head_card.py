from shop import *
from industrial import line,arc,bezier
from collections import defaultdict,Counter
from pathlib import Path
from functools import lru_cache
import json
import hashlib
import numpy as np
from params import MATERIALS
import Mesh

FILES=Path(__file__).resolve().parent/"mfg_parts"
BOARD=FILES/"head"
from engineering_paths import archive as archive_root
PANELS=archive_root()/"head01/laminate"
TABLE=json.loads((FILES/"head_packages.json").read_text("utf8"))
DESIGN="Engineering design located from camera, LED pupils, rear access cover and antenna exhibits. No OEM head board photograph or netlist."
SOURCE="open_ineb, RDK X5 V1P2 and EVB STEP, Mondo FCC antenna files, package datasheets in head_packages"
MODELS={"CPU":"推理与通信","ISP":"成像与存储","Sensor":"感光","EyeL":"左灯眼","EyeR":"右灯眼","Mic1":"左拾音","Mic2":"右拾音","Mic3":"后拾音","UWB":"超宽带测向","Yaw":"偏航驱动","Encoder":"换相检测"}
GROUP="Mod_05_Head_And_Gimbal"
STOP={"X5","A350","OV50H"}
ZPAD=-.01292
def disk(u,v,r,z0,z1):
    return Part.makeCylinder(r,z1-z0,V(u,v,z0),Z)

def rim(u,v,r,inside,z0,z1):
    if not r>inside>0:raise ValueError((u,v,r,inside))
    return disk(u,v,r,z0,z1).cut(disk(u,v,inside,z0-.11,z1+.11))

def plate(x,y,w,h,z0,z1,r=0.,all_edges=False):
    base=box(x-w*.5,y-h*.5,z0,x+w*.5,y+h*.5,z1)
    if r:
        lim=min(w,h,z1-z0 if all_edges else 100)
        return round_edges(base,min(.448*lim,r),None if all_edges else lambda e:e.BoundBox.ZLength>1.e-6)
    return base

def profile(points,z,d):
    path=[V(x,y,z) for x,y in points]
    return Part.Face(Part.makePolygon(path+[path[0]])).extrude(Z*d)

def moved(q,xyz):
    return q.translated(V(*xyz))

def turned(q,a):
    return q.rotated(O,Z,a) if a else q

def offset(q,u,v,z=0.):
    return q.translated(V(u,v,z))

def bop(q,axis,turn):
    cp=q.copy()
    if turn:cp.rotate(O,axis,turn)
    return cp

def plane_map(p):
    if p["orient"]=="Z":r=App.Rotation(Z,90)
    elif p["orient"]=="X":r=App.Rotation(V(1,1,1),120.)
    else:raise KeyError()
    return App.Placement(V(*p["loc"]),r)

def assign(shape,pose):
    obj=shape.copy()
    obj.Placement=pose.multiply(obj.Placement)
    return obj

def local_to_part(x,y,p):
    a=p["angle"]%360
    c,s={0:(1,0),90:(0,1),180:(-1,0),270:(0,-1)}[a]
    u,v=x-p["u"],y-p["v"]
    return (c*u+s*v)*(-1 if p["layer"] else 1),-s*u+c*v

def place_body(p,t):
    t=(.5*t)*(-1 if p["layer"] else 1)
    r=App.Rotation(Z,p["angle"])
    if p["layer"]:r=r.multiply(App.Rotation(Y,180))
    return App.Placement(V(p["u"],p["v"],t),r)

def combine(pieces):
    if not pieces:raise ValueError("empty group")
    return pieces[0] if len(pieces)==1 else Part.makeCompound(pieces)

class Deck:
    def __init__(self,doc,reg,group,c,cmf):
        self.doc=doc
        self.reg=reg
        self.c=c
        self.k=c['id']
        self.g=group
        self.cmf=cmf
        self.name="PCB_"+self.k+"_"
        self.pose=plane_map(c)
        self.final=defaultdict(list)
        self.inputs=defaultdict(list)
        self.boundaries={}
        self.pads=defaultdict(list)
        self.defs={}
        for a in c['pads']:self.pads[a["ref"]].append(a)
        self.core=self.name+"Core"

    def add(self,tag,material,title,shape,process="锡膏印刷与回流焊",mates=None,joint="soldered",detail=None,code=""):
        if material not in MATERIALS:raise KeyError(material)
        key=self.name+tag
        if self.doc.getObject(key) is not None:raise KeyError(key)
        shape=assign(shape,self.pose)
        anchors=[self.core] if mates is None else mates
        ob=self.reg.add_part(self.g,key,shape,MODELS[self.k]+" · "+title,"head_electronics",material,process,"compute_elec",
                 explode=(0.,0.,9.),mating_targets=anchors,load_bearing=False,joint_type=joint,ref_ids=["REF-04","REF-06"])
        r=self.reg.items[-1]
        if ob.Name!=key or not r["valid"]:raise RuntimeError((key,ob.Name))
        self.label(ob,r,detail or {},code)
        return ob

    def label(self,ob,r,detail,code=""):
        motion="card_"+self.k
        scope=self.c.get("rationale",DESIGN) if self.k in ("Yaw","Encoder") else DESIGN
        basis=self.c.get("evidence",SOURCE)
        r.update(motion=motion,card=self.k,evidence=basis,confidence=scope,detail=detail,device=code)
        for k,v in {"KinematicGroup":motion,"EvidenceSource":basis,"EvidenceScope":scope,"Board":self.k,"RefDes":code}.items():
            ob.addProperty("App::PropertyString",k,"Motion" if k=="KinematicGroup" else "Engineering")
            setattr(ob,k,v)
        ob.addProperty("App::PropertyStringList","MountingTargets","Engineering").MountingTargets=r["mating_targets"]
        if "ref" in detail:
            ob.addProperty("App::PropertyString","Package","Fit").Package=detail["pkg"]
            ob.addProperty("App::PropertyString","BoardFace","Fit").BoardFace="B" if detail["layer"] else "F"
            ob.addProperty("App::PropertyAngle","RotationOnBoard","Fit").RotationOnBoard=detail["angle"]
            ob.addProperty("App::PropertyLength","DeviceHeight","Fit").DeviceHeight=detail["height"]
            ob.addProperty("App::PropertyStringList","PadNets","Fit").PadNets=[str(q["pin"])+" = "+q["net"] for q in self.pads[detail["ref"]]]
    def foil(self):
        k=self.k
        data=json.loads((PANELS/(k+".json")).read_text("utf8"))
        self.digest=data
        self.proto={}
        self.repeated=defaultdict(list)
        loc=BOARD/(k+".json")
        if hashlib.sha256(loc.read_bytes()).hexdigest()!=data["source_sha256"]:raise ValueError(k+" layer source")
        with np.load(PANELS/(k+".npz")) as bank:
            for suffix,row in data["items"].items():
                key=self.name+suffix
                v=bank[suffix+"v"];i=bank[suffix+"i"]
                self.mesh(k,suffix,row,v,i)
    def mesh(self,k,suffix,row,v,i):
        key=getattr(self,"alternate_ids",{}).get(suffix,self.name+suffix)
        data=self.digest
        m=Mesh.Mesh(([V(*pt) for pt in v.tolist()],list(map(tuple,i.tolist()))))
        if m.CountFacets!=len(i) or not m.isSolid() or m.hasNonUniformOrientedFacets():raise ValueError((key,m.CountFacets,len(i),m.isSolid()))
        obj=self.doc.addObject("Mesh::Feature",key)
        if obj.Name!=key:raise ValueError(key)
        self.g.addObject(obj)
        obj.Mesh=m
        obj.Label=key
        mat=row["mat"];info=MATERIALS[mat]
        vol=row["native_volume_mm3"]
        obj.addProperty("App::PropertyString","MaterialKey","Engineering").MaterialKey=mat
        obj.addProperty("App::PropertyString","MaterialName","Engineering").MaterialName=info["std_name"]
        obj.addProperty("App::PropertyString","MfgProcess","Engineering").MfgProcess=row['process']
        obj.addProperty("App::PropertyString","GerberGeometry","Fit").GerberGeometry="cad/mfg_parts/head/"+k+".json"
        obj.addProperty("App::PropertyString","GeometryHash","Fit").GeometryHash=data["source_sha256"]
        if "layer" in row:obj.addProperty("App::PropertyInteger","FoilNumber","Fit").FoilNumber=row["layer"]
        mass=round(info["density_g_cm3"]*vol*.001,7)
        obj.addProperty("App::PropertyFloat","Mass_g","Engineering").Mass_g=mass
        dim=v.max(axis=0)-v.min(axis=0)
        mkey=self.cmf.get(mat)
        r=dict(id=key,zh_name=MODELS[k]+" · "+row["title"],subsystem="head_electronics",material_key=mat,material_std=info["std_name"],
            density_g_cm3=info["density_g_cm3"],E_MPa=info["E_MPa"],yield_MPa=info["yield_MPa"],mfg_process=info["process"],cmf=mkey,
            mount=row["process"],spec_anchor="compute_elec",explode=[0.,0.,9.],is_outer_shell=False,parent_group=self.g.Name,top_module=GROUP,
            dims_mm=[round(float(x),5) for x in dim],bounds_method=row.get("model","extruded profile contour"),representation="laminate",
            volume_mm3=vol,mass_g=mass,solid_count=row["solid_count"],face_count=len(i),valid=True,ref_ids=["REF-04","REF-06"],
            joint_type=row.get("join","laminated"),mating_targets=[] if suffix=="Core" else [self.core],load_bearing=False)
        self.label(obj,r,row,row.get("refdes",""))
        self.reg.items.append(r)
        self.reg.objs[key]=obj
        del m
    def instance(self,suffix,m,title,shape,u,placement,index,offsets,tag):
        spec=(suffix,m,title,index)
        if spec not in self.proto:
            import MeshPart
            if not shape.isValid():raise ValueError(spec)
            solid=MeshPart.meshFromShape(Shape=shape,LinearDeflection=.003,AngularDeflection=.559,Relative=False)
            if not solid.isSolid():raise ValueError(("open prototype",spec))
            v,f=solid.Topology
            self.proto[spec]=(np.array([tuple(p) for p in v]),np.array(f,dtype=np.int32),len(shape.Solids))
        v,f,n=self.proto[spec]
        t=self.pose.multiply(placement)
        mat=np.array(t.toMatrix().A).reshape(4,4)
        v=(v+offsets)@mat[:3,:3].T+mat[:3,3]
        self.repeated[suffix,m,title,tag].append((v,f,n,u))
    def arrays(self):
        for (suffix,m,title,tag),instances in self.repeated.items():
            coords=[];tri=[];count=0;total=0;refs=[]
            for points,faces,n,u in instances:
                coords.append(points);tri.append(faces+total);refs.append(u)
                total+=len(points);count+=n
            v=np.vstack(coords)
            i=np.vstack(tri)
            c=v-v.mean(axis=0)
            volume=np.einsum("ij,ij->",c[i[:,0]],np.cross(c[i[:,1]],c[i[:,2]]))/6.
            if volume<=0:raise ValueError(suffix)
            ids=list(dict.fromkeys(refs))
            row=dict(mat=m,title=title,process="锡膏印刷与回流焊",native_volume_mm3=float(volume),solid_count=count,
                      devices=ids,count=len(ids),refdes=tag if tag in ids else "",type=tag,model="BRep package instances",join="soldered")
            self.mesh(self.k,suffix,row,v,i)
        self.repeated.clear()
    def collect(self,suffix,mat,title,q,tag,ref,how="锡膏印刷与回流工艺"):
        index=(suffix,mat,title,tag,how)
        self.final[index].append(q)
        self.inputs[index].append(ref)
    def flush(self):
        self.arrays()
        for (suffix,material,desc,tag,how),vals in self.final.items():
            rows=self.inputs[suffix,material,desc,tag,how]
            ids=list(dict.fromkeys(rows))
            self.add(suffix,material,desc,combine(vals),how,detail=dict(devices=ids,count=len(ids),type=tag),code=tag if tag in ids else "")
        self.final.clear()
        self.inputs.clear()

def getsize(p):
    return (p['dv'],p['du']) if p['angle']%180 else (p['du'],p['dv'])

@lru_cache(None)
def ceramic(w,h,t,kind):
    l=min(.257,.228*w)
    mid=plate(0.,0.,w-l*2,h*.964,.051,t-.008,min(.053,t*.126),True)
    cap=plate(0.,0.,l,h,.041,t,min(.04,l*.24),True)
    ends=combine([offset(cap,s*(w-l)*.5,0) for s in (-1,1)])
    return mid,ends

@lru_cache(None)
def ball(d,h):
    y=d*.5
    r=min(d*.406,y*.916)
    p=[V(0,0,ZPAD),V(r,0,ZPAD),V(y,0,ZPAD+h*.493),V(r,0,ZPAD+h),V(0,0,ZPAD+h)]
    edges=[Part.makeLine(p[0],p[1]),Part.Arc(p[1],p[2],p[3]).toShape(),Part.makeLine(p[3],p[4]),Part.makeLine(p[4],p[0])]
    return Part.Face(Part.Wire(edges)).revolve(O,Z,360)

@lru_cache(None)
def blob(w,h,t,r=.03):
    return plate(0.,0.,w,h,ZPAD,t,min(r,h*.183,w*.183),True)

def contacts(d,p,put,exact,component):
    tag=p['pkg'];dev=TABLE.get(tag,{})
    u=p['ref'];rev=bool(p["angle"]%180)
    for q in d.pads[u]:
        if q["kind"] in ("limit","test","launch") or p["install"]=="DNP":continue
        a,b=local_to_part(q["x"],q["y"],p)
        w,h=(q["h"],q["w"]) if rev else (q["w"],q["h"])
        if "ball" in dev:
            di,ht=dev['ball']
            put("Spheres","SAC305","回流焊球",ball(di,ht),u if exact else "joint",((di,ht),(a,b,0)))
            put("CapLand","CU_ED","基板焊盘",disk(0,0,di*.405,ZPAD+ht,ZPAD+ht+.016),u if exact else "joint",((di,ht),(a,b,0)))
            continue
        if tag=="UWB":
            z=-d.c["thickness"]
            cuff=rim(a,b,.83,.500,z-.22,z)
            wall=rim(a,b,.538,.500,z-.021,-.011)
            land=rim(a,b,1.164,.500,-.0129,.008)
            solder=cuff.fuse(wall).fuse(land).removeSplitter()
            put("Fillet","SAC305","针脚焊圈",solder,u)
            continue
        pattern=None
        if q["kind"]=="acoustic":
            solder=rim(a,b,.783,.535,ZPAD,.049)
            contact=rim(a,b,.8125,.5125,.049,.076)
        elif q["kind"]=="cross":
            solder=plate(a,b,2.389,2.425,ZPAD,.044,.085).fuse(plate(a,b,1.41,4.51,ZPAD,.044,.06))
            contact=plate(a,b,2.43,2.48,.044,.079,.13).fuse(plate(a,b,1.423,4.51,.044,.079,.08))
        else:
            ht=.059 if tag in ("WIRE","FT","TAIL") else .041
            solder=blob(w*.94,h*.94,ht)
            pattern=((w,h,ht),(a,b,0))
            leadw,leadh=w*.85,h*.85
            if tag in ["RHH36","HPU3501","AIC","MK8000","LP5009","VSON","ICM42670","W25N"] and q["kind"]!="thermal":
                if w>=h:leadw=min(.414,w*.865)
                else:leadh=min(.414,h*.865)
            if tag=="PW20":leadw,leadh=.55,.272
            if tag=="DBZ3":leadw,leadh=.655,.385
            contact=plate(a,b,leadw,leadh,ht,.079,.037)
            if q.get("notches"):
                pattern=None
                solder=plate(a,b,w-.071,h-.071,ZPAD,ht,.052)
                contact=plate(a,b,w-.112,h-.112,ht,.079,.045)
                for u0,v0,u1,v1 in q["notches"]:
                    slot=box(u0-p["u"]-.042,v0-p["v"]-.042,-.118,u1-p["u"]+.042,v1-p["v"]+.042,.15)
                    solder=solder.cut(slot)
                    contact=contact.cut(slot)
        put("Wet","SAC305" if tag!="TAIL" else "BOND_FILM","焊脚" if tag!="TAIL" else "压接膜",solder,u if exact else ("acf" if tag=="TAIL" else "joint"),pattern)
        if component:put("Term","TIN_PLATE","端子",contact,u if exact else "term")

def shapes_for(d,p):
    u=p["ref"];tag=p["pkg"];label=p['label']
    if p["install"] in ("no solder","DNP"):return
    w,h=getsize(p)
    t=p['height']
    part=place_body(p,d.c["thickness"])
    indiv=tag in TABLE or tag in ("PW20","RHH36","RDN11","DBZ3","VSON","DBV","SD","ZIF","IPEX","XTAL","DIPLEX") or tag.startswith("L")
    device=p.get("device")
    def put(s,m,z,shape,guid=None,pattern=None):
        if pattern is not None:
            use=(guid or device or tag).replace("-","_")
            suffix="Set_"+("B" if p["layer"] else "F")+"_"+use+"_"+s+"_Pattern"
            return d.instance(suffix,m,z,shape,u,part,pattern[0],pattern[1],use)
        q=assign(shape,part)
        if indiv and guid is None:
            name=u+"_"+s
            d.add(name,m,label+" · "+z if label else u+" · "+z,q,detail=p if s=="Case" else dict(parent=u,component=tag,layer=p["layer"]),code=u)
        else:
            face="B" if p["layer"] else "F"
            use=(guid or device or tag).replace("-","_")
            d.collect("Set_"+face+"_"+use+"_"+s,m,z,q,use,u,"阻容贴装与回流焊" if device and not guid else "封装回流与贴装")
    contacts(d,p,put,tag in TABLE and tag not in STOP,device is None and tag not in ["UWB","TAIL","FT","WIRE"])
    if device and device!="D" and not tag.startswith("L"):
        mid,ends=ceramic(w,h,t,device)
        mat={"R":"METAL_FILM","FB":"FERRITE_MN","C":"SMD_MLCC","L":"FERRITE_MN"}[device]
        put("Case",mat,{"R":"厚膜电阻","FB":"抑制磁珠","C":"片式陶瓷电容","L":"射频电感"}[device],mid,pattern=((w,h,t),(0,0,0)))
        put("Cap","TIN_PLATE","镀锡端帽",ends,pattern=((w,h,t),(0,0,0)))
        return
    if tag.startswith("L") and device=="L":
        ww=min(.214*w,.675)
        clips=combine([plate(ix*w*.324,0.,ww,h*.84,.041,.231,.06,True) for ix in (-1,1)])
        put("Base","TIN_PLATE","扁平端电极",clips)
        skin=plate(0.,0.,w,h,.231,t,.166)
        skin=round_edges(skin,.075,lambda e:abs(e.BoundBox.ZMin-t)<1.e-4)
        put("Case","FERRITE_MN","模压电感",skin)
        return
    if tag in ("WIRE","FT","TAIL"):
        if tag!="WIRE":
            put("Film","FPC_POLYIMIDE","补强片",plate(0,0,w,h,.063,t,.143))
            tips=[]
            for pad in d.pads[u]:
                a,b=local_to_part(pad["x"],pad["y"],p)
                tips.append(plate(a,b,p["pitch"]*.515,1.276,.059,.063,.024))
            put("Tip","ENIG","压接指",combine(tips))
        return
    if tag=="3030":
        put("Anode","TIN_PLATE","发光端子",combine([plate(s*1.031,0.,.912,2.3,.041,.102,.143) for s in [-1,1]]))
        base=plate(0.,0.,3.,3.,.102,.666,.293).cut(disk(0.,0.,1.293,.252,.78))
        put("Case","CONN_IVORY","散射杯",base)
        put("Phosphor","SMD_EMITTER","光源",disk(0.,0.,1.285,.252,.659))
        put("Lid","OPTICAL_GLASS","透明封胶",disk(0.,0.,1.289,.659,t))
        return
    if tag=="OV50H":
        put("DiePad","BOND_FILM","贴片胶",plate(0.,0.,w-.2,h-.2,0.,.042,.03))
        put("Case","IC_PACKAGE","晶片",plate(0.,0.,w,h,.042,.042+t-.008,.029))
        put("Pixel","OPTICAL_GLASS","感光面",plate(0.,0.,*TABLE[tag]["area"],.042+t-.008,.042+t,.008))
        return
    if tag=="UWB":
        put("Case","BLACK_OXIDE","黄铜辐射柱",round_edges(disk(0.,0.,1.,.5,7.),.09,lambda e:e.BoundBox.ZMin>6.95))
        put("Flange","BLACK_OXIDE","安装凸台",rim(0.,0.,1.25,.5,.008,.5))
        put("Pin","BRASS","馈电针",disk(0.,0.,.5,-1.494,.5))
        return
    if tag in STOP or "ball" in TABLE.get(tag,{}):
        h0=TABLE[tag].get('ball',[0.,.115])[1]+ZPAD
        if tag in STOP:
            put("Contact","SOLDER_BLACK","封装底部外廓",plate(0.,0.,w-.3,h-.3,0.,h0,.2))
        else:h0+=.016
        if tag=="AW88166":
            put("Case","IC_PACKAGE","功放封装",plate(0.,0.,w,h,h0,t,.036,True))
            return
        s=.158 if w>5 else .086
        margin=.234 if w>5 else .067
        put("Substrate","SOLDER_BLACK" if tag in STOP else "SOLDER_GREEN","载板",plate(0.,0.,w,h,h0,h0+s,.088))
        mold=plate(0.,0.,w-margin,h-margin,h0+s,t,.129 if w>6 else .052)
        mold=round_edges(mold,min(.055,(t-h0-s)*.24),lambda e:e.BoundBox.ZMin>t-.0001)
        put("Case","IC_PACKAGE","塑封体",mold)
        return
    if tag=="ZIF":
        bottom=plate(0.,0.,w,h,.079,.261,.086)
        rails=[plate(s*(w*.5-.434),.01,.868,h-.12,.261,t,.116) for s in [-1,1]]
        rear=plate(0.,-1.33,w-1.736,1.074,.409,t,.039)
        put("Case","CONN_IVORY","排线座",combine([bottom,rear]+rails))
        latch=plate(0.,.765,w-1.76,1.867,.821,1.125,.098,True)
        put("Latch","SOLDER_BLACK","翻盖锁片",latch)
        fingers=[]
        for q in d.pads[u]:
            if not str(q["pin"]).isdigit():continue
            x,y=local_to_part(q["x"],q["y"],p)
            rise=.373 if p["layer"] else .371
            profile_yz=[(-2.13,.079),(-1.951,.079),(-1.951,.261),(.833,.261),(1.276,.283),(1.58,.263),(1.66,.283),
                        (1.66,.334),(1.33,rise),(1.235,rise),(.836,.324),(-1.98,.324),(-2.035,.269),(-2.035,.161),(-2.13,.161)]
            pts=[V(x-.068,j,k) for j,k in profile_yz]
            spring=Part.Face(Part.makePolygon(pts+[pts[0]])).extrude(X*.136)
            fingers.append(spring)
        put("Fingers","ENIG","排线簧片",combine(fingers))
        return
    if tag=="SD":
        sd_socket(put,w,h,t)
        return
    if tag=="IPEX":
        put("Case","CONN_IVORY","射频绝缘体",plate(0.,0.,2.41,2.41,.079,.447,.301))
        plug=combine([rim(0.,0.,1.03,.818,.447,t),disk(0.,0.,.229,.447,t-.116)])
        put("Shield","ENIG","射频外导体及中心针",plug)
        return
    if tag=="T5838":
        sub=plate(0.,0.,3.5,2.65,.079,.301,.11).cut(disk(-.71,0.,.1875,.04,.391))
        can=plate(0.,0.,3.414,2.565,.301,.98,.236).cut(plate(0.,0.,3.21,2.394,.205,.868,.152))
        put("Case","TIN_PLATE","麦克风屏蔽盖",can)
        put("Carrier","SOLDER_BLACK","声孔基板",sub)
        put("ASIC","IC_PACKAGE","信号调理",plate(.736,0.,1.184,1.401,.301,.598,.039))
        put("Sensor","SILICON_STEEL","微机电振膜座",rim(-.71,0.,.561,.236,.301,.629))
        put("Diaphragm","BOND_FILM","膜片",disk(-.71,0.,.559,.629,.635))
        return
    if tag=="XTAL":
        put("Skirt","SMD_MLCC","陶瓷基座",plate(0.,0.,w,h,.079,.36,.218))
        put("Case","TIN_PLATE","金属封盖",plate(0.,0.,w-.09,h-.09,.36,t,.121,True))
        return
    if tag=="TPSM":
        slab=plate(0.,0.,w,h,.079,.651,.145)
        put("Base","PCB_GLASS","电源底板",slab)
        put("Case","FERRITE_MN","模组电感",plate(0.,0.,w-.226,h-.216,.651,t,.237,True))
        return
    if tag in ("PW20","DBZ3"):
        pins=[]
        for pad in d.pads[u]:
            a,b=local_to_part(pad["x"],pad["y"],p)
            s=1 if a>0 else -1
            mid=abs(a)
            d2=(.272 if tag=="PW20" else .385)*.5
            heel=w*.5
            lip=mid-(.275 if tag=="PW20" else .3275)
            foot=mid+(.275 if tag=="PW20" else .3275)
            land=[(heel,.476),(heel+.103,.476),(lip-.063,.142),(lip+.036,.079),(foot,.079),(foot,.188),
               (lip+.082,.188),(lip+.038,.219),(heel+.205,.514),(heel+.117,.588),(heel,.588)]
            pts=[V(s*xx,b-d2,zz) for xx,zz in land]
            pins.append(Part.Face(Part.makePolygon(pts+pts[:1])).extrude(Y*2*d2))
        put("Formed","TIN_PLATE","折弯引线框架",combine(pins))
        put("Case","IC_PACKAGE","模封体",plate(0.,0.,w,h,.191,t,.121,True))
        return
    if tag=="DBV":
        wires=[]
        for pad in d.pads[u]:
            a,b=local_to_part(pad["x"],pad["y"],p)
            s=1 if a>0 else -1
            wires+=[plate(s*.891,b,.158,.372,.079,.498,.025),plate(s*1.169,b,.395,.372,.079,.218,.029)]
        put("Formed","TIN_PLATE","鸥翼引脚",combine(wires))
        put("Case","IC_PACKAGE","稳压器",plate(0.,0.,1.624,h,.141,t,.116,True))
        return
    if tag in ("RHH36","RDN11","AIC","HPU3501","MK8000","ICM42670","VSON","DIPLEX","W25N","LP5009"):
        r=.062 if w>=2.5 else .034
        put("Case","SMD_MLCC" if tag=="DIPLEX" else "IC_PACKAGE","封装体",plate(0.,0.,w,h,.079,t,r,True))
        return
    raise ValueError((u,tag,device))

def sd_socket(put,w,h,t):
    base=plate(0.,0.,w,h,.079,.381,.405)
    rows=[base,plate(-6.601,-.08,1.004,h-.339,.381,1.559,.121),plate(6.601,-.08,1.004,h-.339,.381,1.559,.121),
          plate(0.,-6.07,12.201,.697,.381,1.558,.066)]
    put("Case","LCP_SOCKET","卡座绝缘体",combine(rows))
    shield=plate(0.,.221,w-.146,h-.535,t-.166,t,.423)
    for s in [-1,1]:
        for y in [-3.31,3.41]:shield=shield.cut(plate(s*5.327,y,.927,2.416,1.5,2.6,.316))
    shield=shield.cut(plate(.5,4.211,4.183,1.324,1.5,2.6,.314))
    cheeks=[plate(i*7.193,.09,.143,12.23,.381,t-.166,.025) for i in [-1,1]]
    lock=[plate(i*5.777,.66,.364,8.97,.393,1.611,.051) for i in [-1,1]]
    put("Cover","TIN_PLATE","卡座外罩与压舌",combine([shield]+cheeks+lock))
    springs=[]
    for j in range(8):
        x=(3.5-j)*1.1
        stem=plate(0.,0.,.533,4.331,0.,.102,.031)
        stem.rotate(O,X,3.28)
        stem.translate(V(x,-3.21,.531))
        springs.append(stem)
    put("Contacts","ENIG","八片簧触点",combine(springs))

def populate(d):
    d.foil()
    for p in d.c["parts"]:shapes_for(d,p)
    d.flush()
