from build_module import *
from assembly_sources import get,dump,sha,WORK
from head_profile import X,CAM,cups
from zipfile import ZipFile
import sys
KEY="Head_Cowl_Dorsal"
def relieved(cap,root_radius):
    tool=Part.makeCone(root_radius,root_radius+4.535*2.,2.,V(56.,0.,CAM),X)
    return cap.cut(tool),tool
def inspect(job,rad):
    directory=WORK/job
    directory.mkdir(exist_ok=True)
    src=WORK/"cap03"
    ref=get(src/"assembly.json")
    if sha(src/"assembly.FCStd")!=ref["sha256"]:raise ValueError("stale head")
    with ZipFile(src/"assembly.FCStd") as pkg:
        cap=Part.Shape()
        cap.importBrepFromString(pkg.read(KEY+".Shape.brp").decode("ascii"))
    revision,tool=relieved(cap,rad)
    print("shape",len(revision.Solids),cap.Volume,revision.Volume,len(revision.Faces),revision.isValid(),flush=True)
    if not revision.isValid() or len(revision.Solids)!=1:raise ValueError("relief")
    revision.exportBrep(str(directory/"relief.brep"))
    for inner in cups(1.42):
        print("edge reserve",inner.distToShape(tool)[0],flush=True)
    margin=[]
    for face in revision.Faces:
        if isinstance(face.Surface,Part.Cone):
            margin.append(dict(area=face.Area,box=str(face.BoundBox)))
    print(margin[:4],flush=True)
    v,i=revision.tessellate(.007)
    print(len(i),flush=True)
    np.savez(directory/"direct.npz",v=np.array([tuple(x) for x in v]),i=np.asarray(i))
    dump(directory/"cut.json",dict(source=ref["sha256"],edge=margin,front_land_mm=56,radius_mm=rad,slope=4.535,previous_mm3=cap.Volume,after_mm3=revision.Volume,shape=sha(directory/"relief.brep")))
if __name__=="__main__":inspect(sys.argv[1],float(sys.argv[2]))
