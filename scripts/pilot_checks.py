import argparse
import json
from pathlib import Path

from pilot_drive import ROOT, sha, setup, compare, read
from pilot_interfaces import verify_all
from pilot_mesh import evaluate
from pilot_feedback import wheel, feedback


def contracts(source):
    d = read(source / "stack.json")
    if d["check"]["sha"] != sha(source / "BeniStudy.FCStd") or d["release"] or d["measured"]:
        raise ValueError("CAD source or release")
    hashes = {}
    reports = {}
    for item, mark in d["local"].items():
        name = item + "/assembly.json"
        r = read(source / name)
        if r["release"] or mark != sha(source / name) or r["source"] != d["master"]:
            raise ValueError(("local variant", item))
        if set(r["files"]) != {item + ".FCStd", item + ".step"}:
            raise ValueError(("paired CAD missing", item))
        if any(digest != sha(source / item / k) for k, digest in r["files"].items()):
            raise ValueError(("changed part", name))
        changed = r["checks"]["native"]["edit"]
        solid_count = sum(it["solids"] for it in r["parts"])
        baseline = max(v["volume_delta_mm3"] for v in r["checks"]["native"]["start"].values())
        if (not changed["delta_mm"] or max(abs(v) for v in changed["delta_volumes_mm3"].values()) < .0001 or
                abs(changed["max_restore_volume_error_mm3"] - baseline) > 1.e-7 or solid_count != r["checks"]["step"]["solids"]):
            raise ValueError(("parameter lost", name))
        reports[item] = r
        hashes[name] = mark
    if set(reports) != {"Service", "Camera", "Reducer", "HipLimit"}:
        raise ValueError("missing module")
    hashes["stack.json"] = sha(source / "stack.json")
    return hashes, reports


def compute(source, target, joints):
    target.mkdir(exist_ok=False, parents=True)
    before, parts = contracts(source)
    def save(stem, record):
        file = target / (stem + ".json")
        file.write_text(json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False), "utf8")
        return sha(file)
    files = {}
    bearings = read(joints)
    files["articulation"] = save("articulation", bearings)
    gates = verify_all(target / "yaw", parts["Camera"]["layout"], parts["Service"]["layout"])
    files["interfaces"] = save("interfaces", gates)
    geometry = evaluate()
    gear = parts["Reducer"]["layout"]
    if json.loads(json.dumps(geometry["gear"], allow_nan=False)) != gear["layout"]["gear"]:
        raise ValueError("gears not updated")
    files["meshing"] = save("meshing", geometry)
    cases = compare(target / "reducer", gear)
    files["knee"] = save("knee", cases)
    m, power, hw, changes = setup(target / "reducer", gear)
    answer = feedback(bearings, cases["cases"], power)
    answer["wheel"] = wheel()
    files["feedback"] = save("feedback", answer)
    if before != contracts(source)[0] or files["articulation"] != sha(target / "articulation.json"):
        raise ValueError("mixed inputs")
    print("body", gates["service"]["best"]["worst_mm"], "yaw", gates["yaw"]["roll"]["poses"],
          "corner", gates["rays"]["nominal"]["corner_admitted"], "gear", geometry["gear"]["ratio"],
          "Hall", len(answer["paths"]["leg_headers"]), flush=True)
    save("tests", dict(inputs=before, artifacts=files, hardware_tested=False, release=False))
    return files


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("articulation", type=Path)
    p.add_argument("--source", type=Path, default=ROOT / "deliveries/prototype/mechanics")
    args = p.parse_args()
    compute(args.source, args.out, args.articulation)
