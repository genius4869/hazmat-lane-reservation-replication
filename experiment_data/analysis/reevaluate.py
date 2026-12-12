"""Check SL responses, or solve a Section 5.6 configuration and compare its risks."""
import argparse
import csv
import json
import math
from collections import defaultdict

import numpy as np

from study_results import DATA, RESULTS, read, risk_cases, base_case, check
import hz
import risk_exact


def close(a, b, case):
    check(math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-4), f"{case}: {a} vs {b}")


def to_design(d, arcs, facilities, paths):
    idx = {(i, j): a for a, (i, j) in enumerate(zip(d["tail"], d["head"]))}
    z, y = np.zeros(d["A"]), np.zeros(d["M"])
    for edge in arcs:
        z[idx[tuple(edge)]] = 1
    for node in facilities:
        y[d["fac_node"].index(node)] = 1
    routes = [[idx[pair] for pair in zip(p, p[1:])] for p in paths]
    return dict(z=z, y=y, routes=routes)


def feasible_count(d, s, z, y):
    """Count time-feasible elementary paths to any open destination."""
    out = defaultdict(list)
    for a in np.flatnonzero(z):
        out[d["tail"][a]].append((d["head"][a], d["T"][a]))
    opened = {d["fac_node"][i] for i in np.flatnonzero(y)}
    o = d["orig"][s]
    stack = [(o, 0, {o})]
    count = 0
    while stack:
        node, elapsed, seen = stack.pop()
        count += node in opened
        for head, t in out[node]:
            if head not in seen and elapsed + t <= d["W"][s] + 1e-9:
                stack.append((head, elapsed + t, seen | {head}))
    return count


def responses():
    tasks = defaultdict(dict)
    with (RESULTS / "module2/carrier_tasks.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            tasks[r["case_id"], r["model"]][int(r["task"])] = list(map(int, r["route"].split(";")))
    base = {r["case_id"]: r for r in read("module2/per_case.json")}
    counts = {"EM": [], "R": []}
    for r in read("module2/realized.json") + read("module2/alignment.json"):
        controlled = "rho" in r
        case = r["case_id"]
        tag = r["file"] if controlled else case
        d = hz.load(DATA / "instances" / ("variants" if controlled else "inputs") / (tag + ".bin.gz"))
        for model in ("BL", "SL"):
            if controlled:
                plan = to_design(
                    d, r[model + "_reserved_arcs"], r[model + "_open_facilities"], r[model + "_routes"]
                )
            else:
                b = base[case]
                arcs = [list(map(int, e.split("-"))) for e in b[model + "_selected_roads"].split(";") if e]
                opened = list(map(int, str(b[model + "_selected_facilities"]).split(";")))
                plan = to_design(d, arcs, opened, [tasks[case, model][s] for s in range(d["S"])])
            values = hz.evaluate(d, plan)
            close(values["objective"], r[model + ("_objective" if controlled else "_obj")], tag)
            close(values["risk"], r[model + "_risk"], tag)
        # Fix the SL infrastructure and allow each task to choose its least-cost route.
        actual = []
        changed = 0
        for s, path in enumerate(plan["routes"]):
            if not controlled:
                counts["R" if case.startswith("R") else "EM"].append(
                    feasible_count(d, s, plan["z"], plan["y"])
                )
            cost, response, _ = hz.carrier_best(d, s, plan["z"] > 0.5, plan["y"] > 0.5)
            if cost < sum(d["C"][a] for a in path) - hz.CARRIER_TOL:
                path = response
                changed += 1
            actual.append(path)
        values = hz.evaluate(d, dict(plan, routes=actual))
        check(changed == r["SL_deviating" if controlled else "deviating"], tag)
        close(values["objective"], r["NV_objective" if controlled else "naive_obj"], tag)
        close(values["risk"], r["NV_risk" if controlled else "naive_risk"], tag)
        if controlled:
            cheap = d["C"] <= np.quantile(d["C"], 0.25)
            check(int(((plan["z"] > 0.5) & cheap).sum()) == r["SL_cheapQ1"], tag)
    check(counts == read("module2/route_counts.json"), "Task-level route counts")
    print("Verified 31 paired cases and 60 cost-risk controls.")


def reevaluate(row, seconds):
    name = row["instance"]
    d = hz.load(DATA / "instances/inputs" / (base_case(name) + ".bin.gz"))
    d.update(gu=row["gamma_u"], gv=row["gamma_v"], Q=d["Q"] * row["K_Q"])
    solution = hz.solve_bl(d, time_limit=seconds)
    check(solution["bl_status"] == "OPTIMAL", f"BL solve incomplete for {name}")
    x = np.zeros_like(d["Q"])
    for s, path in enumerate(solution["routes"]):
        for a in path:
            x[s, a] = 1
    exact = risk_exact.original_risk(d, x, time_limit=seconds)
    check(exact["status"] == "Optimal", f"Risk evaluation incomplete for {name}")
    conservative = risk_exact.conservative(d, x)
    close(exact["value"], row["exact_risk"], name)
    close(conservative, row["conservative_risk"], name)
    close(risk_exact.factor(d)[0], row["c"], name)
    print(
        json.dumps(
            dict(
                instance=name,
                setting=row["setting"],
                exact=exact["value"],
                conservative=conservative,
                overestimation_pct=100 * (conservative / exact["value"] - 1),
            )
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("responses")
    risk = sub.add_parser("risk")
    risk.add_argument("--instance", help="Omit to run all instances.")
    risk.add_argument("--setting", help="Use the setting name in risk_overestimation_data.json.")
    risk.add_argument("--seconds", type=int, default=3600)
    args = parser.parse_args()
    if args.mode == "responses":
        responses()
    else:
        rows = [
            r
            for r in risk_cases()
            if (not args.instance or r["instance"] == args.instance)
            and (not args.setting or r["setting"] == args.setting)
        ]
        if not rows:
            parser.error("No such instance and setting.")
        for row in rows:
            reevaluate(row, args.seconds)
