from itertools import product


def gap_table(face, guard, standoff):
    return {
        "pack_guard": (guard + 42.35, {"pack_and_label": .10, "cover_control": .02, "flatness": .02}),
        "guard_socket": (face - 6.55 - guard - .19,
                         {"socket_height": .15, "seat": .04, "cover_control": .02, "skin": .02, "flatness": .02}),
        "clamp_mask": (-33.96 - (face + .64 + .06 + .24),
                       {"distribution_board": .06, "seat": .04, "module_board": .05, "pet": .01, "plate": .02}),
        "prong_mask": (-33.96 - (face + .85),
                       {"distribution_board": .06, "seat": .04, "shield_leg": .15, "solder_excess": .02}),
        "blind_stop": (standoff - .18, {"boss": .04, "counterbore": .04, "board_pet": .06})
    }


def evaluate_bay(face, guard, standoff):
    checks = {}
    for k, (nom, terms) in gap_table(face, guard, standoff).items():
        endpoints = [nom + sum(dp * v for dp, v in zip(direction, terms.values()))
                     for direction in product((-1, 1), repeat=len(terms))]
        low = min(endpoints)
        checks[k] = dict(nominal_mm=round(nom, 5), allowances_mm=terms, corners=len(endpoints),
                         min_mm=round(low, 5), max_mm=round(max(endpoints), 5), violates=low < .03 - 1.e-8)
    low = min(t["min_mm"] for t in checks.values())
    loss = sum((max(.03 - t["min_mm"], 0) / .03) ** 2 for t in checks.values())
    return dict(face_mm=face, cover_mm=guard, insert_stop_mm=standoff, checks=checks, worst_mm=low,
                constraint_loss=round(loss, 8), meets_assumed_stack=not any(t["violates"] for t in checks.values()))


def solve_bay():
    first = evaluate_bay(-35.19, -42.11, .24)
    for name in ("guard_socket", "blind_stop"):
        assert first["checks"][name]["violates"], name
    grid = [evaluate_bay(f / 100, g / 100, j / 100)
            for f, g, j in product(range(-3521, -3504), range(-4219, -4203), (24, 29, 34, 39, 44))]
    def score(row):
        return (row["constraint_loss"], -row["worst_mm"],
                round(abs(row["face_mm"] + 35.19) + abs(row["cover_mm"] + 42.11), 5), row["insert_stop_mm"])
    best = min(grid, key=score)
    assert best["meets_assumed_stack"] and best["worst_mm"] > first["worst_mm"]
    return dict(method="lattice, minimize normalized deficits, maximize worst clearance, minimize shift then standoff",
                resolution_mm=[.01, .01, .05], samples=len(grid), feasible=sum(v["meets_assumed_stack"] for v in grid),
                target_mm=.03, first=first, best=best,
                manufacturer_allowances_only=["socket_height", "shield_leg"],
                independent_design_budgets=True, includes_field_wear=False, released=False)


if __name__ == "__main__":
    import json
    print(json.dumps(solve_bay(), ensure_ascii=False, indent=2))
