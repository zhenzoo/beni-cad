from drive_fit import WORK
from assembly_sources import *
import manifold3d as md
import math
def studio_geometry():
    names=("Wheel_Standard_Tread_","Wheel_OffRoad_Tread_","Wheel_OffRoad_Sidewall_")
    buffers={}
    stats={}
    for j,row,v,i,b in meshes(catalog()[0],"both",keep=lambda k,j,r:k.startswith(names)):
        k=row["id"]
        print("part",k,len(i),flush=True)
        shape=md.Manifold(md.Mesh(v.astype("f4"),i.astype("u4")))
        if shape.num_tri()<1:raise ValueError(k)
        theta=np.linspace(0.,math.tau,721)
        def depths(x):
            from scipy.spatial import ConvexHull
            pts=x[:,[0,2]]
            p=pts[ConvexHull(pts).vertices]
            return np.max(np.stack([np.cos(theta),np.sin(theta)],1)@p.T,axis=1)
        original=depths(v)
        for tol in [.012,.006,.0025]:
            simple=shape.simplify(tol)
            mesh=simple.to_mesh()
            v1=np.asarray(mesh.vert_properties[:,:3])
            i1=np.asarray(mesh.tri_verts,dtype="i4")
            change=np.abs(depths(v1)-original)
            dv=abs(simple.volume()/shape.volume()-1.)
            if change.max()<.015 and dv<.003:break
        if change.max()>=.015 or dv>=.003:
            print("retain",k,change.max(),dv)
            continue
        stats[k]=dict(original_triangles=len(i),render_triangles=len(i1),world_height_error_mm=float(change.max()),volume_rel=dv,tol_mm=tol)
        print("result",k,stats[k],flush=True)
        buffers[k+"v"]=v1
        buffers[k+"i"]=i1
    np.savez_compressed(TAPE/"studio.npz",**buffers)
    dump(TAPE/"studio.json",dict(source=sha(TAPE/"pieces.json"),digest=sha(TAPE/"studio.npz"),angle_samples=len(theta),data=stats))
if __name__=="__main__":
    studio_geometry()
