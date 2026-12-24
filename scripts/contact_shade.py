import os,sys,base64,time
from drive_fit import WORK
from assembly_sources import get,dump,sha,ROOT,AS_BUILT
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh
from scipy.spatial.transform import Rotation
import numpy as np
from functools import lru_cache

directory=AS_BUILT/"web_tool"
pack=get(directory/"geometry.json")
meta={p["id"]:p for p in get(ROOT/"web/assets/models/parts_manifest.json")["parts"]}
assert pack["hash"]==sha(directory/"geometry.bin") and pack["source"]==sha(directory/"beni_full.glb")
buffer=(directory/"geometry.bin").read_bytes()

@lru_cache(None)
def joint(name):
    row=pack["groups"][name]
    mat=np.eye(4)
    if "translation" in row:mat[:3,3]=row["translation"]
    if "rotation" in row:mat[:3,:3]=Rotation.from_quat(row["rotation"]).as_matrix()
    return joint(row["parent"])@mat if row["parent"] else mat

def mesh(r):
    stride,n,off=r["stride"],r["count"],r["off"]
    xyz=np.ndarray((n,3),"<i2",buffer,off,(stride,2))
    normal=np.ndarray((n,3),"i1",buffer,off+8,(stride,1)).astype("f4")
    faces=np.frombuffer(buffer,dtype="<u"+str(r["width"]),offset=off+stride*n,count=r["n"]).reshape(-1,3)
    mat=joint(r["parent"])
    pos=(xyz.astype(float)*r["q"]+r["t"])@mat[:3,:3].T+mat[:3,3]
    normal=normal@mat[:3,:3].T
    nrm=np.linalg.norm(normal,axis=1,keepdims=True)
    normal/=np.maximum(nrm,1.e-6)
    return np.ascontiguousarray(pos*1000.,dtype="f4"),np.ascontiguousarray(normal,dtype="f4"),np.ascontiguousarray(faces,"i4")

def normalized(a):
    return a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1.e-5)

def light(scene,orig,n,reps):
    phi=np.arange(reps,dtype="f4")*np.pi*(3.-np.sqrt(5.))
    r=np.sqrt((np.arange(reps,dtype="f4")+.5)/reps)
    side=np.zeros_like(n)
    side[:,1]=(np.abs(n[:,1])<.92)
    side[:,0]=1.-side[:,1]
    a=normalized(np.cross(n,side))
    b=np.cross(n,a)
    center=orig+n*.022
    shade=np.zeros(len(orig),"f4")
    for i in range(reps):
        direction=n*np.sqrt(1.-r[i]**2)+a*(np.cos(phi[i])*r[i])+b*(np.sin(phi[i])*r[i])
        dist=scene.run(center,direction.astype("f4"),query="DISTANCE")
        shade+=np.exp(-np.maximum(0.,dist)/7.3)
    return np.clip(1.-.77*shade/reps,.245,1.)

def bake():
    data={}
    checks={}
    start=time.perf_counter()
    for variant in ("standard","offroad"):
        geos=[]
        ids=[]
        vertices=[]
        normals=[]
        for k,r in pack["parts"].items():
            if meta[k]["variant"] not in (variant,"common"):continue
            p,n,t=mesh(r)
            geos.append((p,t))
            if k not in data:
                ids.append(k)
                vertices.append(p)
                normals.append(n)
        scene=rtcore_scene.EmbreeScene()
        active=[TriangleMesh(scene,p,t) for p,t in geos]
        pos=np.vstack(vertices)
        nor=np.vstack(normals)
        assert sum(len(p) for p in vertices)==len(pos)
        print("begin",variant,len(active),len(pos),flush=True)
        levels=[]
        for i in range(0,len(pos),100000):
            levels.append(light(scene,pos[i:i+100000],nor[i:i+100000],32))
        levels=np.rint(np.concatenate(levels)*255.).astype("u1")
        checks[variant]=dict(duration=time.perf_counter()-start,values=np.percentile(levels,[.1,25.,50.,75.,99.]).tolist())
        cursor=0
        for k,p in zip(ids,vertices):
            j=cursor+len(p)
            v=levels[cursor:j]
            if len(v)!=pack["parts"][k]["count"]:raise ValueError(k)
            data[k]=base64.b64encode(v.tobytes()).decode("ascii")
            cursor=j
        if cursor!=len(levels):raise ValueError("missing shading")
        print("done",checks[variant],flush=True)
    if data.keys()!=pack["parts"].keys():raise ValueError("variants")
    dump(directory/"shade.json",dict(source=pack["source"],checks=checks,parts=data))

if __name__=="__main__":bake()
