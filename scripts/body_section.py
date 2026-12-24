from cranial_fit import *
import time
DEFAULT=["seat01","swivel01","swind01"]
def section(tag,jobs,axis=(0.,1.,0.),cut=.067,planes=None):
    path=WORK/tag
    path.mkdir(exist_ok=True,parents=True)
    data={}
    source={}
    target={}
    start=time.perf_counter()
    for name in jobs:
        f=WORK/name
        meta=json.loads((f/"assembly.json").read_text("utf8"))
        digest=hashlib.sha256((f/"assembly.FCStd").read_bytes()).hexdigest()
        if digest!=meta["sha256"]:raise AssertionError(name)
        source[name]=digest
        with np.load(f/("studio.npz" if name=="swind01" else "assembly.npz")) as bank:
            for r in meta["parts"]:
                k=r["id"]
                dist=planes.get(k,cut) if planes else cut
                v,i=[bank[r["prefix"]+x] for x in "vi"]
                if np.min(v@axis)>=dist:
                    target[k]="whole"
                    continue
                if np.max(v@axis)<=dist:
                    target[k]="hide"
                    continue
                a=manifold(v,i)
                if a.status()!=mf.Error.NoError:raise ArithmeticError(k)
                c=a.trim_by_plane(axis,dist)
                if c.is_empty():
                    target[k]="hide"
                    continue
                if c.status()!=mf.Error.NoError or c.volume()>a.volume()+.0001:raise ArithmeticError(k)
                m=c.to_mesh()
                v=np.array(m.vert_properties[:,:3],np.float32)
                i=np.array(m.tri_verts,np.int32)
                t=np.all(np.abs(v[i]@axis-dist)<.000023,axis=1)
                data[k+"v"]=v
                data[k+"i"]=i
                data[k+"t"]=t
                target[k]=int(t.sum())
    (path/"section.json").write_text(json.dumps(dict(sha=source,cut=cut,axis=axis,status=target,planes=planes),indent=1),"utf8")
    np.savez(path/"section.npz",**data)
    print("section",len(data)//3,"draw",len(target),time.perf_counter()-start,flush=True)
if __name__=="__main__":section(sys.argv[1],sys.argv[2:] or DEFAULT)
