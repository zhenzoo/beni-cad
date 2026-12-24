from drive_fit import WORK
from assembly_sources import *
from collections import defaultdict
m,d,_=installed()
maps=frames()
accepted=get(AS_BUILT/"pieces.json")["parts"]
def choose(k,j,r):
    if k.startswith("Knee_Drop_"):return False
    a=accepted[k]["bound"]
    return a[0]<34 and a[3]>-34 and a[1]<8.20 and a[4]>-8.20 and a[2]<34 and a[5]>-34
out=defaultdict(dict)
cache={}
for j,r,v,i,_ in meshes(m,keep=choose):
    k=r["id"]
    mat=maps[side(k)].get(r["motion"])
    if mat is not None:v=cast(mat,v)
    v=v.astype(float)
    for hand in (1,-1):
        a=v*[1.,hand,1.]
        u=a[i]
        lo,hi=u.min(axis=1),u.max(axis=1)
        section=i[((hi[:,0]>-34)&(lo[:,0]<34)&(hi[:,1]>3.25)&(lo[:,1]<8.20)&(hi[:,2]>-34.)&(lo[:,2]<34.))]
        if not len(section):continue
        p=a[section]
        sheet=k+"#"+str(hand)
        cache[sheet]=p
        mask=(p[:,:,1].max(axis=1)>3.50)&(p[:,:,1].min(axis=1)<6.)
        if np.any(mask):
           p=p[mask].reshape(-1,3)
           out[str(hand)][k]=[np.round(p.min(0),2).tolist(),np.round(p.max(0),2).tolist(),r["motion"]]
np.savez(AS_BUILT/"corridor.npz",**cache)
dump(AS_BUILT/"corridor.json",dict(source=sha(AS_BUILT/"pieces.json"),shells=out,geometry=sha(AS_BUILT/"corridor.npz")))
print(len(cache),sum(p.shape[0] for p in cache.values()))
