import json
import sys

import FreeCAD
import Part


def extract(path):
    shape = Part.read(path)
    solids = []
    for obj in shape.Solids:
        box = obj.BoundBox
        rings = []
        for face in obj.Faces:
            surf = face.Surface
            if not isinstance(surf, Part.Cylinder):
                continue
            rings.append([surf.Center.x, surf.Center.y, 2*surf.Radius, abs(surf.Axis.z), face.BoundBox.ZLength])
        solids.append(dict(valid=obj.isValid(), size=[box.XLength, box.YLength, box.ZLength],
                           origin=[box.XMin, box.YMin, box.ZMin], volume=obj.Volume, rings=rings))
    return dict(backend=".".join(FreeCAD.Version()[:3]), valid=shape.isValid(), solids=solids)


if __name__ == "__main__":
    print("JF27=" + json.dumps(extract(sys.argv[1]), allow_nan=False))
