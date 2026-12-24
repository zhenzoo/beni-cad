import hashlib
import json
from pathlib import Path
import sys

import FreeCAD as App
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"cad"))
import leg_shell as leg


def inspect(ok, label):
    if not ok:
        raise ValueError(str(label))


def main(folder):
    target = folder/"thigh.FCStd"
    out = folder/"thigh.npz"
    if target.exists() or out.exists():
        raise FileExistsError(folder)
    catalog = json.loads((ROOT/"web/assets/models/parts_manifest.json").read_text("utf8"))
    parts = {row["id"]:row for row in catalog["parts"]}
    solids = (*leg.plastics(), *leg.hip_cup())
    names = ["Outer_Shell","Return_Shell","Service_Hatch","Service_Screw","Service_Insert",
             "Hip_Shoulder","Hip_Cup","Hip_Inlay","Hip_Dust_Seal"]
    model = App.newDocument("BeniThigh")
    names = ["Thigh_"+s+"_Left" for s in names]
    for name,shape in zip(names,solids,strict=True):
        row = parts[name]
        inspect(shape.isValid() and len(shape.Solids)==row["solid_count"], name)
        ob = model.addObject("Part::Feature",name)
        ob.Label = row["zh_name"]
        ob.Shape = shape
        ob.addProperty("App::PropertyString","SourceId","Beni")
        ob.SourceId = name
    model.recompute()
    model.saveAs(str(target))
    inspect(target.is_file() and target.stat().st_size > 0, "save")
    App.closeDocument(model.Name)
    check = App.openDocument(str(target))
    check.recompute()
    arrays, results = {}, {}
    for index, name in enumerate(names):
        row = parts[name]
        ob = check.getObject(name)
        inspect(ob and ob.SourceId==name and ob.Shape.isValid(),name)
        shape = ob.Shape
        inspect(abs(shape.Volume-row["volume_mm3"]) < .02, (name,shape.Volume,row["volume_mm3"]))
        vertices,faces = shape.tessellate(.065)
        arrays[f"p{index}_v"] = np.array([[v.x,v.y,v.z] for v in vertices],np.float32)
        arrays[f"p{index}_i"] = np.asarray(faces,np.int32)
        inspect(len(faces)>4 and np.isfinite(arrays[f"p{index}_v"]).all(), name)
        results[name] = dict(volume_mm3=shape.Volume, nominal_mm3=row["volume_mm3"], solids=len(shape.Solids),
                             vertices=len(vertices), facets=len(faces), color=row["cmf"]["hex"])
    fixed, cover = (check.getObject(names[i]).Shape for i in (0,2))
    common = fixed.common(cover).Volume
    displaced = cover.copy()
    displaced.translate(App.Vector(3.,0.,0.))
    defect = fixed.common(displaced).Volume
    inspect(abs(common)<1e-5 and defect>1,(common,defect))
    a = leg.draw_hood(leg.START,leg.FRONT,0.,leg.FLASH,.21)
    stages = {"loft":a}
    for wall in (1.35,leg.WALL):
        cut = a.cut(leg.draw_hood(leg.START-.19,leg.FRONT-wall,-wall,leg.FLASH-wall))
        inspect(cut.isValid() and cut.Volume<a.Volume,wall)
        stages[f"wall{round(wall*100)}"] = cut
    inspect(stages["wall135"].Volume<stages["wall155"].Volume, "wall response")
    for name, shape in stages.items():
        points,index = shape.tessellate(.065)
        arrays[name+"_v"] = np.array([[p.x,p.y,p.z] for p in points],np.float32)
        arrays[name+"_i"] = np.asarray(index,np.int32)
    np.savez_compressed(out, **arrays)
    App.closeDocument(check.Name)
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    values = dict(version=App.Version()[:3], order=names, shapes=results, probe_volumes_mm3={k:v.Volume for k,v in stages.items()},
                  interference_mm3=common, displaced_mm3=defect, cad=sha(target), mesh=sha(out))
    (folder/"native.json").write_text(json.dumps(values,ensure_ascii=False,allow_nan=False,indent=1),"utf8")
    print("FreeCAD",len(names),common,defect,values["probe_volumes_mm3"])


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
