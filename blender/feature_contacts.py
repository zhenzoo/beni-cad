from pathlib import Path
import sys,argparse
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"cad"),str(ROOT/"blender")]
import feature_stage as stage
import bpy,numpy as np
def dry(a):
    doc=stage.get(stage.DATA/"road.json")
    book={}
    sc,assets,parts,rig,pose=stage.read()
    floor=stage.prepare(sc,a)
    tested={}
    for tire in ("standard","offroad"):
        pilot=stage.Walker(sc,assets,parts,tire)
        if tire=="standard":track=stage.TrackFloor(floor,tire)
        print("tyre",tire,len(pilot.members),flush=True)
        keys=[k for k,x in doc["shots"].items() if x["sequence"][0]["tire"]==tire]
        for name in keys:
            data=doc["shots"][name]["sequence"]
            sample=[]
            for j,frame in enumerate(data):
                pilot.pose(frame)
                c=pilot.readback(frame)
                expected=np.asarray(frame["base"])
                err=float(np.max(np.abs(c["root_mm"]-expected)))
                if err>.001:raise ValueError((frame["group"],j,err))
                if j%17==0:
                    track.trace(frame)
                    stage.lens(sc,stage.View(**frame["view"]))
                    sc.view_layers[0].update()
                    y=pilot.readback(frame)
                    gap=abs(y["residual"]-c["residual"])
                    if gap>.0005:raise ValueError(("depsgraph",name,j,gap))
                sample.append(c)
            book[name]=sample
            print(name,len(sample),max(abs(r["residual"]) for r in sample),flush=True)
        tested[tire]=len(pilot.members)
    if not book or min(tested.values())<200:raise ValueError(tested)
    stage.dump(stage.DATA/"tire_vertices.json",dict(geometry=stage.sha(stage.MODEL),sequence=stage.sha(stage.DATA/"road.json"),test=stage.sha(Path(__file__)),poses=book))
if __name__=="__main__":
    p=argparse.Namespace(samples=12,mode="fast",width=1920)
    dry(p)
