import argparse
import json
from pathlib import Path

from pilot_access import ROOT_DIR, BAY, REFERENCE, start, probes, shifted, volume
from pilot_common import App, digest, bounds
from pilot_pack import read
from pilot_preview import stream


def collect(folder):
    f, stack = start(folder, None)
    access = read(folder / "assembly/access.json")
    checks = access["paths"]["checks"]
    if access["release"] or access["exact"]["assembly"] != digest(f):
        raise ValueError("changed path inputs")
    doc = App.openDocument(str(f))
    try:
        doc.recompute()
        inverse = doc.getObject("Beni_Root").getGlobalPlacement().inverse()
        def geo(k):
            ob = doc.getObject(k)
            if not ob.Visibility or not ob.isValid():
                raise ValueError(k)
            shape = ob.Shape.copy()
            shape.Placement = inverse.multiply(ob.getGlobalPlacement())
            return shape
        wall, carrier = [geo(k) for k in ("BayRevision", "PDB_Carrier_Board")]
        board = geo("ServiceBoard")
        solids = [bounds(v) for v in geo("CameraContacts").Solids]
        pins = sorted([[(lo + hi) / 2 for lo, hi in zip(a, b)] for a, b in solids])
        tip = geo("UpperFeet")
        lands = sorted([v.CenterOfMass.y for v in tip.Solids])
    finally:
        App.closeDocument(doc.Name)
    groups = {k: v for k, v in probes() if k in ("P95_plug_12_0", "P95_neck", "press", "gct", "loom")}
    a = groups["P95_plug_12_0"]
    b = groups["P95_neck"]
    press = groups["press"]
    samples = [[d, shifted(b["index"], -d).distToShape(wall)[0]] for d in (0., 1., 2., 3., 4., 5., 6., 7., 8., 9., 10., 12., 24., 36., 52.)]
    clearance = min(s for t, s in samples)
    base = board.distToShape(carrier)[0]
    if clearance + .001 < checks["P95_neck"]["min_gap_mm"] or abs(base - checks["card_to_card"]["min_gap_mm"]) > .001:
        raise ValueError(("clearance", clearance, base))
    entries, errors = [], {}
    def show(k, obj, rgb):
        if obj.isNull() or not obj.isValid() or obj.Volume <= 0:
            raise ValueError(k)
        entries.append(dict(id=k, box=bounds(obj), volume=obj.Volume, rgb=rgb, mesh=stream(obj, .008)))
    def witness(name, test, active, passive, tool, obstacle):
        first = next(c for c in checks[test]["clashes"] if c["tool"] == tool and c["obstacle"] == obstacle)
        if first["shift"] != [0., 0., 0.] and name != "CrossBoard":
            raise ValueError(test)
        actual = shifted(active, *first["shift"]).common(passive)
        show(name, actual, "ff442b")
        errors[name] = dict(trial=test, offset=first["shift"], mesh_mm3=first["volume_mm3"], solid_mm3=actual.Volume)
        if abs(actual.Volume - first["volume_mm3"]) > max(.005, abs(actual.Volume) * .007):
            raise ValueError((name, errors[name]))
    witness("CrossBoard", "cassette_late", board, carrier, "ServiceBoard", "PDB_Carrier_Board")
    witness("CrossHand", "P95_plug_12_0_check", a["index"], wall, "index", "BayRevision")
    full, slim = groups["gct"]["barrel"], groups["loom"]["neck"]
    widths = [round(v.BoundBox.YLength, 6) for v in (full, slim)]
    if widths != [REFERENCE["width"], 8.] or abs(groups["gct"]["shell"].Volume - 0.) < .001:
        raise ValueError(("grip shapes", widths))
    show("BaselineGrip", full, "c78551")
    show("BaselineCable", groups["gct"]["cable"], "30383e")
    for k, obj in press.items():
        show("Press_" + k, obj, "83c4dd" if k == "stamp" else "b8c2c6")
    for k in ("thumb", "index", "palm"):
        diff = a[k].BoundBox.Center - b[k].BoundBox.Center
        restored = shifted(b[k], diff.x, diff.y, diff.z)
        if abs(volume(a[k], restored) - a[k].Volume) > 1.e-4:
            raise ValueError(("hand pose", k))
    if len(pins) != 40 or len(lands) != 18:
        raise ValueError("contact count")
    return dict(native=stack["check"]["sha"], paths=digest(folder / "assembly/access.json"),
                version=list(App.Version()[:3]), index_mm=clearance, samples=samples, board_mm=base,
                contacts=pins, pads=lands, grip_mm=widths,
                mouth_mm=BAY.mouth, witnesses=errors, components=entries)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("out", type=Path)
    opt = cli.parse_args()
    data = collect(ROOT_DIR)
    print(data["witnesses"], data["index_mm"], data["board_mm"])
    opt.out.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")), "utf8")
