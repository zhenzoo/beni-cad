from build_module import App,Part
from assembly_sources import *
from zipfile import ZipFile
from collections import Counter
import xml.etree.ElementTree as ET
import sys,time
import Mesh
def check(src):
    start=time.monotonic()
    root=src.parent
    dig=get(root/(src.stem+"_files.json"))
    manifest=get(src.with_suffix(".json"))
    profile=get(root/"frame.json")
    if sha(src)!=dig["sha"] or manifest["sha256"]!=dig["sha"] or sha(root/"frame.json")!=dig["frame"]:raise ValueError("different bundle")
    index={r["id"]:r for r in manifest["parts"]}
    if index.keys()!=dig["parts"].keys():raise ValueError("different lists")
    actual={}
    with ZipFile(src) as package:
        names=package.namelist()
        if len(set(names))!=len(names):raise ValueError("duplicates")
        view=ET.fromstring(package.read("GuiDocument.xml"))
        looks={v.get("name"):v for v in view.find('ViewProviderData')}
        if len(looks)!=int(view.find("ViewProviderData").get("Count")):raise ValueError("view records")
        for key,row in dig["parts"].items():
            if looks[key].find('./Properties/Property[@name="Visibility"]/Bool').get("value")!=str(row["visible"]).lower():raise ValueError("view "+key)
            for f,h in row["files"].items():
                if hashlib.sha256(package.read(f)).hexdigest()!=h:raise ValueError("changed payload "+key)
    print("archive",len(index),round(time.monotonic()-start,2),flush=True)
    d=App.openDocument(str(src))
    objects={o.Name:o for o in d.Objects}
    check={k:v for k,v in objects.items() if v.TypeId in ("Part::Feature","Mesh::Feature")}
    if check.keys()!=index.keys():raise ValueError(list(check.keys()^index.keys())[:12])
    shapes=Counter()
    groups={k:o for k,o in objects.items() if o.TypeId=="App::Part"}
    if groups.keys()!=profile["global_mm"].keys():raise ValueError("groups")
    for k,group in groups.items():
        m=group.getGlobalPlacement().toMatrix()
        if not np.allclose(np.asarray(m.A).reshape(4,4),profile["global_mm"][k],rtol=0.,atol=1.e-7):raise ValueError("frame "+k)
    expected_mass=sum(r["mass_g"] for r in index.values() if r["display_default"])
    received=0.
    errors=[]
    for k,v in check.items():
        rec=index[k]
        tag=dig["parts"][k]
        p=v.getParentGeoFeatureGroup()
        good=(v.TypeId==tag["kind"] and v.ObjectID==k and v.MaterialKey==rec["material_key"] and p.Name==tag["parent"] and list(v.MountingTargets)==rec["mating_targets"] and v.KinematicGroup==rec["motion"] and v.Visibility==tag["visible"] and abs(v.Mass_g-rec["mass_g"])<1.e-9)
        for prop,field in (("SurfaceFinish","surface_finish"),("Protection","protection"),("AssemblyPhase","assembly_phase"),("EvidenceBasis","confidence"),("AnalysisMaterial","analysis_material_key"),("CADSource","evidence"),("MfgProcess","mfg_process"),("FastenerInterface","mount"),("MaterialName","material_std"),("JointType","joint_type"),("AssemblyOrder","assembly_order")):
            if getattr(v,prop)!=rec[field]:raise ValueError((k,prop,getattr(v,prop),rec[field]))
        if json.loads(v.PartMark or "{}")!=rec["identification"] or v.OriginDocument!=rec["document"]:raise ValueError(("origin",k))
        ok=good and "Invalid" not in v.State
        if tag["visible"]:received+=v.Mass_g
        if v.TypeId=="Mesh::Feature":
            n=v.Mesh.CountFacets
            ok=ok and n==rec["polygons"]
        else:
            ok=ok and not v.Shape.isNull()
            n=v.Shape.ShapeType
        if not ok:errors.append((k,v.State,good,n))
        shapes[v.TypeId]+=1
        actual[k]=[p.Name,n,v.MaterialKey,v.KinematicGroup,tag["visible"]]
    if errors or abs(received-expected_mass)>.000001:raise ValueError((errors[:10],received,expected_mass))
    status=dict(file=sha(src),hashes_checked=sum(len(x["files"]) for x in dig["parts"].values()),shapes=shapes,parts=actual,groups=len(groups),materials=Counter(a["material_key"] for a in index.values()),metadata=sha(src.with_suffix(".json")),visible_mass_g=received,pose=profile["attitude"],version=App.Version()[:3])
    print("native",shapes,len(actual),len(groups),received,round(time.monotonic()-start,2),flush=True)
    App.closeDocument(d.Name)
    dump(root/(src.stem+"_open.json"),status)
if __name__=="__main__":check(AS_BUILT/sys.argv[1]/(sys.argv[2]+".FCStd"))
