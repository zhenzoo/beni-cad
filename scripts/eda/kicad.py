from coupon import (CENTRE, DRILLS, FAULT, HEIGHT, MIN_GAP, NAME, PINS, REFS, ROWS,
                    THICKNESS, TRACK, board_width, contact, dump, net, placed, point, uid, width, write)

LOC = 100
LIB = "TestJF"
SHEET = uid("sheet")
FONT = "(effects (font (size 1.27 1.27)))"
TABLE = '(version 7) (lib (name "TestJF")(type "KiCad")(uri "${{KIPRJMOD}}/TestJF.{}")(options "")(descr ""))'


def symbol(name):
    data = [f"""(symbol "{name}" (pin_names (offset 1.016) hide)
     (in_bom yes) (on_board yes)
     (property "Reference" "J" (at 0 36.83 0) {FONT})
     (property "Value" "{NAME}" (at 0 -36.83 0) {FONT})
     (property "Footprint" "{LIB}:{NAME}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
     (symbol "{NAME}_0_1"
       (rectangle (start -3.81 34.29) (end 3.81 -34.29)
        (stroke (width 0.254) (type default)) (fill (type background))))
     (symbol "{NAME}_1_1" """.rstrip()]
    for i in PINS:
        y = point(2.54*(14-i))
        data.append(f"""(pin passive line (at 7.62 {y} 180) (length 3.81)
          (name "P{i:02}" {FONT}) (number "{i}" {FONT}))""")
    return "\n".join(data + ["))"])


def schematic(path, case):
    write(path / "sym-lib-table", "(sym_lib_table " + TABLE.format("kicad_sym") + ")")
    version = '(version 20231120) (generator "beni_jf27")'
    write(path / f"{LIB}.kicad_sym", f"(kicad_symbol_lib {version}\n{symbol(NAME)})")
    label = f"{LIB}:{NAME}"
    data = [f"""(kicad_sch {version}
      (uuid {SHEET}) (paper "A4") (title_block (title "JF27 / TEST ONLY"))
      (lib_symbols {symbol(label)})"""]
    for n, ref in enumerate(REFS):
        x = ("119.38", "177.8")[n]
        pts = "\n".join(f'(pin "{i}" (uuid {uid(ref+"pin"+str(i))}))' for i in PINS)
        footprint = label + ("Test" if case == "swap" and n else "")
        data.append(f"""(symbol (lib_id "{label}") (at {x} 96.52 {n*180}) (unit 1)
         (in_bom yes) (on_board yes) (dnp no) (uuid {uid(ref)})
         (property "Reference" "{ref}" (at {x} 59.69 0) {FONT})
         (property "Value" "{NAME}" (at {x} 133.35 0) {FONT})
         (property "Footprint" "{footprint}" (at {x} 96.52 0) (effects (font (size 1.27 1.27)) hide))
         {pts}
         (instances (project "{NAME}" (path "/{SHEET}" (reference "{ref}") (unit 1)))))""")
    for i in PINS:
        if case == "erc" and i == FAULT:
            continue
        y1 = point(96.52 + (i-14)*2.54)
        y2 = point(96.52 + (14-contact(i, case, "J2"))*2.54)
        data.append(f"""(wire (pts (xy 127 {y1}) (xy 170.18 {y2}))
          (stroke (width 0) (type default)) (uuid {uid('wire'+str(i))}))
          (label "{net(i)}" (at 127 {y1} 0)
          (effects (font (size 1.05 1.05)) (justify left bottom)) (uuid {uid('label'+str(i))}))""")
    data.append('(sheet_instances (path "/" (page "1"))))')
    write(path / (NAME + ".kicad_sch"), "\n".join(data))


def footprint(ref, case, lands, installed):
    n = REFS.index(ref)
    tag = NAME + ("Test" if case == "swap" and n else "")
    full = f"{LIB}:{tag}" if installed else tag
    header = (f'(layer "F.Cu") (uuid {uid("fp"+ref)}) (at {point(LOC+CENTRE)} {point(LOC-ROWS[n])} {n*180})'
              if installed else '(version 20240108) (generator "beni_jf27") (layer "F.Cu")')
    reference = ref if installed else "REF**"
    data = [f"""(footprint "{full}" {header}
      (property "Reference" "{reference}" (at 0 1.55 {n*180 if installed else 0}) (layer "F.SilkS")
       (effects (font (size 0.9 0.9) (thickness 0.15))))
      (property "Value" "{NAME}" (at 0 -1.6) (layer "F.Fab") hide
       (effects (font (size 1 1) (thickness 0.15))))"""]
    if installed:
        data.append(f'(path "/{uid(ref)}") (sheetname "Root") (sheetfile "{NAME}.kicad_sch")')
    data.append("(attr smd)")
    for row in lands:
        i = row["pin"]
        pin = contact(i, case, ref)
        dx = point((-1 if n else 1)*row["x"])
        link = f'(net {i} "/{net(i)}") (pintype "passive") (uuid {uid(ref+"pad"+str(pin))})' if installed else ""
        data.append(f"""(pad "{pin}" smd rect (at {dx} 0 {180*n if installed else 0})
           (size {row["w"]} {row["h"]}) (layers "F.Cu" "F.Paste" "F.Mask") {link})""")
    return tag, "\n".join(data + [")"])


def pcb(path, case, lands):
    write(path / "fp-lib-table", "(fp_lib_table " + TABLE.format("pretty") + ")")
    data = [f"""(kicad_pcb (version 20240108) (generator "beni_jf27")
     (general (thickness {THICKNESS})) (paper "A4")
     (layers (0 "F.Cu" signal) (31 "B.Cu" signal)
        (34 "B.Paste" user "B.Paste") (35 "F.Paste" user "F.Paste")
        (36 "B.SilkS" user "B.Silkscreen") (37 "F.SilkS" user "F.Silkscreen")
        (38 "B.Mask" user "B.Mask") (39 "F.Mask" user "F.Mask")
        (44 "Edge.Cuts" user) (48 "B.Fab" user) (49 "F.Fab" user))
     (setup (pad_to_mask_clearance 0.04) (aux_axis_origin {LOC} {LOC}))
     (net 0 "")"""]
    for i in PINS:
        data.append(f'(net {i} "/{net(i)}")')
    for ref in REFS:
        tag, fp = footprint(ref, case, lands, False)
        file = path / (LIB + ".pretty") / (tag + ".kicad_mod")
        if not file.exists():
            write(file, fp)
        data.append(footprint(ref, case, lands, True)[1])
    for n, (x, y) in enumerate(DRILLS):
        data.append(f"""(footprint "Hole2mm" (layer "F.Cu") (uuid {uid('hole'+str(n))})
          (at {point(LOC+x)} {point(LOC-y)})
          (property "Reference" "H{n+1}" (at 0 0) (layer "F.SilkS") hide
           (effects (font (size 1 1) (thickness 0.15))))
          (attr board_only exclude_from_pos_files exclude_from_bom)
          (pad "" np_thru_hole circle (at 0 0) (size 2 2) (drill 2) (layers "*.Cu" "*.Mask")))""")
    data.append(f"""(gr_rect (start {LOC} {point(LOC-HEIGHT)}) (end {point(LOC+board_width(case))} {LOC})
         (stroke (width 0.05) (type solid)) (fill none) (layer "Edge.Cuts") (uuid {uid("rim")}))""")
    for row in lands:
        i = row["pin"]
        if case == "open" and i == FAULT:
            continue
        x = point(LOC + placed(row))
        data.append(f"""(segment (start {x} {LOC-ROWS[0]}) (end {x} {LOC-ROWS[1]})
         (width {width(i, case)}) (layer "F.Cu") (net {i}) (uuid {uid("track"+str(i))}))""")
    write(path / (NAME + ".kicad_pcb"), "\n".join(data + [")"]))


def generate(path, source, case, cli):
    path.mkdir(parents=True)
    project = path / (NAME + ".kicad_pro")
    limits = dict(min_clearance=MIN_GAP, min_track_width=0.15, min_copper_edge_clearance=0.3,
                  min_hole_clearance=0.2, min_hole_to_hole=0.35)
    dump(project, {"board": {"design_settings": {"rules": limits}},
                   "meta": {"filename": project.name, "version": 1},
                   "net_settings": {"classes": [dict(name="Default", clearance=MIN_GAP, track_width=TRACK)],
                                    "meta": {"version": 3}},
                   "sheets": [[SHEET, "Root"]]})
    schematic(path, case)
    pcb(path, case, source["lands"])
    return project
