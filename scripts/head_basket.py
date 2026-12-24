from rig_pair import *
from build_module import group
from head_profile import LIFT,Z0,Y0
from head_card import Deck,shapes_for,BOARD,GROUP
from head_fixture import Fixture
from collections import defaultdict
import argparse,math

D=Z0-74.35
def lateral(name):
    if name.startswith("PCB_EyeL_"):return Y0-33.57
    if name.startswith("PCB_EyeR_"):return 33.57-Y0
    return 0.
def displacement(name):
    if name.startswith(("PCB_CPU_","PCB_ISP_","Head_")):return LIFT
    if name.startswith("PCB_Eye"):return D
    return 0.

class Bridge(Fixture):
    def flex(self,name,title,ab,ctrl,pins,axis=(0,1,0),end=None,pitch=.4):
        f=lambda t,d:[(x,y,z+d) for x,y,z in t]
        if name=="Bridge":
            ctrl=f(ctrl,LIFT)
        elif name=="Image":
            ctrl=f(ctrl[:2],LIFT)+[(28.74,0.,63.29),*ctrl[3:]]
        elif name=="Ranging":
            ctrl=f(ctrl[:1],LIFT)+[(20.601,0.,87.117),(20.193,0.,83.001),ctrl[-1]]
        elif name.startswith("Light"):
            ctrl=f(ctrl[:3],LIFT)+[(x,y+math.copysign(1.,y)*(Y0-33.57),z+D) for x,y,z in ctrl[3:]]
        elif name.startswith("Mic"):
            if name=="Mic3":
                ctrl=f(ctrl[:2],LIFT)+[(-9.9,-34.91,93.318),(-18.54,-19.4,93.338),(-23.611,-8.,91.7)]+ctrl[-2:]
            else:
                ctrl=f(ctrl[:2],LIFT)+[(*ctrl[2][:2],89.43)]+ctrl[3:]
        else:raise KeyError(name)
        super().flex(name,title,ab,ctrl,pins,axis,end,pitch)

def recable(job):
    t=time.monotonic()
    d=App.newDocument("Beni_Pigtail")
    root=group(d,"Beni_Assembly")
    head=group(d,GROUP,root)
    reg=PartRegistry(d)
    k="ISP"
    b=json.loads((BOARD/(k+".json")).read_text("utf8"))
    deck=Deck(d,reg,group(d,"Head_Electronics_ISP",head),b,None)
    deck.proto={}
    deck.repeated=defaultdict(list)
    p=next(p for p in b["parts"] if p["ref"]=="JS")
    shapes_for(deck,p)
    for q in reg.items:reg.objs[q["id"]].Placement=App.Placement(V(0,0,LIFT),App.Rotation()).multiply(reg.objs[q["id"]].Placement)
    fixture=Bridge(d,reg,group(d,"Head_Interconnects",head))
    fixture.signal()
    finish(d,reg.items,dict(boards={},board_count=0),job,{},set(),t)
    (WORK/job/"paths.json").write_text(json.dumps(fixture.links,indent=1,ensure_ascii=False),"utf8")

def merge(job,fix,additions):
    start=time.monotonic()
    d=App.newDocument("Beni_Yaw_Load")
    root=group(d,"Beni_Assembly")
    head=group(d,GROUP,root)
    boards={}
    srcs={}
    rows={}
    sources={}
    versions={}
    for tag in ["die04","die05","carrier05","socket01",fix]+additions:
        m=json.loads((WORK/tag/"assembly.json").read_text("utf8"))
        if hashlib.sha256((WORK/tag/"assembly.FCStd").read_bytes()).hexdigest()!=m["sha256"]:raise ValueError(tag)
        versions[tag]=m["sha256"]
        for k,r in m["pcbs"]["boards"].items():
            shift=displacement(k) if tag in ("die04","die05") else 0.
            if shift:
                r["artwork_origin"]=r["origin_mm"].copy()
                r["origin_mm"][2]+=shift
                r["origin_mm"][1]+=lateral(k)
            boards[k]=r
        for item in m["parts"]:sources[item["id"]]=tag
    for tag in versions:
        a,meta=read_module(tag)
        package=np.load(WORK/tag/"assembly.npz")
        for old in meta["parts"]:
            k=old["id"]
            if sources[k]!=tag:continue
            item=deepcopy(old)
            parent=item["parent_group"]
            grp=d.getObject(parent) or group(d,parent,head)
            src=a.getObject(k)
            delta=displacement(k) if tag in ("die04","die05","carrier05","socket01") else 0.
            dy=lateral(k)
            mat=V(0.,dy,delta)
            is_mesh=src.TypeId=="Mesh::Feature"
            q=clone(d,src,k,grp,None if is_mesh else src.Shape.translated(mat),opposite=False)
            if delta:
                if is_mesh:
                    mesh=q.Mesh.copy()
                    mesh.translate(0.,dy,delta)
                    q.Mesh=mesh
                details=item["detail"]
                if "path_mm" in details:
                    details["path_mm"]=[[x,y+dy,z+delta] for x,y,z in details["path_mm"]]
                    if hasattr(q,"ControlPolygon"):q.ControlPolygon=[V(*v) for v in details["path_mm"]]
                item["installed_offset_mm"]=[0.,dy,delta]
            item["inherit"]=tag
            rows[k]=item
            srcs[k]=(package,old,[0.,dy,delta])
            if delta and k.endswith("Core"):
                bound=q.Mesh.BoundBox if is_mesh else q.Shape.BoundBox
                if abs(bound.Center.z-boards[k]["origin_mm"][2])>.24:raise ValueError((k,bound.Center.z))
        App.closeDocument(a.Name)
        print(tag,len(rows),round(time.monotonic()-start,1),flush=True)
    if set(rows)!=set(sources):raise RuntimeError("incomplete build")
    finish(d,list(rows.values()),dict(boards=boards,board_count=len(boards)),job,srcs,set(),start)
    for f in ["paths.json"]:(WORK/job/f).write_bytes((WORK/fix/f).read_bytes())
    (WORK/job/"versions.json").write_text(json.dumps(versions,indent=1),"utf8")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--fix")
    p.add_argument("--extra",nargs="*",default=[])
    z=p.parse_args()
    if z.fix:merge(z.job,z.fix,z.extra)
    else:recable(z.job)
