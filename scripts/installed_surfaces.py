from drive_fit import WORK
from pose_catalog import *
import time,sys
from collections import Counter
import manifold3d as md

def preview_mesh(k,r,v,i):
    tag=r["material_key"]
    if len(i)<1500:return v,i,{}
    if tag in ("WINDING","COPPER_COIL"):tol=.018
    elif tag in ("SAC305","TIN_PLATE","FPC_POLYIMIDE","PI_ROLL_FILM","SOLDER_BLACK","SOLDER_GREEN","ENIG","CU_ED","PCB_GLASS"):tol=.003
    elif tag.startswith("JACKET"):tol=.012
    elif tag=="OPTICAL_GLASS":return v,i,{}
    elif r["is_outer_shell"]:tol=.005
    else:tol=.009
    shape=md.Manifold(md.Mesh(v.astype("f4"),i.astype("u4")))
    if shape.status()!=md.Error.NoError or shape.volume()<1.e-9:
        return v,i,dict(raw=str(shape.status()))
    lo=v.min(axis=0)
    hi=v.max(axis=0)
    for step in [tol,tol*.33,tol*.1]:
        quick=shape.simplify(step)
        if quick.num_tri()>=len(i)*.94:break
        if quick.status()!=md.Error.NoError:continue
        mesh=quick.to_mesh()
        p=np.asarray(mesh.vert_properties[:,:3])
        t=np.asarray(mesh.tri_verts,dtype="i4")
        dl=max(abs(p.min(axis=0)-lo).max(),abs(p.max(axis=0)-hi).max())
        dv=abs(quick.volume()/shape.volume()-1.)
        if dl<=tol*1.1 and dv<.009 and quick.genus()==shape.genus():
            return p,t,dict(simplify_mm=step,volume_error=dv,extremes_mm=float(dl))
    return v,i,{}

def package(path):
    start=time.monotonic()
    path.mkdir(parents=True,exist_ok=True)
    rows,docs,hist,rec=model()
    design={k:r["sha256"] for k,r in docs.items()}
    display=layout(rows,rec)
    surfaces=get(AS_BUILT/"potting01/display.json")
    tread=get(TAPE/"studio.json")
    if tread["digest"]!=sha(TAPE/"studio.npz") or tread["source"]!=sha(TAPE/"pieces.json") or get(TAPE/"pieces.json")["inputs"]["trunk02"]!=design["trunk02"]:raise ValueError("tire")
    if surfaces["file"]!=sha(AS_BUILT/"potting01/bead.npz") or surfaces["assembly"]!=get(AS_BUILT/"physical.json")["sources"]:raise ValueError("potting")
    ordered=list(rows)
    tracks={}
    norms={}
    hist=Counter()
    floors={}
    with np.load(TAPE/"studio.npz") as wheels,np.load(AS_BUILT/"potting01/bead.npz") as blobs:
        for j,r,v,i,b in meshes(rows,"both",low=True):
            k=r["id"]
            method={}
            if k.startswith(("Wheel_Standard_Tread_","Wheel_OffRoad_Tread_")):
                method=dict(retain_contact=True)
            elif k in tread["data"]:
                method=tread["data"][k]
                if len(i)!=method["original_triangles"]:raise ValueError(k)
                v,i=wheels[k+"v"],wheels[k+"i"]
            elif k=="PDB_HV_Bond":
                v,i=blobs["v"],blobs["i"]
                method=dict(retessellated=surfaces["file"])
            else:
                if j=="swind01" and len(i)!=r["polygons"]:method["coil_polygons"]=len(i)
                v,i,adj=preview_mesh(k,r,v,i)
                method.update(adj)
            if i.min()!=0 or i.max()+1!=len(v) or not np.isfinite(v).all():raise ValueError((k,len(v),i.min(),i.max()))
            file=path/("%04d.npz"%ordered.index(k))
            np.savez(file,v=np.asarray(v,dtype="f4"),i=np.asarray(i,dtype="i4"))
            hist[r["material_key"]]+=len(i)
            x=(display["global_mm"][display["pegs"][k]])
            lo=cast(x,v).min(axis=0)
            if active(k,"standard") and lo[2]<.5:floors[k]=lo[2]
            if k.startswith("Wheel_") and "_Tread_" in k:print("extreme",k,lo[2],flush=True)
            tracks[k]=dict(file=file.name,source=j,geometry=sha(file),triangles=len(i),native_facets=r["polygons"],details=method)
            if len(tracks)%100==0:dump(path/"surface_checkpoint.json",dict(sources=design,parts=tracks,floor=floors,faces=hist,total=hist.total()))
            if len(tracks)%100==1 or r["polygons"]>250000:print(k,len(tracks),r["polygons"],len(i),round(time.monotonic()-start,2),flush=True)
    if set(tracks)!=rows.keys() or len(floors)!=2:raise ValueError(floors)
    if max(abs(a) for a in floors.values())>1.e-6:raise ValueError(floors)
    dump(path/"catalog.json",dict(sources=design,pose=display,parts=tracks,floor=floors,faces=hist,total=hist.total()))
    print("complete",len(tracks),hist.total(),floors,round(time.monotonic()-start,2),flush=True)
if __name__=="__main__":package(AS_BUILT/sys.argv[1])
