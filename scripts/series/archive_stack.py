import json
from pathlib import Path
import sys
import numpy as np
from archive_leg import ROOT,DATA,ORIGINAL,read,sha

HISTORY=DATA/"series/stack-fit.npz"
BOARDS=ROOT/"cad/mfg_parts/head"
SHEETS=ROOT/"web/assets/models/checks"
NAMES=("CPU","ISP","Sensor","UWB","EyeL","EyeR","Mic1","Mic2","Mic3")


def freeze(dest):
    sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"cad")]
    from evb_survey import reference
    base=ORIGINAL/"head01"
    info={"tune":read(base/"tuning_trials.json"),"thermal":read(base/"interfaces.json")["thermal"],
          "static":read(base/"binding.json")["static_clearance_mm"],"ref":{},"models":{},"cards":{},
          "controls":read(base/"proof_trial.json")["controls"]}
    for k,data in read(base/"reference_backside.json").items():
        path=ROOT/"reference/official"/data["file"]
        rows=reference(path)
        assert rows==data["rows"]
        info["ref"][k]=dict(file=data["file"],sha256=sha(path),rows=rows)
        print(k,len(rows),data["ram"],flush=True)
    summaries=read(base/"process_report.json")
    bits={}
    for job in ("die04","die05"):
        folder=ORIGINAL/job
        index=read(folder/"assembly.json")
        assert sha(folder/"assembly.FCStd")==index["sha256"]
        info["models"][job]=index["sha256"]
        for key,row in index["pcbs"]["boards"].items():
            k=key.split("_")[1]
            b=BOARDS/(k+".json")
            assert row["digest"]==sha(b)==summaries[k]["sha256"]
            info["cards"][k]={**row,"solder":summaries[k]["contacts"],"logical":summaries[k]["interface_count"]}
    assert set(info["cards"])==set(NAMES)
    for k in ("Sensor",):
        s=read(base/"laminate"/(k+".json"))
        assert s["source_sha256"]==info["cards"][k]["digest"]
        info["layer"]=s
        with np.load(base/"laminate"/(k+".npz")) as src:
            for n in src.files:
                bits[n]=src[n]
    bits["meta"]=np.array(json.dumps(info,ensure_ascii=False))
    with dest.open("xb") as p:
        np.savez_compressed(p,**bits)
    print(dest.name,dest.stat().st_size)


if __name__=="__main__":
    freeze(Path(sys.argv[1]) if len(sys.argv)>1 else HISTORY)
