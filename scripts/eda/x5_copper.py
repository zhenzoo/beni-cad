import math

import numpy as np
from scipy import sparse
import shapely
from shapely.geometry import Point

from coupon import require
from x5_layout import GROUNDS, POWER


RHO = 1e-3 / 58
ALPHA = .00393


def sheet(mask, nodes, rho):
    require(mask.ndim == 2 and rho > 0 and len(nodes) >= 2, "sheet input")
    idx = np.full(mask.shape, -1, dtype=np.int32)
    idx[mask] = np.arange(mask.sum(), dtype=np.int32)
    a = np.r_[idx[:-1].ravel(), idx[:, :-1].ravel()]
    b = np.r_[idx[1:].ravel(), idx[:, 1:].ravel()]
    keep = (a >= 0) & (b >= 0)
    a, b = a[keep], b[keep]
    links = sparse.coo_matrix((np.ones(len(a)), (a, b)), shape=(mask.sum(),)*2).tocsr()
    count, component = sparse.csgraph.connected_components(links, directed=False)
    labels = np.full(mask.sum(), -1, dtype=np.int32)
    for i, group in enumerate(nodes):
        require(len(group) and min(group) >= 0 and (labels[group] == -1).all(), "port overlap or absent")
        labels[group] = i
    comp = np.unique(component[labels >= 0])
    require(len(comp) == 1, "open in raster")
    outside = component != comp[0]
    blank = (labels == -1) & ~outside
    labels[blank] = len(nodes)+np.arange(blank.sum(), dtype=np.int32)
    keep = (~outside[a]) & (labels[a] != labels[b])
    a, b = labels[a[keep]], labels[b[keep]]
    graph = sparse.coo_matrix((np.ones(len(a)), (a, b)), shape=(int(labels.max())+1,)*2)
    system = sparse.csgraph.laplacian((graph+graph.T).tocsc()).tocsc()[1:, 1:]
    solve = sparse.linalg.splu(system, permc_spec="MMD_AT_PLUS_A")
    width = len(nodes)-1
    z = np.empty((width, width))
    residual = 0.
    for k in range(width):
        rhs = np.zeros(system.shape[0])
        rhs[k] = 1.
        v = solve.solve(rhs)
        z[:, k] = v[:width]*rho
        residual = max(residual, abs(system @ v-rhs).max())
    err = float(np.max(abs(z-z.T)))
    require(residual < 1e-9 and err < 1e-10 and z.min() > -1e-10 and
            np.linalg.eigvalsh(z).min() > 0, "KCL or reciprocity")
    return z, dict(cells=int(mask.sum()), ignored_cells=int(outside.sum()), islands=int(count),
                   residual=float(residual), reciprocity_ohm=err)


def raster(poly, terminals, pitch, thickness):
    x1, y1, x2, y2 = poly.bounds
    x = np.arange(x1+.5*pitch, x2, pitch)
    y = np.arange(y1+.5*pitch, y2, pitch)
    shapely.prepare(poly)
    mask = shapely.contains_xy(poly, x[None, :], y[:, None])
    idx = np.full(mask.shape, -1, dtype=np.int32)
    idx[mask] = np.arange(mask.sum(),dtype=np.int32)
    nodes = []
    for terminal in terminals:
        u, v = terminal[:2]
        x2, y2 = (u,v) if len(terminal)==3 else terminal[2:4]
        r = abs(terminal[-1])+1.1*pitch
        xa, xb = np.searchsorted(x, [min(u,x2)-r, max(u,x2)+r])
        ya, yb = np.searchsorted(y, [min(v,y2)-r, max(v,y2)+r])
        tx, ty = x[None, xa:xb], y[ya:yb, None]
        if len(terminal) == 3:
            u, v, radius = terminal
            d2 = (tx-u)**2+(ty-v)**2
        else:
            u, v, x2, y2, size = terminal
            dx, dy = x2-u, y2-v
            t = np.clip(((tx-u)*dx+(ty-v)*dy)/max(1.e-18, dx*dx+dy*dy), 0, 1)
            radius = size/2
            d2 = (tx-u-t*dx)**2+(ty-v-t*dy)**2
        zone = idx[ya:yb, xa:xb][d2 < (abs(radius) + (1.08*pitch if radius > 0 else 0))**2]
        zone = zone[zone >= 0]
        require(len(zone) >= 3, ("unresolved contact", u, v, radius, len(zone)))
        nodes.append(zone)
    z, info = sheet(mask, nodes, RHO/thickness)
    info["port_samples"] = [len(c) for c in nodes]
    return z, info


def square():
    n = 61
    mask = np.ones((n, n), dtype=bool)
    first = np.arange(n)
    result = sheet(mask, [first, n*(n-1)+first], 1.)[0].item()
    require(abs(result - (n-1)/n) < 1e-10, "sheet units")
    mask[n//2] = False
    try:
        sheet(mask, [first, (n-2)*n+first], 1.)
    except ValueError as exc:
        require(str(exc) == "open in raster", "bad open witness")
    else:
        raise ValueError("open not detected")
    return result


def port(p):
    return p["x"], p["y"], -min(.285, .42*min(p["w"], p["h"]))


def via(b, net, xy):
    hits = [(x, b.height-y, d/2) for n, (x, y), w, d in b.vias if n == net and math.dist((x, y), xy) < .0001]
    require(len(hits) == 1, "via assignment")
    return hits[0]


def piece(polygons, xy):
    p = Point(xy[:2])
    hits = [item for item in polygons if item.contains(p)]
    require(len(hits) == 1, "pad not on copper")
    return hits[0]


def between(poly, first, second, step):
    return raster(poly, [first, second], step, .035)[0].item()


def return_planes(shapes, pads, nodes, g, layers, z1, s, h):
    holes = [p["hole"] for p in pads if p["net"] == "GND" and p["hole"]]
    src = next(p["hole"] for p in pads if p["ref"] == "J8" and p["net"] == "GND")
    holes.remove(src)
    require(len(holes) == 99, "ground transfers")
    depth = z1+layers["In1.Cu"]/2+layers["dielectric 2"]+layers["In2.Cu"]+layers["dielectric 3"]+layers["B.Cu"]/2
    def via_res(t, length):
        u,v,x,y,d = t
        return RHO*length/(.018*(math.pi*(d+.018)+2*math.hypot(u-x,v-y)))
    plane_a, check = raster(shapes["In1", "GND"], [src]+holes, s, layers["In1.Cu"])
    b_grid = min(s, .14)
    plane_b, bcheck = raster(shapes["B", "GND"], [src]+holes, b_grid, layers["B.Cu"])
    bcheck["step_mm"] = b_grid
    plane_b += np.diag([via_res(t, depth) for t in holes])+via_res(src, depth)
    plane = plane_a-plane_a @ np.linalg.solve(plane_a+plane_b, plane_a)
    require(np.max(abs(plane - np.linalg.inv(np.linalg.inv(plane_a)+np.linalg.inv(plane_b)))) < 1e-10,
            "two-plane reduction")
    joins = []
    for poly in g:
        hits = [i for i,(x,y,u,v,d) in enumerate(holes) if poly.distance(Point(x,y)) < d/2+.005]
        if len(hits)>1:
            bridge, _ = raster(poly, [holes[i] for i in hits], h, layers["F.Cu"])
            link = np.eye(len(holes))[hits[1:]]-np.eye(len(holes))[hits[0]]
            r = bridge+np.diag([via_res(holes[i],z1) for i in hits[1:]])+via_res(holes[hits[0]],z1)
            plane -= (plane @ link.T) @ np.linalg.solve(r + link @ plane @ link.T, link @ plane)
            joins.append(hits)
    require(len(joins) == 1 and len(joins[0]) == 4, "shield connection")
    centers = [(round(x,6), round(y,6), d/2) for x,y,u,v,d in holes]
    k = [centers.index((round(x,6),round(y,6),r)) for x,y,r in nodes]
    require(len(k) == len(set(k)) and np.linalg.eigvalsh(plane).min() > 0, "ground selection")
    require(np.linalg.eigvalsh(plane_a-plane).min() >= -1e-10, "spreading resistance")
    return plane[np.ix_(k, k)], check, bcheck, plane_a[np.ix_(k, k)]


def build(b, shapes, pads, stack, grid):
    s, h = grid
    layers = dict(stack["layers"])
    require((layers["F.Cu"], layers["In1.Cu"], layers["In2.Cu"]) == (.035, .0152, .0152), "foil changed")
    z1 = layers["F.Cu"]/2+layers["dielectric 1"]+layers["In1.Cu"]/2
    z2 = z1+layers["In1.Cu"]/2+layers["dielectric 2"]+layers["In2.Cu"]/2
    def barrel(terminal, depth):
        return RHO*depth/(math.pi*.018*(2*terminal[2]+.018))
    land = {(p["ref"], p["pin"]): p for p in pads}
    def pad(md):
        p = land["J"+str(1+(md-1)//100), str(1+(md-1)%100)]
        q = b.contact(md)
        require(math.dist(q, (p["x"], b.height-p["y"])) < 1e-5, "pin transform")
        return port(p)
    def lead(net, pin):
        p = land["J8", pin]
        require(p["net"] == net and p["hole"][4] == 1.7, "lead")
        return p["x"], p["y"], .85
    conductor = shapely.get_parts(shapes["F", "VIN5"])
    plus, feed, traces = [], [], []
    for md in POWER:
        bank = b.monitor[md]
        v = via(b, "VIN5", bank["power_via"])
        plus.append(v)
        a = port(land[bank["resistor"], "1"])
        q = port(land[bank["resistor"], "2"])
        feed.append(barrel(v, z2)+between(piece(conductor, a), a, v, h))
        traces.append(between(shapes["F", bank["line"]], q, pad(md), h))
    z, vin = raster(shapes["In2", "VIN5"], [lead("VIN5", "1")]+plus, s, layers["In2.Cu"])
    plus_z = z+np.diag(feed)+np.diag(traces)+barrel(lead("VIN5", "1"), z2)
    g = shapely.get_parts(shapes["F", "GND"])
    nodes, mapping, local = [], [], np.zeros((len(GROUNDS),)*2)
    for m in g:
        group = [(i, p) for i, p in enumerate(map(pad, GROUNDS)) if m.contains(Point(p[:2]))]
        if not group:
            continue
        candidates = [(x, b.height-y, drill/2) for name, (x, y), w, drill in b.vias
                      if name == "GND" and m.distance(Point(x, b.height-y)) < drill/2+.005]
        require(len(candidates) == 1, "return via not unique")
        v = candidates[0]
        a = [i for i, term in group]
        r = raster(m, [v]+[term for i, term in group], h, layers["F.Cu"])[0]
        local[np.ix_(a, a)] = r+barrel(v, z1)
        nodes.append(v)
        mapping.append(a)
    require(sorted(sum(mapping, [])) == list(range(len(GROUNDS))) and
            len(nodes) == len(set(nodes)), "missing current return")
    gnd, gcheck, bcheck, inner = return_planes(shapes, pads, nodes, g, layers, z1, s, h)
    select = np.zeros((len(nodes), len(GROUNDS)))
    for i, items in enumerate(mapping):
        select[i, items] = 1.
    minus_z = select.T @ gnd @ select + local + barrel(lead("GND", "2"), z1)
    only_in1 = select.T @ inner @ select + local + barrel(lead("GND", "2"), z1)
    return dict(plane_mm=s, surface_mm=h, feed_ohm=feed, traces_ohm=traces, via_centers_mm=plus,
                returns_mm=nodes, clusters=[[GROUNDS[i] for i in row] for row in mapping],
                positive=plus_z.tolist(), negative=minus_z.tolist(), in1=gcheck, in2=vin,
                bottom=bcheck, negative_inner_only=only_in1.tolist())


def reroute(b, shapes, pads, control, solved):
    changed = {("F", "P"+str(i)) for i in POWER}
    require(set(control) == set(shapes), "counterfactual layer count")
    for k,p in shapes.items():
        if k not in changed and p.equals_exact(control[k],1.e-10,normalize=True):
            continue
        d = p.symmetric_difference(control[k]).area
        if k in changed:
            require(d>.25 and p.area > control[k].area, ("widening not observed",k,d))
        else:
            require(d<1.e-10 and abs(p.length-control[k].length)<1.e-8 and
                    shapely.get_num_geometries(p)==shapely.get_num_geometries(control[k]), ("other copper",k,d))
    land = {(p["ref"], p["pin"]): p for p in pads}
    result = {**solved}
    for grid in ("fine","coarse"):
        data = solved[grid]
        traces = []
        for i, md in enumerate(POWER, 1):
            q = port(land["R"+str(i), "2"])
            p = port(land["J"+str(1+(md-1)//100), str(1+(md-1)%100)])
            traces.append(between(control["F", b.monitor[md]["line"]], q, p, data["surface_mm"]))
        new_z = np.array(data["positive"])+np.diag(np.array(traces)-data["traces_ohm"])
        result[grid] = {**data, "positive":new_z.tolist(), "traces_ohm":traces}
    result["mesh_bound_ohm"] = {k: float(abs(np.array(result["fine"][k])-result["coarse"][k]).max())
                                 for k in ["positive", "negative"]}
    require(max(result["mesh_bound_ohm"].values()) < .003, "control mesh")
    return result


def extract(b, shapes, pads, stack):
    sample = square()
    coarse = build(b, shapes, pads, stack, (.18, .021))
    fine = build(b, shapes, pads, stack, (.125, .013))
    delta = {k: float(abs(np.array(fine[k])-np.array(coarse[k])).max()) for k in ["positive", "negative"]}
    require(max(delta.values()) < .003, ("mesh discrepancy", delta))
    return dict(md=list(POWER), gnd=list(GROUNDS), sheet_ohm=sample, rho_ohm_mm=RHO,
                TCR=ALPHA, plating_mm=.018, mesh_bound_ohm=delta, fine=fine, coarse=coarse)
