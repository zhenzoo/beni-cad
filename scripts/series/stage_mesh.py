from __future__ import annotations
from pathlib import Path
from collections import Counter
import hashlib
import json
import os
import struct
import subprocess
import sys
import uuid

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"scripts"),str(ROOT/"blender")]
WORK=Path(os.environ.get("BENI_SERIES",Path(os.environ.get("LOCALAPPDATA",Path.home()))/"Beni/assembly02/series"))
ASSETS=ROOT/"web/assets/models"
MANIFEST=ASSETS/"parts_manifest.json"
LOG=ROOT/"docs/assets/engineering/replay.json"
GLB=ASSETS/"beni_full.glb"
BASIS=np.array([[1.,0.,0.],[0.,0.,1.],[0.,-1.,0.]])
TRANSLATE=np.eye(4)
TRANSLATE[:3,:3]=BASIS
HEIGHT=1080
WIDTH=1920
FPS=24


def read(path):
    return json.loads(path.read_text("utf8"))


def dump(path,data):
    temp=path.with_suffix(".partial")
    temp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=1,default=lambda n:n.tolist()),"utf-8")
    os.replace(temp,path)


def digest(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()


def ensure(truth,why):
    if not truth:
        raise ValueError(why)


def frame(node):
    a=np.eye(4)
    a[:3,:3]=Rotation.from_quat(node.get("rotation",[0.,0.,0.,1.])).as_matrix()
    a[:3,3]=np.asarray(node.get("translation",[0.,0.,0.]))*1000.
    return TRANSLATE.T@a@TRANSLATE


def map_points(pose,v):
    return v@pose[:3,:3].T+pose[:3,3]


def keys(world):
    nodes=world["nodes"]
    seen,objects,pegs=set(),{},{}
    def visit(index,parent):
        ensure(index not in seen,"scene graph cycle")
        seen.add(index)
        node=nodes[index]
        if "mesh" in node:
            objects[node["name"]]=(parent,node)
        else:
            pose=parent@frame(node)
            pegs[node["name"]]=pose
            for child in node["children"]:
                visit(child,pose)
    for idx in world["scenes"][0]["nodes"]:
        visit(idx,np.eye(4))
    ensure(len(seen)==len(nodes),"unreachable GLB nodes")
    return objects,pegs


def texmap(gltf,binary):
    images={}
    for index,entry in enumerate(gltf["textures"]):
        ref=gltf["images"][entry["source"]]
        view=gltf["bufferViews"][ref["bufferView"]]
        rgb=cv2.imdecode(np.frombuffer(binary,np.uint8,view["byteLength"],view["byteOffset"]),cv2.IMREAD_COLOR)
        images[index]=np.ascontiguousarray(rgb[:,:,::-1])
    x=y=depth=0
    rects={}
    size=4096
    for idx in sorted(images,key=lambda i:-images[i].shape[0]):
        h,w=images[idx].shape[:2]
        ensure(w<=size-8,"atlas width")
        if x+w+8>size:
            y+=depth
            depth=x=0
        rects[idx]=(x+4,y+4,w,h)
        x+=w+8
        depth=max(depth,h+8)
    height=y+depth
    buf=np.zeros((height,size,3),np.uint8)
    for idx,(x,y,w,h) in rects.items():
        buf[y-4:y+h+4,x-4:x+w+4]=cv2.copyMakeBorder(images[idx],4,4,4,4,cv2.BORDER_REPLICATE)
        rects[idx]=(np.array([x+.5,y+.5]),np.array([w-1,h-1]),np.array([size,height]))
    return buf,rects


class Meshes:
    def __init__(self,expand=True):
        WORK.mkdir(exist_ok=True,parents=True)
        self.file_hash=digest(GLB)
        self.manifest=read(MANIFEST)
        self.rows=self.manifest["parts"]
        self.names=[r["id"] for r in self.rows]
        self.lookup={k:i for i,k in enumerate(self.names)}
        self.n=len(self.rows)
        self.modules=np.array([self.manifest["top_modules"].index(r["top_module"])+1 for r in self.rows],np.int16)
        self.shell=np.array([r["is_outer_shell"] for r in self.rows],bool)
        self.std=np.array([r["display_default"] for r in self.rows],bool)
        self.off=np.array([r["variant"]!="standard" for r in self.rows],bool)
        self.covers=np.zeros(self.n,bool)
        self.body=np.zeros(self.n,bool)
        self.coats=np.zeros((self.n,4),np.float32)
        self.base=np.zeros((self.n,3),np.float32)
        self.origins=np.zeros((self.n,4,4))
        self.bounds=np.zeros((self.n,2,3),np.float32)
        self.local=np.zeros_like(self.bounds)
        with GLB.open("rb") as fp:
            header=struct.unpack("<5I",fp.read(20))
            ensure(header[0]==0x46546c67 and header[1]==2 and header[2]==GLB.stat().st_size,"glTF")
            world=json.loads(fp.read(header[3]).decode())
            n,kind=struct.unpack("<II",fp.read(8))
            ensure(kind==0x004e4942,"no BIN chunk")
            binary=fp.read(n)
        self.manifest_hash=digest(MANIFEST)
        ensure(world["asset"]["extras"]==dict(cad=self.manifest["sources"]["cad"],manifest=self.manifest_hash),"FreeCAD / GLB mismatch")
        objects,self.frames=keys(world)
        ensure(set(objects)==set(self.names) and len(self.lookup)==self.n==self.manifest["part_count"],"GLB inventory")
        decoder=HERE/"unpack.cjs"
        tag=self.file_hash[:20]+digest(decoder)[:8]+digest(ROOT/"web/assets/vendor/meshopt_decoder.js")[:8]
        target=WORK/(tag+".bin")
        mark=WORK/(tag+".json")
        if not mark.is_file() or not target.is_file() or read(mark)["sha"]!=digest(target):
            tmp=WORK/(str(uuid.uuid4())+".bin")
            subprocess.run(["node",str(decoder),str(GLB),str(tmp)],check=True)
            ensure(tmp.stat().st_size==world["buffers"][1]["byteLength"],"decoder length")
            os.replace(tmp,target)
            dump(mark,dict(sha=digest(target)))
        raw=np.memmap(target,np.uint8,"r")
        self.atlas,boxes=texmap(world,binary)
        def access(idx):
            row=world["accessors"][idx]
            view=world["bufferViews"][row["bufferView"]]
            numeric={5120:"i1",5122:"<i2",5123:"<u2",5125:"<u4"}[row["componentType"]]
            arity={"VEC3":3,"VEC2":2,"SCALAR":1}[row["type"]]
            offset=view["byteOffset"]+row.get("byteOffset",0)
            step=np.dtype(numeric).itemsize
            a=np.ndarray((row["count"],arity),dtype=numeric,buffer=raw,offset=offset,
                         strides=(view.get("byteStride",arity*step),step))
            if row.get("normalized"):
                return np.maximum(-1.,a.astype(np.float32)/np.iinfo(numeric).max)
            return a
        sizes=[(a["count"],a["type"]) for a in world["accessors"] if a["componentType"]!=5120]
        self.v=np.empty((sum(size for size,k in sizes if k=="VEC3"),9),np.float32) if expand else None
        self.index=np.empty(sum(size for size,k in sizes if k=="SCALAR"),np.uint32) if expand else None
        self.commands=np.zeros((self.n,5),np.uint32)
        self.vertex_span=[]
        v0=i0=0
        for j,key in enumerate(self.names):
            pose,node=objects[key]
            self.origins[j]=pose
            extra=node.get("extras",{})
            self.covers[j]=extra.get("cover",False)
            self.body[j]=extra.get("body",False)
            mesh=world["meshes"][node["mesh"]]
            ensure(mesh["name"]==key and len(mesh["primitives"])==1,key)
            prim=mesh["primitives"][0]
            att=prim["attributes"]
            idx=access(prim["indices"]).reshape(-1)
            coords=access(att["POSITION"])
            ensure(len(idx)%3==0 and np.max(idx)<len(coords),key+" topology")
            shape=(coords.astype(np.float32)*node["scale"]+node["translation"])@BASIS*1000
            xyz=map_points(pose,shape)
            self.local[j]=shape.min(axis=0),shape.max(axis=0)
            self.bounds[j]=xyz.min(axis=0),xyz.max(axis=0)
            v1,i1=v0+len(coords),i0+len(idx)
            shader=world["materials"][prim["material"]]["pbrMetallicRoughness"]
            cmf=self.rows[j]["cmf"]
            self.base[j]=shader["baseColorFactor"][:3]
            self.coats[j]=shader["metallicFactor"],shader["roughnessFactor"],cmf.get("coat",0.),cmf.get("strength",0.)
            self.vertex_span.append((v0,v1))
            self.commands[j]=len(idx),1,i0,0,0
            if expand:
                item=self.v[v0:v1]
                item[:,:3]=xyz
                item[:,3:6]=(access(att["NORMAL"])@BASIS)@pose[:3,:3].T
                item[:,6:8]=-1.
                if "TEXCOORD_0" in att:
                    lower,dims,scale=boxes[shader["baseColorTexture"]["index"]]
                    item[:,6:8]=(lower+access(att["TEXCOORD_0"])*dims)/scale
                item[:,8]=j
                self.index[i0:i1]=idx.astype(np.uint32)+v0
            v0,i0=v1,i1
        self.centers=self.bounds.mean(axis=1)
        self.diag=np.linalg.norm(self.bounds[:,1]-self.bounds[:,0],axis=1)
        if expand:
            ensure(v0==len(self.v) and i0==len(self.index) and np.isfinite(self.v).all(),"partial mesh")
        ensure(sum(self.std)==self.manifest["live_entries"]["standard"],"wheel configuration")
        low,high=self.box(self.std)
        ensure(abs(low[2])<.04 and np.allclose(high-low,[166,214.82,218],atol=.15),[low,high])
        self.triangles=i0//3

    def box(self,mask):
        b=self.bounds[mask]
        return b[:,0].min(axis=0),b[:,1].max(axis=0)

    def select(self,fn):
        return np.array([fn(k,r) for k,r in zip(self.names,self.rows,strict=True)],bool)

    def named(self,*names):
        mask=np.zeros(self.n,bool)
        mask[[self.lookup[k] for k in names]]=True
        return mask

    def starts(self,*names):
        return self.select(lambda key,_:key.startswith(names))

    def info(self):
        return [dict(id=k,doc=p["document"],name=p["zh_name"],peg=p["motion"],m=int(self.modules[i]),
                     mat=p["material_key"],ext=bool(self.covers[i]),shell=bool(self.shell[i]),body=bool(self.body[i]),
                     tri=int(self.commands[i,0]//3),bounds=self.bounds[i].tolist(),center=self.centers[i].tolist())
                for i,(k,p) in enumerate(zip(self.names,self.rows,strict=True))]


if __name__=="__main__":
    a=Meshes()
    print(len(a.names),a.triangles,len(a.v),a.atlas.shape)
    for idx in range(1,9):
        vis=a.std&(a.modules==idx)
        print(idx,vis.sum(),a.covers[vis].sum(),a.body[vis].sum(),a.shell[vis].sum(),np.round(a.box(vis),1))
    dump(WORK/"scene.json",a.info())
