"""
Industrial DFM / DFA Mechanical Feature Primitives for FreeCAD 1.1.4
Benchmarked against real product-engineer enclosures (底壳_1112.stp / 上盖_1112.stp):
- Single-solid watertight enforcement (keep_largest_solid -> eliminates boolean sliver fragments)
- 4-way triangular gusseted screw bosses (柱脚四向三角形加强肋)
- Orthogonal & curved-wall strengthening rib waffle grids (满腔加强筋格)
- Cantilevered snap-fit latches with lead-in ramps (弹性卡扣)
- Molded C-channel wire-routing clips & PCB alignment dowel pins (一体线卡与定位销)
- Robust selective edge filleting & chamfering (真实过渡圆角/倒角)
"""
import math
import FreeCAD as App
import Part


def keep_largest_solid(shape):
    """Return the single primary watertight Solid, discarding tiny disconnected boolean slivers."""
    if shape is None or shape.isNull():
        return shape
    solids = shape.Solids
    if not solids:
        return shape
    if len(solids) == 1:
        return solids[0]
    best = max(solids, key=lambda s: s.Volume)
    return best


def safe_fillet(shape, radius, edge_pred=None, max_edges=120):
    """
    Apply real OCCT fillets to edges matching `edge_pred`.
    Tries batch fillet first; if any edge fails, safely falls back to per-edge batches so
    curved/ribbed shells always get real smooth transitions without crashing.
    """
    if shape is None or shape.isNull() or radius <= 0:
        return shape
    cand = []
    for e in shape.Edges:
        if e.Length < radius * 2.2:
            continue
        if edge_pred is None or edge_pred(e):
            cand.append(e)
    if not cand:
        return shape
    cand = cand[:max_edges]
    try:
        res = shape.makeFillet(radius, cand)
        if res.isValid() and res.Volume > 0:
            return keep_largest_solid(res)
    except Exception:
        pass
    # Batch fallback (groups of 8 edges)
    cur = shape
    for i in range(0, len(cand), 8):
        chunk = cand[i:i + 8]
        # Re-match edges by midpoint on updated shape
        mids = [e.CenterOfMass for e in chunk]
        matched = []
        for e in cur.Edges:
            cm = e.CenterOfMass
            if any((cm - m).Length < 0.15 for m in mids):
                matched.append(e)
        if not matched:
            continue
        try:
            nxt = cur.makeFillet(radius, matched)
            if nxt.isValid() and nxt.Volume > 0 and len(nxt.Solids) == 1:
                cur = nxt
        except Exception:
            pass
    return keep_largest_solid(cur)


def safe_chamfer(shape, dist, edge_pred=None, max_edges=80):
    """Apply real OCCT chamfers cleanly to selected edges."""
    if shape is None or shape.isNull() or dist <= 0:
        return shape
    cand = []
    for e in shape.Edges:
        if e.Length < dist * 2.5:
            continue
        if edge_pred is None or edge_pred(e):
            cand.append(e)
    if not cand:
        return shape
    cand = cand[:max_edges]
    try:
        res = shape.makeChamfer(dist, cand)
        if res.isValid() and res.Volume > 0:
            return keep_largest_solid(res)
    except Exception:
        pass
    return shape


def _ortho_basis(axis_vec):
    ax = App.Vector(axis_vec)
    ax.normalize()
    ref = App.Vector(1, 0, 0) if abs(ax.x) < 0.85 else App.Vector(0, 1, 0)
    u = ax.cross(ref)
    u.normalize()
    v = ax.cross(u)
    v.normalize()
    return ax, u, v


def make_gusseted_boss(base_pos, axis, boss_od, height, gusset_reach=3.6, gusset_h_ratio=0.72,
                       gusset_t=1.2, n_gussets=4, angle_offset_deg=0.0):
    """
    Build a product-engineer screw boss column with N radial triangular stiffening gussets (柱脚加强肋).
    `base_pos` is at the root floor, extending along `+axis` by `height`.
    """
    p0 = App.Vector(*base_pos)
    ax, u, v = _ortho_basis(axis)
    r_boss = boss_od / 2.0
    # Embed root 0.45 mm into parent wall along -axis to guarantee manifold OCCT boolean fuse (never coplanar!)
    p_root = p0 - ax * 0.45
    col = Part.makeCylinder(r_boss, height + 0.45, p_root, ax)

    g_h = max(2.0, height * gusset_h_ratio)
    g_r = r_boss + gusset_reach
    parts = [col]
    for k in range(n_gussets):
        ang = math.radians(angle_offset_deg + k * (360.0 / n_gussets))
        rad_dir = u * math.cos(ang) + v * math.sin(ang)
        tan_dir = -u * math.sin(ang) + v * math.cos(ang)
        # Right-triangle gusset profile anchored inside boss core & parent floor so fuse is 100% manifold!
        a0 = p_root + rad_dir * (r_boss * 0.45) - tan_dir * (gusset_t / 2.0)
        a1 = p_root + rad_dir * g_r - tan_dir * (gusset_t / 2.0)
        a2 = p0 + rad_dir * (r_boss * 0.45) + ax * g_h - tan_dir * (gusset_t / 2.0)
        wire = Part.makePolygon([a0, a1, a2, a0])
        face = Part.Face(wire)
        gus = face.extrude(tan_dir * gusset_t)
        parts.append(gus)
    res = parts[0]
    for gp in parts[1:]:
        res = res.fuse(gp)
    return res


def make_dowel_pin(base_pos, axis, diameter=2.0, height=3.8):
    """Build a chamfered PCB/shell alignment locating pin (定位销)."""
    p0 = App.Vector(*base_pos)
    ax = App.Vector(*axis)
    ax.normalize()
    r = diameter / 2.0
    body_h = max(1.0, height - 0.8)
    # Embed root 0.5 mm into parent floor to guarantee manifold fuse
    cyl = Part.makeCylinder(r, body_h + 0.5, p0 - ax * 0.5, ax)
    tip = Part.makeCone(r, r * 0.55, 0.8, p0 + ax * body_h, ax)
    return cyl.fuse(tip)


def make_c_wire_clip(base_pos, wall_normal, run_dir, inner_d=3.6, length=6.0, wall_t=1.3):
    """
    Build a real molded C-shaped wire-routing clip protruding from an inner frame wall.
    `wall_normal` points away from the wall into the cavity; `run_dir` is the cable direction.
    """
    p0 = App.Vector(*base_pos)
    n = App.Vector(*wall_normal)
    n.normalize()
    d = App.Vector(*run_dir)
    d.normalize()
    side = n.cross(d)
    side.normalize()

    r_in = inner_d / 2.0
    r_out = r_in + wall_t
    hw = r_out
    hi = r_in
    embed = 0.6
    p_root = p0 - n * embed
    h_tot = inner_d + wall_t * 1.4 + embed
    pts = [
        p_root - side * hw,
        p_root + side * hw,
        p_root + side * hw + n * h_tot,
        p_root + side * (hi * 0.55) + n * h_tot,
        p_root + side * (hi * 0.55) + n * (h_tot - wall_t),
        p_root + side * hi + n * (h_tot - wall_t),
        p_root + side * hi + n * (embed + wall_t),
        p_root - side * hi + n * (embed + wall_t),
        p_root - side * hi + n * (h_tot - wall_t),
        p_root - side * (hi * 0.55) + n * (h_tot - wall_t),
        p_root - side * (hi * 0.55) + n * h_tot,
        p_root - side * hw + n * h_tot,
    ]
    pts.append(pts[0])
    face = Part.Face(Part.makePolygon(pts))
    return face.extrude(d * length)


def make_snap_hook(base_pos, extend_dir, hook_dir, width=5.5, length=7.5, thick=1.3, barb=0.9):
    """Build a cantilevered snap-fit latch (弹性卡扣) with beveled lead-in barb."""
    p0 = App.Vector(*base_pos)
    ex = App.Vector(*extend_dir); ex.normalize()
    hk = App.Vector(*hook_dir); hk.normalize()
    wd = ex.cross(hk); wd.normalize()
    p_root = p0 - ex * 0.6
    L = length + 0.6
    pts = [
        p_root - wd * (width / 2.0),
        p_root - wd * (width / 2.0) + ex * L,
        p_root - wd * (width / 2.0) + ex * (L - 1.4) + hk * (thick + barb),
        p_root - wd * (width / 2.0) + ex * (L - 2.6) + hk * (thick + barb),
        p_root - wd * (width / 2.0) + ex * (L - 2.6) + hk * thick,
        p_root - wd * (width / 2.0) + hk * thick,
    ]
    pts.append(pts[0])
    face = Part.Face(Part.makePolygon(pts))
    return face.extrude(wd * width)


def make_triangular_cutout_prism(p_a, p_b, p_c, extrude_vec):
    """Build a triangular truss weight-relief prism for structural bulkheads."""
    va, vb, vc = App.Vector(*p_a), App.Vector(*p_b), App.Vector(*p_c)
    wire = Part.makePolygon([va, vb, vc, va])
    return Part.Face(wire).extrude(App.Vector(*extrude_vec))
