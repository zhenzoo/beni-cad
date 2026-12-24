from build_module import PartRegistry,check_loaded,App,Part,PcbLayerCatalog
from candidate_mesh import WORK,read_module,polygons
from copy import deepcopy
from shop import V,O,Y
import time,sys,json,hashlib
import numpy as np


def hand(t):
    return t.replace("_Left","_Right").replace("Left_Thigh_L1","Right_Thigh_R1").replace("Left_Shin_L2","Right_Shin_R2").replace("Left_Wheel_LW","Right_Wheel_RW").replace("Mod_07_Right","Mod_08_Right")


def transpose(x):
    if isinstance(x,str):return hand(x)
    if isinstance(x,list):return [transpose(y) for y in x]
    if isinstance(x,dict):return {hand(k):transpose(v) for k,v in x.items()}
    return x


def clone(doc,src,key,group,shape,old=None,opposite=True):
    lam=src.TypeId=="Mesh::Feature"
    target=old or doc.addObject("Mesh::Feature" if lam else "Part::Feature",key)
    if target.Name!=key:raise ValueError((key,target.Name))
    target.Label=key
    if not old:group.addObject(target)
    if lam:target.Mesh=src.Mesh.copy()
    else:target.Shape=shape
    for k in src.PropertiesList:
        category=src.getGroupOfProperty(k)
        if category not in ("Motion","Engineering","Fit"):continue
        if k not in target.PropertiesList:
            target.addProperty(src.getTypeIdOfProperty(k),k,category)
        setattr(target,k,transpose(getattr(src,k)) if opposite else getattr(src,k))
    return target


def finish(doc,rows,boards,job,srcs,mirrors,base,sampler=polygons):
    target=WORK/job
    target.mkdir(exist_ok=True)
    path=target/"assembly.FCStd"
    if path.exists():raise FileExistsError(job)
    doc.recompute()
    doc.saveAs(str(path))
    App.closeDocument(doc.Name)
    d=App.openDocument(str(path))
    check_loaded(d,rows)
    print("native readback",len(rows),time.monotonic()-base,flush=True)
    bank={}
    for n,q in enumerate(rows):
        key=q["id"]
        pref="m"+str(n)
        if key in srcs:
            bundle,source,*xyz=srcs[key]
            k=source["prefix"]
            v,i,b=(bundle.get(k+letter) for letter in ["v","i","b"])
            if xyz:v=v+np.asarray(xyz[0],dtype=v.dtype)
            if key in mirrors:
                v=v.copy()
                v[:,1]*=-1
                i=i[:,::-1].copy()
            if len(i)!=source["polygons"]:raise ValueError(key)
        elif q.get("representation")=="laminate":
            coords,tri=d.getObject(key).Mesh.Topology
            v=np.array([tuple(p) for p in coords],dtype=np.float32)
            i=np.asarray(tri,dtype=np.int32)
            b=None
            if len(i)!=q["face_count"]:raise RuntimeError(("copper triangles",key))
        else:
            v,i,b=sampler(d.getObject(key).Shape,key)
        q.update(prefix=pref,polygons=len(i))
        bank[pref+"i"]=i
        bank[pref+"v"]=v
        if b is not None:bank[pref+"b"]=b
    out=dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),parts=rows,pcbs=boards,
            seconds=round(time.monotonic()-base,2),freecad=".".join(App.Version()[:3]),
            mirrored=sorted(mirrors))
    np.savez(target/"assembly.npz",**bank)
    (target/"assembly.json").write_text(json.dumps(out,indent=1,ensure_ascii=False),"utf8")
    App.closeDocument(d.Name)
    print("saved",len(rows),len(mirrors),time.monotonic()-base,flush=True)


def both(job):
    start=time.monotonic()
    d,j=read_module("flex02")
    bundle=np.load(WORK/"flex02"/"assembly.npz")
    rows={p["id"]:deepcopy(p) for p in j["parts"]}
    srcs={p["id"]:(bundle,p) for p in j["parts"]}
    print("read",time.monotonic()-start,flush=True)
    changes=set()
    for item in j["parts"]:
        k=item["id"]
        if not k.endswith("_Left"):continue
        name=hand(k)
        if name in rows and not name.startswith(("Shin_","Thigh_Carrier")):continue
        if "_Drop_" in k and "Solder" not in k:continue
        old=d.getObject(name)
        src=d.getObject(k)
        q=transpose(item)
        q["zh_name"]=q["zh_name"].replace("左","右")
        q["explode"][1]*=-1.
        q["right_from"]=k
        q["confidence"]=q.get("confidence","") + " | Right mirrored reconstruction, handed PCB requires footprint redesign" if "_ESC_" in k else q.get("confidence","mirrored")
        shape=src.Shape.mirror(O,Y)
        if len(shape.Solids)!=item["solid_count"] or not shape.isValid():raise ValueError(name)
        g=d.getObject(q["parent_group"])
        if g is None:raise KeyError(q["parent_group"])
        target=clone(d,src,name,g,shape,old)
        if hasattr(target,"EvidenceScope"):target.EvidenceScope=q["confidence"]
        if abs(shape.Volume-q["volume_mm3"])>.051:raise ValueError((name,shape.Volume,q["volume_mm3"]))
        if "detail" in q:
            for prop in ("guide","start","end"):
                vec=q["detail"].get(prop)
                if vec:
                    for value in vec if isinstance(vec[0],list) else [vec]:
                        if len(value)==3:value[1]*=-1.
        rows[name]=q
        srcs[name]=srcs[k]
        changes.add(name)
        if len(changes)%24==0:print(len(changes),name,round(time.monotonic()-start,2),flush=True)
    for key in list(rows):
        if "_Drop_" in key and "Solder" not in key:
            rows.pop(key)
            d.removeObject(key)
            srcs.pop(key)
    boards=j["pcbs"]
    for k in list(boards["boards"]):
        if not k.endswith("_Left"):raise ValueError(k)
        p=transpose(boards["boards"][k])
        p["origin_local_mm"][1]*=-1.
        p["y_sign"]*=-1.
        p["status"]+=" | Mirrored package view only, handed artwork unresolved"
        boards["boards"][hand(k)]=p
    boards["board_count"]=len(boards["boards"])
    finish(d,list(rows.values()),boards,job,srcs,changes,start)


if __name__=="__main__":both(sys.argv[1])
