import json
from pathlib import Path
import cv2
import numpy as np
from archive_leg import ORIGINAL,ROOT,DATA,sha,read
from stage_mesh import ASSETS,ensure,WORK
import wheel_release as wr
from roll_motion import Ribbon


def freeze(path,dest):
    meta=read(ORIGINAL/"trunk02/assembly.json")
    video=ROOT/"reference/official/Ep10-CN.mp4"
    rel={}
    for sign,side in [(1,"Left"),(-1,"Right")]:
        file=path/f"release-{side}.json"
        if not file.is_file():
            wr.inspect("trunk02",sign,file)
        test=read(file)
        ensure(test==read(ASSETS/f"checks/release_{side}.json") and test["cad_sha256"]==meta["sha256"],side)
        rel[side]=test
    cuts=read(ORIGINAL/"wheel04/contact_views.json")
    clip=cv2.VideoCapture(str(video))
    bits={}
    for record in cuts:
        clip.set(cv2.CAP_PROP_POS_MSEC,record["t"]*1000.)
        ok,frame=clip.read()
        ensure(ok,record)
        x,y,r,b=record["crop"]
        bits[record["shot"]]=frame[y:b,x:r].copy()
    clip.release()
    pieces={x["id"]:x for x in meta["parts"]}
    tests=rel["Right"]["tests"]
    with np.load(ORIGINAL/"trunk02/assembly.npz") as npz:
        def part(key):
            pre=pieces[key]["prefix"]
            return wr.manifold(npz[pre+"v"],npz[pre+"i"])
        plate=part("Wheel_Quick_Plate_Right")
        for name,t,n,p,d,a in (("hookA",0,"Grip_A",0.,1.06,0.),("hookB",0,"Grip_B",0.,1.06,0.),
                                ("rim",1,"Hub",1.,0.,9.)):
            which=wr.TIRES[t]
            key=which+n+"_Right"
            hit=part(key).transform(wr.seam(which,key,p,d,a,-1)[:3].copy())^plate
            trial=tests[which]["rotated_9deg" if a else "locked_axial_1p06_mm"]
            volume=next(v for k,v in trial.items() if key in k)
            ensure(hit.status().name=="NoError" and abs(hit.volume()-volume)<1.e-6,key)
            out=hit.to_mesh()
            bits[name+"_v"]=np.array(out.vert_properties[:,:3])
            bits[name+"_f"]=np.array(out.tri_verts)
    first=read(ORIGINAL/"feed01/cable_travel.json")
    design=read(ORIGINAL/"feed01/assembly.json")
    ensure(first["source"]==design["sha256"],"initial cable trial")
    prior={p["id"][:-5]:{"detail":p["detail"]} for p in design["parts"]
           if p["id"].endswith("_Left") and p["id"].startswith(("Knee_Pass_","Shin_Harness_")) and "detail" in p}
    latest=read(ORIGINAL/"fixture03/assembly.json")
    strips={}
    with np.load(ORIGINAL/"fixture03/assembly.npz") as npz:
        for p in latest["parts"]:
            k=p["id"]
            if k.startswith("Knee_Spool_") and k.endswith("_Right"):
                pts=npz[p["prefix"]+"v"]
                detail=p["detail"]
                ribbon=Ribbon(pts,detail["knee_rad"])
                lo,hi=detail["layer"]
                ensure(max(abs(ribbon.normal.min()-lo),abs(ribbon.normal.max()-hi))<.00025,k)
                strips[k]=dict(vertices=len(pts),detail=detail,offsets=[float(ribbon.normal.min()),float(ribbon.normal.max())],
                               ends=[float(ribbon.s.min()),float(ribbon.s.max())])
    ensure(len(strips)==6,len(strips))
    report=dict(release=rel,video=sha(video),images=cuts,early=first,bundle=prior,sections=strips,fixture=latest["sha256"])
    with dest.open("xb") as fp:
        np.savez_compressed(fp,report=np.array(json.dumps(report,ensure_ascii=False)),**bits)
    print(dest.name,dest.stat().st_size,sha(dest))


if __name__=="__main__":
    freeze(WORK,DATA/"series/wheel-flex.npz")
