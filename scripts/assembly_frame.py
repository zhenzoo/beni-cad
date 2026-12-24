from build_module import App,group
from pose_catalog import *
import os,sys,time,shutil
def prepare(out,package):
    rows,docs,old,profile=model(package)
    spec=layout(rows,profile)
    original=ROOT/"cad"/"beni_assembly.FCStd"
    prior=AS_BUILT/"prior"/"beni_assembly.FCStd"
    prior.parent.mkdir(exist_ok=True,parents=True)
    if not prior.exists():shutil.copyfile(original,prior)
    if not prior.stat().st_size:raise IOError("prior")
    file=out/"frame.FCStd"
    if file.exists():raise FileExistsError(file)
    shutil.copyfile(prior,file)
    doc=App.openDocument(str(file))
    groups={o.Name:o for o in doc.Objects if o.TypeId=="App::Part"}
    initial=set(groups)
    if FRAME_ROOT not in initial:raise ValueError("root")
    for o in list(doc.Objects):
        if o.TypeId=="Part::Feature":doc.removeObject(o.Name)
    doc.recompute()
    if initial-spec["matrices"].keys():raise ValueError(initial-spec["matrices"].keys())
    for name,parent in spec["groups"].items():
        if name in groups:
            if groups[name] not in groups[parent].Group:raise ValueError(("legacy parent",name,parent))
        else:
            if parent not in groups:raise KeyError((name,parent))
            groups[name]=group(doc,name,groups[parent])
            if groups[name].Name!=name:raise ValueError((name,groups[name].Name))
    for k,v in spec["matrices"].items():
        p=groups[k]
        p.Placement=App.Placement(App.Matrix(*v.ravel().tolist()))
        p.Visibility=True
    doc.Label="Beni"
    doc.recompute()
    for k,obj in groups.items():
        actual=np.array(obj.getGlobalPlacement().toMatrix().A).reshape(4,4)
        if not np.allclose(spec["global_mm"][k],actual,rtol=0.,atol=1.e-7):raise ValueError(("transform",k))
    doc.saveAs(str(out/"chassis.FCStd"))
    App.closeDocument(doc.Name)
    spec.update(baseline=sha(prior),inputs={k:v["sha256"] for k,v in docs.items()},profile=package,source=sha(out/"chassis.FCStd"))
    dump(out/"frame.json",spec)
    print(len(initial),len(groups),len(rows),flush=True)
if __name__=="__main__":
    out=AS_BUILT/sys.argv[1]
    out.mkdir(exist_ok=True)
    opts=dict(check_structure_only=True,jobs=[]) if "--trial" in sys.argv else get(AS_BUILT/"display.json")
    prepare(out,opts)
