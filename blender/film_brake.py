from dataclasses import replace
from pathlib import Path
import argparse
import hashlib
import math
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"cad"),str(ROOT/"blender")]
from film_paths import DATA,OFFSET,SHOTS,View,original,shift,sources,stage_rows
from shot_design import ease


def approach():
    return original("trail",SHOTS["trail"].frames-1)


def poses():
    stop = approach()
    begin = original("recover",0)
    for axis in ("wheel","base","bottom","contact"):
        if not np.allclose(stop[axis],begin[axis],atol=1.e-6,rtol=0):
            raise ValueError(("rest pose",axis))
    if any(abs(math.remainder(s-t,math.tau))>1.e-6 for s,t in zip(stop["spin"],begin["spin"])):
        raise ValueError("tyre phase")
    v = View(**stop["view"])
    prior = View(**begin["view"])
    dx = v.target[0]-prior.target[0]
    dh = v.height_mm-prior.height_mm
    result = {}
    for i in range(SHOTS["recover"].frames):
        body = original("recover",i)
        cam = View(**body["view"])
        t = 1.-ease(i,-1.,10.)
        cam = replace(shift(cam,(t*dx,0.,0.)),height_mm=cam.height_mm+t*dh)
        result["recover",i] = dict(group="recover",local=i,view=cam.__dict__,mode="road",head=body["head"],alpha=0.)
    return result


def assemble():
    rows = {**stage_rows(),**poses()}
    for row in rows.values():
        if endcap(row):
            row["head"] = motion(row)["head"]
    return rows


def endcap(row):
    return row["group"]=="benchA" and row["mode"]=="road"


def motion(row):
    finish = endcap(row)
    i = SHOTS["recover"].frames-1 if finish else row["local"]
    data = original("recover",i)
    view = View(**row["view"])
    if finish:
        view = shift(view,tuple(-x for x in OFFSET))
    return dict(data,view=view.__dict__)


def render(a):
    from feature_stage import read,prepare,Walker,TrackFloor,publish,lens,interpolate
    sc,assets,parts,rig,base = read()
    obj = prepare(sc,a)
    stop = approach()
    pilot = Walker(sc,assets,parts,stop["tire"])
    floor = TrackFloor(obj,stop["tire"])
    floor.trace(stop)
    def uv(key):
        layer = obj.data.uv_layers[key].data
        b = np.empty(2*len(layer),dtype=np.float32)
        layer.foreach_get("uv",b)
        return b
    origin = tuple(floor.move.default_value)
    tracks = {k:uv(k) for k in ("Grip","Track1","Track-1")}
    if np.max(tracks["Grip"])<.99 or not np.any(tracks["Grip"]==0.):
        raise ValueError("tyre contact")
    signature = hashlib.sha256(b"".join(v.tobytes() for v in tracks.values())).hexdigest()
    rows = list(poses().values())+[r for r in stage_rows().values() if endcap(r)]
    sequence = [motion(r) for r in rows if not endcap(r)]
    if a.shutter>0.:
        sc.render.use_motion_blur = True
        sc.render.motion_blur_shutter = a.shutter
        if hasattr(sc.eevee,"motion_blur_steps"):
            sc.eevee.motion_blur_steps = 1
    def draw(row,dt):
        data = motion(row)
        if not endcap(row) and a.shutter>0.:
            data = interpolate(sequence,data,dt,a.shutter)
        lens(sc,View(**data["view"]))
        pilot.pose(data)
        floor.trace(data)
        floor.move.default_value = origin
        for k,b in tracks.items():
            obj.data.uv_layers[k].data.foreach_set("uv",b)
        obj.data.update()
    def readback(row):
        data = motion(row)
        pilot.pose(data)
        if tuple(floor.move.default_value)!=origin or any(not np.array_equal(uv(k),b) for k,b in tracks.items()):
            raise ValueError("moving imprint")
        return dict(view=row["view"],type=row["mode"],yaw=data["head"],fraction=row["alpha"],
                    imprint=signature,origin=origin,**pilot.readback(data))
    files = [Path(__file__),ROOT/"blender/feature_ground.py",ROOT/"blender/product_studio.py",
             DATA.parent/"web_tool/imprint_OffRoad.png"]
    publish(sc,a,rows,sources()+files,draw,readback)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("--samples",type=int,default=11)
    p.add_argument("--width",type=int,default=1920)
    p.add_argument("--mode",default="fast")
    p.add_argument("--shutter",type=float,default=.085)
    render(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
