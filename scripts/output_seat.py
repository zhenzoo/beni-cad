from rig_pair import *
from build_module import group,Assembly
from suspension import output_support,REST,rocker,lever
from kinematics import STAND_KNEE,L1
from rig_motion import motion_frames
from shop import X,Z
def form(job):
    start=time.monotonic()
    d=App.newDocument("Beni_Shoulder_Seat")
    root=group(d,"Beni_Assembly")
    reg=PartRegistry(d)
    info=json.loads((WORK/"trunk02"/"assembly.json").read_text("utf8"))
    frames={k["id"]:k["parent_group"] for k in info["parts"]}
    for name,sign in (("Left",1),("Right",-1)):
        parent=frames["Knee_Control_Pin_"+name]
        assert frames["Knee_Link_Output_Spacer_"+name]==parent
        crew=Assembly(reg,group(d,parent,root),name,sign)
        output_support(crew)
    finish(d,reg.items,dict(board_count=0,boards={}),job,{},set(),start)
    reg2,meta=read_module(job)
    dest=WORK/"running01"/"bearing"
    data={}
    original,m=read_module("trunk02")
    for name in ("Left","Right"):
        for label,stud,insert,offset in [("Input","Knee_Crank_Pin","Knee_Link_Input_Spacer",14.819),("Output","Knee_Control_Pin","Knee_Link_Output_Spacer",19.98)]:
            a,b=[reg2.getObject(k+"_"+name).Shape for k in (stud,insert)]
            first=label=="Input"
            mate="Knee_Drive_Crank_" if first else "Knee_Rocker_"
            seat=original.getObject(mate+name).Shape.copy()
            if not seat.isValid():raise ValueError(mate+name)
            if not first:
                seat.rotate(O,-Y,STAND_KNEE*180./np.pi)
                seat.translate(V(-L1,24. if name=="Left" else -24.,0.))
            merged=seat.fuse(b).removeSplitter()
            if not merged.isValid() or len(merged.Solids)!=1:raise ValueError((name,"seat",len(merged.Solids),b.distToShape(seat)[0]))
            if name=="Left":
                for key,obj in (("Stud",a),("Boss",b),("Arm",merged)):
                    obj.exportBrep(str(dest/(label+"_"+key+"_"+job+".brep")))
            gap=offset-max(abs(b.BoundBox.YMin),abs(b.BoundBox.YMax)) if first else min(abs(b.BoundBox.YMin),abs(b.BoundBox.YMax))-offset
            r=dict(union_solids=len(merged.Solids),union_lost_mm3=b.Volume+seat.Volume-merged.Volume,contact_mm=a.distToShape(b)[0],pin_clash_mm3=a.common(merged).Volume,bush_end_gap_mm=gap)
            print(label,name,r,flush=True)
            if r["pin_clash_mm3"]>1.e-6 or abs(r["union_lost_mm3"])>.0001 or r["contact_mm"]>1.e-5 or gap<0:raise ArithmeticError(name)
            data[label+"_"+name]=r
    App.closeDocument(original.Name)
    App.closeDocument(reg2.Name)
    (WORK/job/"fit.json").write_text(json.dumps(data,indent=2),"utf8")
if __name__=="__main__":form(sys.argv[1])
