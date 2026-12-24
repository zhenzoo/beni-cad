from build_module import Part,App,WORK
from shop import X,Y,Z,V
import json,numpy as np
D=WORK/"running01"/"bearing"
def load(key):
    p=Part.Shape()
    p.read(str(D/(key+".brep")))
    if not p.isValid() or len(p.Solids)!=1:raise ValueError(key)
    return p
def sample(p,axis,h):
    loops=p.slice(axis,h)
    if not loops or any(not w.isClosed() for w in loops):raise ArithmeticError(("cut",h,len(loops)))
    face=Part.makeFace(loops,"Part::FaceMakerBullseye")
    c=sum((f.CenterOfMass*f.Area for f in face.Faces),V(0.,0.,0.))*(1./face.Area)
    m=np.zeros((3,3))
    for f in face.Faces:
        u=np.array(f.CenterOfMass-c)
        m+=np.array(f.MatrixOfInertia.A).reshape(4,4)[:3,:3]+f.Area*(np.dot(u,u)*np.eye(3)-np.outer(u,u))
    b=face.BoundBox
    if abs(axis.dot(c)-h)>1.e-6 or face.Area<.2 or not face.isValid():raise ValueError(("face",h,c))
    coords=[(b.XMin,b.XMax),(b.YMin,b.YMax),(b.ZMin,b.ZMax)]
    return dict(plane=h,area=face.Area,centroid=list(c),bounds=coords,moment=m.tolist(),loops=len(loops),islands=len(face.Faces))
def survey():
    parts={"Shin_Metal_Link_Left":(Z,[-15.2,-18.7,-21.9,-22.2,-23.8,-25.6,-26.2,-28.5,-29.9,-32.3,-36.1,-40.3,-43.7,-46.5,-49.3,-51.2,-53.9,-56.1]),
           "Battery_QuickRelease_Latch":(X,[-93.35+z for z in (22.85,23.73,24.89,25.95,26.52,27.6,28.26,28.8,29.21,30.3)]),
           "Wheel_Hub_Shaft_Left":(Y,[-5.8,-3.5,2.0,10.56]),
           "Knee_Drive_Link_Left":(X,[-13.1,-19.7,-38.3,-67.6])}
    out={}
    for key,(ax,nums) in parts.items():
        p=load(key)
        samples=[sample(p,ax,n) for n in nums]
        print(key,[(q["plane"],round(q["area"],3),q["islands"]) for q in samples],flush=True)
        out[key]=samples
    ref=out["Wheel_Hub_Shaft_Left"][1]
    if abs(ref["area"]-3.141592653589793*(4**2-1.91**2))>.001 or abs(ref["moment"][0][0]-3.141592653589793*(4**4-1.91**4)/4)>.001:raise ArithmeticError(ref)
    (D/"slices.json").write_text(json.dumps(out,indent=1),"utf8")
if __name__=="__main__":survey()
