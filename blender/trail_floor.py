from pathlib import Path
import sys
import numpy as np
import bpy
from mathutils import Vector
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"cad"),str(ROOT/"blender")]
from trail_run import evidence, Walker, read, prepare, lens, View, Course, sha, get, AS_BUILT, U
from feature_stage import field, dump
from types import SimpleNamespace


def survey(job,track):
    file = AS_BUILT/"rev12"/track/"track.json"
    root = AS_BUILT/"rev12"/job
    root.mkdir(exist_ok=False)
    data = get(file)
    sc,assets,parts,rig,pose = read()
    floor = prepare(sc,SimpleNamespace(width=1920,samples=10,mode="fast"))
    floor.hide_render = floor.hide_viewport = True
    pilot = Walker(sc,assets,parts,"offroad")
    rows = data["frames"]
    lip,wall = rows[0]["lip"],rows[0]["wall"]
    land = Course(sc,lip,wall)
    bpy.context.view_layer.update()
    terrain = land.plants[0]
    border = min(v.co[0] for v in land.wall[0].data.vertices)/U
    edge = min(v.co[0] for v in land.edge[1].data.vertices)/U
    size = max(v.co[2] for v in land.edge[1].data.vertices)/U
    if abs(wall-border)>.003 or abs(lip-edge)>.003 or abs(size-data["results"]["curb"]["height_mm"])>.001:
        raise ValueError(("decor",border,wall,edge,lip,size))
    vertices = [(key,objects[0],np.vstack([field(o.data.vertices,"co","f4",3) for o in objects])) for key,objects in pilot.groups.items()]
    hits = []
    gaps = []
    ground = []
    camera = []
    roles = []
    for r in rows:
        i = r["local"]
        x = r["xy"][0]
        pilot.pose(r)
        land.update(r)
        lens(sc,View(**r["view"]))
        result = evidence(sc,pilot,r)
        if abs(terrain.location.x+U*x)>.0001:
            raise ValueError(("floor",i))
        camera.append(result["camera"])
        gaps.append(result["gap"])
        if r["group"]=="field":
            for err,u,v,z in result["tread"]:
                found,p,normal,idx = terrain.ray_cast(Vector((U*(x+u),U*v,5.)),Vector((0.,0.,-1.)))
                gap = z-p.z/U
                if not found or abs(gap)>.16:
                    raise ValueError(("contact",i,idx,gap))
                ground.append(gap)
        if r["clearance"]<180.:
            if land.wall[0].hide_render:
                raise ValueError("obstacle not in view")
            closest = []
            for key,obj,points in vertices:
                mat = np.array(obj.matrix_world,dtype="f4")
                projection = np.einsum("ij,j->i",points,mat[0,:3])
                stop = float(np.max(projection)+mat[0,3])/U
                closest.append((wall-x-stop,key))
            value,group = min(closest,key=lambda t:t[0])
            if value<-.035:
                raise ValueError(("intersects wall",i,group,value))
            hits.append((i,value))
            roles.append(str(group))
        if i%80==0:
            print("lane",i,"contact",max(gaps),flush=True)
    first = min(item[0] for item in hits if item[1]<.035)
    if first!=data["results"]["curb"]["strike_frame"]:
        raise ValueError(("wrong wall impact frame",first,hits[:6]))
    report = dict(track=sha(file),frames=len(gaps),camera_px=max(camera),gap_mm=max(gaps),
                  ground_rays=len(ground),surface_mm=[min(ground),max(ground)],first_hit=first,wall_mm=hits,parts=roles,
                  origins={f.relative_to(ROOT).as_posix():sha(f) for f in [Path(__file__),ROOT/"blender/trail_run.py",ROOT/"blender/trail_ground.py"]})
    dump(root/"survey.json",report)
    print("surface",report["surface_mm"],"wall",first,len(hits),min(h[1] for h in hits),"camera",max(camera),flush=True)


if __name__=="__main__":
    survey(*sys.argv[sys.argv.index("--")+1:])
