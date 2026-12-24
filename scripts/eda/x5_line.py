import math
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve

EPS = 8.8541878128e-12
C = 299792458.
LAMINATE = {"family": "JLC04161H-3313", "source": "https://jlcpcb.com/impedance",
            "foil_mm": .035, "outer_er": 4.1, "outer_mm": .09940,
            "inner_foil_mm": .0152, "core_mm": 1.265, "core_er": 4.6,
            "mask_er": 3.8, "mask_field_mm": .03048, "mask_trace_mm": .01524}
TARGET = 90.


def positive(values):
    if not all(math.isfinite(t) and t > 0 for t in values):
        raise ValueError("nonpositive cross section")


def grid(edges, step, extent):
    cuts = sorted(set(edges))
    a = [np.linspace(x, y, max(2, math.ceil((y-x)/step)) + 1)[:-1] for x, y in zip(cuts, cuts[1:])]
    return np.r_[*a, cuts[-1], cuts[-1] + np.geomspace(step, extent, 30)]


def capacitance(x, y, conductor, eps):
    nx, ny = len(x), len(y)
    nodes = np.arange(nx * ny).reshape(ny, nx)
    dx, dy = np.diff(x)[None, :], np.diff(y)[:, None]
    along = eps * (dy / dx) / 2
    across = eps * (dx / dy) / 2
    wx = np.pad(along, ((1, 0), (0, 0))) + np.pad(along, ((0, 1), (0, 0)))
    wy = np.pad(across, ((0, 0), (1, 0))) + np.pad(across, ((0, 0), (0, 1)))
    a = np.r_[nodes[:, :-1].ravel(), nodes[:-1, :].ravel()]
    b = np.r_[nodes[:, 1:].ravel(), nodes[1:, :].ravel()]
    w = np.r_[wx.ravel(), wy.ravel()]
    matrix = sparse.csr_matrix((np.r_[w, w, -w, -w], (np.r_[a, b, a, b], np.r_[a, b, b, a])),
                               shape=(nodes.size, nodes.size))
    mask = ~conductor.copy()
    mask[0, :] = False
    mask[:, 0] = False
    free = nodes[mask]
    phi = conductor.astype(float).ravel()
    rhs = -(matrix @ phi)[free]
    phi[free] = spsolve(matrix[free, :][:, free], rhs)
    current = matrix @ phi
    defect = abs(current[free]).max()
    energy = ((phi[a] - phi[b])**2*w).sum()
    charge = current[conductor.ravel()].sum()
    if defect > 2.e-10 or abs(energy - charge) > 2.e-9 or phi.min() < -1.e-7 or phi.max() > 1.0000001:
        raise ValueError("field solve")
    return charge * EPS, phi.reshape(ny, nx), defect


def cross_section(width, spacing, *, step=.01, extent=3., laminate=None, save=False):
    mat = LAMINATE if laminate is None else laminate
    h, t = mat["outer_mm"], mat["foil_mm"]
    coat1, coat2 = mat["mask_field_mm"], mat["mask_trace_mm"]
    positive((h, t, width, spacing, step, extent, coat1, coat2))
    xl, xr = spacing/2, spacing/2+width
    x = grid([0., xl, xr, xr+.12], step, extent)
    y = grid([0., h, h+coat1, h+t, h+t+coat2, h+t+coat2+.12], step, extent)
    xx, yy = np.meshgrid((x[1:]+x[:-1])/2, (y[1:]+y[:-1])/2)
    mask_top = np.where((xx > xl) & (xx < xr), h+t+coat2, h+coat1)
    er = np.where(yy < h, mat["outer_er"], np.where(yy < mask_top, mat["mask_er"], 1.))
    X, Y = np.meshgrid(x, y)
    conductor = (X >= xl) & (X <= xr) & (Y >= h) & (Y <= h+t)
    ca, _, qa = capacitance(x, y, conductor, np.ones_like(er))
    cb, phi, qb = capacitance(x, y, conductor, er)
    eps_eff = cb / ca
    z = 2 / C / math.sqrt(ca * cb)
    result = dict(width_mm=width, spacing_mm=round(spacing, 7), grid_um=step*1000, reach_mm=extent,
                  odd_pf_m=round(cb*1e12, 5), air_pf_m=round(ca*1e12, 5), effective_er=round(eps_eff, 6),
                  z_pair_ohm=round(z, 5), delay_ps_mm=round(math.sqrt(eps_eff)*1e9 / C, 7),
                  residual=float(max(qa, qb)))
    if save:
        result["x_mm"] = x.round(6).tolist()
        result["y_mm"] = y.round(6).tolist()
        result["volts"] = phi.round(5).tolist()
    return result


def evaluate(pitch=.4, fine=True):
    positive((pitch,))
    trials = [cross_section(w/1000, pitch-w/1000, step=.008) for w in range(150, 226, 5)]
    candidates = sorted(trials, key=lambda r: abs(TARGET-r["z_pair_ohm"]))[:3]
    refine = [cross_section(c["width_mm"], c["spacing_mm"], step=.003) for c in candidates]
    best = min(refine, key=lambda r: abs(TARGET-r["z_pair_ohm"]))
    res = {"material": LAMINATE, "candidates": trials, "refined": refine, "best": best}
    if fine:
        w = best["width_mm"]
        row = cross_section(w, pitch-w, step=.0018, extent=5.)
        if abs(row["z_pair_ohm"] - best["z_pair_ohm"]) > .65:
            raise ValueError("mesh convergence")
        field = cross_section(w, pitch-w, step=.005, save=True)
        air = cross_section(w, pitch-w, step=.005, laminate={**LAMINATE, "outer_er": 1., "mask_er": 1.})
        if abs(air["effective_er"] - 1) > 1.e-6 or row["effective_er"] <= 1:
            raise ValueError("vacuum calibration")
        sweep = []
        for dw in (-.015, .015):
            for ratio in (.9, 1.1):
                for er in (3.9, 4.3):
                    case = {**LAMINATE, "outer_mm": LAMINATE["outer_mm"]*ratio, "outer_er": er}
                    sweep.append(dict(delta_width_mm=dw, height_ratio=ratio, er=er,
                                      model=cross_section(w+dw, pitch-w-dw, step=.006, laminate=case)))
        if max(c["model"]["z_pair_ohm"] for c in sweep) <= row["z_pair_ohm"]:
            raise ValueError("impedance sensitivity")
        res.update(convergence=row, field=field, vacuum=air, sensitivity=sweep)
    return res


if __name__ == "__main__":
    print(evaluate(fine=False)["best"])
