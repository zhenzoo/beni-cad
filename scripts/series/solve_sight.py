from pathlib import Path
import os,sys,json,subprocess,math
from collections import Counter
import numpy as np
from archive_senses import HISTORY,ROOT,DATA,read,sha,CHECK,PROGRAM,CAP

sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"cad")]


def kernels(folder):
    folder.mkdir(exist_ok=True)
    for name in ("snell","sight"):
        src=ROOT/"scripts"/("prime_"+name+".cpp")
        target=folder/(name+".dll")
        subprocess.run(["g++","-std=c++17","-O3","-shared","-static","-o",str(target),str(src)],check=True)
    os.environ["BENI_OPTICS_KERNELS"]=str(folder)


def aim(bundle,meta,name):
    import prime_probe as p
    import prime_fit as pf
    from prime_shift import shift
    prescription=meta["variants"][name]
    shift(prescription.get("extension_mm",0.))
    x=np.array(prescription["parameters"])
    surfaces=pf.stack(pf.faces(x))
    if "front_land" in prescription:
        f=prescription["front_land"]
        surfaces[-1,:6]=[f["edge_mm"],1./f["clear_mm"]**2,*f["coefficients"]]
    pts=[[0.,0.]]
    for n,r in [(8,.314),(14,.579),(18,.764),(22,.905),(26,.971)]:
        pts.extend([[r*math.cos(a),r*math.sin(a)] for a in np.arange(n)*math.tau/n])
    fields=np.linspace(0.,1.,23)
    t=np.repeat(fields,len(pts))
    u,v=np.tile(pts,(len(fields),1)).T
    coords,out,incoming,finite,err,gap=p.aim(surfaces,prescription,t,u,v)
    discrepancy=np.abs(coords-bundle[name+"trace"]).max()
    assert discrepancy<1.e-6,(name,discrepancy)
    lens=out[:,[2,3,4,5,6,7,8,9,10,11,13,14,15,16],1:3]
    clearance=(1./np.sqrt(surfaces[surfaces[:,1]>0.,1]))[None,:]-np.linalg.norm(lens,axis=2)
    good=finite&(gap>0.)&(np.min(clearance,axis=1)>0.)
    assert len(good)==2047 and len(pts)==89
    actual=coords[good]
    vec=out[good,-1,3:6]
    direct=surfaces[::-1].copy()
    direct[:,6]=1./direct[:,6]
    a=pf.shoot(direct,np.c_[actual[:,-2]+.013*vec,-vec])
    b=a[:,-1]
    projected=b[:,:3]+(pf.SENSOR-b[:,:1])*b[:,3:6]/b[:,3:4]
    rev=np.linalg.norm(projected-actual[:,0],axis=1)
    ideal=np.c_[t*pf.DIAGONAL*.5,np.zeros(len(t))]
    error=incoming[:,1:3]-ideal
    dt=(error[-89:]-error[-89:].mean(0))*1000.
    rpt=dict(pass_internal=int(good.sum()),min_gap=float(gap.min()),reversed_max_mm=rev.max(),
             replay_mm=discrepancy,corner_rms_um=float(np.sqrt(np.mean(np.sum(dt*dt,axis=1)))))
    return coords,good,rpt,dt


def mechanics(bundle,meta,chains):
    inventory=[]
    models=[]
    tagged=[]
    for name in chains:
        assert meta["versions"][name]==chains[name]
        for key,r in meta["regions"][name].items():
            if key==CAP and "iris01" in chains and name!="iris01":
                continue
            if key=="Head_Prime_IR" or key.startswith("Head_Prime_Glass_"):
                continue
            v=bundle[r["prefix"]+"v"].astype(float)-[0.,0.,68.75]
            tri=v[bundle[r["prefix"]+"f"]]
            assert len(tri)==r["faces"]
            tagged.append(np.full(len(tri),len(inventory),np.int32))
            models.append(tri)
            inventory.append(key)
    return np.vstack(models),np.concatenate(tagged),inventory


def pupil(bundle,meta,store):
    import prime_probe as p
    ref=read(DATA/"rays.json")+[read(CHECK/"rays.json")]
    result=[]
    for j,name in enumerate(PROGRAM):
        if j<3:
            coords,good,rpt,spots=aim(bundle,meta,name)
            store[name+"_spread"]=spots
        mesh,object_ids,keys=mechanics(bundle,meta,ref[j]["hashes"])
        test=ref[j]
        total=0
        for sample in test["coverage"]:
            az=math.radians(sample["azimuth_deg"])
            c,s=math.cos(az),math.sin(az)
            R=np.array([[1.,0.,0.],[0.,c,s],[0.,-s,c]])
            length=len(sample["frequencies"])*89
            path=coords[:length]@R
            valid=good[:length]
            idx,x=p.cast(mesh,p.depart(path))
            hit=idx>=0
            observed=Counter(keys[k] for k in object_ids[idx[hit&valid[:,None]]])
            expected=test["mechanical_blockers"][str(round(sample["azimuth_deg"],4))]
            assert observed==expected,(name,az,observed,expected)
            frame=np.all(np.abs(path[:,1:3,1:])<[5.408,4.2465],axis=(1,2))
            active=frame&valid&~np.any(hit,axis=1)
            passed=active.reshape(-1,89).sum(1)
            assert passed.tolist()==sample["frequencies"],(name,az,passed)
            total+=int(active.sum())
            if abs(sample["azimuth_deg"]+36.8699)<.001:
                top=path[-89:]
                usable=valid[-89:]&frame[-89:]
                assert np.all(np.any(hit[-89:],axis=1)[usable&~active[-89:]])
                first=np.argmax(hit[-89:,::-1],1)
                row=np.arange(89)
                col=path.shape[1]-2-first
                interp=x[-89:][row,col][:,None]
                meeting=(1.-interp)*top[row,col]+interp*top[row,col+1]
                hold=active[-89:]
                travel=top[:,::-1].copy()
                travel[~usable]=np.nan
                for i in np.where(usable&~hold)[0]:
                    travel[i,first[i]+1:]=meeting[i]
                store[name+"_incoming"]=travel
                store[name+"_pass"]=hold
                blocked=usable&~hold
                store[name+"_usable"]=usable
                edge=dict(upper=int(hold.sum()),internal=int((~usable).sum()),blockers=dict(Counter(keys[k] for k in object_ids[idx[-89:][blocked,col[blocked]]])))
                assert edge["upper"]+edge["internal"]+sum(edge["blockers"].values())==89
        print(name,total,edge,rpt,flush=True)
        result.append(dict(name=name,admit=total,**edge,**rpt))
    assert [r["upper"] for r in result]==[0,72,89,0,89]
    assert total==13884 and abs(rpt["corner_rms_um"]-ref[-1]["spots"][-1]["rms_um"])<1.e-6
    assert abs(rpt["reversed_max_mm"]-ref[-1]["reverse_max_mm"])<1.e-7
    diag=math.atan2(3.,4.)
    c,s=math.cos(diag),math.sin(diag)
    test=coords@np.array([[1.,0.,0.],[0.,c,s],[0.,-s,c]])
    test[:,:,1]+=.48
    tag,_=p.cast(mesh,p.depart(test))
    lost=int(np.any(tag>=0,axis=1).sum())
    assert lost>0 and lost==ref[-1]["offset_obstructed"]
    store["normal"]=coords[:89,::-1]
    store["fan"]=coords[::89,::-1]
    return dict(cases=result,displaced=lost,reference=meta["trace"])


def run(folder):
    kernels(folder.parent/"kernels")
    bundle=np.load(HISTORY)
    meta=json.loads(str(bundle["meta"]))
    output={}
    result=pupil(bundle,meta,output)
    result["archive"]=sha(HISTORY)
    output["meta"]=np.array(json.dumps(result))
    with folder.open("xb") as dest:
        np.savez_compressed(dest,**output)
    print(folder.name,folder.stat().st_size,flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]))
