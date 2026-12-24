from solid_contact import *
from collections import defaultdict
import math
def casing(f):
    q=f.Surface
    if type(q).__name__!="Cylinder":return
    r=q.Radius
    a,b,c,d=f.ParameterRange
    axis=np.array(tuple(q.Axis))
    height=d-c
    if abs((b-a)-2.*math.pi)>.0000001 or height<.0001 or abs(f.Area-2.*math.pi*r*height)>1.e-6:return
    center=np.array(tuple(q.Center))+(c+d)*.5*axis
    pt=f.valueAt(.5*(a+b),.5*(c+d))
    vec=np.array(tuple(pt))-center
    side=np.dot(vec,tuple(f.normalAt((a+b)*.5,(c+d)*.5)))/r
    if abs(abs(side)-1.)>1.e-6:raise ValueError("radial normal")
    if axis[np.argmax(np.abs(axis))]<0.:axis=-axis
    return np.r_[center,axis,r,height],int(round(side))
def annulus(s,anchor=False):
    q=s.Faces
    if not anchor and len(q)!=3:raise ValueError("post profile "+str(len(q)))
    planes=[a for a in q if type(a.Surface).__name__=="Plane"]
    out=[]
    for f in q:
        v=casing(f)
        if v is None:continue
        data,side=v
        c,z,r,h=data[:3],data[3:6],data[-2],data[-1]
        if anchor and r>2.:continue
        if not anchor and abs(math.pi*r*r*h-s.Volume)>1.e-7:raise ValueError("post envelope")
        endpoints=[]
        for p in planes:
            m=p.Surface
            normal=np.asarray(tuple(m.Axis))
            if abs(abs(normal@z)-1.)>1.e-7:continue
            distance=(np.array(tuple(m.Position))-c)@z
            if abs(abs(distance)-.5*h)>1.e-6:continue
            if not anchor and abs(p.Area-math.pi*r**2)>1.e-6:raise ValueError("post cap")
            endpoints.append(round(distance*2/h))
        if sorted(endpoints)!=[-1,1]:raise ValueError("caps")
        out.append((data,side))
    return out
def check(lib,a,b):
    state=lib.rows[a][1]["motion"]
    if state!=lib.rows[b][1]["motion"]:raise ValueError("body motion mismatch")
    body=lib.extract(a,False)
    inserts=lib.extract(b,False)
    layers=body.Solids
    sleeves=inserts.Solids
    holes=defaultdict(list)
    for j,layer in enumerate(layers):
        for v,sign in annulus(layer,True):
            if sign<0:holes[tuple(np.round(v,6))].append((j,v))
    if not holes:raise ValueError("no bores")
    used=set()
    distances=[]
    conflicts=[]
    for j,item in enumerate(sleeves):
        entries=annulus(item)
        if len(entries)!=1 or entries[0][1]!=1:raise ValueError("pin shape")
        v=entries[0][0]
        key=tuple(np.round(v,6))
        if len(holes.get(key,[]))!=1 or key in used:raise ValueError((j,"negative profile",v))
        n,baseline=holes[key][0]
        distances.append(float(abs(baseline-v).max()))
        bad=v.copy()
        bad[-2]+=.015
        if tuple(np.round(bad,6)) in holes:raise AssertionError("radius negative")
        used.add(key)
    if max(distances)>1.e-7 or len(used)!=len(sleeves):raise AssertionError("incomplete")
    depths={}
    for key in used:
        j=holes[key][0][0]
        c=np.asarray(key)
        axis=c[3:6]
        offset=axis@c[:3]
        interval=(round(offset-c[-1]*.5,6),round(offset+c[-1]*.5,6))
        if interval!=depths.setdefault(j,interval):raise ValueError("warped stack")
    spans=sorted(depths.values())
    if len(spans)!=len(layers) or any(u[1]>v[0] for u,v in zip(spans,spans[1:])):raise ValueError("slabs")
    return dict(nodes=[a,b],ids=[lib.docs[lib.rows[k][0]]["sha256"] for k in (a,b)],method="BRep paired full cylinders, cap planes and opposite material normals",cylinders=len(used),max_abs_mm=max(distances),slabs=spans,radius_mutations=len(used),mm3=0.0)
def run():
    rows,docs,_=installed()
    lib=Library(rows,docs)
    pairs=get(AS_BUILT/"fit01"/"summary.json")["contacts"]
    tests=[]
    file=AS_BUILT/"barrels.json"
    for a,b,v,p in pairs:
        if "Substrate" not in a and "Wheel_Star_Laminate" not in a:continue
        try:
            test=check(lib,a,b)
            tests.append(test)
            print(a,test["cylinders"],test["max_abs_mm"],flush=True)
            dump(file,tests)
        except Exception as e:print(a,str(e)[:200],flush=True)
if __name__=="__main__":run()
