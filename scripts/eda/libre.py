from datetime import datetime, timezone
from pathlib import Path
import shutil

from coupon import (CASES, CENTRE, DESIGN, DRILLS, FAULT, HEIGHT, MIN_GAP, NAME, PINS, REFS, ROWS,
                    THICKNESS, board_width, contact, net, point, require, uid, width, write)

HERE = Path(__file__).resolve().parent
DATE = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def key(stem, n):
    return uid(f"{stem}.{n}")


def fmt(q):
    s = point(q)
    return s if "." in s else s + ".0"


def polygon(layer, bounds):
    x, y, w, h = bounds
    board = layer == "brd_outlines"
    path = [(x, y), (x+w, y), (x+w, y+h), (x, y+h), (x, y)]
    style = "(width 0.0) (fill false) (grab_area false) (lock false)" if board else "(width 0.2) (fill false) (grab_area true)"
    vertices = [f"(vertex (position {fmt(px)} {fmt(py)}) (angle 0.0))" for px, py in path]
    return f"(polygon {uid(layer)} (layer {layer}) {style} " + " ".join(vertices) + ")"


def store(path, kind, title, data):
    part = {"dev": "device", "cmp": "component", "pkg": "package", "sym": "symbol"}[kind]
    folder = path / "library" / kind / uid(kind)
    write(folder / (".librepcb-" + kind), "2")
    metadata = f"""(librepcb_{part} {uid(kind)}
 (name "{title}") (description "27 contact test") (keywords "test")
 (author "Beni CAD") (version "1.0") (created {DATE})
 (deprecated false) (generated_by "")"""
    write(folder / (part + ".lp"), "\n".join((metadata, *data, ")")))


def make_library(path, lands, case):
    pins = ["(grid_interval 2.54)", polygon("sym_outlines", (-3.81, -34.29, 7.62, 68.58))]
    signals = ['(schematic_only false) (default_value "JF27") (prefix "J")']
    gate = [f"""(variant {uid('variant')} (norm "") (name "default") (description "")
        (gate {uid('gate')} (symbol {uid('sym')}) (position 0.0 0.0) (rotation 0.0) (required true) (suffix "")"""]
    package = [f"(assembly_type smt) (grid_interval 0.05) (min_copper_clearance {MIN_GAP})"]
    footprint = [f"""(footprint {uid('footprint')} (name "JF27") (description "")
        (3d_position 0.0 0.0 0.0) (3d_rotation 0.0 0.0 0.0)"""]
    device = [f"(component {uid('cmp')}) (package {uid('pkg')})"]
    for row in lands:
        i = row["pin"]
        pin, signal, pad = (key(k, i) for k in ("pin", "signal", "pad"))
        pins.append(f"""(pin {pin} (name "{i}")
         (position 7.62 {fmt((14-i)*2.54)}) (rotation 180.0) (length 3.81)
         (name_position 5.08 0.0) (name_rotation 0.0) (name_height 1.65) (name_align left center))""")
        signals.append(f"""(signal {signal} (name "{i}") (role passive)
         (required true) (negated false) (clock false) (forced_net ""))""")
        gate.append(f"(pin {pin} (signal {signal}) (text pin))")
        package.append(f'(pad {pad} (name "{i}"))')
        footprint.append(f"""(pad {pad} (side top) (shape roundrect)
         (position {fmt(row['x'])} 0.0) (rotation 0.0) (size {fmt(row['w'])} {fmt(row['h'])}) (radius 0.0)
         (stop_mask auto) (solder_paste auto) (clearance 0.0) (function standard) (package_pad {pad}))""")
        device.append(f"(pad {pad} (optional false) (signal {signal}))")
    store(path, "sym", NAME, pins)
    store(path, "cmp", NAME, signals + gate + ["))"])
    store(path, "pkg", NAME, package + footprint + [")"])
    store(path, "dev", NAME, device)
    if case == "swap":
        alt = path / "library/pkg" / uid("alt")
        here = path / "library/pkg" / uid("pkg")
        text = (here / "package.lp").read_text("utf-8")
        first, second = (f"(position {fmt(v)} 0.0)" for v in (0.0, 0.4))
        require(text.count(first) == 1 and text.count(second) == 1, "target lands")
        text = text.replace(first, "SWAP_PAD").replace(second, first).replace("SWAP_PAD", second)
        write(alt / ".librepcb-pkg", "2")
        write(alt / "package.lp", text.replace(uid("pkg"), uid("alt")).replace('name "JF27"', 'name "JF27Test"'))
        txt = (path / "library/dev" / uid("dev") / "device.lp").read_text("utf-8")
        folder = path / "library/dev" / uid("altdev")
        write(folder / ".librepcb-dev", "2")
        write(folder / "device.lp", txt.replace(uid("pkg"), uid("alt")).replace(uid("dev"), uid("altdev")))


def make_files(path, cli):
    write(path / ".librepcb-project", "2")
    write(path / (NAME + ".lpp"), "LIBREPCB-PROJECT")
    write(path / "project/metadata.lp", f"""(librepcb_project_metadata {uid('project')}
    (name "{DESIGN}") (author "Beni CAD") (version "test") (created {DATE}))""")
    write(path / "project/settings.lp", """(librepcb_project_settings
     (library_locale_order (locale "en_US")) (library_norm_order)
     (custom_bom_attributes) (default_lock_component_assembly false))""")
    shutil.copyfile(HERE / "jobs.lp", path / "project/jobs.lp")
    fonts = path / "resources/fontobene"
    fonts.mkdir(parents=True)
    shutil.copyfile(cli.parent.parent / "share/librepcb/fontobene/newstroke.bene", fonts / "newstroke.bene")
    write(path / "circuit/erc.lp", "(librepcb_erc)")
    write(path / "schematics/schematics.lp", '(librepcb_schematics (schematic "schematics/main/schematic.lp"))')
    write(path / "boards/boards.lp", '(librepcb_boards (board "boards/default/board.lp"))')


def generate(path, source, case, cli):
    require(case in CASES, case)
    path.mkdir(parents=True)
    make_files(path, cli)
    make_library(path, source["lands"], case)
    circuit = [f"""(librepcb_circuit (variant {uid('build')} (name "TEST") (description ""))
      (netclass {uid('default')} (name "default") (default_trace_width inherit)
       (default_via_drill_diameter inherit) (min_copper_copper_clearance 0.0)
       (min_copper_width 0.0) (min_via_drill_diameter 0.0))"""]
    scheme = [f'(librepcb_schematic {uid("sheet")} (name "JF27") (grid (interval 2.54) (unit millimeters))']
    rules = (HERE / "rules.lp").read_text("utf-8")
    for k, v in (("thickness", THICKNESS), ("min_copper_copper_clearance", MIN_GAP)):
        require(f"({k} {v})" in rules, k)
    board = [f"(librepcb_board {uid('board')}", rules, polygon("brd_outlines", (0.0, 0.0, board_width(case), HEIGHT))]
    for x, y in DRILLS:
        board.append(f"""(hole {key('hole', x)} (diameter 2.0) (stop_mask auto) (lock false)
                    (vertex (position {fmt(x)} {fmt(y)}) (angle 0.0)))""")
    links = {ref: [] for ref in REFS}
    for i in PINS:
        disconnected = case == "erc" and i == FAULT
        line = key("net", i)
        j = contact(i, case, "J2")
        for ref, pin in zip(REFS, (i, j)):
            links[ref].append(f"(signal {key('signal', pin)} (net {'none' if disconnected else line}))")
        if disconnected:
            continue
        circuit.append(f'(net {line} (auto false) (name "{net(i)}") (netclass {uid("default")}))')
        scheme.append(f"""(netsegment {key('segment', i)} (net {line})
          (line {key('wire', i)} (width 0.15875)
            (from (symbol {uid('symJ1')}) (pin {key('pin', i)}))
            (to (symbol {uid('symJ2')}) (pin {key('pin', j)}))))""")
        if case == "open" and i == FAULT:
            continue
        board.append(f"""(netsegment {key('copper', i)} (net {line})
          (trace {key('track', i)} (layer top_cu) (width {width(i, case)})
            (from (device {uid('J1')}) (pad {key('pad', i)}))
            (to (device {uid('J2')}) (pad {key('pad', j)}))))""")
    for n, ref in enumerate(REFS):
        device = uid("altdev" if case == "swap" and n else "dev")
        circuit.append(f"""(component {uid(ref)} (lib_component {uid('cmp')}) (lib_variant {uid('variant')})
          (name "{ref}") (value "{NAME}") (lock_assembly false)
          (device {device} (variant {uid('build')})) {' '.join(links[ref])})""")
        xx = fmt(50.8 + n*50.8)
        scheme.append(f"""(symbol {uid('sym'+ref)} (component {uid(ref)}) (lib_gate {uid('gate')})
          (position {xx} 50.8) (rotation {n*180}.0) (mirror false)
          (text {uid('tag'+ref)} (layer sym_names) (height 2.5) (align center bottom)
          (position {xx} 86.36) (rotation 0.0) (lock false) (value "{{{{NAME}}}}")))""")
        board.append(f"""(device {uid(ref)} (lib_device {device}) (lib_footprint {uid('footprint')})
          (lib_3d_model none) (position {fmt(CENTRE)} {fmt(ROWS[n])}) (rotation {n*180}.0)
          (flip false) (lock false) (glue false))""")
    for rel, data in (("circuit/circuit.lp", circuit), ("schematics/main/schematic.lp", scheme), ("boards/default/board.lp", board)):
        write(path / rel, "\n".join(data + [")"]))
    return path / (NAME + ".lpp")
