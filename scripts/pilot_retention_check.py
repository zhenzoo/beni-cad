import argparse
from itertools import product
from math import pi, radians, tan
from pathlib import Path
import shutil

from pilot_assembly import MODEL, read, packaged, sha, Scene, solid, vector
from pilot_fit import evaluate_bay


SOURCES = {
    "M2_pan_CN": "https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=3A35FC135DAEF8B0B65710BED0A69287",
    "cs_CN": "https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=313FEEBFCE004EA2BFBC2645379A3C9D",
    "ISO7046_2_Table1": "https://cdn.standards.iteh.ai/samples/57374/71894bdb10e347c2adab36a1c4bcc1bf/ISO-7046-2-2011.pdf#page=7",
    "DIN965_table": "https://www.aspenfasteners.com/content/pdf/Metric_DIN_965_spec.pdf#page=2",
    "DIN7985_table": "https://www.aspenfasteners.com/content/pdf/Metric_DIN_7985_spec.pdf#page=1",
    "accu": "https://accu-components.com/us/phillips-countersunk-screws/65897-SIK-M2-5-A2",
    "tap": "https://www.yamawa.com/Portals/0/resources/en/product-pdf/taps/SU-HT_J.pdf#page=2",
    "tap_data": "https://www.sorma.net/sites/default/files/documents/yamawa_catalogue_update23.pdf#page=319",
    "spirol": "https://www.spirol.com/library/main_catalogs/SPIROL-Inserts-for-Plastics-us.pdf#page=10",
    "ejot": "https://www.ejot.com/medias/sys_master/Industry_Flyer/Industry_Flyer/h11/hc7/9331662782494/EJOT-DELTA-PT-Flyer-08.23-en.pdf#page=1",
    "plug": "https://gct.co/files/drawings/usb4725.pdf",
    "typec": "https://www.usb.org/sites/default/files/USB%20Type-C%20Spec%20R2.0%20-%20August%202019_0.pdf#page=42",
    "torque": "https://ntrs.nasa.gov/api/citations/19900009424/downloads/19900009424.pdf#page=22",
    "bare_fastener": "https://www.trfastenings.com/knowledge-base/metric-screws/stainless-steel-pre-load-and-tightening-torques",
    "pc": "https://solutions.covestro.com/en/products/bayblend/bayblend-t65-xf_000000000006563805?SelectedCountry=US",
    "pom": "https://www.ensingerplastics.com/en/shapes/acetal-tecaform-ah-natural",
    "mount": "https://www.mondorobotics.com/products/action-camera-mount",
    "hats": "https://www.mondorobotics.com/products/ears-hats-pack",
    "guards": "https://www.mondorobotics.com/products/protection-plates-pack",
    "attachment_test": "https://fstoppers.com/gear/mondo-robotics-beni-camera-robot-follows-your-kids-and-does-flips-905631",
    "support": "https://www.mondorobotics.com/pages/support/product-tutorials",
    "threadlocker": "https://next.henkel-adhesives.com/in/en/products/industrial-adhesives/central-pdp.html/loctite-222/BP000340.html"
}


def fastener_options(layout, hw):
    outside = layout["pier"] * 2
    aperture = layout["bore"] * 2
    span = layout["gap_z"]
    pilot = hw["blank"]["cylinders"]
    if len(pilot) != 4 or not all(abs(2 * r - 1.6) < 1.e-5 and abs(depth - 4.95) < 1.e-5 for r, depth in pilot):
        raise ValueError("pilot readback")
    holes = {2: (3.58, 3.20, 3.18), 3: (4.62, 3.99, 3.56)}
    samples = {}
    for d, major, flat, pan, head, pitch in [(2, 3.8, 1.2, 4., 1.72, .4), (3, 5.5, 1.65, 6., 2.52, .5)]:
        od, hole, l = holes[d]
        lip = layout["collar"] - d/2
        samples[str(d)] = dict(
            machine=dict(thread_mm=d, pitch=pitch, aperture=aperture, sleeve_radial_wall_mm=round(lip, 4),
                         collar_alignment_budget_mm=round(aperture/2 - layout["collar"], 4),
                         control="stainless clamp, machine thread in metal only"),
            flat=dict(max_head_diameter_mm=major, max_head_height_mm=flat, adjacent_margin_mm=round(span-major, 4),
                      seat_diameter_mm=4., head_margin_mm=round(4.-major, 4),
                      available_pack_mm=round(layout["cover"]+42.35, 4), seat_check="DIN 965 and ISO 7046-2 have different M3 limits"),
            pan=dict(max_diameter_mm=pan, max_height_mm=head, margin_to_pack_plane_mm=round(layout["cover"]+42.35-head, 4),
                     adjacent_margin_mm=round(span-pan, 4)),
            heat=dict(series="SPIROL 19 short", knurl_mm=od, pilot_diameter_mm=hole, length_mm=l,
                      hole_depth_min_mm=l+2*pitch, boss_min_mm=2*od, outer_mm=outside, radial_web_mm=round((outside-od)/2, 4),
                      diameter_deficit_mm=round(2*od-outside, 4), hole_change_mm=round(hole-aperture, 4)),
            forming=dict(profile="EJOT DELTA PT", d1_mm=d, nominal_pilot_mm=.8*d, upper_material_case_mm=.88*d,
                         boss_mm=2*d, boss_remaining_mm=round(outside-2*d, 4), existing_hole_mm=aperture,
                         nominal_pilot_change_mm=round(.8*d-aperture, 4), pullout_measured_N=None))
    return dict(cases=samples, boss_gap_mm=round(span-outside, 4), pillar_wall_mm=round((outside-aperture)/2, 4),
                retained="M2 x 0.4, stainless pressure plate, flat cross recess. Drill blank is not a thread.",
                forming="New molded bosses compulsory. No cycle or pull data.",
                heat="Enlarged bosses and layout required. Inserts not drop-in.",
                procurement="SIK-M2-5-A2 size reference. Purchase class, recess and mating material pending.",
                warning="Master recess 0.66 mm and synthetic driver only. Catalog H recess engagement 0.90 to 1.20 mm. Test actual part, 90-degree seat and drive fit.")


def penetration(g, hw):
    collar = g["wing"] + g["insert_stop"]
    plate = g["face"] + g["board"] + g["film"] + g["plate"]
    bore = hw["blank"]["cylinders"][0][1]
    point = .8 / tan(radians(59.))
    thread = hw["blank"]["thread_design_mm"]
    cases = []
    for length in (4., 5., 6.):
        locations = {}
        for group in ("cover", "front"):
            head_x = g[group] + .047
            nominal = head_x + length - collar
            uses = [nominal + a + b + c for a,b,c in product((-.25,.25),(-.08,.08),(-.05,.05))]
            lo, hi = min(uses), max(uses)
            effective = lo - .20 - .14
            full_margin = thread - .05 - hi
            bottom = bore - .05 - hi
            locations[group] = dict(engagement_nom_mm=round(nominal, 4), low_mm=round(lo, 4), high_mm=round(hi, 4),
                                    full_thread_overlap_min_mm=round(effective, 4),
                                    pitch_count_min=round(effective/.4, 4), bottom_full_threads_margin_mm=round(full_margin, 4),
                                    bottom_drilled_margin_mm=round(bottom, 4))
        strengths = [v["full_thread_overlap_min_mm"] for v in locations.values()]
        ends = [v["bottom_full_threads_margin_mm"] for v in locations.values()]
        residuals = dict(incomplete=max(2.-min(strengths), 0.)/2., bottom=max(.20-min(ends), 0.)/.20)
        cases.append(dict(length_mm=length, positions=locations, loss=sum(v*v for v in residuals.values()),
                          rejected=[k for k,v in residuals.items() if v > 0.]))
    feasible = [v for v in cases if not v["rejected"]]
    if len(feasible) != 1:
        raise ValueError("revisit screw lengths")
    return dict(cases=cases, length_mm=feasible[0]["length_mm"], thread_group="M2 × 0.4",
                length_tol_mm=.25, budget_mm=dict(cone_seat=.08, sleeve=.05, thread_depth=.05, drill_depth=.05,
                                                  entrance=.20, tip=.14, usable_thread_min=2., end_clearance=.20),
                pilot_mm=1.6, drill_degrees=118., point_mm=round(point, 5), full_diameter_depth_mm=bore,
                tap="YAMAWA SU-HT TUMQ2.0E1 1.5P, evaluation candidate",
                lead_mm=1.5*.4, full_thread_mm=thread, bottom_process_space_mm=round(bore-thread-1.5*.4, 5),
                process_space_worst_mm=round(bore-.05-thread-.05-1.5*.4, 5),
                end_wall_nominal_mm=round(plate - collar - bore - point, 5),
                end_wall_design_min_mm=round(plate - collar - .05 - .05 - bore - .05 - .825/tan(radians(59)), 5),
                required_thread_gauge=True, fit_class_verified=False)


def trial_torque(remaining, axial=20., retention=.65, friction=(.133,.250), pressure=10., safety=2., error=.10):
    area = pi * (1.75**2 - 1.14**2)
    leverage = 1. if remaining == 4 else 1. + 2.70 / 1.65
    load = axial / remaining * leverage
    low = load*safety/retention * .002 * max(friction)/(1.-error)
    high = area*pressure * .002 * min(friction)/(1.+error)
    def margins(t):
        possible = [t * (1+e) / (.002 * k) for k, e in product(friction, (-error, error))]
        holds = min(possible)*retention
        stress = max(possible) / area
        return dict(target_Nm=t, retained_min_N=holds, preload_high_N=max(possible), stress_MPa=stress,
                    hold_ratio=holds/(load*safety), crush_ratio=pressure/stress,
                    min_margin=min(holds/(load*safety)-1., pressure/stress-1.))
    values = [margins(i/10000.) for i in range(10, 1001)]
    best = max(values, key=lambda v: v["min_margin"])
    return dict(fasteners=remaining, load_each_N=load, leverage=leverage, cone_projected_area_mm2=area,
                min_setting_Nm=low, max_setting_Nm=high, feasible=low<=high, best=best,
                sample_total=len(values), candidates=sum(1 for v in values if v["min_margin"]>=0))


def constraint_cases():
    baseline = trial_torque(2)
    four = trial_torque(4)
    if baseline["feasible"] or not four["feasible"]:
        raise ValueError("wrong opening state")
    best = four["best"]
    remaining = [trial_torque(4, retention=c) for c in (.30, .45, .65, .85)]
    return dict(model="T=KFd, small centred axial load, simplified prying reaction. No proof of pressure distribution, creep, solder or wobble.",
                assumptions=dict(axial_N=20., K=[.133, .250], driver_error=.10, retained_fraction=.65,
                                 moment_arm_mm=2.7, assumed_compression_arm_mm=1.65,
                                 trial_contact_cap_MPa=10., load_factor=2., step_Nm=.0001),
                source_scope="USB4725 maximum axial mating/unmating load only. K varies with seat and friction. Contact cap and relaxation fraction are proposed coupon scenarios.",
                open_two=baseline, window_four=four, retention_sweep=[dict(retention=k, feasible=v["feasible"],
                low_Nm=v["min_setting_Nm"], high_Nm=v["max_setting_Nm"]) for k,v in zip((.3,.45,.65,.85), remaining)],
                catalog_comparison=dict(pair="M2 coarse A2-70, friction 0.1", torque_Nm=.20, preload_N=600.,
                                        projected_MPa=600./four["cone_projected_area_mm2"],
                                        note="Metal fastener table only. Not a setting for the plastic joint."),
                coupon_shear_MPa=best["preload_high_N"] / (.5 * pi * 1.60 * 2.),
                test_only=True, installed_torque_Nm=None, supplier_thread_grade=None, preload_measurement=None)


def shield_fit(board):
    slots = board["shell_slots_mm"]
    if len(slots) != 4 or any(abs(t[2]-.85)+abs(t[3]-.60) > 1.e-6 for t in slots):
        raise ValueError("unregistered shell tabs")
    def clearance(w, h, pin_x, pin_y, dx, dy):
        cx = max(0., pin_x/2 + dx - (w-h)/2.)
        cy = pin_y/2 + dy
        return h/2 - (cx*cx + cy*cy)**.5
    def case(w, h):
        normal = clearance(w, h, .5, .3, 0., 0.)
        worst = clearance(w-.05, h-.05, .55, .35, (.15+.05)/2., (.20+.05)/2.)
        annulus = min(1.35-.05-w-.05,1.10-.05-h-.05)/2.
        return dict(opening_mm=[w,h], nominal_mm=round(normal,6), adverse_mm=round(worst,6),
                    annular_lower_mm=round(annulus,6), annulus_assumes_concentric=True)
    entries = [case(w/100.,h/100.) for w in range(85,121,5) for h in range(60,96,5) if w >= h]
    def loss(row):
        return sum((max(0., floor-row[key])/floor)**2 for key, floor in
                   (("adverse_mm", .025), ("annular_lower_mm", .10)))
    for rec in entries:
        rec["cost"] = loss(rec)
    best = min(entries, key=lambda t:(t["cost"],sum(t["opening_mm"])))
    return dict(vendor=case(.85,.60), trials=entries, best=best, feasible=sum(v["cost"]==0 for v in entries),
                scope="Independent rectangular tab and obround aperture extremes. Same symmetric nominal centres. No allowance for tab rounding, plated barrel or placement drift.",
                max_tab_mm=[.55,.35], adverse_pitch_each_mm=[.10,.125], tool_bias_mm=-.05,
                proposed_goals_mm=dict(corner=.025, annulus=.10), changes_issued=False)


def fit_guides(layout, gap):
    keys = layout["board"]["keyed_drills_mm"]
    a, b = sorted([q[2] for q in keys])
    height = min(q[3] for q in keys)
    if max(abs(a-.55), abs(b-.75), abs(height-.55)) > 1.e-6:
        raise ValueError("guide profile changed")
    poses = {}
    for k, end in (("round_round", a), ("round_slot", b), ("review_slot", .90)):
        for condition, pin, drill, pitch, pcb in (("nominal", .40, 0., 0., 0.), ("adverse", .45, -.05, .15, .05)):
            r1 = (a + drill - pin)/2
            r2 = (end + drill - pin)/2
            poses[k + "_" + condition] = dict(pair_end_width_mm=end, total_lateral_float_mm=round(r1+r2, 5),
                    spacing_error_mm=pitch+pcb, residual_mm=round(r1+r2-pitch-pcb, 5),
                    transverse_min_mm=round((height + drill - pin)/2, 5))
    layout_test = {
        "source": "GCT USB4725 A3 sheet 1. Guide-only corners, independent signs. No terminal or shell fit assertion.",
        "guide_only": poses, "shell_corners": shield_fit(layout["board"]), "review_slot_only": "No pad change. Short slot or supplier tolerance sorting requires trial.",
        "frozen": False,
        "clamp_mask_corner_mm": gap["checks"]["clamp_mask"]["min_mm"],
        "prong_mask_corner_mm": gap["checks"]["prong_mask"]["min_mm"]}
    return layout_test


def sealing(guide):
    a, b, r = guide["bezel"]["dim_mm"]
    slip = [1.50*d for d in (.3,.4)]
    return dict(standard="GCT A3 sheet 2 USBTJ-04, component only", density="silicone 60A",
                nominal_mm=[10.64,4.86,1.50], squeeze_mm=slip,
                compressed_mm=[round(1.50-s, 5) for s in reversed(slip)],
                recommended_throat_mm=[9.14,3.36,1.43], recommended_recess_mm=[11.00,5.50,5.90],
                aperture_mm=[a,b,r], land_overlap_each_side_mm=[round((w-m)/2, 5) for w,m in [(10.64,a),(4.86,b)]],
                installed=False, gasket_land=False, waterproof=False, adhesive=False,
                limitations="Dry service only. No land for the specified gasket. Do not obstruct microphones, rear outlet, underside inlet, speaker, pressure equalisation or service opening.",
                thread_retention="No liquid lock in this evaluation. Inspect witness marks, residual preload and loosening after cycles. A metal threadlock trial needs polymer compatibility, migration and removal tests.")


def fixture_paths(folder, scratch, hw):
    db = Scene(MODEL, folder)
    tag = hw["bezel"]["facet"]
    shape, err = solid(scratch / "ServiceBezel.stl",tag)
    if shape is None:
        raise ValueError(err)
    db.probe("bezel_placement", {"OpenBezel":shape}, db.service,
             shifts=[vector(-x) for x in (0., .15, .3, .6, 1., 1.6, 2.2, 4., 7., 13., 21., 30., 41., 55.)],
             path_type="temporary lower screws retained")
    db.pieces["OpenBezel"] = {"fixture":True}
    box = shape.bounding_box()
    db.boxes["OpenBezel"] = [box[:3], box[3:]]
    old = db.get
    db.get = lambda key: shape if key == "OpenBezel" else old(key)
    for key in ["gct", "long", "wide", "loom", "P50_neck", "P95_neck"]:
        db.gauge(key, {"OpenBezel"}, sweep=vector(-52))
    for i in (2,4):
        db.gauge(f"driver_{i}", {"OpenBezel"}, sweep=vector(-35.))
    for i in (1,3):
        db.part("BayScrew"+str(i), {"OpenBezel"}, f"retained_{i}")
    if db.issues:
        raise ValueError(db.issues)
    return db.checks


def accessories(report):
    return dict(source="MONDO Robotics product pages. Dimensions as printed. Model ear subassembly mass is not the weight of the accessory pack.",
                supported_by="two side seats replacing the ears, 3-prong camera end",
                excluded="No 1/4 accessory hole inferred on the bare head. M4 only in the candidate. Roof contacts and locating sleeves are not load mounts.",
                size_mm=[95,60,56], mass_g=53.8, upper_exclusive_g=200., bracket_in_budget=True, candidate_camera_g=145.,
                hats=dict(ears_each_g=13., ear_mm=[60,30,11], hat_g=22., hat_mm=[75,50,35]),
                snapped_guards=[dict(region=side, size_mm=size, mass_g=m) for side,size,m in (
                    ("bottom",[63,98,59],27.), ("head",[107,52,17],17.), ("back_of_head",[54,69,8],11.),
                    ("leg_L",[120,25,16],12.), ("leg_R",[120,25,16],12.), ("back",[74,53,16],15.))],
                guard_retention_N=None, roof_retention_N=None, plate_material=None,
                restore="Measure hook undercut, housing slot, elastic locks, pad thickness and screw retention before reuse.",
                measured_model=report["fasteners"])


def verify(data):
    if data["release"] or data["geometry"]["release"] or data["sealed"]["waterproof"]:
        raise ValueError("unearned release")
    geom, states = data["geometry"], data["window"]
    if not (all(q["verdict"] == "clear" for k,q in states.items() if k not in ("bezel_placement", "wide"))
            and states["wide"]["verdict"] == "blocked" and not states["bezel_placement"]["clashes"]):
        raise ValueError("bezel obstruction")
    if any(geom["lift_mm_vs_shell_overlap_mm3"].values()) or not min(geom["failed_mm3"].values()) > 0:
        raise ValueError("head mounting")
    if any(geom["clearances"]["mic_axis_mm3"]) or geom["clearances"]["rear_vent_axis_mm3"]:
        raise ValueError("air path")
    if not all(v["mm"] >= .09 and v["overlap"] == 0 for v in geom["bezel"]["corners"].values()):
        raise ValueError("bezel offset")
    if not all(v > 0 for v in geom["bezel"]["failed_mm3"].values()) or any(geom["bezel"]["post_mm3"].values()):
        raise ValueError("bezel controls")
    if not (data["thread"]["length_mm"] == 5. and data["thread"]["process_space_worst_mm"] > .10
            and min(q["bottom_full_threads_margin_mm"] for q in data["thread"]["cases"][1]["positions"].values()) >= .20):
        raise ValueError("thread runout")
    guides = data["locator"]["guide_only"]
    tabs = data["locator"]["shell_corners"]
    if not (tabs["vendor"]["nominal_mm"] > 0 > tabs["vendor"]["adverse_mm"]) or tabs["changes_issued"]:
        raise ValueError("unverified shell slot")
    if not (guides["round_slot_adverse"]["residual_mm"] < 0 < guides["review_slot_adverse"]["residual_mm"]):
        raise ValueError("locating pin extremes")
    loads = data["preload"]
    if not (loads["window_four"]["feasible"] and not loads["open_two"]["feasible"]
            and loads["installed_torque_Nm"] is None):
        raise ValueError("preload boundary")
    if not (data["bolts"]["cases"]["2"]["heat"]["diameter_deficit_mm"] > 0 and
            data["bolts"]["cases"]["3"]["flat"]["adjacent_margin_mm"] < 0):
        raise ValueError("inserts")
    if max(data["sealed"]["land_overlap_each_side_mm"]) >= 0:
        raise ValueError("unconfirmed seal land")
    if len(data["attachment"]["snapped_guards"]) != 6 or data["attachment"]["candidate_camera_g"] + data["attachment"]["mass_g"] >= data["attachment"]["upper_exclusive_g"]:
        raise ValueError("accessory mass")


def test_controls(data):
    from copy import deepcopy
    examples = []
    for key, target, value, reason in [
            ("upper_screw", ["window","driver_2","verdict"], "blocked", "bezel obstruction"),
            ("mic_cover", ["geometry","clearances","mic_axis_mm3"], [0., 3., 0.], "air path"),
            ("screw_end", ["thread","length_mm"], 6., "thread runout"),
            ("cone_budget", ["preload","open_two","feasible"], True, "preload boundary"),
            ("slot_short", ["locator","guide_only","review_slot_adverse","residual_mm"], -.05, "locating pin extremes"),
            ("wet", ["sealed","waterproof"], True, "unearned release"),
            ("camera", ["attachment","candidate_camera_g"], 180., "accessory mass")]:
        bad = deepcopy(data)
        obj = bad
        for t in target[:-1]:
            obj = obj[t]
        if obj[target[-1]] == value:
            raise ValueError(("unchanged test",key))
        obj[target[-1]] = value
        try:
            verify(bad)
        except ValueError as err:
            if str(err) != reason:
                raise
            examples.append({"case":key,"message":reason})
        else:
            raise ValueError(("bad retention accepted",key))
    return examples


def main(root, folder, scratch):
    hw = read(scratch / "hardware.json")
    seat = read(root / "Service/assembly.json")
    g = seat["layout"]["layout"]
    gap = evaluate_bay(g["face"], g["cover"], g["insert_stop"])
    if hw["source"] != sha(root / "BeniStudy.FCStd"):
        raise ValueError("wrong head")
    info = dict(inputs=SOURCES, geometry=hw, release=False, attachment=accessories(hw),
                window=fixture_paths(folder, scratch, hw), bolts=fastener_options(g, hw),
                thread=penetration(g, hw), locator=fit_guides(seat["layout"], gap),
                sealed=sealing(hw), preload=constraint_cases())
    packaged(scratch / "review.json", info)
    verify(info)
    info["controls"] = test_controls(info)
    out = root / "assembly"
    for key, part in (("fixture", "RoofFit"), ("bezel","ServiceBezel"), ("blank","TapBlank")):
        for ext, field in ((".FCStd","fcstd"),(".step","step")):
            src = scratch / "hardware" / (part+ext)
            file = out / src.name
            if sha(src) != hw[key][field]:
                raise ValueError("changed gauge")
            if file.exists() and sha(file) != sha(src):
                raise FileExistsError(file)
            if not file.exists():
                shutil.copyfile(src, file)
            if sha(file) != sha(src):
                raise ValueError("copy failed")
    packaged(out / "retention.json", info)
    verify(read(out / "retention.json"))
    print("seated",info["thread"]["length_mm"],info["preload"]["window_four"]["best"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("access", type=Path)
    parser.add_argument("scratch", type=Path)
    args = parser.parse_args()
    main(MODEL, args.access, args.scratch)
