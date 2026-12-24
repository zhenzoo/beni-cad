import json
from pathlib import Path
import sys

import FreeCAD as App
import Part

from coupon import dump, require
from package_shapes import match, signature
from x5_packages import audit_board


def projection(folder,record):
    base=folder/"output"
    board=Part.read(str(base/(folder.name+".step")))
    assembly=Part.read(str(base/(folder.name+"-installed.step")))
    require(board.isValid() and assembly.isValid() and len(board.Solids)==1,"STEP data")
    dim=board.BoundBox
    match([dim.XMin,dim.YMin,dim.ZMin,dim.XMax,dim.YMax],[0.,0.,0.,*record["size_mm"]],"STEP frame")
    thickness=record["mask_mm"]
    layers=record["layers"]
    details=dict(stack=dict(to_mask_mm=thickness,layers=layers),pads=[dict(hole=h) for h in record["bores"]])
    result=audit_board(board,details)
    z=round(result["substrate_mm"]+result["outer_copper_mm"]+.05,6)
    solids=[signature(s) for s in assembly.Solids]
    reference=signature(board.Solids[0])
    require(reference in solids,"substrate missing from installed file")
    solids.remove(reference)
    bodies={}
    for ref,entry in record["packages"].items():
        item=Part.read(str(folder/entry["step"]))
        require(item.isValid() and item.Volume>0 and item.Solids,"package "+ref)
        x,y=entry["anchor"]
        item.translate(App.Vector(x,y,z))
        for s in item.Solids:
            key=signature(s)
            require(key in solids,"placement differs "+ref)
            solids.remove(key)
        b=item.BoundBox
        bodies[ref]=dict(bounds_mm=[round(t,5) for t in [b.XMin,b.YMin,b.XMax,b.YMax]],
                         center_mm=[round(t,5) for t in [(b.XMin+b.XMax)/2,(b.YMin+b.YMax)/2]],
                         z_mm=[round(b.ZMin,5),round(b.ZMax,5)])
    require(not solids,"unidentified bodies")
    result.update(solids=len(assembly.Solids),board_origin_mm=[0.,0.],mount_mm=z,parts=bodies)
    return result


if __name__=="__main__":
    project,inputs,output=map(Path,sys.argv[1:])
    dump(output,projection(project,json.loads(inputs.read_bytes())))
