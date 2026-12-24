from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from running_studio import *
def display(folder):
    book=src.get(TAPE/"timeline.json")
    panels=src.get(TAPE/"panel.json")
    if panels["director"]!=src.sha(TAPE/"timeline.json"):raise ValueError("stale")
    sc,floor=setup(1600,26,-11.)
    group=build(sc,filter=on_camera,compact=True)
    surface=Surface(floor,book)
    energy={obj:obj.location.copy() for obj in sc.objects if obj.type=="LIGHT"}
    directory=TAPE/folder
    directory.mkdir(exist_ok=True)
    for tag,nel in panels["frames"].items():
        f=int(tag)
        row=nel["motion"]
        if row!={**book["rows"][f],"view":row["view"]}:raise ValueError(f)
        pose(sc,group,row)
        surface.trace(row)
        for o,p in energy.items():o.location=p+Vector((0.,0.,max(0.,min(row["bottom"]))*U*.83))
        path=directory/f"{f:04}.png"
        sc.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        src.dump(path.with_suffix(".json"),dict(**nel,sha256=src.sha(path)))
if __name__=="__main__":display(sys.argv[-1])
