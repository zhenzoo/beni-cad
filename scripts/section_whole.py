from pathlib import Path
from drive_fit import manifold,mf
from assembly_sources import AS_BUILT,get,sha,dump,ROOT
import time,sys,math,numpy as np
from collections import Counter,defaultdict
folder=AS_BUILT/"studio02"
dest=AS_BUILT/"cutaway"
table=ROOT/"web/assets/models/parts_manifest.json"
planes={"mid":(.237,),"stereo":(-29.733,),"thigh":(-63.413,),"drive":(-86.312,),"hub":(-75.773,),"joint":(-15.631,),"planet":(-51.017,),"solar":(-38.471,)}

def pair_cut(k,i,v,axis,d):
    body=manifold(v,i)
    if body.status()!=mf.Error.NoError:return str(body.status())
    a,b=body.split_by_plane(tuple(axis),float(d))
    if a.status()!=mf.Error.NoError or b.status()!=mf.Error.NoError:return str((a.status(),b.status()))
    vol=body.volume()
    residual=abs(a.volume()+b.volume()-vol)
    if residual>max(.00001,.00002*abs(vol)):return ("conservation",a.volume(),b.volume(),vol)
    if a.is_empty():return "hide"
    if b.is_empty():return "whole"
    mesh=a.to_mesh64()
    p=np.array(mesh.vert_properties[:,:3],np.float64)
    f=np.array(mesh.tri_verts,np.int32)
    caps=np.all(np.abs(p@axis-d)[f]<.000001,axis=1)
    if np.min(p@axis)<d-.00001:return "leak"
    cut=p[f[caps]]
    area=np.sum(np.linalg.norm(np.cross(cut[:,1]-cut[:,0],cut[:,2]-cut[:,0]),axis=1))*.5
    note=dict(volume=float(vol),removed=float(b.volume()),remaining=float(a.volume()),error=float(residual),
        triangles=len(f),seal=int(caps.sum()),section_mm2=float(area))
    return note,dict(v=p.astype("f4"),i=f,mask=caps)

def run(choices):
    start=time.perf_counter()
    doc=get(table)
    pose=get(folder/"catalog.json")["pose"]
    if sha(folder/"catalog.json")!=doc["sources"]["scene"]:raise ValueError("geometry")
    bb=get(AS_BUILT/"studio04/local_bounds.json")["bounds"]
    axis=np.array([0.,1.,0.])
    for tag in choices:
        path=dest/tag
        path.mkdir(parents=True,exist_ok=True)
        stats={}
        clips={}
        exceptions={}
        dist=planes[tag][0]
        for r in doc["parts"]:
            k=r["id"]
            if r["variant"]=="offroad":continue
            mat=np.array(pose["global_mm"][pose["pegs"][k]])
            n=axis@mat[:3,:3]
            d=dist-axis@mat[:3,3]
            limits=np.array(bb[k])
            dot=limits*n[None,:]
            if np.min(dot,axis=0).sum()>d+.008:stats[k]="whole";continue
            if np.max(dot,axis=0).sum()<d-.008:stats[k]="hide";continue
            data=r["drawing"]
            f=folder/data["file"]
            if sha(f)!=data["sha"]:raise ValueError(k)
            with np.load(f) as bank:v,i=bank["v"],bank["i"]
            proj=v@n
            if np.min(proj)>=d:stats[k]="whole";continue
            if np.max(proj)<=d:stats[k]="hide";continue
            result=pair_cut(k,i,v,n,d)
            if type(result)==str and result in ("hide","whole"):
                stats[k]=result
            elif isinstance(result,tuple) and isinstance(result[0],dict):
                rec,geo=result
                stats[k]="partial"
                out=path/(Path(data["file"]).stem+".npz")
                np.savez(out,**geo)
                clips[k]=dict(rec,file=out.name,sha=sha(out),source=data["sha"])
            else:
                exceptions[k]=result
                stats[k]="failed"
            if len(clips)%80==0:print(tag,k,len(clips),len(exceptions),flush=True)
        summary=dict(plane=dist,normal=axis.tolist(),manifest=sha(table),scene=sha(folder/"catalog.json"),sets=stats,
            layers=clips,failed=exceptions,counts=dict(Counter(stats.values())),missing_caps=[k for k,d in clips.items() if not d["seal"]],
            max_error=max(d["error"] for d in clips.values()),seconds=time.perf_counter()-start)
        dump(path/"section.json",summary)
        print(tag,summary["counts"],len(summary["missing_caps"]),summary["max_error"],summary["seconds"],list(exceptions.items())[:3],flush=True)
if __name__=="__main__":run(sys.argv[1:] or list(planes))
