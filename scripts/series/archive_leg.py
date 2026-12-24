from pathlib import Path
import hashlib
import json
import xml.etree.ElementTree as ET
import zipfile
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"reference/engineering"
sys.path.insert(0,str(ROOT/"cad"))
from engineering_paths import archive as archive_root
ORIGINAL=archive_root()
PARTS=("Outer_Shell","Return_Shell","Service_Hatch","Hip_Cup","Carrier")
EXTRA=("Knee_Hollow_Spindle_Left","Knee_Shaft_Clips_Left","Knee_Drive_Crank_Left")
CARRIER="Thigh_Carrier_Left"
SHELL="Thigh_Outer_Shell_Left"


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()


def read(p):
    return json.loads(p.read_text("utf8"))


def pack(dest):
    calibration=read(DATA/"profile.json")
    content={}
    archive={}
    for i,job in enumerate(["pre_leg","leg01","leg02","leg03","leg04","leg05"]):
        disk=ORIGINAL/job
        manifest=read(disk/"assembly.json")
        if i in (0,5):
            body=calibration["sources"]["prior" if not i else "new"]
            assert body["geometry"]==manifest["sha256"]
        byid={r["id"]:r for r in manifest["parts"]}
        keys=calibration["sources"]["prior"]["parts"] if not i else ["Thigh_"+v+"_Left" for v in PARTS]
        if i in (1,2):
            keys.extend(EXTRA)
        record=dict(source=job,cad=manifest["sha256"],mesh=sha(disk/"assembly.npz"),ids=keys)
        with np.load(disk/"assembly.npz") as geometry:
            for k in keys:
                pos=byid[k]["prefix"]
                for ext in ("v","i"):
                    content[f"{i}_{k}_{ext}"]=geometry[pos+ext]
        if i:
            cad=disk/"assembly.FCStd"
            record["fcstd"]=sha(cad)
            with zipfile.ZipFile(cad) as packet:
                doc=ET.fromstring(packet.read("Document.xml"))
                for k in ([SHELL,*EXTRA] if i<=2 else [SHELL,CARRIER]):
                    obj=doc.find('ObjectData/Object[@name="'+k+'"]')
                    placement=obj.find('Properties/Property[@name="Placement"]/PropertyPlacement')
                    if placement is None:
                        placement=obj.find('Properties/Property[@name="Placement"]')[0]
                    origin=[float(placement.attrib["P"+axis]) for axis in "xyz"]
                    assert np.allclose(origin,(0.,-48. if k in EXTRA[:2] else 0.,0.))
                    content[f"{i}_{k}_placement"]=np.array(origin)
                    assert abs(float(placement.attrib["Q3"])-1.)<1.e-8
                    brp=obj.find('Properties/Property[@name="Shape"]')[0].attrib["file"]
                    content[f"{i}_{k}_solid"]=np.frombuffer(packet.read(brp),np.uint8)
            scan=read(disk/"intersections.json")["drive"]
            record["broad_phase"]=dict(pairs=scan["pairs"],mesh_hits=len(scan["hits"]),unknown=len(scan["unknown"]))
            record["left_suspects"]=[v[:3] for v in scan["hits"] if SHELL in v]
            if (disk/"exact.json").is_file():
                check=read(disk/"exact.json")
                assert check["hash"]==manifest["sha256"] and not check["unresolved"]
                record["confirmed"]=check["overlaps"]
                record["exact_count"]=len(check["actual"])
            if (disk/"outer_skin.json").is_file():
                skin=read(disk/"outer_skin.json")
                record["dims_mm"]=skin["thigh_bounds_mm"]
                record["prior_mm"]=skin["original_thigh_bounds_mm"]
        archive[str(i)]=record
    assert len(archive["4"]["confirmed"])==2 and not archive["5"]["confirmed"]
    content["index"]=np.array(json.dumps(archive,ensure_ascii=False))
    dest.parent.mkdir(exist_ok=True,parents=True)
    with dest.open("wb") as stream:
        np.savez_compressed(stream,**content)
    print(dest.name,dest.stat().st_size,len(content),sha(dest))


if __name__=="__main__":
    pack(DATA/"series/leg-history.npz")
