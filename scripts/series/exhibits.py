from __future__ import annotations
from pathlib import Path
import os
from functools import lru_cache
import skia as sk
import numpy as np
from stage_mesh import WORK, ROOT, map_points, ensure, read, digest

HERE=Path(__file__).resolve().parent
DATA=ROOT/"reference/engineering"
RUN=Path(os.environ.get("BENI_REPLAY",WORK/"loop01"))


def payload(case,name):
    info=read(RUN/"status.json")["cases"][case]
    ensure(info["state"]=="verified",case)
    p=RUN/info["folder"]/"payload"/name
    ensure(p.is_file(),p)
    return p


@lru_cache(16)
def source_image(path):
    data=sk.Data.MakeWithCopy(path.read_bytes())
    img=sk.Image.MakeFromEncoded(data)
    ensure(img is not None,path)
    return img


def crop(p,pic,roi,box):
    u,v,w,h=roi[:4]
    x,y,sw,sh=box
    scale=min(sw/w,sh/h)
    dx=x+.5*(sw-scale*w)
    dy=y+.5*(sh-scale*h)
    p.save()
    p.canvas.clipRect(sk.Rect.MakeXYWH(dx,dy,w*scale,h*scale))
    p.stamp(pic,dx-u*scale,dy-v*scale,pic.width()*scale,pic.height()*scale)
    p.restore()
    return np.array([scale,scale]),np.array([dx,dy])


def unit(rows):
    size=np.linalg.norm(rows,axis=-1,keepdims=True)
    return rows/np.maximum(size,1e-15)


def shaded(x,f):
    px=x[f]
    fn=unit(np.cross(px[:,1]-px[:,0],px[:,2]-px[:,0]))
    n=np.zeros_like(x,dtype=float)
    for i in range(3):
        a=unit(px[:,(i+1)%3]-px[:,i])
        b=unit(px[:,(i+2)%3]-px[:,i])
        angle=np.arccos(np.clip(np.sum(a*b,1),-1.,1.))
        np.add.at(n,f[:,i],fn*angle[:,None])
    n=unit(n)
    out=n[f]
    crease=(np.sum(out*fn[:,None,:],axis=2)<.855)
    out[crease]=np.broadcast_to(fn[:,None,:],out.shape)[crease]
    return px.reshape(-1,3),out.reshape(-1,3)


class Inserts:
    def __init__(self,g):
        self.g=g
        self.extra=[]
        self.used=set(g.names)

    def add(self,key,source,xyz,faces,pose=None,color=None,normals=None):
        g=self.g
        ensure(key not in self.used,key)
        self.used.add(key)
        parent=g.lookup[source]
        if pose is None:
            pose=g.origins[parent]
        v=np.asarray(xyz,float)
        f=np.asarray(faces,np.int32).reshape(-1,3)
        ensure(np.isfinite(v).all() and len(f) and f.min()>=0 and f.max()<len(v),key)
        if normals is None:
            v,n=shaded(v,f)
            idx=np.arange(len(v),dtype=np.uint32)
        else:
            n=np.asarray(normals,float)
            ensure(n.shape==v.shape and np.isfinite(n).all(),key)
            idx=f.ravel().astype(np.uint32)
        world=map_points(pose,v)
        new=np.empty((len(world),9),np.float32)
        new[:,:3]=world
        new[:,3:6]=n@pose[:3,:3].T
        new[:,6:8]=-1.
        new[:,8]=g.n+len(self.extra)
        self.extra.append((key,parent,pose,color,new,idx,(v.min(0),v.max(0)),(world.min(0),world.max(0))))

    def apply(self):
        g=self.g
        start=g.n
        g.rows=list(g.rows)
        g.n+=len(self.extra)
        insert={key:[] for key in ("base","coats","bounds","local","origins","commands")}
        vstream=[g.v]
        istream=[g.index]
        vpos=len(g.v)
        ipos=len(g.index)
        for k,parent,pose,base,new,idx,local,world in self.extra:
            g.lookup[k]=len(g.names)
            g.names.append(k)
            g.rows.append(dict(g.rows[parent],id=k,motion="insert"))
            insert["base"].append(g.base[parent] if base is None else base)
            insert["coats"].append(g.coats[parent])
            insert["bounds"].append(world)
            insert["local"].append(local)
            insert["origins"].append(pose)
            insert["commands"].append((len(idx),1,ipos,0,0))
            vstream.append(new)
            istream.append(idx+vpos)
            g.vertex_span.append((vpos,vpos+len(new)))
            vpos+=len(new)
            ipos+=len(idx)
        for field,ext in insert.items():
            old=getattr(g,field)
            setattr(g,field,np.concatenate((old,np.array(ext,dtype=old.dtype))))
        for field in ("modules","std","off","covers","body","shell"):
            setattr(g,field,np.pad(getattr(g,field),(0,g.n-start)))
        g.v=np.concatenate(vstream)
        g.index=np.concatenate(istream)
        g.centers=g.bounds.mean(axis=1)
        g.diag=np.linalg.norm(g.bounds[:,1]-g.bounds[:,0],axis=1)
        g.triangles=len(g.index)//3
        ensure(len(g.rows)==g.n==len(g.names)==len(g.commands),"render overlays")
        ensure(not g.std[start:].any() and g.index.max()<len(g.v),"insert visibility")
        self.extra.clear()
