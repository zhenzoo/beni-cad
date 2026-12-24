from solid_contact import *
import MeshPart
from pathlib import Path
def sample(k,folder):
    rows,d,_=installed()
    obj=Library(rows,d).extract(k,False)
    log={}
    folder.mkdir(exist_ok=True)
    for n,(tol,angle) in enumerate([(.01,.13),(.003,.08),(.0015,.064),(.0007,.047)]):
        pts=[]
        index=[]
        for j,solid in enumerate(obj.Solids):
            out=MeshPart.meshFromShape(Shape=solid.cleaned(),LinearDeflection=tol,AngularDeflection=angle,Relative=False)
            v,i=out.Topology
            index.append(np.array(i,dtype=np.int32)+sum(len(a) for a in pts))
            pts.append(np.array([tuple(p) for p in v],dtype=np.float64))
        t=folder/(str(n)+".npz")
        v=np.vstack(pts)
        i=np.vstack(index)
        np.savez(t,v=v,i=i)
        log[n]=dict(sha=sha(t),profile=[tol,angle],triangles=len(i))
        print(n,len(v),len(i),flush=True)
    dump(folder/"source.json",dict(key=k,source=d[rows[k][0]]["sha256"],samples=log,volume=obj.Volume))
if __name__=="__main__":sample("PDB_HV_Bond",AS_BUILT/"potting01")
