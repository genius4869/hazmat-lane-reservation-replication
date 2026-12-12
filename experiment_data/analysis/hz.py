"""Independent re-implementation of the SL model and the CPA (BL) with HiGHS.

Mirrors CorrectedCuttingPlaneSolver.java: extended network with a virtual sink,
conservative robust risk via LP duality, simple-path (degree + MTZ) constraints,
reservation-use constraint, complete-path carrier cuts with tolerance 1e-5.
"""
import gzip, struct, time, heapq, math
import numpy as np
import highspy

CARRIER_TOL = 1e-5


def _unpack(f, fmt):
    st = struct.Struct(">" + fmt)
    return st.unpack(f.read(st.size))


def load(path):
    with gzip.open(path, "rb") as f:
        (ln,) = _unpack(f, "H")
        assert f.read(ln) == b"HAZMAT_EFFECTIVE_INPUT_V1"
        n, S, M, A = _unpack(f, "4i")
        budget, gu, gv, nominal = _unpack(f, "3d?")
        fac = [_unpack(f, "id") for _ in range(M)]
        tasks = [_unpack(f, "i3d") for _ in range(S)]
        (ts,) = _unpack(f, "?")
        arcs, R, Q = [], np.zeros((S, A)), np.zeros((S, A))
        for a in range(A):
            u, v, c, t, imp, l = _unpack(f, "2i4d")
            arcs.append((u, v, c, t, imp, l))
            if ts:
                for s in range(S):
                    R[s, a], Q[s, a] = _unpack(f, "2d")
            else:
                r, q = _unpack(f, "2d")
                R[:, a] = r
                Q[:, a] = q
        assert not f.read(1)
    return make_instance(n, budget, gu, gv, nominal, fac, tasks, arcs, R, Q)


def make_instance(n, budget, gu, gv, nominal, fac, tasks, arcs, R, Q):
    d = dict(n=n, budget=budget, gu=gu, gv=gv, nominal=nominal)
    d["fac_node"] = [int(a) for a, _ in fac]
    d["F"] = np.array([b for _, b in fac])
    d["orig"] = [int(t[0]) for t in tasks]
    d["N"] = np.array([t[1] for t in tasks])
    d["K"] = np.array([t[2] for t in tasks])
    d["W"] = np.array([t[3] for t in tasks])
    d["tail"] = [int(a[0]) for a in arcs]
    d["head"] = [int(a[1]) for a in arcs]
    d["C"] = np.array([a[2] for a in arcs])
    d["T"] = np.array([a[3] for a in arcs])
    d["I"] = np.array([a[4] for a in arcs])
    d["L"] = np.array([a[5] for a in arcs])
    d["R"] = np.asarray(R, float)
    d["Q"] = np.asarray(Q, float)
    d["S"] = len(tasks)
    d["M"] = len(fac)
    d["A"] = len(arcs)
    return d


# ---------------------------------------------------------------- graph helpers
def _dijkstra(n, adj, src, w):
    dist = [math.inf] * n
    dist[src] = 0.0
    pq = [(0.0, src)]
    while pq:
        dd, u = heapq.heappop(pq)
        if dd > dist[u]:
            continue
        for a, v in adj[u]:
            nd = dd + w[a]
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))
    return dist


def time_filter(d):
    """Arcs that can lie on a time-feasible path of each task (necessary condition)."""
    n = d["n"]
    out = [[] for _ in range(n)]
    inn = [[] for _ in range(n)]
    for a in range(d["A"]):
        out[d["tail"][a]].append((a, d["head"][a]))
        inn[d["head"][a]].append((a, d["tail"][a]))
    # reverse distance to the nearest candidate facility
    dist_to_fac = [math.inf] * n
    for m in d["fac_node"]:
        dm = _dijkstra(n, inn, m, d["T"])
        dist_to_fac = [min(x, y) for x, y in zip(dist_to_fac, dm)]
    ok = np.zeros((d["S"], d["A"]), bool)
    for s in range(d["S"]):
        ds = _dijkstra(n, out, d["orig"][s], d["T"])
        for a in range(d["A"]):
            ok[s, a] = ds[d["tail"][a]] + d["T"][a] + dist_to_fac[d["head"][a]] <= d["W"][s] + 1e-9
    return ok


def carrier_best(d, s, open_arc, open_fac):
    """Least-cost time-feasible path from o_s to an open facility over open arcs.
    Label-setting on (cost, time) with Pareto dominance; returns (cost, arcs, facility)."""
    n = d["n"]
    o = d["orig"][s]
    W = d["W"][s]
    fac_open = {d["fac_node"][m]: m for m in range(d["M"]) if open_fac[m]}
    out = [[] for _ in range(n)]
    for a in range(d["A"]):
        if open_arc[a]:
            out[d["tail"][a]].append(a)
    best = (math.inf, None, None)
    labels = [[] for _ in range(n)]  # nondominated (cost,time)
    pq = [(0.0, 0.0, o, ())]
    while pq:
        c, t, u, path = heapq.heappop(pq)
        if c >= best[0] - 1e-12:
            break
        if (
            any(c2 <= c + 1e-12 and t2 <= t + 1e-12 and (c2, t2) != (c, t) for c2, t2 in labels[u])
            or (c, t) in labels[u]
        ):
            continue
        labels[u] = [(c2, t2) for c2, t2 in labels[u] if not (c <= c2 and t <= t2)] + [(c, t)]
        if u in fac_open:
            if c < best[0]:
                best = (c, path, fac_open[u])
            continue  # continuing past an open facility can only cost more
        visited = {o} | {d["head"][a] for a in path}
        for a in out[u]:
            v = d["head"][a]
            if v in visited:
                continue
            nt = t + d["T"][a]
            if nt > W + 1e-9:
                continue
            heapq.heappush(pq, (c + d["C"][a], nt, v, path + (a,)))
    return best


def carrier_ties(d, s, open_arc, open_fac, tol=1e-9):
    """Number of distinct least-cost time-feasible simple paths (exhaustive DFS bounded by best cost)."""
    best, _, _ = carrier_best(d, s, open_arc, open_fac)
    if not math.isfinite(best):
        return 0
    n = d["n"]
    o = d["orig"][s]
    W = d["W"][s]
    fac_open = {d["fac_node"][m] for m in range(d["M"]) if open_fac[m]}
    out = [[] for _ in range(n)]
    for a in range(d["A"]):
        if open_arc[a]:
            out[d["tail"][a]].append(a)
    count = 0
    stack = [(o, 0.0, 0.0, frozenset([o]))]
    while stack:
        u, c, t, vis = stack.pop()
        if c > best + tol:
            continue
        if u in fac_open:
            if abs(c - best) <= tol:
                count += 1
            if d["C"].min() > 0:
                continue
        for a in out[u]:
            v = d["head"][a]
            if v in vis or t + d["T"][a] > W + 1e-9:
                continue
            stack.append((v, c + d["C"][a], t + d["T"][a], vis | {v}))
    return count


def conservative_risk(d, routes):
    """Conservative robust risk of fixed routes (list of arc tuples) via a small LP."""
    S, A = d["S"], d["A"]
    x = np.zeros((S, A))
    for s, p in enumerate(routes):
        for a in p:
            x[s, a] = 1
    nominal = float((d["N"][:, None] * d["R"] * x).sum()) if d["nominal"] else 0.0
    # maximize sum_s sum_a (N Q v + K R u + K Q w) x  s.t. budgets, w<=u, w<=v
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    used = [a for a in range(A) if x[:, a].any()]
    iu = {s: k for k, s in enumerate(range(S))}
    iv = {a: S + k for k, a in enumerate(used)}
    pairs = [(s, a) for s in range(S) for a in used if x[s, a] and d["K"][s] * d["Q"][s, a] > 0]
    iw = {p: S + len(used) + k for k, p in enumerate(pairs)}
    nv = S + len(used) + len(pairs)
    cost = np.zeros(nv)
    for s in range(S):
        cost[iu[s]] = -(d["K"][s] * (d["R"][s] * x[s]).sum())
    for a in used:
        cost[iv[a]] = -(d["N"] * d["Q"][:, a] * x[:, a]).sum()
    for s, a in pairs:
        cost[iw[(s, a)]] = -d["K"][s] * d["Q"][s, a]
    h.addVars(nv, np.zeros(nv), np.ones(nv))
    h.changeColsCost(nv, np.arange(nv), cost)
    h.addRow(-highspy.kHighsInf, d["gu"], S, np.arange(S), np.ones(S))
    if used:
        h.addRow(
            -highspy.kHighsInf, d["gv"], len(used), np.array([iv[a] for a in used]), np.ones(len(used))
        )
    for s, a in pairs:
        h.addRow(-highspy.kHighsInf, 0, 2, np.array([iw[(s, a)], iu[s]]), np.array([1.0, -1.0]))
        h.addRow(-highspy.kHighsInf, 0, 2, np.array([iw[(s, a)], iv[a]]), np.array([1.0, -1.0]))
    h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        raise ValueError("Conservative LP failed to reach optimality")
    return nominal - h.getInfo().objective_function_value


def evaluate(d, sol):
    routes = sol["routes"]
    fac = float((d["F"] * sol["y"]).sum())
    imp = float((d["I"] * sol["z"]).sum())
    risk = conservative_risk(d, routes)
    return dict(facility=fac, impact=imp, risk=risk, objective=fac + imp + risk)


# ---------------------------------------------------------------- master MILP
class Master:
    def __init__(
        self, d, threads=int(__import__("os").environ.get("HZ_THREADS", "2")), gap=1e-7, verbose=False
    ):
        self.d = d
        self.cuts = []
        self.threads = threads
        self.gap = gap
        self.verbose = verbose
        self.ok = time_filter(d)

    def solve(self, time_limit=1800.0):
        d = self.d
        S, A, M, n = d["S"], d["A"], d["M"], d["n"]
        h = highspy.Highs()
        h.setOptionValue("output_flag", self.verbose)
        h.setOptionValue("threads", self.threads)
        h.setOptionValue("mip_rel_gap", self.gap)
        h.setOptionValue("mip_abs_gap", 1e-6)
        h.setOptionValue("time_limit", float(time_limit))
        h.setOptionValue("mip_feasibility_tolerance", 1e-9)
        col = [0]
        lb, ub, cost, integ = [], [], [], []

        def var(l, u, c=0.0, i=False):
            k = col[0]
            col[0] += 1
            lb.append(l)
            ub.append(u)
            cost.append(c)
            integ.append(i)
            return k

        zA = [var(0, 1, d["I"][a], True) for a in range(A)]
        zM = [var(0, 1, d["F"][m], True) for m in range(M)]
        xA = {}
        xM = {}
        for s in range(S):
            for a in range(A):
                if self.ok[s, a]:
                    c = d["N"][s] * d["R"][s, a] if d["nominal"] else 0.0
                    xA[s, a] = var(0, 1, c, True)
            for m in range(M):
                xM[s, m] = var(0, 1, 0.0, True)
        rank = {}
        for s in range(S):
            for i in range(n):
                rank[s, i] = var(0, 0 if i == d["orig"][s] else n - 1)
        rho = [var(0, highspy.kHighsInf, 1.0) for s in range(S)]
        tu = var(0, highspy.kHighsInf, d["gu"])
        tv = var(0, highspy.kHighsInf, d["gv"])
        xi = {}
        eta = {}
        pi = {}
        for a in range(A):
            if any(self.ok[s, a] and d["Q"][s, a] > 0 for s in range(S)):
                xi[a] = var(0, highspy.kHighsInf, 1.0)
        for s, a in xA:
            if d["K"][s] * d["Q"][s, a] > 0:
                eta[s, a] = var(0, highspy.kHighsInf)
                pi[s, a] = var(0, highspy.kHighsInf)
        nv = col[0]
        h.addVars(nv, np.array(lb, float), np.array(ub, float))
        h.changeColsCost(nv, np.arange(nv), np.array(cost, float))
        h.changeColsIntegrality(
            nv,
            np.arange(nv),
            np.array(
                [highspy.HighsVarType.kInteger if i else highspy.HighsVarType.kContinuous for i in integ]
            ),
        )
        rows = []  # (lo, hi, idx, val)
        INF = highspy.kHighsInf
        rows.append((-INF, d["budget"], zA, list(d["L"])))
        for s in range(S):
            o = d["orig"][s]
            outs = [[] for _ in range(n)]
            ins = [[] for _ in range(n)]
            for (ss, a), k in xA.items():
                if ss != s:
                    continue
                outs[d["tail"][a]].append(k)
                ins[d["head"][a]].append(k)
            for m in range(M):
                outs[d["fac_node"][m]].append(xM[s, m])
            for i in range(n):
                idx = outs[i] + ins[i]
                val = [1.0] * len(outs[i]) + [-1.0] * len(ins[i])
                rhs = 1.0 if i == o else 0.0
                rows.append((rhs, rhs, idx, val))
                if ins[i]:
                    rows.append((-INF, 1.0, ins[i], [1.0] * len(ins[i])))
                if len(outs[i]) > 1:
                    rows.append((-INF, 1.0, outs[i], [1.0] * len(outs[i])))
            sink = [xM[s, m] for m in range(M)]
            rows.append((1.0, 1.0, sink, [1.0] * M))
            tidx, tval = [], []
            for (ss, a), k in xA.items():
                if ss != s:
                    continue
                u, v = d["tail"][a], d["head"][a]
                rows.append((1.0 - n, INF, [rank[s, v], rank[s, u], k], [1.0, -1.0, -float(n)]))
                tidx.append(k)
                tval.append(d["T"][a])
            if tidx:
                rows.append((-INF, d["W"][s], tidx, tval))
            for m in range(M):
                rows.append((-INF, 0.0, [xM[s, m], zM[m]], [1.0, -1.0]))
        for a in range(A):
            ks = [xA[s, a] for s in range(S) if (s, a) in xA]
            rows.append((-INF, 0.0, [zA[a]] + ks, [1.0] + [-1.0] * len(ks)))
            for k in ks:
                rows.append((-INF, 0.0, [k, zA[a]], [1.0, -1.0]))
        # robust dual
        for s in range(S):
            idx = [rho[s], tu]
            val = [1.0, 1.0]
            for (ss, a), k in xA.items():
                if ss != s:
                    continue
                if (s, a) in eta:
                    idx.append(eta[s, a])
                    val.append(-1.0)
                kr = d["K"][s] * d["R"][s, a]
                if kr:
                    idx.append(k)
                    val.append(-kr)
            rows.append((0.0, INF, idx, val))
        for (s, a), e in eta.items():
            rows.append((0.0, INF, [e, pi[s, a], xA[s, a]], [1.0, 1.0, -d["K"][s] * d["Q"][s, a]]))
        for a, k in xi.items():
            idx = [k, tv]
            val = [1.0, 1.0]
            for s in range(S):
                if (s, a) in pi:
                    idx.append(pi[s, a])
                    val.append(-1.0)
                nq = d["N"][s] * d["Q"][s, a]
                if (s, a) in xA and nq:
                    idx.append(xA[s, a])
                    val.append(-nq)
            rows.append((0.0, INF, idx, val))
        for s, sel_arcs, sel_fac, extra_arcs, extra_fac in self.cuts:
            idx = (
                [xA[s, a] for a in sel_arcs]
                + [xM[s, sel_fac]]
                + [zA[a] for a in extra_arcs]
                + ([zM[extra_fac]] if extra_fac is not None else [])
            )
            rows.append((-INF, len(idx) - 1.0, idx, [1.0] * len(idx)))
        lo = np.array([r[0] for r in rows], float)
        hi = np.array([r[1] for r in rows], float)
        starts = np.cumsum([0] + [len(r[2]) for r in rows[:-1]])
        idx = np.concatenate([np.array(r[2], np.int32) for r in rows])
        val = np.concatenate([np.array(r[3], float) for r in rows])
        h.addRows(len(rows), lo, hi, len(idx), starts.astype(np.int32), idx, val)
        h.changeObjectiveSense(highspy.ObjSense.kMinimize)
        t0 = time.time()
        h.run()
        el = time.time() - t0
        st = h.getModelStatus()
        info = h.getInfo()
        res = dict(
            status=h.modelStatusToString(st),
            seconds=el,
            bound=info.mip_dual_bound,
            objective=info.objective_function_value,
            gap=info.mip_gap,
            nvars=nv,
            nrows=len(rows),
        )
        if (
            st not in (highspy.HighsModelStatus.kOptimal, highspy.HighsModelStatus.kTimeLimit)
            or info.primal_solution_status != 2
        ):
            return res
        xv = np.array(h.getSolution().col_value)
        y = np.array([round(xv[zM[m]]) for m in range(M)])
        z = np.array([round(xv[zA[a]]) for a in range(A)])
        routes, facs = [], []
        for s in range(S):
            nxt = {}
            for (ss, a), k in xA.items():
                if ss == s and xv[k] > 0.5:
                    nxt[d["tail"][a]] = a
            fac_at = {d["fac_node"][m]: m for m in range(M) if xv[xM[s, m]] > 0.5}
            u = d["orig"][s]
            p = []
            while u not in fac_at:
                a = nxt[u]
                p.append(a)
                u = d["head"][a]
            routes.append(tuple(p))
            facs.append(fac_at[u])
            assert len(p) == len(nxt)
        res.update(y=y, z=z, routes=routes, facs=facs)
        return res


def solve_sl(d, time_limit=1800, **kw):
    m = Master(d, **kw)
    r = m.solve(time_limit)
    return r


def carrier_check(d, sol):
    """For each task: (selected cost, carrier best cost, best path, best facility)."""
    out = []
    open_arc = sol["z"] > 0.5
    open_fac = sol["y"] > 0.5
    for s in range(d["S"]):
        c_sel = float(sum(d["C"][a] for a in sol["routes"][s]))
        cb, pb, fb = carrier_best(d, s, open_arc, open_fac)
        out.append((c_sel, cb, pb, fb))
    return out


def solve_bl(d, time_limit=3600, max_iter=500, log=None, **kw):
    m = Master(d, **kw)
    t0 = time.time()
    it = 0
    while True:
        it += 1
        r = m.solve(max(1.0, time_limit - (time.time() - t0)))
        if "y" not in r or r["status"] != "Optimal":
            r.update(
                iterations=it, cuts=len(m.cuts), total_seconds=time.time() - t0, bl_status="UNRESOLVED"
            )
            return r
        chk = carrier_check(d, r)
        added = 0
        for s, (cs, cb, pb, fb) in enumerate(chk):
            if cb < cs - CARRIER_TOL:
                sel = set(r["routes"][s])
                extra = [a for a in pb if a not in sel]
                extra_fac = fb if fb != r["facs"][s] else None
                m.cuts.append((s, list(r["routes"][s]), r["facs"][s], extra, extra_fac))
                added += 1
        if log:
            log(f"  iter {it}: master {r['objective']:.6f} ({r['seconds']:.1f}s) cuts+{added}")
        if added == 0:
            r.update(iterations=it, cuts=len(m.cuts), total_seconds=time.time() - t0, bl_status="OPTIMAL")
            return r
        if it >= max_iter or time.time() - t0 > time_limit:
            r.update(iterations=it, cuts=len(m.cuts), total_seconds=time.time() - t0, bl_status="LIMIT")
            return r
