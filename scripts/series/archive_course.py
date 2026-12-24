from __future__ import annotations
import sys,json
import numpy as np
from archive_jump import ROOT,DATA,E,CHECK,PACK as JUMP,sha,read

PACK=DATA/"series/terrain-fit.npz"
ORIGINAL=E/"assembly02"
BEND="rev12/curb02/"
PARTS=("loops.npz","physical.json","contact03c.npz","sprint02.npz","brake08.npz",BEND+"curb_trace.npz",BEND+"curb_trace.json",BEND+"route.json")


def freeze(dest):
    sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"scripts")]
    sys.path.append(str(E/"deps"))
    import trail_finish as tf
    path=ORIGINAL/"rev12"
    film=read(CHECK/"film_program.json")["story"]["07-motion"]
    q,=[p for p in path.glob("*/survey.json") if sha(p)==film["survey"]]
    survey=read(q)
    track,=[p for p in path.glob("*/track.json") if sha(p)==survey["track"]]
    prior=read(track)
    assert len(prior["frames"])==survey["frames"]==458 and prior["trial"]=="curb02"
    expect={name.replace(chr(92),"/"):signature for name,signature in prior["inputs"].items()}
    with np.load(JUMP) as z:
        model=json.loads(str(z["meta"]))["model"]
    assert sha(ORIGINAL/"pieces.json")==model==expect[(ORIGINAL/"pieces.json").relative_to(ROOT).as_posix()]
    for key in ("scripts/trail_survey.py","scripts/trail_contact.py","scripts/trail_drive.py","cad/rig_motion.py",
            "cad/kinematics.py","scripts/contact_hulls.py","web/assets/models/parts_manifest.json"):
        assert sha(ROOT/key)==expect[key],key
    assert len(expect["scripts/trail_finish.py"])==64
    info={"model":model,"transfer":survey["track"],"survey":film["survey"],"curve":{}}
    history=read(ORIGINAL/"trajectories.json")
    assert history["geometry"]==model
    payload={}
    for k in PARTS:
        src=ORIGINAL/k
        name=src.relative_to(ROOT).as_posix()
        found=sha(src)
        if k=="sprint02.npz":
            assert found==history["files"]["sprint02"]
        elif k!="brake08.npz":
            assert found==expect[name],k
        info["curve"][k]=found
        payload[k]=np.frombuffer(src.read_bytes(),np.uint8)
    for tag in ("sprint02","brake08"):
        label=read(ORIGINAL/(tag+".json"))
        assert label["source"]==model and label["tire"]=="standard"
        info[tag]=label
    assert info["brake08"]["continuation"]=="sprint02"
    road=ORIGINAL/"feature/road.json"
    assert sha(road)==expect[road.relative_to(ROOT).as_posix()]
    info["road"]={k:{"sequence":read(road)["shots"][k]["sequence"][:1]} for k in ("trail","recover")}
    tyre=film["curb"]["tread_meshes"]
    for side,(tread,source) in tf.rubber().items():
        assert sha(source)==tyre[source.relative_to(ROOT).as_posix()]
        payload["tread"+str(side)]=np.unique(tread,axis=0)
    info["rubber"]=tyre
    rows=prior["frames"]
    for key in ("q","outer","bottom","clearance","speed","wheel","contact"):
        payload["history_"+key]=np.array([r[key] for r in rows])
    live=np.array([[i,rows[i]["ground"],rows[i]["wheel"][2],rows[i]["cog"][2],rows[i]["rigid"][2]] for i in range(120,207)])
    assert np.allclose(live,film["heights_mm"],rtol=0,atol=1e-8)
    assert all(abs(prior["results"]["curb"][k]-v)<.000001 for k,v in film["curb"].items() if type(v) in (int,float))
    info["original_n"]=len(rows)
    payload["meta"]=np.array(json.dumps(info,allow_nan=False))
    with dest.open("xb") as f:
        np.savez_compressed(f,**payload)
    print(track.name,info["original_n"],dest.name,dest.stat().st_size)


if __name__=="__main__":
    freeze(PACK if len(sys.argv)==1 else __import__("pathlib").Path(sys.argv[1]))
