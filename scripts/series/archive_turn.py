from __future__ import annotations
import sys,json
from pathlib import Path
import numpy as np
from archive_jump import DATA,ROOT,E,CHECK,read,sha

PACK=DATA/"series/last-turn.npz"
BODIES=("Head_Cowl_Dorsal","Head_Cowl_Ventral","Thigh_Return_Shell_Left","Thigh_Return_Shell_Right")
FILM=ROOT/"deliveries/modules/beni_video1_teardown.mp4"


def capture(dest):
    sys.path[:0]=[str(ROOT/d) for d in ("cad","blender","scripts")]
    sys.path.append(str(E/"deps"))
    import film_brake as fb
    from film_edition import MARK
    import film_screen as fs
    check=read(CHECK/"swing.json")
    review=read(CHECK/"feature_screen.json")
    proof=review["stop"]
    before=fb.approach()
    prior=fb.original("recover",0)
    fixed=fb.motion(fb.poses()["recover",0])
    records=[]
    for shot in (before,prior,fixed):
        assert max(abs(np.array(before["wheel"])-shot["wheel"]))<1.e-7
        assert max(abs(np.array(before["base"])-shot["base"]))<1.e-7
        assert np.cos(np.array(before["spin"])-shot["spin"]).min()>1.-1.e-6
        records.append({k:shot[k] for k in ("view","base","wheel","spin","bottom","contact")})
    assert abs(fs.junction(fixed)-proof["revised_px"])<1.e-7
    try:
        fs.junction(prior)
    except ArithmeticError as exc:
        assert exc.args[0][0]=="wheel jump" and abs(exc.args[0][1]-proof["original_px"])<1.e-7
    else:
        raise ValueError("bad camera passed")
    assert sha(FILM)==review["sha"] and review["frames"]==3108
    table={r["id"]:r for r in read(CHECK.parent/"parts_manifest.json")["parts"]}
    data={}
    sources={}
    for name in BODIES:
        row=table[name]
        prefix=row["prefix"]
        folder=E/row["document"]
        assert check["assembly"][row["document"]]==sha(folder/"assembly.FCStd")
        source=folder/"assembly.npz"
        sources[name]=sha(source)
        with np.load(source) as z:
            data[name]=z[prefix+"v"]
            data[name+"_tri"]=z[prefix+"i"]
    info=dict(sources=sources,poses=records,join=MARK["recover"],film=review["sha"],swing=sha(CHECK/"swing.json"),
        camera=sha(ROOT/"blender/film_brake.py"),reject=sha(ROOT/"scripts/folding_arc.py"))
    data["meta"]=np.array(json.dumps(info,allow_nan=False))
    with dest.open("xb") as f:
        np.savez_compressed(f,**data)
    print(dest.name,dest.stat().st_size,info["join"])


if __name__=="__main__":
    capture(PACK if len(sys.argv)==1 else Path(sys.argv[1]))
