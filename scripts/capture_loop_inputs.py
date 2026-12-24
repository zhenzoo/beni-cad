from pathlib import Path
from xml.etree import ElementTree as ET
import argparse
import hashlib
import json
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cad"))
import engineering_paths as ep
WORK = ep.archive()
CHECKS = ROOT / "web/assets/models/checks"
sys.path.insert(1, str(WORK / "deps"))


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def read(file):
    return json.loads(file.read_text(encoding="utf-8"))


def save(file, data):
    file.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=1) + "\n", encoding="utf8", newline="\n")


def require(cond, label):
    if not cond:
        raise ValueError(label)


def capture(out):
    from drive_limits import hardware, OPEN, PROPS
    from hood_projection import project
    from leg_calibration import torque_law, MODEL
    from kinematics import KNEE_LIMITS, STAND_KNEE
    import installed_fv

    out.mkdir(parents=True, exist_ok=False)
    sources = {}
    def pin(p):
        sources[ep.stored(p)] = sha(p)
        return p

    def record(job, name):
        return read(pin(WORK / job / (name + ".json")))

    def dup(src, name, expected):
        require(sha(pin(src)) == expected, name)
        (out / name).write_bytes(src.read_bytes())

    def part_table(job):
        d = record(job, "assembly")
        return d["sha256"], {p["id"]: p for p in d["parts"]}

    manifest = read(pin(CHECKS.parent / "parts_manifest.json"))
    parts = {r["id"]: r for r in manifest["parts"]}
    obs = read(pin(WORK / "leg_observation.json"))
    names = ("bench", "profile")
    for k in names:
        photo = ROOT / obs[k]["file"].replace("\\", "/")
        require(sha(pin(photo)) == obs[k]["sha256"], k)
    dup(ROOT / obs["bench"]["file"].replace("\\", "/"), "td_055.jpg", obs["bench"]["sha256"])
    require(sha(ROOT / "docs/assets/beni-evidence/profile.jpg") == obs["profile"]["sha256"], "profile")
    masks = {}
    versions = {}
    for tag, job, ids in [
        ("prior", "pre_leg", ["Thigh_Outer_Shell_Left", "Thigh_Service_Cover_Left", "Thigh_Fairing_Left"]),
        ("new", "leg05", ["Thigh_Outer_Shell_Left", "Thigh_Return_Shell_Left", "Thigh_Service_Hatch_Left", "Thigh_Hip_Cup_Left"])
    ]:
        pin(WORK / job / "assembly.npz")
        meta = record(job, "assembly")
        versions[tag] = {"job": job, "parts": ids, "geometry": meta.get("sha256")}
        masks[tag] = project(job, ids)
        masks[tag + "_shell"] = project(job, ids[:-1])
    save(out / "profile.json", {"sources": versions, **{k: {a:v for a,v in obs[k].items() if a != "file"} for k in names}})
    angles = np.sort(np.r_[np.linspace(*KNEE_LIMITS, 1001), 1., STAND_KNEE])
    pin(MODEL)
    np.savez_compressed(out / "geometry.npz", **masks, angles=angles, torque=torque_law()(angles))
    seats = record("seat01", "clamp")
    seat_revision, rows = part_table("seat01")
    for key in seats["screws"]:
        u = "Fastener_" + key
        require(parts[u]["revision"] == seat_revision and rows[u]["valid"], u)
    save(out / "supports.json", {"old": record("body08", "protection")["neck"],
          "current": seats["screws"], "revision": seat_revision, "short": seats["shorter"]["issues"]})
    board = read(pin(CHECKS / "board_register.json"))
    table = {}
    for key, p in parts.items():
        if key.startswith("Head_Flex_") and key.endswith("_Lanes"):
            job = p["document"]
            if job not in table:
                table[job] = part_table(job)
            version, index = table[job]
            require(version == p["revision"], key)
    lanes = {}
    for version, index in table.values():
        for key, row in index.items():
            if key.startswith("Head_Flex_") and key.endswith("_Lanes"):
                lanes[key] = {k:v for k,v in row["detail"].items() if k in ("order", "circuit_count")}
    byid = {k:(p["document"], dict(p,detail=lanes.get(k,{}))) for k,p in parts.items()}
    mech = installed_fv.mechanics_test(byid,board["boards"])
    require(len(mech["paths"]) == 18, "mechanical paths")
    cards, hashes = installed_fv.read()
    joins, _ = installed_fv.netcheck(installed_fv.terminals(cards))
    copper = read(pin(CHECKS / "copper_audit.json"))
    pins, edges = installed_fv.linked(cards, joins, copper["links"], byid)
    wired, missed = installed_fv.routes(pins, edges)
    require(not missed and len(wired) == 224, "installed wiring")
    save(out / "lanes.json", lanes)
    for job, name in (("trunk02","assembly"),("coil01","assembly"),("tails01","assembly"),("drive_check01","copper_Left"),
                      ("drive_check01","copper_Right"),("circuit04","dc_0.060"),("pack09","dc_timing"),("flex02","roll_audit"),("planet01","motion_fit")):
        pin(WORK / job / (name + ".json"))
    motors = hardware("coil01")
    model = ET.parse(pin(OPEN))
    limits = {p[-2]:float(model.find(".//joint[@name='" + p[-2] + "']").get("actuatorfrcrange").split()[1]) for p in PROPS.values()}
    save(out / "drive.json", {"model": motors, "torque_limits": limits})
    survey = read(pin(CHECKS / "supply_window.json"))
    traces = {s["case"]:s for s in survey["traces"]}
    for z in ("take20", "eco05"):
        dup(WORK / "assembly02" / (z + "_trace.npz"), z + ".npz", traces[z]["trace"])
    rays = []
    for d in ("lens03", "lens04", "lens05", "assembly01", "assembly02"):
        r = record(d, "rays")
        rays.append({k:r[k] for k in ("aperture_stations","diagonal_fov_deg","coverage","mechanical_blockers","hashes")})
    require(rays[-1]["coverage"] == read(pin(CHECKS / "rays.json"))["coverage"], "ray revision")
    save(out / "rays.json", rays[:-1])
    old = record("ears02", "aperture")["units"][0]
    save(out / "microphone.json", old)
    study = WORK / "running01/bearing"
    stem = "mInputSt74n2brace03q"
    for case in ("loose", "piloted"):
        q = read(pin(study / (stem + case + ".json")))
        dup(study / (stem + case + ".inp"), case + ".inp", q["input_sha"])
    dup(study / "Input_Stud_brace03.brep", "Input_Stud_brace03.brep", q["native_brep_sha"])
    require(abs(parts["Knee_Crank_Pin_Left"]["volume_mm3"] - q["cad_mm3"]) < .00001, "pin volume")
    inputs = {p.name:sha(p) for p in sorted(out.iterdir())}
    save(out / "snapshot.json", {"files":inputs, "sources":dict(sorted(sources.items())), "boards":hashes})
    print(len(inputs), "inputs from", len(sources), "sources and", len(hashes), "boards")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, required=True)
    capture(cli.parse_args().out)
