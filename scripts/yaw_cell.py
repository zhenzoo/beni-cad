from rig_pair import *
from build_module import CMF_PALETTE,group
from params import MATERIALS
from head_card import GROUP
import argparse,importlib

PRIMARY="Beni ZH V1.1 3.2, 11.5, E.1-E.4. KpopRC Ds3sKpndzTA frames 5455 32248 32386 32607 33074 33135. Separate rear cover and 4+2 apertures in owner rear image."
ASSUMPTION="Derived CAD. Outer proportions by reference views. Hidden interfaces, threads, materials and tolerances are design assumptions."

class Work:
    def __init__(self,doc,root,reg,scope="Head_Housing"):
        self.d=doc
        self.root=root
        self.r=reg
        self.scope=scope
        self.groups={}
        self.trace=PRIMARY
        self.assumption=ASSUMPTION
        self.boards={}
        self.checks={}
    def put(self,k,sh,title,mat,finish,targets,motion="cap",joint="clamped",show=False,load=False,travel=(0.,0.,24.),**kw):
        if mat not in MATERIALS or mat not in CMF_PALETTE:raise KeyError(mat)
        if k in self.r.objs or self.d.getObject(k) is not None:raise KeyError(k)
        if isinstance(sh,list):sh=Part.makeCompound(sh)
        if sh.isNull() or not sh.isValid() or not sh.Solids or any(o.Volume<=0. for o in sh.Solids):
            raise ValueError((k,"invalid solid",len(sh.Solids)))
        if self.scope not in self.groups:self.groups[self.scope]=group(self.d,self.scope,self.root)
        g=self.groups[self.scope]
        kind=kw.pop("kind","housing" if show else "head_mount")
        a=self.r.add_part(g,k,sh,title,kind,mat,finish,"head_gimbal",explode=travel,is_outer_shell=show,ref_ids=["REF-04","REF-06"],
               joint_type=joint,mating_targets=targets,load_bearing=load)
        row=self.r.items[-1]
        if a.Name!=k or not row["valid"]:raise ValueError((k,a.Name))
        row.update(motion=motion,evidence=self.trace,confidence=self.assumption,top_module=GROUP,detail=kw)
        a.addProperty("App::PropertyString","KinematicGroup","Motion").KinematicGroup=motion
        a.addProperty("App::PropertyString","EvidenceSource","Engineering").EvidenceSource=self.trace
        a.addProperty("App::PropertyString","EvidenceScope","Engineering").EvidenceScope=self.assumption
        a.addProperty("App::PropertyStringList","MountingTargets","Engineering").MountingTargets=targets
        for name,value in kw.get("dimension",{}).items():
            a.addProperty("App::PropertyLength",name,"Fit")
            setattr(a,name,value)
        return a

def create(tag,targets):
    start=time.monotonic()
    folder=WORK/tag
    if (folder/"assembly.FCStd").exists():raise FileExistsError(tag)
    folder.mkdir(exist_ok=True)
    doc=App.newDocument("Beni_Optomechanics")
    root=group(doc,"Beni_Assembly")
    reg=PartRegistry(doc)
    b=Work(doc,group(doc,GROUP,root),reg)
    for mod in targets:
        lib,_,key=mod.partition(".")
        f=getattr(importlib.import_module(lib),key or "build")
        f(b)
        print(mod,len(reg.items),round(time.monotonic()-start,2),flush=True)
    finish(doc,reg.items,dict(boards=b.boards,board_count=len(b.boards)),tag,{},set(),start)
    (folder/"details.json").write_text(json.dumps(b.checks,ensure_ascii=False,indent=1),"utf8")

if __name__=="__main__":create(sys.argv[1],sys.argv[2:])
