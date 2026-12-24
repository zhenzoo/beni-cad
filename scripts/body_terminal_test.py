from join_body import *
from body_feed import harness,wire_exit,V,ORDER,CORE
import math


def distance(a,b):
    return a.distToShape(b)[0]


def validate(job):
    d,j=read_module(job)
    gaps=[]
    for (name,role),points in harness().items():
        station="Right" if name[0]=="R" else "Left"
        joint="Knee" if "KNEE" in name else "Hip"
        end=d.getObject(joint+"_Drop_Solder_"+station).Shape
        candidate=d.getObject(joint+"_Drop_"+role+"_"+station).Shape
        terminal="PDB_Port_"+name.replace("-","_")
        crimp=d.getObject(terminal+"_Crimp").Shape
        leads=d.getObject(terminal+"_Leads").Shape
        index=ORDER.index(role)
        target=V(*points[-1])
        n=V(*points[0])
        expected=min(crimp.Solids,key=lambda s:abs(s.CenterOfMass.z-n.z))
        dest=min(end.Solids,key=lambda s:(s.CenterOfMass-target).Length)
        blade=min(leads.Solids,key=lambda s:abs(s.CenterOfMass.z-n.z))
        print(name,role,flush=True)
        record=dict(name=name,net=role,blade_to_jaw_mm=distance(blade,expected),
            jaw_to_wire_mm=distance(expected,candidate),wire_to_joint_mm=distance(dest,candidate),
            alternate_mm=min(distance(s,Part.Vertex(n)) for s in crimp.Solids if abs(s.CenterOfMass.z-n.z)>.8))
        gaps.append(record)
    (WORK/job/"joint_fit.json").write_text(json.dumps(gaps,indent=1),"utf8")
    for q in gaps:
        if max(q["blade_to_jaw_mm"],q["jaw_to_wire_mm"],q["wire_to_joint_mm"])>.003 or q["alternate_mm"]<.5:print(q)
    print("max gaps",{k:max(q[k] for q in gaps) for k in gaps[0] if k.endswith("mm")})
    App.closeDocument(d.Name)


if __name__=="__main__":validate(sys.argv[1])
