from zipfile import ZipFile
import json,sys
from pathlib import Path
import numpy as np
from archive_senses import E,HISTORY,CHECK,DATA,sha,read,CAP

EAR=DATA/"series/ear-fit.npz"


def freeze(dest):
    source=E/"ears02"
    desc=read(source/"assembly.json")
    openings=read(source/"aperture.json")
    assert openings["units"][0]==read(DATA/"microphone.json")
    assert sha(source/"assembly.FCStd")==desc["sha256"]==openings["sha"]["ears02"]
    cap=E/"iris01/assembly.FCStd"
    required=read(CHECK/"rays.json")["hashes"]["iris01"]
    assert sha(cap)==required
    packet={}
    with ZipFile(cap) as z:
        packet["iris01"]=np.frombuffer(z.read(CAP+".Shape.brp"),np.uint8)
    info={"archive":sha(HISTORY),"revision":required,"source":desc["sha256"],"microphone":sha(DATA/"microphone.json"),"parts":[]}
    with np.load(source/"assembly.npz") as items:
        for p in desc["parts"]:
            k=p["id"]
            if not k.startswith("Head_Mic1_"):
                continue
            info["parts"].append(k)
            for suffix in ("v","i"):
                packet[k+suffix]=items[p["prefix"]+suffix]
    z=packet["Head_Mic1_Screenv"][:,2]
    assert abs((z.min()+z.max())*.5-openings["units"][0]["film_mm"])<.03
    packet["meta"]=np.array(json.dumps(info))
    with dest.open("xb") as f:
        np.savez_compressed(f,**packet)
    print(info,dest.stat().st_size,flush=True)


if __name__=="__main__":
    freeze(Path(sys.argv[1]) if len(sys.argv)>1 else EAR)
