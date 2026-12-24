from dataclasses import dataclass, field
import json
import uuid

from coupon import dump, require, write


LIB = "BeniPrototype"
EFFECT = "(effects (font (size 1.05 1.05)))"
GHOST = "(effects (font (size 1.05 1.05)) hide)"
STROKE = "(stroke (width 0.254) (type default))"
EMPTY = "(fill (type none))"


def val(x):
    return f"{round(x, 6):g}" if round(x, 6) == int(x) else f"{x:.6f}".rstrip("0").rstrip(".")


def xy(p):
    return " ".join(val(x) for x in p)


def grid(x, y):
    return xy((x*2.54, y*2.54))


def quote(s):
    return json.dumps(str(s), ensure_ascii=False)


def add(p, q):
    return (round(p[0]+q[0], 6), round(p[1]+q[1], 6))


@dataclass(frozen=True)
class Pad:
    n: str
    x: float
    y: float
    w: float
    h: float
    kind: str = "smd"
    shape: str = "rect"
    drill: tuple = ()
    radius: float = 0


@dataclass
class Part:
    ref: str
    value: str
    order: str
    package: str
    mount: tuple
    refxy: tuple
    pads: list
    nets: dict
    symbol: str
    sheet: tuple
    style: str
    pins: list
    bound: tuple
    extra: tuple = ()
    model: str = ""
    pin_type: dict = field(default_factory=dict)
    draw_ref: bool = True

    def point(self, pin):
        found = [(p.x, p.y) for p in self.pads if p.n == pin]
        require(len(found) == 1, ("ambiguous pad", self.ref, pin))
        return add(self.mount, found[0])

    def body(self):
        x, y, w, h = self.bound
        return (*add(self.mount, (x, y)), w, h)

    def terminal(self, key):
        row, = [(dx, dy, a) for n, _, dx, dy, a in self.pins if n == key]
        return (*add(self.sheet, row[:2]), row[2])


def line(points):
    return "(polyline (pts " + " ".join("(xy "+grid(x, y)+")" for x, y in points) + f") {STROKE} {EMPTY})"


def symbol_body(c):
    if c.style in ("socket", "target", "ic"):
        xs = [x for n, s, x, y, a in c.pins]
        ys = [y for n, s, x, y, a in c.pins]
        w = max(abs(x) for x in xs)-1
        top, bottom = max(ys)+1, min(ys)-1
        return [f"(rectangle (start {grid(-w,top)}) (end {grid(w,bottom)}) {STROKE} (fill (type background)))"]
    if c.style == "resistor":
        return [f"(rectangle (start -1.05 2.54) (end 1.05 -2.54) {STROKE} {EMPTY})"]
    if c.style == "capacitor":
        return [line([(-.9, .24), (.9, .24)]), line([(-.9, -.24), (.9, -.24)]),
                line([(0, 1), (0, .24)]), line([(0, -1), (0, -.24)])]
    if c.style == "bidir":
        return [line([(-.7, .95), (.7, .95), (0, 0), (-.7, .95)]),
                line([(-.7, -.95), (.7, -.95), (0, 0), (-.7, -.95)]),
                line([(-.7, -.2), (-.7, 0), (.7, 0), (.7, .2)]),
                line([(0, 1), (0, .95)]), line([(0, -1), (0, -.95)])]
    if c.style == "probe":
        return [f"(circle (center 0 1.27) (radius 1.27) {STROKE} {EMPTY})"]
    raise ValueError(c.style)


def props(c, full, origin):
    x, y = origin
    pitch = c.style in ("socket", "target", "ic")
    if pitch:
        offset = min(dy for n, s, dx, dy, a in c.pins)-2.9
        dx, dy = 0, offset
    elif c.style == "probe":
        dx, dy = 0, -2.4
    else:
        dx, dy = 3, -.5
    ref, value = (c.ref, c.value) if full else (c.ref[0], c.symbol)
    return [f'(property "Reference" "{ref}" (at {grid(x+dx,y+dy)} 0) {EFFECT})',
            f'(property "Value" {quote(value)} (at {grid(x+dx,y+dy+1)} 0) {EFFECT})',
            f'(property "Footprint" "{LIB}:{c.package}" (at {grid(x,y)} 0) {GHOST})',
            f'(property "MPN" {quote(c.order if full else "")} (at {grid(x,y)} 0) {GHOST})']


def symbol(c, installed):
    key = (LIB+":" if installed else "")+c.symbol
    marks = "" if c.style in ("socket", "target", "ic") else "(pin_numbers hide)"
    hidden = "" if not marks else " hide"
    result = [f'(symbol "{key}" {marks} (pin_names (offset 1.016){hidden}) (in_bom yes) (on_board yes)']
    result += props(c, False, (0, 0))
    result += [f'(symbol "{c.symbol}_0_1"', *symbol_body(c), ")", f'(symbol "{c.symbol}_1_1"']
    for pin, label, x, y, angle in c.pins:
        result.append(f'(pin {c.pin_type.get(pin,"passive")} line (at {grid(x,-y)} {angle}) (length 2.54)'
                      f' (name {quote(label)} {EFFECT}) (number {quote(pin)} {EFFECT}))')
    return "\n".join(result+["))"])


class Board:
    def __init__(self, name, title, width, height, inner_ground=False):
        self.name, self.title = name, title
        self.width, self.height = width, height
        self.loc = (100., 105.-height)
        self.origin = (100., 105.)
        self.thickness = 1.6
        self.plane = inner_ground
        self.components = {}
        self.wire = []
        self.legs = []
        self.drills = []
        self.vias = []
        self.silk = []
        self.sheet = self.id("root")
        self.clearance = .15
        self.edge = .30
        self.min_width = .15
        self.meta = {}
        self.exclusions = []
        self.bottom_exclusions = []
        self.plane_border = None
        self.plane_gap = .25

    def id(self, s):
        raw = uuid.uuid5(uuid.NAMESPACE_URL, f"beni/{self.name}/{s}")
        return str(uuid.UUID(bytes=raw.bytes, version=4))

    def put(self, c):
        require(c.ref not in self.components, c.ref)
        require(set(c.nets) == {n for n, *_ in c.pins} == {p.n for p in c.pads if p.n},
                ("pad vs pin", c.ref))
        self.components[c.ref] = c
        return c

    def wire_to(self, a, b, name=None):
        require(a != b, ("empty wire", a, b))
        uid = self.id("wire"+str(len(self.wire)))
        self.wire.append(f'(wire (pts (xy {grid(*a)}) (xy {grid(*b)})) (stroke (width 0) (type default)) (uuid {uid}))')
        if name:
            self.label(*a, name)

    def label(self, x, y, name, left=True):
        direction = "left" if left else "right"
        self.wire.append(f'(label {quote(name)} (at {grid(x,y)} 0)'
                         f' (effects (font (size 1.02 1.02)) (justify {direction} bottom))'
                         f' (uuid {self.id("label"+str(len(self.wire)))}))')

    def nc(self, x, y):
        self.wire.append(f'(no_connect (at {grid(x,y)}) (uuid {self.id("nc"+str(len(self.wire)))}))')

    def join(self, x, y):
        self.wire.append(f'(junction (at {grid(x,y)}) (diameter 0) (color 0 0 0 0)'
                         f' (uuid {self.id("junc"+str(len(self.wire)))}))')

    def note(self, x, y, label, size=1.32):
        self.wire.append(f'(text {quote(label)} (at {grid(x,y)} 0)'
                         f' (effects (font (size {size} {size})) (justify left bottom))'
                         f' (uuid {self.id("note"+str(len(self.wire)))}))')

    def net_labels(self, c, length=5):
        for pin, name in c.nets.items():
            x, y, angle = c.terminal(pin)
            if name is None:
                self.nc(x, y)
            else:
                require(angle in (0, 180), "unsupported side")
                left = angle == 180
                stop = x + (length if left else -length)
                self.wire_to((x, y), (stop, y))
                self.label(stop, y, name, left)

    def bus(self, name, pts):
        require(len(pts) >= 2, "missing endpoint")
        for a, b in zip(pts, pts[1:]):
            self.wire_to(a, b)
        self.label(*pts[0], name)
        for mid in pts[1:-1]:
            self.join(*mid)

    def trace(self, name, *pts, width=.2, side="F.Cu"):
        for a, b in zip(pts, pts[1:]):
            require(a != b, (name, a))
            self.legs.append((name, a, b, width, side))

    def via(self, name, at, size=.8, bore=.4):
        self.vias.append((name, at, size, bore))

    def hole(self, pt, bore):
        self.drills.append((pt, bore))

    def text(self, pt, caption, size=.9, angle=0, back=False):
        self.silk.append((pt, caption, size, angle, back))

    def schematic(self, dest):
        self.table(dest, "sym", ".kicad_sym")
        version = '(version 20231120) (generator "beni_prototype")'
        library = {}
        for part in self.components.values():
            pair = symbol(part, False), symbol(part, True)
            require(library.setdefault(part.symbol, pair) == pair, "inconsistent "+part.symbol)
        write(dest/(LIB+".kicad_sym"), "\n".join([f"(kicad_symbol_lib {version}",
              *(item[0] for item in library.values()), ")"]))
        data = [f'(kicad_sch {version} (uuid {self.sheet}) (paper "A4")',
                f'(title_block (title {quote(self.title)}) (rev "P0") (company "Beni   /   BENCH ONLY"))',
                '(lib_symbols', *(item[1] for item in library.values()), ')']
        for ref, c in self.components.items():
            data.append(f'(symbol (lib_id "{LIB}:{c.symbol}") (at {grid(*c.sheet)} 0) (unit 1)'
                        f' (in_bom yes) (on_board yes) (dnp no) (uuid {self.id(ref)})')
            data.extend(props(c, True, c.sheet))
            for n, *_ in c.pins:
                data.append(f'(pin {quote(n)} (uuid {self.id(ref+"pin"+n)}))')
            data.append(f'(instances (project "{self.name}" (path "/{self.sheet}"'
                        f' (reference "{ref}") (unit 1)))))')
        data.extend(self.wire)
        data.append('(sheet_instances (path "/" (page "1"))))')
        write(dest/(self.name+".kicad_sch"), "\n".join(data))

    def table(self, dest, tag, extension):
        write(dest/(tag+"-lib-table"),
              f'({tag}_lib_table (version 7) (lib (name "{LIB}") (type "KiCad")'
              f' (uri "${{KIPRJMOD}}/{LIB}{extension}") (options "") (descr "")))')

    def absolute(self, p):
        return xy(add(self.loc, p))

    def wire_name(self, c, pin):
        if c.nets[pin] is not None:
            return "/"+c.nets[pin]
        title, = [label for n, label, *_ in c.pins if n == pin]
        return f"unconnected-({c.ref}-{title}-Pad{pin})"

    def footprint(self, c, ids, installed):
        tag = (LIB+":" if installed else "") + c.package
        header = (f'(layer "F.Cu") (uuid {self.id("fp"+c.ref)}) (at {self.absolute(c.mount)})'
                  if installed else '(version 20240108) (generator "beni_prototype") (layer "F.Cu")')
        ref = c.ref if installed else "REF**"
        text = c.value if installed else c.package
        x, y, w, h = c.bound
        label = c.refxy if installed else (x, y-h/2-1)
        hidden = " hide" if not c.draw_ref else ""
        smd = "through_hole" if any(p.kind == "thru_hole" for p in c.pads) else "smd"
        out = [f'(footprint "{tag}" {header}',
               f'(property "Reference" "{ref}" (at {xy(label)}) (layer "F.SilkS"){hidden}'
               ' (effects (font (size 0.85 0.85) (thickness 0.14))))',
               f'(property "Value" {quote(text)} (at {val(x)} {val(y)}) (layer "F.Fab") hide'
               ' (effects (font (size 1 1) (thickness 0.15))))']
        if installed:
            out.append(f'(property "MPN" {quote(c.order)} (at 0 0) (layer "F.Fab") hide {EFFECT})')
            out.append(f'(path "/{self.id(c.ref)}") (sheetname "Root") (sheetfile "{self.name}.kicad_sch")')
        out.append(f'(attr {smd})')
        for layer, margin, thick in (("F.Fab", 0, .1), ("F.CrtYd", .25, .05)):
            low = (x-w/2-margin, y-h/2-margin)
            high = (x+w/2+margin, y+h/2+margin)
            if layer == "F.CrtYd":
                low = (min(low[0], min(p.x-p.w/2 for p in c.pads)-margin),
                       min(low[1], min(p.y-p.h/2 for p in c.pads)-margin))
                high = (max(high[0], max(p.x+p.w/2 for p in c.pads)+margin),
                        max(high[1], max(p.y+p.h/2 for p in c.pads)+margin))
            out.append(f'(fp_rect (start {xy(low)}) (end {xy(high)}) (stroke (width {thick}) (type solid))'
                       f' (fill none) (layer "{layer}"))')
        for i, p in enumerate(c.pads):
            layer = '"F.Cu" "F.Paste" "F.Mask"' if p.kind == "smd" else '"*.Cu" "*.Mask"'
            if p.kind == "smd" and c.style == "probe":
                layer = '"F.Cu" "F.Mask"'
            bits = [f'(pad "{p.n}" {p.kind} {p.shape} (at {val(p.x)} {val(p.y)}) (size {val(p.w)} {val(p.h)})']
            if p.drill:
                bits.append("(drill " + ("oval " if len(p.drill)==2 else "") + xy(p.drill) + ")")
            bits.append(f"(layers {layer})")
            if p.radius:
                bits.append(f"(roundrect_rratio {val(p.radius)})")
            if installed:
                if p.n:
                    key = self.wire_name(c, p.n)
                    bits.append(f'(net {ids[key]} "{key}")')
                    bits.append(f'(pintype "{c.pin_type.get(p.n,"passive")}")')
                bits.append(f'(uuid {self.id(c.ref+"pad"+str(i))})')
            out.append(" ".join(bits)+")")
        if c.model:
            out.append(f'(model "${{KIPRJMOD}}/models/{c.model}.step"'
                       ' (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))')
        return "\n".join(out+[")"])

    def pcb(self, folder):
        self.table(folder, "fp", ".pretty")
        names = sorted(set(self.wire_name(c, k) for c in self.components.values() for k in c.nets))
        ids = {net: n for n, net in enumerate(names, 1)}
        out = [f"""(kicad_pcb (version 20240108) (generator "beni_prototype")
          (general (thickness {self.thickness})) (paper "A4")
          (title_block (title {quote(self.title)}) (rev "P0") (company "Beni   /   BENCH ONLY"))
          (layers (0 "F.Cu" signal) (31 "B.Cu" signal)
           (34 "B.Paste" user "B.Paste") (35 "F.Paste" user "F.Paste")
           (36 "B.SilkS" user "B.Silkscreen") (37 "F.SilkS" user "F.Silkscreen")
           (38 "B.Mask" user "B.Mask") (39 "F.Mask" user "F.Mask")
           (40 "Dwgs.User" user "User.Drawings")
           (44 "Edge.Cuts" user) (46 "B.CrtYd" user "B.Courtyard") (47 "F.CrtYd" user "F.Courtyard")
           (48 "B.Fab" user) (49 "F.Fab" user))
          (setup (pad_to_mask_clearance 0.04) (aux_axis_origin {xy(self.origin)}))
          (net 0 "")"""]
        out.extend(f'(net {i} "{n}")' for n, i in ids.items())
        library = {}
        for c in self.components.values():
            fp = self.footprint(c, ids, False)
            require(library.setdefault(c.package, fp) == fp, "inconsistent footprint " + c.package)
            out.append(self.footprint(c, ids, True))
        for tag, fp in library.items():
            write(folder/(LIB+".pretty")/(tag+".kicad_mod"), fp)
        for i, (pt, size) in enumerate(self.drills, 1):
            out.append(f"""(footprint "NPTH_{size}" (layer "F.Cu") (uuid {self.id("H"+str(i))})
              (at {self.absolute(pt)})
              (property "Reference" "H{i}" (at 0 0) (layer "F.SilkS") hide {EFFECT})
              (attr board_only exclude_from_pos_files exclude_from_bom)
              (pad "" np_thru_hole circle (at 0 0) (size {size} {size}) (drill {size}) (layers "*.Cu" "*.Mask")))""")
        out.append(f'(gr_rect (start {xy(self.loc)}) (end {self.absolute((self.width,self.height))})'
                   f' (stroke (width 0.05) (type solid)) (fill none) (layer "Edge.Cuts") (uuid {self.id("edge")}))')
        for i, (pt, text, size, angle, back) in enumerate(self.silk):
            layer = "B.SilkS" if back else "F.SilkS"
            mirror = "(justify mirror)" if back else ""
            out.append(f'(gr_text {quote(text)} (at {self.absolute(pt)} {angle}) (layer "{layer}")'
                       f' (uuid {self.id("text"+str(i))}) (effects (font (size {size} {size}) (thickness 0.14)){mirror}))')
        for i, (net, a, b, width, side) in enumerate(self.legs):
            out.append(f'(segment (start {self.absolute(a)}) (end {self.absolute(b)})'
                       f' (width {val(width)}) (layer "{side}") (net {ids["/"+net]}) (uuid {self.id("line"+str(i))}))')
        for i, (net, p, size, bore) in enumerate(self.vias):
            out.append(f'(via (at {self.absolute(p)}) (size {val(size)}) (drill {val(bore)})'
                       f' (layers "F.Cu" "B.Cu") (net {ids["/"+net]}) (uuid {self.id("via"+str(i))}))')
        for i, contour in enumerate(self.exclusions+self.bottom_exclusions):
            poly = " ".join("(xy "+self.absolute(p)+")" for p in contour)
            rule_layers = '(layers "F.Cu" "B.Cu")' if i<len(self.exclusions) else '(layer "B.Cu")'
            out.append(f"""(zone (net 0) {rule_layers} (uuid {self.id("guard"+str(i))})
              (hatch edge 0.5) (connect_pads (clearance 0)) (min_thickness 0.15)
              (keepout (tracks not_allowed) (vias not_allowed) (pads allowed)
               (copperpour not_allowed) (footprints allowed))
              (fill (thermal_gap 0.3) (thermal_bridge_width 0.35)) (polygon (pts {poly})))""")
        if self.plane:
            border = self.plane_border or [(0, 0), (self.width, 0), (self.width, self.height), (0, self.height)]
            points = " ".join("(xy "+self.absolute(p)+")" for p in border)
            out.append(f"""(zone (net {ids['/GND']}) (net_name "/GND") (layer "B.Cu") (uuid {self.id("return")})
             (hatch edge 0.5) (connect_pads yes (clearance {self.plane_gap})) (min_thickness 0.20)
             (fill yes (thermal_gap 0.3) (thermal_bridge_width 0.35)) (polygon (pts {points})))""")
        write(folder/(self.name+".kicad_pcb"), "\n".join(out+[")"]))

    def save(self, dest):
        dest.mkdir(parents=True, exist_ok=False)
        file = self.name+".kicad_pro"
        limits = dict(min_clearance=self.clearance, min_track_width=self.min_width,
                      min_copper_edge_clearance=self.edge, min_hole_clearance=.25,
                      min_hole_to_hole=.35, min_via_annular_width=.15,
                      min_via_diameter=.6, min_through_hole_diameter=.3,
                      solder_mask_min_width=.075)
        dump(dest/file, dict(board=dict(design_settings=dict(rules=limits)),
                             meta=dict(filename=file, version=1),
                             net_settings=dict(classes=[dict(name="Default", clearance=self.clearance,
                                               track_width=.2, via_diameter=.8, via_drill=.4)], meta=dict(version=3)),
                             sheets=[[self.sheet, "Root"]]))
        self.schematic(dest)
        self.pcb(dest)
        return dest/file
