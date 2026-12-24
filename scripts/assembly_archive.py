from drive_fit import WORK
from pose_catalog import *
from process_spec import specs,CATALOG,PROCESS_REFERENCES
from scipy.spatial.transform import Rotation
from apply_fcstd_gui import inject_gui_document
from collections import Counter
from zipfile import ZipFile,ZIP_DEFLATED
import xml.etree.ElementTree as ET
import sys,time

def annotation(node,key,kind,value):
    props=node.find("Properties")
    q=props.find("Property[@name='"+key+"']")
    if q is None:
        q=ET.SubElement(props,"Property",dict(name=key,type="App::Property"+kind,group="Engineering",doc="",attr="0",ro="0",hide="0",status="2097152"))
        props.set("Count",str(int(props.get("Count"))+1))
    if q.get("type")!="App::Property"+kind:raise ValueError((key,q.get("type"),kind))
    for k in list(q):q.remove(k)
    obj=ET.SubElement(q,kind)
    if kind=="StringList":
        obj.set("count",str(len(value)))
        for s in value:ET.SubElement(obj,"String",value=s)
    else:obj.set("value",str(value))
def camera():
    z=np.array([1.,-.615,.347])
    z/=np.linalg.norm(z)
    x=np.cross([0.,0.,1.],z)
    x/=np.linalg.norm(x)
    y=np.cross(z,x)
    Q=Rotation.from_matrix(np.column_stack([x,y,z])).as_rotvec()
    a=np.linalg.norm(Q)
    return dict(position=" ".join("%.10g"%n for n in (z*520.+[0.,0.,110.])),orientation=" ".join("%.12g"%n for n in [*Q/a,a]),height=295.)
def zipfile(folder,name):
    frame=get(folder/"frame.json")
    chassis=folder/"chassis.FCStd"
    if sha(chassis)!=frame["source"]:raise ValueError(chassis)
    parts,docs,old,upright=model(frame["profile"])
    parts=specs(parts)
    if frame["inputs"]!={k:v["sha256"] for k,v in docs.items()}:raise ValueError("frame source")
    by=defaultdict(list)
    for k,(j,r) in parts.items():by[j].append(k)
    if set(parts)!=set(frame["pegs"]):raise ValueError("membership")
    target=folder/(name+".FCStd")
    if target.exists():raise FileExistsError(target)
    table={}
    t=time.monotonic()
    with ZipFile(target,"x",compression=ZIP_DEFLATED,compresslevel=2) as product:
        with ZipFile(chassis) as origin:
            root=ET.fromstring(origin.read("Document.xml"))
            for item in origin.namelist():
                if item not in ("Document.xml","GuiDocument.xml"):product.writestr(item,origin.read(item))
        nodes=root.find("Objects")
        info=root.find("ObjectData")
        groups={obj.get("name"):obj for obj in info}
        deps={n.get("Name"):n for n in nodes.findall("ObjectDeps")}
        if len(deps)!=len(info):raise ValueError("dependency graph")
        declaration=nodes.findall("Object")
        for o in declaration:nodes.remove(o)
        idx=1+max(int(o.get("id")) for o in declaration)
        labels=set(groups)
        filenames=set(product.namelist())
        for j,names in by.items():
            with ZipFile(WORK/j/"assembly.FCStd") as file:
                data=ET.fromstring(file.read("Document.xml"))
                objects={o.get("name"):o for o in data.find("ObjectData")}
                headers={o.get("name"):o for o in data.find("Objects").findall("Object")}
                arcs={o.get("Name"):o for o in data.find("Objects").findall("ObjectDeps")}
                for key in names:
                    if key in labels or int(arcs[key].get("Count")):raise ValueError((key,"not a leaf"))
                    labels.add(key)
                    r=parts[key][1]
                    visible=active(key,"standard")
                    parent=frame["pegs"][key]
                    rel=groups[parent].find('./Properties/Property[@name="Group"]/LinkList')
                    if rel is None:raise ValueError(parent)
                    ET.SubElement(rel,"Link",value=key)
                    rel.set("count",str(len(rel)))
                    entry=deps[parent]
                    ET.SubElement(entry,"Dep",Name=key)
                    entry.set("Count",str(len(entry)))
                    nodes.append(arcs[key])
                    header=headers[key]
                    header.set("id",str(idx))
                    idx+=1
                    declaration.append(header)
                    obj=objects[key]
                    files={}
                    for attr in obj.iter():
                        member=attr.get("file")
                        if not member:continue
                        unique=member if member.startswith(key+".") else key+"."+member
                        if unique in filenames:raise KeyError(unique)
                        filenames.add(unique)
                        attr.set("file",unique)
                        blob=file.read(member)
                        files[unique]=hashlib.sha256(blob).hexdigest()
                        product.writestr(unique,blob)
                    if not files or header.get("type") not in ("Part::Feature","Mesh::Feature"):raise ValueError((key,"body"))
                    for name1,value in {"FastenerInterface":r["mount"],"JointType":r["joint_type"],"MaterialName":r["material_std"],"MfgProcess":r["mfg_process"],"KinematicGroup":r["motion"],"MaterialKey":r["material_key"],"OriginDocument":j,"ObjectID":key,"Label2":r["zh_name"]}.items():
                        annotation(obj,name1,"String",value)
                    for prop,field in (("SurfaceFinish","surface_finish"),("Protection","protection"),("AssemblyPhase","assembly_phase"),("EvidenceBasis","confidence"),("ProcessBasis","process_basis"),("AnalysisMaterial","analysis_material_key"),("CADSource","evidence")):
                        annotation(obj,prop,"String",r[field])
                    annotation(obj,"PartMark","String",json.dumps(r["identification"],ensure_ascii=False) if r["identification"] else "")
                    annotation(obj,"AssemblyOrder","Integer",r["assembly_order"])
                    annotation(obj,"Mass_g","Float",r["mass_g"])
                    annotation(obj,"MountingTargets","StringList",r["mating_targets"])
                    annotation(obj,"Visibility","Bool","true" if visible else "false")
                    info.append(obj)
                    table[key]=dict(files=files,kind=header.get("type"),job=j,parent=parent,visible=visible)
            print(j,len(table),round(time.monotonic()-t,2),flush=True)
        if not table.keys()==parts.keys():raise AssertionError("omission")
        nodes.extend(declaration)
        count=str(len(info))
        info.set("Count",count)
        nodes.set("Count",count)
        if len(declaration)!=len(info) or len(nodes)!=2*len(info):raise AssertionError("declared count")
        product.writestr("Document.xml",ET.tostring(root,encoding="utf-8",xml_declaration=True))
    display=folder/(name+".json")
    views=dict(cad_camera=camera(),process_references=PROCESS_REFERENCES,materials=CATALOG,parts=[dict(r,document=j,seat=frame["pegs"][k],display_default=table[k]["visible"]) for k,(j,r) in parts.items()])
    dump(display,views)
    print(inject_gui_document(str(target),str(display)),flush=True)
    views["sha256"]=sha(target)
    dump(display,views)
    dump(folder/(name+"_files.json"),dict(sha=views["sha256"],parts=table,types=Counter(v["kind"] for v in table.values()),frame=sha(folder/"frame.json")))
    print("saved",len(table),target.stat().st_size,round(time.monotonic()-t,2))
if __name__=="__main__":zipfile(AS_BUILT/sys.argv[1],sys.argv[2])
