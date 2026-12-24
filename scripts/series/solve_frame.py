from pathlib import Path
import sys
import json
import numpy as np
import FreeCAD as App
import Part
from archive_leg import DATA,ROOT,sha
from archive_frame import HISTORY,SKIN,CAP,BELTS
from solve_leg import restore

sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"scripts")]
from datum_board import PDB_X,PDB_PIN_YZ,rear_laminate
from torso_reference import shift
from torso_barrier import plugged
from body_feed import channel,spine,harness,OUTSIDE
V=App.Vector


def run(dest):
    data=np.load(HISTORY)
    meta=json.loads(str(data["meta"]))
    pack=DATA/"series/battery-study.npz"
    orig=np.load(pack)
    result=dict(frame=sha(HISTORY),battery=sha(pack),freecad=App.Version()[:3])
    assert json.loads(str(orig["meta"]))["9"]["revision"]==meta["docs"]["pack09"]
    out={}
    def get(code):
        shape=Part.Shape()
        shape.importBrepFromString(bytes(data[code]).decode("ascii"))
        assert shape.isValid() and len(shape.Solids)>0,code
        return shape
    def mesh(name,shape):
        pts,faces=shape.tessellate(.028)
        assert len(faces)>0,name
        out[name+"_v"]=np.asarray([tuple(v) for v in pts],np.float32)
        out[name+"_i"]=np.asarray(faces,np.int32)
    def move(shape,x,y,z):
        m=shape.copy()
        m.translate(V(x,y,z))
        return m
    def overlap(x,y,label=None):
        if not x.BoundBox.intersect(y.BoundBox):
            return 0.
        part=x.common(y)
        if not part.Solids:
            return 0.
        if label:
            mesh(label,part)
        return abs(part.Volume)
    board=rear_laminate()
    mesh("board",board)
    old=move(board,-29.83-PDB_X,0.,0.)
    forward=move(board,9.86,0.,0.)
    travel=shift()
    assert np.allclose(travel,meta["pose"]["delta"])
    bay=restore(orig,"9_Battery_Bay_Housing")
    nose=restore(orig,"9_Battery_Pack_Nose")
    blades=restore(orig,"9_Battery_9Pin_Blade_Contacts")
    newbay=move(bay,*travel)
    mesh("bay",newbay)
    mesh("nose",move(nose,*travel))
    body=Part.makeCompound([get(k) for k in BELTS])
    mesh("drive",body)
    fitted=move(blades,*travel)
    mesh("blade",fitted)
    centered=[min(np.hypot(s.CenterOfMass.y-y,s.CenterOfMass.z-z) for s in fitted.Solids) for y,z in PDB_PIN_YZ]
    assert max(centered)<1.e-5 and len(fitted.Solids)==9
    result["pin_max_mm"]=max(centered)
    v=dict(dock_before=overlap(old,bay,"x_bay"),inside_before=overlap(old,nose,"x_nose"),
           move_board_only=overlap(forward,body,"x_hip"),new_bay=overlap(board,newbay),
           new_drive=overlap(board,body),bay_drive=overlap(newbay,body),new_nose=overlap(board,move(nose,*travel)))
    print(v,flush=True)
    for name,n in v.items():
        if name!="new_nose":
            assert abs(n-meta["pose"]["volumes_mm3"][name])<.001
    assert max(v[k] for k in ("new_bay","new_drive","bay_drive","new_nose"))<.00001
    result["hits"]=v
    gauge=plugged()
    mesh("plug",gauge)
    shell=get("early_optics")
    mesh("early",shell)
    skin={n:get("service_"+n) for n in SKIN}
    cover=Part.makeCompound([get("service_"+n) for n in CAP])
    mesh("front",skin["optics"])
    mesh("cap",cover)
    val=overlap(gauge,shell,"x_plug")
    assert abs(val-meta["service"]["usb_handle"]["before_mm3"])<.0001
    result["open"]=val
    depths=list(np.linspace(55.,0.,23))
    sweep=[]
    for d in depths:
        probe=move(gauge,-d,0.,0.)
        sweep.append([d,overlap(probe,shell),overlap(probe,skin["optics"])])
    result["insertion"]=sweep
    assert max(q[2] for q in sweep)<1.e-6
    assert max(overlap(gauge,f) for f in skin.values())<1.e-6
    path=[]
    for j in meta["service"]["cover"]:
        lid=move(cover,j["x"],0.,j["z"])
        top=max(overlap(lid,f) for f in skin.values())
        assert top<1.e-6
        path.append([j["z"],j["x"],top])
    assert overlap(move(cover,-1.,0.,13.),gauge)<1.e-6
    result["cover"]=path
    print("service",val,len(sweep),len(path),flush=True)
    bare=get("plate_Plate_Profile")
    slotted=channel(bare.copy())
    mesh("plate",bare)
    mesh("slot",slotted)
    mesh("part",get("part_C8"))
    result["slot_removed_mm3"]=bare.Volume-slotted.Volume
    assert result["slot_removed_mm3"]>0.
    result["replay"]=[]
    for err in meta["wire2"]["errors"]:
        if isinstance(err,dict):
            n=err["pair"][0]
            x=get("bundle2_"+n)
            v0=overlap(x,bare,"x_"+n)
            v1=overlap(get("bundle6_"+n),slotted)
            print(n,v0,err["mm3"],v1,flush=True)
            assert abs(v0-err["mm3"])<.0001 and v1<.00001
            result["replay"].append([n,v0,v1])
    n="R-HIP_VM"
    before=overlap(get("bundle3_"+n),get("part_C8"),"x_C8")
    after=overlap(get("bundle6_"+n),get("part_C8"))
    assert abs(before-meta["wire3"]["errors"][0]["mm3"])<.00001 and after<.00001
    result["component"]=[before,after]
    mesh("wire3_"+n,get("bundle3_"+n))
    for rev in [2,6]:
        for name,detail in meta[f"wire{rev}"]["ns"].items():
            token=f"wire{rev}_"+name
            mesh(token,get(f"bundle{rev}_"+name))
            curve,r=spine(detail["path"],2.53)
            assert abs(curve.Length-detail["length"])<.001
            out[token+"_path"]=np.asarray([tuple(p) for p in curve.discretize(Deflection=.007)])
    for (k,role),pts in harness().items():
        q=meta["wire6"]["ns"][k+"_"+role]
        assert np.allclose(q["path"],pts) and abs(q["radius"]-OUTSIDE[role])<.0001
    out["summary"]=np.array(json.dumps(result))
    with dest.open("xb") as fp:
        np.savez_compressed(fp,**out)
    print(dest.name,dest.stat().st_size,flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]))
