from candidate_mesh import WORK,read_module,App,Part,V
import sys,json,hashlib,math
import numpy as np

def confirm(job):
    path=WORK/job
    j=json.loads((path/"assembly.json").read_text("utf8"))
    sha=hashlib.sha256((path/"assembly.FCStd").read_bytes()).hexdigest()
    if sha!=j["sha256"]:raise ValueError("native drift")
    d,raw=read_module(job)
    obj=[d.getObject("Head_Prime_Glass_"+str(i+1)) for i in range(7)]
    tape=json.loads((path/"details.json").read_text("utf8"))["optics"]["prescription"]
    q=np.load(path/"rays.npz")
    chief=q["path"][(q["p"]==0.)&(q["q"]==0.)]
    angles=q["t"][(q["p"]==0.)&(q["q"]==0.)]
    active=[]
    for j,row in enumerate(obj):
        solid=row.Shape
        if not solid.isValid() or len(solid.Solids)!=1:raise ArithmeticError(row.Name)
        if abs(row.IndexD-tape["refractive_index"][j])>1.e-9:raise ValueError(row.Name)
        ref=3+2*j+(1 if j>=5 else 0)
        distance=[]
        fault=[]
        faces=[p for p in solid.Faces if "SurfaceOfRevolution" in str(p.Surface)]
        if len(faces)!=2:raise ValueError(row.Name)
        faces.sort(key=lambda f:math.dist(tuple(f.valueAt(0.,0.))[1:],(0.,68.75)))
        nearest=[]
        points=q["path"][q["admit"]]
        for k,face in enumerate(faces):
            axis,rim=face.valueAt(0.,float(k)),face.valueAt(0.,1.-k)
            if math.hypot(axis.y,axis.z-68.75)>.0001:raise ValueError(row.Name)
            r=math.hypot(rim.y,rim.z-68.75)
            orient=math.atan2(rim.z-68.75,rim.y)
            for x,y,z in points[:,ref+k]:
                w=math.hypot(y,z)/r
                if w>1.:raise ValueError((row.Name,w))
                at=face.valueAt((math.atan2(z,y)-orient)%math.tau,1.-w if k else w)
                distance.append(math.dist(tuple(at),(x,y,z+68.75)))
            for i,t in enumerate(angles):
                x,y,z=chief[i,ref+k]
                p=V(float(x),float(y),68.75+float(z))
                if i%2: p=V(float(x),-float(z),68.75+float(y))
                nearest.append(solid.distToShape(Part.Vertex(p))[0])
                if i==0 and k==0:fault.append(solid.distToShape(Part.Vertex(p-V(.041,0.,0.)))[0])
        if max(distance)>.000015 or min(fault)<.035:raise ArithmeticError((row.Name,max(distance),fault))
        active.append(dict(plate=row.Name,hit_count=len(distance),max_mm=max(distance),occ_nearest_point_mm=max(nearest),displaced_mm=fault,ior=row.IndexD,volume=float(solid.Volume)))
        print(row.Name,len(distance),max(distance),fault,flush=True)
    bores=d.getObject("Head_Prime_Iris").Shape
    opening=min(math.hypot(k.Point.y,k.Point.z-68.75) for k in bores.Vertexes)
    if abs(opening-tape["aperture"])>1.e-6:raise ValueError(opening)
    load=[]
    for k in range(6):
        spacer=d.getObject("Head_Prime_Shim_"+str(k+1)).Shape
        gaps=[spacer.distToShape(t.Shape)[0] for t in obj[k:k+2]]
        both=obj[k].Shape.distToShape(obj[k+1].Shape)[0]
        if both<=.045 or max(gaps)>1.e-6:raise ValueError((k,both,gaps))
        load.append(dict(shim=k+1,seats_mm=gaps,glass_gap_mm=both))
    end=[]
    for i,n in [(0,"Shroud"),(-1,"Ferrule")]:
        j=d.getObject("Head_Prime_"+n).Shape.distToShape(obj[i].Shape)[0]
        if j>.00001:raise ValueError(n)
        end.append(j)
    App.closeDocument(d.Name)
    out=dict(sha=sha,geometry=active,retainers_mm=end,lands=load,bore_radius=opening,scope="Nominal solid surface location, seats and spacing. Air-gap measurement excludes coating and process errors.")
    (path/"native_optics.json").write_text(json.dumps(out,indent=1),"utf8")
    print(load)
if __name__=="__main__":confirm(sys.argv[1])
