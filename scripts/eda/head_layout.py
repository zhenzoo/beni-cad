from boardkit import EFFECT, LIB, quote, val, xy
from coupon import dump, require, write
from head_schematic import Head, address, angle, group_text, local, size


def circle(pt, radius, layer, pen):
    tail = (pt[0]+radius,pt[1])
    return (f'(fp_circle (center {xy(pt)}) (end {xy(tail)}) (stroke (width {pen}) (type solid))'
            f' (fill none) (layer "{layer}"))')


def polygon(pts):
    return " ".join(f"(xy {xy(x)})" for x in pts)


class Layout(Head):
    cxy = (148.5,105.)
    bridge = True

    def pos(self, uv):
        return xy((self.cxy[0]+uv[0], self.cxy[1]-uv[1]))

    def stack(self):
        raw = self.data
        mask = raw["process"]["mask"]
        die = raw["stack_daylight"]
        require(abs(sum(raw["layers"])+sum(die)+2*mask-self.thickness)<1e-6, "stack thickness")
        lines = ['(stackup', f'(layer "F.Mask" (type "Top Solder Mask") (thickness {mask}))']
        for n, thickness in enumerate(raw["layers"]):
            lines.append(f'(layer "{self.layers[n]}" (type "copper") (thickness {val(thickness)}))')
            if n < len(die):
                kind = "prepreg"
                lines.append(f'(layer "dielectric {n+1}" (type "{kind}") (thickness {val(die[n])}) (material "FR4"))')
        lines.extend([f'(layer "B.Mask" (type "Bottom Solder Mask") (thickness {mask}))',
                      '(copper_finish "ENIG") (dielectric_constraints no))'])
        return "\n".join(lines)

    def fp(self, raw, on_board):
        part = self.sources[raw]
        ref = self.refs[raw]
        is_back = part["layer"] != 0
        bottom = is_back and on_board
        flip = is_back and not on_board
        side = "B" if bottom else "F"
        rot = angle(part) if on_board else 0
        virtual = raw == "U1"
        require(part["layer"] in {0,len(self.layers)-1}, "component on inner layer")
        require(angle(part) % 90 == 0 and part["orientation"]["mirrored_x"] == is_back, "component transform")
        tag = self.pkg[raw]
        if on_board:
            mount = self.pos((part["u"],part["v"]))
            header = f'"{LIB}:{tag}" (layer "{side}.Cu") (uuid {self.id("fp"+ref)}) (at {mount} {rot})'
        else:
            header = f'"{tag}" (version 20240108) (generator "beni_head") (layer "F.Cu")'
        w,h = size(part,part["du"],part["dv"])
        fs = min(0.93, w/(max(4,len(ref))*1.12), h*.55)
        show = fs >= .35 and on_board
        label = ref if on_board else "REF**"
        value = group_text(part) if on_board else tag
        use = val(max(.35,fs)) if show else "0.55"
        thick = val(float(use)*.15)
        hidden = "" if show else " hide"
        mirror = " (justify mirror)" if bottom else ""
        layer = side+".Fab"
        out = [f'(footprint {header}',
               f'(property "Reference" {quote(label)} (at 0 0 {rot}) (layer "{layer}"){hidden}'
               f' (effects (font (size {use} {use}) (thickness {thick})){mirror}))',
               f'(property "Value" {quote(value)} (at 0 0 {rot}) (layer "{layer}") hide {EFFECT})']
        if on_board:
            out.append(f'(property "CAD_ID" "{self.name}.{raw}" (at 0 0) (layer "{layer}") hide {EFFECT})')
            if not virtual:
                out.append(f'(property "Scope" "RECONSTRUCTION" (at 0 0) (layer "{layer}") hide {EFFECT})')
                out.append(f'(path "/{self.id(ref)}") (sheetname "Root") (sheetfile "{self.name}.kicad_sch")')
        attribute = 'board_only exclude_from_pos_files exclude_from_bom' if virtual else 'smd'
        out.append(f'(attr {attribute})')
        if raw == "ANTB":
            out.append('(net_tie_pad_groups "1,2")')
        for face,margin,stroke in (("Fab",0,.06),("CrtYd",.05,.05)):
            hi = (w/2+margin,h/2+margin)
            out.append(f'(fp_rect (start {xy((-hi[0],-hi[1]))}) (end {xy(hi)}) (stroke (width {stroke}) (type solid))'
                       f' (fill none) (layer "{side}.{face}"))')
        if virtual:
            out.append(f'(fp_text user "{part["label"]}   /   NO BALL MAP" (at 0 -1.6) (layer "Dwgs.User")'
                       ' (effects (font (size 0.53 0.53) (thickness 0.09))))')
        for p in self.pins[raw]:
            require(p["layer"] == part["layer"],"pad side")
            x,y = local(part,p)
            if flip:
                y = -y
            if p["kind"] == "limit":
                require(virtual and p["basis"] == "boundary only" and not p["mask_open"], "unqualified interface")
                out.append(circle((x,y),.067,"Dwgs.User",.03))
                continue
            require(not virtual and not p["pin"].startswith("BND"), "ball map not known")
            name = address(p)
            width,height = size(part,p["w"],p["h"])
            shape = "circle" if p["kind"] in ("round","test") else "rect"
            extra = ""
            if p["kind"] == "cross":
                shape = "custom"
                extent = (2.30,.75) if angle(part)%180 else (.75,2.30)
                extra = (' (options (clearance outline) (anchor rect)) (primitives'
                         f' (gr_rect (start {xy((-extent[0],-extent[1]))}) (end {xy(extent)}) (width 0) (fill yes)))')
            if raw == "ANTB" and p["net"] == "GND" and self.bridge:
                require(not is_back and rot == 0 and p["pin"] == "2", "antenna reference")
                shape = "custom"
                a = local(part,dict(x=p["x"]-.199, y=21.997))
                b = local(part,dict(x=p["x"]+.199, y=20.905))
                extra = (' (options (clearance outline) (anchor rect)) (primitives'
                         f' (gr_rect (start {xy((a[0]-x,a[1]-y))}) (end {xy((b[0]-x,b[1]-y))}) (width 0) (fill yes)))')
            layer = f'"{side}.Cu"'
            if p["mask_open"]:
                layer += f' "{side}.Mask"'
            bits = [f'(pad {quote(name)} smd {shape} (at {xy((x,y))} {rot}) (size {xy((width,height))})'
                    f' (layers {layer}){extra}']
            if on_board:
                bits.extend([f'(net {self.numbers[p["net"]]} "/{p["net"]}") (pintype "passive")',
                             f'(uuid {self.id(ref+"pad/"+name)})'])
            out.append(" ".join(bits)+")")
        if raw == "ANTB":
            tie = self.data["tie"]
            require(tie["dc"] == "GND" and tie["net"] == "BT_FEED", "shorting strip")
            path = [local(part,dict(x=x,y=y)) for x,y in tie["xy"][:-1]]
            out.append(f'(fp_poly (pts {polygon(path)}) (stroke (width 0) (type solid)) (fill solid) (layer "F.Cu"))')
        return "\n".join(out+[")"])

    def board_outline(self):
        raw = self.data
        for i,(u,v,r) in enumerate(raw["holes"],1):
            drill = val(2*r)
            yield (f'(footprint "NPTH_{drill}" (layer "F.Cu") (uuid {self.id("H"+str(i))}) (at {self.pos((u,v))})'
                   f' (property "Reference" "H{i}" (at 0 0) (layer "F.Fab") hide {EFFECT})'
                   ' (attr board_only exclude_from_pos_files exclude_from_bom)'
                   f' (pad "" np_thru_hole circle (at 0 0) (size {drill} {drill}) (drill {drill}) (layers "*.Cu" "*.Mask")))')
        outline = raw["outline"]
        for i,(a,b) in enumerate(zip(outline,outline[1:]+outline[:1])):
            require(a!=b, "empty edge")
            yield (f'(gr_line (start {self.pos(a)}) (end {self.pos(b)}) (stroke (width 0.05) (type solid))'
                   f' (layer "Edge.Cuts") (uuid {self.id("edge"+str(i))}))')
        for i,text in enumerate([self.title+"     /     NO FAB", self.scope]):
            at = self.pos((0,self.height/2+3-i*1.5))
            scale = .78 if i==0 else .45
            yield (f'(gr_text {quote(text)} (at {at}) (layer "Dwgs.User") (uuid {self.id("hold"+str(i))})'
                   f' (effects (font (size {scale} {scale}) (thickness {val(scale*.14)}))))')

    def metal(self):
        for i,r in enumerate(self.data["routes"]):
            pts = r["pts"]
            for j,(a,b) in enumerate(zip(pts,pts[1:])):
                require(a!=b, "empty track")
                yield (f'(segment (start {self.pos(a)}) (end {self.pos(b)}) (width {val(r["w"])})'
                       f' (layer "{self.layers[r["layer"]]}") (net {self.numbers[r["net"]]}) (uuid {self.id(f"line{i}/{j}")}))')
        for i,v in enumerate(self.data["vias"]):
            low,high = (self.layers[v[m]] for m in ("lo","hi"))
            kind = "" if (low,high)==("F.Cu","B.Cu") else "blind"
            process = "(filling yes) (capping yes)" if v["technology"] == "filled stacked" else ""
            yield (f'(via {kind} (at {self.pos((v["x"],v["y"]))}) (size {val(v["d"])}) (drill {val(v["drill"])})'
                   f' (layers "{low}" "{high}") {process} (net {self.numbers[v["net"]]}) (uuid {self.id("via"+str(i))}))')
        outline = " ".join("(xy "+self.pos(p)+")" for p in self.data["outline"])
        for n in self.data["planes"]:
            yield (f'(zone (net {self.numbers["GND"]}) (net_name "/GND") (layer "{self.layers[n]}")'
                   f' (uuid {self.id("plane"+str(n))}) (hatch edge 0.5) (connect_pads yes (clearance 0.107))'
                   f' (min_thickness 0.075) (fill yes (thermal_gap 0.15) (thermal_bridge_width 0.15))'
                   f' (polygon (pts {outline})))')
            for i,k in enumerate(self.data.get("keepout",[])):
                a,b,c,d = k["bounds"]
                box = [(a-.2,b+.014),(c+.2,b+.014),(c+.2,d+.31),(a-.2,d+.31)]
                poly = " ".join("(xy "+self.pos(p)+")" for p in box)
                yield (f'(zone (net 0) (layer "{self.layers[n]}") (uuid {self.id(f"no_plane{n}/{i}")})'
                       f' (hatch edge 0.5) (connect_pads (clearance 0)) (min_thickness 0.075)'
                       f' (keepout (tracks allowed) (vias allowed) (pads allowed) (copperpour not_allowed) (footprints allowed))'
                       f' (fill (thermal_gap 0.15) (thermal_bridge_width 0.15)) (polygon (pts {poly})))')

    def pcb(self, dest):
        self.table(dest, "fp", ".pretty")
        cu = " ".join(f'({31 if s=="B.Cu" else n} "{s}" signal)' for n,s in enumerate(self.layers))
        out = [f"""(kicad_pcb (version 20240108) (generator "beni_head")
          (general (thickness {val(self.thickness)})) (paper "A4")
          (title_block (title {quote(self.title)}) (rev "R1") (company "Beni   /   STOP - NO FAB"))
          (layers {cu}
           (34 "B.Paste" user "B.Paste") (35 "F.Paste" user "F.Paste")
           (36 "B.SilkS" user "B.Silkscreen") (37 "F.SilkS" user "F.Silkscreen")
           (38 "B.Mask" user "B.Mask") (39 "F.Mask" user "F.Mask")
           (40 "Dwgs.User" user "User.Drawings")
           (44 "Edge.Cuts" user) (46 "B.CrtYd" user "B.Courtyard") (47 "F.CrtYd" user "F.Courtyard")
           (48 "B.Fab" user) (49 "F.Fab" user))
          (setup {self.stack()} (pad_to_mask_clearance {self.data["process"]["mask_expansion"]})
          (aux_axis_origin {xy(self.cxy)}))
          (net 0 "")"""]
        out.extend(f'(net {i} "/{n}")' for n,i in self.numbers.items())
        footprints = {}
        for raw in self.sources:
            tag = self.pkg[raw]
            fp = self.fp(raw,False)
            require(footprints.setdefault(tag,fp)==fp, "footprint collision "+raw)
            out.append(self.fp(raw,True))
        for tag,fp in footprints.items():
            write(dest/(LIB+".pretty")/(tag+".kicad_mod"),fp)
        out.extend(self.board_outline())
        out.extend(self.metal())
        write(dest/(self.name+".kicad_pcb"), "\n".join(out+[")"]))

    def save(self, dest):
        dest.mkdir(parents=True,exist_ok=False)
        file = self.name+".kicad_pro"
        rules = dict(min_clearance=.07, min_track_width=.075, min_copper_edge_clearance=.174,
                     min_hole_clearance=.07, min_hole_to_hole=.058, min_via_annular_width=.042,
                     min_via_diameter=.159, min_through_hole_diameter=.075)
        base = dict(name="Default", clearance=.07, track_width=.075, via_diameter=.328, via_drill=.166)
        dump(dest/file, dict(board=dict(design_settings=dict(rules=rules)), meta=dict(filename=file,version=1),
                             net_settings=dict(classes=[base],meta=dict(version=3)), sheets=[[self.sheet,"Root"]]))
        self.schematic(dest)
        self.pcb(dest)
        return dest/file
