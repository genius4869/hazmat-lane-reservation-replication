"""Recompute the simultaneous capacity reductions for Section 5.1.1."""
import argparse
import json
from pathlib import Path

from traffic_impacts import get_od, make_network, DATA, solve_ue, solve_conjugate
import numpy as np

PLANS = Path(__file__).resolve().parents[1] / "results/module4/per_case.json"
SCALE = 0.28390796785690503


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", help="One EM ID. Omit to check all 54 plans.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--od", type=Path, help="Optional local copy of the pinned EMA_trips.tntp file")
    args = parser.parse_args()
    plans = [
        r
        for r in json.loads(PLANS.read_text(encoding="utf-8"))
        if not args.case or r["case_id"] == args.case
    ]
    if not plans:
        parser.error("Unknown EM case")
    args.output.mkdir(parents=True, exist_ok=True)
    net = make_network(get_od(args.od, args.output))
    with np.load(DATA / "equilibrium_flows.npz") as data:
        base = data["flows"][0]
    baseline = float(base @ net.times(base, net.capacity))
    index = {pair: i for i, pair in enumerate(zip(net.u, net.v))}
    for row in plans:
        capacity = net.capacity.copy()
        capacity[[index[tuple(a)] for a in row["joint_reserved_roads"]]] *= 0.5
        solution = solve_ue(net, capacity=capacity, start=base)
        method = "fw"
        if not solution["converged"]:
            method = "cfw"
            solution = solve_conjugate(net, capacity=capacity, max_iter=500000)
        if not solution["converged"]:
            raise ValueError("No equilibrium certificate for " + row["case_id"])
        flow = solution["flow"]
        times = net.times(flow, capacity)
        target, _ = net.aon(times)
        total = float(flow @ times)
        gap = float(times @ (flow - target)) / total
        if gap > 1e-8:
            raise ValueError("Relative gap above tolerance for " + row["case_id"])
        result = dict(
            case_id=row["case_id"],
            gap=gap,
            method=method,
            model_impact=row["joint_traffic_impact"],
            joint_impact=SCALE * max(0.0, total - baseline),
        )
        print(json.dumps(result), flush=True)
        (args.output / (row["case_id"] + ".json")).write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
