"""Derive the carrier, traffic and uncertainty comparisons from archived observations."""
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

DATA = Path(__file__).resolve().parents[1]
RESULTS = DATA / "results"


def read(name):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def check(test, detail):
    if not test:
        raise ValueError(detail)


def pct(value, base):
    return 100 * (value / base - 1)


def affected():
    """One observation per affected EM case. Arc overlap is Jaccard similarity."""
    arcs = defaultdict(set)
    with (RESULTS / "module2/carrier_tasks.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            nodes = list(map(int, r["route"].split(";")))
            arcs[r["case_id"], r["model"]].update((r["task"], a, b) for a, b in zip(nodes, nodes[1:]))
    base = {r["case_id"]: r for r in read("module2/per_case.json")}
    rows = []
    for r in read("module2/realized.json"):
        case = r["case_id"]
        b = base[case]
        check(r["deviating"] == b["SL_deviating_tasks"], case)
        for model in ("SL", "BL"):
            check(abs(r[model + "_obj"] - b[model + "_UB"]) < 1e-4, case)
        check(abs(r["naive_obj"] - r["SL_fac"] - r["SL_imp"] - r["naive_risk"]) < 1e-4, case)
        if not r["deviating"]:
            check(abs(r["naive_obj"] - r["SL_obj"]) < 1e-4, case)
            continue
        sl, bl = arcs[case, "SL"], arcs[case, "BL"]
        x, y = ({edge[1:] for edge in edges} for edges in (sl, bl))
        rows.append(
            dict(
                instance=case.removeprefix("EM_SUB_").removesuffix("_m6"),
                deviating_tasks=r["deviating"],
                objective_increase_pct=pct(r["BL_obj"], r["SL_obj"]),
                realized_vs_sl_pct=pct(r["naive_obj"], r["SL_obj"]),
                realized_vs_bl_pct=pct(r["naive_obj"], r["BL_obj"]),
                realized_sl_risk_change_pct=pct(r["naive_risk"], r["SL_risk"]),
                bl_risk_change_pct=pct(r["BL_risk"], r["SL_risk"]),
                route_arcs_changed_pct=100 * (1 - len(sl & bl) / len(sl | bl)),
                reserved_arcs_changed_pct=100 * (1 - len(x & y) / len(x | y)),
            )
        )
    check(len(rows) == 12 and sum(r["deviating_tasks"] for r in rows) == 24, "Table 4 scope")
    return rows


def traffic_series():
    rows = read("module6/curves.json")
    impact = [
        dict(tasks=r["tasks"], K_I=r["value"], D0=r["D0"], risk=r["risk_lower_bound"], status=r["status"])
        for r in rows
        if r["parameter"] == "impact"
    ]
    budget = [
        dict(tasks=r["tasks"], B=r["value"], objective=r.get("verified_UB"), status=r["status"])
        for r in rows
        if r["parameter"] == "budget"
    ]
    for r in read("module6/additional_impact.json"):
        total = r["facility_cost"] + r["K_I"] * r["D0"] + r["risk"]
        check(r["status"] == "OPTIMAL" and abs(total - r["objective"]) < 1e-4, r["variant_id"])
        impact.append(
            dict(tasks=r["tasks"], K_I=r["K_I"], D0=r["D0"], risk=r["risk"], status="CERTIFIED_OPTIMAL")
        )
    check(len({(r["tasks"], r["K_I"]) for r in impact}) == len(impact) == 42, "Figure 6 scope")
    return {"impact": impact, "budget": budget}


def risk_grid():
    """Regenerate the two grids in Section 5.6. Use the joint setting at intersections."""
    with (DATA / "instances/inputs_manifest.csv").open(encoding="utf-8", newline="") as f:
        catalog = {r["case_id"]: r for r in csv.DictReader(f)}
    cases = [f"EM_ORIG_s{n}_m6" for n in (12, 18, 24)]
    cases += [f"R{k:02}_seed{s}" for k in (6, 7, 12) for s in (123, 124, 125)]
    cases += [f"EM_SUB_s{n}_r{k}_m6" for n in (12, 18, 24) for k in (1, 2)]
    grid, overlap = {}, set()
    for case in cases:
        base = catalog[base_case(case)]
        n, a = int(base["tasks"]), int(base["arcs"])
        for f in (0.1, 0.25, 0.5, 0.75):
            for v in (1, 2, 5, 10, 20):
                grid[case, f * n, v, 1] = "interior"
        for q in (0.5, 1.5, 2):
            for v in (1, 2, 5):
                grid[case, n / 2, v, q] = "interior"
        if not case.startswith("EM_SUB"):
            settings = [(f * n, a / 2, 1) for f in (0, 0.1, 0.25, 0.5, 0.75, 1)]
            settings += [(n / 2, v, 1) for v in (0, 1, 2, 5, 10, 20, 40, 80, a)]
            settings += [(n / 2, a / 2, q) for q in (0, 0.5, 1.5, 2)]
            for u, v, q in settings:
                key = case, u, v, q
                if key in grid:
                    overlap.add(key)
                else:
                    grid[key] = "oaat"
    return grid, overlap


def base_case(instance):
    return instance + "__base" if instance.startswith("EM_ORIG_") else instance


def risk_cases():
    rows = read("module7/risk_overestimation_data.json")["designs"]
    grid, overlap = risk_grid()
    keys = {(r["instance"], r["gamma_u"], r["gamma_v"], r["K_Q"]): r["grid"] for r in rows}
    check(len(rows) == len(keys) == 690 and keys == grid, "Mismatch in the Section 5.6 grid")
    with (RESULTS / "module7/configuration_overlap.csv").open(encoding="utf-8", newline="") as f:
        audit = [
            (r["instance"], float(r["gamma_u"]), float(r["gamma_v"]), float(r["K_Q"]))
            for r in csv.DictReader(f)
        ]
    check(len(audit) == 60 and set(audit) == overlap, "Inconsistent grid intersection")
    for r in rows:
        gap = pct(r["conservative_risk"], r["exact_risk"])
        check(
            abs(gap - r["overestimation_pct"]) < 1e-8 and -1e-8 <= gap <= 100 * (r["c"] - 1) + 1e-8,
            r["instance"] + " risk comparison",
        )
    return rows


def ranks(values):
    # Average ranks for ties.
    positions = defaultdict(list)
    for i, value in enumerate(sorted(values), 1):
        positions[value].append(i)
    return [mean(positions[v]) for v in values]


def paper_statistics(report):
    from statistics import correlation

    cases = affected()
    report(
        2,
        "affected_EM",
        **{"mean_" + k: mean(r[k] for r in cases) for k in list(cases[0])[1:]},
        max_realized_vs_bl_pct=max(r["realized_vs_bl_pct"] for r in cases),
    )
    counts = read("module2/route_counts.json")
    for network, values in counts.items():
        report(
            2,
            "routes_" + network,
            tasks=len(values),
            unique=values.count(1),
            multiple=sum(v > 1 for v in values),
        )
    groups = defaultdict(list)
    for r in read("module2/alignment.json"):
        groups[r["mode"], r["rho"]].append(r)
    check(len(groups) == 6 and all(len(g) == 10 for g in groups.values()), "Controlled groups")
    for (mode, rho), g in sorted(groups.items()):
        dev = [r for r in g if r["SL_deviating"]]
        pa = [pct(r["BL_objective"], r["SL_objective"]) for r in dev]
        va = [pct(r["NV_objective"], r["BL_objective"]) for r in dev]
        report(
            2,
            f"{mode}_rho_{rho:g}",
            tasks=sum(r["tasks"] for r in g),
            affected=len(dev),
            deviations=sum(r["SL_deviating"] for r in g),
            mean_price_pct=mean(pa) if pa else "",
            mean_value_pct=mean(va) if va else "",
            max_value_pct=max(va, default=""),
            mean_reserved=mean(r["SL_lanes"] for r in g),
            mean_low_cost_share_pct=mean(100 * r["SL_cheapQ1"] / r["SL_lanes"] for r in g),
        )
    ue = read("module4/joint_traffic.json")
    obj = {r["case_id"]: r["joint_objective"] for r in read("module4/per_case.json")}
    check(len(ue) == 54 and all(r["converged"] and r["gap"] <= 1e-8 for r in ue), "Joint UE")
    delta = [pct(r["model_impact"], r["joint_impact"]) for r in ue]
    report(
        4,
        "joint_traffic",
        underestimates=sum(d < 0 for d in delta),
        mean_absolute_pct=mean(map(abs, delta)),
        max_absolute_pct=max(map(abs, delta)),
        spearman=correlation(
            ranks([r["model_impact"] for r in ue]), ranks([r["joint_impact"] for r in ue])
        ),
        max_objective_pct=max(
            100 * abs(r["joint_impact"] - r["model_impact"]) / obj[r["case_id"]] for r in ue
        ),
    )
    impact = traffic_series()["impact"]
    for n in (12, 18, 24):
        series = {r["K_I"]: r for r in impact if r["tasks"] == n}
        first = min(k for k in series if abs(series[k]["D0"] - series[1]["D0"]) > 1e-6)
        for k in (first, 1000):
            report(
                6,
                f"impact_{n}_K_{k}",
                multiplier=k,
                D0_change_pct=pct(series[k]["D0"], series[1]["D0"]),
                risk_change_pct=pct(series[k]["risk"], series[1]["risk"]),
            )
    risk = risk_cases()
    for net in ("all", "EM", "random"):
        g = [r for r in risk if net == "all" or r["network"] == net]
        gaps = [pct(r["conservative_risk"], r["exact_risk"]) for r in g]
        zeros = sum(abs(x) < 1e-8 for x in gaps)
        report(
            7,
            "reoptimized_" + net,
            configurations=len(g),
            zero=zeros,
            zero_pct=100 * zeros / len(g),
            positive_pct=100 * (len(g) - zeros) / len(g),
            at_most_0_2=sum(x <= 0.2 for x in gaps),
            above_0_7=sum(x > 0.7 for x in gaps),
            max_overestimation_pct=max(gaps),
            max_share_of_bound_pct=max(r["overestimation_pct"] / (r["c"] - 1) for r in g if r["c"] > 1),
        )
