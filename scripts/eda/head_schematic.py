from collections import Counter, defaultdict
import hashlib
import json
import math
import re

from boardkit import Board, EFFECT, EMPTY, GHOST, LIB, STROKE, grid, line, quote, val, xy
from coupon import require, write


LABELS = {
    "CPU": ("Compute", "X5  /  LPDDR4  /  eMMC", "JI 28 contacts to ISP JX. Reverse order assumed in the older model."),
    "ISP": ("Imaging", "A350  /  LPDDR5  /  SPI NAND", "JX to CPU. JF is the retired 27-contact hypothesis. U3 EP is a mechanical site, no assigned vendor pin."),
    "Sensor": ("Main camera", "OV50H  /  camera flex", "JF is the retired 27-contact hypothesis. Photo 28 shows two rows of 20 sites. No verified pinout.")
}
PITCH = 46


def sort_key(s):
    return tuple(int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s))


def angle(part):
    return part["angle"] % 360


def local(part, p):
    x, y = p["x"]-part["u"], p["y"]-part["v"]
    for _ in range(angle(part)//90):
        x, y = y, -x
    return (round(x, 6), round(-y, 6))


def size(part, w, h):
    return (h, w) if angle(part) % 180 else (w, h)


def address(p):
    return "EP" if p["function"] == "exposed paddle" and p["kind"] == "thermal" else p["pin"]


def function(p):
    if p["kind"] == "limit":
        return p["net"]
    if address(p) == "EP":
        return "EP?"
    return p["function"] or p["net"]


def packaging(p, pins):
    data = [xy(size(p, p["du"], p["dv"])), p["layer"] != 0]
    for pad in pins:
        data.append([address(pad), xy(local(p, pad)), xy(size(p, pad["w"], pad["h"])),
                     pad["kind"], pad["mask_open"]])
    key = hashlib.sha256(json.dumps(data).encode()).hexdigest()[:10]
    return ("OUTLINE_" if p["ref"] == "U1" else "")+p["pkg"]+"_"+key


def group_text(q):
    if q["ref"] == "U1":
        return q["label"] + "   /   FUNCTION ONLY"
    if q["ref"] == "JF":
        return "27P   /   LEGACY"
    if q["ref"] in {"JI", "JX"}:
        return "28P   /   UNVERIFIED"
    if q["pkg"] in ("LP4", "LP5", "W25N", "EMMC"):
        return q["label"] + "   /   CANDIDATE"
    return q["label"] or q["pkg"]


def prop(key, value, x, y, effect=GHOST):
    return f'(property {quote(key)} {quote(value)} (at {grid(x, y)} 0) {effect})'


class Head(Board):
    def __init__(self, b):
        self.data = b
        title, flow, scope = LABELS[b["id"]]
        super().__init__(b["id"], "Beni   /   "+title+"    •    REVIEW ONLY", b["width"], b["height"])
        self.thickness = b["thickness"]
        self.flow, self.scope = flow, scope
        self.pins = defaultdict(list)
        self.sources = {p["ref"]: p for p in b["parts"]}
        self.refs = {r: r if r[-1].isdigit() else r+"1" for r in self.sources}
        require(len(set(self.refs.values())) == len(b["parts"]), "reference collision")
        for p in b["pads"]:
            self.pins[p["ref"]].append(p)
        require(set(self.pins) == set(self.sources), "unassigned part")
        self.pkg = {r: packaging(c, self.pins[r]) for r, c in self.sources.items()}
        self.library, self.placed = {}, {}
        self.rows = {}
        self.numbers = {n:i for i, n in enumerate(sorted(b["nets"]), 1)}
        self.layers = (["F.Cu"] + [f"In{i}.Cu" for i in range(1, len(b["layers"])-1)] + ["B.Cu"])
        self.shared = []

    def frame(self, x, y, w, h):
        self.wire.append(f'(rectangle (start {grid(x,y)}) (end {grid(x+w,y+h)})'
                         f' (stroke (width 0.25) (type solid)) {EMPTY} (uuid {self.id("box"+str(len(self.wire)))}))')

    def component(self, raw, x, y, pins, outline, offset, tiny=False):
        c = self.sources[raw]
        ref = self.refs[raw]
        require(raw not in self.placed, "duplicate "+raw)
        virtual = raw == "U1"
        on = "no" if virtual else "yes"
        style = '(pin_numbers hide) (pin_names (offset 0.5) hide)' if tiny else '(pin_names (offset 0.75))'
        package = "" if virtual else LIB+":"+self.pkg[raw]
        fp = prop("Footprint", package, 0, 0)
        mark = c.get("device", "TP" if tiny else ref)
        symbol = mark+"_"+self.pkg[raw]
        model = [f'{style} (in_bom {on}) (on_board {on})',
                 prop("Reference", mark if tiny else ref.rstrip("0123456789"), *offset, EFFECT),
                 prop("Value", mark, offset[0], offset[1]+1, EFFECT), fp,
                 f'(symbol "{symbol}_0_1"', *outline, ')', f'(symbol "{symbol}_1_1"']
        for p, a, d, direction in pins:
            terminal = address(p)
            name = "~" if tiny else function(p)
            model.append(f'(pin passive line (at {grid(a,-d)} {direction}) (length {val(2.54 if tiny else 7.62)})'
                         f' (name {quote(name)} {EFFECT}) (number {quote(terminal)} {EFFECT}))')
        body = "\n".join(model+["))"])
        require(self.library.setdefault(symbol, body) == body, "variant collision "+symbol)
        ax, ay = x+offset[0], y+offset[1]
        status = "NO LAND PATTERN" if virtual else "RECONSTRUCTION"
        out = [f'(symbol (lib_id "{LIB}:{symbol}") (at {grid(x,y)} 0) (unit 1)'
               f' (in_bom {on}) (on_board {on}) (dnp no) (uuid {self.id(ref)})',
               prop("Reference", ref, ax, ay, EFFECT), prop("Value", group_text(c), ax, ay+1, EFFECT),
               prop("Footprint", package, x, y), prop("CAD_ID", self.name+"."+raw, x, y),
               prop("Scope", status, x, y)]
        out.extend(f'(pin {quote(address(p))} (uuid {self.id(ref+"/pin/"+address(p))}))' for p, *_ in pins)
        out.append(f'(instances (project "{self.name}" (path "/{self.sheet}" (reference "{ref}") (unit 1)))))')
        self.placed[raw] = "\n".join(out)

    def chip(self, raw, x, y, order=(), facing_left=False):
        pins = self.pins[raw]
        height = max(math.ceil(len(pins)/2), len(order))
        first = [next(p for p in pins if p["net"] == name) for name in order]
        others = [p for p in pins if p not in first]
        left, right = first+others[:height-len(first)], others[height-len(first):]
        if not facing_left:
            left, right = right, left
        body = [f'(rectangle (start {grid(-9,1)}) (end {grid(9,-height)}) {STROKE} (fill (type background)))']
        slots = []
        for side, data in [(-1, left), (1, right)]:
            for row, pad in enumerate(data):
                a = 12*side
                slots.append((pad, a, row, 0 if side < 0 else 180))
                if pad["net"] in order:
                    continue
                self.wire_to((x+a, y+row), (x+a+side*10, y+row))
                self.label(x+a+side*10, y+row, pad["net"], side < 0)
        self.component(raw, x, y, slots, body, (0, -3))
        return y+height+6

    def parallel(self, group, x, y):
        baseline = [y-3, y+3]
        for i, raw in enumerate(group):
            c = self.sources[raw]
            standard = c["device"]
            if standard == "C":
                shape = [line([(-.85,h), (.85,h)]) for h in [-.22,.22]]
                shape.extend(line([(0,h), (0,.22*h)]) for h in [-1,1])
            elif standard == "L":
                shape = [f'(arc (start {grid(0,h)}) (mid {grid(.32,h+.25)}) (end {grid(0,h+.5)}) {STROKE} {EMPTY})'
                         for h in [-1,-.5,0,.5]]
            else:
                shape = [f'(rectangle (start -1.02 2.54) (end 1.02 -2.54) {STROKE} {EMPTY})']
                if standard == "FB":
                    shape.append(line([(-.65,-.88), (.65,.88)]))
            u = x+6*i
            a, b = self.pins[raw]
            self.component(raw, u, y, [(a,0,-2,270), (b,0,2,90)], shape, (2.6,-.5), True)
            for s, rail in zip((-1,1),baseline):
                self.wire_to((u,y+s*2), (u,rail))
                if i:
                    self.wire_to((u-6,rail), (u,rail))
                if i < len(group)-1:
                    self.join(u,rail)
        for rail, pin in zip(baseline,self.pins[group[0]]):
            self.wire_to((x-8,rail), (x,rail))
            self.label(x-8,rail,pin["net"])

    def probes(self, probes, ncols, y):
        for i, raw in enumerate(probes):
            x = 10+18*(i % ncols)
            row = y+7*(i//ncols)
            pin, = self.pins[raw]
            mark = [f'(circle (center 0 1.27) (radius 1.27) {STROKE} {EMPTY})']
            self.component(raw, x, row, [(pin,0,1,90)], mark, (2.8,-1), True)
            self.wire_to((x,row+1), (x,row+2))
            self.wire_to((x,row+2), (x+8,row+2))
            self.label(x+8,row+2,pin["net"],False)
        return y+7*math.ceil(len(probes)/ncols)

    def arrange(self):
        a, b = "U1", "JF" if self.name == "Sensor" else "U2"
        origin = 21
        counts = [Counter(p["net"] for p in self.pins[r]) for r in (a,b)]
        series = sorted([n for n,i in counts[0].items() if i == counts[1][n] == 1], key=sort_key)
        require(len(series) > 0, "missing links")
        self.shared = series
        columns = {"Sensor":3, "ISP":6, "CPU":8}[self.name]
        width = PITCH*columns+10
        x0 = 5+PITCH//2
        levels = [origin]*columns
        levels[0] = self.chip(a,x0,origin,series)
        levels[1] = self.chip(b,x0+PITCH,origin,series,True)
        for i, name in enumerate(series):
            self.wire_to((x0+12,origin+i), (x0+PITCH-12,origin+i))
            self.label(x0+PITCH//2-3,origin+i,name)
        banks, probes, chips = defaultdict(list), [], []
        for r,p in self.sources.items():
            if r in (a,b):
                continue
            if p.get("device"):
                banks[tuple(t["net"] for t in self.pins[r])].append(r)
            elif p["pkg"] == "TP":
                probes.append(r)
            else:
                chips.append(r)
        for r in sorted(chips, key=lambda r: (-len(self.pins[r]),sort_key(r))):
            col = levels.index(min(levels))
            levels[col] = self.chip(r,x0+PITCH*col,levels[col])
        bank_rows = []
        for key in sorted(banks, key=lambda t: (-len(banks[t]),t)):
            group = sorted(banks[key], key=sort_key)
            for i in range(0,len(group),6):
                bank_rows.append(group[i:i+6])
        while bank_rows:
            col = levels.index(min(levels))
            x = 15+col*PITCH
            run = 0
            while bank_rows and run+8+6*len(bank_rows[0]) <= PITCH:
                batch = bank_rows.pop(0)
                self.parallel(batch,x+run,levels[col]+1)
                run += 8+6*len(batch)
            levels[col] += 10
        strip = max(levels)
        self.frame(4,14,width-8,strip-14)
        self.note(7,strip+5,"PROBE POINTS     /     "+str(len(probes))+" model locations",2.2)
        end = self.probes(sorted(probes,key=sort_key), (width-18)//18, strip+10)
        height = end+10
        self.note(6,6,self.title+"      |      "+self.flow,4.1 if width > 160 else 3.5)
        self.note(6,9,"U1   BND = functional node only. Passive electrical types. OPEN = one recorded endpoint. No production release.",1.8)
        self.note(6,12,self.scope,1.8)
        self.note(7,end+1,"SOURCE    /    cad/mfg_parts/head/"+self.name+".json       •       CAD_ID leads back to the part.   "+str(len(series))+" direct model links across the left pair.",1.7)
        require(set(self.sources) == set(self.placed), "sheet coverage")
        return width,height

    def schematic(self, dest):
        self.table(dest,"sym",".kicad_sym")
        width,height = self.arrange()
        head = '(version 20231120) (generator "beni_head")'
        library = [f'(kicad_symbol_lib {head}']
        out = [f'(kicad_sch {head} (uuid {self.sheet}) (paper "User" {grid(width,height)})',
               f'(title_block (title {quote(self.title)}) (rev "R1") (company "Beni   /   HOLD"))','(lib_symbols']
        for tag,body in self.library.items():
            library.append(f'(symbol "{tag}" '+body)
            out.append(f'(symbol "{LIB}:{tag}" '+body)
        write(dest/(LIB+".kicad_sym"), "\n".join(library+[")"]))
        write(dest/(self.name+".kicad_sch"), "\n".join(out+[")",*self.placed.values(),*self.wire,
              '(sheet_instances (path "/" (page "1"))))']))
