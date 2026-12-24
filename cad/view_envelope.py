from pathlib import Path
from itertools import product
import numpy as np
from math import radians,sin,cos
from assembly_spread import sample,ease,paths
from assembly_sources import get,dump,sha,ROOT,AS_BUILT
FOLDER=AS_BUILT/"studio04"
CAT=AS_BUILT/"studio02/catalog.json"
def projected_vertices(pose,tr,index,bounds):
    tags=list(tr["paths"])+[""]
    anchors={k:i for i,k in enumerate(tags)}
    corners=np.array(list(product((0,1),repeat=3)))
    points=[]
    keys=[]
    ids=[]
    for k,r in index.items():
        if r["variant"]=="offroad":continue
        tag=tr["objects"].get(k,"")
        pg=np.array(pose["global_mm"][r["seat"]])
        c=np.array(bounds[k])
        p=c[0]+corners*(c[1]-c[0])
        points.append(p@pg[:3,:3].T+pg[:3,3])
        keys.extend([k]*8)
        ids.extend([anchors[tag]]*8)
    return np.vstack(points),np.array(ids),tags,np.asarray(keys)

def find_view(data,tr,pose,t,q=None):
    pts,ids,tags,keys=data
    stack=[]
    for tag in tags:
        if not tag:stack.append(np.eye(4));continue
        d=tr["paths"][tag]
        m=sample(d,t)
        center=np.array(pose["global_mm"][d["group"]])[:3,3]
        m[:3,3]+=center-m[:3,:3]@center
        stack.append(m)
    v=np.array(stack)[ids]
    p=np.einsum("ijk,ik->ij",v[:,:3,:3],pts)+v[:,:3,3]
    leg=ease(t,.08,.58)
    pose2=ease(t,.45,.995)
    az=-30.5-7.*leg-1.6*pose2
    el=11.5-1.7*leg+1.4*pose2
    lens=58.+16.*leg
    if q is not None:az,el,lens=q
    a,e=radians(az),radians(el)
    axes=np.array([[-sin(a),cos(a),0.],[-cos(a)*sin(e),-sin(a)*sin(e),cos(e)],[cos(a)*cos(e),sin(a)*cos(e),sin(e)]])
    center=np.array((2.-21.*leg,0.,110.+25.*pose2))
    for n in range(5):
        x,y,z=((p-center)@axes.T).T
        h=max((np.maximum(abs(y),abs(x)*.5625)*2.268+z*20.25/lens).max(),301.)
        zoom=h/(h-z*20.25/lens)
        close=(x*zoom,y*zoom)
        adj=[(w.min()+w.max())*.5 for w in close]
        if n<4:center+=np.array(adj)@axes[:2,:]
    pivot=(2.,0.,110.)
    weight=ease(t,0.,.31)
    center=weight*center+(1.-weight)*np.array(pivot)
    x,y,z=((p-center)@axes.T).T
    h1=max((np.maximum(abs(y),abs(x)*.5625)*2.219+z*20.25/lens).max(),302.)
    h=max(h1,302.+(h-302.)*weight)
    return [az,el,center.tolist(),h,lens]

def compile_path():
    p=get(CAT)["pose"]
    doc=get(ROOT/"web/assets/models/parts_manifest.json")
    parts={r["id"]:r for r in doc["parts"]}
    a=get(FOLDER/"local_bounds.json")
    if a["sha"]!=sha(CAT):raise ValueError("bounds changed")
    tr=paths(parts,p)
    data=projected_vertices(p,tr,parts,a["bounds"])
    raw=[find_view(data,tr,p,i/132.) for i in range(133)]
    h=np.asarray([r[3] for r in raw])
    centers=np.array([r[2] for r in raw])
    def smooth(x,w):
        k=np.hanning(2*w+1)
        return np.convolve(np.pad(x,(w,w),mode="edge"),k/k.sum(),mode="valid")
    env=np.max(np.stack([np.r_[h[j:],np.full(j,h[-1])]-j*2.49 for j in range(26)]),0)
    for j in range(3):centers[:,j]=smooth(centers[:,j],15)
    fit=smooth(env,17)
    for i,q in enumerate(raw):
        gain=ease(i,0.,24.)
        q[2]=(centers[i]*gain+np.array(q[2])*(1.-gain)).tolist()
        q[3]=float(max(q[3]-.021*gain*q[3],fit[i]*gain+q[3]*(1.-gain)))
    dump(FOLDER/"camera.json",dict(camera=raw,motions=tr))
    for i in (0,20,50,66,80,111,132):
        print(i,np.round([*raw[i][:2],*raw[i][2],raw[i][3],raw[i][4]],1))
if __name__=="__main__":compile_path()
