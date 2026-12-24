from pathlib import Path
import sys,json,hashlib
from zipfile import ZipFile
import numpy as np
from archive_leg import DATA,ROOT,ORIGINAL as E,sha,read

HISTORY=DATA/"series/senses-fit.npz"
CHECK=ROOT/"web/assets/models/checks"
OPTICS=ROOT/"cad/mfg_parts/optics/Prime.json"
PROGRAM=("lens03","lens04","lens05","assembly01","assembly02")
CAP="Head_Cowl_Dorsal"


def freeze(dest):
    packet={}
    trace=[]
    heads={}
    base=read(DATA/"rays.json")+[read(CHECK/"rays.json")]
    versions={}
    regions={}
    for i,key in enumerate(PROGRAM):
        job=E/key
        d=read(job/"rays.json")
        assert set(base[i])>={"coverage","mechanical_blockers","hashes","aperture_stations","diagonal_fov_deg"}
        assert all(d[k]==v for k,v in base[i].items())
        with np.load(job/"rays.npz") as sample:
            ray=sample["path"]
            xr=ray.min(axis=(0,1))[0],ray.max(axis=(0,1))[0]
            rmax=np.max(np.linalg.norm(ray[:,:,1:],axis=2))
            assert xr[0]>40.461 and xr[1]==64. and rmax<55.
            if i<3:
                heads[key]=read(job/"details.json")["optics"]["prescription"]
                packet[key+"trace"]=ray
            else:
                assert np.array_equal(packet["lens05trace"],ray)
            trace.append(sha(job/"rays.npz"))
        for name,digest in d["hashes"].items():
            if name in versions:
                assert versions[name]==digest
                continue
            s=E/name
            manifest=read(s/"assembly.json")
            assert digest==manifest["sha256"]==sha(s/"assembly.FCStd")
            versions[name]=digest
            obj={}
            with np.load(s/"assembly.npz") as stock:
                for x in manifest["parts"]:
                    k=x["id"]
                    if name.startswith("nest") and not k.startswith("PCB_Sensor"):
                        continue
                    if k=="PCB_Sensor_U1_Pixel":
                        continue
                    pre=x["prefix"]
                    v=stock[pre+"v"]
                    assert v.dtype in (np.float32,np.float64)
                    if v[:,0].max()<=40.462 or v[:,0].min()>64.001:
                        continue
                    if v[:,2].min()>68.75+55. or v[:,2].max()<68.75-55.:
                        continue
                    f=stock[pre+"i"].reshape(-1,3)
                    assert len(f)==x["polygons"]
                    stem=name+"_"+k
                    packet[stem+"v"]=v
                    packet[stem+"f"]=f.astype(np.uint32)
                    obj[k]=dict(prefix=stem,faces=len(f),volume=x["volume_mm3"])
            regions[name]=obj
            print(name,len(obj),sum(r["faces"] for r in obj.values()),flush=True)
    assert heads["lens05"]==read(OPTICS)
    assert read(E/"iris01/replacement.json")==[CAP]
    with ZipFile(E/"cap03/assembly.FCStd") as bag:
        raw=bag.read(CAP+".Shape.brp")
    packet["native"]=np.frombuffer(raw,dtype=np.uint8)
    cut=read(E/"iris01/cut.json")
    assert cut["source"]==versions["cap03"]
    pair=read(E/"link01/optical_path.json")
    assert pair["source"][0]==sha(E/"sight03/assembly.FCStd")
    assert pair["source"][1]==sha(E/"link01/assembly.FCStd")
    yaw=E/"yw03"
    duty=read(yaw/"duty.json")
    flux=read(yaw/"commutation.json")
    assert flux["loom"]==sha(yaw/"assembly.FCStd")
    for n,h in duty["inputs"].items():
        assert h==sha((E/"clock01" if n=="review.json" else yaw)/n)
    angle=read(yaw/"angle.json")
    from neck_duty import draw
    with np.load(yaw/"duty.npz") as old:
        for j,d in enumerate(flux["demand"]["trial"]):
            v=draw(angle,duty["inertia_kgm2"],d["kt_Nm_A"],duty["runs"][j]["drag"])
            assert np.array_equal(v,old["case"+str(j)])
    interlock=read(yaw/"interlock.json")
    pack=dict(versions=versions,trace=trace,regions=regions,variants=heads,prior=hashlib.sha256(raw).hexdigest(),
              pair=pair,cut=cut,field=flux,command=duty,angle=angle,interlock=interlock)
    packet["meta"]=np.array(json.dumps(pack,ensure_ascii=False))
    with dest.open("xb") as file:
        np.savez_compressed(file,**packet)
    print(dest.name,dest.stat().st_size,flush=True)


if __name__=="__main__":
    freeze(Path(sys.argv[1]) if len(sys.argv)>1 else HISTORY)
