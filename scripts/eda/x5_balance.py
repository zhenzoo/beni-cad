from itertools import product
import re

import numpy as np

from coupon import require
from port_solve import inventory
from spice import must_reject
from x5_copper import ALPHA, GROUNDS, POWER
from x5_carrier import SENSE


CHOICES = {
    "SR732BTTD1R00D": (1., .005, .0001, .333),
    "RT1206BRD071RL": (1., .001, .000025, .25),
    "RT1206BRD071R1L": (1.1, .001, .000025, .25),
    "RT1206BRD071R2L": (1.2, .001, .000025, .25)
}
CONTACT = (0., .09)
SCREEN = (.015, .09)
LIMIT_A = .3
MIN_V = 4.75
MAX_V = 5.25
SUPPLY = 5.18
GUARD = .015
WIDTH = .20
TEMPERATURES = (-20, 20, 70, 85)


def part_value(s):
    m = re.fullmatch(r"(\d+)([Rku])(\d*)", s.split(" ")[0])
    require(m is not None, ("unknown resistor or capacitor", s))
    return float(m[1]+"."+m[3])*dict(R=1., k=1e3, u=1e-6)[m[2]]


def parts(xml):
    refs, pins = inventory(xml)
    def wire(ref, *nets):
        require([pins.get(ref+"."+str(j+1)) for j in range(len(nets))] == list(nets),
                ("binding", ref, nets))
    values = {k: part_value(v["value"]) for k, v in refs.items() if k[0] in "RC"}
    for i, md in enumerate(POWER, 1):
        r = "R"+str(i)
        c = "C"+str(i)
        p = "P"+str(md)
        wire(r, "VIN5", p)
        wire(c, p, "GND")
        require(refs[r]["order"] == SENSE and values[r] == CHOICES[SENSE][0] and
                float(refs[r]["value"].split()[1].rstrip("%")) == CHOICES[SENSE][1]*100,
                "series tolerance")
    for k in range(1, 14):
        ref = "C"+str(k)
        require(refs[ref]["order"] == "CC0805KKX7R8BB225" and abs(values[ref]-2.2e-6)<1e-14,
                "decoupler")
        if k > 11:
            wire(ref, "VIN5", "GND")
    for md in POWER+GROUNDS:
        pad = "J"+str((md-1)//100+1)+"."+str((md-1)%100+1)
        require(pins[pad] == ("GND" if md in GROUNDS else "P"+str(md)), "module supply")
    wire("J8", "VIN5", "GND")
    wire("J5", "PC_TX", "GND", "PC_RX")
    wire("J6", "SHUNT_BOOT", "GND")
    wire("J7", "SHUNT_RST", "GND")
    for k, pair in enumerate([("BOOT", "GND"), ("RESET_N", "SHUNT_RST"),
                              ("FLASH_N", "SHUNT_BOOT"), ("AON18", "FLASH_N"), ("REF18", "VSEL"),
                              ("REF18", "BOARD_ID"), ("BOARD_ID", "GND"),
                              ("REF18", "SCL6"), ("REF18", "SDA6"),
                              ("REF18", "SCL4"), ("REF18", "SDA4"), ("PC_TX", "RX18"),
                              ("PC_RX", "TX18"), ("VBUS_PC", "GND")], 12):
        p = "R"+str(k)
        require({pins.get(p+".1"), pins.get(p+".2")} == set(pair), "control routing "+p)
    return values


def solve(z, extra, amps):
    n = len(z)
    require(z.shape == (n, n) and n in (len(POWER), len(GROUNDS)), "terminal order")
    a = z+np.eye(n)*np.atleast_2d(extra)[:, :, None]
    norm = np.linalg.solve(a, np.ones(a.shape[:2]+(1,)))[:, :, 0]
    v = amps/norm.sum(axis=1)
    i = norm*v[:, None]
    require(i.min() >= 0 and abs(i.sum(axis=1)-amps).max() < 1e-10 and
            np.max(np.abs(np.einsum("kij,kj->ki", a, i)-v[:, None])) < 1e-10, "node balance")
    return i, v


def positive(data, code, temp, width, contacts, amps=3.):
    r, tol, tcr, watts = CHOICES[code]
    dt = max(abs(temp-20), abs(temp-25))
    scale = 1.+ALPHA*(temp-20)
    slab = scale*np.array(data["positive"])
    trace = scale*(np.array(data["feed_ohm"])+np.array(data["traces_ohm"]))
    resistors = [r*(1-tol)*(1-tcr*dt), r*(1+tol)*(1+tcr*dt)]
    low = resistors[0]+contacts[0]+trace*(1/(1+width)-1)
    high = resistors[1]+contacts[1]+trace*(1/(1-width)-1)
    n = len(POWER)
    masks = (np.arange(2**n)[:, None] >> np.arange(n)) & 1
    extra = np.where(masks, high, low)
    currents, drops = solve(slab, extra, amps)
    peak_at, peak_pin = np.unravel_index(currents.argmax(), currents.shape)
    powers = currents**2 * np.where(masks, resistors[1], resistors[0])
    require(np.isclose(drops[-1], drops.max()) and np.isclose(drops[0], drops.min()),
            "conductance monotonicity")
    return dict(temp_C=temp, ohm=r, width_fraction=width, amps=amps, contact_ohm=list(contacts),
                count=len(masks), peak_A=float(currents.max()), md=POWER[peak_pin],
                low_pins=[m for m, hi in zip(POWER, masks[peak_at]) if not hi],
                max_each_A=currents.max(axis=0).tolist(), peak_W=float(powers.max()),
                loss_W=float(powers.sum(axis=1).max()), branch_at_limit_W=LIMIT_A**2*resistors[1],
                nameplate_W_at_70C=watts, over_cases=int((currents.max(axis=1)>LIMIT_A).sum()),
                drop_V=float(drops.max()), branch_limit_A=LIMIT_A)


def negative(data, temp, contacts, amps=3., extra_scale=1.):
    n = len(GROUNDS)
    low, high = contacts
    extra = np.full((n+2, n), float(high))
    np.fill_diagonal(extra, low)
    extra[-2, :] = low
    z = np.array(data["negative"])*(1+ALPHA*(temp-20))*extra_scale
    i, v = solve(z, extra, amps)
    r, k = np.unravel_index(i.argmax(), i.shape)
    return dict(temp_C=temp, metal_scale=extra_scale, contact_ohm=list(contacts),
                stress="one low contact among high or endpoints", count=n+2,
                amps=amps, peak_A=float(i[r, k]), md=GROUNDS[k],
                low_pin=GROUNDS[r] if r < n else None, drop_V=float(v.max()),
                max_each_A=i.max(axis=0).tolist())


def loaded(data, code, amps=3., temp=20, contact=.045):
    z = np.array(data["positive"])*(1+ALPHA*(temp-20))
    g = np.array(data["negative"])*(1+ALPHA*(temp-20))
    r = CHOICES[code][0] if code else 0.
    a, av = solve(z, r+contact, amps)
    b, bv = solve(g, contact, amps)
    return dict(amps=amps, drop_V=float(av[0]+bv[0]), module_V=float(SUPPLY-av[0]-bv[0]),
                returns_V=float(bv[0]), current_A=a[0].tolist(), ground_A=b[0].tolist(),
                contact_ohm=contact, peak_A=float(a.max()), sensing_W=float((a**2*r).sum()))


def in_window(voltage):
    require(MIN_V <= voltage < MAX_V, "module voltage outside limits")


def current(peak):
    require(peak <= LIMIT_A, "contact above 300mA")


def sweep(fine, tag, code):
    g = [negative(fine, t, CONTACT, extra_scale=1/(1-WIDTH)) for t in TEMPERATURES]
    trials = [positive(fine, code, t, w, CONTACT) for t,w in product(TEMPERATURES, (0., WIDTH))]
    cases = [v for v in trials if v["width_fraction"] == WIDTH]
    high = max(cases, key=lambda v:v["peak_A"])
    drop = max(v["drop_V"]+r["drop_V"] for v, r in zip(cases, g))
    return dict(geometry=tag, order=code, peak_A=high["peak_A"], pin=high["md"],
                min_at_J8_V=MIN_V+drop, margin_V=SUPPLY-GUARD-drop-MIN_V,
                loss_W=max(c["loss_W"] for c in cases), samples=trials)


def report(old, new, typical):
    require(tuple(new["md"]) == tuple(old["md"]) == POWER and
            tuple(new["gnd"]) == tuple(old["gnd"]) == GROUNDS and typical == 5.7,
            "physics input")
    narrow = old["fine"]
    data = new["fine"]
    require(max(np.array(data["traces_ohm"])-np.array(narrow["traces_ohm"])) < 0 and
            np.allclose(narrow["negative"], data["negative"], atol=1e-9), "geometry delta not isolated")
    reference = positive(narrow, "SR732BTTD1R00D", 70, 0., CONTACT)
    no_r = loaded(narrow, None, contact=.045)
    require(no_r["peak_A"]>LIMIT_A or loaded(narrow, None, contact=.005)["peak_A"]>LIMIT_A,
            "direct feed witness")
    direct = loaded(narrow, None, contact=.005)
    cases = [sweep(geo, label, code) for geo, label in [(narrow, "narrow"), (data, "wide")] for code in CHOICES]
    selected = next(c for c in cases if c["order"] == SENSE and c["geometry"] == "wide")
    require(selected["margin_V"]>0 and selected["peak_A"]<LIMIT_A,
            "candidate misses rail or pin budget")
    coarse = sweep(new["coarse"], "coarse", SENSE)
    require(abs(coarse["peak_A"]-selected["peak_A"]) < .0006 and
            abs(coarse["min_at_J8_V"]-selected["min_at_J8_V"]) < .002, "grid sensitivity")
    ground = [negative(data, t, c, extra_scale=a) for t,c,a in
              product(TEMPERATURES, (CONTACT, (.010, .09), SCREEN), (.8, 1., 1.25))]
    unsorted = max((x for x in ground if x["contact_ohm"] == list(CONTACT)), key=lambda row: row["peak_A"])
    screen = max((x for x in ground if x["contact_ohm"] == list(SCREEN)), key=lambda row: row["peak_A"])
    current(screen["peak_A"])
    faults = [
        must_reject(lambda: current(reference["peak_A"]), "above 300mA"),
        must_reject(lambda: current(unsorted["peak_A"]), "above 300mA"),
        must_reject(lambda: current(direct["peak_A"]), "above 300mA"),
        must_reject(lambda: in_window(5.0-(selected["min_at_J8_V"]-MIN_V)), "outside limits"),
        must_reject(lambda: in_window(5.25), "outside limits")
    ]
    open_each = np.eye(len(POWER))*1e6+.045+CHOICES[SENSE][0]
    fault_amps, _ = solve(np.array(data["positive"]), open_each, 3.)
    require(np.all(fault_amps.max(axis=1)>LIMIT_A) and max(np.diag(fault_amps)) < 1e-6, "open contact witness")
    return dict(choices=cases, reference=reference, equal_mated=loaded(data, SENSE),
                typical_equivalent=loaded(data, SENSE, typical/5), direct=direct,
                ranking={k:selected[k] for k in selected if k != "samples"},
                unscreened=unsorted, screened=screen, ground_sweep=ground,
                candidate_j8_V=SUPPLY, static_uncertainty_V=GUARD,
                faults=faults, single_open_A=fault_amps.max(axis=1).tolist(),
                mesh_check={k:coarse[k] for k in coarse if k != "samples"},
                release=False, unresolved=["contact spread", "return paths on module",
                    "plane spreading in module", "pulse loading", "input impedance and wiring",
                    "thermal derating and solder", "regulator dynamics"])
