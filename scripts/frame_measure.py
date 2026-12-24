from candidate_mesh import read_module,WORK
from torso_frame import *
from datum_board import rear_laminate
from bay_pose import closer
import time,itertools,json,sys
def read(p,k):
    return Part.read(str(p/(k+".brep")))


def report(a,b,name,other):
    x=a.common(b)
    if x.isNull():return None
    if not x.isValid():return dict(type="invalid_intersection",pair=[name,other])
    if abs(x.Volume)>1.e-5:
        box=x.optimalBoundingBox(False,False)
        return dict(type="collision",pair=[name,other],mm3=round(x.Volume,5),
            limits=[vtuple(t) for t in [box.Center-V(box.XLength*.5,box.YLength*.5,box.ZLength*.5),box.Center+V(box.XLength*.5,box.YLength*.5,box.ZLength*.5)]])


def run():
    p=WORK/sys.argv[1]
    a={}
    t=time.monotonic()
    pairs=[]
    collisions=[]
    keys=["Plate_Profile","Sleeve","Petal","Bearing_Washer","Rail","gold_brass","screw","tray","optics"]
    keys+=[k for k in ("aft","hinge","flap","toe","bridge","neck","topside","inlay","bracket","DockContact","RibBlock","JointCover","sponge","BodyBadge","guide","Letter") if (p/(k+".brep")).exists()]
    if (p/"neck.brep").exists():
        keys+=sorted(q.stem for q in p.glob("*.brep") if q.stem not in keys and q.stem!="guard")
    for k in keys:
        a[k]=read(p,k)
    a["Carrier"]=rear_laminate()
    for k in keys+["Carrier"]:
        for key in a:
            if key==k:break
            pairs.append((k,key))
    selected=("Hip_Timing_Belt_","Hip_Crown_","Hip_Journal_","Hip_Main_Bearing_","Thigh_Hip_Dust_Seal_","Hip_Journal_Clip_","Hip_Flange_","Central_Hip_Motor_Bracket","Hip_Belt_Tensioner_","Hip_Pinion_","Hip_Bearing_Seals_2RS_","Hip_ESC_Saddle_","Knee_Shaft_Clips_","Thigh_Outer_Shell_","Thigh_Return_Shell_","Thigh_Hip_Shoulder_")
    def from_module(x,match,offset=O):
        doc,data=read_module(x)
        for r in data["parts"]:
            k=r["id"]
            if not match(k):continue
            s=closer(doc,k)
            if offset.Length>0:s.translate(offset)
            a[k]=s
            for label in keys:pairs.append((k,label))
        App.closeDocument(doc.Name)
    from_module("pack09",lambda k:(k!="Battery_Bay_Housing" or "guide" not in a) and k in ("Battery_Bay_Housing","Battery_QuickRelease_Latch","PDB_Blade_Housing","Battery_Pack_Housing","Battery_Pack_Nose","Battery_Grip_Texture_Left"),V(*shift()))
    from_module("flex02",lambda k:(k.startswith(selected) and not k.endswith("Right")))
    print("checking",len(a),len(pairs),flush=True)
    checked=[]
    for i,(u,v) in enumerate(pairs):
        if len(sys.argv)>2 and u not in sys.argv[2:] and v not in sys.argv[2:]:continue
        if not a[u].BoundBox.intersect(a[v].BoundBox):continue
        checked.append((u,v))
        clash=report(a[u],a[v],u,v)
        if clash:
            print(clash,flush=True)
            collisions.append(clash)
        if i%50==0:print(i,len(checked),round(time.monotonic()-t,2),flush=True)
    out=dict(solids={k:len(o.Solids) for k,o in a.items()},intersect_tests=checked,clashes=collisions,args=sys.argv[2:])
    (p/("clash_subset.json" if len(sys.argv)>2 else "clash.json")).write_text(json.dumps(out,indent=2),"utf8")
    print("Exact",len(checked),len(collisions),round(time.monotonic()-t,2))
    if collisions:sys.exit(1)


if __name__=="__main__":run()
