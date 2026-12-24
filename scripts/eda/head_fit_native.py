import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import FreeCAD as App
import MeshPart
import numpy as np
import Part


ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
sys.path.insert(0,str(ROOT/"cad"))
from head_profile import LIFT
from head_fixture import frames, laminate, plane_map


MECH=ROOT/"deliveries/prototype/mechanics"
SOURCE=MECH/"BeniStudy.FCStd"
BRIDGE="Head_Flex_Bridge"
SOCKETS=("PCB_CPU_JI","PCB_ISP_JX")
PROBE=((-39.,-7.,69.),(-20.,15.,89.))
ERROR=.00003


def require(condition,issue):
    if not condition:
        raise ValueError(issue)


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as f:
        h=sha256()
        for chunk in iter(lambda:f.read(2**20),b""):
            h.update(chunk)
        return h.hexdigest()


def box(obj):
    b=obj.BoundBox
    return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]


def plain(seq):
    return np.round(np.array(seq,dtype=float),7).tolist()


def hits(b,window):
    return all(b[i+3]>=window[0][i] and b[i]<=window[1][i] for i in range(3))


def columns(shape,axis):
    rows=[]
    for f in shape.Faces:
        surface=f.Surface
        if isinstance(surface,Part.Cylinder) and abs(surface.Axis[axis])>1.-1.e-7:
            b=box(f)
            rows.append([*surface.Center,surface.Radius,b[axis],b[axis+3]])
    return plain(rows)


def max_band(s,top):
    b=box(s)
    z=b[5] if top else b[2]
    surf=[f for f in s.Faces if max(abs(box(f)[j]-z) for j in (2,5))<1.e-6]
    require(surf,"no flat spring tip")
    return plain(box(max(surf,key=lambda f:f.Area)))


def chord_path(doc,store):
    a,b,c=[doc.getObject(BRIDGE+t) for t in ("","_Lanes","_Seal")]
    controls=plain([list(v) for v in a.ControlPolygon])
    require(list(a.Contacts)==["CPU.JI","ISP.JX"],"flex identity")
    gauges=[t.StackThickness.Value for t in (a,b,c)]
    f,twist=frames(controls,[0,1,0])
    lateral=np.array([0.,1.,0.])
    stations=[(p,d,lateral,np.cross(d,lateral)/np.linalg.norm(np.cross(d,lateral)),s) for p,d,u,n,s in f]
    front=doc.getObject(SOCKETS[0]+"_Fingers")
    centres=sorted(o.CenterOfMass.y for o in front.Shape.Solids)
    pitch=round((centres[-1]-centres[0])/(len(centres)-1),6)
    half=round((box(a.Mesh)[4]-controls[0][1]),4)
    n=len(centres)
    require(n==28 and max(abs(np.diff(centres)-pitch))<1.e-6,"finger pitch")
    edges=[-half]+[pitch*(i-(n-1)/2+q*.2535) for i in range(n) for q in (-1,1)]+[half]
    pos=-.062
    delta={}
    for obj,thick in zip((a,b,c),gauges):
        v,t,j=laminate(stations,edges,pos,pos+thick,obj.Name==b.Name)
        bank=store[obj.Name+"_v"]
        require(len(bank)==len(v) and len(t)==len(store[obj.Name+"_f"]),"laminate topology")
        delta[obj.Name]=float(np.max(np.abs(bank-v)))
        require(delta[obj.Name]<ERROR,"station mismatch "+obj.Name)
        pos+=thick
    return dict(controls=controls,pins=n,pitch=pitch,width=2*half,gauges=plain(gauges),
                span=round(stations[-1][-1],7),axis_angle=round(float(twist),7),station_error=delta)


def axis_transform(data,name):
    tr=plane_map(data)
    lift=LIFT if name in ("CPU","ISP") else 0.
    v0=tr.Base+App.Vector(0.,0.,lift)
    basis=[list(tr.Rotation.multVec(v)) for v in (App.Vector(1,0,0),App.Vector(0,1,0),App.Vector(0,0,1))]
    return dict(origin=plain(list(v0)),basis=plain(basis),lift=lift)


def inventory(doc,stack,out):
    cards={key:read(ROOT/"cad/mfg_parts/head"/(key+".json")) for key in ("CPU","ISP","Sensor")}
    seats=("CameraCore","CameraTail","CameraLug","CameraBond","MinusTape","PlusTape","MinusSeat","PlusSeat")
    record=dict(version=App.Version()[:3],file=stack["check"]["sha"],lift=LIFT,
                transform={k:axis_transform(v,k) for k,v in cards.items()},parts={},contacts={},axes={},seats={})
    retired=set(stack["superseded"])
    meshes={}
    wanted=tuple(f"PCB_{k}_{s}" for k in cards for s in ("Core","Mask_F","Mask_B"))+seats
    windows=[PROBE]
    for j in range(1,5):
        bounds=box(doc.getObject("Head_Post"+str(j)).Shape)
        x,y=[(bounds[i]+bounds[i+3])/2 for i in range(2)]
        windows.append(((x-3.,y-3.,66.),(x+3.,y+3.,102.)))
    for obj in doc.Objects:
        key=obj.Name
        if obj.isDerivedFrom("Mesh::Feature"):
            native=obj.Mesh
            if not native.CountFacets:
                continue
            shape=None
        elif obj.isDerivedFrom("Part::Feature"):
            native=shape=obj.Shape
            if shape.isNull() or not shape.Solids:
                continue
        else:
            continue
        b=box(native)
        fixed=key in wanted or key.startswith(("Head_Post","Head_Bed","Head_Prime_M14","Head_Prime_Carrier",BRIDGE,*SOCKETS))
        use=any(hits(b,w) for w in windows)
        if not (use or fixed):
            continue
        active=key not in retired and obj.Visibility
        if fixed:
            require(bool(obj.Visibility)==(key not in retired),"active flag "+key)
        row=dict(bounds=plain(b),active=bool(active),kind="Part" if shape is not None else "Mesh")
        record["parts"][key]=row
        if active and (key in seats or key.startswith(("Head_Post","Head_Bed",*SOCKETS,"PCB_ISP_JS_"))):
            require(shape is not None,"expected solid "+key)
            shape.exportBrep(str(out/(key+".brep")))
        if shape is not None and fixed:
            require(shape.isValid(),"invalid body "+key)
            row.update(volume=round(shape.Volume,6),solids=len(shape.Solids))
        if key.startswith(("Head_Post","Head_Bed","Head_Prime_M14","Head_Prime_Carrier")):
            record["axes"][key]=columns(shape,0 if key.startswith("Head_Prime") else 2)
        if key in [s+"_Fingers" for s in SOCKETS]:
            record["contacts"][key]=sorted([max_band(v,key.startswith("PCB_ISP")) for v in shape.Solids],key=lambda x:x[1])
        core=key.endswith("_Core") and key in wanted
        if not core and not (active and use):
            continue
        if key.startswith(("PCB_CPU_","PCB_ISP_")) and any(s in key for s in ("_Copper_","_Vias","_Lands","_Mask_")):
            continue
        mesh=native if shape is None else MeshPart.meshFromShape(Shape=shape,LinearDeflection=.008,
                                                                AngularDeflection=.15,Relative=False)
        pts,tri=mesh.Topology
        va=np.array([tuple(p) for p in pts],dtype=np.float64)
        faces=np.array(tri,dtype=np.int32)
        require(len(faces)==mesh.CountFacets and len(va)>3,"invalid tessellation")
        meshes[key+"_v"]=va
        meshes[key+"_f"]=faces
        row["triangles"]=len(faces)
    require(set(wanted)<=record["parts"].keys(),"incomplete native readback")
    for k in seats:
        require(k in stack["parts"] and record["parts"][k]["active"],"camera revision")
    for a,b in [("CameraCore","PlusTape"),("CameraCore","MinusTape"),("PlusTape","PlusSeat"),
                ("MinusTape","MinusSeat"),("PlusSeat","CameraLug"),("MinusSeat","CameraLug")]:
        u,v=doc.getObject(a).Shape,doc.getObject(b).Shape
        record["seats"][a+" to "+b]=dict(gap=round(u.distToShape(v)[0],7),volume=round(u.common(v).Volume,7))
    record["bridge"]=chord_path(doc,meshes)
    np.savez(out/"native.npz",**meshes)
    record["mesh_sha"]=digest(out/"native.npz")
    return record


def extract(dest):
    dest.mkdir(parents=True,exist_ok=False)
    stack=read(MECH/"stack.json")
    require(digest(SOURCE)==stack["check"]["sha"],"stale or unavailable BeniStudy.FCStd")
    doc=App.openDocument(str(SOURCE))
    try:
        report=inventory(doc,stack,dest)
    finally:
        App.closeDocument(doc.Name)
    require(digest(SOURCE)==report["file"],"source changed during extraction")
    (dest/"native.json").write_text(json.dumps(report,indent=1,allow_nan=False),"utf8")
    print("Read",len(report["parts"]),report["bridge"]["span"],report["version"])


def step_body(root,task,native):
    name=task["card"]
    data=read(ROOT/"cad/mfg_parts/head"/(name+".json"))
    source=root/task["path"]
    require(digest(source)==task["sha"],"changed STEP input")
    s=Part.read(str(source))
    require(len(s.Solids)==1 and s.isValid() and s.Volume>0,"invalid STEP")
    b=box(s)
    bounds=np.array(b[3:])-np.array(b[:3])
    thick=data["thickness"]
    outer=sum(data["layers"][i] for i in (0,-1))+2*data["process"]["mask"]
    require(max(abs(bounds-[data["width"],data["height"],thick-outer]))<1.e-6,"STEP dimensions")
    require(max(abs(b[j]+b[j+3]) for j in (0,1))<1.e-6 and abs(b[2])<1.e-6,"STEP origin")
    holes=[q for q in columns(s,2) if q[3]>.7 and abs(q[5]-q[4]-bounds[2])<ERROR]
    require(len(holes)==len(task["holes"])==4,"unidentified STEP holes")
    pose=plane_map(data)
    pose.Base+=App.Vector(0,0,native["transform"][name]["lift"])
    origin=pose.Base
    actual={}
    for h in task["holes"]:
        nearest=min(holes,key=lambda r:np.linalg.norm(np.array(r[:2])-h["uv"]))
        require(np.linalg.norm(np.array(nearest[:2])-h["uv"])<ERROR and abs(nearest[3]-h["radius"])<ERROR,
                "reimported hole changed")
        actual[h["key"]]=dict(uv=nearest[:2],xyz=plain(list(pose.multVec(App.Vector(*nearest[:2],0.)))),radius=nearest[3])
        holes.remove(nearest)
    pose.Base=origin-pose.Rotation.multVec(App.Vector(0,0,bounds[2]/2))
    s.Placement=pose.multiply(s.Placement)
    require(s.isValid(),"invalid placed STEP")
    checks={}
    if name!="Sensor":
        for i in range(1,5):
            ref="Head_Post"+str(i)+"_M2"
            tube=max(native["axes"][ref],key=lambda a:a[5]-a[4])
            x,y,z,r,low,high=tube
            key=min(actual,key=lambda k:np.linalg.norm(np.array(actual[k]["xyz"][:2])-[x,y]))
            centre=actual[key]["xyz"]
            d=float(np.linalg.norm(np.array(centre[:2])-[x,y]))
            sep=actual[key]["radius"]-r-d
            shaft=Part.makeCylinder(r,high-low,App.Vector(x,y,low))
            require(box(s)[2]>=low and box(s)[5]<=high,"shank length")
            volume=s.common(shaft).Volume
            dist=s.distToShape(shaft)[0]
            require(abs(dist-max(0,sep))<ERROR and (volume>1.e-6)==(sep<-ERROR),"shaft clearance")
            checks[key]=dict(axis=[x,y],post=i,offset=round(d,7),margin=round(sep,7),volume=round(volume,8),
                             gap=round(dist,7),radius=r)
        require(len(checks)==len(actual),"post alignment")
    return s,dict(card=name,thickness=round(bounds[2],6),skin=round(outer,6),finished=thick,holes=actual,
                  volume=round(s.Volume,7),world=plain(box(s)),checks=checks)


def grips(native,out):
    from pilot_access import pinch,HANDS,HAND_REF
    store={}
    inputs={}
    for key,side in zip(SOCKETS,(0,-1)):
        ref=key.split("_")[1]
        _,y,z=native["bridge"]["controls"][side]
        mouth=native["parts"][key+"_Case"]["bounds"][0]
        start=mouth-1.
        inputs[ref]=dict(x=start,y=y,z=z)
        for kind in HANDS:
            for piece,solid in pinch(kind,start,y,z,sum(native["bridge"]["gauges"])/2,90).items():
                require(solid.isValid() and solid.Volume>0,"invalid grip")
                mesh=MeshPart.meshFromShape(Shape=solid,LinearDeflection=.015,AngularDeflection=.18,Relative=False)
                v,i=mesh.Topology
                token=ref+"_"+kind+"_"+piece
                store[token+"_v"]=np.array([list(p) for p in v])
                store[token+"_f"]=np.array(i,dtype=np.int32)
    np.savez(out/"hands.npz",**store)
    return dict(geometry=HAND_REF,positions=inputs,spin_deg=90,grip_back_mm=1.)


def check_steps(root):
    job=read(root/"exchange.json")
    native=read(root/"native"/"native.json")
    require(native["file"]==job["source"]==digest(SOURCE),"source revision")
    records={}
    for k,t in job["cases"].items():
        _,records[k]=step_body(root,t,native)
    from head_flex import build_samples,feed_shapes
    with np.load(root/"native"/"native.npz") as src:
        flex=build_samples(native,src,root)
    feed=feed_shapes(native,flex["settings"],root)
    result=dict(steps=records,hands=grips(native,root),flex=flex,feed=feed)
    (root/"steps.json").write_text(json.dumps(result,indent=1,allow_nan=False),"utf8")
    print("STEP",[(k,r["checks"].get("H2",{}).get("volume")) for k,r in records.items()])


def review_parts(root,doc,job,native):
    import Mesh
    expected={}
    groups={}
    for label in ("BoardExchange","CameraStudy","FixedParts","FPC_Bridge","PlacementChange"):
        groups[label]=doc.addObject("App::DocumentObjectGroup",label)
    def add(name,body,group,is_mesh=False):
        ft="Mesh" if is_mesh else "Part"
        obj=doc.addObject(ft+"::Feature",name)
        require(obj.Name==name,"renamed "+name)
        groups[group].addObject(obj)
        if is_mesh:
            require(body.isSolid() and not body.hasNonUniformOrientedFacets(),"invalid review laminate "+name)
            obj.Mesh=body
            count=body.CountFacets
        else:
            require(body.isValid() and len(body.Solids)>0,"invalid extracted body "+name)
            obj.Shape=body
            count=len(body.Solids)
        expected[name]=dict(kind=ft,world=plain(box(body)),count=count)
        return obj
    for key in ("CPU","ISP"):
        s,data=step_body(root,job["cases"][key],native)
        obj=add(key+"_BareStep",s,"BoardExchange")
        obj.addProperty("App::PropertyLength","FinishedGauge","Fit").FinishedGauge=data["finished"]
        obj.addProperty("App::PropertyLength","StepGauge","Fit").StepGauge=data["thickness"]
        obj.addProperty("App::PropertyString","SourcePCB","Fit").SourcePCB=job["cases"][key]["project"]
    scene=("CameraCore","CameraTail","CameraLug","CameraBond","MinusTape","PlusTape","MinusSeat","PlusSeat")
    keep=("Head_Post","Head_Bed","PCB_CPU_JI_","PCB_ISP_JX_","PCB_ISP_JS_")
    for k,r in native["parts"].items():
        if not r["active"] or not (k.startswith(keep) or k in scene):
            continue
        body=Part.read(str(root/"native"/(k+".brep")))
        require(np.max(np.abs(np.array(box(body))-r["bounds"]))<ERROR,"placement "+k)
        add(k,body,"CameraStudy" if k in scene else "FixedParts")
    def mesh(v,i):
        return Mesh.Mesh(([App.Vector(*p) for p in v.tolist()],list(map(tuple,i.tolist()))))
    with np.load(root/"caps.npz") as data:
        for entry in sorted(data.files):
            if entry.endswith("_v"):
                name=entry[:-2]
                add(name,mesh(data[entry],data[name+"_f"]),"PlacementChange",True)
    with np.load(root/"alternates.npz") as data:
        meta=read(root/"steps.json")["flex"]
        for key in ("Core","Copper","Seal"):
            base="candidate_"+key
            obj=add("Study_"+key,mesh(data[base+"_v"],data[base+"_f"]),"FPC_Bridge",True)
            if key=="Core":
                obj.addProperty("App::PropertyVectorList","Stations","Fit").Stations=[
                    App.Vector(*p) for p in meta["variants"]["candidate"]["stations"]]
                obj.addProperty("App::PropertyLength","MinimumStaticScreen","Fit").MinimumStaticScreen=meta["settings"]["min_inside"]
                obj.addProperty("App::PropertyString","Status","Fit").Status="Local guide only. Hand access and stiffener unresolved."
    doc.recompute()
    return expected


def save_review(root):
    job=read(root/"exchange.json")
    native=read(root/"native/native.json")
    require(native["file"]==job["source"]==digest(SOURCE),"source revision")
    target=root/"HeadFit.FCStd"
    require(not target.exists(),"previous review")
    doc=App.newDocument("HeadFit")
    try:
        expected=review_parts(root,doc,job,native)
        doc.saveAs(str(target))
    finally:
        App.closeDocument(doc.Name)
    check=App.openDocument(str(target))
    try:
        check.recompute()
        result={}
        for k,r in expected.items():
            obj=check.getObject(k)
            if r["kind"]=="Part":
                geom=obj.Shape
                require(geom.isValid() and len(geom.Solids)==r["count"],"reopened Part "+k)
            else:
                geom=obj.Mesh
                require(geom.isSolid() and geom.CountFacets==r["count"],"reopened Mesh "+k)
            require(np.max(np.abs(np.array(box(geom))-r["world"]))<ERROR,"reopened position "+k)
            result[k]=plain(box(geom))
        require(len(check.Objects)==len(result)+5,"missing review parts")
        require(len(check.getObject("Study_Core").Stations)==len(read(root/"steps.json")["flex"]["variants"]["candidate"]["stations"]),
                "missing review control")
        parts=check.getObject("Study_Copper").Mesh
        vertices,faces=parts.Topology
        np.savez(root/"reopen.npz",strip_v=np.array([list(p) for p in vertices]),strip_f=np.array(faces))
        (root/"reopened.json").write_text(json.dumps(result,indent=1,allow_nan=False),"utf8")
        print("Reopened",len(result),"objects")
    finally:
        App.closeDocument(check.Name)


def populated(data,report):
    require(digest(SOURCE)==report["source_fc"],"different assembly")
    doc=App.openDocument(str(SOURCE))
    try:
        for obj in doc.Objects:
            k=obj.Name
            if not k.startswith(("PCB_CPU_","PCB_ISP_")) or k+"_v" in data or not obj.Visibility:
                continue
            if k.endswith(("_Core","_Vias")) or "_Copper_" in k or "_Lands_" in k:
                continue
            if obj.isDerivedFrom("Part::Feature"):
                mesh=MeshPart.meshFromShape(Shape=obj.Shape,LinearDeflection=.01,AngularDeflection=.16,Relative=False)
            elif obj.isDerivedFrom("Mesh::Feature"):
                mesh=obj.Mesh
            else:
                continue
            v,i=mesh.Topology
            verts=np.array([list(p) for p in v],dtype=np.float64)
            faces=np.array(i,dtype=np.int32)
            if k in ("PCB_CPU_Set_B_C_Case_Pattern","PCB_CPU_Set_B_C_Cap_Pattern","PCB_CPU_Set_B_joint_Wet_Pattern"):
                for name,rec in report["registration"]["parts"].items():
                    x,y,_=rec["initial"]
                    keep=(np.abs(verts[:,0]-x)>.16)|(np.abs(verts[:,1]-y)>.394)
                    retained=keep[faces]
                    require(np.all(retained.all(axis=1)==retained.any(axis=1)),"clipped body "+name)
                    old=len(faces)
                    faces=faces[retained.all(axis=1)]
                    match="_Body" if "_Case_" in k else "_Joint" if "joint" in k else "_Ends"
                    require(old-len(faces)==sum(len(data[key+"_f"]) for key in rec["shapes"] if match in key),
                            "changed capacitor mesh "+k)
            data[k+"_v"]=verts
            data[k+"_f"]=faces
    finally:
        App.closeDocument(doc.Name)


def surfaces(src,target,context=False):
    scene=App.openDocument(str(src))
    try:
        data={}
        for obj in scene.Objects:
            key=obj.Name
            if obj.isDerivedFrom("Part::Feature"):
                initial=box(obj.Shape)
                surface=MeshPart.meshFromShape(Shape=obj.Shape,LinearDeflection=.005,AngularDeflection=.12,Relative=False)
            elif obj.isDerivedFrom("Mesh::Feature"):
                surface=obj.Mesh
                initial=box(surface)
            else:
                continue
            v,i=surface.Topology
            require(len(i)>0 and len(v)>3,"empty mesh "+key)
            if obj.isDerivedFrom("Part::Feature"):
                b=obj.Shape.optimalBoundingBox(False,False)
                data[key+"_exact"]=np.array([b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax])
            data[key+"_bounds"]=np.array(initial)
            data[key+"_v"]=np.array([list(p) for p in v],dtype=np.float64)
            data[key+"_f"]=np.array(i,dtype=np.int32)
        if context:
            populated(data,read(src.with_name("fit.json")))
        np.savez_compressed(target,**data)
        print("Surfaces",sum(1 for k in data if k.endswith("_v")))
    finally:
        App.closeDocument(scene.Name)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",required=True,type=Path)
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--steps",action="store_true")
    modes.add_argument("--review",action="store_true")
    modes.add_argument("--mesh",type=Path)
    parser.add_argument("--context",action="store_true")
    args=parser.parse_args()
    if args.mesh:
        surfaces(args.mesh.resolve(),args.out.resolve(),args.context)
    else:
        (save_review if args.review else check_steps if args.steps else extract)(args.out.resolve())
