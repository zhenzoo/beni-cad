from pathlib import Path
import sys
from trail_drive import *
from trail_contact import active, pieces, groups
from trail_finish import movie, obstacle, reject, HIT, FIRST, LAST, HOME, REST


def test(road,rows):
    camera = []
    for a,b in zip(rows,rows[1:]):
        v,w = View(**a["view"]),View(**b["view"])
        az = abs((v.az-math.degrees(a["yaw"]))-(w.az-math.degrees(b["yaw"])))
        pitch = abs(v.elevation-w.elevation)
        rate = max(v.height_mm/w.height_mm,w.height_mm/v.height_mm)
        camera.append([az,pitch,rate])
        if az>6.7 or pitch>5. or rate>1.122:
            raise ArithmeticError(("camera",b["local"],az,pitch,rate))
    if road=="drive":
        first = rows[0]
        lead = original()[START]
        if np.linalg.norm(np.subtract(first["wheel"],lead["wheel"]))>.5:
            raise ArithmeticError("entry")
        end = point("pinch_0000")[0]
        if abs(rows[-1]["view"]["height_mm"]-end.height_mm)>.01:
            raise ValueError("service alignment")
        for key in ["eco05_trace","take20_trace"]:
            drops = [i for i,r in enumerate(rows) if r["source"]==key and r["air"]]
            for r in rows:
                if r["source"]==key:
                    r["flight_range"] = [rows[drops[0]]["xy"][0],rows[drops[-1]]["xy"][0]]
    if road=="field":
        for r in rows:
            v = View(**r["view"])
            if v.camera()[0][0]+r["xy"][0]>=r["wall"]:
                raise ValueError(("wall hides subject",r["local"]))
        before = point("swap_0067")
        first = rows[0]
        if abs(first["view"]["height_mm"]-before[0].height_mm)>.001 or abs(first["spin"][0]-before[1])>.001:
            raise ValueError("swap alignment")
    return np.array(camera).max(axis=0)


def write(job,stage,trial=None):
    dst = REV/job
    dst.mkdir(exist_ok=False)
    results = dict(mass=verify_mass())
    deps = [Path(__file__), A/"pieces.json",A/"physical.json",A/"loops.npz",ORIGINAL,ORIGIN,ROAD,ROOT/"cad/beni_assembly.FCStd",
            ROOT/"web/assets/models/parts_manifest.json",A/"studio04/assembly.blend",
            *[ROOT/"scripts"/(k+".py") for k in ("trail_drive","trail_survey","trail_contact","contact_hulls")],
            *[ROOT/"cad"/(k+".py") for k in ("rig_motion","assembly_sources","kinematics","camera_relay")]]
    if stage=="drive":
        rows = drive()
        for k in sorted({r["source"] for r in rows}):
            deps += [A/(k+".npz"),A/(k+".json")]
        results.update(camera=test(stage,rows))
    elif stage=="field":
        rows = movie(trial)
        ride = rows[:N+1]
        results.update(lawn=audit(ride),curb=obstacle(rows),negative=reject(rows))
        changed = [dict(r,cog=[0.,0.,110.]) for r in ride]
        if all(a["cog"]==b["cog"] for a,b in zip(changed,ride)):
            raise ArithmeticError("injection")
        try:
            audit(changed)
        except ArithmeticError as e:
            if str(e)!="invalid mass trace":
                raise
            results["negative"].append("stationary")
        else:
            raise ValueError("invalid stationary line")
        results.update(camera=test(stage,rows))
        deps += [A/"contact03c.npz",A/"contact03c.json",ROOT/"scripts/trail_finish.py",
                 *[REV/trial/k for k in ("route.json","curb_trace.npz","curb_trace.json")]]
    else:
        raise ValueError(stage)
    files = {str(k.relative_to(ROOT)):sha(k) for k in deps}
    dump(dst/"track.json",dict(trial=trial,kind=stage,results=results,frames=rows,inputs=files))
    print(stage,len(rows),results,flush=True)


if __name__=="__main__":
    write(*sys.argv[1:])
