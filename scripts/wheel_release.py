from drive_fit import WORK,read,manifold
from wheel_motion import seam,TIRES,PLATE,SWING
import argparse
from itertools import combinations
import hashlib
import json
import numpy as np


def inspect(job,side=1,destination=None):
    suffix="_Left" if side==1 else "_Right"
    assembly=WORK/job
    md=json.loads((assembly/"assembly.json").read_text("utf8"))
    digest=hashlib.sha256((assembly/"assembly.FCStd").read_bytes()).hexdigest()
    if digest!=md["sha256"]:
        raise ValueError("CAD checksum changed")
    source={item["id"]:item for item in md["parts"]}
    data={}
    mass={}
    radii={}
    for key in TIRES:
        mass[key]=round(sum(row["mass_g"] for name,row in source.items() if name.startswith(key) and name.endswith(suffix)),3)
    for item,v,idx,breaks in read(job):
        key=item["id"]
        if not key.endswith(suffix) or not key.startswith(PLATE+TIRES):
            continue
        if key.endswith("_Tread"+suffix):
            radii[key]=dict(radius_mm=float(np.hypot(v[:,0],v[:,2]).max()),axial_mm=[float(x) for x in [v[:,1].min(),v[:,1].max()]],count=item["solid_count"],rows=item["detail"]["rows"])
            if sum(item["detail"]["rows"])!=item["solid_count"]:
                raise ValueError((key,item["solid_count"]))
        if key.endswith(tuple(x+suffix for x in ("_Tread","_Tube","_Tire","_Sidewall"))):
            continue
        body=manifold(v,idx)
        if body.status().name!="NoError" or body.volume()<=0:
            raise ValueError((key,body.status()))
        data[key]=body
    report=dict(cad_sha256=digest,installed_mass_g=mass,geometry=radii,reference_g_offroad=72.,release_deg_each=SWING,configuration=suffix[1:].lower(),cases={},tests={})
    for t in TIRES:
        primary={k:v for k,v in data.items() if k.startswith(PLATE+(t,))}
        if len(primary)!=8:
            raise ValueError(list(primary))
        for n in ("A","B"):
            name=t+"Grip_"+n+suffix
            if source[name]["solid_count"]!=1 or source[name]["detail"]["signed_unlock_deg"]!=(-SWING if n=="A" else SWING):
                raise ValueError(name)
        def check(f,axial,roll=0.,only=False):
            spots={}
            for k,v in primary.items():
                if k.startswith(t):
                    v=v.transform(seam(t,k,f,axial,roll,side=side)[:3].copy())
                spots[k]=v
            volumes={}
            for (a,v),(b,w) in combinations(spots.items(),2):
                if a.startswith(PLATE) and b.startswith(PLATE):
                    continue
                if a.startswith(t) and b.startswith(t):
                    if only or "_Grip_" not in a+b:
                        continue
                aa=v.bounding_box()
                bb=w.bounding_box()
                if min(min(aa[k+3],bb[k+3])-max(aa[k],bb[k]) for k in range(3))<1e-5:
                    continue
                result=v^w
                if result.status().name!="NoError":
                    raise RuntimeError((a,b,f,axial,result.status()))
                vol=abs(result.volume())
                if vol>1e-4:
                    volumes[a+"/"+b]=round(vol,6)
            return volumes
        series=[(float(v),0.) for v in np.linspace(0.,1.,42)]+[(1.,float(d)) for d in list(np.linspace(.1,4.1,41))+[6.,10.,15.,68.]]
        failures=[]
        for f,d in series:
            inter=check(f,d,only=d>0.)
            if inter:
                failures.append([f,d,inter])
        report["cases"][t]=dict(samples=len(series),overlap=failures)
        locked=check(0.,1.06,only=True)
        twisted=check(1.,0.,roll=9.,only=True)
        locked_keys=[key for key in locked if "Wheel_Quick_Plate" in key and "Grip_" in key]
        if len(locked_keys)!=2 or not any("Hub_" in k and "Wheel_Quick_Plate" in k for k in twisted):
            raise ValueError(("Control failed to detect wrong insertion",locked,twisted))
        report["tests"][t]=dict(locked_axial_1p06_mm=locked,rotated_9deg=twisted)
        print(t,mass[t],len(failures),failures[:1],locked,twisted,flush=True)
    (destination or (assembly/"release.json")).write_text(json.dumps(report,indent=2),encoding="utf8")
    if any(p["overlap"] for p in report["cases"].values()):
        raise ValueError("Clutch penetration")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job")
    inspect(p.parse_args().job)
