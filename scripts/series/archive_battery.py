import json
import zipfile
import xml.etree.ElementTree as ET
import cv2
import numpy as np
from archive_leg import ORIGINAL,ROOT,DATA,sha,read

HISTORY=DATA/"series/battery-study.npz"
BACK="Battery_Pack_Housing"
FOAM="Pack_End_Foam"
TAB="Battery_QuickRelease_Latch"
NOSE="Battery_Pack_Nose"
BAY="Battery_Bay_Housing"
BLADES="Battery_9Pin_Blade_Contacts"
LEAVES="Battery_9Pin_Female_Contacts"
EARLY=(BACK,TAB,"Battery_Power_Button","Battery_SOC_LED_Bars")
PICKS=("Pack_Tap_B1","Pack_Tap_KT")
BRIDGES=("Pack_Bridge_B1","Pack_Bridge_B3","Pack_Bridge_B2")
CASES={0:EARLY,6:(*PICKS,*BRIDGES,FOAM),8:(FOAM,),9:(*PICKS,*BRIDGES,FOAM,NOSE,BAY,BACK,TAB,BLADES,LEAVES,
        "Cell_1_Collar","Conn_Battery_9Pin_Receptacle","Battery_Link_01","Battery_Return_Spring_Left_1")}


def archive():
    info={}
    bits={}
    for n,names in CASES.items():
        src=ORIGINAL/("pack_orig" if n==0 else f"pack{n:02d}")
        meta=read(src/"assembly.json")
        doc=src/"assembly.FCStd"
        assert sha(doc)==meta["sha256"]
        pieces={p["id"]:p for p in meta["parts"]}
        proof={"revision":meta["sha256"],"parts":len(meta["parts"])}
        if n:
            report=read(src/"protection.json")
            assert report["source"]==meta["sha256"]
            proof["protection"]=report
        if n==9:
            for stem in ("fit_outer","fit_inside","fit_contact","lock","dc_timing","schematic"):
                r=read(src/(stem+".json"))
                assert r.get("assembly_sha256",r.get("source"))==meta["sha256"],stem
                proof[stem]=r
            proof["wire"]={k:{"volume_mm3":p["volume_mm3"],"detail":p["detail"]} for k,p in pieces.items()
                           if k.startswith(("Battery_Link_","Pack_Tap_"))}
            proof["spring"]=pieces["Battery_Return_Spring_Left_1"]["detail"]
            proof["face"]=pieces[BACK]["detail"]
        info[str(n)]=proof
        with np.load(src/"assembly.npz") as mesh,zipfile.ZipFile(doc) as z:
            tree=ET.fromstring(z.read("Document.xml"))
            for k in names:
                tag=f"{n}_{k}"
                key=pieces[k]["prefix"]
                for suffix in ("v","i"):
                    bits[tag+"_"+suffix]=mesh[key+suffix]
                if not n:
                    continue
                obj=tree.find('ObjectData/Object[@name="'+k+'"]')
                attr=obj.find('Properties/Property[@name="Placement"]')[0].attrib
                bits[tag+"_placement"]=np.array([float(attr["P"+c]) for c in "xyz"])
                brp=obj.find('Properties/Property[@name="Shape"]')[0].attrib["file"]
                bits[tag+"_solid"]=np.frombuffer(z.read(brp),np.uint8)
    file=ROOT/"reference/official/Ep2-CN.mp4"
    capture=cv2.VideoCapture(str(file))
    capture.set(cv2.CAP_PROP_POS_MSEC,25720)
    ok,frame=capture.read()
    capture.release()
    assert ok and frame.shape[:2]==(1080,1920)
    bits["ep2"]=frame[164:966,625:1297]
    info["video"]={"t":25.72,"digest":sha(file),"crop":[625,164,672,802],"map":672/599}
    bits["meta"]=np.array(json.dumps(info,ensure_ascii=False))
    with HISTORY.open("xb") as fp:
        np.savez_compressed(fp,**bits)
    print(HISTORY.name,HISTORY.stat().st_size)


if __name__=="__main__":
    archive()
