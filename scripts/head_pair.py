from candidate_mesh import WORK,read_module,App,Part,V
from frame_bolts import void
from collections import defaultdict
import sys,json,hashlib,itertools

def audit(target):
    path=WORK/target
    report=json.loads((path/"fit.json").read_text("utf8"))
    tags=list(report["digests"])
    required={k for a,b,*_ in report["hits"]+report["unknown"] for k in [a,b]}
    if target.startswith("visor"):
        required.update(["Head_MicroSD_Fingers","Head_MicroSD_Card","PCB_ISP_JS_Contacts","Head_MicroSD_Liner","PCB_ISP_JS_Cover","PCB_ISP_JS_Case","Head_MicroSD_Cover"])
    shapes={}
    for t,digest in report["digests"].items():
        if hashlib.sha256((WORK/t/"assembly.FCStd").read_bytes()).hexdigest()!=digest:raise ValueError(("hash",t))
        info=json.loads((WORK/t/"assembly.json").read_text("utf8"))
        todo=required.intersection(q["id"] for q in info["parts"])
        if not todo:continue
        d,m=read_module(t)
        for k in todo:
            ob=d.getObject(k)
            if not ob or not hasattr(ob,"Shape"):continue
            shapes[k]=ob.Shape.copy()
        App.closeDocument(d.Name)
    checks=[]
    omitted=[]
    for a,b,*rest in report["hits"]+report["unknown"]:
        if not (a in shapes and b in shapes):
            omitted.append([a,b])
            continue
        size=void(shapes[a],shapes[b])
        print(a,b,round(size,8),flush=True)
        checks.append(dict(a=a,b=b,native_mm3=size,mesh_mm3=rest[0] if rest else None))
    result=dict(digests=report["digests"],checks=checks,untested=omitted)
    if target.startswith("visor"):
        gold=sorted(shapes["Head_MicroSD_Fingers"].Solids,key=lambda p:-p.CenterOfMass.y)
        springs=sorted(shapes["PCB_ISP_JS_Contacts"].Solids,key=lambda p:-p.CenterOfMass.y)
        carrier=shapes["Head_MicroSD_Card"]
        card=Part.makeCompound(gold+[carrier])
        def distance(d):
            return [s.distToShape(g.translated(V(-d,0,0)))[0] for s,g in zip(springs,gold,strict=True)]
        rest=distance(0.)
        lost=distance(16.2)
        if not (len(rest)==8 and max(rest)<.001 and min(lost)>5.):raise ValueError((rest,lost))
        contacts=sorted([t.CenterOfMass.y for t in springs])
        if not all(abs(b-a-1.1)<.0001 for a,b in zip(contacts,contacts[1:])):raise ArithmeticError(contacts)
        positions={}
        obstacles=["Head_MicroSD_Liner","PCB_ISP_JS_Case","PCB_ISP_JS_Cover"]
        for i in range(19):
            sample=card.translated(V(-.9*i,0.,0.))
            positions[i]={k:void(shapes[k],sample) for k in obstacles}
        closed=void(shapes["Head_MicroSD_Cover"],card.translated(V(-.881,0,0)))
        if closed<.1:raise ValueError("missing cover collision")
        if max(max(row.values()) for row in positions.values())>.00001:raise AssertionError(positions)
        result["card"]=dict(contacts_mm=rest,withdrawn_gap=lost,withdrawal_0p9mm=positions,closed_lid_collision=closed)
        print("terminals",max(rest),min(lost),"closed",closed,flush=True)
    (path/"native_fit.json").write_text(json.dumps(result,indent=1),"utf8")
    if omitted or any(r["native_mm3"]>.000001 for r in checks):raise AssertionError((omitted,checks))
if __name__=="__main__":audit(sys.argv[1])
