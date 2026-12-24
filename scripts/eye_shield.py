from drive_fit import WORK
from assembly_sources import *
from prime_probe import cast as hit_triangles
from collections import Counter

def beam(A,B):
    m=len(A)*len(B)
    edges=np.empty((len(A),len(B),2,3))
    edges[:,:,0]=A[:,None]
    edges[:,:,1]=B[None,:]
    return edges.reshape(m,2,3)
def inspect():
    rows,docs,_=installed()
    sha256={k:r["sha256"] for k,r in docs.items()}
    entities={}
    blocks={}
    for job,r,v,i,_ in meshes(rows,keep=lambda k,j,r:k.startswith(("Head_Eye","Head_Prime","Head_Cowl","Head_Diffuser","PCB_EyeR_Set_F_D_Phosphor","PCB_EyeL_Set_F_D_Phosphor"))):
        k=r["id"]
        if k.endswith("_Cable"):continue
        if k.startswith(("PCB_","Head_Diffuser")) or k=="Head_Prime_Glass_7":entities[k]=v.astype(float),i
        if k.startswith("Head_Prime_Glass_") or k.startswith(("PCB_","Head_Diffuser")) or k=="Head_Prime_IR":continue
        if v[:,0].max()>50.7:blocks[k]=v[i].astype(float)
    slab=np.vstack(list(blocks.values()))
    label=np.concatenate([np.full(len(v),k,dtype=object) for k,v in blocks.items()])
    outer,i=entities["Head_Prime_Glass_7"]
    surface=outer[i]
    normals=np.cross(surface[:,1]-surface[:,0],surface[:,2]-surface[:,0])
    front=np.mean(surface,axis=1)[normals[:,0]>0]
    az=np.arange(32)*np.pi/16.
    target=[]
    for rho in [.01,1.3,2.6,3.9,4.88]:
        for a in (az if rho>.1 else [0.]):
            center=np.array([rho*np.cos(a),68.75+rho*np.sin(a)])
            idx=np.argmin(np.linalg.norm(front[:,1:]-center,axis=1))
            target.append(front[idx])
    target=np.unique(target,axis=0)
    c=target[np.argmax(target[:,0])]
    print("pupil",len(target),c,flush=True)
    tests={}
    for hand in ("R","L"):
        diode,tri=entities["PCB_Eye"+hand+"_Set_F_D_Phosphor"]
        high=diode[:,0].max()
        sites=diode[diode[:,0]>high-.001]
        samples=np.unique(sites[np.linspace(0,len(sites)-1,min(81,len(sites))).astype(int)],axis=0)
        sample=beam(samples,target)
        first,d=hit_triangles(slab,sample)
        cuts=Counter(label[first[first>=0]])
        clear=int((first<0).sum())
        removed=("Head_Eye"+hand+"_", "Head_Cowl","Head_Prime_Escutcheon","Head_Prime_Window","Head_Prime_Seal")
        exposed=np.vstack([t for k,t in blocks.items() if not k.startswith(removed)])
        failures=hit_triangles(exposed,sample)[0]
        uncovered=int((failures<0).sum())
        print("removed wells, lamp masks, escutcheon",uncovered,flush=True)
        v,i=entities["Head_Diffuser"+hand]
        points=v[v[:,0]>v[:,0].max()-.03]
        light=np.vstack([v[np.argmax(abs(v[:,1]))],v[np.argmin(abs(v[:,1]))],points[::max(1,len(points)//92)]])
        flare=beam(light,target)
        fc,dist=hit_triangles(slab,flare)
        reverse=np.c_[samples[:,0]*0+57.6,samples[:,1:]]
        lamp,d=hit_triangles(slab,np.stack([samples,reverse],axis=1))
        source=np.c_[samples[:,0]*0+54.02,samples[:,1:]]
        control,d=hit_triangles(slab,np.stack([samples,source],axis=1))
        print(hand,len(sample),clear,cuts,len(flare),int((fc<0).sum()),len(lamp),int((lamp<0).sum()),int((control<0).sum()),flush=True)
        tests[hand]=dict(samples=len(samples),emitters_to_lens=len(sample),direct=clear,opaque_parts=cuts,removed_shield_open=uncovered,removed=removed,
            diffuser_to_lens=len(flare),diffuser_clear=int((fc<0).sum()),forward_open=int((lamp<0).sum()),chamber_open=int((control<0).sum()))
    dump(AS_BUILT/"shield.json",dict(assembly=sha256,direct_paths=tests,entrance_samples=len(target),scope="Straight geometric segments from sampled emitter surfaces and diffuser extremities to exposed first lens, plus forward emission. Does not model internal scattering, reflections or sensitivity."))
if __name__=="__main__":inspect()
