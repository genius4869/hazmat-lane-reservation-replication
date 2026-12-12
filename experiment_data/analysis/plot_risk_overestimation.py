"""Render Figure 7 from the case-level results."""
from sensitivity_figures import save
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

COL = {"EM": "#2F6B9A", "random": "#F58518"}
MK = {"EM": "o", "random": "s"}
LAB = {"EM": "EM network", "random": "Random networks"}
ORDER = [
    ("EM_ORIG_s12_m6", "EM", 12),
    ("EM_SUB_s12_r1_m6", "EM", 12),
    ("EM_SUB_s12_r2_m6", "EM", 12),
    ("EM_ORIG_s18_m6", "EM", 18),
    ("EM_SUB_s18_r1_m6", "EM", 18),
    ("EM_SUB_s18_r2_m6", "EM", 18),
    ("EM_ORIG_s24_m6", "EM", 24),
    ("EM_SUB_s24_r1_m6", "EM", 24),
    ("EM_SUB_s24_r2_m6", "EM", 24),
    ("R12_seed123", "random", 12),
    ("R12_seed124", "random", 12),
    ("R12_seed125", "random", 12),
    ("R06_seed123", "random", 20),
    ("R06_seed124", "random", 20),
    ("R06_seed125", "random", 20),
    ("R07_seed123", "random", 30),
    ("R07_seed124", "random", 30),
    ("R07_seed125", "random", 30),
]


def setup_style():
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.edgecolor": "#333333",
            "axes.linewidth": 0.9,
            "figure.facecolor": "white",
            "savefig.facecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "mathtext.fontset": "dejavusans",
        }
    )


def draw(rows, directory):
    if {r["instance"] for r in rows} != {name for name, _, _ in ORDER}:
        raise ValueError("Unexpected instance list for Figure 7.")
    setup_style()
    fig, axes = plt.subplots(1, 2, figsize=(11.6, 4.3), dpi=260, gridspec_kw={"width_ratios": [1, 1.55]})
    ax = axes[0]
    for net in ("EM", "random"):
        g = [r for r in rows if r["network"] == net]
        ax.scatter(
            [r["exact_risk"] for r in g],
            [r["conservative_risk"] for r in g],
            s=14,
            marker=MK[net],
            color=COL[net],
            alpha=0.6,
            edgecolor="none",
            label=LAB[net],
            zorder=3,
        )
    lo = min(r["exact_risk"] for r in rows) / 1.6
    hi = max(r["conservative_risk"] for r in rows) * 1.6
    ax.plot(
        [lo, hi], [lo, hi], color="#555555", linewidth=1.0, linestyle="--", zorder=2, label="Equal values"
    )
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal")
    ax.set_xlabel("Exact worst-case risk", fontsize=10.5)
    ax.set_ylabel("Conservative risk", fontsize=10.5)
    ax.set_title("(a) Conservative vs. exact risk", fontsize=11.5, pad=8)
    ax.grid(True, which="major", alpha=0.22, linewidth=0.7)
    ax.tick_params(labelsize=9.5)
    ax.legend(frameon=False, fontsize=8.8, loc="upper left")
    ax = axes[1]
    rng = np.random.default_rng(7)
    for i, (inst, net, n) in enumerate(ORDER):
        g = [r["overestimation_pct"] for r in rows if r["instance"] == inst]
        xs = i + rng.uniform(-0.22, 0.22, len(g))
        ax.scatter(xs, g, s=12, marker=MK[net], color=COL[net], alpha=0.55, edgecolor="none", zorder=3)
    ax.axvline(8.5, color="#999999", linewidth=0.8)
    ax.set_xticks(range(len(ORDER)))
    ax.set_xticklabels([str(n) for _, _, n in ORDER], fontsize=9)
    ax.set_xlim(-0.6, len(ORDER) - 0.4)
    ax.set_ylim(-0.05, 1.27)
    ax.text(4, 1.19, "EM network (74 nodes)", ha="center", fontsize=9.5)
    ax.text(13, 1.19, "Random networks (150 / 400 / 600 nodes)", ha="center", fontsize=9.5)
    ax.set_xlabel("Instance (number of tasks)", fontsize=10.5)
    ax.set_ylabel("Overestimation (%)", fontsize=10.5)
    ax.set_title("(b) Overestimation by instance", fontsize=11.5, pad=8)
    ax.grid(True, axis="y", alpha=0.22, linewidth=0.7)
    ax.tick_params(axis="y", labelsize=9.5)
    fig.subplots_adjust(left=0.07, right=0.99, bottom=0.15, top=0.9, wspace=0.22)
    save(fig, directory, "figure_7_risk_overestimation")
