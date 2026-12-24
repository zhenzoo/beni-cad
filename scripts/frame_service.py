from candidate_mesh import WORK,read_module
from bay_pose import closer
from torso_barrier import *
from frame_bolts import query,void
from dataclasses import replace
import hashlib
import json
import sys


def inspect(name):
    path=WORK/name
    info=json.loads((path/"assembly.json").read_text("utf8"))
    if hashlib.sha256((path/"assembly.FCStd").read_bytes()).hexdigest()!=info["sha256"]:raise ValueError("revision")
    def read(n):return Part.read(str(path/(n+".brep")))
    def test(s,items):
        return {n:round(void(s,q),7) for n,q in items.items() if s.BoundBox.intersect(q.BoundBox)}
    def check(key,d):
        print(key,d,flush=True)
        if max(d.values(),default=0.)>1.e-5:raise ArithmeticError((key,d))
    def group(names):return {n:read(n) for n in names}
    cap=compound(list(group(["flap","puck","USB_Rim"]).values()))
    structures=group(["bridge","optics","tray","RibBlock","inner","guide"])
    doc,data=read_module("pack09")
    cell=compound([closer(doc,n) for n in ["Battery_Pack_Housing","Battery_Pack_Nose","Battery_QuickRelease_Latch","Battery_QuickRelease_Latch_Right"]])
    cell.translate(V(*shift()))
    App.closeDocument(doc.Name)
    structures["battery"]=cell
    gauge={YAW:read("shoulder_seat"),PIVOT:read("neck")}
    holes={b.label:query(b,gauge,b.label) for b in neck_screws()}
    if any(r["issues"] for r in holes.values()):raise AssertionError(holes)
    wrong=replace(neck_screws()[0],length=6.)
    rejected=query(wrong,gauge,"undersize")
    if "short_thread" not in rejected["issues"]:raise AssertionError(rejected)
    print("seats",[s["seat_fraction"] for s in holes.values()],rejected["issues"],flush=True)
    source=WORK/"body06"
    plug=plugged()
    negative=void(Part.read(str(source/"optics.brep")),plug)
    if negative<.01:raise AssertionError(negative)
    checks=test(plug,structures)
    check("insert",checks)
    push=cap.copy()
    push.translate(V(-1.,0.,13.))
    static=test(push,dict(plug=plug,**structures))
    check("open",static)
    tests=[]
    for dz in (0.,.22,.72,1.5,2.66,4.35,5.81,7.31,8.92,10.26,13.):
        s=cap.copy()
        x=-min(1.,.06*dz)
        s.translate(V(x,0.,dz))
        clear=test(s,structures)
        check((round(x,3),dz),clear)
        tests.append(dict(x=x,z=dz,overlap_mm3=clear))
    travel={}
    for step in (0.,3.,8.,22.,40.,57.):
        u=cell.copy()
        u.translate(-X*step)
        result=test(u,{"probe":plug,"cap":cap,**{k:structures[k] for k in ("bridge","optics","RibBlock")}})
        check("pack "+str(step),result)
        travel[step]=result
    drain=[]
    wipers=read("wiper")
    for side in (-1.,1.):
        needle=axial(.231,V(0.,40.9*side,0.),Z,-41.4,-(COLLAR_RADIUS-.135))
        miss=needle.copy()
        miss.translate(V(1.14,0.,0.))
        open_lip=void(wipers,needle)
        stopped=void(wipers,miss)
        if open_lip>1.e-5 or stopped<.001:raise AssertionError((open_lip,stopped))
        alley=test(needle,{"wiper":wipers,**group(["optics","tray","Petal","Sleeve","Plate_Profile","damp"])})
        check("lip outlet",alley)
        drain.append(dict(y=side*40.9,outlet_mm3=alley,occluded_probe_mm3=stopped))
        print("lip",drain[-1],flush=True)
    guard=test(read("guard"),group(["optics","tray","toe","screw","BodyBadge","Letter"]))
    check("chest cover",guard)
    receipt=dict(model=info["sha256"],neck=holes,thread_countercase=rejected,cover=tests,withdrawal=travel,
        usb_handle={"size":[15.5,6.4],"face_x":USB_FACE,"center_z":USB_AXIS_Z,"union_to_tail":checks,
            "with_cap":static,"before_mm3":negative,"scope":"outer insertion envelope, electrically disconnected"},
        hip_drain=drain,optional_shell=guard,limits="sampled lifting path, direct line of sight in lip only, no ingress rating")
    (path/"protection.json").write_text(json.dumps(receipt,indent=1),"utf8")
    print("before",negative)


if __name__=="__main__":inspect(sys.argv[1])
