import sys
import json
import math
import hashlib
from pathlib import Path
import numpy as np
import cv2
from drive_fit import WORK,ROOT,read
import kinematics as K


def project(part,selected):
    scale=28.
    bias=np.array([112.,49.])
    mask=np.zeros((math.ceil(scale*134.),math.ceil(scale*173.)),np.uint8)
    count=0
    for rec,v,i,_ in read(part):
        if rec["id"] not in selected:
            continue
        count+=1
        x=np.rint((v[:,[0,2]]+bias)*scale).astype(np.int32)
        for q in x[i]:
            cv2.fillConvexPoly(mask,q,1)
    if count!=len(selected):
        raise ValueError((part,count))
    boundary=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]
    if len(boundary)!=1:
        raise ValueError([len(q) for q in boundary])
    return (boundary[0][:,0,:]/scale-bias).astype(np.float32)


def fit(contour,points):
    d=np.array([cv2.pointPolygonTest(contour,tuple(p),True) for p in points])
    return {"mean_abs_projection_mm":float(np.mean(abs(d))),"max_abs_projection_mm":float(max(abs(d))),
            "rms_projection_mm":float(np.sqrt((d*d).mean())),"residuals_mm":d.tolist()}


def paired(job):
    path=WORK/job
    ds=json.loads((WORK/"leg_observation.json").read_text("utf8"))
    meta=json.loads((path/"assembly.json").read_text("utf8"))
    current=json.loads((path/"outer_skin.json").read_text("utf8"))
    if current["assembly"]!=meta["sha256"]:
        raise ValueError("Not verified")
    old=project("pre_leg",["Thigh_Outer_Shell_Left","Thigh_Service_Cover_Left"])
    new=project(job,["Thigh_Outer_Shell_Left","Thigh_Return_Shell_Left","Thigh_Service_Hatch_Left"])
    tests={}
    for name in ("bench","profile"):
        obs=ds[name]
        photo=ROOT/obs["file"]
        if hashlib.sha256(photo.read_bytes()).hexdigest()!=obs["sha256"]:
            raise ValueError(photo)
        pts=np.array(obs["section_xz_mm"])
        tests[name]=dict(prior=fit(old,pts),new=fit(new,pts),landmarks=len(pts),
            file=obs["file"],registration=obs["mm_to_px"],pixels_per_mm=obs["pixels_per_mm"])
        print(name,tests[name]["prior"]["mean_abs_projection_mm"],tests[name]["new"]["mean_abs_projection_mm"],flush=True)
        print(np.round(tests[name]["new"]["residuals_mm"],2),flush=True)
    if tests["bench"]["new"]["mean_abs_projection_mm"]>=tests["bench"]["prior"]["mean_abs_projection_mm"]:
        raise ValueError("Not closer on inspection photo")
    def path_for(raw):
        return cv2.approxPolyDP(raw,.155,True)[:,0,:].round(3).tolist()
    data=dict(reference=ds["bench"]["sha256"],prior=current["prior"],assembly=current["assembly"],tests=tests,
        scope="Distance from hand-labelled visible contour to the projected cover silhouette. Two posed images, scale inferred from 70 mm pivot pitch. Not dimensional metrology.",
        old_outline_xz=path_for(old),new_outline_xz=path_for(new))
    (path/"profile_fit.json").write_text(json.dumps(data,indent=1),encoding="utf8")


if __name__=="__main__":
    paired(sys.argv[1])
