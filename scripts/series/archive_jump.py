from pathlib import Path
import sys,json
import numpy as np
from archive_leg import ROOT,DATA,ORIGINAL as E,sha,read

PACK=DATA/"series/jump-fit.npz"
OPEN=ROOT/"reference/repos/Open-Beni/assets/beni_base"
TRIALS=("take20","eco05","retime01")
CHECK=ROOT/"web/assets/models/checks"


def vintage():
    import cv2
    sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"cad")]
    from motion_reference import LANDMARKS
    timing=read(E/"running01/timing.json")
    video=ROOT/Path(timing["reference"].replace(chr(92),"/"))
    assert sha(video)==timing["sha256"]
    cap=cv2.VideoCapture(str(video))
    assert (cap.get(3),cap.get(4))==(1920,1080) and abs(cap.get(5)-timing["fps"])<1.e-7
    marks=timing["landmarks"]
    assert len(marks)==len(LANDMARKS)
    for (i,low,body,lens,key),item in zip(LANDMARKS,marks):
        assert [i,low,body,lens,key]==[item[k] for k in ("frame","tire_bottom_y","near_body_sensor_y","lens_y","phase")]
        assert abs(item["source_s"]-i/timing["fps"])<1.e-7
        p=E/"running01/reference/bounce"/f"{i:05}.jpg"
        if i==marks[0]["frame"]:
            cap.set(1,i)
        while round(cap.get(1))<i:
            assert cap.grab()
        ok,image=cap.read()
        assert ok and np.mean(cv2.absdiff(image,cv2.imread(str(p))))<7.
    cap.release()
    return {k:timing[k] for k in ("fps","landmarks","frame_axis","jump","sha256","spec")}


def freeze(dest):
    data={}
    rev=E/"assembly02"
    slots=read(rev/"trajectories.json")
    mass=sha(rev/"pieces.json")
    assert mass==read(CHECK/"motion_audit.json")["sha256"]==slots["geometry"]
    ref=read(rev/"retime01_review.json")
    assert sha(rev/"eco05.npz")==ref["from_pose"] and sha(rev/"retime01_trace.json")==ref["digest"]
    assert ref["converged"] and ref["status"]=="Solve_Succeeded" and set(ref["violations"])=={"traction","moment","height","discharge","bus","channels"}
    archive={"model":mass,"timing":vintage(),"review":ref,"hardware":sha(DATA/"drive.json")}
    data["pieces"]=np.frombuffer((rev/"pieces.json").read_bytes(),np.uint8)
    for tag in TRIALS:
        spec=read(rev/(tag+".json"))
        out=read(rev/(tag+"_trace.json"))
        trace=sha(rev/(tag+"_trace.npz"))
        assert spec["source"]==out["mesh"]==mass and out["hz"]==1800 and spec["status"]=="Solve_Succeeded"
        if tag!="retime01":
            assert trace==slots["files"][tag+"_trace"]==sha(DATA/(tag+".npz"))
            seed=E/"running01"/(tag+".npz")
            assert sha(seed)==slots["jump_seed"][tag]
            data["seed_"+tag]=np.frombuffer(seed.read_bytes(),np.uint8)
        archive[tag]=dict(spec=spec,track=out,trace=trace,nodes=sha(rev/(tag+".npz")))
        data[tag]=np.frombuffer((rev/(tag+".npz")).read_bytes(),np.uint8)
    historical={}
    for tag in ("eco01","eco02"):
        old=E/"running01"
        path=old/(tag+"_trace.npz")
        d=read(old/(tag+"_trace.json"))
        with np.load(path) as z:
            assert d["hz"]==1800 and abs(d["electrical"]["min_A"]-z["I"].min())<1.e-7
            assert np.allclose([z["q"][4].min(),z["q"][4].max()],d["motion"]["knee_rad"])
            data[tag]=np.c_[z["t"],np.rad2deg(z["q"][4]),z["I"]]
        historical[tag]=dict(trace=sha(path),mesh=d["mesh"],mass=d["mass"],counts=d["electrical"]["faults"])
    archive["historical"]=historical
    assert data["eco01"][:,1].min()<-45. and data["eco02"][:,2].min()<-1.
    archive["open_beni"]={n:sha(OPEN/n) for n in ("urdf/beni.urdf","mjcf/beni.xml")}
    data["meta"]=np.array(json.dumps(archive,allow_nan=False))
    with dest.open("xb") as fp:
        np.savez_compressed(fp,**data)
    print(dest.name,dest.stat().st_size)


if __name__=="__main__":
    freeze(PACK if len(sys.argv)==1 else Path(sys.argv[1]))
