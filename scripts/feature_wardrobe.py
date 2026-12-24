from pathlib import Path
import io,struct,json,numpy as np
from scipy.sparse import csr_matrix,csgraph
from PIL import Image
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"cad"))
from feature_timeline import DATA,sha
p=ROOT/"reference/media/athletics/man-in-t-shirt.glb"
with p.open("rb") as f:
 h=f.read(20)
 d=json.loads(f.read(struct.unpack_from("<I",h,12)[0]))
 n=struct.unpack('<II',f.read(8))[0]
 buf=f.read(n)
def field(i):
 a=d["accessors"][i]
 v=d["bufferViews"][a['bufferView']]
 raw=np.frombuffer(buf,dtype={5121:"u1",5123:"u2",5125:"u4",5126:"f4"}[a["componentType"]],offset=v.get("byteOffset",0)+a.get("byteOffset",0),count=a["count"]*{'VEC3':3,'VEC2':2,'SCALAR':1}[a['type']])
 if 'byteStride' in v:
  return np.ndarray(shape=(a["count"],int(len(raw)/a["count"])),dtype=raw.dtype,buffer=buf,offset=v.get("byteOffset",0)+a.get("byteOffset",0),strides=(v["byteStride"],raw.dtype.itemsize))
 return raw.reshape(a["count"],-1)
v=d["bufferViews"][d["images"][d["textures"][0]["source"]]["bufferView"]]
im=np.asarray(Image.open(io.BytesIO(buf[v["byteOffset"]:v["byteOffset"]+v["byteLength"]])))
pts=field(0)
uv=field(2)
rgb=im[(uv[:,1]*im.shape[0]).astype(int)%im.shape[0],(uv[:,0]*im.shape[1]).astype(int)%im.shape[1],:3]
faces=field(d["meshes"][0]["primitives"][0]["indices"]).reshape(-1,3)
db=csr_matrix((np.ones(faces.size), (faces.ravel(),np.roll(faces,1,axis=1).ravel())),shape=(len(pts),len(pts)))
n,lab=csgraph.connected_components(db,directed=False)
centers=np.array([pts[lab==j].mean(0) for j in range(n)])
med=np.array([np.median(rgb[lab==j],axis=0) for j in range(n)])
y=centers[:,1]
shirt=(.899<y)&(y<1.524)&(abs(centers[:,0])<.325)&(np.ptp(med,axis=1)<13)&(med[:,0]>57.)&(med[:,0]<123.)
cloth=shirt[lab]
n=len(pts)
area=pts[cloth]
assert np.min(area[:,1])>.82 and np.max(area[:,1])<1.58
assert np.ptp(area[:,0])>.55 and np.ptp(area[:,1])>.51
assert np.mean(rgb[cloth],axis=0)[0]<np.mean(rgb[cloth],axis=0)[2]
tex=np.column_stack((uv[:,0],1.-uv[:,1])).astype("f4")
print("jersey",sum(cloth),n,area.min(0),area.max(0))
np.savez_compressed(DATA/"gait_surface.npz",source=sha(p),script=sha(Path(__file__)),uv=tex,cloth=cloth.astype("f4"))
