import argparse
import json
import math
from pathlib import Path

from pilot_access import App, ROOT_DIR, Part, V, X, Y, read, bounds, digest, separation, shifted
from pilot_stop import Stop, blanks, sector, unite, limiter, yawed, joint_limits
from pilot_reducer import retained


def latch(path):
    fixture = read(path / "fixture.json")
    def body(k):
        file = path / "scene" / (k + ".brep")
        if digest(file) != fixture["objects"][k]["shape"]:
            raise ValueError("stale latch")
        shape = Part.Shape()
        shape.read(str(file))
        return shape
    def plane(b, x, side):
        found = [f for f in b.Faces if isinstance(f.Surface, Part.Plane)
                 and side*f.CenterOfMass.y > 20 and abs(f.CenterOfMass.x - x) < .0005
                 and f.Area > 20 and abs(f.normalAt(0., 0.).x) > .99999]
        if len(found) != 1:
            raise ValueError(("contact", x, side, len(found)))
        return found[0]
    cover, rows = body("BayRevision"), {}
    for label, side in (("Left", 1), ("Right", -1)):
        tab = body("Battery_QuickRelease_Latch" + ("" if side == 1 else "_Right"))
        t = plane(tab, -64.23, side)
        b = plane(cover, -64.42, side)
        if t.normalAt(0., 0.).x * b.normalAt(0., 0.).x > -.99999:
            raise ValueError("parallel push")
        dx = b.CenterOfMass.x - t.CenterOfMass.x
        samples = []
        for press in (0., .32, .86, 1.12, 1.47, 1.72):
            m = shifted(t, dx, -side * press).common(b)
            samples.append(dict(press_mm=press, flat_mm2=m.Area, midpoint_mm=list(m.CenterOfMass) if m.Area else None))
        rows[label] = dict(end_float_mm=-dx, faces_mm=[bounds(t),bounds(b)], samples=samples)
    return rows


def mount(root, info):
    source = root / "assembly/RoofFit.FCStd"
    if digest(source) != info["geometry"]["fixture"]["fcstd"]:
        raise ValueError("wrong roof")
    doc = App.openDocument(str(source))
    try:
        doc.recompute()
        bodies = [doc.getObject(k).Shape for k in ("Bridge", "FastenL", "FastenR")]
        solids = [s for t in bodies for s in t.Solids]
        volume = sum(t.Volume for t in solids)
        cog = sum((t.CenterOfMass*t.Volume for t in solids), V())*(1./volume)
        gyration = sum(s.MatrixOfInertia.A22 + s.Volume*((s.CenterOfMass.x-cog.x)**2+(s.CenterOfMass.z-cog.z)**2)
                       for s in solids)/volume
        pad = doc.getObject("Head_FinL_Pad").Shape
        radii = sorted(set(round(f.Surface.Radius,5) for f in pad.Faces if isinstance(f.Surface,Part.Cylinder)))
        flat = max(f.Area for f in pad.Faces if isinstance(f.Surface,Part.Plane) and abs(f.normalAt(0,0).y)>.99)
        return dict(volume_centre_mm=list(cog), volume_mm3=volume, rad2_mm2=gyration, pad_radii_mm=radii, largest_pad_flat_mm2=flat,
                    camera_line_mm=[bounds(bodies[0])[0][0]+11., 0., bounds(bodies[0])[1][2]-6.])
    finally:
        App.closeDocument(doc.Name)


def meeting(a,b):
    rows = []
    for fa in a.Faces:
        if not isinstance(fa.Surface, Part.Plane) or abs(fa.normalAt(0,0).y)>.001:
            continue
        for fb in b.Faces:
            if not isinstance(fb.Surface, Part.Plane) or fa.normalAt(0,0).dot(fb.normalAt(0,0))>-.99999:
                continue
            patch = fa.common(fb)
            if patch.Area > 1.e-7:
                q = patch.CenterOfMass
                rows.append(dict(area_mm2=patch.Area, radius_mm=math.hypot(q.x,q.z), height_mm=patch.BoundBox.YLength))
    if len(rows)!=1:
        raise ValueError(("wrong number of stop faces",rows))
    return rows[0]


def stop_trial(lower, upper):
    g = Stop()
    parts = blanks(g)
    stop = sector(43.77, g.race_face+g.gap_axial, 20.22, lower, math.pi, g.lug)
    toe = sector(g.dog_face-g.gap_axial, 48.36, upper, 21.78, math.pi, g.lug)
    ring = unite([parts["neutral"],stop,toe])
    if not ring.isValid() or len(ring.Solids)!=1:
        raise ValueError("interrupted ring")
    runs = []
    for angle in (-274.,-272.,-270.,270.,272.,274.):
        theta = math.radians(angle)
        state = math.copysign(min(g.free,abs(theta)-g.free),theta)
        surfaces = [(yawed(stop,state), parts["static_dog"]), (yawed(toe,state),yawed(parts["driven_dog"],theta))]
        interfaces = {}
        for k,(a,b) in zip(("stationary","moving"), surfaces):
            collision = separation(a,b)
            if abs(angle)==272:
                collision.update(meeting(a,b))
            interfaces[k] = collision
        runs.append(dict(angle=angle, accepted=limiter(theta,0.) is not None, **interfaces))
    neighbours = {k: separation(ring, retained(k)) for k in ("Hip_Journal", "Hip_Journal_Clip", "Thigh_Hip_Shoulder",
                 "Thigh_Hip_Dust_Seal", "Hip_Flange_Screws", "Hip_Pulley_Shear_Dowels")}
    return dict(lower_r_mm=lower, upper_r_mm=upper, overlap_race_mm3=stop.common(parts["lower_shelf"]).Volume,
                overlap_driver_mm3=toe.common(parts["driver_sleeve"]).Volume, radial_gap_mm=[g.race_r-lower,upper-g.boss_r],
                neighbours=neighbours, axial_gap_mm=g.gap_axial, volume_mm3=ring.Volume, dog_deg=g.dog,
                base_r_mm=[g.race_r,g.boss_r], windows=runs)


def main(root, path, out):
    if digest(root / "BeniStudy.FCStd")!=read(path / "fixture.json")["assembly"]:
        raise ValueError("wrong assembly")
    g = Stop()
    info = read(root / "assembly/retention.json")
    locks = latch(path)
    print(locks["Left"]["samples"][0],flush=True)
    top = mount(root,info)
    print(top,flush=True)
    data = dict(assembly=digest(root / "BeniStudy.FCStd"), latch=locks, roof=top, range_rad=joint_limits(),
                stop_span_deg=math.degrees(g.span),
                stop=[stop_trial(*pair) for pair in ((21.23,20.97),(21.35,20.84),(21.56,20.63))])
    print(data["stop"][0]["windows"][1],flush=True)
    out.write_text(json.dumps(data, sort_keys=True, allow_nan=False),encoding="utf8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("scratch",type=Path)
    cli.add_argument("out",type=Path)
    cli.add_argument("--root",type=Path,default=ROOT_DIR)
    opts = cli.parse_args()
    main(opts.root,opts.scratch,opts.out)
