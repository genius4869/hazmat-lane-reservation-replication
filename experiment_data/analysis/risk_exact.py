"""Original (bilinear) and conservative worst-case risk on given routes.

Original risk: max over u in U={u in [0,1]^S, sum u <= Gu}, v in V={v in [0,1]^A, sum v <= Gv} of
   sum_s sum_a x_sa (N_s + K_s u_s)(R_sa + Q_sa v_a).
A bilinear function over a product of polytopes attains its maximum at a vertex pair; vertices of U (V) have
floor(G) unit entries and at most one entry equal to G - floor(G).  The MILP below enumerates such vertices exactly
(binary products linearized; all product coefficients are nonnegative, so p <= each factor is exact).
Conservative risk: hz.conservative_risk (u v replaced by w <= min(u, v), continuous) = LP relaxation of the same model.
"""
import math
import numpy as np
import highspy
import hz

INF = highspy.kHighsInf


def route_matrix(d, routes_nodes):
    """routes as node sequences (facility last) -> S x A 0/1 matrix over physical arcs."""
    idx = {(t, h): a for a, (t, h) in enumerate(zip(d["tail"], d["head"]))}
    x = np.zeros((d["S"], d["A"]))
    for s, p in enumerate(routes_nodes):
        for e in zip(p, p[1:]):
            x[s, idx[e]] = 1
    return x


def route_arcs(x):
    return [list(np.nonzero(x[s])[0]) for s in range(x.shape[0])]


def original_risk(d, x, time_limit=600.0, gap=0.0):
    S = d["S"]
    N, K, R, Q = d["N"], d["K"], d["R"], d["Q"]
    used = [a for a in range(d["A"]) if x[:, a].any()]
    nominal = float((N[:, None] * R * x).sum()) if d["nominal"] else 0.0
    gu = min(float(d["gu"]), S)
    gv = min(float(d["gv"]), len(used))
    ku, fu = int(math.floor(gu + 1e-12)), gu - math.floor(gu + 1e-12)
    kv, fv = int(math.floor(gv + 1e-12)), gv - math.floor(gv + 1e-12)
    if fu < 1e-12:
        fu = 0.0
    if fv < 1e-12:
        fv = 0.0
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("mip_rel_gap", gap)
    h.setOptionValue("mip_abs_gap", 1e-9)
    h.setOptionValue("time_limit", time_limit)
    cols = []
    costs = []
    integ = []

    def var(c, is_int):
        cols.append(len(cols))
        costs.append(c)
        integ.append(is_int)
        return len(cols) - 1

    # demand parts: b_s (unit), g_s (fractional fu)
    ar = [float(K[s] * (R[s] * x[s]).sum()) for s in range(S)]
    b = [var(ar[s], True) for s in range(S)]
    g = [var(fu * ar[s], True) for s in range(S)] if fu > 0 else []
    bv = {a: float((N * Q[:, a] * x[:, a]).sum()) for a in used}
    c = {a: var(bv[a], True) for a in used}
    hh = {a: var(fv * bv[a], True) for a in used} if fv > 0 else {}
    prods = []  # (var, factor1, factor2)
    for s in range(S):
        for a in used:
            if x[s, a] and K[s] * Q[s, a] > 0:
                kq = float(K[s] * Q[s, a])
                pairs = [(b[s], c[a], 1.0)]
                if g:
                    pairs.append((g[s], c[a], fu))
                if hh:
                    pairs.append((b[s], hh[a], fv))
                if g and hh:
                    pairs.append((g[s], hh[a], fu * fv))
                for f1, f2, mult in pairs:
                    p = var(kq * mult, False)
                    prods.append((p, f1, f2))
    n = len(cols)
    h.addVars(n, np.zeros(n), np.ones(n))
    h.changeColsCost(n, np.arange(n), -np.array(costs))
    h.changeColsIntegrality(
        n,
        np.arange(n),
        np.array([highspy.HighsVarType.kInteger if t else highspy.HighsVarType.kContinuous for t in integ]),
    )
    h.addRow(-INF, ku, S, np.array(b), np.ones(S))
    if g:
        h.addRow(-INF, 1, S, np.array(g), np.ones(S))
        for s in range(S):
            h.addRow(-INF, 1, 2, np.array([b[s], g[s]]), np.ones(2))
    if used:
        h.addRow(-INF, kv, len(used), np.array([c[a] for a in used]), np.ones(len(used)))
        if hh:
            h.addRow(-INF, 1, len(used), np.array([hh[a] for a in used]), np.ones(len(used)))
            for a in used:
                h.addRow(-INF, 1, 2, np.array([c[a], hh[a]]), np.ones(2))
    for p, f1, f2 in prods:
        h.addRow(-INF, 0, 2, np.array([p, f1]), np.array([1.0, -1.0]))
        h.addRow(-INF, 0, 2, np.array([p, f2]), np.array([1.0, -1.0]))
    h.run()
    st = h.modelStatusToString(h.getModelStatus())
    info = h.getInfo()
    return dict(
        value=nominal - info.objective_function_value,
        bound=nominal - info.mip_dual_bound,
        status=st,
        gap=info.mip_gap,
        nodes=info.mip_node_count,
    )


def conservative(d, x):
    return hz.conservative_risk(d, route_arcs(x))


def factor(d, x=None):
    """Proposition 2 factor c over all physical task-arc pairs (paper definition); and over route pairs if x given."""
    N, K, R, Q = d["N"], d["K"], d["R"], d["Q"]
    delta = (K / N)[:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        zeta = np.where(R > 0, Q / np.where(R > 0, R, 1), 0.0)
    mask = (K[:, None] * Q) > 0
    val = 1 + delta * zeta / (np.sqrt(1 + delta) + np.sqrt(1 + zeta)) ** 2
    c_all = float(max(1.0, val[mask].max())) if mask.any() else 1.0
    c_route = None
    if x is not None:
        m2 = mask & (x > 0)
        c_route = float(max(1.0, val[m2].max())) if m2.any() else 1.0
    return c_all, c_route
