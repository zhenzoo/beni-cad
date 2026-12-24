import csv
import json
from pathlib import Path
import re
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cad"))
from assembly_sources import meshes
from drive_fit import manifold
from engineering_paths import archive, sha
import axis_screen as screening
from pose_catalog import model

PCB = ROOT / "deliveries/prototype/compute/peripherals"


def rows(name):
    with (PCB / (name + ".csv")).open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def pins():
    lands = rows("logical-lands")
    nets = {r["terminal"]: r["local_net"] for r in lands}
    if len(nets) != len(lands):
        raise ValueError("ambiguous physical terminal")
    c = screening.cr
    if [nets[f"bc2.JX.{i}"] for i in range(1, 61)] != list(c.BUSBAR):
        raise ValueError("power board connector map")
    if [nets[f"CPU.JB.{i}"] for i in range(1, 61)] != ["VSENSE" if n == "PACK" else n for n in c.BUSBAR]:
        raise ValueError("head connector map")
    keep = {"PDB_JX_Contacts", "PDB_Leads", "PCB_CPU_JB_Fingers", "PCB_CPU_Set_B_joint_Wet_Pattern",
            "PCB_Yaw_Set_F_joint_Wet_Pattern"}
    labels = ("Root", "Roll", "Port", "Starboard")
    keep.update(f"Head_Flex_Roller{k}_Lanes" for k in labels)
    keep.update(f"Head_Power_{leg}_{wire}" for leg in ("Root", "Swing", "Link") for wire in ("Bus", "Return"))
    items = model()[0]
    raw = {}
    source = {}
    parts = {}
    for job, rec, v, f, _ in meshes(items, keep=lambda key, *_: key in keep):
        k = rec["id"]
        source[k] = job
        if k.endswith("_Lanes"):
            count = 60 if k in {"Head_Flex_RollerRoot_Lanes", "Head_Flex_RollerRoll_Lanes"} else 30
            raw[k] = v.reshape(-1, count, 2, 2, 3).astype(float)
        else:
            solid = manifold(v, f)
            if solid.is_empty() or solid.volume() <= 0.:
                raise ValueError(k)
            parts[k] = solid
    assert keep == source.keys() and source["PCB_CPU_JB_Fingers"] == "nest03"
    def contacts(k, reverse):
        cells = [s.bounding_box() for s in parts[k].decompose()]
        if len(cells) != 60:
            raise ValueError(k)
        return np.asarray(sorted(cells, key=lambda x: x[1], reverse=reverse))
    def endpoint(w, idx):
        return raw["Head_Flex_Roller" + w + "_Lanes"][idx]
    top = np.concatenate([endpoint(w, -1) for w in labels[2:]])
    fork = np.concatenate([endpoint(w, 0) for w in labels[2:]])
    end = endpoint("Root", 0)
    c0, c1 = contacts("PDB_JX_Contacts", True), contacts("PCB_CPU_JB_Fingers", False)
    offset = max(abs(c0[:, 3] - end[:, :, :, 0].min((1, 2))).max(),
                 abs(c1[:, 2] - top[:, :, :, 2].max((1, 2))).max(),
                 abs(.5 * (c0[:, 1] + c0[:, 4]) - end[:, :, :, 1].mean((1, 2))).max(),
                 abs(.5 * (c1[:, 1] + c1[:, 4]) - top[:, :, :, 1].mean((1, 2))).max())
    reversal = abs(.5 * (c1[:, 1] + c1[:, 4]) - top[::-1, :, :, 1].mean((1, 2))).max()
    seam = max(np.abs(fork - endpoint("Roll", -1)).max(),
               np.abs(endpoint("Root", -1) - endpoint("Roll", 0)).max())
    solder = {}
    for net in ("Bus", "Return"):
        chain = ["PCB_Yaw_Set_F_joint_Wet_Pattern"] + [f"Head_Power_{w}_{net}" for w in ("Root", "Swing", "Link")]
        chain.append("PCB_CPU_Set_B_joint_Wet_Pattern")
        solder[net] = [parts[q].min_gap(parts[h], .3) for q, h in zip(chain, chain[1:])]
    if offset > .00004 or reversal < 20. or seam > .00005 or max(map(max, solder.values())) > .00008:
        raise ValueError(("clock ribbon", offset, reversal, seam, solder))
    if parts["PDB_Leads"].min_gap(parts["PDB_JX_Contacts"], .3) > .00010:
        raise ValueError("root lead")
    return dict(physical_sources=source, order=list(c.BUSBAR), seat_error_mm=float(offset), seam_mm=float(seam),
                reverse_order_error_mm=float(reversal), current_path_joints_mm=solder)


def yaw(directory):
    location = archive()
    screening.SAVE, screening.WORK = directory, location
    directory.mkdir(parents=True, exist_ok=True)
    roll, supply = screening.storage(), screening.torsion()
    command = np.load(directory / "ribbon_sweep.npy")
    if abs(command[:, 1]).max() > 1.33 or supply["sweep_R_mm"] > 2.56:
        raise ValueError("bore envelope invalid")
    proof = screening.prove()
    full = np.degrees(command[:, 0])
    if not np.allclose(full, np.arange(-270, 270.5, .5), atol=.0001):
        raise ValueError("yaw interval")
    return dict(motion_deg=[float(full.min()), float(full.max())], roll=roll, supply=supply, logic=proof,
                pins=pins(), length_budget=screening.lengths(),
                transient_max_amplitude_mm=float(abs(command[:, 1]).max()),
                service_tail_in_bore=False, shaft_ID_design_mm=screening.cr.SHAFT * 2,
                restriction="published 60 paths only. additional service conductors cannot reuse this result")


def reconcile():
    bom = rows("model-bom")
    graph = json.loads((PCB / "graph.json").read_bytes())
    paths = {row["key"]: row["ordered_path"].split(" > ") for row in rows("paths")}
    routes = {}
    for label in ("L", "R"):
        for line in ("C+", "C-", "D+", "D-"):
            k = "stereo." + label + line
            path = paths[k]
            nodes = [q.split(".")[0] for q in path if ":" not in q]
            if not (nodes == ["EyeCam" + label] * 2 + ["Pair"] * 2 + ["bc2"] * 2 + ["CPU"] * 2
                    and path[-1].startswith("CPU.U1.") and path[0].startswith("EyeCam" + label + ".S1.")
                    and path[8].split(".")[-1] == path[9].split(".")[-1]):
                raise ValueError(("unexpected stereo intermediate", k, path))
            routes[k] = path
    mics = graph["physical_mics"]
    if len(mics) != 3 or set(mics.values()) != {"Mic1", "Mic2", "Mic3"}:
        raise ValueError("microphone links")
    for mic in mics.values():
        if not all(paths[f"{mic}.U1.{suffix}"][-1].startswith("CPU.U1.") for suffix in ("clk", "data")):
            raise ValueError(mic)
    led = {k: [r["ref"] for r in bom if r["network"] == k and re.fullmatch("D[0-9]+", r["ref"])] for k in ("EyeL", "EyeR")}
    mcu = [r for r in bom if r["network"] == "bc2" and r["value"].startswith(("CMS32", "STM32"))]
    x = graph["ports"]
    if x["assigned_pins"] or x["protocol"] is not None or x["reported_lead"] != 18 or x["measured_lead"] is not None:
        raise ValueError("hidden port leaked assumptions")
    old = {k: v for k, v in paths.items() if any(q.startswith(("Sensor.JF.", "ISP.JF.")) for q in v)}
    if not old or any(len(a) != 7 for a in led.values()) or len(mcu) != 1:
        raise ValueError("legacy population changed")
    return dict(board_sources={f: sha(PCB / f) for f in ("graph.json", "paths.csv", "model-bom.csv", "logical-lands.csv")},
                upper_processing=routes, microcontrollers_on_bc2=[r["ref"] + " " + r["value"] for r in mcu],
                lower_board_sample="several controllers reported, board identity and types unknown", retired_camera_paths=old,
                active_sensor_links=[], microphone_capture=mics, led_reference=led,
                led_sample="simple LED description alone gives no count or driver", hidden_connector=x,
                microphone_scope="model signal paths only, no measurements of the microphone response")


def register_camera(report):
    import cv2
    from product_evidence import rowscan, judge_scans, camera_ports
    folder = ROOT / "reference/beni-product-research/media/images"
    first = folder / "27-img12.jpg"
    second = folder / "28-img14.jpg"
    scans = rowscan(cv2.imdecode(np.fromfile(second, np.uint8), 0))
    judge_scans(scans)
    raw = cv2.imdecode(np.fromfile(first, np.uint8), 0)
    c = report["layout"]
    source = report["linkage"]
    scale = float(source["scale_mm_px"])
    if raw.shape != (1002, 1500) or abs(scale * 697 - c["width"]) > 1.e-5:
        raise ValueError("photograph scale")
    if report["contacts"]["observed_array"] != [2, len(scans[1]["x"])] or report["contacts"]["installed_mapping"] is not None:
        raise ValueError("unexpected image harness")
    markers, errors, inverted = [], [], []
    for ear in source["hardware"]:
        for category, key in [("photo_main", "axis"), ("photo_locator", "locator")]:
            x, y = (int(v) for v in ear[category])
            area = raw[y - 64:y + 64, x - 64:x + 64]
            choices = []
            for threshold in (128, 175, 202):
                _, index, stats, centre = cv2.connectedComponentsWithStats((area > threshold).astype(np.uint8))
                n = index[64, 64]
                u, v, w, h, size = stats[n, :]
                if not (n and u > 1 and v > 1 and u + w < 126 and v + h < 126 and 900 < size < 7000):
                    raise ValueError(("unresolved mounting feature", x, y, threshold))
                choices.append(centre[n] + [x - 64, y - 64])
            goal = np.array([637.5, 631.5]) + (np.array(ear[key]) - [0., c["axis"]]) / scale
            flipped = goal * [1., -1.] + [0., 1263.]
            err = np.linalg.norm(np.array(choices) - goal, axis=1)
            errors.append(max(err))
            if key == "locator":
                inverted.append(np.linalg.norm(np.array(choices) - flipped, axis=1).min())
            markers.append(dict(feature=key, reference_px=[x, y], centroids_px=np.round(choices, 3).tolist(),
                                max_residual_px=round(float(max(err)), 4)))
    if max(errors) >= 2.5 or min(inverted) < 420.:
        raise ValueError(("mounting orientation", errors, inverted))
    return dict(photo27_sha=sha(first), photo28_sha=sha(second), marker_results=markers,
                worst_centre_fit_px=round(float(max(errors)), 4), flipped_locator_min_px=round(float(min(inverted)), 4),
                contact_peaks=[v["x"] for v in scans], old_jf=camera_ports(),
                limitation="registration to the same photographs, not an independent scale, pin assignment or camera calibration")


def verify_all(directory, camera, service):
    from pilot_window import evaluate
    from pilot_fit import solve_bay
    bay = solve_bay()
    best = bay["best"]
    dims = service["layout"]
    selected = [dims["face"], dims["cover"], dims["insert_stop"]]
    if selected != [best["face_mm"], best["cover_mm"], best["insert_stop_mm"]]:
        raise ValueError(("stale service board", selected, best))
    optical = evaluate(camera["layout"])
    connector = register_camera(camera)
    route = yaw(directory)
    graph = reconcile()
    if len(route["pins"]["order"]) != 60 or len(graph["upper_processing"]) != 8:
        raise ValueError("interconnect inventory")
    return dict(service=bay, camera=connector, rays=optical, yaw=route, retained=graph, released=False)
