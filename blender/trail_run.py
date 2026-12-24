from pathlib import Path
import argparse
import sys,math
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"cad"),str(ROOT/"blender")]
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from feature_stage import Walker, read, prepare, U, publish, AS_BUILT, sha, get, View, TrackFloor, lens, mix
from trail_ground import Course, lane
import assembly_sources as src


def interpolate(rows,row,dt,shutter):
    if abs(dt)<1.e-6:
        return row
    j = row["local"]+(1 if dt>0. else -1)
    if j not in rows:
        return row
    b = rows[j]
    span = abs(row["spin"][0]-b["spin"][0])
    u = abs(dt)*min(1.,.57/max(span*shutter,1.e-6))
    data = dict(row)
    for k in ("q","wheel","base","spin","bottom","head","xy","contact","yaw","ground"):
        data[k] = ((1.-u)*np.asarray(row[k])+u*np.asarray(b[k])).tolist()
    data["view"] = vars(View(**row["view"]).blend(View(**b["view"]),u))
    return data


def evidence(sc,pilot,row):
    camera = View(**row["view"])
    err = []
    for p in (row["wheel"],row["base"]):
        coord = world_to_camera_view(sc,sc.camera,U*Vector(p))
        err.append(math.dist(camera.project(p),(1920.*coord.x,1080.*(1.-coord.y))))
    if max(err)>.067:
        raise ValueError(("camera",row["local"],err))
    ground = []
    for obj in pilot.steps:
        mat = np.asarray(obj.matrix_world)
        points = (pilot.wheel[obj.name]@mat[:3,:3].T+mat[:3,3])/U
        x = points[:,0]+row["xy"][0]
        if row["tire"]=="standard":
            level = 0.
        elif row["group"]=="field":
            level = lane(x)
        else:
            level = np.where(x>row["lip"],80.,0.)
        distance = points[:,2]-level
        idx = int(np.argmin(distance))
        ground.append([float(distance[idx]),*points[idx].tolist()])
    delta = max(abs(x-y) for x,y in zip(sorted(row["bottom"]),sorted(s[0] for s in ground)))
    if delta>.155:
        raise ValueError(("wheel registration",row["local"],delta,ground,row["bottom"]))
    placement = np.asarray(pilot.base.translation)/U
    if np.linalg.norm(placement-row["base"])>.003:
        raise ValueError(("fold",placement,row["base"]))
    return dict(tread=ground,axis=row["wheel"],base=placement.tolist(),camera=max(err),gap=delta,
                turn=row["head"],road=row["xy"][0],tire=row["tire"],members=len(pilot.members))


def drive(a):
    capture = AS_BUILT/"rev12"/a.track/"track.json"
    data = get(capture)
    rows = data["frames"]
    lookup = {r["local"]:r for r in rows}
    if len(rows)!=len(lookup):
        raise ArithmeticError("clock")
    for k,v in data["inputs"].items():
        if sha(ROOT/k)!=v:
            raise ValueError(("revision",k))
    selection = [lookup[j] for j in a.only] if a.only else rows
    sc,assets,parts,rig,pose = read()
    floor = prepare(sc,a)
    tire = rows[0]["tire"]
    pilot = Walker(sc,assets,parts,tire)
    files = [Path(__file__),capture,ROOT/"blender/product_studio.py",ROOT/"blender/assembly_views.py"]
    if tire=="standard":
        space = TrackFloor(floor,"standard")
        files += [ROOT/"blender/feature_ground.py",AS_BUILT/"web_tool/imprint_Standard.png"]
    else:
        floor.hide_viewport = floor.hide_render = True
        space = Course(sc,rows[0]["lip"],rows[0]["wall"])
        files.append(ROOT/"blender/trail_ground.py")
    if a.shutter>0.:
        sc.render.use_motion_blur = True
        sc.render.motion_blur_shutter = a.shutter
        if hasattr(sc.eevee,"motion_blur_steps"):
            sc.eevee.motion_blur_steps = 1
    def draw(row,dt):
        item = interpolate(lookup,row,dt,a.shutter)
        lens(sc,View(**item["view"]))
        pilot.pose(item)
        if tire=="standard":
            if "flight_range" in item:
                start,end = item["flight_range"]
                detail = dict(item,gap=[start,end,item["spin"][0]+item["xy"][0]/40.],phase=item["spin"][0]+item["xy"][0]/40.)
            else:
                detail = item
            space.trace(detail)
        else:
            space.update(item)
    def check(row):
        draw(row,0.)
        return evidence(sc,pilot,row)
    publish(sc,a,selection,files,draw,check)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("job")
    p.add_argument("track")
    p.add_argument("--width",type=int,default=1920)
    p.add_argument("--samples",type=int,default=10)
    p.add_argument("--mode",default="fast")
    p.add_argument("--shutter",type=float,default=.34)
    p.add_argument("--only",nargs="+",type=int)
    drive(p.parse_args(sys.argv[sys.argv.index("--")+1:]))
