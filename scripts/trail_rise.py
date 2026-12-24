import sys
from pathlib import Path
import numpy as np
from trail_drive import ORIGINAL,REV,ROOT,pose,vehicle,original,sha,dump,get

BEGIN = 35
END = 48


def take():
    rows = []
    for j in range(BEGIN,END):
        src = original()[j]
        q = np.array(src["q"])
        q[0] -= original()[END]["q"][0]
        row = vehicle(q,src["speed"],"rise",j,offroad=False)
        for k in ("wheel","bottom","head","yaw","spin","view"):
            row[k] = src[k]
        row["base"] = pose(row)[0][:3,3].tolist()
        del row["cog"]
        rows.append(row)
    return rows


def build(job):
    folder = REV/job
    folder.mkdir()
    sources = [ORIGINAL,Path(__file__),ROOT/"scripts/trail_survey.py",ROOT/"scripts/trail_drive.py"]
    dump(folder/"track.json",dict(kind="rise",frames=take(),inputs={str(f.relative_to(ROOT)):sha(f) for f in sources}))


if __name__=="__main__":
    build(sys.argv[1])
