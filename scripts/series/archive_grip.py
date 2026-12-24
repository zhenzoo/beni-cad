import numpy as np
from stage_mesh import ROOT,ensure
from archive_leg import DATA,ORIGINAL,read,sha
import wheel_release as wr
import json


def extract():
    bits={}
    hist=[]
    for job in ("wheel02","wheel03"):
        folder=ORIGINAL/job
        md=read(folder/"assembly.json")
        rep=read(folder/"release.json")
        ensure(sha(folder/"assembly.FCStd")==md["sha256"]==rep["cad_sha256"],job)
        signs=[]
        solids=[]
        with np.load(folder/"assembly.npz") as d:
            for letter in ("A","B"):
                key="Wheel_Standard_Grip_"+letter+"_Left"
                p=next(row for row in md["parts"] if row["id"]==key)
                sign=p["detail"]["signed_unlock_deg"]
                signs.append(sign)
                v=d[p["prefix"]+"v"]
                f=d[p["prefix"]+"i"]
                solids.append(wr.manifold(v,f))
                bits[job+letter+"p"]=v
                bits[job+letter+"f"]=f
            def check(frac):
                a,b=[body.transform(wr.seam(wr.TIRES[0],"Wheel_Standard_Grip_"+letter+"_Left",frac*(-signs[0]/wr.SWING),0.,0.,1)[:3].copy())
                     for letter,body in zip("AB",solids)]
                result=a^b
                ensure(result.status().name=="NoError","intersection")
                return result
            hit=check(1./41.)
            inter=rep["cases"]["Wheel_Standard_"]["overlap"]
            amount=abs(hit.volume())
            print(job,signs,amount,flush=True)
            if job=="wheel02":
                a,b,fail=inter[0]
                ensure(abs(a-1./41.)<1.e-11 and b==0. and abs(next(iter(fail.values()))-amount)<.000001,"first collision")
                hitmesh=hit.to_mesh()
                bits["contactp"]=np.array(hitmesh.vert_properties[:,:3])
                bits["contactf"]=np.array(hitmesh.tri_verts)
            else:
                ensure(amount<.0001 and not inter,"corrected direction")
            hist.append(dict(job=job,angles=signs,volume=amount,digest=rep["cad_sha256"]))
    dest=DATA/"series/grip-study.npz"
    with dest.open("xb") as fp:
        np.savez_compressed(fp,history=np.array(json.dumps(hist)),**bits)
    print(dest.stat().st_size)


if __name__=="__main__":
    extract()
