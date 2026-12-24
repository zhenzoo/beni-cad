from pathlib import Path
import sys,time,json,math
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
from assembly_studio import *
from product_studio import head_yaw

def bitmap(m):
    nodes=m.node_tree.nodes
    pin=nodes["Principled BSDF"].inputs["Base Color"]
    for n in ancestors(pin):
        if n.type=="TEX_IMAGE":return Path(bpy.path.abspath(n.image.filepath)).resolve().relative_to(ROOT).as_posix()
    return None

def fabric(o,r,tape):
    mesh=o.data
    faces=len(mesh.polygons)
    count=faces*3
    if count!=len(mesh.loops):raise ValueError(o.name)
    ids=np.empty(count,"i4")
    mesh.loops.foreach_get("vertex_index",ids)
    xyz=np.empty((len(mesh.vertices),3),"f4")
    mesh.vertices.foreach_get("co",xyz.ravel())
    xyz/=U
    xyz=xyz[:,[0,2,1]]
    xyz[:,2]*=-1.
    normals=np.empty((count,3),"f4")
    mesh.corner_normals.foreach_get("vector",normals.ravel())
    normals=normals[:,[0,2,1]]
    normals[:,2]*=-1.
    maps=[bitmap(m) for m in o.data.materials]
    has_uv=any(maps)
    if has_uv and (not all(maps) or not mesh.uv_layers.active):raise ValueError((o.name,maps))
    tc=None
    if has_uv:
        tc=np.empty((count,2),"f4")
        mesh.uv_layers.active.data.foreach_get("uv",tc.ravel())
        if not np.isfinite(tc).all():raise ValueError((o.name,"uv"))
        tc[:,1]=1.-tc[:,1]
        if len(maps)>1:
            face=np.empty(faces,"i4")
            mesh.polygons.foreach_get("material_index",face)
            tc[:,1]=(np.clip(tc[:,1],0.,1.)+np.repeat(face,3))/len(maps)
        tc=np.rint(tc*32767).astype("i4")
    n=np.rint(normals*127.).astype("i1")
    key=np.zeros((count,4 if has_uv else 2),"i4")
    key[:,0]=ids
    key[:,1:2].view("i1")[:,:3]=n
    if has_uv:key[:,2:]=tc
    raw=np.ascontiguousarray(key).view("V"+str(key.shape[1]*4)).ravel()
    _,unique,rev=np.unique(raw,return_index=True,return_inverse=True)
    pts=xyz[ids[unique]]
    if not np.isfinite(pts).all():raise ValueError((o.name,"points"))
    start=tape.tell()
    tape.write(np.ascontiguousarray(pts,dtype="<f4").tobytes())
    tape.write(np.ascontiguousarray(key[unique,1:],dtype="<i4").tobytes())
    tape.write(rev.astype("<u4").tobytes())
    return dict(offset=start,size=tape.tell()-start,vertices=len(unique),triangles=faces,images=maps if has_uv else [],outside=composed(o.name,r),
          display=exterior(o.name,r["document"],r),yaw=float(head_yaw(r["document"],r)),materials=[m.name for m in mesh.materials])

def export(assets,parts,folder):
    folder.mkdir(parents=True,exist_ok=True)
    index={}
    stamp=sha(DOC)
    start=time.monotonic()
    with (folder/"corners.bin").open("wb") as f:
        for i,(k,o) in enumerate(assets.items()):
            row=parts[k]
            record=fabric(o,row,f)
            index[k]=record
            if i%250==0:print("Mapping",i,f.tell()//1048576,round(time.monotonic()-start,1),flush=True)
    if index.keys()!=parts.keys():raise ValueError("incomplete")
    dump(folder/"corners.json",dict(manifest=stamp,geometry=sha(SCENE/"catalog.json"),buffer=sha(folder/"corners.bin"),items=index))
    print("Corners",len(index),sum(p["triangles"] for p in index.values()),sum(p["vertices"] for p in index.values()),flush=True)
if __name__=="__main__":
    sc,floor=setup(1600,24,"screen")
    assets,parts,rig=populate(sc,"standard",True)
    poseview(sc,CAMERAS["key"])
    folder=AS_BUILT/"studio04"
    folder.mkdir(parents=True,exist_ok=True)
    sc.render.filepath="//Beni_58mm.png"
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"assembly.blend"),compress=True)
    export(assets,parts,folder)
