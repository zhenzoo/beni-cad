from rig_pair import *
from head_card import Deck,MODELS,plate,disk,profile,combine,assign,plane_map,FILES,X,Y,Z,ZPAD
from build_module import CMF_PALETTE,group
from torso_rigid_flex import sheet
from shop import box,compound
from pathlib import Path
from collections import defaultdict
import math
from assembly_sources import get,sha,dump,ROOT

SRC=WORK/"distribution01"
DRAW=FILES/"interfaces"
PRIOR={r["id"]:r for j in ("trunk02","nest03") for r in get(WORK/j/"assembly.json")["parts"]}
MEMBERS=["Charge","Pair","IMU","EyeCamL","EyeCamR","Fan"]
KEEP={"Charge":{"Mask_F":"USB_Mask","Lands_F":"USB_Pattern"},
 "Pair":{"Mask_F":"Stereo_Bridge_Mask"},
 "EyeCamL":{"Mask_F":"Stereo_Mask_Left","Lands_F":"Stereo_Pads_Left"},
 "EyeCamR":{"Mask_F":"Stereo_Mask_Right","Lands_F":"Stereo_Pads_Right"}}
def newdoc():
    d=App.newDocument("BeniAuxiliary")
    return d,group(d,"Beni_Assembly"),PartRegistry(d)
def layer(c,p):
    return (-1 if p["layer"] else 1),c["thickness"]*.5
def plane(z0,z1,s,t):return sorted((s*(t+z0),s*(t+z1)))
def joint(c,p,a,b):
    s,t=layer(c,p)
    lo,hi=plane(a,b,s,t)
    x,y,w,h=(p[q] for q in ["x","y","w","h"])
    if p.get("diamond"):
        d=w*math.sqrt(.5)
        return profile([(x+d,y),(x,y+d),(x-d,y),(x,y-d)],lo,hi-lo)
    if p.get("corner_clip"):
        u,v=p["corner_clip"]
        return profile([(x+.18*u,y+.105*v),(x-.18*u,y+.105*v),(x-.18*u,y+.075*v),(x,y-.105*v),(x+.18*u,y-.105*v)],lo,hi-lo)
    if p["kind"]=="round":return disk(x,y,w*.5,lo,hi)
    return plate(x,y,w,h,lo,hi,min(.028,w*.18))
class Plate(Deck):
    def __init__(self,doc,reg,grp,c):
        MODELS[c["id"]]=c["title"]
        super().__init__(doc,reg,grp,c,CMF_PALETTE)
        self.alternate_ids=dict(KEEP.get(self.k,{}),Core=c["board_id"])
        self.source_doc=doc
        self.core=c["board_id"]
        self.prefix=self.core+"_"
        self.bank=defaultdict(list)
        self.metadata={}
    def label(self,o,r,data,code=""):
        super().label(o,r,data,code)
        core=PRIOR[self.core]
        if r["id"] in PRIOR:
            seed=PRIOR[r["id"]]
            r.update(mating_targets=seed["mating_targets"],joint_type=seed["joint_type"])
        r.update(motion=self.c["motion"],subsystem=core["subsystem"],confidence=self.c["rationale"],
             top_module=core.get("top_module",self.g.Name),explode=core["explode"],spec_anchor=core["spec_anchor"])
        o.KinematicGroup=r["motion"]
        o.EvidenceScope=r["confidence"]
        o.MountingTargets=r["mating_targets"]
        if "GerberGeometry" in o.PropertiesList:o.GerberGeometry=str((DRAW/(self.k+".json")).relative_to(ROOT).as_posix())
    def sheet(self):
        k=self.k
        doc=get(SRC/(k+".json"))
        if sha(DRAW/(k+".json"))!=doc["source_sha256"] or sha(SRC/(k+".npz"))!=doc["bank_sha256"]:raise ValueError((k,"source"))
        self.digest=doc
        with np.load(SRC/(k+".npz")) as f:
            for n,record in doc["items"].items():
                if n.startswith("Mask") and self.c["theme"]=="dark":record=dict(record,mat="SOLDER_BLACK")
                self.mesh(k,n,record,f[n+"v"],f[n+"i"])
    def feature(self,k,title,material,shape,code="",targets=None,process="锡膏印刷与回流焊",detail=None,local=True,joint_type="soldered"):
        r=self.c
        out=combine(shape) if isinstance(shape,list) else shape
        if local:out=assign(out,self.pose)
        core=PRIOR[self.core]
        o=self.reg.add_part(self.g,k,out,title,core["subsystem"],material,process,core["spec_anchor"],
            explode=tuple(core["explode"]),mating_targets=targets or [self.core],joint_type=joint_type,ref_ids=["REF-06"])
        q=self.reg.items[-1]
        if o.Name!=k or not q["valid"]:raise ValueError((k,o.Name))
        self.label(o,q,detail or {},code)
    def append(self,tag,shape,unit,caption,material):
        self.bank[tag].append(shape)
        self.metadata.setdefault(tag,dict(title=caption,material=material,devices=[]))["devices"].append(unit)
    def populate(self):
        c=self.c
        iseye=self.k.startswith("EyeCam")
        ispair=self.k=="Pair"
        eye="Left" if self.k.endswith("L") else "Right"
        changes={}
        if iseye:changes.update(C=self.core+"_Decoupling",Ends=self.core+"_Ends")
        if ispair:changes.update(C="Stereo_Bridge_Passives",Ends="Stereo_Bridge_Terminations")
        for d in c["parts"]:
            u,v,w,h=[d[key] for key in ("u","v","du","dv")]
            ref=d["ref"]
            s,t=layer(c,d)
            if d["pkg"]=="0402":
                vertical=bool(d["phase"])
                x,y=(.46,.601) if vertical else (.601,.46)
                key=ref[0]
                name,material=("厚膜电阻","METAL_FILM") if key=="R" else ("陶瓷电容","SMD_MLCC")
                self.append(key,plate(u,v,x,y,*plane(.062,.404,s,t),.023,True),ref,name,material)
                for p in self.pads[ref]:
                    a,b=(.49,.194) if vertical else (.194,.49)
                    self.append("Ends",plate(p["x"],p["y"],a,b,*plane(.034,.419,s,t),.016,True),ref,"元件端帽","TIN_PLATE")
                    self.append("Wets",joint(c,p,ZPAD,.034),ref,"回流焊脚","SAC305")
            elif d["pkg"]=="CSP32":
                for p in self.pads[ref]:self.append("Piers",joint(c,p,ZPAD,.001),ref,"焊球底部浸润","SAC305")
            elif d["pkg"] in ("DQN0004A","LGA14","DFN8"):
                name={"Fan":"Head_FanIC","IMU":"Inertial_Mezzanine_IMU"}.get(self.k,self.prefix+ref)
                for p in self.pads[ref]:
                    self.append("Wet_"+ref,joint(c,p,ZPAD,.032),ref,"焊锡层","SAC305")
                    self.append("Lead_"+ref,joint(c,p,.032,.059),ref,"引线框架","TIN_PLATE")
                low,hi=plane(.059,d["height"]+.032,s,t)
                case=plate(u,v,w,h,low,hi,.056,True)
                pos=self.pads[ref][0]
                m,n=.701*pos["x"]+.299*u,.701*pos["y"]+.299*v
                case=case.cut(disk(m,n,.068,*plane(d["height"]+.003,d["height"]+.062,s,t)))
                self.feature(name,c["title"]+" · "+d["label"],"IC_PACKAGE",case,ref,detail=d)
            else:raise ValueError(d)
        for key,values in self.bank.items():
            rec=self.metadata[key]
            self.feature(changes.get(key,self.prefix+key),c["title"]+" · "+rec["title"],rec["material"],values,detail=dict(contacts=rec["devices"]))
    def interfaces(self):
        c=self.c
        if self.k=="Charge":
            self.feature("USB_Solder","充电端子焊锡","SAC305",[joint(c,p,ZPAD,.079) for p in self.pads["J1"]],targets=["USB_Pattern","USB_Tails"])
            tail=[]
            for p in self.pads["JF"]:
                x=p["x"]
                tip=plate(x,-5.165,.192,.439, .38158,.4515,.019)
                top=plate(x,-5.62,.192,.415,.4515,.4795,.008)
                tip=tip.fuse(top).fuse(plate(x,-5.408,.192,.154,.447,.4795))
                tail.append(tip.removeSplitter())
            self.feature("USB_RigidFlex_Join","充电排线上锡搭接","CU_ED",tail,targets=["USB_Pattern","USB_Flex_Copper"])
        if self.k in ("Pair","IMU"):
            tag="FI" if self.k=="IMU" else "FV"
            key="Inertial" if self.k=="IMU" else "Vision"
            feeder(self,tag,key)
            self.feature(key+"_Tap","板端软排线焊锡","SAC305",[joint(c,p,ZPAD,.0) for p in self.pads[tag]],targets=[self.core,key+"_Fingers"])
        if self.k=="Pair":
            for side,d in [("Left",1),("Right",-1)]:
                tag="J"+side[0]
                cy=26.712*d
                conduct=[]
                lands=[]
                elbows=[]
                path=deepcopy(PRIOR["Stereo_Flex_"+side]["detail"]["guide"])
                path[-1][0]=56.653
                for p in self.pads[tag]:
                    y=p["x"]
                    if p["pin"]%2:t=-.206
                    else:t=.206
                    x=42.545-p["y"]
                    z=-16.+t
                    guide=[(x-.05,y,-32.568),(47.106,y,-32.568),(47.106,y,-16.),(56.653,y,-16.)]
                    conduct.append(sheet(guide,.091,.018,1.42,-.0645))
                    lands.append(plate(x,y,.196,.093,-32.70492,-32.6415,.021))
                    e=box(56.653,y-.0455,-16.0735,56.715,y+.0455,-16.0555)
                    rise=box(56.676,y-.0455,min(z-.009,-16.0735),56.695,y+.0455,max(z+.009,-16.0555))
                    toe=box(56.682,y-.0455,z-.009,57.246,y+.0455,z+.009)
                    lug=box(57.214,y-.049,z-.087,57.29292,y+.049,z+.087)
                    elbows.append(e.multiFuse([rise,toe,lug]).removeSplitter())
                name="Stereo_Flex_"+side
                newname="Stereo_Pad_"+side
                mate="Stereo_Sensor_PCB_"+side
                base=sheet(path,2.87,.111,1.42)
                collar=box(56.653,cy-1.435,-16.386,57.28,cy+1.435,-15.614).cut(compound(elbows))
                self.feature(name,"镜组软排线 "+side,"PI_ROLL_FILM",[base,collar],targets=[self.core,mate],local=False,process="热压补强与覆膜",detail=dict(guide=path,pitch_mm=.17),joint_type="laminated")
                self.feature(newname,"汇接板热压触点 "+side,"ENIG",lands,targets=[name,self.core],local=False)
                self.feature(name+"_Track","双目弯折铜带 "+side,"CU_ED",conduct,targets=[name,newname],local=False,process="压延铜箔与热压",detail=dict(order=[p["net"] for p in self.pads[tag]],guide=path),joint_type="laminated")
                self.feature(name+"_Lands","感知板转折铜指 "+side,"ENIG",elbows,targets=[mate,name+"_Track"],local=False)
        if self.k=="Fan":
            self.feature("Head_FanTaps","风机进线搭接","ENIG",[joint(c,p,ZPAD,.0) for p in self.pads["W1"]])
            self.feature("Head_FanWeld","绕组压焊接点","TIN_PLATE",[joint(c,p,ZPAD,.598) for p in self.pads["T1"]])
            cooler(self)
def cooler(deck):
    from head_fixture import Fixture,wire,chain_length
    from head_card import rim
    class Restore:
        def put(self,k,title,shape,*args,**kwargs):
            if k=="FanDuct":self.duct=combine(shape).translated(V(0.,0.,5.13))
    plain=Restore()
    Fixture.fan(plain)
    routes=[]
    ducts=[]
    conductors=[]
    pads=sorted(deck.pads["W1"],key=lambda p:p["pin"])
    cpu=get(FILES/"head"/"CPU.json")
    rail=sorted([p for p in cpu["pads"] if p["ref"]=="JFAN"],key=lambda p:int(p["pin"]))
    for i,p in enumerate(pads):
        leg="Head_FanLead"+str(i)
        h=PRIOR[leg]
        q=h["detail"]["path_mm"]
        x,y,z=q[-1]
        if rail[i]["net"].replace("HEAD_","")!=p["net"] or abs(rail[i]["x"]-q[0][1])>.0001:raise AssertionError(leg)
        a=-20.803+i*.151
        wx=-10.97-p["y"]
        wy=-17.396+p["x"]
        hz=74.772
        tail=[(x,y,z),(a,y,z),(a,y,hz),(a,wy,hz),(wx,wy,hz),(wx,wy,75.032)]
        start=[(x-.233,y,z)]+tail[1:-1]+[(wx,wy,75.136)]
        ducts.append(wire(start,.067,.094))
        tip=wire(tail,.047,.094)
        core=wire(q,.099,1.23)
        body=wire(q,.263,1.23).cut(core)
        deck.feature(leg,h["zh_name"],h["material_key"],body,process="热塑绝缘被覆",local=False,detail=dict(h["detail"],core_diameter=.198))
        conductors.extend([core,tip])
        routes.append(dict(port="JFAN."+str(i+1),to="W1."+str(i+1),net=p["net"],inlet=q,tail=tail,
            conductor_length_mm=float(chain_length(q,1.23)+chain_length(tail,.094))))
    duct=plain.duct.cut(compound(ducts))
    deck.feature("Head_FanDuct","风机 • 带进线槽蜗壳","PC_ABS_CHARCOAL",duct,local=False,process="注塑与进线槽封装",joint_type="fastener_bolted")
    deck.feature("Head_FanConductor","风机 • 电源、回流、转速与调速","CU_ED",conductors,targets=["Head_FanTaps","PCB_CPU_Set_F_joint_Wet_Pattern"],local=False,process="绝缘绞线与嵌件引线",detail=dict(routes=routes))
def feeder(deck,tag,key):
    paths=[]
    meta=[]
    eye=tag=="FV"
    ref="JF1" if eye else "JF2"
    z,dx,dy=(-34.613,40.5,8.54) if eye else (-34.73,15.75,-10.38)
    x=-34.943
    a=-31.134
    b=-25.852
    pads=sorted(deck.pads[tag],key=lambda p:p["pin"])
    for pin in pads:
        off=(.5*(len(pads)+1)-pin["pin"])*.5
        y=(10.8 if eye else -11.11)+off
        v=dy+off
        end=dx-.314
        if abs(deck.c["loc"][1]+pin["x"]-v)>1.e-6:raise ValueError(pin)
        path=[(x,y,-16.73),(x,y,z),(a,y,z)]
        turn=sheet(path,.206,.018,1.881,.0735)
        w=.103
        tip=profile([(a,y-w),(b,v-w),(end,v-w),(end,v+w),(b,v+w),(a,y+w)],z+.0645,.018)
        paths.append(turn.fuse(tip).removeSplitter())
        arc=1.8075
        length=-16.73-z+a-x-.0735+math.hypot(a-b,y-v)+end-b+(math.pi/2-2)*arc
        meta.append(dict(pin=pin["pin"],net=pin["net"],tail_mm=[x+.0735,y,-16.73],toe_mm=[end,v,z+.0735],length_mm=length))
    deck.feature(key+"_Lines","双目双路时钟与数据铜带" if eye else "惯导信号与供电铜带","CU_ED",paths,targets=[key+"_Ribbon",key+"_Fingers","PDB_"+ref+"_Tongue"],process="压延贴合与弯折",joint_type="laminated",local=False,detail=dict(traces=meta,width=.206,thickness=.018))
    deck.reg.items[-1]["motion"]="tail_"+key
    deck.source_doc.getObject(key+"_Lines").KinematicGroup="tail_"+key
def adapt(deck,doc,group4):
    from bc_panel import socket,orient
    brief=get(WORK/"trunk02"/"assembly.json")["pcbs"]["boards"]["PDB_Carrier_Board"]
    ctrl="PDB_Carrier_Board"
    def emit(name,label,sh,material,process,peer,meta,motion="board"):
        seed=PRIOR.get(name,PRIOR[ctrl])
        o=deck.reg.add_part(group4,name,sh,label,seed["subsystem"],material,process,seed["spec_anchor"],explode=tuple(seed["explode"]),
            mating_targets=peer,joint_type=seed["joint_type"] if name in PRIOR else "press_fit",ref_ids=["REF-06"])
        q=deck.reg.items[-1]
        if o.Name!=name or not q["valid"]:raise ValueError(name)
        deck.label(o,q,meta)
        q.update(motion=motion,subsystem=seed["subsystem"],top_module=seed["top_module"] if "top_module" in seed else group4.Name,explode=seed["explode"],spec_anchor=seed["spec_anchor"])
        o.KinematicGroup=motion
        q["card"]="PDB"
        o.Board="PDB"
    for ref,d,peer in [("JF1",1,"Vision"),("JF2",1,"Inertial"),("JC",-1,"USB")]:
        base="PDB_"+ref
        p=next(row for row in brief["parts"] if row["ref"]==ref)
        pins=sorted((q for q in brief["pads"] if q["ref"]==ref and isinstance(q["pin"],int)),key=lambda q:q["pin"])
        def stage(item):
            if d>0:return orient(item.translated(V(0.,-brief["thickness"],0.)))
            return orient(item.mirror(O,Y).mirror(V(0.,0.,p["v"]),Z))
        clamps=[]
        case=stage(socket(p,lambda name,caption,item,mat:clamps.append(stage(item)))[0])
        if d<0:emit(base+"_Clamp","充电排线翻盖压片",clamps[0],"BLACK_ALU","卡轴压合",[base],dict(n=16))
        y=-p["u"]
        z=(-16.73 if d>0 else 29.89)
        x=(-34.943 if d>0 else -31.742)
        w=(len(pins)-1)*(.5 if d>0 else .55)+.527
        h=.0645 if d>0 else .057
        t=.018 if d>0 else .028
        first,pad=(-34.106,x+h+t) if d>0 else (-32.614,x+h+t)
        rise=1.087 if d>0 else .732
        trace=[]
        springs=[]
        maps=[]
        zz=z+d*rise
        def ordered(x0,y0,z0,x1,y1,z1):return box(min(x0,x1),y0,min(z0,z1),max(x0,x1),y1,max(z0,z1))
        for pin in pins:
            n=pin["pin"]
            v=-pin["x"]
            lane=.103 if d>0 else .098
            trace.append(ordered(x+h,v-lane,z,pad,v+lane,zz))
            def finger(x0,z0,x1,z1):
                return ordered(x0,v-.082,z0,x1,v+.082,z1)
            tip=z+d*(rise-.085)
            spine=-34.41 if d>0 else -31.502
            ankle=pin["y"] if d>0 else 28.63
            one=finger(spine,tip,spine+.065,ankle)
            rest=[finger(pad,tip-.038,spine+.065,tip+.038)]
            if d>0:rest.append(finger(spine,ankle-.038,first,ankle+.038))
            else:
                rest.extend([finger(spine+.065,ankle-.038,-32.392,ankle+.038),finger(-32.392,ankle,-32.457,pin["y"]+.038),
                    finger(first,pin["y"]-.038,-32.397,pin["y"]+.038)])
            springs.append(one.multiFuse(rest).removeSplitter())
            maps.append(dict(pin=n,net=pin["net"],leaf_mm=[pad,v,tip],exit_mm=[x+h+t*.5,v,z],lead_mm=[first,v,pin["y"]]))
        body=ordered(x-h,y-w*.5,z,x+h,y+w*.5,zz)
        cut=case.cut(compound(springs))
        mass=peer+"_Flex_Copper" if d<0 else peer+"_Lines"
        film=peer+"_Flex" if d<0 else peer+"_Ribbon"
        action="edge" if d<0 else "tail_"+peer
        emit(base,"刚柔排线座 "+ref,cut,"LCP_SOCKET","精密嵌件注塑",[ctrl],dict(connector=ref,pin_count=len(pins)))
        emit(base+"_Leaves","弹片触点 "+ref,compound(springs),"ENIG","端子打弯与镀金",[base,"PDB_Leads"],dict(springs=maps))
        emit(base+"_Film","插入段基材 "+ref,body,"FPC_POLYIMIDE","覆膜热压",[film,base],dict(depth_mm=rise),action)
        emit(base+"_Tongue","插入段镀金触指 "+ref,compound(trace),"ENIG","选择性镀金",[mass,base+"_Leaves"],dict(ports=maps),action)
def build(tag,selected):
    tm=time.monotonic()
    target=WORK/tag
    if (target/"assembly.FCStd").exists():raise FileExistsError(tag)
    doc,root,reg=newdoc()
    folders={}
    table={}
    for k in selected:
        path=DRAW/(k+".json")
        c=get(path)
        p=c["group"]
        if p not in folders:folders[p]=group(doc,p,root)
        a=Plate(doc,reg,folders[p],c)
        a.sheet()
        a.populate()
        a.interfaces()
        if k=="Charge":adapt(a,doc,folders[p])
        table[a.core]=dict(package_source=path.relative_to(ROOT).as_posix(),digest=sha(path),plane="YZ" if c["orient"]=="X" else "XY",
             origin_local_mm=c["loc"],board_id=a.core,scope=c["rationale"],motion=c["motion"])
        print(k,len(reg.items),round(time.monotonic()-tm,2),flush=True)
    finish(doc,reg.items,dict(boards=table,board_count=len(table)),tag,{},set(),tm)
    replaced=[q["id"] for q in reg.items if q["id"] in PRIOR]
    dump(target/"replacement.json",replaced)
    print(len(replaced),len(reg.items),flush=True)
if __name__=="__main__":build(sys.argv[1],sys.argv[2:] or MEMBERS)
