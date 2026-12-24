from collections import Counter
from itertools import product
import json
import math
import os
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cad"))
from engineering_paths import archive, sha


def load_beam():
    folder = archive()
    if not os.environ.get("BENI_OPTICS_KERNELS"):
        os.environ["BENI_OPTICS_KERNELS"] = str(folder / "glass01")
    import prime_probe as tracer
    tracer.WORK = folder
    prior = folder / "assembly02/rays.npz"
    report = folder / "assembly02/rays.json"
    if sha(report) != sha(ROOT / "web/assets/models/checks/rays.json"):
        raise ValueError("reference optical run does not match publication")
    doc = json.loads(report.read_bytes())
    if not all(sha(folder / k / "assembly.FCStd") == h for k, h in doc["hashes"].items()):
        raise ValueError("source optical solids changed")
    deck, s = tracer.deck("lens05")
    with np.load(prior) as data:
        t, p, q = data["t"], data["p"], data["q"]
        rays, hits, _, ok, residual, gaps = tracer.aim(s, deck, t, p, q)
        if not np.allclose(data["path"], rays, rtol=0., atol=1.e-8):
            raise ValueError("ray path regression")
        if not (ok.all() and min(gaps) > 0 and data["admit"].all()):
            raise ValueError("pupil or stop exclusion")
    assert len(t) == 23 * doc["aperture_stations"] and len(np.unique(t)) == 23
    assert math.isclose(doc["diagonal_fov_deg"], 155.) and np.allclose(np.linalg.norm(hits[:, -1, 3:6], axis=1), 1.)
    return tracer, rays, t, dict(path_sha=sha(prior), model_sha=sha(ROOT / "cad/mfg_parts/optics/Prime.json"),
                                source_run_sha=sha(report), pupil_samples=doc["aperture_stations"],
                                radial_positions=len(np.unique(t)), max_aim_error=float(residual.max()),
                                aperture_margin=float(gaps.min()), field_diagonal_deg=doc["diagonal_fov_deg"])


def outside_window(yz, w, h, radius):
    q = np.abs(yz) - [w * .5 - radius, h * .5 - radius]
    d = np.linalg.norm(np.maximum(q, 0.), axis=1)
    return d + np.minimum(q.max(axis=1), 0.) - radius


def beam_xyz(rays, t):
    phi = math.atan2(3., 4.)
    azimuth = np.unique(np.r_[np.arange(360.) * np.pi / 180., phi, np.pi - phi, phi + np.pi, np.pi * 2 - phi])
    base = rays[:, -2, :]
    direction = rays[:, -1, :] - base
    direction /= np.linalg.norm(direction, axis=1)[:, None]
    for angle in azimuth:
        c, s = math.cos(angle), math.sin(angle)
        mask = (t * abs(c) <= .800001) & (t * abs(s) <= .600001)
        turn = np.array([[1., 0., 0.], [0., c, s], [0., -s, c]])
        yield angle, base[mask] @ turn, direction[mask] @ turn, (t[mask] == 1.)


def after_window(base, unit, x, thickness, n):
    inner = base + (x - base[:, 0:1]) * unit / unit[:, :1]
    inside = unit[:, 1:] / n
    tilt = np.sqrt(1. - (inside ** 2).sum(axis=1, keepdims=True))
    outer = inner + np.c_[np.full(len(unit), thickness), thickness * inside / tilt]
    recovered = np.c_[np.sqrt(1. - np.sum((inside * n) ** 2, axis=1)), inside * n]
    front = outer + (64. - outer[:, :1]) * recovered / recovered[:, :1]
    return inner, outer, front, np.abs(recovered - unit).max()


def obstructions():
    from assembly_sources import meshes
    from pose_catalog import model
    entries = model()[0]
    wanted = {"Head_Cowl_Ventral", "Head_Cowl_Dorsal", "Head_DiffuserL", "Head_DiffuserR",
              "Head_EyeL_Lip", "Head_EyeR_Lip", "Head_EyeR_Rim", "Head_EyeL_Rim"}
    triangles, names = [], []
    for job, r, v, f, _ in meshes(entries, keep=lambda k, j, p: k in wanted):
        points = v[f].astype(float) - [0., 0., 68.75]
        subset = points[points[:, :, 0].max(axis=1) >= 56.0]
        if len(subset):
            triangles.append(subset)
            names.extend([r["id"]] * len(subset))
    if not {"Head_Cowl_Ventral", "Head_Cowl_Dorsal"} <= set(names):
        raise ValueError("front cowl mesh missing")
    return np.concatenate(triangles), np.array(names)


def evaluate(layout):
    tracer, rays, t, info = load_beam()
    mesh, labels = obstructions()
    beams = list(beam_xyz(rays, t))
    a = np.concatenate([b for _, b, u, e in beams])
    u = np.concatenate([u for _, b, u, e in beams])
    at_corner = np.concatenate([e for _, b, u, e in beams])
    n = 1.5231
    sampled = int(len(beams))
    def assess(x, thickness, shift_yz, active, front, trace=False, case_n=n):
        rear, surface, out, back_error = after_window(a, u, x, thickness, case_n)
        v = outside_window(rear[:, 1:] - shift_yz, *active)
        w = outside_window(surface[:, 1:] - shift_yz, *front)
        bad = (v >= 0.) | (w >= 0.)
        hits = Counter()
        if trace:
            for start, stop in ((rear, surface), (surface, out)):
                ray_id, _ = tracer.cast(mesh, np.stack([start, stop], axis=1))
                hits.update(labels[ray_id[ray_id >= 0]].tolist())
                bad |= ray_id >= 0
        return dict(azimuths=sampled, rays=len(bad), shaded=int(bad.sum()), corner_total=int(at_corner.sum()),
                    corner_admitted=int((at_corner & ~bad).sum()), inner_margin_mm=round(float(-v.max()), 6),
                    outer_margin_mm=round(float(-w.max()), 6), carrier_obstructions=dict(hits) if trace else None,
                    max_rotation_error=float(back_error))
    x, h = layout["glass_x"], layout["cover"]
    window = (layout["clear_w"], layout["clear_h"], .62)
    outer = (layout["collar_w"], layout["collar_h"], 1.16)
    naive = assess(x, h, [0., 0.], (9.20, 9.20, 4.60), outer)
    nominal = assess(x, h, [0., 0.], window, outer, True)
    loose = []
    for dx, dy, dz in product((-.06, .06), (-.10, .10), (-.10, .10)):
        case = assess(x + dx, h + .02, [dy, dz], (window[0] - .08, window[1] - .08, .64),
                      (outer[0] - .08, outer[1] - .08, 1.18), False, n - .0015)
        loose.append(dict(dx=dx, dy=dy, dz=dz, **case))
    if naive["corner_admitted"] >= nominal["corner_total"] or not naive["shaded"]:
        raise ValueError("ineffective narrow aperture injection")
    if nominal["shaded"] or any(q["shaded"] for q in loose):
        raise ValueError(("blocked rays", nominal, max(loose, key=lambda q: q["shaded"])))
    inc = abs(u[:, 0])
    trans = np.sqrt(1 - (1. - inc * inc) / n ** 2)
    rs = ((inc - n * trans) / (inc + n * trans)) ** 2
    rp = ((n * inc - trans) / (n * inc + trans)) ** 2
    first = ((1. - rs) ** 2 + (1. - rp) ** 2) / 2
    return dict(reference=info, medium="SCHOTT D 263 T eco", d_line_index=n, wavelength_nm=588, naive_round_9p2=naive,
                new_aperture_mm=window, projective_face_mm=outer, nominal=nominal, tolerance_endpoints=loose,
                tolerance_scope="assumed budget. outer thickness +0.02, index -0.0015 and full profile spans -0.08 at eight offsets",
                double_interface_first_pass_fraction=dict(axial=round(float(first[inc.argmax()]), 6),
                                                         diagonal=round(float(first[inc.argmin()]), 6)),
                scope="uncoated parallel plate, unpolarized direct beam, no absorption, scattering, flare, finite focus, MTF or wear test")


if __name__ == "__main__":
    print(json.dumps(evaluate(json.loads(Path(sys.argv[1]).read_bytes())), ensure_ascii=False, indent=2))
