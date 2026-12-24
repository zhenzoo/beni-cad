from assembly_projection_check import *
import assembly_take
def patch():
    f="Chest_Protection_Plate"
    v,i=read(f)
    fi=P.ids[f]
    v1=v+offset(fi,v,key_time(fi))
    dim=abs(v1-v)
    a=np.unique(np.sort(i[:,[0,1,1,2,2,0]].reshape(-1,2),axis=1),axis=0)
    def length(x):return np.linalg.norm(x[a[:,1]]-x[a[:,0]],axis=1)
    l=length(v)
    t=length(v1)
    ratio=t[l>.025]/l[l>.025]
    keys=["body","pack","home"]
    saved={}
    for k in keys:
        a0,b=next((a,b) for n,a,b,t in SETS if n==k)
        samples=[]
        upper=[]
        for j in range(a0,b):
            f0=view(j)
            points=[]
            for r,ks in P.table.items():
                M=model(r,f0)
                vp=transformed(np.concatenate([P.corners[s] for s in ks]),M)
                if borders(f0,vp)[3]>190.:continue
                for s in ks:
                    box=transformed(P.corners[s],M)
                    if borders(f0,box)[3]<190.:points.append((s,borders(f0,box)[3]))
            top=220.
            for s,z in sorted(points,key=lambda x:x[1]):
                if z>=top:break
                m=model(P.ids[s],f0)
                w=read(s)[0]
                if s.startswith("Wheel_Standard_Tread_"):
                    height=w@m[2,:3]+m[2,3]
                    if abs(height.min())>.005:raise ValueError((s,j,height.min()))
                q=borders(f0,transformed(w,m))[3]
                if q<top:top=q;ref=s
            if top>190.:raise RuntimeError("bounds")
            samples.append([float(top),j,ref])
        saved[k]=min(samples)
        print(k,saved[k],flush=True)
    old=get(STAGE/"first_path/swept_contacts.json")
    live=get(STAGE/"swept_contacts.json")
    prior={(a["objects"][0],a["objects"][1]):a["max_intersection_mm3"] for a in old["sampled"]}
    post={(a["objects"][0],a["objects"][1]):a["max_intersection_mm3"] for a in live["sampled"]}
    if live["take"]!=sha(Path(assembly_take.__file__)) or set(post)!=set(PAIRS) or old["model"]!=live["model"]:raise ValueError("wrong file")
    if prior[(f,"Front_Torso_Shell")]<1000. or max(post.values())>.003:raise ValueError("overlap check")
    angles=np.percentile(ratio,[0,1,50,99,100])
    print("mesh length factor",angles,len(i),dim.max(),flush=True)
    dump(STAGE/"clearance_validation.json",dict(sampled=live["progress_count"],model=live["model"],current=live["take"],before=old["take"],original=prior[(f,"Front_Torso_Shell")],after=post[(f,"Front_Torso_Shell")],pairs=len(post),edge_length_factors=angles,flex_max_mm=dim.max(),bottom=saved))
if __name__=="__main__":patch()
