from dataclasses import asdict, dataclass
from itertools import product
from pilot_common import Parts, Part, V, X, axial, cuboid, group, original, profile, radiused, stepped_path_x, unite


@dataclass(frozen=True)
class Layout:
    face: float = -35.14
    centre: float = -3.00
    level: float = 17.80
    board: float = .64
    gap_y: float = 18.90
    gap_z: float = 5.40
    collar: float = 1.70
    pier: float = 2.52
    bore: float = 1.85
    plate: float = .24
    film: float = .06
    height: float = 6.55
    shield: float = .85
    cover: float = -42.17
    insert_stop: float = .39
    skin: float = .19
    socket_width: float = 8.94
    socket_height: float = 3.16
    tail_pitch: float = .30
    front: float = -42.04
    back: float = -40.31
    wing: float = -40.74

    @property
    def mouth(self):
        return self.face - self.height

    @property
    def pattern(self):
        return [(s, t, self.centre + s * self.gap_y / 2, self.level + t * self.gap_z / 2)
                for s, t in product((-1, 1), repeat=2)]


def mask_shape(g, x0, x1, allowance):
    a, y, z = allowance, g.centre, g.level
    centre = cuboid(x0, x1, y - 7.20 - a, y + 7.20 + a, z - 4.02 - a, z + 4.02 + a)
    ears = cuboid(x0, x1, y - 11.90 - a, y + 11.90 + a, z + .24 - a, z + 5.09 + a)
    s = centre.fuse(ears).removeSplitter()
    return s.makeFillet(.42 + a, [e for e in s.Edges if abs(e.tangentAt(0).dot(X)) > .9999])


def screw(x, y, z):
    crown = axial(x, x + .30, y, z, 1.9)
    cone = Part.makeCone(1.90, 1., .90, V(x + .30, y, z), X)
    body = axial(x + 1.20, x + 5.86, y, z, 1.)
    point = Part.makeCone(1., .86, .14, V(x + 5.86, y, z), X)
    cut = unite([cuboid(x - .10, x + .66, y - w, y + w, z - h, z + h) for w, h in ((1.125, .239), (.239, 1.125))])
    return unite([crown, cone, body, point]).cut(cut)


def countersink(x, y, z):
    return unite([axial(x - 1, x + .2, y, z, 2.),
                  Part.makeCone(2., 1.14, .86, V(x + .2, y, z), X),
                  axial(x + 1.06, x + 2.38, y, z, 1.14)])


def bay(r, g):
    x, y, z = g.face, g.centre, g.level
    side = original("Battery_Bay_Housing")
    cut = radiused(-43., -40., y, z, 13., 7.10, 1.24)
    cover = mask_shape(g, g.cover, g.wing, 0.)
    relief = radiused(g.cover + g.skin, -40.60, y, z, 11.25, 5.65, 1.15)
    blank = cover
    cover = cover.cut(relief)
    seat = mask_shape(g, g.front - .55, g.wing, .10)
    piers, bolts, sockets, seats = [], [], [], []
    for i, (a, b, uy, uz) in enumerate(g.pattern):
        piers.append(axial(g.back - .07, x, uy, uz, g.pier))
        top = (g.cover if b == 1 else g.front) + .047
        fixing = countersink(top, uy, uz)
        seats.append(fixing)
        sockets.append(axial(g.wing + .18, x + .18, uy, uz, g.bore))
        if b > 0:
            cover = cover.cut(fixing)
        bolts.append((i, b, screw(top, uy, uz)))
    side = unite([side] + piers).cut(cut).cut(seat).cut(group(sockets)).cut(group(seats)).removeSplitter()
    r.recipes.update(piers=piers, mouth=cut, seat=seat, seats=group(seats), cover_stock=blank,
                     cavity=relief, sinks=group(seats[1::2]), collars=sockets)
    r.add("BayRevision", "电池仓 · 隐藏口和定位筒", side, "PC_ABS", "c8cdd2", "revised",
          "Battery_Bay_Housing", replacements=("Battery_Bay_Housing",))
    r.add("BayGuard", "后拆挡件 · 两处沉头", cover, "AL6061", "505967", "candidate", "BayRevision", "guard")
    for i, b, fastener in bolts:
        r.add(f"BayScrew{i + 1}", "M2 × 6 维护螺钉", fastener, "SS304", "999fa8", "candidate",
              "BayGuard" if b == 1 else "BayRevision", "guard_screws" if b == 1 else "support_screws")
    r.record("housing", dict(opening_mm=[13., 7.1], rear_seat_x=g.wing, cutter_radius_mm=1.24,
                             spacing_yz=[g.gap_y, g.gap_z], pattern_yz=[p[-2:] for p in g.pattern],
                             retained="BayScrew1 BayScrew3", removed="BayScrew2 BayScrew4",
                             wall_before_mm3=original("Battery_Bay_Housing").Volume, result_mm3=side.Volume))


def rigid(r, g):
    x, y, z = g.face, g.centre, g.level
    bx = x + g.board
    holes = group([axial(x - .1, bx + .15, uy, uz, g.bore) for _, _, uy, uz in g.pattern])
    blank = radiused(x, bx, 0., z, 30.60, 10.90, 1.10)
    pcb = blank.cut(holes)
    guide = []
    for s in (-1, 1):
        if s > 0:
            guide.append(axial(x - .12, bx + .19, y + s * 3.75, z, .275))
        else:
            guide.append(radiused(x - .12, bx + .19, y + s * 3.75, z, .75, .55, .275))
    shell_holes, shell_lands, cap = [], [], []
    for a, b in product((-1, 1), repeat=2):
        u, v = y + a * 2.40, z + b * 2.15
        bore = radiused(x - .17, bx + .12, u, v, .85, .60, .30)
        shell_holes.append(bore)
        shell_lands.append(radiused(x - .033, x, u, v, 1.35, 1.10, .55).cut(bore))
        cap.append(radiused(bx, bx + .035, u, v, 1.35, 1.1, .55).cut(bore))
    bits = group(guide + shell_holes)
    r.recipes.update(card=blank, keyed=bits, tie=holes)
    pcb = pcb.cut(bits).removeSplitter()
    r.add("ServiceBoard", "独立小板 · 未布线", pcb, "FR4", "19695e", "candidate", "BayRevision", "tray")
    r.add("ShieldLands", "外壳焊环 · 两面", group(shell_lands + cap), "CU", "cfac65", "candidate", "ServiceBoard", "tray")
    back = bx + g.film
    strap = radiused(back, back + g.plate, 0., z, 30.60, 10.90, 1.10)
    adhesive = radiused(bx, back, 0., z, 30.60, 10.90, 1.10)
    apertures = group([radiused(bx - .1, back + g.plate + .2, y + a * 2.40, z + b * 2.15, 2.15, 1.96, .76)
                       for a, b in product((-1, 1), repeat=2)])
    strap = strap.cut(apertures)
    r.recipes.update(film=adhesive.cut(apertures))
    adhesive = r.recipes["film"].cut(holes)
    r.recipes.update(strap=strap, bushes=[], blind=[])
    for _, _, uy, uz in g.pattern:
        upright = axial(g.wing + g.insert_stop, back, uy, uz, g.collar)
        root = axial(g.wing + .18, x - .27, uy, uz, 1.01)
        r.recipes["bushes"].append(upright)
        r.recipes["blind"].append(root)
        strap = strap.fuse(upright.cut(root))
    r.add("ServiceLiner", "绝缘膜 · 让开四个壳脚", adhesive, "PET", "d1d3b5", "candidate", "ServiceBoard", "tray")
    r.add("ServiceClamp", "背夹 · 四个盲螺孔", strap.removeSplitter(), "SS304", "a2a7af", "candidate", "ServiceLiner", "tray")
    r.record("board", dict(size_mm=[30.60, 10.90], corner_mm=1.10, thickness_mm=g.board, tie_clearance_diameter_mm=g.bore * 2,
                           keyed_drills_mm=[[y + 3.75, z, .55, .55], [y - 3.75, z, .75, .55]],
                           shell_slots_mm=[[y + a * 2.40, z + b * 2.15, .85, .6] for a, b in product((-1, 1), repeat=2)],
                           thread_geometry="major diameter envelope", routed=False, manufacturable=False))


def socket(r, g):
    x, y, z, m = g.face, g.centre, g.level, g.mouth
    shoulder = radiused(x - 1.70, x - .045, y, z, 11.40, 5.60, .95)
    foot = radiused(m + 1.40, x - 1.70, y, z, 10.55, 5.05, 1.12)
    crown = radiused(m, m + 1.40, y, z, g.socket_width, g.socket_height, 1.40)
    tunnel = radiused(m - .09, m + 4.45, y, z, 8.34, 2.56, 1.10)
    plating = unite([crown, radiused(m + 1.40, m + 4.45, y, z, 8.94, 3.16, 1.40)]).cut(tunnel)
    insulator = foot.fuse(shoulder).cut(radiused(m - .04, m + 4.45, y, z, 8.94, 3.16, 1.40))
    tongue = radiused(m + .56, m + 4.45, y, z, 6.69, .63, .23)
    pins = group(axial(x - .045, x + .30, y + i * 3.75, z, .20) for i in (-1, 1))
    shoulders = group(cuboid(x - .045, x + g.shield, y + i * 2.40 - .25, y + i * 2.40 + .25,
                              z + j * 2.15 - .15, z + j * 2.15 + .15) for i, j in product((-1, 1), repeat=2))
    pads, beams, bumps = [], [], []
    for s, p in product((-1, 1), range(12)):
        u = y + 2.75 - p * .50
        w = z + s * .85
        pads.append(cuboid(x - .035, x, u - .15, u + .15, w - .45, w + .45))
        beams.append(cuboid(x - .045, x - .035, u - .10, u + .10, w - .35, w + .35))
        h = z + s * .3325
        bumps.append(cuboid(m + .77, m + 4.45, u - .10, u + .10, h - .0175, h + .0175))
    for tag, title, geo, mat, color in [
        ("ServiceShell", "立式插座 · 插口外壳", plating, "SS304", "b8c6d1"),
        ("ServiceBody", "连接器 · 绝缘座与舌片", unite([insulator, tongue] + list(pins.Solids)), "LCP", "262c32"),
        ("ServiceAnchors", "屏蔽脚 · 四处", shoulders, "SS304", "a5aab3"),
        ("ServiceTongue", "舌片 · 双面接触区", group(bumps), "CU", "dba447"),
        ("ServiceFeet", "贴装端 · 无针脚映射", group(beams), "CU", "cfbc94"),
        ("ServicePads", "小板 · 双排贴片焊盘", group(pads), "CU", "e6bb62")]:
        r.add(tag, title, geo, mat, color, "candidate", "ServiceBoard", "tray")
    r.record("socket", dict(model="USB4725-03-C", drawing="https://gct.co/files/drawings/usb4725.pdf",
                            revision="A3", sheet=1, origin_mm=[x, y, z], mouth_x=m, view="-X toward +X, +Z up",
                            A1_mm=[x, y + 2.75, z + .85], pitch_mm=.5, smt_pad_mm=[.3, .90], shield_leg_mm=[.5, .3],
                            engagement_mm=4.45, electrical_mapping=None, assumption="exposed mating zones and land envelopes only"))


def tail(r, g):
    a = g.face
    route = [(12.10, 20.1), (12.10, 23.44), (14.88, 26.22), (14.88, 33.82)]
    blank = stepped_path_x(a - .155, a - .045, route, 6.08)
    copper, lands, wet = [], [], []
    for i in range(18):
        d = (i - 8.5) * g.tail_pitch
        copper.append(stepped_path_x(a - .045, a - .027, [(u + d, v) for u, v in route], .15))
        u = route[0][0] + d
        lands.append(cuboid(a - .018, a, u - .09, u + .09, 20.05, 22.39))
        wet.append(cuboid(a - .027, a - .018, u - .07, u + .07, 20.13, 22.32))
    cover = stepped_path_x(a - .027, a, [(12.10, 22.50)] + route[1:-1] + [(14.88, 31.22)], 6.08)
    for tag, title, geo, mat, color in [
        ("UpperTail", "上行软板 · 自由端待测", blank, "PI", "a5672c"),
        ("UpperTracks", "排线 · 十八条候选走向", group(copper), "CU", "e9a442"),
        ("UpperFeet", "下端焊接区", group(lands), "CU", "bd9364"),
        ("UpperWets", "下端接合区", group(wet), "SAC", "aeafa8"),
        ("UpperFilm", "覆盖膜 · 双端露铜", cover, "PI", "c48035")]:
        r.add(tag, title, geo, mat, color, "candidate", "ServiceBoard", "tray")
    r.record("tail", dict(source_count=18, pitch_hypothesis_mm=g.tail_pitch, centreline_yz=route,
                          contact_plane_x=a - .027, most_rearward_x=a - .155, upper_termination=None,
                          net_map=None, purpose=None, distinct_from="Conn_Main_USBC_16P"))


def build(g=Layout()):
    r = Parts("Service")
    r.record("layout", asdict(g))
    bay(r, g)
    rigid(r, g)
    socket(r, g)
    tail(r, g)
    return r
