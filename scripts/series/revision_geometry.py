from __future__ import annotations
import base64
import json
import zlib

import numpy as np

from exhibits import HERE, ROOT, Inserts, digest, ensure, read
from pilot_assembly import evaluate
from pilot_checks import contracts
from pilot_fit import solve_bay
from pilot_interfaces import register_camera

FIELD = ROOT/"docs/assets/beni-evidence"
ART = ROOT/"docs/assets/engineering/A12/sections.json"
PARTS = ROOT/"deliveries/prototype/mechanics"
PHOTOS = ROOT/"reference/beni-product-research/media/images"
ASSEMBLY = PARTS/"assembly"


def script(name, prefix):
    key, equal, body = (FIELD/name).read_text("utf8").partition("=")
    ensure(key == prefix and equal, "asset "+name)
    return json.loads(body.strip().rstrip(";"))


def references():
    return [HERE/"revision_geometry.py", ART, PARTS/"stack.json", PARTS/"BeniStudy.FCStd",
            PARTS/"checks/interfaces.json", ASSEMBLY/"access.json", ASSEMBLY/"Insertion.FCStd",
            ASSEMBLY/"ServiceBezel.FCStd", FIELD/"prototype.js", FIELD/"fixtures.js", FIELD/"research.js",
            PHOTOS/"27-img12.jpg", PHOTOS/"28-img14.jpg", ROOT/"cad/pilot_shots.py", ROOT/"cad/pilot_access.py",
            *(PARTS/q/(q+".FCStd") for q in ("Service","Camera")),
            *(PARTS/q/"assembly.json" for q in ("Service","Camera")),
            *(ROOT/"scripts"/(s+".py") for s in ("pilot_checks","pilot_fit","pilot_interfaces","pilot_assembly","product_evidence"))]


def confirm(stack, parts, optical, doors, shapes, photos):
    origin = stack["check"]["sha"]
    ensure(doors["paths"]["assembly"] == shapes["native"] == origin and not doors["release"], "hand assembly")
    ensure(shapes["paths"] == digest(ASSEMBLY/"access.json") and not optical["released"], "path revision")
    evaluate(doors)
    bay = parts["Service"]["layout"]
    camera = parts["Camera"]["layout"]
    readout = optical["camera"]
    schedule = optical["service"]
    ensure(schedule == solve_bay() and schedule["best"] == doors["fit"], "bay sweep")
    ensure(register_camera(camera) == readout, "camera measurement")
    ensure(photos["revision"] == 815 and photos["ports"] == readout["old_jf"], "product sources")
    for i in (27, 28):
        photo = photos["images"][i-1]
        ensure(photo["id"] == i and readout["photo%d_sha"%i] == photo["sha256"], "photo identity")
    scans = [row["x"] for row in photos["scans"]]
    ensure(scans == readout["contact_peaks"] and len(scans) == 3, "photo sampling")
    contacts = camera["contacts"]
    ensure(contacts["observed_array"] == [2, len(scans[1])] and contacts["electrical_count"] is None
           and contacts["installed_mapping"] is None, "visible contacts")
    xyz = np.asarray(shapes["contacts"]).reshape(2, -1, 3)
    ensure(xyz.shape == (2,20,3) and np.allclose(np.diff(xyz[:,:,1]),contacts["spacing_design_only_mm"])
           and np.allclose(xyz[0,:,1], xyz[1,:,1]) and np.ptp(xyz[:,0,0])>1., "native pin grid")
    ribbon = bay["tail"]
    ensure(ribbon["net_map"] is ribbon["purpose"] is ribbon["upper_termination"] is None
           and bay["socket"]["electrical_mapping"] is None and doors["placement"]["service_electrical_map"] is None,
           "unconfirmed electrical map")
    ensure(ribbon["source_count"] == len(shapes["pads"]) == 18
           and np.allclose(np.diff(shapes["pads"]),ribbon["pitch_hypothesis_mm"]), "service pad row")
    ensure(bay["housing"]["retained"] == "BayScrew1 BayScrew3" and bay["housing"]["removed"] == "BayScrew2 BayScrew4",
           "cover positions")
    tests = doors["paths"]["checks"]
    ensure(tests["cassette_early"]["samples"] == 16 and tests["cassette_early"]["isolated"], "cassette scope")
    for mark, case in (("CrossHand","P95_plug_12_0_check"),("CrossBoard","cassette_late")):
        hit = shapes["witnesses"][mark]
        listed = tests[case]["clashes"][0]
        ensure(hit["trial"] == case and listed["volume_mm3"] == hit["mesh_mm3"] and listed["shift"] == hit["offset"]
               and abs(hit["solid_mm3"] - hit["mesh_mm3"])<.007*hit["solid_mm3"], "witness "+mark)
    return dict(part_count={k:len(parts[k]["parts"]) for k in ("Service","Camera")},
                assembly=origin, current=shapes["paths"], roll=stack["master"], revision=photos["revision"],
                latch=doors["exact"]["latch"], release_after=doors["placement"]["release_after_mm"],
                insertion=doors["placement"]["fingertip_from_socket_mm"], board_mm=tests["card_to_card"]["min_gap_mm"],
                interference=shapes["witnesses"], finger_mm=tests["P95_neck"]["min_gap_mm"], grip=shapes["grip_mm"],
                pressed=tests["seat_before_cpu"]["min_gap_mm"], measurements=readout["worst_centre_fit_px"],
                ray_count=optical["rays"]["nominal"]["corner_admitted"],
                ray_fraction=optical["rays"]["double_interface_first_pass_fraction"],
                matrix=contacts["observed_array"], old_jf=len(readout["old_jf"]["ISP"]["pins"]),
                flex_count=ribbon["source_count"], tested=schedule["samples"], feasible=schedule["feasible"],
                initial=schedule["first"]["worst_mm"], revised=schedule["best"]["worst_mm"],
                measured=stack["measured"], released=stack["release"], pinout=ribbon["net_map"])


def unpack(row):
    mesh = row["mesh"]
    raw = zlib.decompress(base64.b64decode(mesh["data"],validate=True))
    n = mesh["n"]
    ensure(len(raw)==12*(n+mesh["f"]),row["id"])
    points = np.frombuffer(raw, "<f4", 3*n).reshape(-1,3)
    idx = np.frombuffer(raw,"<u4",offset=12*n).reshape(-1,3)
    ensure(np.isfinite(points).all() and idx.max()<n and len(idx)==mesh["f"],row["id"])
    tri = points[idx].astype(float)
    tri -= np.mean(points,axis=0)
    volume = abs(np.einsum("ij,ij",tri[:,0], np.cross(tri[:,1],tri[:,2]))/6.)
    ensure(abs(volume - row["volume"])<max(.002,row["volume"]*.012),("solid to mesh",row["id"],volume,row["volume"]))
    return points,idx


def attach(g):
    _,reports = contracts(PARTS)
    stack = read(PARTS/"stack.json")
    proof = read(PARTS/"checks/interfaces.json")
    case = read(ASSEMBLY/"access.json")
    shapes = read(ART)
    photos = script("research.js","window.beniField")
    pieces = script("prototype.js","window.BeniChanges")
    fixtures = script("fixtures.js","window.BeniFixtures")["studies"]
    ensure(stack["master"] == g.manifest["sources"]["cad"], "same master")
    g.replay12 = confirm(stack, reports, proof, case, shapes, photos)
    g.replay12["index_end"] = shapes["samples"][0][1]
    g.replay12["index_min"] = shapes["index_mm"]
    ensure(g.replay12["index_min"] >= g.replay12["finger_mm"]-.001 and min(v for d,v in shapes["samples"]) == shapes["index_mm"], "sweep vs positions")
    g.origin12 = scene = np.asarray(stack["body_to_world"])
    ensure(np.allclose(scene,g.origins[g.lookup["Battery_Bay_Housing"]],atol=.0001),"cell datum")
    add = Inserts(g)
    groups = {}
    table = {}
    for zone in ("Service","Camera","Insertion","ServiceBezel","Simulation"):
        if zone in pieces:
            src = pieces[zone]
            ensure(src["source"] == reports[zone]["files"][zone+".FCStd"],zone)
            rows = src["components"]
            ensure({r["id"] for r in rows} == {k for k,r in stack["parts"].items() if r["file"]==zone},zone)
        elif zone in fixtures:
            src = fixtures[zone]
            ensure(src["source"] == digest(ASSEMBLY/(zone+".FCStd")),zone)
            rows = [q for q in src["components"] if q["id"] not in table]
        else:
            rows = shapes["components"]
        groups[zone] = []
        for r in rows:
            name = r["id"]
            item = stack["parts"].get(name,r)
            rgb = np.array(list(bytes.fromhex(r["rgb"])),float)/255.
            pts,idx = unpack(r)
            ensure(np.allclose([pts.min(0),pts.max(0)],item["box"],atol=.05),("wrong placement",name))
            ensure(abs(item.get("volume_mm3",r["volume"])-r["volume"])<1.e-4,name)
            add.add(name,"Battery_Bay_Housing",pts,idx,scene,rgb**2.2)
            groups[zone].append(name)
            table[name] = item
    add.apply()
    for name, row in table.items():
        i = g.lookup[name]
        mat = row.get("material_key","")
        g.rows[i]["material_key"] = mat
        if mat in ("STAINLESS","CU_ED","SAC305","ALU_6061") or name in ("Press_rod","PlugGauge"):
            g.coats[i] = [.83,.34 if mat!="ALU_6061" else .47,.08,0.]
        elif mat=="COVER_GLASS":
            g.coats[i] = [.07,.115,.95,0.]
        elif mat in ("PCB_GLASS","FPC_POLYIMIDE","SILICON_DIE"):
            g.coats[i] = [.28,.38,.45,0.]
        elif name.startswith("Cross"):
            g.coats[i] = [0.,.45,0.,0.]
        else:
            g.coats[i] = [.04,.55,.08,0.]
    pixel = g.centers[g.lookup["PCB_Sensor_U1_Pixel"]]
    delta = g.centers[g.lookup["CamPixel"]]-pixel
    ensure(np.linalg.norm(delta)<.02,("focal target",delta))
    g.replay12["target_delta_mm"] = delta.tolist()
    g.replay12["pin_pitch_assumed"] = reports["Camera"]["layout"]["contacts"]["spacing_design_only_mm"]
    g.sets12 = groups
    g.trial12 = shapes
    g.study12 = stack
    g.match12 = proof
    g.links12 = reports["Camera"]["layout"]["linkage"]
    g.card12 = reports["Service"]["layout"]
    g.access12 = case
    g.scans12 = photos["scans"]
