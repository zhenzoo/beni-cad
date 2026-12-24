import json
import sys
from pathlib import Path
import numpy as np
from archive_leg import ORIGINAL,ROOT,DATA,sha,read

HISTORY=DATA/"series/frame-fit.npz"
BELTS=[k+"_"+s for s in ("Left","Right") for k in ("Hip_Timing_Belt","Hip_Crown","Hip_Journal","Hip_Driven_Pulley")]
SKIN=("bridge","optics","tray","RibBlock","inner","guide")
CAP=("flap","puck","USB_Rim")
RAILS=("Rail","gold_brass","RibBlock","guide","Plate_Profile","screw","Sleeve")
ELECTRIC=("C7","C8","U1","T1","U3","Q1","C10","C20","C4","C5")


def freeze(dest):
    sys.path.insert(0,str(ROOT/"scripts"))
    from candidate_mesh import read_module,App
    from bay_pose import closer
    from torso_reference import SIDE_IMAGE,SIDE_REFERENCE,REAR_REFERENCE
    details={}
    bits={}
    for k,path in {"pose":"body01/bay_pose","photo":"body01/registration","surface":"body06/surface_proof",
                   "service":"body08/protection","pairs":"body08/clash",**{f"wire{i}":f"wire{i:02}/sample" for i in range(2,7)}}.items():
        details[k]=read(ORIGINAL/(path+".json"))
    details["docs"]={}
    for name in ("flex02","body06","body08","body10","pack09"):
        p=ORIGINAL/name
        doc=read(p/"assembly.json")["sha256"]
        assert doc==sha(p/"assembly.FCStd")
        details["docs"][name]=doc
    assert details["pose"]["inputs"]==[details["docs"]["pack09"],details["docs"]["flex02"]]
    assert details["service"]["model"]==details["docs"]["body08"]
    doc,_=read_module("flex02")
    try:
        for n in BELTS:
            bits[n]=np.frombuffer(closer(doc,n).exportBrepToString().encode("ascii"),np.uint8)
    finally:
        App.closeDocument(doc.Name)
    def take(src,names,alias):
        for n in names:
            f=ORIGINAL/src/(n+".brep")
            bits[alias+n]=np.frombuffer(f.read_bytes(),np.uint8)
    take("body06",["optics"],"early_")
    take("body08",SKIN+CAP,"service_")
    take("body10",RAILS,"plate_")
    take("plate01",[n for n in ELECTRIC if (ORIGINAL/"plate01"/(n+".brep")).is_file()],"part_")
    for n in [2,3,6]:
        take(f"wire{n:02}",details[f"wire{n}"]["ns"].keys(),f"bundle{n}_")
    for n in ("tray","screw","Plate_Profile"):
        ref=ORIGINAL/"body06"/(n+".brep")
        assert details["surface"]["hardware"]["source_hash"][ref.name]==sha(ref)
    details["images"]={}
    for name,f in [("rear",ROOT/REAR_REFERENCE),("side",ROOT/SIDE_IMAGE)]:
        details["images"][name]=sha(f)
        bits["image_"+name]=np.frombuffer(f.read_bytes(),np.uint8)
    details["photo"]["source"][0]=SIDE_REFERENCE
    details["photo"]["source_scale"][0]=Path(SIDE_IMAGE).stem
    details["photo"]["side_sha256"]=details["images"]["side"]
    assert details["images"]["rear"]==details["photo"]["rear_sha256"]
    bits["meta"]=np.array(json.dumps(details,ensure_ascii=False))
    with dest.open("xb") as fp:
        np.savez_compressed(fp,**bits)
    print(dest.name,dest.stat().st_size)


if __name__=="__main__":
    freeze(Path(sys.argv[1]) if len(sys.argv)>1 else HISTORY)
